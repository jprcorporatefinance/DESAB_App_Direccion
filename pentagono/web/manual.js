/* DESAB · Manual de la Dirección: cómo la macro entra en el balance, el resultado y el valor de DESAB, y cómo cubrirse.
   Capítulos con la plantilla de «El Pentágono del Valor»: titular que afirma, teoría con tarjetas de ecuación (cada símbolo definido y el
   número de DESAB), infografías con flechas continuas (causa o flujo) y punteadas (expectativa, valuación o referencia), los datos del
   ejercicio elegido, la exploración con drill hasta el comprobante y la fórmula reducida para el tablero. Gráficos con notación IBCS.
   Lee /api/pentagono/manual/{macro|remedicion|cobertura} (pentagono/manual.py). */
window.MD = (function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const NF = d => new Intl.NumberFormat('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const nf = (v, d = 1) => v == null || !isFinite(v) ? '–' : NF(d).format(v);
  const pc = (v, d = 1) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' %';
  const pcs = (v, d = 1) => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' %';
  const pp = (v, d = 1) => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' pp';
  const mu = (v, d) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + 'USD ' + nf(Math.abs(v), d != null ? d : Math.abs(v) >= 10 ? 1 : 2) + ' M';
  const mus = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : '') + mu(v);
  const tc = v => v == null || !isFinite(v) ? '–' : nf(v, v >= 100 ? 0 : 2) + ' ARS/USD';
  const ejL = e => e === 'm12' ? '12 m a ' + mes((CTX && CTX.S && CTX.S.mes) || '') : 'EJ' + String(e).slice(2);
  const ejLargo = e => e === 'm12' ? '12 meses a ' + mes((CTX && CTX.S && CTX.S.mes) || '') : `EJ${String(e).slice(2)} (jul-${String(e - 1).slice(2)} a jun-${String(e).slice(2)})`;
  const valEj = v => v === 'm12' ? 'm12' : +v;
  const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  const mes = ym => ym ? MES[+ym.slice(5, 7) - 1] + '-' + ym.slice(2, 4) : '';
  const guardar = (k, v) => { try { localStorage.setItem('manual-' + k, v); } catch (e) { } };
  const leerLS = k => { try { return localStorage.getItem('manual-' + k); } catch (e) { return null; } };
  // el período elegido a mano vale para el mes elegido arriba: al cambiar el mes, el manual vuelve al último período de ese mes
  const guardarEj = e => guardar('ej@' + ((CTX && CTX.S && CTX.S.mes) || ''), e);
  const leerEj = () => { const v = leerLS('ej@' + ((CTX && CTX.S && CTX.S.mes) || '')); return v == null ? null : valEj(v); };
  let CTX = null;

  // ------------------------------------------------------------------ capítulos
  const CAPS = [
    { id: 'manual', n: 0, t: 'Portada y cómo leer el manual', ok: true },
    { id: 'manual-macro', n: 1, t: 'Las variables macro y de dónde sale cada dato', ok: true },
    { id: 'manual-balance', n: 2, t: 'El balance en partida doble y la macro', ok: true },
    { id: 'manual-remedicion', n: 3, t: 'Remedición en pesos, diferencia de cambio, RECPAM y tenencia', ok: true },
    { id: 'manual-cobertura', n: 4, t: 'Cobertura: qué operación hacer en cada escenario', ok: true },
    { id: 'manual-granos', n: 5, t: 'Granos, canje y cosecha', ok: true },
    { id: 'manual-capital', n: 6, t: 'Capital empleado, IVA y bienes de uso', ok: true },
    { id: 'manual-roic', n: 7, t: 'ROIC, WACC, Ke, Kd y ROE: cuál para qué', ok: true },
    { id: 'manual-dinamica', n: 8, t: 'RONIC, EVA, EVA margin y momentum', ok: true },
    { id: 'manual-historia', n: 9, t: 'Historia ejercicio por ejercicio', ok: true },
    { id: 'manual-riesgo', n: 10, t: 'Riesgo, Monte Carlo y funcionamiento óptimo', ok: true },
    { id: 'manual-otras', n: 11, t: 'Otras variables que DESAB tiene que mirar', ok: true },
    { id: 'manual-tablero', n: 12, t: 'Tablero de fórmulas reducidas', ok: true }
  ];

  // ------------------------------------------------------------------ piezas editoriales
  const graf = (id, t, sub, fuente, clase = '') => `<div class="graf"><h3>${t}</h3>${sub ? `<p class="sub">${sub}</p>` : ''}<div class="lienzo ${clase}" id="${id}"></div>${fuente ? `<div class="fuente">${fuente}</div>` : ''}</div>`;
  const kpi = (l, v, s, tip) => `<div class="kpi" ${tip ? `title="${esc(tip)}"` : ''}><div class="kl">${l}</div><div class="kv">${v}</div><div class="ks">${s || ''}</div></div>`;
  const sec = (id, sobre, tit, lead) => `<section class="md-sec" id="${id}"><div class="regla-roja"></div><div class="sobre">${sobre}</div><h2 class="tit2" style="margin-top:0">${tit}</h2>${lead ? `<p class="lead">${lead}</p>` : ''}`;
  /* tarjeta de ecuación: Ec. n.k · nombre / fórmula / símbolos definidos / el número de DESAB */
  const ec = (num, nombre, formula, simbolos, caso, quien = 'DESAB') => `<div class="md-ec"><div class="md-ec-n">Ec. ${num} · ${nombre}</div><div class="md-ec-f">${formula}</div>` +
    (simbolos && simbolos.length ? `<dl class="md-ec-s">${simbolos.map(([s, d]) => `<dt>${s}</dt><dd>${d}</dd>`).join('')}</dl>` : '') +
    (caso ? `<div class="md-ec-c"><b>En ${quien}:</b> ${caso}</div>` : '') + `</div>`;
  /* recuadros del libro: nota para el CFO, idea inédita, lista de verificación, alerta, especial */
  const rec = (tipo, tit, html) => `<div class="md-rec ${tipo}"><div class="md-rec-t">■ ${tit}</div>${html}</div>`;
  const tabla = (cab, filas, cls = '') => `<div class="md-tabla"><table class="t ${cls}"><thead><tr>${cab.map(c => `<th>${c}</th>`).join('')}</tr></thead><tbody>${filas.map(f => `<tr${f.cls ? ` class="${f.cls}"` : ''}${f.data ? ` data-k="${esc(f.data)}"` : ''}>${(f.c || f).map(c => `<td>${c == null ? '–' : c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  const indice = items => `<nav class="md-ind">${items.map(([id, t]) => `<a href="javascript:void(0)" data-sec="${id}">${t}</a>`).join('')}</nav>`;

  /* infografía SVG: cajas y flechas. nodos {id,x,y,w,h,t,s,tipo:'res'|'act'|'hoja'|'riesgo'}; flechas {de,a,t,punt,curva,lado}. Coordenadas en una grilla de 1000 de ancho. */
  function diagrama(el, d) {
    if (typeof el === 'string') el = document.getElementById(el);
    if (!el) return;
    const W = d.ancho || 1000, H = d.alto || 420, N = {};
    d.nodos.forEach(n => N[n.id] = n);
    const cen = n => [n.x + n.w / 2, n.y + n.h / 2];
    const borde = (n, hacia) => {           // punto del borde de la caja en dirección a otro punto
      const [cx, cy] = cen(n), dx = hacia[0] - cx, dy = hacia[1] - cy;
      const tx = dx ? (n.w / 2) / Math.abs(dx) : Infinity, ty = dy ? (n.h / 2) / Math.abs(dy) : Infinity, t = Math.min(tx, ty);
      return [cx + dx * t, cy + dy * t];
    };
    const fl = (d.flechas || []).map((f, i) => {
      const a = N[f.de], b = N[f.a]; if (!a || !b) return '';
      const p0 = borde(a, cen(b)), p1 = borde(b, cen(a));
      const mx = (p0[0] + p1[0]) / 2 + (f.curva || 0), my = (p0[1] + p1[1]) / 2 - (f.curva ? Math.abs(f.curva) * 0.3 : 0);
      const camino = f.curva ? `M${p0[0]},${p0[1]} Q${mx},${my} ${p1[0]},${p1[1]}` : `M${p0[0]},${p0[1]} L${p1[0]},${p1[1]}`;
      const lx = f.curva ? mx : (p0[0] + p1[0]) / 2, ly = f.curva ? my : (p0[1] + p1[1]) / 2;
      return `<g class="md-fl ${f.punt ? 'punt' : ''} ${f.cls || ''}" data-k="${f.de}>${f.a}"><path d="${camino}" marker-end="url(#mdpunta${f.punt ? 'p' : ''})"/>` +
        (f.t ? `<text x="${lx + (f.dx || 0)}" y="${ly - 6 + (f.dy || 0)}" text-anchor="middle">${esc(f.t)}</text>` : '') + `</g>`;
    }).join('');
    const nd = d.nodos.map(n => {
      const [cx] = cen(n), lineas = String(n.t).split('\n'), sub = n.s ? String(n.s).split('\n') : [];
      const h0 = n.y + n.h / 2 - ((lineas.length - 1) * 15 + sub.length * 13) / 2 + 4;
      return `<g class="md-nodo ${n.tipo || 'hoja'}" data-id="${n.id}" ${n.tip ? `data-tip="${esc(n.tip)}"` : ''}><rect x="${n.x}" y="${n.y}" width="${n.w}" height="${n.h}" rx="6"/>` +
        lineas.map((l, i) => `<text class="nt" x="${cx}" y="${h0 + i * 15}" text-anchor="middle">${esc(l)}</text>`).join('') +
        sub.map((l, i) => `<text class="ns" x="${cx}" y="${h0 + lineas.length * 15 + i * 13}" text-anchor="middle">${esc(l)}</text>`).join('') + `</g>`;
    }).join('');
    const ley = d.leyenda !== false ? `<g class="md-ley" transform="translate(10,${H - 14})"><path d="M0,0 L34,0" class="md-fl-l" marker-end="url(#mdpunta)"/><text x="42" y="4">causa o flujo de dinero</text>` +
      `<path d="M210,0 L244,0" class="md-fl-l punt" marker-end="url(#mdpuntap)"/><text x="252" y="4">expectativa, valuación o referencia</text></g>` : '';
    el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" class="md-svg" role="img" aria-label="${esc(d.titulo || '')}"><defs>` +
      `<marker id="mdpunta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="md-punta"/></marker>` +
      `<marker id="mdpuntap" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="md-punta p"/></marker></defs>${fl}${nd}${ley}</svg>`;
    // tooltip de cada caja: qué es y de dónde sale
    const tipEl = document.getElementById('md-tip') || document.body.appendChild(Object.assign(document.createElement('div'), { id: 'md-tip', className: 'md-tip' }));
    $$('.md-nodo[data-tip]', el).forEach(g => {
      g.onmousemove = ev => { tipEl.innerHTML = g.dataset.tip; tipEl.style.display = 'block'; tipEl.style.left = Math.min(ev.clientX + 14, innerWidth - 340) + 'px'; tipEl.style.top = (ev.clientY + 14) + 'px'; };
      g.onmouseleave = () => tipEl.style.display = 'none';
      g.onclick = ev => g.onmousemove(ev);
    });
  }

  // ------------------------------------------------------------------ marco común: cabecera, índice de capítulos y selector de ejercicio
  function marcoCap(app, cap, ejs, alCambiar) {
    const c = CAPS.find(x => x.id === cap);
    /* 04/12/2026: el MES de arriba manda. Se ven los ejercicios ya empezados a ese mes; sin elección manual (que se guarda por mes),
       abre en el último período disponible: los 12 meses al mes elegido si el capítulo los tiene, si no el último ejercicio cerrado. */
    const mesSel = (CTX.S && CTX.S.mes) || '';
    const srv = (CTX.S && CTX.S.serie) || {}, ultP = srv.ultimo_presentable || srv.ultimo || '';
    const enCurso = e => `${e - 1}-07` <= mesSel && ultP && mesSel >= ultP;      // el ejercicio en curso sólo cuando se mira el último mes
    if (ejs && mesSel) ejs = ejs.filter(e => e === 'm12' || `${e}-06` <= mesSel || enCurso(e));
    const cerr = (ejs || []).filter(e => e !== 'm12' && `${e}-06` <= mesSel);
    const elegido = leerEj();
    const ej = ejs && ejs.includes(elegido) ? elegido : (ejs || []).includes('m12') ? 'm12' : cerr.length ? cerr[cerr.length - 1] : (ejs || []).slice(-1)[0];
    const lista = CAPS.map(x => `<a class="md-cap ${x.id === cap ? 'act' : ''} ${x.ok ? '' : 'prox'}" ${x.ok ? `href="#/${x.id}"` : `title="En preparación: próxima entrega"`}><span>${x.n}</span>${x.t}</a>`).join('');
    app.innerHTML = `<div class="md-wrap"><aside class="md-lado"><div class="md-lado-t">Manual de la Dirección</div>${lista}</aside><div class="md-main"><div id="md-act" class="md-act"></div><div id="md-ejbar"></div><div class="md-cuerpo" id="md-cuerpo"></div></div></div>`;
    const cuerpo = $('#md-cuerpo');
    barraActualizacion(cap);
    if (ejs && ejs.length) {
      const sel = `<div class="md-ejbar"><span>Período que se explica:</span>${ejs.map(e => `<button data-e="${e}" class="${e === ej ? 'act' : ''}" ${e === 'm12' ? `title="12 meses móviles terminados en el mes elegido arriba"` : ''}>${ejL(e)}</button>`).join('')}</div>`;
      $('#md-ejbar').innerHTML = sel;
      $$('.md-ejbar button', app).forEach(b => b.onclick = () => { $$('.md-ejbar button', app).forEach(x => x.classList.toggle('act', x === b)); guardarEj(valEj(b.dataset.e)); alCambiar(valEj(b.dataset.e)); });
    }
    return { cuerpo, ej: ejs && ejs.length ? ej : null, cap: c, ejs };
  }
  const ligarIndice = root => $$('.md-ind a', root).forEach(a => a.onclick = () => { const s = document.getElementById(a.dataset.sec); if (s) s.scrollIntoView({ behavior: 'smooth', block: 'start' }); });

  /* barra de actualización: de cuándo son los datos del capítulo, cómo se recalcula solo y el botón para hacerlo ahora */
  const FUENTE_CAP = { 'manual': null, 'manual-macro': ['macro'], 'manual-balance': ['balance'], 'manual-remedicion': ['remedicion', 'macro'], 'manual-cobertura': ['macro', 'cobertura'],
    'manual-granos': ['granos'], 'manual-capital': ['capital'], 'manual-roic': ['roic'], 'manual-dinamica': ['dinamica'], 'manual-historia': null, 'manual-riesgo': ['riesgo'], 'manual-otras': ['otras'], 'manual-tablero': null };
  const fechaH = iso => iso ? iso.slice(8, 10) + '/' + iso.slice(5, 7) + '/' + iso.slice(0, 4) + ' ' + iso.slice(11, 16) : '–';
  async function barraActualizacion(cap) {
    const el = $('#md-act'); if (!el) return;
    let E;
    try { E = await CTX.api('/api/pentagono/manual/estado'); } catch (e) { el.innerHTML = ''; return; }
    const caps = FUENTE_CAP[cap] || Object.keys(E.capitulos || {});
    const fechas = caps.map(c => (E.capitulos[c] || {}).generado).filter(Boolean).sort();
    const venc = caps.filter(c => (E.vencidos || []).includes(c));
    el.innerHTML = `<span><b>Datos al ${fechaH(fechas[0])}</b>${fechas.length > 1 && fechas[0] !== fechas[fechas.length - 1] ? ' (algunos capítulos al ' + fechaH(fechas[fechas.length - 1]) + ')' : ''}` +
      `${venc.length ? ' · <span class="neg">hay fuentes más nuevas: se recalcula solo en menos de 30 minutos</span>' : ''}` +
      ` · se recalcula solo con cada mes cerrado${E.cierre_procesado ? ' (último procesado: ' + mes(E.cierre_procesado) + ')' : ''} y cuando cambian sus fuentes</span>` +
      (E.corriendo ? `<span class="md-act-run">Recalculando ${esc(E.capitulo || '')}…</span>` : `<button id="md-act-b">Recalcular ${FUENTE_CAP[cap] ? 'este capítulo' : 'todo el manual'}</button>`);
    el.title = E.regla || '';
    const b = $('#md-act-b');
    if (b) b.onclick = async () => {
      b.disabled = true; b.textContent = 'Recalculando…';
      try {
        await CTX.api('/api/pentagono/manual/recalcular', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ capitulos: FUENTE_CAP[cap] || undefined }) });
        const espera = async () => { const x = await CTX.api('/api/pentagono/manual/estado'); if (x.corriendo) { b.textContent = 'Recalculando ' + (x.capitulo || '') + '…'; setTimeout(espera, 4000); } else { Object.keys(CTX.S.cache).filter(k => k.startsWith('manual-')).forEach(k => delete CTX.S.cache[k]); location.reload(); } };
        setTimeout(espera, 3000);
      } catch (e) { b.textContent = 'No se pudo: ' + e.message; }
    };
  }
  async function datos(cap) { return CTX.cache('manual-' + cap, () => CTX.api('/api/pentagono/manual/' + cap)); }
  function recalc(btn, caps) {
    btn.onclick = async () => {
      btn.disabled = true; btn.textContent = 'Recalculando… (puede tardar unos minutos)';
      try { await CTX.api('/api/pentagono/manual/recalcular', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ capitulos: caps }) }); const espera = async () => { const x = await CTX.api('/api/pentagono/manual/estado'); if (x.corriendo) setTimeout(espera, 4000); else { caps.forEach(c => delete CTX.S.cache['manual-' + c]); location.reload(); } }; setTimeout(espera, 3000); }
      catch (e) { btn.textContent = 'No se pudo: ' + e.message; }
    };
  }

  // ================================================================== C0 · portada
  function vPortada(app) {
    const { cuerpo } = marcoCap(app, 'manual');
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 0</div>
      <h1 class="tit">La macro le cobra o le paga a DESAB por cada peso que tiene: este manual muestra cuánto, por qué y cómo cubrirse</h1>
      <p class="bajada">Inflación local y de EE. UU., devaluación, tasas en pesos y en dólares, riesgo país y Brasil entran en el activo, el pasivo y el patrimonio de DESAB, de ahí en el resultado, el ROIC, el WACC y el EVA. Cada capítulo lo explica con la teoría, lo mide en cada ejercicio con los datos de Clarion y A3, y termina en una fórmula corta para el tablero.</p>
      <div class="graf"><h3>Figura 0.1 · El recorrido del manual: de la macro a la decisión</h3><p class="sub">Cada caja es un capítulo; pasá el cursor para ver qué contiene. Flecha continua: causa o flujo de dinero. Flecha punteada: expectativa o valuación.</p><div id="md-d01" class="md-diag"></div></div>
      ${sec('c0-leer', 'Cómo leer', 'Cada capítulo responde una pregunta de la Dirección en cuatro pasos', 'Primero la teoría con su fórmula, después lo que pasó en el ejercicio que elijas arriba, después la exploración (sucursal, proveedor, cliente, cuenta y asiento) y al final la fórmula reducida que va al tablero.')}
      ${tabla(['Paso', 'Qué hay', 'Para qué'], [
        ['1 · Teoría', 'Tarjetas «Ec.» con cada símbolo definido; infografías con flechas', 'Entender el mecanismo sin depender del caso'],
        ['2 · En DESAB', 'Las cifras del ejercicio elegido, con su fórmula en el globo de cada marca', 'Ver cuánto pesó en DESAB y por qué'],
        ['3 · Explorar', 'Drill por sucursal, proveedor, cliente, cuenta, asiento y comprobante', 'Encontrar dónde se genera cada efecto'],
        ['4 · Fórmula reducida', 'Una o dos fórmulas simples con el último dato', 'Llevarlo al tablero y decidir']])}
      </section>
      ${sec('c0-glosario', 'Convención de cifras', 'Toda cifra dice su moneda, su escala y su período', 'Los porcentajes dicen su base y su período; los montos, si son un flujo del período o un saldo a una fecha.')}
      ${tabla(['Abreviatura', 'Significa'], [
        ['M', 'millones (USD 1,5 M = un millón quinientos mil dólares)'], ['USD · ARS', 'dólares estadounidenses · pesos argentinos (código ISO 4217)'],
        ['EJ26', 'ejercicio de DESAB de julio 2025 a junio 2026 (cierra el 30/06)'], ['TNA', 'tasa nominal anual: la que publica el BCRA; no se puede comparar con una inflación anual sin pasarla a TEA'],
        ['TEA', 'tasa efectiva anual: la TNA capitalizada al plazo de la operación'], ['pp', 'puntos porcentuales (diferencia entre dos tasas)'],
        ['E', 'tipo de cambio en ARS por USD; E₀ al inicio, E₁ al final'], ['d · δ', 'devaluación: d = E₁/E₀ − 1 medida en pesos; δ = 1 − E₀/E₁ medida en dólares'],
        ['π_AR · π_US', 'inflación de Argentina (IPC INDEC) y de EE. UU. (CPI-U)'], ['Δq', 'variación del tipo de cambio real: (1 + d)(1 + π_US)/(1 + π_AR) − 1; positiva = el peso se depreció en términos reales'],
        ['N', 'posición monetaria neta en pesos: lo que DESAB tiene en pesos (caja, cheques, clientes en pesos) menos lo que debe en pesos']])}
      </section>
      ${sec('c0-caps', 'Índice', 'Trece capítulos, entregados por etapas', 'Los capítulos en gris se suman en las próximas entregas.')}
      ${tabla(['N.º', 'Capítulo', 'Estado'], CAPS.map(x => ({ c: [x.n, x.ok ? `<a href="#/${x.id}">${x.t}</a>` : x.t, x.ok ? 'disponible' : 'próxima entrega'] })))}
      </section>`;
    diagrama('md-d01', {
      alto: 470, titulo: 'Recorrido del manual', nodos: [
        { id: 'mac', x: 20, y: 40, w: 200, h: 84, t: 'Macro', s: 'inflación AR y EE. UU.\ndevaluación · tasas · EMBI', tipo: 'riesgo', tip: '<b>Capítulo 1.</b> Qué índice usar para cada variable, de dónde sale, si es nominal o efectiva y a qué plazo.' },
        { id: 'exp', x: 20, y: 200, w: 200, h: 70, t: 'Expectativas', s: 'REM · dólar futuro A3', tipo: 'riesgo', tip: '<b>Capítulos 1 y 4.</b> La devaluación esperada a una fecha: REM del BCRA y la tasa implícita del dólar futuro de A3.' },
        { id: 'bra', x: 20, y: 340, w: 200, h: 60, t: 'Brasil y el mundo', s: 'real · granos · insumos', tipo: 'riesgo', tip: '<b>Capítulos 1 y 11.</b> Cómo presiona una devaluación de Brasil aunque DESAB no le venda.' },
        { id: 'bal', x: 300, y: 40, w: 210, h: 100, t: 'Balance en partida doble', s: 'activo · pasivo · PN\npor moneda y con o sin IVA', tipo: 'act', tip: '<b>Capítulo 2.</b> Qué rubros son monetarios, en qué moneda están y qué les hace la devaluación y la inflación.' },
        { id: 'res', x: 300, y: 200, w: 210, h: 90, t: 'Resultado', s: 'diferencia de cambio · RECPAM\ntenencia · intereses en pesos', tipo: 'act', tip: '<b>Capítulo 3.</b> La remedición en pesos, el espejo con la tenencia y lo que de verdad se pierde en dólares.' },
        { id: 'gra', x: 300, y: 340, w: 210, h: 60, t: 'Granos, canje y cosecha', s: 'cuándo se fija y cuándo se cobra', tipo: 'act', tip: '<b>Capítulo 5.</b> Quintales o dólares, plazo hasta el pago, stock hasta la cosecha y futuro vendido.' },
        { id: 'roi', x: 590, y: 60, w: 180, h: 80, t: 'ROIC · WACC', s: 'capital con IVA · Ke · Kd\nproveedores con y sin costo', tipo: 'act', tip: '<b>Capítulos 6 y 7.</b> Capital empleado en USD y en días, la posición de IVA y el costo de cada fuente.' },
        { id: 'eva', x: 590, y: 210, w: 180, h: 80, t: 'EVA · RONIC', s: 'margen · momentum\nrepetible y prestado', tipo: 'act', tip: '<b>Capítulo 8.</b> Si el capital nuevo crea valor y si DESAB acelera.' },
        { id: 'val', x: 830, y: 130, w: 150, h: 90, t: 'Valor y solvencia', s: 'Monte Carlo · caja', tipo: 'res', tip: '<b>Capítulos 9 y 10.</b> La historia de cada ejercicio, el riesgo y el funcionamiento óptimo.' },
        { id: 'dec', x: 830, y: 320, w: 150, h: 80, t: 'Decisión', s: 'cubrir · operar\ntablero', tipo: 'res', tip: '<b>Capítulos 4 y 12.</b> Qué operación hacer en cada escenario y las fórmulas reducidas del tablero.' }],
      flechas: [{ de: 'mac', a: 'bal', t: 'valúa saldos' }, { de: 'mac', a: 'res', t: 'remide' }, { de: 'exp', a: 'dec', t: 'precio de cubrirse', punt: true, curva: 120 }, { de: 'bra', a: 'gra', t: 'precio del grano', punt: true },
        { de: 'bal', a: 'res', t: 'posición × variación' }, { de: 'bal', a: 'roi', t: 'capital' }, { de: 'res', a: 'roi', t: 'NOPAT' }, { de: 'gra', a: 'res', t: 'margen y plazo' },
        { de: 'roi', a: 'eva', t: 'spread × capital' }, { de: 'eva', a: 'val', t: 'VP del EVA' }, { de: 'val', a: 'dec', t: 'riesgo' }, { de: 'exp', a: 'mac', t: 'anticipa', punt: true }]
    });
  }

  // ================================================================== C1 · macro
  async function vMacro(app) {
    const D = await datos('macro');
    const E = D.ejercicios, ejs = E.map(x => x.ej);
    const M = D.meses;
    let ref = marcoCap(app, 'manual-macro', ejs, e => pintarEj(e));
    const cuerpo = ref.cuerpo;
    const ult = [...M].reverse().find(m => m.tasa_pesos_tna != null) || {};
    const ultRem = [...M].reverse().find(m => m.rem_tc_12m != null) || {};
    const tea = t => t == null ? null : Math.pow(1 + t * 30 / 365, 365 / 30) - 1;
    const teaN = (t, n) => Math.pow(1 + t * n / 365, 365 / n) - 1;
    const ultEmbi = [...M].reverse().find(m => m.embi_pb != null) || {};
    const ultTb = [...M].reverse().find(m => m.tb3 != null) || {};
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 1 · Parte I · La macro</div>
      <h1 class="tit">Siete números explican casi todo lo que la macro le hace a DESAB, y cada uno tiene un índice y una fuente que no se pueden cambiar</h1>
      <p class="bajada">Devaluación, inflación local, inflación de EE. UU., tasa en pesos, tasa en dólares, riesgo país y la devaluación esperada. Las tasas que publica el BCRA son nominales a 30 días: hay que pasarlas a efectivas antes de compararlas con una inflación o una devaluación anual. Hoy la TAMAR es ${pc(ult.tasa_pesos_tna)} TNA, que equivale a ${pc(tea(ult.tasa_pesos_tna))} TEA (${mes(ult.ym)}).</p>
      ${indice([['c1-fuentes', 'De dónde sale cada dato'], ['c1-tasas', 'Nominal y efectiva'], ['c1-paridades', 'Las cuatro paridades'], ['c1-embi', 'Riesgo país y pesos'], ['c1-brasil', 'Brasil'], ['c1-ej', 'El ejercicio elegido'], ['c1-pelicula', 'La película'], ['c1-lab', 'Laboratorio con DESAB'], ['c1-futuro', 'Dólar futuro integrado'], ['c1-reducida', 'Fórmula reducida']])}

      ${sec('c1-fuentes', '1.1 · Fuentes', 'Para cada variable hay un índice correcto, y usar otro cambia la conclusión', 'La tabla dice qué índice usar, de dónde sale, si la tasa es nominal o efectiva y a qué plazo. Es la tabla «En la práctica» del libro.')}
      ${tabla(['Variable', 'Índice que se usa', 'De dónde se saca', 'Moneda y forma', 'Plazo'], [
        ['Inflación local', 'IPC nacional nivel general (INDEC). Para los estados contables RT 54: índice FACPCE (IPC empalmado con IPIM)', 'BCRA, API v4.0, variable 27 · FACPCE Res. JG 539/18', 'ARS · variación mensual', 'mes'],
        ['Inflación de EE. UU.', 'CPI-U (todos los consumidores urbanos)', 'BLS · FRED CPIAUCSL', 'USD · variación mensual', 'mes'],
        ['Tipo de cambio para valuar al cierre', 'A3500 (mayorista de referencia) del último día hábil; DESAB usa la mediana de sus cotizaciones de los últimos 7 días', 'BCRA, Comunicación A 3500 · Clarion', 'ARS por USD', 'día'],
        ['Devaluación esperada a una fecha', 'REM: mediana del dólar esperado a 12 meses y a fin de cada año · tasa implícita del dólar futuro DLR de A3 para cada vencimiento', 'Excel histórico del REM en bcra.gob.ar (no está en la API) · A3 Mercados (ajustes diarios)', 'ARS por USD esperado · TNA implícita', '1 a 18 meses'],
        ['Tasa en pesos', 'TAMAR bancos privados (desde oct-24) o BADLAR bancos privados; LECAP o BONCAP para plazos de 3 a 12 meses; caución para días', 'BCRA variables 44 y 7 · BYMA', 'ARS · <b>TNA</b> (nominal)', '30–35 días'],
        ['Tasa en dólares sin riesgo', 'Letra del Tesoro de EE. UU. a 3 meses (o SOFR); bono a 10 años para el WACC', 'FRED DTB3 y DGS10', 'USD · tasa anual', '3 meses · 10 años'],
        ['Riesgo país', 'EMBI Argentina de JP Morgan', 'ArgentinaDatos (fuente pública diaria)', '<b>USD</b> · puntos básicos sobre el Tesoro', 'duración de los bonos'],
        ['Tipo de cambio real', 'ITCRM del BCRA y el bilateral con Brasil y con EE. UU.', 'BCRA, ITCRMSerie.xlsx', 'índice 17-12-15 = 100', 'día'],
        ['Brasil', 'Reales por dólar y el ITCR bilateral con Brasil', 'FRED DEXBZUS · BCRA', 'BRL por USD · índice', 'día']])}
      ${rec('cfo', 'Nota para el CFO · Comparar iguales', `<p>Una tasa en pesos sólo se compara con una inflación o una devaluación si las dos están en la misma forma (efectiva), al mismo plazo y en la misma moneda. La TNA de 30 días del BCRA subestima el rendimiento anual: con 24,5 % TNA la TEA es ${pc(teaN(0.245, 30))}. Y el EMBI es una sobretasa en <b>dólares</b>: no se suma a una tasa en pesos sin pasar por la devaluación esperada (sección 1.4).</p>`)}
      </section>

      ${sec('c1-tasas', '1.2 · Nominal y efectiva', 'El BCRA publica tasas nominales anuales; lo que gana o paga DESAB es la efectiva al plazo de la operación', 'Una TNA es una convención para expresar una tasa de un plazo corto en términos anuales sin capitalizar. Para llevarla a efectiva se capitaliza tantas veces como plazos entran en el año.')}
      ${ec('1.1', 'De nominal a efectiva', 'TEA = (1 + TNA × n ÷ 365)<sup>365 ÷ n</sup> − 1', [['TNA', 'tasa nominal anual publicada (TAMAR, BADLAR, plazo fijo, tasa implícita del futuro)'], ['n', 'días del plazo al que se pactó (30 para un plazo fijo, los días al vencimiento para un futuro o una LECAP)'], ['TEA', 'tasa efectiva anual: lo que rinde un peso reinvertido durante un año']],
        `TAMAR de ${mes(ult.ym)}: ${pc(ult.tasa_pesos_tna)} TNA → (1 + ${nf(ult.tasa_pesos_tna, 4)} × 30/365)<sup>12,17</sup> − 1 = <b>${pc(tea(ult.tasa_pesos_tna))} TEA</b>.`)}
      ${ec('1.2', 'Tasa efectiva de un período', 'i<sub>n</sub> = (1 + TEA)<sup>n ÷ 365</sup> − 1 = TNA × n ÷ 365 (si la TNA es de ese mismo plazo)', [['i<sub>n</sub>', 'lo que se gana en n días'], ['n', 'días']], `en 90 días a la TAMAR de hoy: ${pc(Math.pow(1 + tea(ult.tasa_pesos_tna), 90 / 365) - 1, 2)} efectivo.`)}
      <div class="r2">${graf('md-tna', `Figura 1.1 · La misma tasa nominal rinde más cuanto más corto el plazo de capitalización`, 'TEA según el plazo de la TNA, con la TAMAR de ' + mes(ult.ym) + ' · % anual', 'Fuente: Ec. 1.1 con la TAMAR del BCRA.')}
      ${graf('md-tasas', 'Figura 1.2 · TAMAR y BADLAR como TNA y como TEA', 'Promedio del mes · % anual · BADLAR desde jul-14, TAMAR desde oct-24', 'Fuente: BCRA, API v4.0 (variables 7 y 44); TEA por Ec. 1.1 con n = 30.')}</div>
      </section>

      ${sec('c1-paridades', '1.3 · Las cuatro paridades', 'Inflación, devaluación y tasas están atadas por cuatro relaciones; cuando una se rompe, alguien gana y alguien pierde', 'Son las condiciones de paridad de las finanzas internacionales (Moffett, Fundamentals of Multinational Finance, cap. 6). En equilibrio se cumplen todas a la vez; en Argentina se rompen seguido, y esa ruptura es la renta o la pérdida de la macro.')}
      <div class="graf"><h3>Figura 1.3 · Cómo se conectan inflación, tasas y tipo de cambio</h3><p class="sub">Pasá el cursor por cada caja. Flecha continua: relación que el mercado arbitra (se cumple casi siempre). Punteada: relación de expectativas (se cumple en promedio, no cada año).</p><div id="md-d13" class="md-diag"></div></div>
      ${ec('1.3', 'Fisher (tasa real)', '(1 + i) = (1 + r) × (1 + π)', [['i', 'tasa nominal efectiva (TEA)'], ['r', 'tasa real: lo que gana el ahorrista por encima de la inflación'], ['π', 'inflación esperada del mismo plazo']], E.length ? `en ${ejL(E[E.length - 2].ej)} la tasa en pesos capitalizada fue ${pc(E[E.length - 2].tasa_pesos)} y la inflación ${pc(E[E.length - 2].infl_ar)}: tasa real ${pcs(E[E.length - 2].tasa_real_pesos)}.` : '')}
      ${ec('1.4', 'Paridad del poder adquisitivo (relativa)', '(1 + d) = (1 + π<sub>AR</sub>) ÷ (1 + π<sub>US</sub>) × (1 + Δq)', [['d', 'devaluación del período: E₁ ÷ E₀ − 1'], ['π<sub>AR</sub>, π<sub>US</sub>', 'inflación de Argentina y de EE. UU. del mismo período'], ['Δq', 'cambio del tipo de cambio real. Si Δq = 0 se cumple la paridad; Δq > 0: el peso se depreció en términos reales; Δq < 0: se apreció']], '')}
      ${ec('1.5', 'Paridad cubierta de tasas (precio del futuro)', 'F ÷ S = (1 + i<sub>ARS</sub> × n ÷ 365) ÷ (1 + i<sub>USD</sub> × n ÷ 360)', [['F', 'precio del dólar futuro a n días'], ['S', 'dólar de hoy (A3500)'], ['i<sub>ARS</sub>', 'tasa en pesos al plazo (en A3 se publica como «tasa implícita», TNA)'], ['i<sub>USD</sub>', 'tasa en dólares al plazo (SOFR o letra del Tesoro de EE. UU., que se publican sobre 360)']], 'la usa el capítulo 4 para saber cuánto cuesta cubrirse.')}
      ${rec('cfo', 'Nota para el CFO · Por qué 365 arriba y 360 abajo', `<p>La base de días no la elige el modelo: viene con la tasa. El mercado en pesos (BADLAR, TAMAR, plazo fijo, caución, LECAP, tasa implícita de A3) publica TNA sobre 365 días; el mercado de dinero en dólares (SOFR, letras del Tesoro, eurodólares) publica sobre 360. Cada término tiene que reproducir lo que de verdad paga ese depósito en n días, y por eso cada uno lleva su base. Usar la misma en los dos es lo que distorsiona.</p>
      ${tabla(['Con S = 1.000, n = 90 días, i<sub>ARS</sub> = 30 % e i<sub>USD</sub> = 4,5 %', 'F', 'Diferencia'], [
        ['<b>Correcto</b>: pesos sobre 365, dólares sobre 360', '<b>1.062,02</b>', '–'],
        ['Dólares sobre 365 por error', '1.062,19', '+0,16 $ por USD · ≈ 0,06 pp anual'],
        ['Pesos sobre 360 por error', '1.063,04', '+1,02 $ por USD · ≈ 0,4 pp anual']])}
      <p>El error en la base del peso pesa más porque el factor 365 ÷ 360 (1,4 %) se aplica sobre una tasa alta. Ojo con el origen de i<sub>USD</sub>: si es un plazo fijo o un préstamo en dólares de un banco argentino, se publica como TNA sobre 365 y ese término también lleva 365. La salida sin ambigüedad es pasar las dos tasas a efectivas del período, cada una con su convención: F ÷ S = (1 + r<sub>ARS,n</sub>) ÷ (1 + r<sub>USD,n</sub>).</p>`)}
      ${ec('1.6', 'Fisher internacional (lo que se espera)', 'E[d] ≈ i<sub>ARS</sub> − i<sub>USD</sub> − prima cambiaria', [['E[d]', 'devaluación esperada (REM)'], ['prima', 'lo que cobra el mercado por cargar el riesgo de la devaluación']], 'si la devaluación esperada del REM es mayor que la que implica la tasa, el mercado cobra poco por cubrirse.')}
      </section>

      ${sec('c1-embi', '1.4 · Riesgo país y pesos', 'El EMBI es una sobretasa en dólares: para compararlo con una tasa en pesos hay que sumarle la devaluación esperada', 'El EMBI mide cuánto más que el Tesoro de EE. UU. pagan los bonos argentinos en dólares. Es riesgo de crédito del Estado en USD, no riesgo cambiario.')}
      ${ec('1.7', 'Tasa en dólares de Argentina', 'r<sub>USD,AR</sub> = rf + EMBI', [['rf', 'letra o bono del Tesoro de EE. UU. del mismo plazo'], ['EMBI', 'puntos básicos ÷ 10.000']], `${mes(ultEmbi.ym)}: rf ${pc(ultTb.tb3, 2)} + EMBI ${nf(ultEmbi.embi_pb, 0)} pb = <b>${pc((ultTb.tb3 || 0) + (ultEmbi.embi_pb || 0) / 1e4, 2)}</b> en dólares.`)}
      ${ec('1.8', 'Llevarla a pesos', '(1 + i<sub>ARS</sub>) = (1 + rf + EMBI) × (1 + E[d]) × (1 + prima)  ⇒  E[d] + prima ≈ (1 + i<sub>ARS</sub>) ÷ (1 + rf + EMBI) − 1', [['i<sub>ARS</sub>', 'tasa en pesos efectiva (TEA)'], ['E[d]', 'devaluación esperada'], ['prima', 'prima de riesgo cambiario']],
        `con la TAMAR (${pc(tea(ult.tasa_pesos_tna))} TEA) y ${pc((ultTb.tb3 || 0) + (ultEmbi.embi_pb || 0) / 1e4, 1)} en dólares, la tasa en pesos «paga» una devaluación de hasta ${pc((1 + tea(ult.tasa_pesos_tna)) / (1 + (ultTb.tb3 || 0) + (ultEmbi.embi_pb || 0) / 1e4) - 1)} a un año. El REM espera ${pc(ultRem.rem_dev_12m)} (${mes(ultRem.ym)}).`)}
      ${rec('alerta', 'Tres advertencias', `<ol><li>El EMBI es riesgo del Estado en dólares; la TAMAR es riesgo de los bancos en pesos. Restar el EMBI completo es una aproximación.</li><li>Otra forma más limpia: restar la tasa de plazo fijo en dólares local, que ya trae el riesgo argentino. Da una devaluación implícita más alta.</li><li>La prima cambiaria sólo se aísla con el REM: la diferencia entre lo que «paga» la tasa y lo que espera el REM es la prima.</li></ol>`)}
      <div class="r2">${graf('md-embi', 'Figura 1.4 · Riesgo país (EMBI)', 'Puntos básicos sobre el Tesoro de EE. UU. · promedio del mes', 'Fuente: JP Morgan vía ArgentinaDatos.')}
      ${graf('md-rem', 'Figura 1.5 · Devaluación esperada por el REM a 12 meses y la que se dio después', 'Encuesta de cada fin de mes contra la devaluación real de los 12 meses siguientes · %', 'Fuente: REM del BCRA (mediana) y dólar mayorista A3500 o TC de cierre de DESAB.')}</div>
      </section>

      ${sec('c1-brasil', '1.5 · Brasil', 'Una devaluación de Brasil le llega a DESAB aunque no le venda nada a Brasil', 'Brasil es el principal socio comercial y el competidor más grande de la Argentina en soja, maíz y maquinaria. Cuando el real se devalúa, el tipo de cambio real bilateral de la Argentina se aprecia, y eso viaja por cuatro canales.')}
      <div class="graf"><h3>Figura 1.6 · Los cuatro canales por los que el real llega a DESAB</h3><p class="sub">Continua: efecto directo sobre precios y volumen. Punteada: efecto sobre expectativas y política cambiaria.</p><div id="md-d16" class="md-diag"></div></div>
      ${graf('md-brasil', 'Figura 1.7 · Tipo de cambio real multilateral y bilateral con Brasil y con EE. UU.', 'Índice BCRA, base 17-12-15 = 100 · último dato del mes · más alto = peso más barato', 'Fuente: BCRA, ITCRMSerie.xlsx.')}
      </section>

      ${sec('c1-ej', '1.6 · El ejercicio elegido', '<span id="c1-ej-tit"></span>', '')}
      <div class="kpis k4" id="c1-kpis"></div>
      <div class="r2">${graf('md-c1-dev', 'Figura 1.8 · De dónde vino la devaluación del ejercicio', 'Aporte de cada término de la Ec. 1.4 · % del dólar de inicio', 'Fuente: TC de cierre de DESAB, IPC INDEC y CPI-U. La interacción es el producto cruzado de los términos.')}
      ${graf('md-c1-carry', 'Figura 1.9 · Cuánto rindió en dólares tener pesos a tasa', 'Tasa en pesos capitalizada mes a mes contra la devaluación · %', 'Fuente: BADLAR o TAMAR (Ec. 1.1, n = 30) y TC de cierre de DESAB.')}</div>
      <p class="md-lectura" id="c1-lectura"></p>
      </section>

      ${sec('c1-pelicula', '1.7 · La película', 'Desde 2010 el peso rindió en dólares cuando la tasa le ganó a la devaluación, y perdió en cada salto cambiario', 'La cinta verde son los ejercicios en que tener pesos a tasa le ganó a la devaluación; la roja, los que perdió. Tocá una barra de la tabla para elegir ese ejercicio.')}
      ${graf('md-c1-cinta', 'Figura 1.10 · Tasa en pesos contra devaluación, por ejercicio', 'Tasa efectiva capitalizada del ejercicio y devaluación jun a jun · %', 'Fuente: BADLAR (TAMAR desde oct-24) y TC de cierre de DESAB. Antes de jul-14 no hay BADLAR en la base.', 'alto')}
      ${graf('md-c1-q', 'Figura 1.11 · Devaluación, inflación local y tipo de cambio real por ejercicio', 'Variación del ejercicio · %', 'Fuente: TC de cierre de DESAB, IPC INDEC, CPI-U.')}
      <div id="c1-tabla"></div>
      </section>

      ${sec('c1-lab', '1.8 · Laboratorio', 'Cada variable entra en una o más fórmulas: tocá una y se ve hasta dónde llega, con los números de DESAB del período', 'Elegí un ejercicio o, dentro del ejercicio en curso, un mes. Los valores de partida son los observados; movelos para ver qué pasaría si fueran otros. Todas las tasas están expresadas «del período» (no anualizadas), para que se puedan comparar con la devaluación y la inflación del mismo lapso.')}
      <div class="md-lab" id="lab">
        <div class="md-lab-per" id="lab-per"></div>
        <div class="md-lab-vars" id="lab-vars"></div>
        <div class="md-lab-op"><label><input type="checkbox" id="lab-fisher"> Fisher: al mover una inflación, mover también la tasa nominal y dejar fija la tasa real</label><button id="lab-reset">Volver a lo observado</button><span id="lab-foco-t" class="md-lab-foco"></span></div>
        <div class="graf"><h3>Figura 1.12 · Las paridades con los números del período</h3><p class="sub" id="lab-sub"></p><div id="md-lab-d" class="md-diag"></div></div>
        <div class="md-lab-ecs" id="lab-ecs"></div>
        <div class="graf"><h3>Figura 1.13 · Dónde influye cada variable</h3><p class="sub">Cuánto cambia cada resultado si la variable sube 1 punto (el EMBI, 100 pb) con todo lo demás igual · pp del período; DESAB en USD M. Tocá una fila para marcar su recorrido en el diagrama.</p><div id="lab-mat"></div></div>
        <div class="r2">${graf('md-lab-desab', 'Figura 1.14 · Lo que la macro del período le hizo a la posición monetaria de DESAB', 'Aporte de cada variable · USD M del período', 'Fuente: posición monetaria neta en pesos y en dólares de DESAB (capítulo 2, método temporal sobre Clarion) y macro del capítulo. Estimación por fórmula; la remedición asentada está al lado.')}
        <div><div class="kpis k2" id="lab-kpis"></div><p class="md-lectura" id="lab-lectura"></p></div></div>
        <div class="r2">${graf('md-lab-ejs', 'Figura 1.15 · El mismo cálculo, ejercicio por ejercicio', 'USD M · barras: aporte de cada variable; línea: total · tocá un ejercicio para elegirlo', 'Fuente: posición monetaria de DESAB y macro del capítulo.')}
        ${graf('md-lab-meses', 'Figura 1.16 · El ejercicio en curso, mes por mes', 'USD M · tocá un mes para elegirlo', 'Fuente: posición monetaria de DESAB del cierre del mes anterior y macro del mes.')}</div>
      </div>
      </section>

      ${sec('c1-futuro', '1.9 · Dólar futuro integrado', 'Una sola fórmula pone las cinco variables en el precio del dólar a n días, y separa lo que cobra el mercado de lo que espera', 'La paridad cubierta (Ec. 1.5) dice que el futuro sale de dos tasas. Si cada tasa se abre con Fisher en tasa real e inflación, y a la tasa en dólares se le suma el riesgo país, el precio del futuro queda escrito con las cinco variables. Lo que el mercado paga por encima de esa cuenta es la prima.')}
      <div id="lab-ec19"></div>
      <div class="md-lab-vars" id="fut-vars"></div>
      <div class="md-lab-op"><span>Punto de partida:</span><button id="fut-hoy" class="act">Hoy</button><button id="fut-per">Inicio del período elegido arriba</button><label><input type="checkbox" id="fut-fisher"> Fisher: mover la inflación mueve la tasa nominal</label><button id="fut-reset">Volver a lo observado</button></div>
      <div class="r2">${graf('md-fut-casc', 'Figura 1.17 · Del dólar de hoy al futuro, variable por variable', 'ARS por USD que suma o resta cada término de la Ec. 1.9 · el total es F − S', 'Reparto por logaritmos: cada término aporta su ln(1 + x) × n ÷ 365.')}
      ${graf('md-fut-bar', 'Figura 1.18 · Seis maneras de mirar el dólar a n días', 'ARS por USD', 'Fuente: Ec. 1.9; REM del BCRA (mediana); ajuste de A3 Mercados del contrato DLR más cercano al plazo; dólar de cierre de DESAB.')}</div>
      <div id="fut-sens"></div>
      ${rec('cfo', 'Nota para el CFO · Cómo leer la Ec. 1.9', `<p><b>θ = 0</b> es la paridad cubierta con el Tesoro de EE. UU.: el piso teórico del futuro. <b>θ = 1</b> es el «dólar de indiferencia»: si el dólar termina por encima, tener pesos a tasa perdió contra un activo argentino en dólares. Lo que paga A3 por encima del θ = 1 es la prima de plazo y de riesgo cambiario que cobra el mercado; si el REM queda por debajo del futuro, cubrirse es caro (capítulo 4).</p><p>Sin Fisher, las inflaciones no mueven el futuro: el precio sólo ve tasas. La inflación entra a través de la tasa nominal, y por eso la casilla «Fisher» muestra el canal completo.</p>`)}
      </section>

      ${sec('c1-reducida', '1.10 · Fórmula reducida', 'Para el tablero alcanzan dos fórmulas', '')}
      ${rec('especial', 'Fórmulas para el tablero', `<p class="md-f">Rendimiento en dólares de tener pesos ≈ r<sub>real</sub> + π<sub>US</sub> − Δq</p><p class="md-f">Devaluación que paga la tasa ≈ (1 + TEA<sub>ARS</sub>) ÷ (1 + rf + EMBI) − 1, contra la del REM</p><p>Si la primera da positiva, los pesos a tasa le ganan al dólar. Si la devaluación que espera el REM supera la que paga la tasa, los pesos pierden y conviene cubrirse (capítulo 4).</p>`)}
      </section>`;
    ligarIndice(cuerpo);

    // Figura 1.1: TEA por plazo
    const plazos = [1, 7, 30, 60, 90, 180, 365];
    G.barras('#md-tna', { cats: plazos.map(n => n + ' d'), series: [{ n: 'TEA', d: plazos.map(n => teaN(ult.tasa_pesos_tna, n)), color: G.C.s[0], tips: plazos.map(n => G.tTip(`Capitaliza cada ${n} días`, [['TNA', pc(ult.tasa_pesos_tna, 2)], ['Operación', `(1 + ${nf(ult.tasa_pesos_tna, 4)} × ${n}/365)^(365/${n}) − 1`], ['TEA', pc(teaN(ult.tasa_pesos_tna, n), 2)]])) }] }, { unidad: 'p', medida: 'TEA según el plazo', periodo: mes(ult.ym) });
    const mT = M.filter(m => m.badlar_tna != null || m.tamar_tna != null);
    G.lineas('#md-tasas', { x: mT.map(m => m.ym), series: [{ n: 'BADLAR TNA', d: mT.map(m => m.badlar_tna), color: G.C.s[3] }, { n: 'TAMAR TNA', d: mT.map(m => m.tamar_tna), color: G.C.s[0] },
      { n: 'TEA de la tasa de referencia', d: mT.map(m => m.tasa_pesos_tea), color: G.C.s[2], punteada: true }] }, { unidad: 'p', xFmt: G.F.mes });
    diagrama('md-d13', {
      alto: 430, titulo: 'Paridades', nodos: [
        { id: 'iars', x: 40, y: 40, w: 190, h: 66, t: 'Tasa en pesos i_ARS', s: 'TAMAR, LECAP (TEA)', tipo: 'act', tip: 'Lo que rinde un peso a plazo. El BCRA publica TNA: pasarla a TEA (Ec. 1.1).' },
        { id: 'pAR', x: 40, y: 300, w: 190, h: 66, t: 'Inflación local π_AR', s: 'IPC INDEC', tipo: 'act', tip: 'Variación del IPC nacional. Para RT 54: índice FACPCE.' },
        { id: 'iusd', x: 770, y: 40, w: 190, h: 66, t: 'Tasa en dólares i_USD', s: 'Tesoro EE. UU. + EMBI', tipo: 'act', tip: 'Tasa libre de riesgo de EE. UU. más el EMBI si se trata de un deudor argentino en dólares.' },
        { id: 'pUS', x: 770, y: 300, w: 190, h: 66, t: 'Inflación EE. UU. π_US', s: 'CPI-U', tipo: 'act', tip: 'La inflación del dólar: un dólar de hoy compra menos que uno de hace un año.' },
        { id: 'd', x: 400, y: 300, w: 200, h: 66, t: 'Devaluación d', s: 'E₁ ÷ E₀ − 1', tipo: 'res', tip: 'Lo que subió el dólar en pesos en el período.' },
        { id: 'F', x: 400, y: 40, w: 200, h: 66, t: 'Dólar futuro F ÷ S', s: 'tasa implícita A3', tipo: 'res', tip: 'El precio del futuro sale de las tasas (paridad cubierta). No es un pronóstico: es el costo de cubrirse.' },
        { id: 'q', x: 400, y: 175, w: 200, h: 60, t: 'Tipo de cambio real Δq', s: 'lo que no explica la inflación', tipo: 'riesgo', tip: 'La parte de la devaluación que no compensa la diferencia de inflación. Es la renta o la pérdida de la macro.' }],
      flechas: [{ de: 'iars', a: 'F', t: 'paridad cubierta (Ec. 1.5)' }, { de: 'iusd', a: 'F', t: '' }, { de: 'pAR', a: 'd', t: 'PPP (Ec. 1.4)' }, { de: 'pUS', a: 'd', t: '' },
        { de: 'q', a: 'd', t: 'Δq', dx: 24 }, { de: 'pAR', a: 'iars', t: 'Fisher (Ec. 1.3)', dx: -60 }, { de: 'pUS', a: 'iusd', t: 'Fisher', dx: 40 }, { de: 'F', a: 'd', t: 'Fisher internacional (Ec. 1.6)', punt: true, curva: 160 }]
    });
    const mE = M.filter(m => m.embi_pb != null && m.ym >= '2010-07');
    G.lineas('#md-embi', { x: mE.map(m => m.ym), series: [{ n: 'EMBI', d: mE.map(m => m.embi_pb), color: G.C.s[4] }] }, { unidad: 'n', xFmt: G.F.mes, medida: 'EMBI Argentina' });
    // REM esperado contra la devaluación que se dio 12 meses después
    const idx = {}; M.forEach((m, i) => idx[m.ym] = i);
    const mR = M.filter(m => m.rem_dev_12m != null);
    const realDespues = mR.map(m => { const j = idx[m.ym] + 12; const a = M[idx[m.ym]], b = M[j]; const s0 = a.a3500 || a.tc_cierre, s1 = b ? (b.a3500 || b.tc_cierre) : null; return s1 ? s1 / s0 - 1 : null; });
    G.lineas('#md-rem', { x: mR.map(m => m.ym), series: [{ n: 'REM: esperada a 12 meses', d: mR.map(m => m.rem_dev_12m), color: G.C.s[0], punteada: true }, { n: 'Real de los 12 meses siguientes', d: realDespues, color: G.C.real }] },
      { unidad: 'p', xFmt: G.F.mes, tip: i => G.tTip('Encuesta de ' + mes(mR[i].ym), [['Dólar esperado a 12 meses', tc(mR[i].rem_tc_12m)], ['Devaluación esperada', pc(mR[i].rem_dev_12m)], ['Devaluación real después', pc(realDespues[i])], ['Error del REM', realDespues[i] == null ? 'todavía no se sabe' : pp(realDespues[i] - mR[i].rem_dev_12m)]]) });
    diagrama('md-d16', {
      alto: 400, titulo: 'Canales de Brasil', nodos: [
        { id: 'brl', x: 20, y: 160, w: 190, h: 76, t: 'Brasil devalúa', s: 'sube BRL por USD', tipo: 'riesgo', tip: 'El real pierde valor contra el dólar. El tipo de cambio real bilateral de la Argentina con Brasil cae (el peso se encarece frente al real).' },
        { id: 'gr', x: 320, y: 20, w: 230, h: 70, t: 'Granos', s: 'el productor brasileño vende más barato', tipo: 'act', tip: 'Brasil compite en soja y maíz: con el real débil ofrece más barato en dólares y presiona las primas FOB de Rosario. Baja el ingreso del productor argentino y su poder de compra de insumos.' },
        { id: 'in', x: 320, y: 120, w: 230, h: 70, t: 'Insumos y maquinaria', s: 'importados de Brasil más baratos', tipo: 'act', tip: 'Fitosanitarios, fertilizantes, repuestos y maquinaria brasileños bajan de precio en dólares: compiten con lo que vende DESAB y con sus proveedores.' },
        { id: 'de', x: 320, y: 220, w: 230, h: 70, t: 'Demanda de Brasil', s: 'menos compras a la Argentina', tipo: 'act', tip: 'Brasil compra menos manufacturas y alimentos argentinos: baja la actividad y la cobranza en la zona industrial.' },
        { id: 'ex', x: 320, y: 320, w: 230, h: 60, t: 'Expectativas en Argentina', s: 'presión para devaluar', tipo: 'riesgo', tip: 'Con el peso caro frente al real, el mercado espera una corrección: sube la devaluación esperada (REM y futuro) y la tasa en pesos.' },
        { id: 'ds', x: 680, y: 160, w: 280, h: 90, t: 'DESAB', s: 'menos volumen y margen del productor\nmás tasa y más riesgo de saldos en pesos', tipo: 'res', tip: 'El efecto neto llega por el productor (menos ingreso, menos compra, más mora) y por la macro local (devaluación esperada y tasa). Capítulo 11.' }],
      flechas: [{ de: 'brl', a: 'gr', t: 'precio' }, { de: 'brl', a: 'in', t: 'competencia' }, { de: 'brl', a: 'de', t: 'volumen' }, { de: 'brl', a: 'ex', t: 'tipo de cambio real', punt: true },
        { de: 'gr', a: 'ds', t: '' }, { de: 'in', a: 'ds', t: '' }, { de: 'de', a: 'ds', t: '' }, { de: 'ex', a: 'ds', t: 'tasa y devaluación', punt: true }]
    });
    const mB = M.filter(m => m.itcrm != null);
    G.lineas('#md-brasil', { x: mB.map(m => m.ym), series: [{ n: 'Multilateral', d: mB.map(m => m.itcrm), color: G.C.real }, { n: 'Con Brasil', d: mB.map(m => m.itcrb_brasil), color: G.C.s[2] }, { n: 'Con EE. UU.', d: mB.map(m => m.itcrb_eeuu), color: G.C.s[0], punteada: true }] }, { unidad: 'n', xFmt: G.F.mes, medida: 'Tipo de cambio real' });

    // la película por ejercicio
    const Ec = E.filter(x => x.tasa_pesos != null && x.devaluacion != null);
    G.cinta('#md-c1-cinta', { x: Ec.map(x => ejL(x.ej)), a: { n: 'Tasa en pesos', d: Ec.map(x => x.tasa_pesos), color: G.C.s[0] }, b: { n: 'Devaluación', d: Ec.map(x => x.devaluacion), color: G.C.baja } },
      { unidad: 'p', tip: i => { const x = Ec[i]; return G.tTip(ejLargo(x.ej), [['Tasa en pesos (' + x.tasa_pesos_fuente + ', capitalizada)', pc(x.tasa_pesos)], ['Devaluación jun a jun', pc(x.devaluacion)], ['Rendimiento en USD = (1 + i) ÷ (1 + d) − 1', pcs(x.carry_pesos_usd)]], x.carry_pesos_usd >= 0 ? 'Los pesos a tasa le ganaron al dólar.' : 'Los pesos a tasa perdieron contra el dólar.'); }, alClic: i => elegir(Ec[i].ej) });
    const Eq = E.filter(x => x.devaluacion != null);
    G.barras('#md-c1-q', { cats: Eq.map(x => ejL(x.ej)), series: [{ n: 'Devaluación', d: Eq.map(x => x.devaluacion), color: G.C.real }, { n: 'Inflación local', d: Eq.map(x => x.infl_ar), color: G.C.s[3] }] },
      { unidad: 'p', etiquetas: false, lineas: [{ n: 'Tipo de cambio real Δq', d: Eq.map(x => x.tcr_var), color: G.C.s[0] }], alClic: j => elegir(Eq[j].ej) });
    $('#c1-tabla').innerHTML = tabla(['Ejercicio', 'Devaluación', 'Inflación AR', 'Inflación EE. UU.', 'Δ tipo de cambio real', 'Tasa en pesos (TEA capit.)', 'Tasa real', 'Rinde en USD', 'EMBI medio', 'REM esperaba', 'Real – REM'],
      E.map(x => ({ cls: 'clic', data: x.ej, c: [ejL(x.ej) + (x.meses < 12 ? ` (${x.meses} m)` : ''), pc(x.devaluacion), pc(x.infl_ar), pc(x.infl_us), pcs(x.tcr_var), pc(x.tasa_pesos), pcs(x.tasa_real_pesos), `<span class="${(x.carry_pesos_usd || 0) >= 0 ? 'pos' : 'neg'}">${pcs(x.carry_pesos_usd)}</span>`, x.embi == null ? '–' : nf(x.embi * 1e4, 0) + ' pb', pc(x.rem_dev_esperada), pp(x.rem_vs_real)] })));
    $$('#c1-tabla tr.clic').forEach(t => t.onclick = () => elegir(+t.dataset.k));
    function elegir(e) { guardarEj(e); $$('.md-ejbar button', app).forEach(b => b.classList.toggle('act', valEj(b.dataset.e) === e)); pintarEj(e); $('#c1-ej').scrollIntoView({ behavior: 'smooth' }); }

    function pintarEj(e) {
      const x = E.find(z => z.ej === e); if (!x) return;
      $('#c1-ej-tit').textContent = `${ejLargo(e)}: el dólar subió ${pc(x.devaluacion)}, la inflación fue ${pc(x.infl_ar)} y el peso ${x.tcr_var >= 0 ? 'se depreció' : 'se apreció'} ${pc(Math.abs(x.tcr_var || 0))} en términos reales`;
      $('#c1-kpis').innerHTML = [kpi('Devaluación', pc(x.devaluacion), `${tc(x.tc_ini)} → ${tc(x.tc_fin)}`, 'TC de cierre de DESAB, jun a ' + mes(x.hasta)),
        kpi('Inflación local · EE. UU.', pc(x.infl_ar) + ' · ' + pc(x.infl_us), 'IPC INDEC · CPI-U, ' + x.meses + ' meses'),
        kpi('Tipo de cambio real Δq', pcs(x.tcr_var), x.tcr_var >= 0 ? 'el peso se abarató' : 'el peso se encareció', '(1 + d)(1 + π_US) ÷ (1 + π_AR) − 1'),
        kpi('Rinde en dólares tener pesos', pcs(x.carry_pesos_usd), `tasa ${pc(x.tasa_pesos)} (${x.tasa_pesos_fuente || '–'})`, '(1 + tasa capitalizada) ÷ (1 + devaluación) − 1'),
        kpi('Tasa real en pesos', pcs(x.tasa_real_pesos), 'Fisher, Ec. 1.3'), kpi('Tasa en USD de Argentina', pc(x.tasa_usd_arg), `rf ${pc(x.rf_usd, 2)} + EMBI ${nf((x.embi || 0) * 1e4, 0)} pb`),
        kpi('El REM esperaba', pc(x.rem_dev_esperada), x.rem_vs_real == null ? '' : 'se equivocó por ' + pp(x.rem_vs_real)), kpi('Brasil: reales por dólar', pcs(x.brl_var), 'ITCR bilateral ' + pcs(x.itcrb_brasil_var))].join('');
      // cascada de la devaluación: inflación local, menos inflación de EE. UU., más tipo de cambio real, interacción
      if (x.devaluacion != null && x.infl_us != null) {
        const inter = x.devaluacion - (x.infl_ar - x.infl_us + x.tcr_var);
        G.cascada('#md-c1-dev', [
          { n: 'Inflación local', v: x.infl_ar, tip: G.tTip('Inflación local π_AR', [['IPC INDEC', pc(x.infl_ar)]], 'Si sólo hubiera inflación, el dólar tendría que subir esto para mantener su poder de compra.') },
          { n: 'Menos inflación EE. UU.', v: -x.infl_us, tip: G.tTip('Inflación de EE. UU.', [['CPI-U', pc(x.infl_us)]], 'El dólar también pierde poder de compra: resta.') },
          { n: 'Tipo de cambio real', v: x.tcr_var, tip: G.tTip('Δq', [['Operación', '(1 + d)(1 + π_US) ÷ (1 + π_AR) − 1'], ['Valor', pcs(x.tcr_var)]], x.tcr_var >= 0 ? 'Devaluación por encima de la inflación: el peso se abarató.' : 'Devaluación por debajo de la inflación: el peso se encareció.') },
          { n: 'Interacción', v: inter, tip: G.tTip('Productos cruzados', [['Valor', pcs(inter)]], 'La Ec. 1.4 es multiplicativa: esta barra es la diferencia con la suma simple.') },
          { n: 'Devaluación', v: x.devaluacion, total: true, tip: G.tTip('Devaluación del ejercicio', [['E₀', tc(x.tc_ini)], ['E₁', tc(x.tc_fin)], ['d = E₁ ÷ E₀ − 1', pc(x.devaluacion)]]) }], { unidad: 'p', periodo: ejLargo(e) });
      }
      if (x.tasa_pesos != null) {
        const inter2 = x.carry_pesos_usd - (x.tasa_pesos - x.devaluacion);
        G.cascada('#md-c1-carry', [
          { n: 'Tasa en pesos', v: x.tasa_pesos, tip: G.tTip('Tasa capitalizada mes a mes', [['Fuente', x.tasa_pesos_fuente], ['Operación', 'Π (1 + TNA_mes × 30/365) − 1'], ['Valor', pc(x.tasa_pesos)]]) },
          { n: 'Menos devaluación', v: -x.devaluacion, tip: G.tTip('Devaluación', [['Valor', pc(x.devaluacion)]]) },
          { n: 'Interacción', v: inter2, tip: G.tTip('Productos cruzados', [['Valor', pcs(inter2)]], 'Diferencia entre (1 + i) ÷ (1 + d) − 1 y la resta simple i − d.') },
          { n: 'Rinde en USD', v: x.carry_pesos_usd, total: true, tip: G.tTip('Rendimiento en dólares de un peso a tasa', [['(1 + i) ÷ (1 + d) − 1', pcs(x.carry_pesos_usd)]]) }], { unidad: 'p', periodo: ejLargo(e) });
        $('#c1-lectura').innerHTML = `<b>Lectura.</b> En ${ejL(e)} un peso colocado a ${x.tasa_pesos_fuente || 'la tasa'} y renovado cada mes ${x.carry_pesos_usd >= 0 ? 'ganó' : 'perdió'} <b>${pc(Math.abs(x.carry_pesos_usd))}</b> medido en dólares. ` +
          (x.tcr_var < 0 ? 'El dólar subió menos que la inflación (el peso se apreció en términos reales): tener pesos a tasa convino y cubrirse costó.' : 'El dólar subió más que la inflación: el salto del tipo de cambio real se comió la tasa y cubrirse convino.');
      } else { $('#md-c1-carry').innerHTML = '<p class="aviso">No hay tasa en pesos en la base para este ejercicio (BADLAR desde jul-14).</p>'; $('#c1-lectura').innerHTML = ''; }
    }
    pintarEj(ref.ej);
    laboratorio(app, D, ref.ej);
  }

  // ================================================================== C1 · laboratorio: fórmulas, diagrama y DESAB; dólar futuro integrado (Ec. 1.9)
  async function laboratorio(app, D, ejIni) {
    const M = D.meses, E = D.ejercicios, MX = {};
    M.forEach((m, i) => MX[m.ym] = i);
    let B = {}, R = {}, CO = {};
    try { B = await datos('balance'); } catch (e) { }
    try { R = await datos('remedicion'); } catch (e) { }
    try { CO = await datos('cobertura'); } catch (e) { }
    const POS = {}; (B.posicion_mensual || []).forEach(p => POS[p.ym] = p);
    const REMED = {}; (R.mensual || []).forEach(p => REMED[p.ym] = p.total);
    const TOPE = (B.posicion_mensual || []).length ? B.posicion_mensual[B.posicion_mensual.length - 1].ym : M[M.length - 1].ym;
    const prod = a => a.reduce((x, v) => x * (1 + v), 1) - 1;
    const prev = ym => M[MX[ym] - 1];
    const ult = (key, j) => { for (let q = j; q >= 0; q--) if (M[q][key] != null) return M[q][key]; return null; };
    const ok = x => x != null && isFinite(x);
    const ejAct = E[E.length - 1].ej;
    const mesesAct = M.filter(m => m.ej === ejAct && m.ym <= TOPE && m.tc_cierre != null);
    const C = G.C;

    // ---------- datos observados de un período (ejercicio o mes)
    function obs(per) {
      const ms = per.tipo === 'ej' ? M.filter(m => m.ej === per.ej && m.ym <= TOPE && m.tc_cierre != null) : [M[MX[per.ym]]];
      if (!ms.length || !prev(ms[0].ym)) return null;
      const m0 = prev(ms[0].ym), k = ms.length, est = {};
      const serie = (key, alt, flag) => ms.map(m => { if (m[key] != null) return m[key]; est[flag] = true; return alt(m); });
      const pAR = prod(serie('infl_ar', m => { const r = ult('rem_infl_12m', MX[m.ym]); return r == null ? ult('infl_ar', MX[m.ym]) : Math.pow(1 + r, 1 / 12) - 1; }, 'pAR'));
      const pUS = prod(serie('infl_us', m => ult('infl_us', MX[m.ym]), 'pUS'));
      const tn = ms.map(m => m.tasa_pesos_tna);
      const i = tn.some(v => v == null) ? null : prod(tn.map(t => t * 30 / 365));
      const rf = prod(serie('tb3', m => ult('tb3', MX[m.ym]), 'rf').map(t => t / 12));
      const embi = prod(serie('embi_pb', m => ult('embi_pb', MX[m.ym]), 'embi').map(t => t / 1e4 / 12));
      const rem = m0.rem_dev_12m == null ? null : Math.pow(1 + m0.rem_dev_12m, k / 12) - 1;
      const Ns = ms.map(m => POS[prev(m.ym).ym]).filter(Boolean);
      const med = key => Ns.length ? Ns.reduce((a, p) => a + p[key], 0) / Ns.length : null;
      return { per, ms, m0, k, S0: m0.tc_cierre, S1: ms[k - 1].tc_cierre, d: ms[k - 1].tc_cierre / m0.tc_cierre - 1, i, pAR, pUS, rf, embi, rem, Np: med('n_pesos'), Nu: med('n_dolares'),
        remed: ms.reduce((a, m) => a + (REMED[m.ym] || 0), 0), est, fuente: ms[k - 1].tasa_pesos_fuente || 'tasa' };
    }
    // ---------- las fórmulas del capítulo con los valores del período
    function calc(v) {
      const o = {};
      o.rAR = ok(v.i) ? (1 + v.i) / (1 + v.pAR) - 1 : null;
      o.rUS = (1 + v.rf) / (1 + v.pUS) - 1;
      o.dq = (1 + v.d) * (1 + v.pUS) / (1 + v.pAR) - 1;
      o.fs = ok(v.i) ? (1 + v.i) / (1 + v.rf) - 1 : null;
      o.rusd = v.rf + v.embi;
      o.paga = ok(v.i) ? (1 + v.i) / (1 + o.rusd) - 1 : null;
      o.prima = ok(o.paga) && ok(v.rem) ? (1 + o.paga) / (1 + v.rem) - 1 : null;
      o.errRem = ok(v.rem) ? (1 + v.d) / (1 + v.rem) - 1 : null;
      o.carry = ok(v.i) ? (1 + v.i) / (1 + v.d) - 1 : null;
      const Np = v.Np || 0, Nu = v.Nu || 0, L = Math.log(1 + v.d), licu = -Np * v.d / (1 + v.d);
      const lp = [Math.log(1 + v.pAR), -Math.log(1 + v.pUS), Math.log(1 + o.dq)];
      const pa = Math.abs(L) > 1e-9 ? lp.map(x => licu * x / L) : lp.map(x => -Np * x);
      o.des = { pAR: pa[0], pUS: pa[1], dq: pa[2], i: ok(v.i) ? Np * v.i / (1 + v.d) : 0, rf: Nu * v.rf, embi: Nu * v.embi };
      o.des.total = Object.values(o.des).reduce((a, x) => a + x, 0);
      o.desab = o.des.total;
      return o;
    }
    // Fisher: al mover una inflación se mueve la tasa nominal con la tasa real fija
    function mover(v, k, x, fisher) {
      const w = Object.assign({}, v);
      if (fisher && k === 'pAR' && ok(v.i)) w.i = (1 + v.i) / (1 + v.pAR) * (1 + x) - 1;
      if (fisher && k === 'pUS') w.rf = (1 + v.rf) / (1 + v.pUS) * (1 + x) - 1;
      w[k] = x; return w;
    }

    // ---------- qué toca cada variable: cajas, flechas y ecuaciones
    const VARS = [
      { k: 'i', n: 'Tasa en pesos i<sub>ARS</sub>', t: 'Tasa en pesos', f: v => pc(v, 2) },
      { k: 'rf', n: 'Tasa de EE. UU. rf', t: 'Tasa de EE. UU.', f: v => pc(v, 2) },
      { k: 'pUS', n: 'Inflación de EE. UU. π<sub>US</sub>', t: 'Inflación de EE. UU.', f: v => pc(v, 2) },
      { k: 'pAR', n: 'Inflación local π<sub>AR</sub>', t: 'Inflación local', f: v => pc(v, 2) },
      { k: 'embi', n: 'Riesgo país EMBI', t: 'Riesgo país', f: v => pc(v, 2) },
      { k: 'd', n: 'Devaluación d', t: 'Devaluación', f: v => pc(v, 2) },
      { k: 'rem', n: 'Devaluación esperada (REM)', t: 'REM', f: v => pc(v, 2) }];
    const DEP = {
      i: { n: ['iars', 'F', 'paga', 'rem'], f: ['iars>F', 'iars>paga', 'paga>rem', 'pAR>iars'] },
      rf: { n: ['rf', 'F', 'rusd', 'paga', 'rem'], f: ['rf>F', 'rf>rusd', 'rusd>paga', 'paga>rem', 'pUS>rf'] },
      pUS: { n: ['pUS', 'rf', 'q', 'd'], f: ['pUS>d', 'pUS>rf', 'q>d'] },
      pAR: { n: ['pAR', 'iars', 'q', 'd'], f: ['pAR>d', 'pAR>iars', 'q>d'] },
      embi: { n: ['embi', 'rusd', 'paga', 'rem'], f: ['embi>rusd', 'rusd>paga', 'paga>rem'] },
      d: { n: ['d', 'q', 'rem'], f: ['q>d', 'rem>d', 'pAR>d', 'pUS>d'] },
      rem: { n: ['rem', 'paga', 'd'], f: ['paga>rem', 'rem>d'] }};
    const OUT = [
      { k: 'rAR', n: 'Tasa real en pesos', ec: '1.3' }, { k: 'rUS', n: 'Tasa real en USD', ec: '1.3' }, { k: 'dq', n: 'Tipo de cambio real Δq', ec: '1.4' },
      { k: 'fs', n: 'Futuro F ÷ S − 1', ec: '1.5' }, { k: 'rusd', n: 'Tasa en USD de Argentina', ec: '1.7' }, { k: 'paga', n: 'Devaluación que paga la tasa', ec: '1.8' },
      { k: 'prima', n: 'Prima cambiaria', ec: '1.6' }, { k: 'carry', n: 'Rinde en USD tener pesos', ec: 'carry' }, { k: 'desab', n: 'DESAB: resultado macro', ec: 'USD M' }];

    // ---------- estado
    let per = (() => { try { return JSON.parse(leerLS('lab') || 'null'); } catch (e) { return null; } })() || { tipo: 'ej', ej: ejIni || ejAct };
    if (per.tipo === 'ej' && !E.find(x => x.ej === per.ej)) per = { tipo: 'ej', ej: ejAct };
    if (per.tipo === 'mes' && !mesesAct.find(m => m.ym === per.ym)) per = { tipo: 'ej', ej: ejAct };
    let O = null, V = null, foco = null;
    const fisherEl = $('#lab-fisher');

    function etiqPer(p) { return p.tipo === 'ej' ? ejLargo(p.ej) + (p.ej === ejAct ? ` · ${mesesAct.length} meses a ${mes(TOPE)}` : '') : mes(p.ym) + ' (mes del ejercicio en curso)'; }
    function pintarPer() {
      $('#lab-per').innerHTML = `<div><span class="md-lab-l">Ejercicio</span>${E.map(x => `<button data-ej="${x.ej}" class="${per.tipo === 'ej' && per.ej === x.ej ? 'act' : ''}">${ejL(x.ej)}</button>`).join('')}</div>` +
        `<div><span class="md-lab-l">${ejL(ejAct)} por mes</span>${mesesAct.map(m => `<button data-ym="${m.ym}" class="${per.tipo === 'mes' && per.ym === m.ym ? 'act' : ''}">${mes(m.ym)}</button>`).join('')}</div>`;
      $$('#lab-per button').forEach(b => b.onclick = () => elegirPer(b.dataset.ej ? { tipo: 'ej', ej: +b.dataset.ej } : { tipo: 'mes', ym: b.dataset.ym }));
    }
    function elegirPer(p) {
      per = p; guardar('lab', JSON.stringify(p));
      O = obs(p); V = O ? { i: O.i, rf: O.rf, pUS: O.pUS, pAR: O.pAR, embi: O.embi, d: O.d, rem: O.rem, Np: O.Np, Nu: O.Nu } : null;
      pintarPer(); armarVars(); pintar();
      if (modoFut === 'per') iniFut();
    }

    // ---------- deslizadores
    const rango = (k, x) => {
      const piso = per.tipo === 'ej' ? 0.6 : 0.08, m = Math.abs(x || 0);
      if (k === 'rf') return [0, Math.max(per.tipo === 'ej' ? 0.12 : 0.012, m * 3)];
      if (k === 'embi') return [0, Math.max(per.tipo === 'ej' ? 0.3 : 0.03, m * 3)];
      if (k === 'pUS') return [-0.02, Math.max(per.tipo === 'ej' ? 0.15 : 0.015, m * 3)];
      return [-Math.max(0.05, m * 0.5), Math.max(piso, m * 3)];
    };
    function armarVars() {
      const el = $('#lab-vars');
      if (!O) { el.innerHTML = '<p class="aviso">No hay datos para este período.</p>'; return; }
      el.innerHTML = VARS.map(x => {
        const [lo, hi] = rango(x.k, O[x.k]);
        const estim = O.est[x.k] ? '<span class="md-lab-e" title="Hay meses sin dato: se completó con el último dato o con la expectativa del REM">estimado</span>' : '';
        return `<div class="md-lab-var" data-v="${x.k}"><div class="lv-t">${x.n}${estim}</div><div class="lv-v"></div>` +
          `<input type="range" min="${lo}" max="${hi}" step="${(hi - lo) / 400}" value="${O[x.k] ?? 0}" ${O[x.k] == null ? 'disabled title="sin dato en la base"' : ''}>` +
          `<div class="lv-o">observado ${x.f(O[x.k])}</div></div>`;
      }).join('');
      $$('#lab-vars .md-lab-var').forEach(div => {
        const k = div.dataset.v, inp = $('input', div);
        inp.oninput = () => { V = mover(V, k, +inp.value, fisherEl.checked); pintar(); };
        $('.lv-t', div).onclick = () => enfocar(foco === k ? null : k);
      });
    }
    function valoresVars() {
      $$('#lab-vars .md-lab-var').forEach(div => {
        const k = div.dataset.v, x = VARS.find(z => z.k === k), cambio = ok(V[k]) && ok(O[k]) && Math.abs(V[k] - O[k]) > 1e-9;
        $('.lv-v', div).innerHTML = (k === 'embi' ? `${x.f(V[k])} <small>(${nf(V[k] * 1e4, 0)} pb del período)</small>` : x.f(V[k])) + (cambio ? ` <small class="${V[k] > O[k] ? 'pos' : 'neg'}">${pp(V[k] - O[k], 2)}</small>` : '');
        $('input', div).value = V[k] ?? 0;
        div.classList.toggle('foco', foco === k);
      });
    }
    $('#lab-reset').onclick = () => elegirPer(per);

    // ---------- el diagrama con los números
    function pintarDiag(o) {
      const v = V, sub = O.k > 1 ? `${O.k} meses` : '1 mes';
      $('#lab-sub').innerHTML = `${etiqPer(per)} · valores del período (${sub}), no anualizados · tocá una variable para ver su recorrido · flecha continua: el mercado la arbitra; punteada: expectativa`;
      diagrama('md-lab-d', {
        alto: 660, titulo: 'Paridades con números', nodos: [
          { id: 'iars', x: 20, y: 20, w: 230, h: 84, t: 'Tasa en pesos i_ARS', s: `${O.fuente} capitalizada: ${pc(v.i, 1)}\nreal (Ec. 1.3): ${pcs(o.rAR)}`, tipo: 'act', tip: G.tTip('Tasa en pesos del período', [['Operación', 'Π (1 + TNA_mes × 30/365) − 1'], ['Valor', pc(v.i, 2)], ['Tasa real (1 + i) ÷ (1 + π_AR) − 1', pcs(o.rAR, 2)]], 'Entra en el futuro (Ec. 1.5), en la devaluación que paga la tasa (Ec. 1.8) y en lo que rinde la posición en pesos de DESAB.') },
          { id: 'F', x: 385, y: 20, w: 220, h: 84, t: 'Dólar futuro F ÷ S', s: `(1 + i) ÷ (1 + rf) − 1\n= ${pcs(o.fs)}`, tipo: 'res', tip: G.tTip('Paridad cubierta (Ec. 1.5)', [['(1 + i_ARS) ÷ (1 + rf) − 1', pcs(o.fs, 2)], ['Dólar de partida S', tc(O.S0)], ['Futuro implícito', tc(ok(o.fs) ? O.S0 * (1 + o.fs) : null)]], 'Lo que costaba cubrirse por el período con el Tesoro de EE. UU. como tasa en dólares.') },
          { id: 'rf', x: 750, y: 20, w: 230, h: 84, t: 'Tasa de EE. UU. rf', s: `letra a 3 meses: ${pc(v.rf, 2)}\nreal: ${pcs(o.rUS, 2)}`, tipo: 'act', tip: G.tTip('Tasa libre de riesgo en dólares', [['Π (1 + DTB3 ÷ 12) − 1', pc(v.rf, 2)], ['Real (1 + rf) ÷ (1 + π_US) − 1', pcs(o.rUS, 2)]], 'Entra en el futuro (Ec. 1.5), en la tasa en dólares de Argentina (Ec. 1.7) y en el costo de la deuda en dólares de DESAB.') },
          { id: 'paga', x: 385, y: 150, w: 220, h: 76, t: 'Devaluación que paga la tasa', s: `(1 + i) ÷ (1 + rf + EMBI) − 1\n= ${pc(o.paga)}`, tipo: 'res', tip: G.tTip('Ec. 1.8', [['(1 + i_ARS) ÷ (1 + rf + EMBI) − 1', pc(o.paga, 2)]], 'Hasta esta devaluación, los pesos a tasa le ganan a un activo argentino en dólares.') },
          { id: 'rusd', x: 630, y: 150, w: 170, h: 76, t: 'USD de Argentina', s: `rf + EMBI\n= ${pc(o.rusd, 2)}`, tipo: 'res', tip: G.tTip('Ec. 1.7', [['rf', pc(v.rf, 2)], ['EMBI', pc(v.embi, 2) + ' (' + nf(v.embi * 1e4, 0) + ' pb del período)'], ['rf + EMBI', pc(o.rusd, 2)]], 'Lo que cuesta en dólares un deudor argentino: es la tasa contra la que DESAB tendría que medir su deuda en dólares.') },
          { id: 'rem', x: 385, y: 285, w: 220, h: 76, t: 'Esperada (REM) E[d]', s: `${pc(v.rem)} · prima ${pcs(o.prima)}\nerror del REM ${pcs(o.errRem)}`, tipo: 'riesgo', tip: G.tTip('Lo que se esperaba al empezar', [['REM a 12 meses llevado al período', pc(v.rem, 2)], ['Prima = (1 + paga) ÷ (1 + REM) − 1 (Ec. 1.6)', pcs(o.prima, 2)], ['Error = (1 + d) ÷ (1 + REM) − 1', pcs(o.errRem, 2)]], 'Prima positiva: la tasa pagaba más devaluación que la que se esperaba.') },
          { id: 'embi', x: 630, y: 285, w: 170, h: 76, t: 'Riesgo país EMBI', s: `${nf(v.embi * 1e4, 0)} pb del período\n= ${pc(v.embi, 2)}`, tipo: 'act', tip: G.tTip('EMBI Argentina', [['Π (1 + EMBI_mes ÷ 12) − 1', pc(v.embi, 2)]], 'Sobretasa en dólares del Estado argentino. Entra en la Ec. 1.7, en la 1.8 y en el costo de la deuda en dólares de DESAB.') },
          { id: 'pAR', x: 20, y: 420, w: 230, h: 84, t: 'Inflación local π_AR', s: `IPC INDEC: ${pc(v.pAR, 1)}${O.est.pAR ? ' (est.)' : ''}`, tipo: 'act', tip: G.tTip('Inflación local del período', [['Π (1 + IPC_mes) − 1', pc(v.pAR, 2)]], 'Entra en la tasa real (Ec. 1.3) y en la paridad del poder adquisitivo (Ec. 1.4). En DESAB licúa la posición en pesos.') },
          { id: 'd', x: 385, y: 420, w: 220, h: 84, t: 'Devaluación d', s: `${tc(O.S0)} → ${tc(O.S0 * (1 + v.d))}\n= ${pc(v.d, 1)}`, tipo: 'res', tip: G.tTip('Devaluación del período', [['E₀ (cierre DESAB)', tc(O.S0)], ['E₁', tc(O.S0 * (1 + v.d))], ['d = E₁ ÷ E₀ − 1', pc(v.d, 2)]]) },
          { id: 'pUS', x: 750, y: 420, w: 230, h: 84, t: 'Inflación EE. UU. π_US', s: `CPI-U: ${pc(v.pUS, 2)}${O.est.pUS ? ' (est.)' : ''}`, tipo: 'act', tip: G.tTip('Inflación de EE. UU. del período', [['Π (1 + CPI_mes) − 1', pc(v.pUS, 2)]], 'Entra en la Ec. 1.4 (resta a la devaluación que explica la inflación) y en la tasa real en dólares.') },
          { id: 'q', x: 385, y: 555, w: 220, h: 70, t: 'Tipo de cambio real Δq', s: `(1 + d)(1 + π_US) ÷ (1 + π_AR) − 1\n= ${pcs(o.dq)}`, tipo: 'riesgo', tip: G.tTip('Ec. 1.4 despejada', [['Δq', pcs(o.dq, 2)]], o.dq >= 0 ? 'El dólar subió más que la diferencia de inflaciones: el peso se abarató.' : 'El dólar subió menos que la diferencia de inflaciones: el peso se encareció.') }],
        flechas: [{ de: 'iars', a: 'F', t: 'Ec. 1.5' }, { de: 'rf', a: 'F', t: 'Ec. 1.5' }, { de: 'iars', a: 'paga', t: 'Ec. 1.8' }, { de: 'rusd', a: 'paga', t: '' },
          { de: 'rf', a: 'rusd', t: 'Ec. 1.7', dx: 26 }, { de: 'embi', a: 'rusd', t: 'Ec. 1.7', dx: 30 }, { de: 'paga', a: 'rem', t: 'prima (Ec. 1.6)', punt: true, dx: 58 }, { de: 'rem', a: 'd', t: 'error del REM', punt: true, dx: 50 },
          { de: 'pAR', a: 'd', t: 'PPP (Ec. 1.4)' }, { de: 'pUS', a: 'd', t: 'Ec. 1.4' }, { de: 'q', a: 'd', t: 'Δq', dx: 20 },
          { de: 'pAR', a: 'iars', t: 'Fisher (Ec. 1.3) r = ' + pcs(o.rAR), dx: 0 }, { de: 'pUS', a: 'rf', t: 'Fisher r = ' + pcs(o.rUS, 2), dx: 0 }]
      });
      $$('#md-lab-d .md-nodo').forEach(g => g.addEventListener('click', () => { const k = { iars: 'i', rf: 'rf', pUS: 'pUS', pAR: 'pAR', embi: 'embi', d: 'd', rem: 'rem' }[g.dataset.id]; if (k) enfocar(foco === k ? null : k); }));
    }

    // ---------- las ecuaciones con los números del período
    function pintarEcs(o) {
      const v = V, x = (a, b) => `<div class="md-lab-ec" data-v="${b}">${a}</div>`;
      $('#lab-ecs').innerHTML = [
        x(`<b>Ec. 1.3 · Fisher en pesos</b>(1 + i) = (1 + r) × (1 + π<sub>AR</sub>)<br>(1 + ${pc(v.i)}) = (1 + ${pc(o.rAR)}) × (1 + ${pc(v.pAR)})`, 'i pAR'),
        x(`<b>Ec. 1.3 · Fisher en dólares</b>(1 + rf) = (1 + r<sub>US</sub>) × (1 + π<sub>US</sub>)<br>(1 + ${pc(v.rf, 2)}) = (1 + ${pc(o.rUS, 2)}) × (1 + ${pc(v.pUS, 2)})`, 'rf pUS'),
        x(`<b>Ec. 1.4 · Poder adquisitivo</b>(1 + d) = (1 + π<sub>AR</sub>) ÷ (1 + π<sub>US</sub>) × (1 + Δq)<br>(1 + ${pc(v.d)}) = (1 + ${pc(v.pAR)}) ÷ (1 + ${pc(v.pUS, 2)}) × (1 + ${pc(o.dq)})`, 'd pAR pUS'),
        x(`<b>Ec. 1.5 · Paridad cubierta</b>F ÷ S = (1 + i<sub>ARS</sub>) ÷ (1 + rf)<br>= (1 + ${pc(v.i)}) ÷ (1 + ${pc(v.rf, 2)}) = 1 ${o.fs >= 0 ? '+' : '−'} ${pc(Math.abs(o.fs))}`, 'i rf'),
        x(`<b>Ec. 1.7 · Dólares de Argentina</b>r<sub>USD,AR</sub> = rf + EMBI<br>= ${pc(v.rf, 2)} + ${pc(v.embi, 2)} = ${pc(o.rusd, 2)}`, 'rf embi'),
        x(`<b>Ec. 1.8 · Lo que paga la tasa</b>E[d] + prima ≈ (1 + i) ÷ (1 + rf + EMBI) − 1<br>= (1 + ${pc(v.i)}) ÷ (1 + ${pc(o.rusd, 2)}) − 1 = ${pc(o.paga)}`, 'i rf embi'),
        x(`<b>Ec. 1.6 · Prima cambiaria</b>prima = (1 + paga) ÷ (1 + E[d]<sub>REM</sub>) − 1<br>= (1 + ${pc(o.paga)}) ÷ (1 + ${pc(v.rem)}) − 1 = ${pcs(o.prima)}`, 'i rf embi rem'),
        x(`<b>Rinde en dólares tener pesos</b>(1 + i) ÷ (1 + d) − 1<br>= (1 + ${pc(v.i)}) ÷ (1 + ${pc(v.d)}) − 1 = ${pcs(o.carry)}`, 'i d'),
        x(`<b>DESAB · resultado macro de la posición</b>N<sub>$</sub> × (i − d) ÷ (1 + d) + N<sub>USD</sub> × (rf + EMBI)<br>= ${mu(v.Np)} × (${pc(v.i)} − ${pc(v.d)}) ÷ (1 + ${pc(v.d)}) + ${mu(v.Nu)} × ${pc(o.rusd, 2)} = <b>${mus(o.des.total)}</b>`, 'i rf embi d pAR pUS')
      ].join('');
    }

    // ---------- matriz de influencia
    function pintarMat(o) {
      const fis = fisherEl.checked, max = {};
      const filas = VARS.map(x => {
        if (!ok(V[x.k])) return { x, c: OUT.map(() => null) };
        const w = calc(mover(V, x.k, V[x.k] + 0.01, fis));
        return { x, c: OUT.map(y => ok(w[y.k]) && ok(o[y.k]) ? w[y.k] - o[y.k] : null) };
      });
      OUT.forEach((y, j) => max[j] = Math.max(1e-9, ...filas.map(f => Math.abs(f.c[j] || 0))));
      const [r, g, b] = (C.s[0] || '#006BA2').replace('#', '').match(/../g).map(h => parseInt(h, 16));
      const celda = (v, j, y) => {
        if (!ok(v) || Math.abs(v) < 1e-7) return '<td class="md-mat-0">·</td>';
        const a = Math.min(0.55, Math.abs(v) / max[j] * 0.55);
        return `<td style="background:rgba(${r},${g},${b},${a.toFixed(3)})" class="${v < 0 ? 'neg' : ''}">${y.k === 'desab' ? mus(v) : pp(v, 2)}</td>`;
      };
      $('#lab-mat').innerHTML = `<div class="md-tabla"><table class="t md-mat"><thead><tr><th>Si sube 1 punto…</th>${OUT.map(y => `<th>${y.n}<br><small>${y.ec === 'carry' || y.ec === 'USD M' ? y.ec : 'Ec. ' + y.ec}</small></th>`).join('')}</tr></thead><tbody>` +
        filas.map(f => `<tr data-v="${f.x.k}" class="clic ${foco === f.x.k ? 'foco' : ''}"><td><b>${f.x.n}</b>${f.x.k === 'embi' ? ' <small>(+100 pb)</small>' : ''}</td>${f.c.map((v, j) => celda(v, j, OUT[j])).join('')}</tr>`).join('') + `</tbody></table></div>` +
        `<p class="sub">${fis ? 'Con Fisher: mover una inflación también mueve la tasa nominal de su moneda.' : 'Sin Fisher: las inflaciones no tocan las tasas; por eso no mueven el futuro ni lo que paga la tasa.'} La devaluación y el REM son resultados del mercado: se mueven acá para ver su efecto, no porque se elijan.</p>`;
      $$('#lab-mat tr[data-v]').forEach(t => t.onclick = () => enfocar(foco === t.dataset.v ? null : t.dataset.v));
    }

    // ---------- DESAB: cascada, KPI y lectura
    const PARTES = [['pAR', 'Inflación AR', C.s[3]], ['pUS', 'Inflación EE. UU.', C.s[5]], ['dq', 'Cambio real Δq', C.s[2]],
      ['i', 'Tasa en pesos', C.s[0]], ['rf', 'Tasa EE. UU.', C.s[7]], ['embi', 'Riesgo país', C.s[4]]];
    const TIPS = {
      pAR: (v, o) => ['Licuación por inflación local', `−N$ × d ÷ (1 + d) × ln(1 + π_AR) ÷ ln(1 + d)`, `Con ${mu(v.Np)} netos en pesos, la parte de la devaluación que explica la inflación local.`],
      pUS: (v, o) => ['Compensación por la inflación de EE. UU.', `−N$ × d ÷ (1 + d) × [−ln(1 + π_US)] ÷ ln(1 + d)`, 'El dólar también pierde poder de compra: la devaluación necesaria es menor.'],
      dq: (v, o) => ['Tipo de cambio real', `−N$ × d ÷ (1 + d) × ln(1 + Δq) ÷ ln(1 + d)`, 'Lo que la devaluación tuvo por encima (o por debajo) de la diferencia de inflaciones.'],
      i: (v, o) => ['Tasa en pesos sobre la posición', `N$ × i ÷ (1 + d)`, 'Lo que la posición en pesos rinde (si es acreedora) o cuesta (si es deudora) a la tasa de mercado del período, llevado a dólares.'],
      rf: (v, o) => ['Tasa de EE. UU. sobre la posición en dólares', `N_USD × rf`, `Con ${mu(v.Nu)} netos en dólares.`],
      embi: (v, o) => ['Riesgo país sobre la posición en dólares', `N_USD × EMBI`, 'Lo que el riesgo argentino agrega al costo (o rendimiento) de la posición en dólares.'] };
    function pintarDesab(o) {
      const v = V, pasos = PARTES.map(([k, n, col]) => { const t = TIPS[k](v, o); return { n, v: o.des[k], tip: G.tTip(t[0], [['Operación', t[1]], ['Valor', mus(o.des[k])]], t[2]) }; });
      pasos.push({ n: 'Resultado macro', v: o.des.total, total: true, tip: G.tTip('Total estimado', [['Suma', mus(o.des.total)], ['Remedición asentada', mus(O.remed)]]) });
      G.cascada('#md-lab-desab', pasos, { unidad: 'M', periodo: etiqPer(per) });
      const lic = o.des.pAR + o.des.pUS + o.des.dq, cont = (v.Nu || 0) * v.d / (1 + v.d);
      $('#lab-kpis').innerHTML = [kpi('Posición neta en pesos N$', mu(v.Np), 'promedio del período, al cierre del mes anterior', 'Créditos − deudas en pesos, en USD al cambio de cada cierre (capítulo 2)'),
        kpi('Posición neta en dólares N_USD', mu(v.Nu), (v.Nu || 0) < 0 ? 'negativa: DESAB debe dólares netos' : 'positiva: DESAB tiene dólares netos'),
        kpi('Diferencia de cambio contable estimada', mus(cont), 'N_USD × d ÷ (1 + d): la deuda en dólares medida en pesos', 'En pesos la devaluación agranda la deuda en dólares; en dólares esa pérdida no existe'),
        kpi('Remedición asentada en Clarion', mus(O.remed), 'diferencia de cambio, RECPAM y exposición (capítulo 3)', 'Lo que DESAB efectivamente registró en el período')].join('');
      const mayor = PARTES.map(([k, n]) => [n, o.des[k]]).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))[0];
      $('#lab-lectura').innerHTML = `<b>Lectura.</b> Medido en dólares, en ${etiqPer(per)} la macro le dejó a la posición monetaria de DESAB <b>${mus(o.des.total)}</b>. El término que más pesó fue «${mayor[0]}» (${mus(mayor[1])}); la licuación de los pesos fue ${mus(lic)}. ` +
        `La contabilidad mide en pesos y ve otra cosa: la devaluación sobre la deuda neta en dólares aparece como pérdida por diferencia de cambio (${mus(cont)} estimada contra ${mus(O.remed)} asentada). La diferencia entre las dos sale de que la posición no es constante dentro del período, del RECPAM y de las cuentas que DESAB remide fuera de la posición monetaria.`;
    }

    // ---------- películas: por ejercicio y por mes del ejercicio en curso
    function pintarPeliculas() {
      const serieDe = pers => pers.map(p => { const o0 = obs(p); if (!o0) return null; const v0 = Object.assign({}, o0); return { o0, r: calc(v0) }; });
      const ejs = E.map(x => ({ tipo: 'ej', ej: x.ej })), A = serieDe(ejs);
      const bar = (sel, pers, Xs, cats, clic) => G.barras(sel, {
        cats, series: PARTES.map(([k, n, col]) => ({ n, d: Xs.map(z => z ? z.r.des[k] : null), color: col, apilado: true, pila: 'a',
          tips: Xs.map((z, j) => z ? G.tTip(cats[j] + ' · ' + n, [['Aporte', mus(z.r.des[k])], ['Total', mus(z.r.des.total)], ['Remedición asentada', mus(z.o0.remed)]]) : '') }))
      }, { unidad: 'M', etiquetas: false, lineas: [{ n: 'Total', d: Xs.map(z => z ? z.r.des.total : null), color: C.tinta }], alClic: j => clic(pers[j]) });
      bar('#md-lab-ejs', ejs, A, ejs.map(p => ejL(p.ej)), p => { elegirPer(p); $('#c1-lab').scrollIntoView({ behavior: 'smooth' }); });
      const ms = mesesAct.map(m => ({ tipo: 'mes', ym: m.ym }));
      bar('#md-lab-meses', ms, serieDe(ms), ms.map(p => mes(p.ym)), p => { elegirPer(p); $('#c1-lab').scrollIntoView({ behavior: 'smooth' }); });
    }

    // ---------- foco: el recorrido de una variable
    function enfocar(k) {
      foco = k;
      const dep = k ? DEP[k] : null, vx = VARS.find(z => z.k === k);
      $$('#md-lab-d .md-nodo').forEach(g => { g.classList.toggle('foco', !!dep && dep.n.includes(g.dataset.id)); g.classList.toggle('tenue', !!dep && !dep.n.includes(g.dataset.id)); });
      $$('#md-lab-d .md-fl').forEach(g => { g.classList.toggle('foco', !!dep && dep.f.includes(g.dataset.k)); g.classList.toggle('tenue', !!dep && !dep.f.includes(g.dataset.k)); });
      $$('#lab-ecs .md-lab-ec').forEach(d => { const t = d.dataset.v.split(' '); d.classList.toggle('foco', !!k && t.includes(k)); d.classList.toggle('tenue', !!k && !t.includes(k)); });
      $$('#lab-mat tr[data-v]').forEach(t => t.classList.toggle('foco', t.dataset.v === k));
      $$('#lab-vars .md-lab-var').forEach(d => d.classList.toggle('foco', d.dataset.v === k));
      $('#lab-foco-t').innerHTML = k ? `Marcado: <b>${vx.t}</b> · entra en ${$$('#lab-ecs .md-lab-ec.foco').length} fórmulas · <a href="javascript:void(0)" id="lab-foco-x">sacar la marca</a>` : 'Tocá una variable, una caja o una fila de la matriz para ver su recorrido.';
      const xx = $('#lab-foco-x'); if (xx) xx.onclick = () => enfocar(null);
    }

    function pintar() {
      if (!O) return;
      const o = calc(V);
      valoresVars(); pintarDiag(o); pintarEcs(o); pintarMat(o); pintarDesab(o); enfocar(foco);
    }
    fisherEl.onchange = () => pintar();

    // ================= dólar futuro integrado (Ec. 1.9)
    let modoFut = 'hoy', FV = null, F0 = null;
    const jHoy = (() => { for (let q = M.length - 1; q >= 0; q--) if (M[q].a3500 != null || M[q].tc_cierre != null) return q; return M.length - 1; })();
    function exAnte(j, n) {
      const t12 = key => { const xs = M.slice(Math.max(0, j - 11), j + 1).map(m => m[key]).filter(ok); return xs.length >= 6 ? Math.pow(1 + prod(xs), 12 / xs.length) - 1 : null; };
      const m0 = M[j], remI = ult('rem_infl_12m', j);
      return { ym: m0.ym, S: m0.a3500 || m0.tc_cierre, i: ult('tasa_pesos_tea', j), rf: ult('tb3', j), embi: (ult('embi_pb', j) || 0) / 1e4,
        pAR: remI != null && m0.ym >= '2016-06' ? remI : t12('infl_ar'), pARf: remI != null && m0.ym >= '2016-06' ? 'REM a 12 meses' : 'IPC de los últimos 12 meses',
        pUS: t12('infl_us'), rem: ult('rem_dev_12m', j), n: n || 365, th: 1 };
    }
    function iniFut() {
      if (modoFut === 'hoy') F0 = exAnte(jHoy, FV ? FV.n : 365);
      else { const o0 = O || obs(per); F0 = exAnte(MX[o0.m0.ym], Math.round(o0.k * 365 / 12)); F0.jFin = MX[o0.ms[o0.k - 1].ym]; }
      FV = Object.assign({}, F0); armarFut(); pintarFut();
      $('#fut-hoy').classList.toggle('act', modoFut === 'hoy'); $('#fut-per').classList.toggle('act', modoFut === 'per');
    }
    const FDEF = [
      { k: 'i', n: 'Tasa en pesos i<sub>ARS</sub> (TEA)', lo: 0, hi: v => Math.max(1, v * 2.5), f: v => pc(v, 1) },
      { k: 'rf', n: 'Tasa de EE. UU. rf', lo: 0, hi: () => 0.12, f: v => pc(v, 2) },
      { k: 'pUS', n: 'Inflación de EE. UU. π<sub>US</sub>', lo: -0.02, hi: () => 0.15, f: v => pc(v, 2) },
      { k: 'pAR', n: 'Inflación local π<sub>AR</sub>', lo: -0.05, hi: v => Math.max(1, v * 2.5), f: v => pc(v, 1) },
      { k: 'embi', n: 'Riesgo país EMBI', lo: 0, hi: () => 0.4, f: v => nf(v * 1e4, 0) + ' pb' },
      { k: 'n', n: 'Plazo n', lo: 30, hi: () => 730, f: v => nf(v, 0) + ' días', paso: 1 },
      { k: 'th', n: 'θ: cuánto EMBI lleva la tasa en dólares', lo: 0, hi: () => 1, f: v => nf(v, 2), paso: 0.05 }];
    function armarFut() {
      $('#fut-vars').innerHTML = FDEF.map(x => `<div class="md-lab-var" data-v="${x.k}"><div class="lv-t">${x.n}</div><div class="lv-v"></div>` +
        `<input type="range" min="${x.lo}" max="${x.hi(Math.abs(F0[x.k] || 0))}" step="${x.paso || (x.hi(Math.abs(F0[x.k] || 0)) - x.lo) / 400}" value="${F0[x.k] ?? 0}">` +
        `<div class="lv-o">${x.k === 'n' || x.k === 'th' ? '&nbsp;' : 'a ' + mes(F0.ym) + ': ' + x.f(F0[x.k]) + (x.k === 'pAR' ? ' (' + F0.pARf + ')' : x.k === 'pUS' ? ' (CPI 12 meses)' : '')}</div></div>`).join('');
      $$('#fut-vars .md-lab-var').forEach(div => { const k = div.dataset.v, inp = $('input', div); inp.oninput = () => { FV = mover(FV, k, +inp.value, $('#fut-fisher').checked); pintarFut(); }; });
    }
    function futuro(v, th) { return v.S * Math.pow((1 + v.i) / (1 + v.rf + (th == null ? v.th : th) * v.embi), v.n / 365); }
    function a3(n) {
      if (modoFut !== 'hoy' || !CO.curva || !CO.curva_fecha) return null;
      const f0 = new Date(CO.curva_fecha), obj = n;
      let mejor = null; CO.curva.forEach(c => { const dd = Math.round((new Date(c.vence) - f0) / 864e5); if (dd > 0 && (!mejor || Math.abs(dd - obj) < Math.abs(mejor.dd - obj))) mejor = Object.assign({ dd }, c); });
      return mejor;
    }
    function pintarFut() {
      const v = FV, x = n => n * v.n / 365;
      $$('#fut-vars .md-lab-var').forEach(div => { const k = div.dataset.v, d = FDEF.find(z => z.k === k), cambio = k !== 'n' && k !== 'th' && Math.abs((v[k] || 0) - (F0[k] || 0)) > 1e-9;
        $('.lv-v', div).innerHTML = d.f(v[k]) + (cambio ? ` <small class="${v[k] > F0[k] ? 'pos' : 'neg'}">${k === 'embi' ? (v[k] > F0[k] ? '+' : '−') + nf(Math.abs(v[k] - F0[k]) * 1e4, 0) + ' pb' : pp(v[k] - F0[k], 2)}</small>` : ''); $('input', div).value = v[k]; });
      const rAR = (1 + v.i) / (1 + v.pAR) - 1, rUS = (1 + v.rf) / (1 + v.pUS) - 1, F = futuro(v), F_0 = futuro(v, 0);
      const ppp = v.S * Math.pow((1 + v.pAR) / (1 + v.pUS), v.n / 365), remF = ok(v.rem) ? v.S * Math.pow(1 + v.rem, v.n / 365) : null;
      const c = a3(v.n), real = modoFut === 'per' && F0.jFin != null ? (M[F0.jFin].tc_cierre) : null;
      $('#lab-ec19').innerHTML = ec('1.9', 'Dólar futuro integrado (las cinco variables)',
        'F<sub>n</sub> = S × [ (1 + r<sub>AR</sub>) × (1 + π<sub>AR</sub>) ]<sup>n÷365</sup> ÷ [ (1 + r<sub>US</sub>) × (1 + π<sub>US</sub>) + θ × EMBI ]<sup>n÷365</sup>',
        [['S', 'dólar de hoy (A3500)'], ['r<sub>AR</sub>, π<sub>AR</sub>', 'tasa real e inflación esperada en pesos: su producto es la tasa en pesos i<sub>ARS</sub> (Fisher, Ec. 1.3)'], ['r<sub>US</sub>, π<sub>US</sub>', 'tasa real e inflación de EE. UU.: su producto es rf'],
          ['EMBI', 'riesgo país en tanto por uno; θ (0 a 1) es cuánto lleva la tasa en dólares contra la que se arbitra'], ['n', 'días al vencimiento'], ['prima', 'lo que el mercado cobra por encima: A3 ÷ F<sub>n</sub> − 1']],
        `a ${mes(v.ym)}, n = ${nf(v.n, 0)} días, θ = ${nf(v.th, 2)}: ${tc(v.S)} × [(1 + ${pc(rAR)}) × (1 + ${pc(v.pAR)})]<sup>${nf(v.n / 365, 2)}</sup> ÷ [(1 + ${pc(rUS, 2)}) × (1 + ${pc(v.pUS, 2)}) + ${nf(v.th, 2)} × ${pc(v.embi, 2)}]<sup>${nf(v.n / 365, 2)}</sup> = <b>${tc(F)}</b> (${pcs(F / v.S - 1)}).` +
        (c ? ` A3 (${c.contrato}, ${c.dd} días): ${tc(c.ajuste)}; prima de mercado sobre la fórmula ${pcs(c.ajuste / futuro(Object.assign({}, v, { n: c.dd })) - 1)}.` : '') +
        (real ? ` El dólar terminó en ${tc(real)}: ${real > F ? 'por encima del' : 'por debajo del'} de indiferencia, ${real > F ? 'tener pesos a tasa perdió' : 'tener pesos a tasa ganó'}.` : ''));
      // cascada en pesos por logaritmos
      const L = [['Inflación AR π_AR', Math.log(1 + v.pAR), 'pAR'], ['Inflación EE. UU. π_US', -Math.log(1 + v.pUS), 'pUS'], ['Tasa real AR r_AR', Math.log(1 + rAR), 'i'],
        ['Tasa real EE. UU. r_US', -Math.log(1 + rUS), 'rf'], ['Riesgo país θ·EMBI', -Math.log((1 + v.rf + v.th * v.embi) / (1 + v.rf)), 'embi']];
      const tot = L.reduce((a, z) => a + z[1], 0), dF = F - v.S;
      const pasos = L.map(([n, l]) => { const ap = Math.abs(tot) > 1e-12 ? dF * l / tot : v.S * x(l); return { n, v: ap, tip: G.tTip(n, [['ln(1 + x) × n ÷ 365', nf(x(l) * 100, 2) + ' %'], ['Aporte', nf(ap, 1) + ' ARS/USD']], 'Reparto de F − S en proporción a cada logaritmo.') }; })
        .concat([{ n: 'F − S', v: dF, total: true, tip: G.tTip('Ec. 1.9', [['Dólar de partida S', tc(v.S)], ['Futuro F_n', tc(F)], ['F − S', nf(dF, 1) + ' ARS/USD'], ['F ÷ S − 1', pcs(F / v.S - 1)]]) }]);
      G.cascada('#md-fut-casc', pasos, { unidad: 'n', periodo: `${nf(v.n, 0)} días desde ${mes(v.ym)}` });
      const items = [['Paridad del poder adquisitivo (Δq = 0)', ppp, C.s[3], 'S × [(1 + π_AR) ÷ (1 + π_US)]^(n/365)'], ['Ec. 1.9 con θ = 0 (Tesoro)', F_0, C.s[7], 'S × [(1 + i) ÷ (1 + rf)]^(n/365)'],
        ['Ec. 1.9 con θ = ' + nf(v.th, 2), F, C.s[0], 'S × [(1 + i) ÷ (1 + rf + θ·EMBI)]^(n/365)'], ['REM (devaluación esperada)', remF, C.s[4], 'S × (1 + REM 12 m)^(n/365)'],
        ['A3 (contrato más cercano)', c ? c.ajuste : null, C.real, c ? c.contrato + ' · ' + c.dd + ' días' : 'sólo con punto de partida «hoy»'], ['Lo que pasó (cierre DESAB)', real, C.sube, real ? 'dólar de cierre al fin del período' : 'sólo con un período cerrado']].filter(z => ok(z[1]));
      G.barras('#md-fut-bar', { cats: items.map(z => z[0]), series: [{ n: 'ARS por USD', d: items.map(z => z[1]), colores: items.map(z => z[2]), tips: items.map(z => G.tTip(z[0], [['Operación', z[3]], ['Dólar', tc(z[1])], ['Contra hoy', pcs(z[1] / v.S - 1)], ['Contra la Ec. 1.9', pcs(z[1] / F - 1)]])) }] },
        { unidad: 'n', horizontal: true, etiq: 230, periodo: `${nf(v.n, 0)} días desde ${mes(v.ym)}` });
      // sensibilidad del futuro
      const sens = [['i', 'Tasa en pesos +1 pp'], ['rf', 'Tasa de EE. UU. +1 pp'], ['pUS', 'Inflación de EE. UU. +1 pp'], ['pAR', 'Inflación local +1 pp'], ['embi', 'EMBI +100 pb']].map(([k, n]) => {
        const sin = futuro(mover(v, k, v[k] + 0.01, false)) - F, con = futuro(mover(v, k, v[k] + 0.01, true)) - F;
        const sg = z => (z > 0.05 ? '+' : z < -0.05 ? '−' : '') + nf(Math.abs(z), 1) + ' ARS/USD';
        return [n, sg(sin), sg(con), pcs(con / F, 2)];
      });
      $('#fut-sens').innerHTML = `<h3 class="md-h3">Cuánto mueve al futuro cada variable</h3>` + tabla(['Si sube…', 'Sin Fisher (sólo tasas)', 'Con Fisher (la inflación arrastra la tasa)', 'Con Fisher, % del futuro'], sens);
    }
    $('#fut-hoy').onclick = () => { modoFut = 'hoy'; iniFut(); };
    $('#fut-per').onclick = () => { modoFut = 'per'; iniFut(); };
    $('#fut-reset').onclick = () => iniFut();
    $('#fut-fisher').onchange = () => { };

    elegirPer(per);
    pintarPeliculas();
    iniFut();
  }

  // ================================================================== C3 · remedición
  async function vRemedicion(app) {
    const [R, MAC] = await Promise.all([datos('remedicion'), datos('macro')]);
    const E = R.ejercicios, ejs = E.map(x => x.ej);
    const ref = marcoCap(app, 'manual-remedicion', ejs, e => pintarEj(e));
    const cuerpo = ref.cuerpo;
    const X26 = E.find(x => x.ej === 2026) || E[E.length - 1];
    const COL = { 'Diferencia de cambio de compras (proveedores)': G.C.baja, 'Diferencia de cambio de ventas (clientes)': G.C.sube, 'Saldos en USD llevados al cambio de cierre': G.C.s[4], 'RECPAM': G.C.s[3], 'Exposición de mercadería y combustible': G.C.s[2], 'Exposición de valores cobrados': G.C.s[7], 'Otras': G.C.ant };
    const CORTO = { 'Diferencia de cambio de compras (proveedores)': 'Compras', 'Diferencia de cambio de ventas (clientes)': 'Ventas', 'Saldos en USD llevados al cambio de cierre': 'Saldos al cierre', 'RECPAM': 'RECPAM', 'Exposición de mercadería y combustible': 'Mercadería', 'Exposición de valores cobrados': 'Valores', 'Otras': 'Otras' };
    const PMAX = Object.entries(X26.piezas || {}).sort((p, q) => Math.abs(q[1]) - Math.abs(p[1]))[0];
    const NEG = E.filter(x => x.ej <= 2026 && x.total < 0), PEOR = E.reduce((a, x) => x.total < a.total ? x : a, E[0]), MEJOR = E.reduce((a, x) => x.total > a.total ? x : a, E[0]);
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 3 · Parte I · La macro en el resultado</div>
      <h1 class="tit">La remedición en pesos parece una pérdida grande, pero casi toda es contable: lo que DESAB pierde de verdad en dólares es lo que tiene en pesos</h1>
      <p class="bajada">En ${ejL(X26.ej)} la remedición en pesos dio ${mus(X26.total)}. La pieza más grande es ${PMAX ? CORTO[PMAX[0]].toLowerCase() + ' (' + mus(PMAX[1]) + ')' : '–'}. La diferencia de cambio de las compras en dólares no existe en dólares: tiene su espejo en la tenencia de stock. La pérdida real en dólares sale de la posición neta en pesos.</p>
      ${indice([['c3-que', 'Qué es'], ['c3-momentos', 'Los momentos del tipo de cambio'], ['c3-piezas', 'Las piezas'], ['c3-espejo', 'Espejo y pérdida real'], ['c3-ej', 'El ejercicio elegido'], ['c3-explorar', 'Explorar'], ['c3-pelicula', 'La película'], ['c3-reducida', 'Fórmula reducida']])}

      ${sec('c3-que', '3.1 · Qué es', 'DESAB lleva los libros en pesos y se mide en dólares: la remedición es el puente entre las dos monedas', 'El tablero toma el resultado en pesos de las cuentas de cambio y reexpresión de cada mes y lo divide por el tipo de cambio de ese mes. Por eso mezcla tres cosas: un efecto real (lo que se pierde o se gana en dólares por tener pesos) y dos efectos de registro (la diferencia de cambio de partidas que ya están en dólares y el ajuste por inflación).')}
      ${ec('3.1', 'Remedición del tablero', 'Remedición<sub>USD</sub> = Σ<sub>mes</sub> (resultado en $ de las cuentas de cambio y reexpresión)<sub>mes</sub> ÷ E<sub>mes</sub>', [['cuentas', '410110001/002/003 (ventas y valores), 510603005 (compras, reexpresión y RECPAM), 410602003 (exposición de mercadería)'], ['E<sub>mes</sub>', 'tipo de cambio de referencia de DESAB del mes'], ['sin', 'asientos de cierre, apertura y ajuste por inflación']], `${ejL(X26.ej)}: ${mus(X26.total)}; métrica oficial ${mus(X26.oficial.remedicion)}.`)}
      </section>

      ${sec('c3-momentos', '3.2 · Los momentos del tipo de cambio', 'Cada operación en dólares pasa por cinco tipos de cambio, y cada uno tiene una regla', 'La línea muestra el camino de una venta (o una compra) en dólares a plazo. Las flechas punteadas son valuaciones: no mueven caja, pero cambian el resultado en pesos.')}
      <div class="graf"><h3>Figura 3.1 · Qué tipo de cambio se usa en cada momento</h3><p class="sub">Venta en USD a plazo cobrada en pesos. Pasá el cursor por cada momento.</p><div id="md-d31" class="md-diag"></div></div>
      ${tabla(['Momento', 'Tipo de cambio', 'Qué registra', 'Cuenta'], [
        ['Factura (compra o venta)', 'BNA divisa del día de la factura (Clarion)', 'El crédito o la deuda en pesos al dólar del día', 'Deudores 110301 / Proveedores 210101'],
        ['Entrega del bien', 'El de la factura (el precio ya está fijado en USD)', 'Sale el stock al costo; el margen en pesos incluye la tenencia', 'Costo 5101'],
        ['Cierre de mes', 'Dólar de cierre (A3500 o BNA del último día hábil)', 'Los saldos abiertos en USD se llevan al dólar de cierre', '510603005003 «Ajuste por reexpresión»'],
        ['Cobro o pago', 'BNA del día del cobro o del pago', 'Nota de débito por diferencia de cambio al cliente o del proveedor', '410110001 por plaza · 510603005001'],
        ['Compra del dólar futuro', 'Precio del futuro del día (A3); liquida al A3500 del último día hábil del mes', 'Diferencia diaria en pesos contra el ajuste de A3', 'Resultado por operaciones de cobertura']])}
      </section>

      ${sec('c3-piezas', '3.3 · Las piezas', 'La remedición tiene seis piezas, y cada una tiene su fórmula', '')}
      ${ec('3.2', 'Diferencia de cambio de compras', '−Σ factura<sub>USD</sub> × (1 − E<sub>factura</sub> ÷ E<sub>pago</sub>)', [['factura<sub>USD</sub>', 'compra en dólares a plazo (Corteva, BASF, Atanor…)'], ['E', 'BNA del día de la factura y del pago']], `${ejL(X26.ej)}: ${mus((X26.piezas || {})['Diferencia de cambio de compras (proveedores)'])}.`)}
      ${ec('3.3', 'Diferencia de cambio de ventas', '+Σ factura<sub>USD</sub> × (1 − E<sub>factura</sub> ÷ E<sub>cobro</sub>)', [['factura<sub>USD</sub>', 'venta en dólares a plazo cobrada en pesos'], ['NDV', 'la nota de débito al cliente por la diferencia']], `${ejL(X26.ej)}: ${mus((X26.piezas || {})['Diferencia de cambio de ventas (clientes)'])}.`)}
      ${ec('3.4', 'Saldos en dólares al cambio de cierre', '−(deuda<sub>USD</sub> − créditos<sub>USD</sub>) × (1 − E<sub>libros</sub> ÷ E<sub>cierre</sub>)', [['deuda − créditos', 'posición neta en dólares abierta al cierre'], ['E<sub>cierre</sub>', 'dólar del 30/06']], `${ejL(X26.ej)}: ${mus((X26.piezas || {})['Saldos en USD llevados al cambio de cierre'])}.`)}
      ${ec('3.5', 'RECPAM', '−N × π<sub>AR</sub> ÷ E', [['N', 'posición monetaria neta en pesos'], ['π<sub>AR</sub>', 'inflación del período (índice FACPCE)']], `${ejL(X26.ej)}: ${mus((X26.piezas || {})['RECPAM'])}. <b>Es un ajuste por inflación que entra por error</b>: su concepto («RECPAN») no dice «inflación» y no se lo excluye como a los otros.`)}
      </section>

      ${sec('c3-espejo', '3.4 · Espejo y pérdida real', 'Una deuda en dólares no pierde dólares: la diferencia de cambio de compras tiene su espejo en la tenencia de stock', 'DESAB debía USD 100.000 a Corteva y pagó USD 100.000. En pesos aparece una nota de débito; en dólares no pasó nada. Esa nota tiene su contrapartida: el stock comprado con esa deuda se vende al dólar nuevo y el margen en pesos sube (la tenencia).')}
      <div class="graf"><h3>Figura 3.2 · Por qué la diferencia de cambio de compras no es una pérdida en dólares</h3><p class="sub">Factura de USD 100.000 a ${tc(1436)}, pagada a ${tc(1525)}. Continua: flujo; punteada: efecto contable sin caja.</p><div id="md-d32" class="md-diag"></div></div>
      ${ec('3.6', 'Lo que se pierde de verdad en dólares', 'Pérdida<sub>USD</sub> = −N ÷ E₀ × δ   con δ = 1 − E₀ ÷ E₁', [['N', 'posición monetaria neta en pesos (caja, cheques y clientes en pesos menos deudas en pesos)'], ['δ', 'devaluación medida en dólares']], 'la mide el método temporal de la contabilidad en dólares (capítulo 2).')}
      ${ec('3.7', 'Con la tasa que ganan los pesos', 'Resultado<sub>USD</sub> = N ÷ E₀ × [(1 + i) ÷ (1 + d) − 1] ≈ N ÷ E₀ × [r<sub>real</sub> + π<sub>US</sub> − Δq]', [['i', 'tasa que ganan los pesos (aparece en «Intereses en pesos»)'], ['r<sub>real</sub>', '(1 + i) ÷ (1 + π_AR) − 1'], ['Δq', 'cambio del tipo de cambio real']], 'por eso la remedición, la tenencia y los intereses en pesos se leen juntos.')}
      </section>

      ${sec('c3-ej', '3.5 · El ejercicio elegido', '<span id="c3-ej-tit"></span>', '')}
      <div class="kpis k4" id="c3-kpis"></div>
      <div class="r2">${graf('md-c3-casc', 'Figura 3.3 · Las piezas de la remedición', 'M USD del ejercicio · resultado en $ ÷ TC de referencia del mes', 'Fuente: Clarion (asientos_items), cuentas de la Ec. 3.1. Tocá una barra para ver sus cuentas.')}
      ${graf('md-c3-juntas', 'Figura 3.4 · Leídas juntas: remedición, tenencia e intereses en pesos', 'M USD del ejercicio · rentas de la macro del resultado repetible', 'Fuente: resultado repetible de DESAB (métrica oficial) y contabilidad en dólares por el método temporal (cierre RT 54).')}</div>
      <p class="md-lectura" id="c3-lectura"></p>
      <div id="c3-recpan"></div>
      </section>

      ${sec('c3-explorar', '3.6 · Explorar', 'Dónde se genera: por sucursal, por proveedor, por cliente y por cuenta', 'Las pérdidas quedan donde se asentaron, no necesariamente en el negocio que generó el riesgo: las compras centrales asientan la diferencia de cambio de todos los proveedores. Tocá una barra para ver sus cuentas y asientos.')}
      <div class="r2">${graf('md-c3-suc', 'Figura 3.5 · Por sucursal', 'M USD del ejercicio · todas las piezas', 'Fuente: Clarion, sucursal del asiento.', 'alto')}
      ${graf('md-c3-prov', 'Figura 3.6 · Por proveedor (diferencia de cambio de compras)', 'M USD del ejercicio · notas de débito y crédito por diferencia de cambio', 'Fuente: Clarion, proveedor del asiento.', 'alto')}</div>
      <div class="r2">${graf('md-c3-cli', 'Figura 3.7 · Por cliente (diferencia de cambio de ventas)', 'M USD del ejercicio · notas de débito por diferencia de cambio a clientes', 'Fuente: Clarion, cliente del asiento.', 'alto')}
      ${graf('md-c3-cta', 'Figura 3.8 · Por cuenta contable', 'M USD del ejercicio · tocá una cuenta para ver sus asientos', 'Fuente: Clarion.', 'alto')}</div>
      </section>

      ${sec('c3-pelicula', '3.7 · La película', `La remedición fue negativa en ${NEG.length} de ${E.filter(x => x.ej <= 2026).length} ejercicios cerrados, y no sigue sólo a la devaluación: depende de la posición en dólares de cada año`, `El peor fue ${ejL(PEOR.ej)} (${mus(PEOR.total)}) y el mejor ${ejL(MEJOR.ej)} (${mus(MEJOR.total)}), un año en que el dólar más que se triplicó. Lo que decide el signo es qué pieza pesa más: en ${ejL(MEJOR.ej)}, ${Object.entries(MEJOR.piezas || {}).sort((p, q) => q[1] - p[1]).slice(0, 2).map(([k, v]) => CORTO[k].toLowerCase() + ' ' + mus(v)).join(' y ')}.`)}
      ${graf('md-c3-hist', 'Figura 3.9 · Remedición por pieza y por ejercicio', 'M USD por ejercicio · barras apiladas por pieza; la línea es el total', 'Fuente: Clarion; EJ27 hasta el último mes con datos.', 'alto')}
      ${graf('md-c3-mes', 'Figura 3.10 · Remedición mes a mes, últimos 36 meses', 'M USD por mes', 'Fuente: Clarion. Junio concentra la reexpresión de cierre; octubre de 2026, el reverso de la provisión de septiembre.')}
      </section>

      ${sec('c3-reducida', '3.8 · Fórmula reducida', 'Para el tablero, la remedición se mira neta de su espejo', '')}
      ${rec('especial', 'Fórmulas para el tablero', `<p class="md-f">Efecto real de la macro sobre el capital de trabajo = remedición + tenencia + intereses en pesos</p><p class="md-f">≈ N ÷ E₀ × (r<sub>real</sub> + π<sub>US</sub> − Δq)</p><p>La remedición sola exagera: la diferencia de cambio de las compras en dólares vuelve en la tenencia. El RECPAM anual («RECPAN») hay que sacarlo de esta línea, porque es inflación y no cambio.</p>`)}
      </section>`;
    ligarIndice(cuerpo);
    diagrama('md-d31', {
      alto: 300, titulo: 'Momentos del tipo de cambio', nodos: [
        { id: 'f', x: 10, y: 110, w: 170, h: 70, t: 'Factura', s: 'E_factura (BNA)', tipo: 'act', tip: 'Se fija el precio en USD y el crédito en pesos al dólar del día.' },
        { id: 'e', x: 210, y: 110, w: 170, h: 70, t: 'Entrega', s: 'costo al dólar histórico', tipo: 'hoja', tip: 'Sale el stock. Si se compró a un dólar más bajo, el margen en pesos incluye tenencia.' },
        { id: 'c', x: 410, y: 110, w: 170, h: 70, t: 'Cierre de mes', s: 'E_cierre (A3500)', tipo: 'riesgo', tip: 'Valuación: el saldo abierto en USD se lleva al dólar de cierre. No mueve caja.' },
        { id: 'k', x: 610, y: 110, w: 170, h: 70, t: 'Cobro o pago', s: 'E_cobro (BNA)', tipo: 'act', tip: 'Se cobra en pesos al dólar del día y se emite la nota de débito por la diferencia.' },
        { id: 'fu', x: 810, y: 110, w: 170, h: 70, t: 'Dólar futuro', s: 'F hoy · liquida A3500', tipo: 'res', tip: 'Si se cubre: se compra a F el día de la factura y liquida contra el A3500 del último día hábil del mes de vencimiento.' }],
      flechas: [{ de: 'f', a: 'e', t: 'precio fijo en USD' }, { de: 'e', a: 'c', t: 'valuación', punt: true }, { de: 'c', a: 'k', t: 'reverso y ND', punt: true }, { de: 'f', a: 'fu', t: 'cobertura', punt: true, curva: -260 }, { de: 'k', a: 'fu', t: 'compensa', punt: true }]
    });
    diagrama('md-d32', {
      alto: 360, titulo: 'Espejo', nodos: [
        { id: 'deu', x: 20, y: 30, w: 250, h: 80, t: 'Deuda con Corteva', s: 'USD 100.000\nen pesos: 143,6 M → 152,5 M', tipo: 'act', tip: 'La deuda está en dólares. En pesos crece 8,9 M porque subió el dólar; en dólares sigue siendo USD 100.000.' },
        { id: 'nd', x: 370, y: 30, w: 250, h: 80, t: 'Nota de débito', s: '−8,9 M $ ÷ 1.525 = −USD 5.836', tipo: 'riesgo', tip: 'Diferencia de cambio de compras: 100.000 × (1 − 1.436 ÷ 1.525) = USD 5.836. Es una pérdida sólo en los libros en pesos.' },
        { id: 'st', x: 20, y: 200, w: 250, h: 80, t: 'Stock comprado', s: 'costo 143,6 M $\nse vende a USD al dólar nuevo', tipo: 'act', tip: 'El stock quedó valuado al dólar de la compra. Al venderlo al dólar nuevo, el margen en pesos sube.' },
        { id: 'te', x: 370, y: 200, w: 250, h: 80, t: 'Tenencia de stock', s: '+USD 5.836', tipo: 'riesgo', tip: 'La parte del margen contable que excede el margen a costo de reposición: es el espejo de la nota de débito.' },
        { id: 'ne', x: 730, y: 110, w: 240, h: 90, t: 'Neto en dólares', s: 'USD 0', tipo: 'res', tip: 'Deuda en USD que financia stock en USD: no hay pérdida en dólares. Sólo hay pérdida real si la deuda en USD financia pesos (Ec. 3.6).' }],
      flechas: [{ de: 'deu', a: 'nd', t: 'sube el dólar', punt: true }, { de: 'st', a: 'te', t: 'se vende', punt: true }, { de: 'deu', a: 'st', t: 'financia' }, { de: 'nd', a: 'ne', t: '−' }, { de: 'te', a: 'ne', t: '+' }]
    });
    // película
    const piezas = R.piezas.filter(p => E.some(x => (x.piezas || {})[p]));
    G.barras('#md-c3-hist', { cats: E.map(x => ejL(x.ej)), series: piezas.map(p => ({ n: CORTO[p], d: E.map(x => (x.piezas || {})[p] || 0), color: COL[p], apilado: true, tips: E.map(x => G.tTip(ejLargo(x.ej) + ' · ' + p, [['Pieza', mus((x.piezas || {})[p])], ['Total del ejercicio', mus(x.total)], ['Fórmula', R.formula[p] || '']])) })) },
      { unidad: 'M', etiquetas: false, lineas: [{ n: 'Total', d: E.map(x => x.total), color: G.C.real }], alClic: j => elegir(E[j].ej) });
    const mm = R.mensual.slice(-36);
    G.barras('#md-c3-mes', { cats: mm.map(m => m.ym), series: [{ n: 'Remedición', d: mm.map(m => m.total), colores: mm.map(m => m.total >= 0 ? G.C.sube : G.C.baja), tips: mm.map(m => G.tTip(mes(m.ym), piezas.filter(p => m[p]).map(p => [CORTO[p], mus(m[p])]).concat([['Total', mus(m.total)]]))) }] }, { unidad: 'M' });
    function elegir(e) { guardarEj(e); $$('.md-ejbar button', app).forEach(b => b.classList.toggle('act', valEj(b.dataset.e) === e)); pintarEj(e); $('#c3-ej').scrollIntoView({ behavior: 'smooth' }); }

    function pintarEj(e) {
      const x = E.find(z => z.ej === e); if (!x) return;
      const mac = (MAC.ejercicios || []).find(z => z.ej === e) || {};
      const o = x.oficial || {}, P = x.piezas || {};
      $('#c3-ej-tit').textContent = `${ejLargo(e)}: remedición ${mus(x.total)}, con devaluación de ${pc(mac.devaluacion)} e inflación de ${pc(mac.infl_ar)}`;
      const neto = (o.remedicion || 0) + (o.tenencia || 0) + (o.intereses || 0);
      $('#c3-kpis').innerHTML = [kpi('Remedición en pesos', mus(x.total), 'oficial ' + mus(o.remedicion), 'Σ resultado en $ ÷ TC del mes'),
        kpi('Tenencia de stock (espejo)', mus(o.tenencia), 'margen contable − margen a reposición'), kpi('Intereses en pesos', mus(o.intereses), 'cobrados a clientes − costo financiero comercial'),
        kpi('Neto de las tres', mus(neto), 'remedición + tenencia + intereses'), kpi('Remedición en dólares (temporal)', mus(x.dolares_temporal), 'contabilidad en USD, cierre RT 54', 'Partidas monetarias en pesos al dólar de cierre, no monetarias al dólar histórico: la pérdida real por tener pesos.'),
        kpi('RECPAM metido en la remedición', mus(x.recpan_en_remedicion), 'debería ir con el ajuste por inflación'), kpi('Devaluación · inflación', pc(mac.devaluacion) + ' · ' + pc(mac.infl_ar), 'Δ tipo de cambio real ' + pcs(mac.tcr_var)), kpi('Rinde en USD tener pesos', pcs(mac.carry_pesos_usd), 'capítulo 1, Fig. 1.9')].join('');
      const orden = R.piezas.filter(p => P[p]);
      G.cascada('#md-c3-casc', orden.map(p => ({ n: CORTO[p], v: P[p], color: COL[p], tip: G.tTip(p, [['M USD', mus(P[p])], ['Fórmula', R.formula[p] || '']], 'Tocá para ver las cuentas.') })).concat([{ n: 'Remedición', v: x.total, total: true }]),
        { unidad: 'M', periodo: ejLargo(e), alClic: p => { if (!p.total) verCuentas(x, Object.keys(CORTO).find(k => CORTO[k] === p.n)); } });
      const pasos = [{ n: 'Remedición', v: o.remedicion, tip: G.tTip('Remedición (oficial)', [['M USD', mus(o.remedicion)]]) }, { n: 'Tenencia', v: o.tenencia, tip: G.tTip('Tenencia de stock', [['M USD', mus(o.tenencia)]], 'Espejo de la diferencia de cambio de compras.') },
        { n: 'Intereses en pesos', v: o.intereses, tip: G.tTip('Intereses en pesos', [['M USD', mus(o.intereses)]], 'Lo que ganaron los pesos a plazo con los clientes.') }, { n: 'Neto', v: neto, total: true }];
      G.cascada('#md-c3-juntas', pasos.filter(p => p.v != null), { unidad: 'M', periodo: ejLargo(e) });
      $('#c3-lectura').innerHTML = `<b>Lectura.</b> La remedición de ${ejL(e)} (${mus(o.remedicion)}) se compensa en parte con la tenencia (${mus(o.tenencia)}) y los intereses en pesos (${mus(o.intereses)}): el neto de la macro sobre el capital de trabajo es <b>${mus(neto)}</b>. ` +
        (x.dolares_temporal != null ? `La contabilidad en dólares, que no tiene el artefacto, da ${mus(x.dolares_temporal)} por las partidas en pesos.` : '');
      $('#c3-recpan').innerHTML = x.recpan_en_remedicion && Math.abs(x.recpan_en_remedicion) > 0.01 ? rec('alerta', 'Decisión pendiente · RECPAM dentro de la remedición', `<p>En ${ejL(e)} entraron ${mus(x.recpan_en_remedicion)} de RECPAM (asiento «RECPAN») en la remedición. Los demás ajustes por inflación se excluyen porque su concepto dice «inflación»; éste no. Si se reclasifica, la remedición de ${ejL(e)} pasa de ${mus(x.total)} a ${mus(x.total - x.recpan_en_remedicion)}. Lo decide la Dirección: cambia la métrica oficial de todos los tableros.</p>`) : '';
      const barH = (sel, ab, tit, colorPor) => {
        const a = ab && ab[e]; if (!a) { $(sel).innerHTML = '<p class="aviso">Sin datos para este ejercicio.</p>'; return; }
        const f = a.filas.slice().sort((p, q) => p.usd - q.usd);
        G.barras(sel, { cats: f.map(z => z.n), series: [{ n: tit, d: f.map(z => z.usd), colores: f.map(z => z.usd >= 0 ? G.C.sube : G.C.baja), tips: f.map(z => G.tTip(z.n, [['M USD', mus(z.usd)], ['% del total', pc(z.usd / a.total)]], colorPor)) }] }, { unidad: 'M', horizontal: true, etiq: 190, periodo: ejLargo(e) });
        $(sel).style.height = Math.max(300, f.length * 20 + 50) + 'px'; const c = echarts.getInstanceByDom($(sel)); if (c) c.resize();
      };
      // sucursales con el detalle por pieza en el globo
      const S = (R.sucursales || {})[e] || [];
      const fS = S.slice().sort((p, q) => p.total - q.total);
      G.barras('#md-c3-suc', { cats: fS.map(z => z.n), series: [{ n: 'Remedición', d: fS.map(z => z.total), colores: fS.map(z => z.total >= 0 ? G.C.sube : G.C.baja), tips: fS.map(z => G.tTip(z.n, orden.filter(p => z[p]).map(p => [CORTO[p], mus(z[p])]).concat([['Total', mus(z.total)]]), 'COMPRAS y GLOBAL asientan centralmente la diferencia de cambio de proveedores y la reexpresión de cierre.')) }] }, { unidad: 'M', horizontal: true, etiq: 170, periodo: ejLargo(e) });
      $('#md-c3-suc').style.height = Math.max(300, fS.length * 20 + 50) + 'px'; (echarts.getInstanceByDom($('#md-c3-suc')) || { resize() { } }).resize();
      barH('#md-c3-prov', R.proveedores, 'Diferencia de cambio', 'Notas de débito y crédito por diferencia de cambio del proveedor.');
      barH('#md-c3-cli', R.clientes, 'Diferencia de cambio', 'Notas de débito al cliente por la suba del dólar entre la factura y el cobro.');
      const ct = (x.cuentas || []).slice().sort((p, q) => p.usd - q.usd);
      G.barras('#md-c3-cta', { cats: ct.map(z => z.cuenta), series: [{ n: 'M USD', d: ct.map(z => z.usd), colores: ct.map(z => z.usd >= 0 ? G.C.sube : G.C.baja), tips: ct.map(z => G.tTip(z.cuenta, [['Cuenta', z.cta], ['Pieza', z.pieza], ['M USD', mus(z.usd)], ['Pesos', '$ ' + nf(z.ars / 1e6, 1) + ' M'], ['Renglones', nf(z.n, 0)]], 'Tocá para ver los asientos.')) }] },
        { unidad: 'M', horizontal: true, etiq: 210, periodo: ejLargo(e), alClic: j => CTX.D.abrir(ct[j].cuenta, CTX.nivelAsientos(ct[j].cta, `${e - 1}-07`, `${e}-06`, ct[j].cuenta)) });
      $('#md-c3-cta').style.height = Math.max(300, ct.length * 20 + 50) + 'px'; (echarts.getInstanceByDom($('#md-c3-cta')) || { resize() { } }).resize();
    }
    function verCuentas(x, p) {
      const ct = (x.cuentas || []).filter(z => z.pieza === p);
      CTX.D.abrir(p + ' · ' + ejL(x.ej), async c => {
        c.innerHTML = `<h3>${esc(p)}</h3><p class="lead">${esc(R.formula[p] || '')}</p>` + tabla(['Cuenta', 'Descripción', 'M USD', 'Renglones'], ct.map(z => ({ cls: 'clic', data: z.cta, c: [z.cta, esc(z.cuenta), mus(z.usd), nf(z.n, 0)] })));
        $$('tr.clic', c).forEach(t => t.onclick = () => { const z = ct.find(q => q.cta === t.dataset.k); CTX.D.sumar(z.cuenta, CTX.nivelAsientos(z.cta, `${x.ej - 1}-07`, `${x.ej}-06`, z.cuenta)); });
      });
    }
    pintarEj(ref.ej);
  }

  // ================================================================== C4 · cobertura
  async function vCobertura(app) {
    const [C, MAC] = await Promise.all([datos('cobertura'), datos('macro')]);
    const E = C.ejercicios, ejs = E.map(x => x.ej);
    const ref = marcoCap(app, 'manual-cobertura', ejs, e => pintarEj(e));
    const cuerpo = ref.cuerpo, H = C.hoy || {};
    const r26 = (C.real || {})['2026'] || {};
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 4 · Parte I · La macro y las decisiones</div>
      <h1 class="tit">Cubrirse con dólar futuro no gana plata: fija el resultado, y conviene sólo cuando se espera que el dólar suba más que lo que ya cobra el futuro</h1>
      <p class="bajada">En EJ26 un dólar futuro comprado al 30/06/2025 perdió ${pc(Math.abs((r26.largo || {}).res || 0))} y renovándolo cada mes ${pc(Math.abs(r26.res_rollo || 0))}, con precios reales de A3. Hoy el futuro a un año implica una devaluación de ${pc(H.dev_implicita_futuro)} y el REM espera ${pc(H.rem_dev)}.</p>
      ${indice([['c4-mecanica', 'La mecánica'], ['c4-arbol', 'Qué hacer en cada escenario'], ['c4-instr', 'Instrumentos'], ['c4-hoy', 'Hoy'], ['c4-ej', 'El ejercicio elegido'], ['c4-historia', 'La historia'], ['c4-reducida', 'Fórmula reducida']])}

      ${sec('c4-mecanica', '4.1 · La mecánica', 'El futuro paga la diferencia entre el dólar al vencimiento y el precio pactado, y el precio pactado ya trae la tasa en pesos', 'Se compra hoy un dólar para dentro de n días a un precio F que sale de la paridad cubierta (Ec. 1.5). Al vencimiento A3 liquida en pesos la diferencia entre el A3500 del último día hábil y F. Nadie entrega dólares.')}
      ${ec('4.1', 'Resultado del futuro', 'Resultado<sub>USD</sub> = nocional<sub>USD</sub> × (S<sub>T</sub> − F) ÷ S<sub>T</sub> ≈ nocional × [d − (i<sub>ARS</sub> − i<sub>USD</sub>)]', [['S<sub>T</sub>', 'A3500 del último día hábil del mes de vencimiento'], ['F', 'precio del futuro el día que se compra'], ['d', 'devaluación hasta el vencimiento'], ['i<sub>ARS</sub> − i<sub>USD</sub>', 'diferencia de tasas: lo que ya cobra el futuro']], `${ejL(2026)}: compra DLR may-26 a ${tc((r26.largo || {}).compra)}, liquida a ${tc((r26.largo || {}).liquida)} → ${pcs((r26.largo || {}).res)} del nocional.`)}
      ${ec('4.2', 'Pesos + futuro = dólar sintético', '(1 + i<sub>ARS</sub>) ÷ (1 + d) × (1 + d) ÷ (1 + i<sub>ARS</sub> − i<sub>USD</sub>) ≈ 1 + i<sub>USD</sub>', [['', 'tener pesos a tasa y comprar el futuro equivale a tener dólares que rinden la tasa en dólares']], 'por eso el futuro saca la ganancia o la pérdida del tipo de cambio real, sea cual sea su signo.')}
      </section>

      ${sec('c4-arbol', '4.2 · Qué hacer en cada escenario', 'Lo que decide es si la devaluación esperada supera lo que ya cobra el futuro, y en qué moneda está cada saldo', 'El árbol parte de la expectativa (REM y la propia) y termina en una operación concreta para la posición en pesos y otra para la operación comercial.')}
      <div class="graf"><h3>Figura 4.1 · Árbol de decisión de la cobertura</h3><p class="sub">Continua: operación. Punteada: condición de mercado. Pasá el cursor para ver la operación concreta.</p><div id="md-d41" class="md-diag"></div></div>
      ${tabla(['Escenario', 'Qué pasa', 'Operación financiera', 'Operación comercial'], [
        ['<b>Inflación > devaluación</b> (Δq < 0, el peso se aprecia)', 'Los pesos a tasa ganan en dólares; la estructura en pesos cuesta más en USD', 'No cubrirse. Colocar los pesos a tasa (caución, LECAP). Financiarse en dólares a tasa 0 o baja (Corteva, bancos en USD) y mantener la cobranza en pesos a tasa', 'Vender a plazo en pesos con recargo ≥ tasa; acortar el plazo de proveedores en pesos; no adelantar compras de stock en USD'],
        ['<b>Devaluación > inflación</b> (Δq > 0, salta el dólar)', 'Los pesos pierden en dólares; la estructura en pesos se licúa', 'Comprar dólar futuro por la posición neta en pesos (N ÷ E). Si hay incertidumbre, comprar un call de dólar (opción en A3) o armar un collar. Pasar deuda a pesos', 'Facturar en USD y acortar el cobro en pesos; cobrar en granos con el futuro vendido; adelantar compras de stock en USD'],
        ['<b>Futuro caro</b> (implícita > REM + 2 pp)', 'Cubrirse cuesta más que lo que se espera perder', 'Achicar la posición en pesos en vez de cubrirla (dolarizar cobranzas, pagar deudas en pesos)', 'Cobrar en USD o en granos'],
        ['<b>Futuro barato</b> (implícita < REM − 2 pp)', 'El mercado cobra poco por el riesgo', 'Cubrir con una sola posición larga, no renovando mes a mes', '—']])}
      ${rec('cfo', 'Nota para el CFO · Qué no se cubre', `<p>La deuda con Corteva ya está en dólares: comprar dólar futuro contra ella es tomar más posición en dólares, no cubrirse. Lo que se cubre es la <b>posición neta en pesos</b> (caja, cheques y clientes en pesos menos deudas en pesos) y la venta futura que se cobrará en pesos sin ajuste por dólar.</p>`)}
      </section>

      ${sec('c4-instr', '4.3 · Instrumentos', 'En el mercado argentino hay seis maneras de cubrirse, y no todas cuestan lo mismo', '')}
      ${tabla(['Instrumento', 'Qué hace', 'Cuándo conviene', 'Costo', 'Dónde'], [
        ['Dólar futuro (DLR)', 'Fija hoy el dólar de una fecha', 'Posición en pesos conocida y plazo definido', 'La diferencia de tasas (implícita); garantía en A3 y diferencias diarias', 'A3 Mercados, vía ALyC'],
        ['Opción call sobre dólar', 'Da el derecho a comprar a un precio; limita la pérdida y deja la ganancia', 'Incertidumbre alta o posición contingente (licitaciones, campaña)', 'La prima, pagada al inicio', 'A3 (opciones sobre DLR)'],
        ['Collar (call comprado + put vendido)', 'Banda de dólar: protege arriba y renuncia abajo', 'Cuando la prima del call es cara', 'Prima neta baja o cero', 'A3'],
        ['Bonos atados al dólar (dollar linked)', 'Pesos que ajustan por el A3500', 'Excedentes de caja en pesos a 3–12 meses', 'Tasa en USD baja', 'BYMA'],
        ['Cobertura con el mercado de dinero', 'Endeudarse en una moneda y colocar en la otra', 'Si hay crédito en USD barato (Corteva tasa 0) o en pesos', 'La diferencia de tasas entre el crédito y la colocación', 'Bancos, proveedores'],
        ['NDF en el exterior', 'Futuro sin entrega, liquidado en USD', 'Montos grandes o plazos largos sin liquidez local', 'Prima más alta y riesgo de contraparte', 'Bancos del exterior']])}
      </section>

      ${sec('c4-hoy', '4.4 · Hoy', `<span id="c4-hoy-tit"></span>`, '')}
      <div class="kpis k4" id="c4-kpis"></div>
      <div class="r2">${graf('md-c4-curva', 'Figura 4.2 · La curva del dólar futuro de A3', 'Ajuste del ' + (C.curva_fecha || '') + ' por vencimiento · ARS por USD y tasa implícita TNA', 'Fuente: A3 Mercados (DLR), ajustes diarios guardados por el módulo Granos.')}
      ${graf('md-c4-rem', 'Figura 4.3 · Devaluación esperada: REM contra lo que cobra el futuro', 'A 12 meses · %', 'Fuente: REM del BCRA y A3. Si la barra del futuro es más alta, cubrirse cuesta más que lo que se espera perder.')}</div>
      <p class="md-lectura" id="c4-lectura"></p>
      </section>

      ${sec('c4-ej', '4.5 · El ejercicio elegido', '<span id="c4-ej-tit"></span>', '')}
      <div class="kpis k4" id="c4-ejk"></div>
      <div id="c4-real"></div>
      </section>

      ${sec('c4-historia', '4.6 · La historia', `Cubrirse al cierre de cada ejercicio habría ganado en ${E.filter(x => x.res_largo > 0).map(x => ejL(x.ej)).join(', ')} y perdido en ${E.filter(x => x.res_largo < 0).map(x => ejL(x.ej)).join(', ')}`, 'Teórico con la tasa en pesos (BADLAR o TAMAR) y el dólar de liquidación. Arriba de la diagonal, la devaluación superó lo que cobraba el futuro y cubrirse ganó.')}
      <div class="r2">${graf('md-c4-hist', 'Figura 4.4 · Resultado de cubrirse al cierre del ejercicio anterior', '% del nocional · una posición a 12 meses contra renovar cada mes', 'Fuente: Ec. 4.1 con S = A3500 o TC de cierre de DESAB, F por la paridad cubierta.')}
      ${graf('md-c4-disp', 'Figura 4.5 · Devaluación que cobraba el futuro contra la que se dio', '% del ejercicio · cada punto es un ejercicio', 'Fuente: idem. Diagonal: el futuro acertó.')}</div>
      </section>

      ${sec('c4-reducida', '4.7 · Fórmula reducida', 'Una sola comparación decide si cubrirse', '')}
      ${rec('especial', 'Fórmula para el tablero', `<p class="md-f">Cubrirse conviene si  E[d] (REM) > (F ÷ S − 1)  ≈  TEA<sub>ARS</sub> − i<sub>USD</sub></p><p class="md-f">Monto a cubrir = posición neta en pesos N ÷ E</p><p>Con una sola posición larga, no renovando mes a mes: cada renovación vuelve a pagar la prima del momento (en EJ26 eso multiplicó la pérdida por casi tres).</p>`)}
      </section>`;
    ligarIndice(cuerpo);
    diagrama('md-d41', {
      alto: 430, titulo: 'Árbol de cobertura', nodos: [
        { id: 'exp', x: 20, y: 170, w: 190, h: 80, t: '¿Qué espero?', s: 'REM y visión propia\ncontra el futuro', tipo: 'riesgo', tip: 'Comparar la devaluación esperada con la que ya cobra el futuro (Fig. 4.3).' },
        { id: 'inf', x: 300, y: 50, w: 230, h: 80, t: 'Inflación > devaluación', s: 'el peso se aprecia (Δq < 0)', tipo: 'act', tip: 'El dólar sube menos que los precios. Los pesos a tasa ganan en dólares.' },
        { id: 'dev', x: 300, y: 290, w: 230, h: 80, t: 'Devaluación > inflación', s: 'salta el dólar (Δq > 0)', tipo: 'act', tip: 'El dólar sube más que los precios. Los pesos pierden en dólares.' },
        { id: 'o1', x: 620, y: 10, w: 360, h: 70, t: 'Financiera: no cubrir; pesos a tasa', s: 'caución, LECAP · deuda en USD a tasa 0', tipo: 'res', tip: 'Mantener la posición en pesos colocada a tasa; financiarse en dólares baratos (Corteva tasa 0).' },
        { id: 'o2', x: 620, y: 100, w: 360, h: 70, t: 'Comercial: vender en pesos con recargo', s: 'recargo ≥ tasa · no adelantar stock', tipo: 'res', tip: 'Cobrar el plazo en pesos a una tasa que le gane a la devaluación esperada.' },
        { id: 'o3', x: 620, y: 250, w: 360, h: 70, t: 'Financiera: comprar futuro o call', s: 'por N ÷ E · una sola posición', tipo: 'res', tip: 'Cubrir la posición neta en pesos con dólar futuro a la fecha de cobro, u opción call si la incertidumbre es alta.' },
        { id: 'o4', x: 620, y: 340, w: 360, h: 70, t: 'Comercial: facturar en USD o granos', s: 'acortar cobro en pesos · adelantar stock', tipo: 'res', tip: 'Pasar la venta a dólares o a granos con el futuro vendido; adelantar compras de stock en USD.' }],
      flechas: [{ de: 'exp', a: 'inf', t: 'E[d] < F/S − 1', punt: true }, { de: 'exp', a: 'dev', t: 'E[d] > F/S − 1', punt: true }, { de: 'inf', a: 'o1' }, { de: 'inf', a: 'o2' }, { de: 'dev', a: 'o3' }, { de: 'dev', a: 'o4' }]
    });
    // hoy
    $('#c4-hoy-tit').textContent = H.rem_dev != null ? `Al ${C.curva_fecha}: el futuro a un año cobra ${pc(H.dev_implicita_futuro)} y el REM espera ${pc(H.rem_dev)}` : 'Hoy';
    $('#c4-kpis').innerHTML = [kpi('Dólar mayorista', tc(H.spot), C.curva_fecha || ''), kpi('Futuro a ~12 meses', tc((H.futuro_12m || {}).ajuste), ((H.futuro_12m || {}).contrato || '') + ' · TNA ' + pc((H.futuro_12m || {}).tna)),
      kpi('Devaluación que cobra el futuro', pc(H.dev_implicita_futuro), 'F ÷ S − 1'), kpi('Devaluación esperada (REM)', pc(H.rem_dev), 'encuesta de ' + mes(H.rem_fecha) + ': ' + tc(H.rem_tc_12m)),
      kpi('Tasa en pesos (TEA)', pc(H.tasa_pesos_tea), 'TAMAR, Ec. 1.1'), kpi('Diferencia futuro − REM', pp((H.dev_implicita_futuro || 0) - (H.rem_dev || 0)), 'positiva: cubrirse es caro')].join('');
    $('#c4-lectura').innerHTML = H.lectura ? `<b>Lectura.</b> ${esc(H.lectura)}` : '';
    const cv = (C.curva || []).filter(z => z.ajuste);
    G.barras('#md-c4-curva', { cats: cv.map(z => z.contrato.slice(3, 5) + '-' + z.contrato.slice(7)), series: [{ n: 'Ajuste', d: cv.map(z => z.ajuste), color: G.C.real, tips: cv.map(z => G.tTip(z.contrato, [['Vence', z.vence], ['Ajuste', tc(z.ajuste)], ['Tasa implícita (TNA)', pc(z.tna)], ['Devaluación implícita', pc(z.ajuste / H.spot - 1)]])) }] },
      { unidad: 'n', etiquetas: false, lineas: [{ n: 'Tasa implícita TNA ×1000', d: cv.map(z => z.tna == null ? null : z.tna * 1000), color: G.C.s[0], punteada: true }] });
    G.barras('#md-c4-rem', { cats: ['REM (esperada)', 'Futuro (cobra)', 'Tasa en pesos TEA'], series: [{ n: '12 meses', d: [H.rem_dev, H.dev_implicita_futuro, H.tasa_pesos_tea], colores: [G.C.s[0], G.C.real, G.C.s[3]] }] }, { unidad: 'p', medida: 'Devaluación a 12 meses' });
    // historia teórica
    G.barras('#md-c4-hist', { cats: E.map(x => ejL(x.ej)), series: [{ n: 'Una posición a 12 meses', d: E.map(x => x.res_largo), colores: E.map(x => x.res_largo >= 0 ? G.C.sube : G.C.baja), tips: E.map(x => G.tTip(ejLargo(x.ej), [['Dólar al inicio', tc(x.spot_ini)], ['Tasa en pesos (' + (x.fuente_tasa || '') + ' TNA)', pc(x.tasa_pesos_ini)], ['Futuro teórico', tc(x.futuro_largo)], ['Liquida', tc(x.liquida)], ['Resultado', pcs(x.res_largo)]])) },
      { n: 'Renovando cada mes', d: E.map(x => x.res_rollo), color: G.C.ant }] }, { unidad: 'p', alClic: j => elegir(E[j].ej) });
    const pts = E.filter(x => x.dev_implicita != null && x.dev_real != null && x.dev_real < 3);
    const mx = Math.max(...pts.map(x => Math.max(x.dev_real, x.dev_implicita)));
    G.dispersion('#md-c4-disp', { puntos: pts.map(x => ({ x: x.dev_implicita, y: x.dev_real, n: ejL(x.ej), r: 11, color: x.dev_real > x.dev_implicita ? G.C.sube : G.C.baja, tip: G.tTip(ejLargo(x.ej), [['Cobraba el futuro', pc(x.dev_implicita)], ['Se dio', pc(x.dev_real)], ['REM esperaba', pc(x.rem_esperada)]], x.dev_real > x.dev_implicita ? 'Arriba de la diagonal: cubrirse ganó.' : 'Debajo de la diagonal: cubrirse perdió.') })) },
      { ux: 'p', uy: 'p', xt: 'Devaluación que cobraba el futuro', yt: 'Devaluación que se dio', etiquetas: true, diagonal: [0, mx * 1.05], alClic: p => elegir(+('20' + p.n.slice(2))) });
    function elegir(e) { guardarEj(e); $$('.md-ejbar button', app).forEach(b => b.classList.toggle('act', valEj(b.dataset.e) === e)); pintarEj(e); $('#c4-ej').scrollIntoView({ behavior: 'smooth' }); }

    function pintarEj(e) {
      const x = E.find(z => z.ej === e); if (!x) return;
      const mac = (MAC.ejercicios || []).find(z => z.ej === e) || {};
      $('#c4-ej-tit').textContent = `${ejLargo(e)}: comprar dólar futuro al cierre anterior habría dado ${pcs(x.res_largo)} con una posición y ${pcs(x.res_rollo)} renovando cada mes (teórico)`;
      $('#c4-ejk').innerHTML = [kpi('Dólar al inicio', tc(x.spot_ini), 'jun anterior'), kpi('Futuro teórico', tc(x.futuro_largo), 'devaluación implícita ' + pc(x.dev_implicita)), kpi('Liquidó', tc(x.liquida), 'devaluación real ' + pc(x.dev_real) + ' a ' + mes(x.hasta)),
        kpi('Una posición', pcs(x.res_largo), 'Ec. 4.1'), kpi('Renovando cada mes', pcs(x.res_rollo), 'suma de los 12 meses'), kpi('El REM esperaba', pc(x.rem_esperada), ''), kpi('Tipo de cambio real', pcs(mac.tcr_var), mac.tcr_var >= 0 ? 'el peso se abarató' : 'el peso se encareció'),
        kpi('Sobre USD 6 M en pesos', mus(6 * (x.res_largo || 0)), 'una posición, ejemplo')].join('');
      const r = (C.real || {})[String(e)];
      if (r) {
        const L = r.largo || {};
        $('#c4-real').innerHTML = `<h3 class="md-h3">Con precios reales de A3 (desde ${r.desde})</h3>` +
          `<p>Una posición: compra <b>${L.contrato}</b> el ${L.compra_dia} a ${tc(L.compra)} (TNA implícita ${pc(L.tna)}), ${L.abierto ? 'vale hoy' : 'liquidó el ' + L.fecha_liq + ' a'} ${tc(L.liquida)}: <b>${pcs(L.res)}</b>. Renovando cada mes: <b>${pcs(r.res_rollo)}</b>.</p>` +
          tabla(['Mes', 'Contrato', 'Compra el', 'Precio', 'TNA implícita', 'Liquida', 'Resultado'], r.rollo.map(z => ({ c: [mes(z.mes), z.contrato, z.compra_dia, tc(z.compra), pc(z.tna), tc(z.liquida) + (z.abierto ? ' (abierto)' : ''), `<span class="${z.res >= 0 ? 'pos' : 'neg'}">${pcs(z.res)}</span>`] })));
      } else $('#c4-real').innerHTML = '<p class="md-nota">A3 guarda ajustes desde oct-24: para este ejercicio sólo hay el cálculo teórico.</p>';
    }
    pintarEj(ref.ej);
  }

  // ================================================================== C2 · balance en partida doble
  const MONC = { ARS: '#006BA2', USD: '#121212', 'no monetaria': '#9DA5AB' };
  async function vBalance(app) {
    const [B, MAC] = await Promise.all([datos('balance'), datos('macro')]);
    let SER = null; try { SER = await CTX.cache('rent-serie', () => CTX.api('/api/rentabilidad/serie')); } catch (e) { }
    const E = B.ejercicios, ejs = E.map(x => x.ej);
    const ref = marcoCap(app, 'manual-balance', ejs, e => pintarEj(e));
    const cuerpo = ref.cuerpo, X = E.find(x => x.ej === 2026) || E[E.length - 1];
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 2 · Parte II · El balance</div>
      <h1 class="tit">DESAB debe en dólares y tiene en pesos: esa posición, no la devaluación sola, decide cuánto le cuesta la macro</h1>
      <p class="bajada">Al 30/06/2026 DESAB tenía ${mus(X.posicion.n_pesos)} netos en pesos (caja, cheques y créditos en pesos menos deudas en pesos) y ${mus(X.posicion.n_dolares)} netos en dólares. Cada rubro del balance tiene una moneda y es monetario o no; la devaluación y la inflación le hacen cosas distintas a cada uno, y la partida doble obliga a que todo efecto tenga su contrapartida.</p>
      ${indice([['c2-partida', 'Partida doble'], ['c2-efectos', 'Qué le hace la macro a cada rubro'], ['c2-caja', 'La caja T'], ['c2-posicion', 'Posición por moneda'], ['c2-pesos', 'Cuántos pesos'], ['c2-duenos', 'Dueños y dividendos'], ['c2-reducida', 'Fórmula reducida']])}

      ${sec('c2-partida', '2.1 · Partida doble', 'Todo efecto de la macro tiene dos lados: si un activo pierde valor, baja el patrimonio, y el resultado lo dice', 'El balance es una identidad. La macro no la rompe: la reparte. Una devaluación que sube la deuda en dólares (en pesos) baja el patrimonio en pesos por la diferencia de cambio; la que sube el valor del stock lo devuelve como tenencia cuando se vende.')}
      ${ec('2.1', 'Identidad del balance', 'Activo = Pasivo + Patrimonio neto  ⇒  ΔActivo = ΔPasivo + Resultado + Aportes − Dividendos', [['Δ', 'variación del período'], ['Resultado', 'incluye diferencias de cambio, RECPAM y tenencia']], `al 30/06/2026: activo ${mu(X.totales.Activo)} = pasivo ${mu(X.totales.Pasivo)} + patrimonio ${mu(X.totales['Patrimonio neto'])}.`)}
      ${ec('2.2', 'Posición monetaria neta en pesos', 'N = activos monetarios en pesos − pasivos monetarios en pesos', [['monetario', 'saldo fijado en una cantidad de moneda: caja, cheques, créditos y deudas'], ['no monetario', 'stock, bienes de uso, intangibles: su precio se mueve']], `${ejL(X.ej)}: ${mu(X.posicion.activo_pesos)} − ${mu(X.posicion.pasivo_pesos)} = <b>${mus(X.posicion.n_pesos)}</b>.`)}
      ${ec('2.3', 'Lo que la macro le hace a la posición', 'Pérdida real en USD ≈ −N × δ ;  RECPAM en pesos ≈ −N × π<sub>AR</sub> ;  diferencia de cambio en pesos ≈ D<sub>USD</sub> × E × d', [['δ', 'devaluación medida en dólares'], ['π<sub>AR</sub>', 'inflación'], ['D<sub>USD</sub>', 'posición neta en dólares (negativa: DESAB debe dólares)']], 'las dos primeras son la misma pérdida medida en dos monedas; la tercera es un efecto de registro (capítulo 3).')}
      </section>

      ${sec('c2-efectos', '2.2 · Qué le hace la macro a cada rubro', 'Cada rubro tiene una moneda, es monetario o no, lleva IVA o no, y por eso cada variable lo toca distinto', '')}
      ${tabla(['Rubro', 'Moneda en DESAB', 'Monetario', 'IVA', 'Si sube el dólar', 'Si sube la inflación', 'Dónde aparece'], [
        ['Caja y bancos', 'pesos y dólares', 'sí', 'no', 'pesos: pierden en USD; dólares: nada', 'pesos: RECPAM', 'RECPAM · remedición'],
        ['Cheques y clientes en pesos', 'pesos', 'sí', 'sí (con IVA)', 'pierden en USD', 'RECPAM', 'RECPAM · intereses en pesos'],
        ['Clientes en dólares', 'dólares', 'sí', 'sí', 'en pesos suben: nota de débito al cliente', 'nada en USD', 'diferencia de cambio de ventas'],
        ['Bienes de cambio', 'no monetario (costo en USD)', 'no', 'no', 'en pesos suben al venderse', 'se reexpresa (RT 54)', 'tenencia de stock'],
        ['Bienes de uso', 'no monetario', 'no', 'no', 'su valor de mercado en USD puede cambiar', 'se reexpresa', 'capítulo 6'],
        ['Proveedores en dólares (Corteva, BASF…)', 'dólares', 'sí', 'sí', 'en pesos suben: nota de débito del proveedor', 'nada en USD', 'diferencia de cambio de compras'],
        ['Préstamos', 'pesos y dólares', 'sí', 'no', 'en dólares: diferencia de cambio', 'en pesos: RECPAM a favor', 'resultados financieros'],
        ['Deudas fiscales y laborales', 'pesos', 'sí', '—', 'se licúan en USD', 'RECPAM a favor', 'RECPAM'],
        ['Patrimonio neto', 'no monetario', 'no', '—', 'absorbe todo lo anterior', 'se reexpresa', 'resultado del ejercicio']])}
      </section>

      ${sec('c2-caja', '2.3 · La caja T', '<span id="c2-caja-tit"></span>', 'A la izquierda lo que DESAB tiene; a la derecha cómo lo financia. El ancho de cada bloque es su peso; el color, su moneda. Tocá un rubro para ver sus cuentas y desde ahí los asientos.')}
      <div class="md-leyenda"><span><i style="background:${MONC.ARS}"></i>pesos (monetario)</span><span><i style="background:${MONC.USD}"></i>dólares (monetario)</span><span><i style="background:${MONC['no monetaria']}"></i>no monetario</span></div>
      <div id="c2-t" class="md-cajat"></div>
      <p class="md-nota">Fuente: contabilidad de Clarion en dólares por el método temporal (monetarias al dólar de cierre, no monetarias al histórico), rubros de los estados RT 54 de DESAB.</p>
      </section>

      ${sec('c2-posicion', '2.4 · Posición por moneda', 'Desde EJ13 DESAB debe más dólares de los que tiene, y desde EJ16 tiene más pesos de los que debe', 'Los dólares netos negativos (deuda con proveedores) financian stock; los pesos netos positivos son la posición que pierde con cada devaluación (Ec. 2.3).')}
      ${graf('md-c2-pos', 'Figura 2.1 · Posición monetaria neta en pesos y en dólares, mes a mes', 'M USD al dólar de cierre de cada mes · positivo: DESAB tiene más de lo que debe en esa moneda', 'Fuente: Clarion, cuentas monetarias por moneda patrón.', 'alto')}
      ${graf('md-c2-act', 'Figura 2.2 · Activo por moneda al cierre de cada ejercicio', 'M USD al 30/06 · método temporal', 'Fuente: idem.')}
      </section>

      ${sec('c2-pesos', '2.5 · Cuántos pesos', 'La caja operativa es un mes de estructura; lo que sobra es excedente y no va al capital empleado', 'La regla de la plataforma (y de McKinsey) separa la caja que hace falta para operar de la que sobra. La operativa entra en el capital empleado; la excedente es una inversión financiera: se juzga contra la tasa en pesos o en dólares, no contra el WACC.')}
      ${ec('2.4', 'Caja operativa y excedente', 'Caja operativa = gastos de estructura del ejercicio ÷ 12 ;  Excedente = caja y bancos + inversiones financieras − caja operativa', [['estructura', 'gastos de estructura en USD del ejercicio'], ['excedente', 'fuera del capital empleado (Ec. 6.1)']], `${ejL(X.ej)}: operativa ${mu(X.caja.operativa)}; caja total ${mu((X.caja.pesos || 0) + (X.caja.dolares || 0))}; excedente ${mu(X.caja.excedente)}.`)}
      ${graf('md-c2-caja', 'Figura 2.3 · Caja en pesos, en dólares y la operativa, por ejercicio', 'M USD al 30/06', 'Fuente: Clarion; caja operativa = un mes de estructura (Rentabilidad).')}
      </section>

      ${sec('c2-duenos', '2.6 · Dueños y dividendos', 'DESAB casi no distribuyó: el patrimonio creció con los resultados retenidos', 'Los movimientos con los dueños salen de las cuentas de patrimonio dentro de cada ejercicio (sin apertura ni cierre). La regla de la plataforma decide cada año entre retener, distribuir o desendeudar según el RONIC y la solvencia (capítulo 8).')}
      ${ec('2.5', 'Regla de dividendos', 'RONIC<sub>3 años</sub> ≥ WACC ⇒ retener ;  RONIC < WACC y Z″ ≥ 5,85 ⇒ distribuir ;  RONIC < WACC y Z″ < 5,85 ⇒ desendeudar', [['RONIC', 'rendimiento del capital nuevo de los últimos tres años'], ['Z″', 'Altman para emergentes']], '')}
      <div class="r2">${graf('md-c2-duenos', 'Figura 2.4 · Movimientos con los dueños por ejercicio', 'M USD · positivo: distribución; negativo: aporte', 'Fuente: Clarion, cuentas 3.*.')}
      ${graf('md-c2-pn', 'Figura 2.5 · Patrimonio neto al cierre', 'M USD al 30/06 · método temporal', 'Fuente: idem.')}</div>
      <div id="c2-regla"></div>
      </section>

      ${sec('c2-reducida', '2.7 · Fórmula reducida', 'Para el tablero alcanza con la posición en pesos', '')}
      ${rec('especial', 'Fórmula para el tablero', `<p class="md-f">Exposición real a la macro = N (pesos netos) ;  pérdida por devaluación ≈ N × δ</p><p>Con N = ${mus(X.posicion.n_pesos)} en ${ejL(X.ej)}, cada 10 % de devaluación por encima de lo que rinden esos pesos cuesta unos ${mu(Math.abs(X.posicion.n_pesos || 0) * 0.1 / 1.1)} (Ec. 2.3 y capítulo 4 para cubrirlo).</p>`)}
      </section>`;
    ligarIndice(cuerpo);
    const PM = B.posicion_mensual;
    G.lineas('#md-c2-pos', { x: PM.map(m => m.ym), series: [{ n: 'Pesos netos', d: PM.map(m => m.n_pesos), color: MONC.ARS }, { n: 'Dólares netos', d: PM.map(m => m.n_dolares), color: MONC.USD }] }, { unidad: 'M', xFmt: G.F.mes, cero: true });
    G.barras('#md-c2-act', { cats: E.map(x => ejL(x.ej)), series: [{ n: 'Pesos', d: E.map(x => x.posicion.activo_pesos), color: MONC.ARS, apilado: true }, { n: 'Dólares', d: E.map(x => x.posicion.activo_dolares), color: MONC.USD, apilado: true }, { n: 'No monetario', d: E.map(x => x.posicion.activo_no_monetario), color: MONC['no monetaria'], apilado: true }] }, { unidad: 'M', etiquetas: false, alClic: j => elegir(E[j].ej) });
    G.barras('#md-c2-caja', { cats: E.map(x => ejL(x.ej)), series: [{ n: 'Caja en pesos', d: E.map(x => x.caja.pesos), color: MONC.ARS, apilado: true }, { n: 'Caja en dólares', d: E.map(x => x.caja.dolares), color: MONC.USD, apilado: true }] }, { unidad: 'M', etiquetas: false, lineas: [{ n: 'Caja operativa', d: E.map(x => x.caja.operativa), color: G.C.roja, punteada: true }] });
    G.barras('#md-c2-duenos', { cats: E.map(x => ejL(x.ej)), series: [{ n: 'Con los dueños', d: E.map(x => x.duenos.usd), colores: E.map(x => (x.duenos.usd || 0) > 0 ? G.C.baja : G.C.sube) }] }, { unidad: 'M' });
    G.barras('#md-c2-pn', { cats: E.map(x => ejL(x.ej)), series: [{ n: 'Patrimonio neto', d: E.map(x => x.totales['Patrimonio neto']), color: G.C.real }] }, { unidad: 'M' });
    function elegir(e) { guardarEj(e); $$('.md-ejbar button', app).forEach(b => b.classList.toggle('act', valEj(b.dataset.e) === e)); pintarEj(e); }

    function pintarEj(e) {
      const x = E.find(z => z.ej === e); if (!x) return;
      const mac = (MAC.ejercicios || []).find(z => z.ej === e) || {};
      $('#c2-caja-tit').textContent = `Al cierre de ${mes(x.cierre)}: activo ${mu(x.totales.Activo)} = pasivo ${mu(x.totales.Pasivo)} + patrimonio ${mu(x.totales['Patrimonio neto'])}`;
      const lado = secs => {
        const rr = x.rubros.filter(r => secs.includes(r.seccion) && Math.abs(r.usd || 0) > 0.005);
        const tot = rr.reduce((a, r) => a + Math.abs(r.usd), 0) || 1;
        return secs.map(s => {
          const g = rr.filter(r => r.seccion === s); if (!g.length) return '';
          const st = g.reduce((a, r) => a + r.usd, 0);
          return `<div class="md-t-sec"><div class="md-t-sect">${B.secciones[s]} <b>${mu(st)}</b></div>` + g.map(r => {
            const h = Math.max(26, Math.abs(r.usd) / tot * 520);
            const partes = s === 'PN' ? [['no monetaria', r.usd]] : [['ARS', r.ars_usd], ['USD', r.usd_usd], ['no monetaria', r.no_mon]].filter(p => Math.abs(p[1] || 0) > 0.001);
            const sumP = partes.reduce((a, p) => a + Math.abs(p[1]), 0) || 1;
            const barra = partes.map(p => `<i style="flex:${(Math.abs(p[1]) / sumP).toFixed(3)};background:${MONC[p[0]]}" title="${p[0]}: ${mus(p[1])}"></i>`).join('');
            return `<div class="md-t-rub" data-r="${esc(r.rubro)}" style="min-height:${h}px" title="Tocá para ver las cuentas"><div class="md-t-bar">${barra}</div><div class="md-t-n">${esc(r.rubro)}</div><div class="md-t-v">${mu(r.usd)}</div>` +
              `<div class="md-t-m">${partes.map(p => p[0] === 'no monetaria' ? 'no monetario' : p[0] + ' ' + mus(p[1])).join(' · ')}</div></div>`;
          }).join('') + `</div>`;
        }).join('');
      };
      $('#c2-t').innerHTML = `<div class="md-t-col"><div class="md-t-h">Activo · ${mu(x.totales.Activo)}</div>${lado(['AC', 'ANC'])}</div><div class="md-t-col"><div class="md-t-h">Pasivo + patrimonio · ${mu((x.totales.Pasivo || 0) + (x.totales['Patrimonio neto'] || 0))}</div>${lado(['PC', 'PNC', 'PN'])}</div>`;
      $$('#c2-t .md-t-rub').forEach(d => d.onclick = () => {
        const r = x.rubros.find(z => z.rubro === d.dataset.r);
        CTX.D.abrir(r.rubro + ' · ' + mes(x.cierre), async c => {
          c.innerHTML = `<h3>${esc(r.rubro)}</h3><p class="lead">${r.monetario ? 'Rubro monetario: su saldo en pesos se lleva al dólar de cierre; pierde (activo) o gana (pasivo) con la devaluación si está en pesos.' : 'Rubro no monetario: se mide al dólar histórico; la inflación y la devaluación lo tocan al venderse o al reexpresarse.'}</p>` +
            tabla(['Cuenta', 'Descripción', 'Moneda', 'M USD'], r.cuentas.map(z => ({ cls: 'clic', data: z.cta, c: [z.cta, esc(z.cuenta), z.moneda, mus(z.usd)] }))) + `<p class="md-nota">Las 15 cuentas de mayor saldo. Tocá una para ver sus asientos del ejercicio.</p>`;
          $$('tr.clic', c).forEach(t => t.onclick = () => { const z = r.cuentas.find(q => q.cta === t.dataset.k); CTX.D.sumar(z.cuenta, CTX.nivelAsientos(z.cta.replace(/\./g, ''), `${e - 1}-07`, `${e}-06`, z.cuenta)); });
        });
      });
      const reg = SER && (SER.filas || SER.serie || SER).find ? (SER.filas || SER.serie || SER).find(z => z.ej === e) : null;
      $('#c2-regla').innerHTML = rec('cfo', `Nota para el CFO · ${ejL(e)}`, `<p>Pesos netos ${mus(x.posicion.n_pesos)} y dólares netos ${mus(x.posicion.n_dolares)} al cierre; devaluación del ejercicio ${pc(mac.devaluacion)} e inflación ${pc(mac.infl_ar)}. ` +
        `Movimientos con los dueños: ${mus(x.duenos.usd)}. ` + (reg && reg.dividendos ? `Regla de dividendos de ese año: <b>${esc(typeof reg.dividendos === 'string' ? reg.dividendos : (reg.dividendos.decision || reg.dividendos.regla || JSON.stringify(reg.dividendos)))}</b>.` : '') +
        ` Remedición de las partidas en pesos por el método temporal: ${mus(x.recpam.remedicion_usd)}.</p>`);
    }
    pintarEj(ref.ej);
  }

  // ================================================================== C6 · capital, IVA y bienes de uso
  async function vCapital(app) {
    const K = await datos('capital');
    const E = K.ejercicios.filter(x => x.K != null && x.K > 1), ejs = E.map(x => x.ej);
    const ref = marcoCap(app, 'manual-capital', ejs, e => pintarEj(e));
    const cuerpo = ref.cuerpo, X = E.find(x => x.ej === 2026) || E[E.length - 1], BU = K.bienes_uso;
    const buC = BU.categorias.reduce((a, c) => a + (c.contable || 0), 0), buM = BU.categorias.reduce((a, c) => a + (c.mercado || 0), 0);
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 6 · Parte II · El capital</div>
      <h1 class="tit">El capital de DESAB está en la calle: ${nf(X.dias.cobro, 0)} días de crédito a clientes pesan más que el stock y los bienes de uso juntos</h1>
      <p class="bajada">En ${ejL(X.ej)} el capital empleado fue ${mu(X.K)}: deudores ${mu(X.deudores)} (con IVA), inventario ${mu(X.inventario)} y bienes de uso ${mu(X.bienes_uso)}. Lo financian proveedores (${pc((X.fuentes.w.prov_con || 0) + (X.fuentes.w.prov_sin || 0), 0)}, una parte a tasa 0), bancos y patrimonio. El IVA infla el capital y se corrige con la posición neta de IVA sin cambiar el EVA.</p>
      ${indice([['c6-k', 'Qué es el capital'], ['c6-fuentes', 'Quién lo financia'], ['c6-iva', 'El IVA'], ['c6-bu', 'Bienes de uso a mercado'], ['c6-ej', 'El ejercicio elegido'], ['c6-explorar', 'Por unidad y plaza'], ['c6-pelicula', 'La película'], ['c6-reducida', 'Fórmula reducida']])}

      ${sec('c6-k', '6.1 · Qué es el capital', 'El capital empleado es lo que el negocio inmoviliza para vender: créditos, stock, bienes de uso y la caja que necesita', 'DESAB lo mide bruto: los proveedores no se restan del capital, porque una parte cobra interés dentro del precio y entra en el WACC como fuente. Así el ROIC no explota cuando el capital neto da casi cero.')}
      ${ec('6.1', 'Capital empleado (bruto)', 'K = deudores + inventario + bienes de uso + caja operativa', [['deudores', 'cuentas por cobrar a clientes (con IVA)'], ['inventario', 'bienes de cambio al costo (sin IVA)'], ['caja operativa', 'un mes de estructura (Ec. 2.4)']], `${ejL(X.ej)}: ${mu(X.deudores)} + ${mu(X.inventario)} + ${mu(X.bienes_uso)} + ${mu(X.caja_op)} = <b>${mu(X.K)}</b>.`)}
      ${ec('6.2', 'Capital en días de venta', 'días = saldo ÷ ventas × 365', [['cobro', 'deudores ÷ ventas × 365'], ['stock', 'inventario ÷ ventas × 365 (medido sobre ventas, no sobre costo)'], ['proveedores libres', 'proveedores sin costo ÷ ventas × 365']], `${ejL(X.ej)}: cobro ${nf(X.dias.cobro, 0)} días, stock ${nf(X.dias.stock, 0)}, bienes de uso ${nf(X.dias.bu, 0)}, proveedores sin costo ${nf(-X.dias.prov_libre, 0)}.`)}
      </section>

      ${sec('c6-fuentes', '6.2 · Quién lo financia', 'Los proveedores sin costo van en el capital de trabajo a tasa cero; los que cobran interés y los bancos van al WACC con su tasa', 'La tasa de cada plan sale de comparar el precio financiado contra el contado del mismo artículo, proveedor y mes. Los préstamos de bancos a tasa 0 conseguidos por Corteva (Industrial, Nación, Patagonia) bajan el costo de los bancos según su peso y su plazo.')}
      ${ec('6.3', 'WACC sobre todas las fuentes', 'WACC = [PN × Ke + bancos × Kd × (1 − t) + prov<sub>con costo</sub> × i<sub>prov</sub> × (1 − t) + prov<sub>sin costo</sub> × 0] ÷ K', [['Ke', 'costo del patrimonio (Rf + β·(1 − R²)·ERP + EMBI)'], ['Kd', 'tasa real de la cartera de préstamos, con los de tasa 0'], ['i<sub>prov</sub>', 'tasa implícita ponderada de los planes con costo'], ['t', '35 %']], `${ejL(X.ej)}: Ke ${pc(X.fuentes.ke)}, Kd ${pc(X.fuentes.kd)} (${pc((X.bancos || {}).peso_tasa_cero, 0)} del saldo a tasa 0), proveedores con costo ${pc(X.fuentes.i_prov)}: <b>WACC ${pc(X.wacc, 2)}</b>; sólo con las fuentes con costo, ${pc(X.wacc_cc, 2)}.`)}
      ${rec('cfo', 'Nota para el CFO · Cuál WACC para qué', `<p>El WACC de esta sección es el <b>sufrido</b>: lo que costó de verdad financiar el capital del ejercicio. Sirve para medir el EVA. Para decidir cuánto endeudarse a futuro se usa el <b>marginal</b>: la tasa del próximo peso de deuda (la mejor línea disponible, el plan de Corteva que se pueda tomar), que el capítulo 7 compara con el ROIC del capital nuevo (RONIC).</p>`)}
      <div class="r2">${graf('md-c6-fuentes', 'Figura 6.1 · Quién financia el capital', 'M USD del ejercicio · saldos promedio', 'Fuente: Rentabilidad (costo efectivo medido el 20/11/2026).')}
      ${graf('md-c6-planes', 'Figura 6.2 · Tasa de cada plan de proveedores', 'Tasa anual implícita · el ancho de la barra es el saldo', 'Fuente: medición de planes (precio financiado contra contado).')}</div>
      </section>

      ${sec('c6-iva', '6.3 · El IVA', 'El NOPAT es neto de IVA y los deudores tienen IVA: sin corregirlo, el ROIC se mide contra un capital inflado', 'Ventas, costo y NOPAT no tienen IVA; las cuentas por cobrar y los proveedores sí, y el stock y los bienes de uso no. El IVA que espera cobrar de sus clientes no es inversión de DESAB: en buena parte lo financian los proveedores (que también facturan con IVA) y el saldo con el fisco.')}
      ${ec('6.4', 'Posición neta de IVA', 'P<sub>IVA</sub> = IVA en deudores − IVA en proveedores + créditos fiscales − débitos fiscales', [['IVA en deudores', 'deudores × IVA ÷ total facturado de ventas del ejercicio'], ['IVA en proveedores', 'proveedores × IVA ÷ total facturado de compras'], ['fiscales', 'saldos de IVA con el fisco (1.1.03.02.001 y 2.1.01.02.001)']], `${ejL(X.ej)}: ${mu(X.iva.en_deudores)} − ${mu(X.iva.en_proveedores)} + ${mu((X.iva.fiscal || {}).neto)} = <b>${mus(X.iva.posicion_neta)}</b>.`)}
      ${ec('6.5', 'Capital homogéneo con el NOPAT', 'K<sub>IVA neto</sub> = K − IVA en deudores + máx(P<sub>IVA</sub>, 0)', [['', 'se saca el IVA bruto de los deudores y se deja sólo el IVA que DESAB financia de verdad']], `${ejL(X.ej)}: ${mu(X.iva.K_con_iva)} → <b>${mu(X.iva.K_iva_neto)}</b>.`)}
      ${rec('especial', 'Idea · Por qué el EVA no cambia', `<p>El EVA es NOPAT − cargo de capital, y el cargo de capital es lo que cuestan las fuentes con costo, en dólares. Sacar el IVA no cambia ni el NOPAT ni lo que se paga de interés: cambia el denominador. Por eso el ROIC y el WACC suben juntos y el spread casi no se mueve. En ${ejL(X.ej)}: ROIC ${pc(X.iva.roic_con_iva, 1)} → ${pc(X.iva.roic_sin_iva, 1)}; WACC ${pc(X.iva.wacc_con_iva, 1)} → ${pc(X.iva.wacc_sin_iva, 1)}; EVA ${mus(X.eva)} en los dos casos.</p>`)}
      <div class="r2">${graf('md-c6-iva', 'Figura 6.3 · Del capital con IVA al capital homogéneo', 'M USD del ejercicio', 'Fuente: Clarion (cbtes y compras: IVA sobre el total facturado; saldos fiscales al 30/06).')}
      ${graf('md-c6-ivar', 'Figura 6.4 · ROIC y WACC con y sin IVA', '% del capital · el EVA es el mismo', 'Fuente: Rentabilidad y Ec. 6.5.')}</div>
      </section>

      ${sec('c6-bu', '6.4 · Bienes de uso a mercado', `Los bienes de uso valen en el mercado unos ${mu(buM)} contra ${mu(buC)} en libros: el capital que se puede liberar vendiéndolos es poco`, 'Estimación por categoría, no tasación: costo de reposición en dólares (origen × inflación de EE. UU. desde el alta) menos depreciación económica según la vida de cada clase. Los rodados se valúan como usados. Investigación y desarrollo y desarrollo de RR. HH. no tienen valor de reventa. Los terrenos no están en el registro: hace falta una tasación.')}
      ${ec('6.6', 'Valor de mercado estimado', 'V = origen<sub>USD</sub> × CPI<sub>hoy</sub> ÷ CPI<sub>alta</sub> × máx(piso, 1 − edad ÷ vida) ;  rodados: × máx(piso, (1 − tasa)<sup>edad</sup>)', [['vida, tasa, piso', 'parámetros por categoría, editables'], ['CPI', 'inflación de EE. UU. (el dólar también pierde valor)']], `contable ${mu(buC)} contra mercado ${mu(buM)}.`)}
      ${graf('md-c6-bu', 'Figura 6.5 · Valor contable y de mercado estimado por categoría', 'M USD · tocá una categoría para ver sus bienes', 'Fuente: registro de bienes de uso de DESAB (Holistor) y CPI-U.')}
      ${tabla(['Categoría', 'Clase', 'Parámetros', 'Bienes', 'Edad media', 'Origen USD', 'Contable', 'Mercado est.'], BU.categorias.map(c => { const p = (BU.parametros.categorias || {})[c.categoria] || {}; return { c: [esc(c.categoria), c.clase, p.vida ? 'vida ' + p.vida + ' años, piso ' + pc(p.piso, 0) : p.tasa ? 'baja ' + pc(p.tasa, 0) + '/año, piso ' + pc(p.piso, 0) : 'sin reventa', c.n, nf(c.edad_media, 1) + ' años', mu(c.origen), mu(c.contable), mu(c.mercado)] }; }))}
      </section>

      ${sec('c6-ej', '6.5 · El ejercicio elegido', '<span id="c6-ej-tit"></span>', '')}
      <div class="kpis k4" id="c6-kpis"></div>
      <div class="r2">${graf('md-c6-k', 'Figura 6.6 · Composición del capital', 'M USD del ejercicio', 'Fuente: métricas de Clarion (Rentabilidad).')}
      ${graf('md-c6-dias', 'Figura 6.7 · El capital en días de venta', 'días · saldo ÷ ventas × 365', 'Fuente: idem.')}</div>
      <div id="c6-planes-t"></div>
      </section>

      ${sec('c6-explorar', '6.6 · Por unidad y plaza', 'El capital se concentra en Insumos agrícolas y, dentro, en las plazas con más crédito', 'Capital y ROIC de cada unidad y plaza del ejercicio. Tocá una barra para abrir las plazas de la unidad.')}
      ${graf('md-c6-uni', 'Figura 6.8 · Capital y ROIC por unidad de negocio', 'M USD de capital del ejercicio', 'Fuente: Rentabilidad por unidad (insumos = suma de plazas, combustibles, granos).', 'alto')}
      </section>

      ${sec('c6-pelicula', '6.7 · La película', `El capital pasó de ${mu((E.find(x => x.ej === 2022) || {}).K)} en EJ22 a ${mu(X.K)} en ${ejL(X.ej)}, empujado por el crédito a clientes`, '')}
      <div class="r2">${graf('md-c6-hk', 'Figura 6.9 · Capital por componente y por ejercicio', 'M USD', 'Fuente: Rentabilidad.')}
      ${graf('md-c6-hd', 'Figura 6.10 · Días de cobro, de stock y de proveedores sin costo', 'días de venta', 'Fuente: idem.')}</div>
      </section>

      ${sec('c6-reducida', '6.8 · Fórmula reducida', 'Para el tablero: capital en días y su costo', '')}
      ${rec('especial', 'Fórmulas para el tablero', `<p class="md-f">K en días = cobro + stock + bienes de uso − (nada: proveedores van al WACC)</p><p class="md-f">Costo de un día de capital ≈ ventas ÷ 365 × WACC = ${mu((X.ventas || 0) / 365 * (X.wacc || 0), 3)} por año</p><p>Cada día menos de cobro libera ${mu((X.ventas || 0) / 365)} de capital y ahorra su costo; el IVA se corrige con la Ec. 6.5 sin tocar el EVA.</p>`)}
      </section>`;
    ligarIndice(cuerpo);
    G.barras('#md-c6-bu', { cats: BU.categorias.map(c => c.categoria), series: [{ n: 'Contable', d: BU.categorias.map(c => c.contable), color: G.C.ant }, { n: 'Mercado estimado', d: BU.categorias.map(c => c.mercado), color: G.C.s[2], tips: BU.categorias.map(c => G.tTip(c.categoria, [['Bienes', c.n], ['Origen USD', mu(c.origen)], ['Reposición (× CPI)', mu(c.reposicion)], ['Contable', mu(c.contable)], ['Mercado estimado', mu(c.mercado)]])) }] },
      { unidad: 'M', horizontal: true, etiq: 200, alClic: j => { const c = BU.categorias[j]; CTX.D.abrir(c.categoria, async el => { el.innerHTML = `<h3>${esc(c.categoria)}</h3>` + tabla(['Bien', 'Descripción', 'Alta', 'Edad', 'Origen', 'Contable', 'Mercado est.'], c.items.map(i => [esc(i.bien), esc(i.desc), i.alta, nf(i.edad, 1), mu(i.origen, 3), mu(i.contable, 3), mu(i.mercado, 3)])) + '<p class="md-nota">Los 25 bienes de mayor valor de mercado estimado.</p>'; }); } });
    G.barras('#md-c6-hk', { cats: E.map(x => ejL(x.ej)), series: [{ n: 'Deudores', d: E.map(x => x.deudores), color: G.C.s[0], apilado: true }, { n: 'Inventario', d: E.map(x => x.inventario), color: G.C.s[3], apilado: true }, { n: 'Bienes de uso', d: E.map(x => x.bienes_uso), color: G.C.s[2], apilado: true }, { n: 'Caja operativa', d: E.map(x => x.caja_op), color: G.C.ant, apilado: true }] }, { unidad: 'M', etiquetas: false, alClic: j => elegir(E[j].ej) });
    G.lineas('#md-c6-hd', { x: E.map(x => ejL(x.ej)), series: [{ n: 'Cobro', d: E.map(x => x.dias.cobro), color: G.C.s[0] }, { n: 'Stock', d: E.map(x => x.dias.stock), color: G.C.s[3] }, { n: 'Proveedores sin costo', d: E.map(x => -(x.dias.prov_libre || 0)), color: G.C.s[2], punteada: true }] }, { unidad: 'd' });
    function elegir(e) { guardarEj(e); $$('.md-ejbar button', app).forEach(b => b.classList.toggle('act', valEj(b.dataset.e) === e)); pintarEj(e); }

    async function pintarEj(e) {
      const x = E.find(z => z.ej === e); if (!x) return;
      $('#c6-ej-tit').textContent = `${ejLargo(e)}: capital ${mu(x.K)}, ROIC ${pc(x.roic)} contra WACC ${pc(x.wacc)}`;
      $('#c6-kpis').innerHTML = [kpi('Capital empleado', mu(x.K), 'promedio del ejercicio'), kpi('Días de cobro', nf(x.dias.cobro, 0), 'deudores ÷ ventas × 365'), kpi('Días de stock', nf(x.dias.stock, 0), 'inventario ÷ ventas × 365'),
        kpi('Proveedores sin costo', mu(x.fuentes.prov_sin), nf(-(x.dias.prov_libre || 0), 0) + ' días'), kpi('Proveedores con costo', mu(x.fuentes.prov_con), 'tasa ' + pc(x.fuentes.i_prov)), kpi('Corteva', mu(x.corteva.saldo), 'tasa efectiva ' + pc(x.corteva.tasa)),
        kpi('Bancos', mu(x.fuentes.banco), x.bancos ? 'tasa ' + pc(x.bancos.tasa) + ', ' + pc(x.bancos.peso_tasa_cero, 0) + ' a tasa 0' : 'Kd ' + pc(x.fuentes.kd)), kpi('WACC', pc(x.wacc, 2), 'con costo: ' + pc(x.wacc_cc, 2))].join('');
      G.cascada('#md-c6-k', [{ n: 'Deudores', v: x.deudores, tip: G.tTip('Deudores (con IVA)', [['M USD', mu(x.deudores)], ['Días', nf(x.dias.cobro, 0)], ['IVA adentro', mu(x.iva.en_deudores)]]) }, { n: 'Inventario', v: x.inventario }, { n: 'Bienes de uso', v: x.bienes_uso }, { n: 'Caja operativa', v: x.caja_op }, { n: 'Capital', v: x.K, total: true }].filter(p => p.v != null), { unidad: 'M', periodo: ejLargo(e) });
      G.barras('#md-c6-dias', { cats: ['Cobro', 'Stock', 'Bienes de uso', 'Proveedores sin costo'], series: [{ n: 'días', d: [x.dias.cobro, x.dias.stock, x.dias.bu, x.dias.prov_libre], colores: [G.C.s[0], G.C.s[3], G.C.s[2], G.C.sube] }] }, { unidad: 'd' });
      const F = x.fuentes;
      G.cascada('#md-c6-fuentes', [{ n: 'Proveedores con costo', v: F.prov_con, tip: G.tTip('Proveedores con costo', [['Saldo', mu(F.prov_con)], ['Tasa', pc(F.i_prov)], ['Peso', pc(F.w.prov_con)]]) }, { n: 'Proveedores sin costo', v: F.prov_sin, color: G.C.sube, tip: G.tTip('Proveedores sin costo', [['Saldo', mu(F.prov_sin)], ['Tasa', '0 %'], ['Peso', pc(F.w.prov_sin)]], 'Cuenta corriente de Corteva, Z42 y días pagados tarde sin interés.') },
        { n: 'Bancos', v: F.banco, tip: G.tTip('Bancos', [['Saldo', mu(F.banco)], ['Kd', pc(F.kd)], ['Fuente', F.fuente_kd || '']]) }, { n: 'Patrimonio', v: F.patrimonio, tip: G.tTip('Patrimonio', [['Saldo', mu(F.patrimonio)], ['Ke', pc(F.ke)], ['Peso', pc(F.w.patrimonio)]]) }, { n: 'Capital', v: x.K, total: true }].filter(p => p.v != null), { unidad: 'M', periodo: ejLargo(e) });
      const pl = (x.proveedores_planes || []).filter(p => p.saldo > 0.05).sort((a, b) => (b.tasa || 0) - (a.tasa || 0));
      if (pl.length) G.barras('#md-c6-planes', { cats: pl.map(p => (p.grupo === 'corteva' ? 'Corteva · ' : '') + p.plan), series: [{ n: 'Tasa', d: pl.map(p => p.tasa), colores: pl.map(p => p.tasa === 0 ? G.C.sube : G.C.s[0]), tips: pl.map(p => G.tTip(p.plan, [['Grupo', p.grupo], ['Compras', mu(p.compras)], ['Días', nf(p.dias, 0)], ['Saldo equivalente', mu(p.saldo)], ['Tasa', pc(p.tasa)], ['Interés', mu(p.interes)], ['Fuente', p.fuente || '']])) }] }, { unidad: 'p', horizontal: true, etiq: 220 });
      else $('#md-c6-planes').innerHTML = '<p class="aviso">La medición por plan existe desde EJ22.</p>';
      $('#c6-planes-t').innerHTML = pl.length ? `<h3 class="md-h3">Planes de proveedores de ${ejL(e)}</h3>` + tabla(['Grupo', 'Plan', 'Compras', 'Días', 'Saldo equivalente', 'Tasa', 'Interés'], pl.map(p => [p.grupo, esc(p.plan), mu(p.compras), nf(p.dias, 0), mu(p.saldo), pc(p.tasa), mu(p.interes, 3)])) : '';
      const I = x.iva;
      G.cascada('#md-c6-iva', [{ n: 'Capital con IVA', v: I.K_con_iva, total: true }, { n: 'IVA en deudores', v: -(I.en_deudores || 0), tip: G.tTip('IVA en deudores', [['Deudores', mu(x.deudores)], ['IVA ÷ total de ventas', pc(I.tasa_ventas, 2)], ['IVA', mu(I.en_deudores)]]) },
        { n: 'Posición neta de IVA', v: Math.max(I.posicion_neta || 0, 0), tip: G.tTip('Posición neta de IVA', [['IVA en deudores', mu(I.en_deudores)], ['IVA en proveedores', mu(I.en_proveedores)], ['Créditos fiscales', mu((I.fiscal || {}).creditos)], ['Débitos fiscales', mu((I.fiscal || {}).debitos)], ['Neto', mus(I.posicion_neta)]], (I.posicion_neta || 0) < 0 ? 'Negativa: los proveedores y el fisco financian el IVA de los clientes; no se suma.' : 'Positiva: DESAB financia IVA: se suma al capital.') },
        { n: 'Capital homogéneo', v: I.K_iva_neto, total: true }], { unidad: 'M', periodo: ejLargo(e) });
      G.barras('#md-c6-ivar', { cats: ['ROIC', 'WACC'], series: [{ n: 'Con IVA', d: [I.roic_con_iva, I.wacc_con_iva], color: G.C.ant }, { n: 'Sin IVA (homogéneo)', d: [I.roic_sin_iva, I.wacc_sin_iva], color: G.C.real }] }, { unidad: 'p' });
      try {
        const U = await CTX.cache('unidades-' + e, () => CTX.api('/api/rentabilidad/unidades?ej=' + e));
        const ue = (U.ejercicios || []).find(z => z.ej === e) || (U.ejercicios || [])[0];
        const uu = (ue && ue.unidades || []).filter(u => u.capital);
        G.barras('#md-c6-uni', { cats: uu.map(u => u.unidad), series: [{ n: 'Capital', d: uu.map(u => u.capital / 1e6), color: G.C.real, tips: uu.map(u => G.tTip(u.unidad, [['Capital', mu(u.capital / 1e6)], ['Deudores', mu((u.deudores || 0) / 1e6)], ['ROIC', pc(u.roic)], ['Margen NOPAT', pc(u.margen_nopat)], ['Rotación', nf(u.rotacion, 2)], ['EVA', mus((u.eva || 0) / 1e6)]], 'Tocá para ver las plazas.')) }] },
          { unidad: 'M', horizontal: true, etiq: 170, alClic: j => { const u = uu[j]; CTX.D.abrir(u.unidad + ' · ' + ejL(e), async el => { const pz = (u.plazas || []).slice().sort((a, b) => b.capital - a.capital); el.innerHTML = `<h3>${esc(u.unidad)}</h3>` + tabla(['Plaza', 'Ventas', 'Capital', 'Deudores', 'ROIC', 'EVA'], pz.map(p => [esc(p.entidad), mu(p.ventas / 1e6), mu(p.capital / 1e6), mu((p.deudores || 0) / 1e6), pc(p.roic), mus((p.eva || 0) / 1e6)])); }); } });
      } catch (er) { $('#md-c6-uni').innerHTML = `<p class="aviso">Sin datos por unidad para ${ejL(e)} (la apertura por unidad existe desde EJ23).</p>`; }
    }
    pintarEj(ref.ej);
  }

  // ================================================================== C7 · ROIC, WACC, Ke, Kd, ROE
  const CORTOC = { 'Margen insumos a reposición': 'Margen insumos', 'Margen granos': 'Margen granos', 'Servicios y bonificaciones': 'Servicios y bonif.', 'Estructura (TC real de EJ26)': 'Estructura', 'Financiación de proveedores': 'Financ. proveedores',
    'Tenencia de stock': 'Tenencia', 'Remedición en pesos': 'Remedición', 'Intereses en pesos': 'Intereses en $', 'Licuación de estructura': 'Licuación' };
  async function vRoic(app) {
    const [R, MAC] = await Promise.all([datos('roic'), datos('macro')]);
    const E = R.ejercicios, ejs = E.map(x => x.ej);
    const ref = marcoCap(app, 'manual-roic', ejs, e => pintarEj(e));
    const cuerpo = ref.cuerpo, X = E.find(x => x.ej === 2026) || E[E.length - 1], TM = R.tasas_mercado || {};
    const esc0 = R.escalera || [];
    const crea = E.filter(x => x.roic > x.wacc).map(x => ejL(x.ej));
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 7 · Parte III · Rentabilidad y costo</div>
      <h1 class="tit">El ROIC se compara con el WACC que se pagó; el Ke con el ROE; y para endeudarse mañana se mira la tasa del próximo dólar, no la de ayer</h1>
      <p class="bajada">En ${ejL(X.ej)} DESAB rindió ${pc(X.roic)} sobre su capital contra un costo de ${pc(X.wacc, 2)}: spread ${pp(X.spread)}, EVA ${mus(X.eva)}. Para los dueños, el ROE fue ${pc(X.roe)} contra un Ke de ${pc(X.ke)}. Creó valor en ${crea.length} de ${E.length} ejercicios (${crea.join(', ')}).</p>
      ${indice([['c7-cual', 'Cuál tasa para qué'], ['c7-roic', 'El ROIC'], ['c7-wacc', 'El WACC'], ['c7-marginal', 'El próximo dólar'], ['c7-ej', 'El ejercicio elegido'], ['c7-pelicula', 'La película'], ['c7-reducida', 'Fórmula reducida']])}

      ${sec('c7-cual', '7.1 · Cuál tasa para qué', 'Hay cuatro comparaciones y cada una responde una pregunta distinta', '')}
      ${tabla(['Pregunta', 'Se compara', 'Contra', 'Moneda y período', 'Uso'], [
        ['¿El negocio crea valor con todo su capital?', '<b>ROIC</b> = NOPAT ÷ K', '<b>WACC</b> sufrido (costo efectivo de todas las fuentes)', 'USD, ejercicio', 'EVA, bonos, tablero'],
        ['¿Les rinde a los dueños?', '<b>ROE</b> = resultado neto ÷ patrimonio', '<b>Ke</b> = Rf + β·(1 − R²)·ERP + EMBI', 'USD, ejercicio', 'dividendos, aportes'],
        ['¿Conviene endeudarse para crecer?', '<b>RONIC</b> del capital nuevo', '<b>WACC marginal</b>: costo de la próxima fuente', 'USD, a futuro', 'inversión y financiamiento (cap. 8)'],
        ['¿Cuánto vale DESAB?', 'flujos futuros', '<b>Ku de mercado</b> con primas de tamaño e iliquidez', 'USD, a perpetuidad', 'valuación (no mezclar con el EVA)'],
        ['¿El banco cobra caro?', 'tasa de cada préstamo', '<b>Kd</b> = tasa real de la cartera (con los de tasa 0)', 'USD, anual', 'negociación']])}
      ${rec('cfo', 'Nota para el CFO · Dos tasas que no se mezclan', `<p>El WACC efectivo (${pc(X.wacc, 2)}) es lo que DESAB pagó: mide el EVA. El Ku de mercado (${pc((TM.ku || {}).valor)}: Rf ${pc((TM.rf || {}).valor, 2)} + β<sub>país</sub> ${nf((TM.beta_pais || {}).valor ?? 1, 2)} × β<sub>u</sub> ${nf((TM.beta_u || {}).valor, 2)} × (1 − R² ${nf((TM.r2 || {}).valor, 2)}) × ERP ${pc((TM.erp || {}).valor, 2)} + EMBI ${pc((TM.embi || {}).valor, 2)} + tamaño ${pc((TM.tamano || {}).valor, 0)} + iliquidez ${pc((TM.iliquidez || {}).valor, 0)}) es lo que exigiría un comprador: sirve para valuar. Usar el Ku para el EVA haría negativo todo año; usar el WACC efectivo para valuar inflaría el valor.</p>`)}
      </section>

      ${sec('c7-roic', '7.2 · El ROIC', 'El ROIC es margen por rotación, y en DESAB se abre en lo que se repite y lo que puso la macro', '')}
      ${ec('7.1', 'ROIC', 'ROIC = NOPAT ÷ K = (NOPAT ÷ ventas) × (ventas ÷ K) = margen × rotación', [['NOPAT', '(resultado operativo + interés implícito de proveedores) × (1 − 35 %)'], ['K', 'capital bruto (Ec. 6.1)']], `${ejL(X.ej)}: ${pc(X.margen, 2)} × ${nf(X.rotacion, 2)} = <b>${pc(X.roic)}</b>.`)}
      ${ec('7.2', 'Repetible y no repetible', 'ROIC = Σ<sub>causas repetibles</sub> aporte + Σ<sub>rentas de la macro</sub> aporte ;  aporte = monto × (1 − t) ÷ K', [['repetible', 'margen a reposición de insumos, granos, servicios y bonificaciones, estructura al TC real de EJ26, financiación de proveedores'], ['no repetible', 'tenencia, remedición, intereses en pesos, licuación (capítulos 1 y 3)']], `${ejL(X.ej)}: repetible ${pc(X.roic_rep)} + macro ${pcs(X.roic_norep)}.`)}
      </section>

      ${sec('c7-wacc', '7.3 · El WACC', 'El WACC es barato porque los proveedores financian casi tres cuartos del capital, una parte a tasa 0', '')}
      ${ec('7.3', 'Ke (costo del patrimonio)', 'Ke = Rf + β<sub>L</sub> × (1 − R²) × ERP + EMBI ;  β<sub>L</sub> = β<sub>u</sub> × [1 + (1 − t) × bancos ÷ PN]', [['Rf', 'bono del Tesoro de EE. UU. a 10 años'], ['ERP', 'prima de mercado de Damodaran'], ['(1 − R²)', 'ajuste de Pereiro: sólo escala la prima de mercado, no el riesgo país'], ['EMBI', 'riesgo país en USD']], `${ejL(X.ej)}: ${pc(X.rf, 2)} + ${nf(X.beta, 2)} × 0,70 × ${pc(X.erp, 2)} + ${pc(X.embi, 2)} = <b>${pc(X.ke, 2)}</b>.`)}
      ${ec('7.4', 'Kd y proveedores', 'Kd = interés devengado ÷ saldo promedio de préstamos ;  i<sub>prov</sub> = interés implícito de los planes ÷ saldo equivalente', [['tasa 0', 'préstamos conseguidos por Corteva y planes sin interés: bajan el Kd y el i<sub>prov</sub>']], `${ejL(X.ej)}: Kd ${pc(X.kd, 2)}, proveedores con costo ${pc(X.i_prov, 2)}.`)}
      </section>

      ${sec('c7-marginal', '7.4 · El próximo dólar', 'Para crecer, DESAB tiene una escalera de fuentes: primero las de tasa 0, después bancos y proveedores financiados, y al final el patrimonio', 'El WACC marginal es el costo de la fuente con que se financiaría el próximo dólar de capital. Es el que se compara con el RONIC esperado de una inversión (capítulo 8). Tasas después del 35 % de impuesto, salvo el Ke.')}
      ${graf('md-c7-esc', 'Figura 7.1 · Escalera de fuentes para el próximo dólar', 'Tasa anual después de impuesto · cartera de préstamos y planes de hoy', 'Fuente: costo efectivo del capital (préstamos reales y planes de proveedores medidos el 20/11/2026).', 'alto')}
      ${rec('cfo', 'Nota para el CFO · Cuánto endeudarse', `<p>Mientras el RONIC esperado del capital nuevo supere el escalón de la escalera que lo financia, endeudarse crea valor. ${E.slice(-2).every(x => x.ronic3 == null || x.ronic3 < 0) ? `Con RONIC de tres años negativo en ${E.slice(-2).map(x => ejL(x.ej)).join(' y ')}, ningún escalón con costo se justifica: la regla de la plataforma manda <b>desendeudar</b>.` : 'Hoy el RONIC de tres años permite usar los escalones que queden por debajo de él.'} El patrimonio es el escalón más caro (${pc(X.ke)}): retener resultados para crecer sólo conviene si el RONIC lo supera.</p>`)}
      </section>

      ${sec('c7-ej', '7.5 · El ejercicio elegido', '<span id="c7-ej-tit"></span>', '')}
      <div class="kpis k4" id="c7-kpis"></div>
      <div class="r2">${graf('md-c7-casc', 'Figura 7.2 · Del ROIC al spread: cada causa y cada fuente', 'pp del capital · aportes al ROIC (verde y rojo) y al WACC (gris)', 'Fuente: Rentabilidad (costo efectivo medido).', 'alto')}
      ${graf('md-c7-wacc', 'Figura 7.3 · El WACC por fuente', 'peso de la fuente × costo después de impuesto · pp', 'Fuente: idem.')}</div>
      <p class="md-lectura" id="c7-lectura"></p>
      </section>

      ${sec('c7-pelicula', '7.6 · La película', `El ROIC le ganó al WACC en ${crea.length} de ${E.length} ejercicios, y casi siempre gracias a la macro`, 'La cinta compara el ROIC con el WACC; las barras abren el ROIC en repetible y macro.')}
      ${graf('md-c7-cinta', 'Figura 7.4 · ROIC contra WACC por ejercicio', '% del capital · verde: crea valor; rojo: destruye', 'Fuente: Rentabilidad.', 'alto')}
      <div class="r2">${graf('md-c7-rep', 'Figura 7.5 · ROIC repetible y rentas de la macro', 'pp del capital por ejercicio', 'Fuente: idem.')}
      ${graf('md-c7-mxr', 'Figura 7.6 · Margen contra rotación', 'margen NOPAT (%) y rotación (veces) por ejercicio · la curva es el margen mínimo = WACC ÷ rotación', 'Fuente: idem.')}</div>
      ${graf('md-c7-roe', 'Figura 7.7 · ROE contra Ke', '% del patrimonio por ejercicio', 'Fuente: idem.')}
      </section>

      ${sec('c7-reducida', '7.7 · Fórmula reducida', 'Para el tablero, dos comparaciones', '')}
      ${rec('especial', 'Fórmulas para el tablero', `<p class="md-f">EVA = (margen × rotación − WACC) × K ;  margen mínimo = WACC ÷ rotación</p><p class="md-f">Crece con deuda si RONIC > escalón de la escalera que lo financia</p><p>Con la rotación de ${ejL(X.ej)} (${nf(X.rotacion, 2)}), el margen NOPAT mínimo para crear valor es ${pc((X.wacc || 0) / (X.rotacion || 1), 2)}; DESAB tuvo ${pc(X.margen, 2)}.</p>`)}
      </section>`;
    ligarIndice(cuerpo);
    G.barras('#md-c7-esc', { cats: esc0.map(x => x.fuente), series: [{ n: 'Tasa neta', d: esc0.map(x => x.neta), colores: esc0.map(x => x.neta === 0 ? G.C.sube : /Ke/.test(x.fuente) ? G.C.baja : G.C.s[0]), tips: esc0.map(x => G.tTip(x.fuente, [['Tasa', pc(x.tasa, 2)], ['Después de impuesto', pc(x.neta, 2)], ['Límite', x.limite]])) }] }, { unidad: 'p', horizontal: true, etiq: 260 });
    G.cinta('#md-c7-cinta', { x: E.map(x => ejL(x.ej)), a: { n: 'ROIC', d: E.map(x => x.roic) }, b: { n: 'WACC', d: E.map(x => x.wacc) } }, { unidad: 'p', alClic: i => elegir(E[i].ej) });
    G.barras('#md-c7-rep', { cats: E.map(x => ejL(x.ej)), series: [{ n: 'Repetible', d: E.map(x => x.roic_rep), color: G.C.real, apilado: true }, { n: 'Rentas de la macro', d: E.map(x => x.roic_norep), color: G.C.s[0], apilado: true }] }, { unidad: 'p', etiquetas: false, lineas: [{ n: 'WACC', d: E.map(x => x.wacc), color: G.C.roja, punteada: true }], alClic: j => elegir(E[j].ej) });
    G.dispersion('#md-c7-mxr', { puntos: E.filter(x => x.margen != null && x.rotacion).map(x => ({ x: x.rotacion, y: x.margen, n: ejL(x.ej), r: 10, color: x.roic > x.wacc ? G.C.sube : G.C.baja, tip: G.tTip(ejLargo(x.ej), [['Margen NOPAT', pc(x.margen, 2)], ['Rotación', nf(x.rotacion, 2)], ['ROIC', pc(x.roic)], ['WACC', pc(x.wacc)], ['Margen mínimo = WACC ÷ rotación', pc(x.wacc / x.rotacion, 2)]]) })) }, { ux: 'x', uy: 'p', xt: 'Rotación (ventas ÷ K)', yt: 'Margen NOPAT', etiquetas: true, alClic: p => elegir(+('20' + p.n.slice(2))) });
    G.lineas('#md-c7-roe', { x: E.map(x => ejL(x.ej)), series: [{ n: 'ROE', d: E.map(x => x.roe), color: G.C.real }, { n: 'Ke', d: E.map(x => x.ke), color: G.C.roja, punteada: true }] }, { unidad: 'p' });
    function elegir(e) { guardarEj(e); $$('.md-ejbar button', app).forEach(b => b.classList.toggle('act', valEj(b.dataset.e) === e)); pintarEj(e); $('#c7-ej').scrollIntoView({ behavior: 'smooth' }); }

    function pintarEj(e) {
      const x = E.find(z => z.ej === e); if (!x) return;
      const mac = (MAC.ejercicios || []).find(z => z.ej === e) || {};
      $('#c7-ej-tit').textContent = `${ejLargo(e)}: ROIC ${pc(x.roic)} contra WACC ${pc(x.wacc, 2)}, spread ${pp(x.spread)} y EVA ${mus(x.eva)}`;
      $('#c7-kpis').innerHTML = [kpi('ROIC', pc(x.roic), 'NOPAT ' + mu(x.nopat) + ' ÷ K ' + mu(x.K)), kpi('Margen × rotación', pc(x.margen, 2) + ' × ' + nf(x.rotacion, 2), 'Ec. 7.1'), kpi('WACC', pc(x.wacc, 2), 'sólo fuentes con costo: ' + pc(x.wacc_cc, 2)),
        kpi('EVA', mus(x.eva), 'repetible ' + mus(x.eva_rep) + ' · macro ' + mus(x.eva_norep)), kpi('ROE', pc(x.roe), 'resultado neto ' + mu(x.resultado_neto)), kpi('Ke', pc(x.ke, 2), 'spread de los dueños ' + pp(x.spread_eq)),
        kpi('Kd bancos', pc(x.kd, 2), 'cartera real'), kpi('Macro del año', 'd ' + pc(mac.devaluacion) + ' · π ' + pc(mac.infl_ar), 'EMBI ' + nf((x.embi || 0) * 1e4, 0) + ' pb')].join('');
      const ap = x.aporte || {};
      const pasos = R.rep.concat(R.norep).filter(k => ap[k]).map(k => ({ n: CORTOC[k], v: ap[k], color: R.norep.includes(k) ? (ap[k] >= 0 ? '#5B9BD5' : '#E8A0A8') : null, tip: G.tTip(k, [['Aporte al ROIC', pp(ap[k])], ['Tipo', R.norep.includes(k) ? 'renta de la macro (no repetible)' : 'repetible']]) }));
      pasos.push({ n: 'ROIC', v: x.roic, total: true });
      Object.entries(x.aporte_wacc || {}).forEach(([k, v]) => { if (v) pasos.push({ n: k, v: -v, color: G.C.ant, tip: G.tTip(k, [['Peso', pc((x.pesos || {})[k])], ['Costo neto', pc((x.costos || {})[k], 2)], ['Aporte al WACC', pp(v)]]) }); });
      pasos.push({ n: 'Spread', v: x.roic - x.wacc, total: true });
      G.cascada('#md-c7-casc', pasos, { unidad: 'p', rot: 40, periodo: ejLargo(e) });
      const ks = Object.keys(x.pesos || {});
      G.barras('#md-c7-wacc', { cats: ks, series: [{ n: 'Aporte al WACC', d: ks.map(k => (x.aporte_wacc || {})[k]), color: G.C.real, tips: ks.map(k => G.tTip(k, [['Peso en el capital', pc(x.pesos[k])], ['Costo después de impuesto', pc(x.costos[k], 2)], ['Peso × costo', pp(x.aporte_wacc[k])]])) }] }, { unidad: 'p' });
      $('#c7-lectura').innerHTML = `<b>Lectura.</b> En ${ejL(e)} el ROIC repetible fue ${pc(x.roic_rep)} y la macro ${x.roic_norep >= 0 ? 'sumó' : 'restó'} ${nf(Math.abs(x.roic_norep || 0) * 100, 1)} pp. ` +
        (x.roic_rep > x.wacc ? 'El negocio, sin la macro, le ganaba al WACC.' : `Sin la macro el negocio no cubría el WACC: le faltaron ${nf((x.wacc - x.roic_rep) * 100, 1)} pp de ROIC repetible, que con esta rotación equivalen a ${pc((x.wacc - x.roic_rep) / (x.rotacion || 1), 2)} de margen NOPAT o a ${nf((1 - x.roic_rep / x.wacc) * 365 / (x.rotacion || 1), 0)} días menos de capital.`);
    }
    pintarEj(ref.ej);
  }

  // ================================================================== C8 · RONIC, EVA, margin y momentum
  async function vDinamica(app) {
    /* 04/12/2026: MES, VER y UNIDAD mandan. Consolidado: los ejercicios oficiales del capítulo (dinamica.json) hasta el mes elegido y,
       si el mes no es junio, los 12 meses a ese mes (negocios, Σ unidades). Unidad: la misma dinámica con negocios desde EJ23
       (Σ Insumos + Combustibles + Granos + Servicios = consolidado). Lo que no tiene corte (la película) lleva el sello de consolidada. */
    const Dd = await datos('dinamica');
    const S = CTX.S, U1 = window.UNI, u = S.uni || 'cons', NOMU = U1.NOM[u];
    const N = await U1.datos(CTX);
    const P = N ? U1.periodos(N, S.mes) : [];
    const conU = u !== 'cons' && P.some(p => U1.fila(N, u, p.ym));
    const fil = (uu, p) => { const x = U1.dinamica(N, uu, p.ym); return x ? Object.assign(x, { ej: p.k }) : null; };
    const Ec = Dd.ejercicios.filter(x => x.K > 1 && `${x.ej}-06` <= S.mes);
    let E;
    if (conU) E = P.map(p => fil(u, p)).filter(Boolean);
    else { E = Ec.slice(); const m = P.find(p => p.k === 'm12'); const x = m && fil('cons', m); if (x) E.push(x); }
    const ref = marcoCap(app, 'manual-dinamica', E.map(x => x.ej), e => pintarEj(e));
    E = E.filter(x => ref.ejs.includes(x.ej));
    const cuerpo = ref.cuerpo, Ecc = Ec.filter(x => `${x.ej}-06` <= S.mes), X = Ecc[Ecc.length - 1] || Ec[Ec.length - 1], Y = E.find(x => x.ej === ref.ej) || E[E.length - 1];
    const quien = conU ? NOMU : 'DESAB', venta = conU && u === 'serv' ? 'ingresos' : 'ventas', lasV = conU && u === 'serv' ? 'los ingresos' : 'las ventas';
    const avisoU = u !== 'cons' && !conU ? `<p class="aviso"><b>${NOMU}: sin corte para ${mes(S.mes)}.</b> La apertura por unidad empieza en la ventana de 12 meses a jun-23 (EJ23). Esta página muestra DESAB entera; cada figura lleva el sello «Esta figura es consolidada».</p>` : '';
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 8 · Parte III · La dinámica del valor${conU ? ' · ' + NOMU : ''}</div>
      <h1 class="tit">El capital nuevo de los últimos tres años rindió ${pc(X.ronic3)} en ${ejL(X.ej)}: DESAB creció sin crear valor, y el momentum lo dice antes que el EVA</h1>
      <p class="bajada">El ROIC mira todo el capital; el RONIC sólo el que se agregó. ${conU ? `<b>${NOMU}</b>, ${ejLargo(Y.ej)}` : `En ${ejLargo(Y.ej)}`}: el EVA fue ${mus(Y.eva)}, el EVA margin ${pc(Y.eva_margen, 2)} de ${lasV} y el momentum ${pcs(Y.eva_momentum, 2)}${Y.dEVA != null ? `: el EVA ${Y.dEVA >= 0 ? 'subió' : 'bajó'} USD ${nf(Math.abs(Y.dEVA || 0), 2)} M en el año: ${mus(Y.dEVA_calidad)} del negocio, ${mus(Y.dEVA_macro)} de la macro y ${mus(Y.dEVA_wacc)} del costo de capital` : ''}.${conU ? ' El titular es de DESAB entera.' : ''}</p>
      ${avisoU}
      ${indice([['c8-ronic', 'RONIC'], ['c8-eva', 'EVA, margin y momentum'], ['c8-reinv', 'Reinversión y dividendos'], ['c8-ej', 'El período elegido'], ['c8-pelicula', 'La película'], ['c8-reducida', 'Fórmula reducida']])}

      ${sec('c8-ronic', '8.1 · RONIC', 'El ROIC promedia el capital viejo y el nuevo; el RONIC aísla el nuevo y dice si conviene seguir invirtiendo', 'El RONIC de un año es inestable cuando el capital cambia poco (divide por un número chico); el de tres años es el que se usa para decidir.')}
      ${ec('8.1', 'RONIC', 'RONIC = ΔNOPAT ÷ ΔK = (ΔNOPAT ÷ Δventas) × (Δventas ÷ ΔK) = margen incremental × rotación incremental', [['Δ', 'diferencia contra el año (o los tres años) anterior'], ['margen incremental', 'cuánto NOPAT dejó cada dólar de venta nueva'], ['rotación incremental', 'cuántas ventas nuevas generó cada dólar de capital nuevo']], Y.ronic3 != null ? `tres años a ${ejL(Y.ej)}: margen ${pc(Y.ronic3_margen, 1)} × rotación ${nf(Y.ronic3_rotacion, 2)} = <b>${pc(Y.ronic3)}</b>; un año: ${pc(Y.ronic)}.` : `un año a ${ejL(Y.ej)}: ${pc(Y.ronic)} (el de tres años necesita 36 meses de apertura).`, quien)}
      ${ec('8.2', 'Cómo el capital nuevo mueve el ROIC', 'ROIC<sub>t</sub> = ROIC<sub>t−1</sub> × K<sub>t−1</sub> ÷ K<sub>t</sub> + RONIC × ΔK ÷ K<sub>t</sub>', [['', 'si el RONIC es menor que el ROIC, crecer baja el ROIC aunque el negocio viejo no cambie']], '')}
      ${rec('cfo', 'Nota para el CFO · ROIC o RONIC', `<p>Para juzgar al equipo y medir el EVA: ROIC. Para decidir si invertir, crecer o pedir deuda: RONIC contra el WACC marginal (capítulo 7). Un ROIC alto con RONIC bajo es un negocio que se está gastando lo que construyó.</p>`)}
      </section>

      ${sec('c8-eva', '8.2 · EVA, margin y momentum', 'El EVA mide cuánto valor se creó; el margin lo pone en escala de ventas; el momentum dice si está mejorando', 'El momentum (Stewart) es la variación del EVA sobre las ventas del año anterior. Se abre en productividad (mejora del EVA margin) y crecimiento rentable (margin × crecimiento de ventas). Y por causa: calidad (el negocio), macro (rentas que no se repiten) y costo de capital (cambio del WACC).')}
      ${ec('8.3', 'EVA y EVA margin', 'EVA = NOPAT − WACC × K = (ROIC − WACC) × K ;  EVA margin = EVA ÷ ventas', [['', 'el EVA margin compara años y negocios de distinto tamaño']], `${ejL(Y.ej)}: ${mus(Y.eva)} ÷ ${mu(Y.ventas)} de ${venta} = ${pc(Y.eva_margen, 2)}.`, quien)}
      ${ec('8.4', 'EVA momentum', 'Momentum = ΔEVA ÷ ventas<sub>t−1</sub> = Δ(EVA ÷ ventas) + (EVA ÷ ventas) × g<sub>ventas</sub>', [['productividad', 'Δ EVA margin'], ['crecimiento rentable', 'EVA margin × crecimiento de ventas']], Y.eva_momentum != null ? `${ejL(Y.ej)}: ${pcs(Y.mom_productividad, 2)} + ${pcs(Y.mom_crecimiento, 2)} = <b>${pcs(Y.eva_momentum, 2)}</b>.` : '', quien)}
      ${ec('8.5', 'De dónde vino el cambio del EVA', 'ΔEVA = calidad + macro − ΔWACC × K<sub>t−1</sub>', [['calidad', 'cambio del EVA repetible sin el efecto del WACC: el momentum que se premia'], ['macro', 'cambio del EVA de las rentas de la macro: momentum «prestado»'], ['ΔWACC × K', 'el costo de capital (riesgo país, tasas)']], Y.dEVA != null ? `${ejL(Y.ej)}: ${mus(Y.dEVA_calidad)} + ${mus(Y.dEVA_macro)} + ${mus(Y.dEVA_wacc)} = ${mus(Y.dEVA)}.` : '', quien)}
      </section>

      ${sec('c8-reinv', '8.3 · Reinversión y dividendos', 'Reinvertir con RONIC bajo destruye valor más rápido; por eso la regla manda desendeudar o distribuir', '')}
      ${ec('8.6', 'Crecimiento fundamental', 'g = tasa de reinversión × RONIC ;  reinversión = ΔK ÷ NOPAT', [['', 'si la reinversión es mayor a 1, DESAB invierte más de lo que gana y se financia con proveedores o bancos']], `${ejL(Y.ej)}: reinversión ${pc(Y.reinversion, 0)}${Y.dividendos ? `; regla de dividendos: <b>${esc(Y.dividendos)}</b>` : conU ? '; la regla de dividendos es de DESAB entera, no de una unidad' : ''}.`, quien)}
      </section>

      ${sec('c8-ej', '8.4 · Toda la historia y el período elegido', '<span id="c8-ej-tit"></span>', `Arriba, cada período con la misma apertura${conU ? ` para ${NOMU} (desde EJ23, la primera apertura por unidad)` : ''}; el horizonte lo fija «Ver» y el último período, el mes elegido. Tocá un período para verlo abierto abajo.`)}
      <div class="r2">${graf('md-c8-deva-h', 'De dónde vino el cambio del EVA, período por período' + (conU ? ' · ' + NOMU : ''), 'M USD · calidad + macro + costo de capital = ΔEVA (línea)', conU ? 'Fuente: Rentabilidad por negocio (pentagono/negocios). Ec. 8.5.' : 'Fuente: Rentabilidad; 12 meses al mes elegido: Rentabilidad por negocio, Σ unidades. Ec. 8.5.')}
      ${graf('md-c8-mom-h', 'Momentum, período por período' + (conU ? ' · ' + NOMU : ''), `% de ${lasV} del año anterior · productividad + crecimiento rentable = momentum (línea)`, 'Fuente: idem. Ec. 8.4.')}</div>
      <div class="kpis k4" id="c8-kpis"></div>
      <p class="nota" id="c8-control"></p>
      <div class="r2">${graf('md-c8-deva', 'Figura 8.1 · De dónde vino el cambio del EVA' + (conU ? ' · ' + NOMU : ''), 'M USD del período · Ec. 8.5', conU ? 'Fuente: Rentabilidad por negocio.' : 'Fuente: Rentabilidad.')}
      ${graf('md-c8-mom', 'Figura 8.2 · Momentum: productividad y crecimiento' + (conU ? ' · ' + NOMU : ''), `% de ${lasV} del año anterior`, 'Fuente: idem.')}</div>
      </section>

      ${sec('c8-pelicula', '8.5 · La película', `El RONIC de tres años de DESAB fue negativo en ${Ecc.filter(x => x.ronic3 != null && x.ronic3 < 0).map(x => ejL(x.ej)).join(', ')}: en esos años el capital nuevo no rindió`, '')}
      ${graf('md-c8-ronic', 'Figura 8.3 · RONIC de tres años, ROIC y WACC', '% · por ejercicio', 'Fuente: Rentabilidad. El RONIC de un año va en el globo.', 'alto')}
      <div class="r2">${graf('md-c8-eva', 'Figura 8.4 · EVA y su cambio por causa', 'M USD por ejercicio', 'Fuente: idem.')}
      ${graf('md-c8-mm', 'Figura 8.5 · Momentum y EVA margin, 12 meses móviles', '% de las ventas · mes a mes', 'Fuente: serie del Pentágono (12 meses móviles; puede diferir del anual oficial).')}</div>
      ${graf('md-c8-mxr', 'Figura 8.6 · RONIC de tres años: margen incremental contra rotación incremental', 'cada punto es un ejercicio', 'Fuente: Ec. 8.1.')}
      </section>

      ${sec('c8-reducida', '8.6 · Fórmula reducida', 'Para el tablero: el signo de tres números', '')}
      ${rec('especial', 'Fórmulas para el tablero', `<p class="md-f">RONIC<sub>3</sub> − WACC  ·  momentum de calidad  ·  EVA margin</p><p>Los tres positivos: crecer. RONIC bajo y momentum de calidad positivo: arreglar antes de crecer. Los tres negativos: desendeudar y achicar capital (días de cobro y stock).</p>`)}
      </section>`;
    if (conU) ['#md-c8-deva-h', '#md-c8-mom-h', '#md-c8-deva', '#md-c8-mom', '#c8-kpis'].forEach(s => U1.marcar(s));
    ligarIndice(cuerpo);
    // la película es de DESAB entera, hasta el mes elegido
    const EP = Ecc.length ? Ecc : Ec;
    G.lineas('#md-c8-ronic', { x: EP.map(x => ejL(x.ej)), series: [{ n: 'RONIC 3 años', d: EP.map(x => x.ronic3), color: G.C.s[0] }, { n: 'ROIC', d: EP.map(x => x.roic), color: G.C.real }, { n: 'WACC', d: EP.map(x => x.wacc), color: G.C.roja, punteada: true }] },
      { unidad: 'p', cero: true, tip: i => { const x = EP[i]; return G.tTip(ejLargo(x.ej), [['RONIC 3 años', pc(x.ronic3)], ['RONIC 1 año', pc(x.ronic)], ['ΔK 3 años', mus(x.dK3)], ['ROIC', pc(x.roic)], ['WACC', pc(x.wacc)]]); }, alClic: i => !conU && elegir(EP[i].ej) });
    const EPE = EP.filter(x => x.dEVA != null);
    G.barras('#md-c8-eva', { cats: EPE.map(x => ejL(x.ej)), series: [{ n: 'Calidad', d: EPE.map(x => x.dEVA_calidad), color: G.C.real, apilado: true }, { n: 'Macro', d: EPE.map(x => x.dEVA_macro), color: G.C.s[0], apilado: true }, { n: 'Costo de capital', d: EPE.map(x => x.dEVA_wacc), color: G.C.ant, apilado: true }] }, { unidad: 'M', etiquetas: false, lineas: [{ n: 'EVA', d: EPE.map(x => x.eva), color: G.C.roja }], alClic: j => !conU && elegir(EPE[j].ej) });
    // toda la historia del período elegido: consolidado o unidad; VER recorta los ejercicios, el MES fija el último período
    const EH = U1.recorteEj(E.map(x => ({ k: x.ej, x }))).map(c => c.x);
    const tipD = x => G.tTip(ejLargo(x.ej) + (conU ? ' · ' + NOMU : ''), [['Calidad', mus(x.dEVA_calidad)], ['Macro', mus(x.dEVA_macro)], ['Costo de capital', mus(x.dEVA_wacc)], ['ΔEVA', mus(x.dEVA)], ['EVA del período', mus(x.eva)]], `${mus(x.dEVA_calidad)} + ${mus(x.dEVA_macro)} + ${mus(x.dEVA_wacc)} = ${mus(x.dEVA)}. Tocá para abrirlo.`);
    const EE = EH.filter(x => x.dEVA != null);
    G.barras('#md-c8-deva-h', { cats: EE.map(x => ejL(x.ej)), series: [{ n: 'Calidad', d: EE.map(x => x.dEVA_calidad), color: G.C.real, apilado: true, tips: EE.map(tipD) }, { n: 'Macro', d: EE.map(x => x.dEVA_macro), color: G.C.s[0], apilado: true, tips: EE.map(tipD) }, { n: 'Costo de capital', d: EE.map(x => x.dEVA_wacc), color: G.C.ant, apilado: true, tips: EE.map(tipD) }] },
      { unidad: 'M', etiquetas: false, sinHor: true, lineas: [{ n: 'ΔEVA', d: EE.map(x => x.dEVA), color: G.C.tinta || '#111' }], alClic: j => elegir(EE[j].ej) });
    const EM = EH.filter(x => x.eva_momentum != null);
    const tipM = x => G.tTip(ejLargo(x.ej) + (conU ? ' · ' + NOMU : ''), [['Productividad (Δ EVA margin)', pcs(x.mom_productividad, 2)], ['Crecimiento rentable', pcs(x.mom_crecimiento, 2)], ['Momentum', pcs(x.eva_momentum, 2)], ['EVA margin', pc(x.eva_margen, 2)], ['Crecimiento de ' + venta, pcs(x.g_ventas)]], `${pcs(x.mom_productividad, 2)} + ${pcs(x.mom_crecimiento, 2)} = ${pcs(x.eva_momentum, 2)}. Tocá para abrirlo.`);
    G.barras('#md-c8-mom-h', { cats: EM.map(x => ejL(x.ej)), series: [{ n: 'Productividad', d: EM.map(x => x.mom_productividad), color: G.C.real, apilado: true, tips: EM.map(tipM) }, { n: 'Crecimiento rentable', d: EM.map(x => x.mom_crecimiento), color: G.C.s[0], apilado: true, tips: EM.map(tipM) }] },
      { unidad: 'p', etiquetas: false, sinHor: true, lineas: [{ n: 'Momentum', d: EM.map(x => x.eva_momentum), color: G.C.tinta || '#111' }], alClic: j => elegir(EM[j].ej) });
    const mm = (Dd.mensual || []).filter(m => m.momentum != null && m.ym <= S.mes);
    G.lineas('#md-c8-mm', { x: mm.map(m => m.ym), series: [{ n: 'Momentum', d: mm.map(m => m.momentum), color: G.C.real }, { n: 'EVA margin', d: mm.map(m => m.margen_eva), color: G.C.s[0], punteada: true }] }, { unidad: 'p', xFmt: G.F.mes, cero: true });
    const pt = EP.filter(x => x.ronic3_margen != null && x.ronic3_rotacion != null && Math.abs(x.ronic3_rotacion) < 30);
    G.dispersion('#md-c8-mxr', { puntos: pt.map(x => ({ x: x.ronic3_rotacion, y: x.ronic3_margen, n: ejL(x.ej), r: 10, color: (x.ronic3 || 0) > x.wacc ? G.C.sube : G.C.baja, tip: G.tTip(ejLargo(x.ej), [['Margen incremental', pc(x.ronic3_margen, 1)], ['Rotación incremental', nf(x.ronic3_rotacion, 2)], ['RONIC 3 años', pc(x.ronic3)], ['WACC', pc(x.wacc)]]) })) }, { ux: 'x', uy: 'p', xt: 'Rotación incremental (Δventas ÷ ΔK)', yt: 'Margen incremental (ΔNOPAT ÷ Δventas)', etiquetas: true });
    function elegir(e) { if (!E.some(x => x.ej === e)) return; guardarEj(e); $$('.md-ejbar button', app).forEach(b => b.classList.toggle('act', valEj(b.dataset.e) === e)); pintarEj(e); $('#c8-ej').scrollIntoView({ behavior: 'smooth' }); }

    function pintarEj(e) {
      const x = E.find(z => z.ej === e); if (!x) return;
      $('#c8-ej-tit').textContent = `${conU ? NOMU + ' · ' : ''}${ejLargo(e)}: EVA ${mus(x.eva)}, momentum ${pcs(x.eva_momentum, 2)} y RONIC de tres años ${pc(x.ronic3)}`;
      $('#c8-kpis').innerHTML = [kpi('EVA', mus(x.eva), 'repetible ' + mus(x.eva_rep)), kpi('EVA margin', pc(x.eva_margen, 2), 'EVA ÷ ' + venta), kpi('Momentum', pcs(x.eva_momentum, 2), 'ΔEVA ÷ ' + venta + ' del año anterior'), kpi('RONIC 3 años', pc(x.ronic3), 'ΔK 3 años ' + mus(x.dK3)),
        kpi('RONIC 1 año', pc(x.ronic), 'ΔK ' + mus(x.dK)), kpi('Reinversión', pc(x.reinversion, 0), x.g_fund != null ? 'g fundamental ' + pc(x.g_fund) : 'ΔK ÷ NOPAT'), kpi('Crecimiento', venta + ' ' + pcs(x.g_ventas) + ' · NOPAT ' + pcs(x.g_nopat), ''),
        x.z != null ? kpi('Dividendos', esc(x.dividendos || '–'), 'Z″ ' + nf(x.z, 2) + ' (' + (x.z_zona || '') + ')') : kpi('Dividendos y Z″', '–', conU ? 'son de DESAB entera' : 'sólo en los ejercicios cerrados')].join('');
      // control: Σ de las cuatro unidades = consolidado, en el mismo período (regla M: una sola cifra por concepto)
      const p = P.find(q => q.k === e), ctl = $('#c8-control');
      if (ctl) {
        if (N && p && U1.fila(N, 'cons', p.ym)) {
          const su = U1.UK.map(k => U1.dinamica(N, k, p.ym)).filter(Boolean), c = U1.dinamica(N, 'cons', p.ym), s = k => su.reduce((a, z) => a + (z[k] || 0), 0);
          const ok = c.dEVA == null || Math.abs(s('dEVA') - c.dEVA) < 0.005;
          ctl.innerHTML = `Control, ${ejLargo(e)}: ${su.map(z => `${U1.NOM[z.u]} ${mus(z.eva)}`).join(' + ')} = EVA ${mus(s('eva'))}; consolidado ${mus(c.eva)}${c.dEVA != null ? ` · ΔEVA ${mus(s('dEVA'))} = ${mus(c.dEVA)} (calidad ${mus(s('dEVA_calidad'))}, macro ${mus(s('dEVA_macro'))}, costo de capital ${mus(s('dEVA_wacc'))})` : ''}. ${ok ? 'Cierra.' : '<b>No cierra: revisar.</b>'}${conU && u === 'serv' ? ' Servicios se mide sobre sus ingresos, que el Tablero no cuenta en la venta.' : ''}`;
        } else ctl.innerHTML = conU ? '' : `Ejercicio oficial del capítulo (dinamica.json). ${ejL(e) < 'EJ23' ? 'Sin apertura por unidad antes de EJ23.' : ''}`;
      }
      if (x.dEVA != null) {
        G.cascada('#md-c8-deva', [{ n: 'Calidad', v: x.dEVA_calidad, tip: G.tTip('Calidad', [['M USD', mus(x.dEVA_calidad)]], 'Cambio del EVA repetible sin el efecto del WACC.') }, { n: 'Macro', v: x.dEVA_macro, tip: G.tTip('Macro', [['M USD', mus(x.dEVA_macro)]], 'Cambio del EVA de las rentas no repetibles.') },
          { n: 'Costo de capital', v: x.dEVA_wacc, tip: G.tTip('−ΔWACC × K anterior', [['M USD', mus(x.dEVA_wacc)]]) }, { n: 'ΔEVA', v: x.dEVA, total: true }], { unidad: 'M', periodo: (conU ? NOMU + ' · ' : '') + ejLargo(e), sinHor: true });
        G.cascada('#md-c8-mom', [{ n: 'Productividad', v: x.mom_productividad, tip: G.tTip('Δ EVA margin', [['', pcs(x.mom_productividad, 2)]]) }, { n: 'Crecimiento rentable', v: x.mom_crecimiento, tip: G.tTip('EVA margin × g', [['', pcs(x.mom_crecimiento, 2)]]) }, { n: 'Momentum', v: x.eva_momentum, total: true }], { unidad: 'p', periodo: (conU ? NOMU + ' · ' : '') + ejLargo(e), sinHor: true });
      } else { $('#md-c8-deva').innerHTML = $('#md-c8-mom').innerHTML = `<p class="aviso">Sin el período anterior para comparar${conU ? ': la apertura por unidad empieza en EJ23' : ''}.</p>`; }
    }
    pintarEj(ref.ej);
  }

  // ================================================================== C5 · granos, canje y cosecha
  async function vGranos(app) {
    const Gr = await datos('granos');
    const M = Gr.medicion, T = M.total || {}, PE = M.por_ej || {};
    const { cuerpo } = marcoCap(app, 'manual-granos');
    const tr = T.tramo || {}, cos = T.cosecha || {}, can = T.canje || {};
    const cob = tr.recargo_debido ? tr.recargo_cobrado / tr.recargo_debido : null;
    const granosL = Object.keys(Gr.curvas || {}).filter(k => (Gr.curvas[k] || []).length);
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 5 · Parte II · El negocio con el campo</div>
      <h1 class="tit">Vender a cosecha o en canje es prestarle dólares al productor con garantía en granos: el plazo se cobra, la cantidad se fija al firmar y el futuro se vende ese mismo día</h1>
      <p class="bajada">Entre EJ24 y EJ26 DESAB vendió ${mu((tr.ventas_usd || 0) / 1e6)} a cosecha o en canje (${pc(tr.pct_ventas, 0)} de los bienes), a ${nf(tr.plazo_pactado, 0)} días pactados y ${nf(tr.dias_cobro, 0)} reales. Cobró ${mu((tr.recargo_cobrado || 0) / 1e6)} de recargo contra ${mu((tr.recargo_debido || 0) / 1e6)} que correspondían al WACC con costo: el ${pc(cob, 0)}.</p>
      ${indice([['c5-que', 'Qué es'], ['c5-cuando', 'Qué se fija y cuándo'], ['c5-formulas', 'Las fórmulas'], ['c5-calc', 'Calculadora'], ['c5-curvas', 'Las curvas de A3'], ['c5-desab', 'En DESAB'], ['c5-practica', 'En la práctica'], ['c5-reducida', 'Fórmula reducida']])}

      ${sec('c5-que', '5.1 · Qué es', 'El productor compra insumos hoy y paga con la cosecha: DESAB financia, carga el riesgo del precio del grano si no lo cubre, y a veces guarda stock hasta la entrega', '')}
      <div class="graf"><h3>Figura 5.1 · El recorrido de una venta en canje</h3><p class="sub">Continua: mercadería, granos o dinero. Punteada: precio fijado o cobertura. Pasá el cursor por cada momento.</p><div id="md-d51" class="md-diag"></div></div>
      </section>

      ${sec('c5-cuando', '5.2 · Qué se fija y cuándo', 'Hay tres modalidades y cada una deja el riesgo en un lugar distinto', '')}
      ${tabla(['Modalidad', 'Qué se fija al firmar', 'Riesgo de precio del grano', 'Riesgo de dólar', 'Qué hace DESAB'], [
        ['A cosecha en dólares', 'USD (contado + recargo por el plazo)', 'del productor', 'del productor si paga en pesos al dólar del cobro', 'cobra el plazo; nota de débito por diferencia de cambio'],
        ['Canje con quintales fijados', 'quintales = USD ÷ (futuro × (1 − 4,7 %))', '<b>de DESAB</b> desde la firma hasta que vende el grano', 'ninguno (grano en USD)', '<b>vende el futuro de la posición de cosecha el día de la firma</b>'],
        ['Canje a fijar', 'USD; el precio del grano se fija después', 'del productor hasta fijar; de DESAB si acepta grano sin fijar', 'del productor', 'pone fecha límite para fijar; mide el VaR de lo pendiente']])}
      ${rec('alerta', 'Lista de verificación · Reglas de la casa', `<ol><li>La cosecha se cobra igual que cualquier plazo: recargo = WACC con costo por los días hasta el cobro más la mora esperada.</li><li>Quintales = (contado + recargo) ÷ futuro de la posición de cosecha neto de 4,7 % (comisión y deducciones medidas).</li><li>Se vende el futuro el día que se firma el canje.</li><li>A la cosecha se vende el grano: sólo se guarda si el carry de la curva supera WACC × días ÷ 365 + almacenaje, y con el futuro vendido.</li><li>Nunca se guarda grano sin cubrir por devaluación.</li></ol>`)}
      </section>

      ${sec('c5-formulas', '5.3 · Las fórmulas', 'Cuatro cuentas deciden si el canje crea valor', '')}
      ${ec('5.1', 'Recargo por el plazo', 'R = contado × [(1 + WACC<sub>cc</sub>)<sup>d ÷ 365</sup> − 1] + contado × mora × LGD', [['WACC<sub>cc</sub>', 'costo de las fuentes con costo (las que de verdad financian el plazo)'], ['d', 'días hasta el cobro real (no el pactado)'], ['mora × LGD', 'pérdida esperada del grado del cliente']], `WACC con costo ${pc(Gr.wacc_cc, 2)}; grado ${M.grado}: mora ${pc(M.mora_grado, 1)} × LGD ${pc(M.lgd, 0)}.`)}
      ${ec('5.2', 'Quintales del canje', 'q = (contado + R) ÷ [F<sub>cosecha</sub> × (1 − 4,7 %)]', [['F<sub>cosecha</sub>', 'futuro de A3 de la posición de entrega (soja mayo, maíz abril, trigo diciembre)'], ['4,7 %', 'comisión 0,8 % + deducciones 3,9 % medidas en 7.361 certificados']], 'la calculadora de abajo lo hace con la curva de hoy.')}
      ${ec('5.3', 'Costo del stock hasta la entrega', 'C<sub>stock</sub> = valor × [(1 + WACC)<sup>días ÷ 365</sup> − 1] + almacenaje', [['días', 'desde que DESAB compra el insumo hasta que lo entrega'], ['almacenaje', `${pc(M.almacenaje, 1)} supuesto`]], 'si DESAB compra a Corteva a plazo y entrega antes de pagar, este costo lo financia el proveedor.')}
      ${ec('5.4', 'Guardar el grano', 'Conviene si F<sub>tarde</sub> ÷ F<sub>cosecha</sub> − 1 > WACC × d ÷ 365 + almacenaje', [['F<sub>tarde</sub>', 'futuro de la posición a la que se vendería después']], `la deriva del grano en USD 2024–26 fue soja ${pc((M.granos || {}).Soja ? M.granos.Soja.deriva_anual_usd : null)} y maíz ${pc(((M.granos || {})['Maíz'] || {}).deriva_anual_usd)} por año: muy debajo del costo de guardarlo.`)}
      </section>

      ${sec('c5-calc', '5.4 · Calculadora', 'Cuánto recargo cobrar y cuántos quintales pactar hoy', 'Con la curva de A3 del ' + (Gr.curvas_fecha || '') + '. Cambiá los valores y la cuenta se rehace.')}
      <div class="md-calc">
        <label>Contado (USD)<input type="number" id="cl-m" value="10000" step="500"></label>
        <label>Grano<select id="cl-g">${granosL.map(g => `<option>${g}</option>`).join('')}</select></label>
        <label>Posición de entrega<select id="cl-p"></select></label>
        <label>Días hasta el cobro real<input type="number" id="cl-d" value="200" step="5"></label>
        <label>WACC con costo (%)<input type="number" id="cl-w" value="${nf((Gr.wacc_cc || 0.065) * 100, 2).replace(',', '.')}" step="0.25"></label>
        <label>Mora × LGD (%)<input type="number" id="cl-r" value="${nf((M.mora_grado || 0) * (M.lgd || 0) * 100, 2).replace(',', '.')}" step="0.05"></label>
      </div>
      <div class="kpis k4" id="cl-out"></div>
      </section>

      ${sec('c5-curvas', '5.5 · Las curvas de A3', 'La curva del grano dice cuánto paga esperar; la del dólar, cuánto cuesta', '')}
      <div class="r2">${graf('md-c5-curva', 'Figura 5.2 · Futuros de granos por posición', 'USD por tonelada · ajuste de A3 del ' + (Gr.curvas_fecha || ''), 'Fuente: A3 Mercados (Rosario).')}
      ${graf('md-c5-dlr', 'Figura 5.3 · Dólar futuro por vencimiento', 'ARS por USD · ajuste del último día', 'Fuente: A3 Mercados (DLR).')}</div>
      </section>

      ${sec('c5-desab', '5.6 · En DESAB', `El recargo cubrió el ${pc(cob, 0)} de lo que correspondía, pero el tramo a plazo largo crea menos EVA que el resto a plazo con ventas parecidas`, 'Medición EJ24–26 en Clarion: plazos de 120 a 540 días con vencimiento en abril–julio o diciembre–enero (cosecha) y facturas cobradas al menos la mitad en granos (canje).')}
      <div class="kpis k4">${[kpi('Ventas a cosecha o canje', mu((tr.ventas_usd || 0) / 1e6), pc(tr.pct_ventas, 0) + ' de los bienes · EJ24–26'), kpi('Clientes', nf(tr.clientes, 0), 'canje: ' + nf(can.clientes, 0)), kpi('Plazo pactado · real', nf(tr.plazo_pactado, 0) + ' · ' + nf(tr.dias_cobro, 0) + ' días', ''), kpi('Recargo cobrado / debido', pc(cob, 0), mu((tr.recargo_cobrado || 0) / 1e6) + ' contra ' + mu((tr.recargo_debido || 0) / 1e6)),
        kpi('EVA del tramo', mu((tr.eva_usd || 0) / 1e6), 'resto a plazo: ' + mu(((T.resto_plazo || {}).eva_usd || 0) / 1e6)), kpi('Sobreprecio del canje', pc(M.sobreprecio_canje, 1), 'sobre el contado'), kpi('Canje abierto', mu(((M.canje_abierto || {}).exposicion || 0) / 1e6), nf((M.canje_abierto || {}).clientes, 0) + ' clientes · VaR 99 % ' + mu(((M.canje_abierto || {}).var99 || 0) / 1e6, 2)), kpi('Tasa implícita del recargo', pc((M.tasa_implicita || {}).tasa, 1), 'p5–p95: ' + pc((M.tasa_implicita || {}).p5) + '–' + pc((M.tasa_implicita || {}).p95))].join('')}</div>
      <div class="r2">${graf('md-c5-ej', 'Figura 5.4 · Ventas a cosecha y canje por ejercicio', 'M USD · bienes sin combustibles', 'Fuente: Clarion (comprobantes y medios de cobro).')}
      ${graf('md-c5-rec', 'Figura 5.5 · Recargo cobrado contra el que correspondía', 'M USD por tramo · EJ24–26', 'Fuente: idem; recargo debido por la Ec. 5.1.')}</div>
      ${tabla(['Sensibilidad', 'Supuesto', 'Faltante (−: sobra)'], Object.entries(M.sensibilidad || {}).map(([k, v]) => [k.replace('_', ' '), v.tasa != null ? 'tasa ' + pc(v.tasa) : 'grado ' + k.slice(-1), mus((v.faltante || 0) / 1e6)]))}
      </section>

      ${sec('c5-practica', '5.7 · En la práctica', 'Quién hace qué en un canje', '')}
      ${tabla(['Paso', 'Quién', 'Qué', 'Con qué dato'], [
        ['1 · Cotizar', 'Comercial', 'Contado + recargo por los días hasta el cobro real', 'WACC con costo, grado del cliente (cotizador)'],
        ['2 · Fijar quintales', 'Comercial con Granos', 'q = total ÷ futuro × (1 − 4,7 %)', 'curva de A3 del día'],
        ['3 · Cubrir', 'Granos / Tesorería', 'Vender q en el futuro de la posición de cosecha', 'A3, el mismo día'],
        ['4 · Entregar el insumo', 'Logística', 'Remito; si sale de stock propio, empieza a correr el costo de stock (Ec. 5.3)', 'Kardex'],
        ['5 · Recibir el grano', 'Granos', 'Certificado de depósito; deducciones', 'acopio'],
        ['6 · Vender el grano y desarmar la cobertura', 'Granos', 'Vender al disponible y recomprar el futuro', 'pizarra y A3'],
        ['7 · Cobrar la diferencia', 'Créditos y cobranzas', 'Si faltan quintales: nota de débito; si sobran: nota de crédito', 'cuenta corriente']])}
      </section>

      ${sec('c5-reducida', '5.8 · Fórmula reducida', 'Para el tablero', '')}
      ${rec('especial', 'Fórmulas para el tablero', `<p class="md-f">Recargo cobrado ÷ recargo debido ≥ 100 %  ·  quintales sin cubrir = 0  ·  grano guardado sólo si carry > WACC × d ÷ 365 + almacenaje</p><p>Hoy: ${pc(cob, 0)} del recargo; canje abierto ${mu(((M.canje_abierto || {}).exposicion || 0) / 1e6)} con VaR 99 % de ${mu(((M.canje_abierto || {}).var99 || 0) / 1e6, 2)}.</p>`)}
      </section>`;
    ligarIndice(cuerpo);
    diagrama('md-d51', {
      alto: 380, titulo: 'Recorrido del canje', nodos: [
        { id: 'pr', x: 10, y: 20, w: 170, h: 70, t: 'Proveedor', s: 'Corteva, BASF…\nfactura en USD a plazo', tipo: 'hoja', tip: 'DESAB compra el insumo en dólares a 180–250 días.' },
        { id: 'st', x: 10, y: 160, w: 170, h: 70, t: 'Stock de DESAB', s: 'costo: WACC × días', tipo: 'act', tip: 'Si el insumo espera en el depósito, su costo es la Ec. 5.3.' },
        { id: 'fi', x: 250, y: 160, w: 190, h: 70, t: 'Firma del canje', s: 'precio en USD + recargo\nquintales fijados', tipo: 'res', tip: 'Se fijan los USD y los quintales con el futuro de la posición de cosecha. Ese día se vende el futuro.' },
        { id: 'a3', x: 250, y: 20, w: 190, h: 70, t: 'A3: futuro vendido', s: 'q quintales a F', tipo: 'riesgo', tip: 'Cobertura: DESAB queda sin riesgo de precio del grano.' },
        { id: 'pd', x: 510, y: 160, w: 180, h: 70, t: 'Productor', s: 'siembra con el insumo', tipo: 'hoja', tip: 'Recibe el insumo; paga con la cosecha.' },
        { id: 'co', x: 760, y: 160, w: 220, h: 70, t: 'Cosecha y entrega', s: 'certificado · deducciones 4,7 %', tipo: 'act', tip: 'El productor entrega los granos; DESAB recibe el certificado.' },
        { id: 've', x: 760, y: 290, w: 220, h: 70, t: 'Venta del grano', s: 'disponible · se recompra el futuro', tipo: 'res', tip: 'Se vende el grano y se desarma la cobertura: el resultado queda fijado desde la firma.' },
        { id: 'pa', x: 250, y: 290, w: 190, h: 70, t: 'Pago al proveedor', s: 'USD al vencimiento', tipo: 'hoja', tip: 'Si el canje se cobra antes del vencimiento del proveedor, el plazo lo financió el proveedor.' }],
      flechas: [{ de: 'pr', a: 'st', t: 'insumo' }, { de: 'st', a: 'fi', t: '' }, { de: 'fi', a: 'pd', t: 'entrega' }, { de: 'fi', a: 'a3', t: 'cubre', punt: true }, { de: 'pd', a: 'co', t: 'cosecha' }, { de: 'co', a: 've', t: 'granos' }, { de: 've', a: 'pa', t: 'dólares' }, { de: 'a3', a: 've', t: 'se desarma', punt: true, curva: 120 }]
    });
    const cv = Gr.curvas || {};
    const xs = [...new Set(Object.values(cv).flat().map(z => z.ym))].sort();
    G.lineas('#md-c5-curva', { x: xs, series: granosL.filter(g => cv[g].length > 1).map((g, i) => ({ n: g, d: xs.map(x => (cv[g].find(z => z.ym === x) || {}).usd_t ?? null), color: [G.C.real, G.C.s[0], G.C.s[3], G.C.s[2]][i % 4] })) }, { unidad: 'n', xFmt: G.F.mes });
    G.barras('#md-c5-dlr', { cats: (Gr.dolar || []).map(z => mes(z.ym)), series: [{ n: 'Dólar futuro', d: (Gr.dolar || []).map(z => z.ajuste), color: G.C.real, tips: (Gr.dolar || []).map(z => G.tTip(z.contrato, [['Ajuste', tc(z.ajuste)], ['TNA implícita', pc(z.tna)]])) }] }, { unidad: 'n', etiquetas: false });
    const ks = Object.keys(PE).sort();
    G.barras('#md-c5-ej', { cats: ks.map(e => ejL(+e)), series: [{ n: 'Sólo cosecha', d: ks.map(e => ((PE[e].cosecha || {}).ventas_usd - ((PE[e].ambos || {}).ventas_usd || 0)) / 1e6), color: G.C.s[0], apilado: true },
      { n: 'Cosecha y canje', d: ks.map(e => ((PE[e].ambos || {}).ventas_usd || 0) / 1e6), color: G.C.real, apilado: true }, { n: 'Sólo canje', d: ks.map(e => ((PE[e].canje || {}).ventas_usd - ((PE[e].ambos || {}).ventas_usd || 0)) / 1e6), color: G.C.s[3], apilado: true }] }, { unidad: 'M' });
    const tram = [['Cosecha', T.cosecha], ['Canje', T.canje], ['Resto a plazo', T.resto_plazo]].filter(z => z[1]);
    G.barras('#md-c5-rec', { cats: tram.map(z => z[0]), series: [{ n: 'Cobrado', d: tram.map(z => z[1].recargo_cobrado / 1e6), color: G.C.real }, { n: 'Debido (WACC con costo)', d: tram.map(z => z[1].recargo_debido / 1e6), tipo: 'ppto' }] }, { unidad: 'M' });
    // calculadora
    const selP = () => { const g = $('#cl-g').value; $('#cl-p').innerHTML = (cv[g] || []).map(z => `<option value="${z.ym}">${z.posicion} · USD ${nf(z.usd_t, 1)}/t</option>`).join(''); };
    const calc = () => {
      const m = +$('#cl-m').value || 0, d = +$('#cl-d').value || 0, w = (+$('#cl-w').value || 0) / 100, r = (+$('#cl-r').value || 0) / 100;
      const pos = (cv[$('#cl-g').value] || []).find(z => z.ym === $('#cl-p').value) || {};
      const rec = m * (Math.pow(1 + w, d / 365) - 1) + m * r, tot = m + rec, F = pos.usd_t || 0, net = F * (1 - Gr.deducciones);
      const tn = net ? tot / net : null;
      $('#cl-out').innerHTML = [kpi('Recargo por el plazo', 'USD ' + nf(rec, 0), `${nf(m, 0)} × [(1 + ${nf(w * 100, 2)} %)^(${d}/365) − 1] + mora`), kpi('Total a cobrar', 'USD ' + nf(tot, 0), 'recargo ' + pc(rec / (m || 1), 2) + ' del contado'),
        kpi('Futuro de la posición', 'USD ' + nf(F, 1) + '/t', 'neto de 4,7 %: ' + nf(net, 1)), kpi('Quintales a pactar', tn == null ? '–' : nf(tn * 10, 1) + ' qq', tn == null ? '' : nf(tn, 2) + ' t · vender ese futuro hoy')].join('');
    };
    $('#cl-g').onchange = () => { selP(); calc(); };
    $$('.md-calc input, #cl-p').forEach(i => i.oninput = calc);
    if (cv['Soja']) $('#cl-g').value = 'Soja';
    selP(); const sj = (cv['Soja'] || []).find(z => /MAY/.test(z.posicion)); if (sj && $('#cl-g').value === 'Soja') $('#cl-p').value = sj.ym; calc();
  }

  // ================================================================== C11 · otras variables
  async function vOtras(app) {
    const O = await datos('otras');
    const { cuerpo } = marcoCap(app, 'manual-otras');
    const EST = { a_favor: ['a favor', G.C.sube], en_contra: ['en contra', G.C.baja], neutro: ['neutro', G.C.ant] };
    const fmtV = (v, u) => v == null ? '–' : u === '%' ? pc(v, 1) : nf(v, Math.abs(v) >= 100 ? 0 : 2) + (u && u !== 'índice' ? ' ' + u : '');
    const grupos = Object.entries(O.grupos || {});
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 11 · Parte IV · El entorno</div>
      <h1 class="tit">Además del dólar y la tasa, a DESAB la mueven el precio del grano, la relación insumo-producto, la lluvia y el crédito del productor</h1>
      <p class="bajada">${esc(O.lectura || '')}: ${(O.puntos || {}).a_favor || 0} indicadores a favor, ${(O.puntos || {}).en_contra || 0} en contra y ${(O.puntos || {}).neutro || 0} neutros (balance ${pcs(O.balance, 0)}). Cada indicador dice cómo influye en DESAB y, donde hay historia, si se mueve antes que la venta.</p>
      ${indice(grupos.map(([g], i) => ['c11-g' + i, g]).concat([['c11-series', 'Las series'], ['c11-faltan', 'Las variables del productor'], ['c11-reducida', 'Fórmula reducida']]))}
      ${grupos.map(([g, L], i) => sec('c11-g' + i, '11.' + (i + 1), esc(g), '') + tabla(['Indicador', 'Último', 'Hace un año', 'Variación 12 m', 'Para DESAB', 'Cómo influye'],
        L.map(x => [esc(x.n), fmtV(x.ultimo, x.u), fmtV(x.hace_anio, x.u), x.var_anio == null ? '–' : (x.t === 'dif' ? pp(x.var_anio) : pcs(x.var_anio)), `<span style="color:${(EST[x.estado] || EST.neutro)[1]};font-weight:700">● ${(EST[x.estado] || EST.neutro)[0]}</span>`, esc(x.como || '')])) + '</section>').join('')}
      ${sec('c11-series', '11.' + (grupos.length + 1), 'Las series que más mueven a DESAB', 'Misma escala de tiempo; cada una con su unidad.')}
      <div class="md-multi" id="c11-multi"></div>
      </section>
      ${sec('c11-faltan', '11.' + (grupos.length + 2), 'Las siete variables del productor que se sumaron', 'Hasta el 04/12/2026 no se medían. Ya están en las tablas de arriba y se actualizan solas. Quedan listas para entrar como factores de riesgo del óptimo integrado: todavía no están conectadas a ese modelo.')}
      ${tabla(['Variable', 'Fuente', 'Indicador', 'Para tener en cuenta'], [
        ['Derechos de exportación de soja, maíz y trigo', 'Decretos del PEN (InfoLEG): 230/2020 a 423/2026', 'dex_soja · dex_maiz · dex_trigo', 'Desde 2020. Un decreto nuevo se agrega a mano en mercado/fuentes_agro.py; el cronograma ya decretado hasta 2028 se usa para proyectar, no como dato real'],
        ['Alquiler de campo (qq de soja por ha)', 'MAGyP, Márgenes y Resultados (trimestral)', 'arriendo_qq', 'Costo del arrendamiento ÷ precio de la soja a cosecha, promedio de Núcleo Sur, Núcleo Norte, oeste de Buenos Aires y sur de Córdoba'],
        ['Margen bruto por cultivo y zona', 'MAGyP, Márgenes y Resultados', 'mb_soja · mb_maiz', '9 cultivos × 16 regiones; faltan jun-21 y sep-21 (cuadros sin texto)'],
        ['Grano sin vender del productor', 'MAGyP, compras y DJVE semanal (SIO-Granos) y producción MAGyP / GEA', 'sin_comprar_soja · sin_comprar_maiz · sin_comprar_trigo', 'Producción − compras de exportación e industria: es un techo (no descuenta consumo animal ni semilla)'],
        ['Tasa del crédito al productor en USD y en pesos', 'BCRA, documentos a sola firma a PyMEs (variables 1963 y 1929)', 'tasa_pyme_usd · tasa_pyme_ars', 'El BCRA no publica tasas por actividad: es la mejor aproximación libre; falta la línea agro del BNA'],
        ['Real y precios FOB de Brasil', 'FRED DEXBZUS y Comexstat (MDIC)', 'brl · fob_brasil_soja · fob_brasil_maiz', 'Valor unitario FOB oficial en lugar de CEPEA'],
        ['Principios activos chinos (glifosato, atrazina)', 'Comexstat: lo que Brasil importa desde China', 'china_glifosato · china_atrazina', 'Agropages y CCM piden suscripción; si se consigue el precio, se carga en datos/mercado_manual/<id>.csv con su fuente']])}
      </section>
      ${sec('c11-reducida', '11.' + (grupos.length + 3), 'Fórmula reducida', '')}
      ${rec('especial', 'Para el tablero', `<p class="md-f">Poder de compra del productor ≈ precio del grano de cosecha ÷ precio del insumo (relación insumo-producto) × rinde esperado (lluvia)</p><p>Si cae dos meses seguidos, bajar las metas de volumen y endurecer el crédito antes de la campaña.</p>`)}
      </section>`;
    ligarIndice(cuerpo);
    const S = O.series || {}, todos = grupos.flatMap(([, L]) => L);
    $('#c11-multi').innerHTML = Object.keys(S).filter(k => (S[k] || []).length > 3).map(k => { const x = todos.find(z => z.id === k) || { n: k }; return `<div class="graf"><h3>${esc(x.n)}</h3><p class="sub">${esc(x.u || '')}</p><div class="lienzo bajo" id="m11-${k}"></div></div>`; }).join('');
    Object.keys(S).filter(k => (S[k] || []).length > 3).forEach(k => { const s = S[k], x = todos.find(z => z.id === k) || {}; G.lineas('#m11-' + k, { x: s.map(p => String(p[0]).slice(0, 10)), series: [{ n: x.n || k, d: s.map(p => p[1]), color: (EST[x.estado] || EST.neutro)[1] }] }, { unidad: x.u === '%' ? 'p' : 'n', etiquetas: false }); });
  }

  // ================================================================== C9 · historia ejercicio por ejercicio
  async function vHistoria(app) {
    const [MAC, REM, COB, BAL, ROI, DIN] = await Promise.all(['macro', 'remedicion', 'cobertura', 'balance', 'roic', 'dinamica'].map(datos));
    const by = (L, e) => (L || []).find(x => x.ej === e) || {};
    const ejs = ROI.ejercicios.map(x => x.ej);
    const ref = marcoCap(app, 'manual-historia', ejs, e => pintar(e));
    const cuerpo = ref.cuerpo; ejs.splice(0, ejs.length, ...ref.ejs);
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 9 · Parte IV · Aprender de lo que pasó</div>
      <h1 class="tit">Cada ejercicio cuenta la misma historia con otros números: la macro decidió el signo del EVA más veces que el negocio</h1>
      <p class="bajada">Elegí un ejercicio en la franja o arriba. La página junta lo que dicen los capítulos 1 a 8 sobre ese año: cómo fue la macro, qué posición tenía DESAB, qué le hizo al resultado, cómo quedó el ROIC contra el WACC, qué habría convenido hacer y qué se aprende.</p>
      ${sec('c9-hist', 'Toda la historia', 'El ROIC contra el WACC y la macro en el resultado, ejercicio por ejercicio', 'Tocá un año para abrirlo abajo.')}
      <div class="r2">${graf('md-c9-roic-h', 'Del ROIC al EVA, ejercicio por ejercicio', '% del capital · repetible + macro = ROIC (línea); WACC punteada', 'Fuente: capítulo 7.')}${graf('md-c9-res-h', 'La macro en el resultado, ejercicio por ejercicio', 'M USD · remedición, tenencia, intereses en pesos y licuación; neto (línea)', 'Fuente: capítulo 3.')}</div>
      </section>
      <div class="md-franja" id="c9-franja"></div>
      <div id="c9-cuerpo"></div>`;
    {
      /* 04/12/2026: MES, VER y UNIDAD. Consolidado: capítulos 7 y 3 hasta el mes elegido. Unidad: Rentabilidad por negocio desde EJ23
         (ROIC = NOPAT ÷ K de la unidad; las cuatro piezas de la macro son las causas no repetibles de la unidad; Σ unidades = consolidado). */
      const S = CTX.S, U1 = window.UNI, u = S.uni || 'cons', N = await U1.datos(CTX);
      const PU = N && u !== 'cons' ? U1.periodos(N, S.mes).map(p => Object.assign(U1.fila(N, u, p.ym) || {}, { ej: p.k, ok: !!U1.fila(N, u, p.ym) })).filter(x => x.ok) : [];
      const conU = PU.length > 0, NOMU = U1.NOM[u];
      // consolidado: los ejercicios oficiales y, si el mes no es junio, los 12 meses a ese mes (Σ unidades)
      const pm = N && U1.periodos(N, S.mes).find(p => p.k === 'm12'), m12c = pm && U1.fila(N, 'cons', pm.ym) ? Object.assign(U1.fila(N, 'cons', pm.ym), { ej: 'm12' }) : null;
      const RE = conU ? U1.recorteEj(PU.map(x => ({ k: x.ej, x }))).map(c => c.x)
        : U1.recorteEj(ROI.ejercicios.filter(r => r.roic != null && ref.ejs.includes(r.ej)).map(x => ({ k: x.ej, x })).concat(m12c ? [{ k: 'm12', x: m12c }] : [])).map(c => c.x);
      const tipR = r => G.tTip((conU ? NOMU + ' · ' : '') + ejLargo(r.ej), [['Repetible', pc(r.roic_rep)], ['Macro', pcs(r.roic_norep)], ['ROIC', pc(r.roic)], ['WACC', pc(r.wacc)], ['Spread', pcs((r.roic || 0) - (r.wacc || 0))], ['EVA', mus(r.eva)]], conU ? 'Rentabilidad por negocio.' : 'Tocá para abrirlo.');
      G.barras('#md-c9-roic-h', { cats: RE.map(r => ejL(r.ej)), series: [{ n: 'Repetible', d: RE.map(r => r.roic_rep), color: G.C.real, apilado: true, tips: RE.map(tipR) }, { n: 'Macro', d: RE.map(r => r.roic_norep), color: G.C.s[0], apilado: true, tips: RE.map(tipR) }] },
        { unidad: 'p', etiquetas: false, sinHor: true, lineas: [{ n: 'ROIC', d: RE.map(r => r.roic), color: G.C.tinta || '#111' }, { n: 'WACC', d: RE.map(r => r.wacc), color: G.C.roja, punteada: true }], alClic: j => typeof RE[j].ej === 'number' && ejs.includes(RE[j].ej) && abrir(RE[j].ej) });
      const PZ = [['remedicion', 'Remedición', G.C.baja], ['tenencia', 'Tenencia', G.C.s[2]], ['intereses', 'Intereses en pesos', G.C.s[0]], ['licuacion', 'Licuación', G.C.ant]];
      const netoM = o => (o.remedicion || 0) + (o.tenencia || 0) + (o.intereses || 0) + (o.licuacion || 0);
      const ME = conU ? RE.filter(x => x.macro).map(x => ({ ej: x.ej, oficial: x.macro }))
        : U1.recorteEj((REM.ejercicios || []).filter(x => x.oficial && ref.ejs.includes(x.ej) && `${x.ej}-06` <= S.mes).map(x => ({ k: x.ej, x })).concat(m12c && m12c.macro ? [{ k: 'm12', x: { ej: 'm12', oficial: m12c.macro } }] : [])).map(c => c.x);
      const tipX = x => G.tTip((conU ? NOMU + ' · ' : '') + ejLargo(x.ej), PZ.map(([k, n]) => [n, mus(x.oficial[k])]).concat([['Neto de la macro', mus(netoM(x.oficial))]]), conU ? 'Causas no repetibles de la unidad, antes de impuesto.' : 'Tocá para abrirlo.');
      G.barras('#md-c9-res-h', { cats: ME.map(x => ejL(x.ej)), series: PZ.map(([k, n, c]) => ({ n, d: ME.map(x => x.oficial[k] || 0), color: c, apilado: true, tips: ME.map(tipX) })) },
        { unidad: 'M', etiquetas: false, sinHor: true, lineas: [{ n: 'Neto de la macro', d: ME.map(x => netoM(x.oficial)), color: G.C.tinta || '#111' }], alClic: j => typeof ME[j].ej === 'number' && ejs.includes(ME[j].ej) && abrir(ME[j].ej) });
      if (conU) {
        ['#md-c9-roic-h', '#md-c9-res-h'].forEach(s => U1.marcar(s));
        $('#md-c9-roic-h').closest('.graf').querySelector('h3').textContent = 'Del ROIC al EVA de ' + NOMU + ', período por período';
        $('#md-c9-res-h').closest('.graf').querySelector('h3').textContent = 'La macro en el resultado de ' + NOMU + ', período por período';
        $('#md-c9-roic-h').closest('.graf').querySelector('.fuente').textContent = 'Fuente: Rentabilidad por negocio (pentagono/negocios), desde EJ23. Σ unidades = consolidado.';
        $('#md-c9-res-h').closest('.graf').querySelector('.fuente').textContent = 'Fuente: idem; causas no repetibles de la unidad. Σ unidades = capítulo 3.';
      } else if (u !== 'cons') $('#c9-hist').insertAdjacentHTML('beforeend', `<p class="aviso"><b>${NOMU}: sin corte para ${mes(S.mes)}.</b> La apertura por unidad empieza en EJ23; las figuras son de DESAB entera.</p>`);
    }
    function abrir(e) { guardarEj(e); $$('.md-ejbar button', app).forEach(x => x.classList.toggle('act', valEj(x.dataset.e) === e)); pintar(e); $('#c9-franja').scrollIntoView({ behavior: 'smooth' }); }
    $('#c9-franja').innerHTML = ejs.map(e => { const r = by(ROI.ejercicios, e); return `<button data-e="${e}" class="${(r.eva || 0) >= 0 ? 'crea' : 'destruye'}" title="EVA ${mus(r.eva)}"><b>${ejL(e)}</b><span>${mus(r.eva)}</span></button>`; }).join('');
    $$('#c9-franja button').forEach(b => b.onclick = () => { guardarEj(b.dataset.e); $$('.md-ejbar button', app).forEach(x => x.classList.toggle('act', x.dataset.e === b.dataset.e)); pintar(+b.dataset.e); });
    function pintar(e) {
      $$('#c9-franja button').forEach(b => b.classList.toggle('act', valEj(b.dataset.e) === e));
      const m = by(MAC.ejercicios, e), r = by(ROI.ejercicios, e), d = by(DIN.ejercicios, e), b = by(BAL.ejercicios, e), rm = by(REM.ejercicios, e), c = by(COB.ejercicios, e);
      const o = rm.oficial || {}, neto = (o.remedicion || 0) + (o.tenencia || 0) + (o.intereses || 0);
      const pos = b.posicion || {};
      const leccion = [];
      if (m.tcr_var != null && m.tcr_var > 0.1) leccion.push(`El peso se depreció ${pc(m.tcr_var)} en términos reales: los pesos netos (${mus(pos.n_pesos)}) perdieron y la estructura se licuó. ${(c.res_largo || 0) > 0 ? `Cubrirse al cierre anterior habría ganado ${pc(c.res_largo)} del nocional.` : ''}`);
      if (m.tcr_var != null && m.tcr_var < -0.03) leccion.push(`El peso se apreció ${pc(-m.tcr_var)} en términos reales: los pesos a tasa ganaron en dólares (${pcs(m.carry_pesos_usd)}) y la estructura en pesos se encareció en USD. Cubrirse costó ${c.res_largo != null ? pc(-c.res_largo) : 'la diferencia de tasas'}.`);
      if (r.roic_rep != null && r.wacc != null) leccion.push(r.roic_rep >= r.wacc ? `El negocio solo (ROIC repetible ${pc(r.roic_rep)}) le ganó al WACC (${pc(r.wacc)}): un año para repetir (capítulo 10, palancas).` : `Sin la macro, el negocio no cubrió el WACC: le faltaron ${nf((r.wacc - r.roic_rep) * 100, 1)} pp de ROIC repetible, unos ${nf((1 - r.roic_rep / r.wacc) * 365 / (r.rotacion || 1), 0)} días de capital de más.`);
      if (d.ronic3 != null) leccion.push(d.ronic3 >= r.wacc ? `El capital nuevo de tres años rindió ${pc(d.ronic3)}: crecer creó valor.` : `El capital nuevo de tres años rindió ${pc(d.ronic3)}, debajo del WACC: crecer no creó valor; la regla de dividendos dijo «${esc(d.dividendos || '–')}».`);
      $('#c9-cuerpo').innerHTML = `
        ${sec('c9-t', ejLargo(e), `${ejL(e)}: EVA ${mus(r.eva)}, con el dólar ${pcs(m.devaluacion)} y la inflación ${pc(m.infl_ar)}`, '')}
        <div class="kpis k4">${[kpi('Devaluación · inflación', pc(m.devaluacion) + ' · ' + pc(m.infl_ar), 'Δ tipo de cambio real ' + pcs(m.tcr_var)), kpi('Tasa en pesos', pc(m.tasa_pesos), 'real ' + pcs(m.tasa_real_pesos) + ' · rinde en USD ' + pcs(m.carry_pesos_usd)), kpi('EMBI medio', m.embi == null ? '–' : nf(m.embi * 1e4, 0) + ' pb', 'REM esperaba ' + pc(m.rem_dev_esperada)), kpi('Posición al cierre', 'pesos ' + mus(pos.n_pesos), 'dólares ' + mus(pos.n_dolares)),
          kpi('Remedición · tenencia · intereses', mus(o.remedicion) + ' · ' + mus(o.tenencia) + ' · ' + mus(o.intereses), 'neto ' + mus(neto)), kpi('ROIC · WACC', pc(r.roic) + ' · ' + pc(r.wacc), 'repetible ' + pc(r.roic_rep)), kpi('Momentum · RONIC 3 años', pcs(d.eva_momentum, 2) + ' · ' + pc(d.ronic3), 'calidad ' + mus(d.dEVA_calidad)), kpi('Cubrirse al cierre anterior', pcs(c.res_largo), 'renovando: ' + pcs(c.res_rollo))].join('')}</div>
        <div class="r2">${graf('md-c9-roic', 'Del ROIC al EVA en ' + ejL(e), 'pp del capital · repetible, macro y costo de capital', 'Fuente: capítulo 7.')}${graf('md-c9-res', 'La macro en el resultado de ' + ejL(e), 'M USD del ejercicio', 'Fuente: capítulo 3.')}</div>
        ${rec('cfo', 'Qué se aprende de ' + ejL(e), '<ul>' + leccion.map(t => `<li>${t}</li>`).join('') + '</ul>')}
        </section>`;
      G.cascada('#md-c9-roic', [{ n: 'Repetible', v: r.roic_rep }, { n: 'Macro', v: r.roic_norep, color: G.C.s[0] }, { n: 'ROIC', v: r.roic, total: true }, { n: 'WACC', v: -(r.wacc || 0), color: G.C.ant }, { n: 'Spread', v: (r.roic || 0) - (r.wacc || 0), total: true }].filter(p => p.v != null), { unidad: 'p' });
      G.cascada('#md-c9-res', [{ n: 'Remedición', v: o.remedicion }, { n: 'Tenencia', v: o.tenencia }, { n: 'Intereses en pesos', v: o.intereses }, { n: 'Licuación', v: o.licuacion }, { n: 'Neto de la macro', v: neto + (o.licuacion || 0), total: true }].filter(p => p.v != null), { unidad: 'M' });
    }
    pintar(ref.ej);
  }

  // ================================================================== C10 · riesgo, Monte Carlo y funcionamiento óptimo
  async function vRiesgo(app) {
    const R = await datos('riesgo');
    const { cuerpo } = marcoCap(app, 'manual-riesgo');
    const X = R.exposiciones, S = R.sim, H = S.rem || S.historia, P = R.palancas || {};
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 10 · Parte IV · Riesgo y decisión</div>
      <h1 class="tit">La estructura en pesos ya es una apuesta contra el peso: con pocos pesos netos, cubrirse con futuros no baja el riesgo del EVA, lo sube</h1>
      <p class="bajada">Diez mil escenarios de los próximos 12 meses, con las exposiciones de hoy: ${mus(X.N_hoy)} netos en pesos, ${mu(X.estructura)} de estructura en pesos por año y ${mu(X.K)} de capital. Con lo que espera el REM, la probabilidad de EVA negativo es ${pc(H.p_eva_neg, 0)}; cubriendo los pesos con dólar futuro sube a ${pc(H.p_eva_neg_cubierto, 0)}, porque el futuro cuesta ${pc(-X.pesos_cubierto, 1)} y la estructura ya compensa el riesgo cambiario.</p>
      ${indice([['c10-canales', 'Los tres canales'], ['c10-sim', 'La simulación'], ['c10-escen', 'Escenarios'], ['c10-optimo', 'Funcionamiento óptimo'], ['c10-reducida', 'Fórmula reducida']])}

      ${sec('c10-canales', '10.1 · Los tres canales', 'La macro le llega al EVA por los pesos que tiene DESAB, por la estructura que paga en pesos y por el riesgo país dentro del costo de capital', '')}
      ${ec('10.1', 'Pesos', 'ΔEVA<sub>pesos</sub> = N × [(1 + r<sub>real</sub>)(1 + π<sub>US</sub>) ÷ (1 + Δq) − 1]', [['N', 'posición monetaria neta en pesos (capítulo 2)'], ['Δq', 'cambio del tipo de cambio real (capítulo 1)']], `hoy N = ${mus(X.N_hoy)} (al cierre de EJ26 eran ${mus(X.N_cierre)}).`)}
      ${ec('10.2', 'Licuación de estructura', 'ΔEVA<sub>estructura</sub> = estructura × ½ × [1 − 1 ÷ (1 + Δq)]', [['estructura', 'gastos de estructura en pesos, en USD por año'], ['½', 'el gasto se paga mes a mes: en promedio sufre la mitad del cambio del año']], `${mu(X.estructura)} por año: cada 10 % de depreciación real ahorra ${mu(X.estructura * 0.5 * (1 - 1 / 1.1))}.`)}
      ${ec('10.3', 'Costo de capital', 'ΔEVA<sub>costo</sub> = −ΔEMBI × peso del patrimonio × K', [['ΔEMBI', 'cambio del riesgo país en el año']], `peso del patrimonio ${pc(X.w_eq)} × K ${mu(X.K)}: cada 100 pb cuestan ${mu(0.01 * X.w_eq * X.K)}.`)}
      ${rec('especial', 'Idea · La posición en pesos que neutraliza el tipo de cambio real', `<p class="md-f">N* ≈ ½ × estructura = ${mu(X.N_neutro)}</p><p>Con ese saldo en pesos, lo que se pierde por los pesos cuando el dólar salta se compensa con lo que se ahorra en estructura, y al revés. Hoy DESAB tiene ${mus(X.N_hoy)}: está <b>${X.N_hoy < X.N_neutro ? 'corta' : 'larga'} en pesos</b> contra ese punto. Si el peso se aprecia en términos reales (inflación mayor que devaluación), la estructura le cuesta más en dólares y le convendría tener más pesos a tasa, no menos.</p>`)}
      </section>

      ${sec('c10-sim', '10.2 · La simulación', `Con lo que espera el REM, la mediana del EVA es ${mus(H.eva.p50)} y el 90 % de los casos cae entre ${mus(H.eva.p5)} y ${mus(H.eva.p95)}`, 'Dos juegos: «historia» remuestrea juntas la devaluación real, la tasa real y el riesgo país de EJ16 a EJ26; «REM» usa la misma dispersión centrada en lo que espera el mercado.')}
      <div class="kpis k4">${[kpi('EVA repetible de partida', mus(X.eva_rep), ejL(X.ej_base)), kpi('P(EVA < 0) · REM', pc(H.p_eva_neg, 0), 'cubierto: ' + pc(H.p_eva_neg_cubierto, 0)), kpi('P(EVA < 0) · historia', pc(S.historia.p_eva_neg, 0), 'cubierto: ' + pc(S.historia.p_eva_neg_cubierto, 0)), kpi('Desvío del EVA', mu(H.desvio, 2), 'cubierto: ' + mu(H.desvio_cubierto, 2)),
        kpi('Δ tipo de cambio real (REM)', pcs(X.dq_rem), 'tasa real ' + pcs(X.r_hoy)), kpi('Costo de cubrir los pesos', pc(-X.pesos_cubierto, 1), 'TEA ' + pc(X.tea) + ' contra futuro ' + pc(X.dev_futuro)), kpi('Caja: mediana · p5', mus(H.caja.p50) + ' · ' + mus(H.caja.p5), 'pesos + licuación, 12 meses'), kpi('Simulaciones', nf(R.n, 0), 'por juego')].join('')}</div>
      <div class="r2">${graf('md-c10-hist', 'Figura 10.1 · Distribución del EVA de los próximos 12 meses', 'cantidad de escenarios por tramo de EVA (M USD) · juego REM', 'Fuente: Monte Carlo, 10.000 escenarios.')}
      ${graf('md-c10-torn', 'Figura 10.2 · Qué mueve el EVA', 'M USD · rango del 90 % de cada canal · juego REM', 'Fuente: idem.')}</div>
      </section>

      ${sec('c10-escen', '10.3 · Escenarios', 'En cada escenario, la operación que conviene es distinta', '')}
      ${tabla(['Escenario', 'Supuesto', 'Pesos', 'Licuación', 'Costo de capital', 'EVA', 'EVA cubriendo los pesos', 'Caja 12 meses'], (R.escenarios || []).map(z => [`<b>${esc(z.escenario)}</b>`, esc(z.supuesto), mus(z.pesos), mus(z.licuacion), mus(z.costo), mus(z.eva), mus(z.eva_cubierto), mus(z.caja)]))}
      </section>

      ${sec('c10-optimo', '10.4 · Funcionamiento óptimo', 'La ingeniería financiera ajusta la posición en pesos; la operativa, los días de capital, y es la que más EVA mueve', '')}
      ${tabla(['Si se espera…', 'Ingeniería financiera', 'Ingeniería operativa'], [
        ['<b>Inflación > devaluación</b> (peso que se aprecia)', `Subir los pesos netos hacia ${mu(X.N_neutro)} colocados a tasa (caución, LECAP); financiarse en dólares a tasa 0 (Corteva); no comprar futuros`, 'Vender a plazo en pesos con recargo ≥ tasa; contener la estructura en pesos (se encarece en USD); no adelantar stock'],
        ['<b>Devaluación > inflación</b> (salto)', 'Bajar los pesos netos debajo de N*; si hay más pesos que N*, comprar dólar futuro o call por el exceso, en una sola posición', 'Facturar en USD o en granos con el futuro vendido; acortar el cobro en pesos; adelantar compras de stock en USD'],
        ['<b>Riesgo país en suba</b>', 'Cancelar deuda bancaria cara; no tomar deuda nueva salvo tasa 0', 'Endurecer crédito a clientes de peor grado'],
        ['<b>Siempre</b>', 'Medir N cada mes y compararlo con N*; cobrar el plazo al WACC con costo', `Llevar el crédito a ${nf(((P.metas || {}).dias || {}).credito, 0)} días y el stock a ${nf(((P.metas || {}).dias || {}).stock, 0)} días (palancas)`]])}
      ${P.valor ? graf('md-c10-pal', 'Figura 10.3 · Lo que vale cada palanca operativa', 'Δ EVA en M USD por año si se llega a la meta', 'Fuente: palancas del ROIC repetible (Pentágono).', 'alto') : ''}
      ${P.sensibilidad ? `<p class="md-lectura"><b>Escala.</b> Un punto de margen vale ${mu(P.sensibilidad.punto_margen)} de NOPAT; diez días menos de capital liberan ${mu(P.sensibilidad.diez_dias_K)} y suman ${mu(P.sensibilidad.diez_dias_eva)} de EVA por año; un punto de margen equivale a ${nf(P.sensibilidad.dias_equivalentes_a_un_punto, 0)} días de capital. El EVA repetible llega a cero con ${nf(P.sensibilidad.dias_equilibrio, 0)} días de capital.</p>` : ''}
      </section>

      ${sec('c10-reducida', '10.5 · Fórmula reducida', 'Para el tablero', '')}
      ${rec('especial', 'Fórmulas para el tablero', `<p class="md-f">Exposición neta al tipo de cambio real ≈ N − ½ × estructura = ${mus((X.N_hoy || 0) - (X.N_neutro || 0))}</p><p class="md-f">Sensibilidad del EVA ≈ −(N − ½ × estructura) × Δq</p><p>Negativa: DESAB gana si el peso se deprecia en términos reales y pierde si se aprecia. Se cubre ajustando N, no con futuros sobre los pesos que tiene.</p>`)}
      </section>`;
    ligarIndice(cuerpo);
    const hb = H.hist, cats = hb.bordes.slice(0, -1).map((b, i) => nf((b + hb.bordes[i + 1]) / 2, 1));
    G.barras('#md-c10-hist', { cats, series: [{ n: 'Sin cubrir', d: hb.sin, color: G.C.real }, { n: 'Cubriendo los pesos', d: hb.con, tipo: 'ant' }] }, { unidad: 'n', etiquetas: false });
    const tk = Object.entries(H.tornado);
    G.barras('#md-c10-torn', { cats: tk.map(([k]) => k), series: [{ n: 'Peor 5 %', d: tk.map(([, v]) => v.p5), color: G.C.baja, tips: tk.map(([k, v]) => G.tTip(k, [['p5', mus(v.p5)], ['media', mus(v.media)], ['p95', mus(v.p95)]])) }, { n: 'Mejor 5 %', d: tk.map(([, v]) => v.p95), color: G.C.sube }] }, { unidad: 'M', horizontal: true, etiq: 170 });
    if (P.valor) { const pv = P.valor.filter(v => v.d_eva != null).sort((a, b) => b.d_eva - a.d_eva); G.barras('#md-c10-pal', { cats: pv.map(v => v.nombre), series: [{ n: 'Δ EVA', d: pv.map(v => v.d_eva), colores: pv.map(v => v.d_eva >= 0 ? G.C.sube : G.C.baja), tips: pv.map(v => G.tTip(v.nombre, [['Hoy', v.tipo === 'margen' ? pc(v.hoy, 2) : nf(v.hoy, 0) + ' días'], ['Meta', v.tipo === 'margen' ? pc(v.meta, 2) : nf(v.meta, 0) + ' días'], ['Δ NOPAT', mus(v.d_nopat)], ['Δ capital', mus(v.d_Ke)], ['Δ EVA', mus(v.d_eva)], ['Área', v.area || '']])) }] }, { unidad: 'M', horizontal: true, etiq: 200 }); }
  }

  // ================================================================== C12 · tablero de fórmulas reducidas
  async function vTablero(app) {
    const [MAC, REM, COB, BAL, CAP, ROI, DIN, GR, OT, RI] = await Promise.all(['macro', 'remedicion', 'cobertura', 'balance', 'capital', 'roic', 'dinamica', 'granos', 'otras', 'riesgo'].map(c => datos(c).catch(() => ({}))));
    const { cuerpo } = marcoCap(app, 'manual-tablero');
    const ult = L => (L || [])[(L || []).length - 1] || {};
    const H = COB.hoy || {}, mUlt = [...(MAC.meses || [])].reverse().find(m => m.tasa_pesos_tea != null) || {}, embU = [...(MAC.meses || [])].reverse().find(m => m.embi_pb != null) || {}, tbU = [...(MAC.meses || [])].reverse().find(m => m.tb3 != null) || {};
    const r = ult(ROI.ejercicios), d = ult(DIN.ejercicios), c = ult(CAP.ejercicios), rm = (REM.ejercicios || []).find(x => x.ej === r.ej) || {}, X = RI.exposiciones || {}, tr = ((GR.medicion || {}).total || {}).tramo || {};
    const o = rm.oficial || {};
    const carry = H.tasa_pesos_tea != null && H.rem_dev != null ? (1 + H.tasa_pesos_tea) / (1 + H.rem_dev) - 1 : null;
    const pagaTasa = mUlt.tasa_pesos_tea != null ? (1 + mUlt.tasa_pesos_tea) / (1 + (tbU.tb3 || 0) + (embU.embi_pb || 0) / 1e4) - 1 : null;
    const urea = ((OT.grupos || {})['Insumos'] || []).find(i => i.id === 'urea_maiz') || {};
    const sem = (bien, mal) => bien ? 'ok' : mal ? 'no' : 'av';
    const T = [
      { cap: 'manual-macro', n: 1, t: 'Rendimiento en dólares de tener pesos', f: '(1 + TEA) ÷ (1 + E[d]) − 1 ≈ r<sub>real</sub> + π<sub>US</sub> − Δq', v: pcs(carry), s: `TEA ${pc(H.tasa_pesos_tea)} contra devaluación REM ${pc(H.rem_dev)}`, e: sem(carry > 0.02, carry < 0) },
      { cap: 'manual-macro', n: 1, t: 'Devaluación que paga la tasa contra la que espera el REM', f: '(1 + TEA) ÷ (1 + rf + EMBI) − 1  vs  REM', v: pc(pagaTasa) + ' vs ' + pc(H.rem_dev), s: 'si la del REM es mayor, los pesos pierden', e: sem(pagaTasa > H.rem_dev, pagaTasa < H.rem_dev - 0.03) },
      { cap: 'manual-cobertura', n: 4, t: '¿Conviene cubrirse con dólar futuro?', f: 'E[d] (REM) > F ÷ S − 1', v: pc(H.rem_dev) + ' vs ' + pc(H.dev_implicita_futuro), s: H.lectura || '', e: sem(H.dev_implicita_futuro > H.rem_dev, H.dev_implicita_futuro < H.rem_dev - 0.02) },
      { cap: 'manual-riesgo', n: 10, t: 'Exposición neta al tipo de cambio real', f: 'N − ½ × estructura', v: mus((X.N_hoy || 0) - (X.N_neutro || 0)), s: `N ${mus(X.N_hoy)} contra N* ${mu(X.N_neutro)}`, e: sem(Math.abs((X.N_hoy || 0) - (X.N_neutro || 0)) < 3, Math.abs((X.N_hoy || 0) - (X.N_neutro || 0)) > 8) },
      { cap: 'manual-remedicion', n: 3, t: 'Efecto real de la macro sobre el capital de trabajo', f: 'remedición + tenencia + intereses en pesos', v: mus((o.remedicion || 0) + (o.tenencia || 0) + (o.intereses || 0)), s: `${ejL(r.ej)} · RECPAM metido: ${mus(rm.recpan_en_remedicion)}`, e: sem(((o.remedicion || 0) + (o.tenencia || 0) + (o.intereses || 0)) >= 0, ((o.remedicion || 0) + (o.tenencia || 0) + (o.intereses || 0)) < -1) },
      { cap: 'manual-capital', n: 6, t: 'Capital en días y costo de un día', f: 'K en días = cobro + stock + BU ; día = ventas ÷ 365 × WACC', v: nf((c.dias || {}).cobro + (c.dias || {}).stock + (c.dias || {}).bu, 0) + ' días', s: `un día de capital: ${mu((c.ventas || 0) / 365)} · su costo ${mu((c.ventas || 0) / 365 * (c.wacc || 0), 3)}/año`, e: sem(false, ((c.dias || {}).cobro || 0) > 90) },
      { cap: 'manual-roic', n: 7, t: 'Margen contra margen mínimo', f: 'margen mínimo = WACC ÷ rotación', v: pc(r.margen, 2) + ' vs ' + pc((r.wacc || 0) / (r.rotacion || 1), 2), s: `ROIC ${pc(r.roic)} · WACC ${pc(r.wacc)} · ${ejL(r.ej)}`, e: sem(r.margen > r.wacc / r.rotacion, r.margen < r.wacc / r.rotacion) },
      { cap: 'manual-dinamica', n: 8, t: 'Crecer, arreglar o achicar', f: 'signo de RONIC₃ − WACC · momentum de calidad · EVA margin', v: [pp((d.ronic3 || 0) - (d.wacc || 0)), mus(d.dEVA_calidad), pc(d.eva_margen, 2)].join(' · '), s: `regla de dividendos: ${esc(d.dividendos || '–')}`, e: sem(d.ronic3 > d.wacc && d.dEVA_calidad > 0, d.ronic3 < d.wacc && d.dEVA_calidad < 0) },
      { cap: 'manual-granos', n: 5, t: 'Recargo del plazo cobrado', f: 'recargo cobrado ÷ recargo debido ≥ 100 %', v: pc(tr.recargo_debido ? tr.recargo_cobrado / tr.recargo_debido : null, 0), s: `canje abierto ${mu(((GR.medicion || {}).canje_abierto || {}).exposicion / 1e6 || 0)}`, e: sem(tr.recargo_cobrado >= tr.recargo_debido, tr.recargo_cobrado < 0.9 * tr.recargo_debido) },
      { cap: 'manual-otras', n: 11, t: 'Poder de compra del productor', f: 'kg de maíz para pagar 1 kg de urea', v: urea.ultimo == null ? '–' : nf(urea.ultimo, 2), s: urea.var_anio == null ? '' : 'variación 12 m ' + pcs(urea.var_anio), e: sem(urea.ultimo < 2, urea.ultimo > 2.5) },
      { cap: 'manual-riesgo', n: 10, t: 'P(EVA < 0) con y sin cobertura de pesos', f: 'Modelo de tres canales para decidir la cobertura (la cifra oficial es la del Pentágono)', v: pc(((RI.sim || {}).rem || {}).p_eva_neg, 0), s: `mediana ${mus((((RI.sim || {}).rem || {}).eva || {}).p50)}`, e: sem((((RI.sim || {}).rem || {}).p_eva_neg || 1) < 0.3, (((RI.sim || {}).rem || {}).p_eva_neg || 0) > 0.6) },
      { cap: 'manual-balance', n: 2, t: 'Pesos y dólares netos', f: 'N = activos monetarios en pesos − pasivos en pesos', v: mus(X.N_hoy), s: `dólares netos ${mus(ult(BAL.posicion_mensual).n_dolares)} · ${mes(ult(BAL.posicion_mensual).ym)}`, e: 'av' }];
    cuerpo.innerHTML = `
      <div class="sobre">Manual de la Dirección · Capítulo 12 · Parte V · El tablero</div>
      <h1 class="tit">Doce números con su fórmula alcanzan para que la Dirección sepa cada mes qué le hace la macro y qué decidir</h1>
      <p class="bajada">Cada tarjeta es la fórmula reducida de un capítulo, con el último dato y un semáforo. Tocá una para ir al capítulo que la explica.</p>
      <div class="md-tablero">${T.map(x => `<a class="md-tarj ${x.e}" href="#/${x.cap}"><div class="md-tarj-n">Cap. ${x.n}</div><div class="md-tarj-t">${x.t}</div><div class="md-tarj-v">${x.v}</div><div class="md-tarj-f">${x.f}</div><div class="md-tarj-s">${x.s}</div></a>`).join('')}</div>
      ${rec('cfo', 'Cómo usarlo cada mes', `<ol><li>Al cierre del mes, recalcular el manual (los datos salen de Clarion, el BCRA, A3 y FRED).</li><li>Mirar primero las tarjetas en rojo y abrir su capítulo.</li><li>Decidir: posición en pesos (cap. 2 y 10), cobertura (cap. 4), recargo y canje (cap. 5), días de capital (cap. 6 y 10), crecer o desendeudar (cap. 8).</li><li>Dejar la decisión registrada y compararla al mes siguiente con lo que pasó (cap. 9).</li></ol>`)}`;
  }

  // ------------------------------------------------------------------ entrada
  async function vista(app, ctx, id) {
    CTX = ctx;
    try {
      if (id === 'manual') return vPortada(app);
      if (id === 'manual-macro') return await vMacro(app);
      if (id === 'manual-remedicion') return await vRemedicion(app);
      if (id === 'manual-cobertura') return await vCobertura(app);
      if (id === 'manual-balance') return await vBalance(app);
      if (id === 'manual-capital') return await vCapital(app);
      if (id === 'manual-roic') return await vRoic(app);
      if (id === 'manual-granos') return await vGranos(app);
      if (id === 'manual-historia') return await vHistoria(app);
      if (id === 'manual-riesgo') return await vRiesgo(app);
      if (id === 'manual-tablero') return await vTablero(app);
      if (id === 'manual-otras') return await vOtras(app);
      if (id === 'manual-dinamica') return await vDinamica(app);
      const { cuerpo, cap } = marcoCap(app, id);
      cuerpo.innerHTML = `<div class="sobre">Manual de la Dirección · Capítulo ${cap ? cap.n : ''}</div><h1 class="tit">${cap ? cap.t : ''}</h1><p class="bajada">Este capítulo llega en la próxima entrega.</p>`;
    } catch (e) {
      app.innerHTML = `<div class="aviso">No se pudo armar el capítulo: ${esc(e.message || e)}. ${/generó/.test(e.message || '') ? '<button class="btn" id="md-rec">Recalcular el manual</button>' : ''}</div>`;
      const b = document.getElementById('md-rec'); if (b) recalc(b, ['macro', 'remedicion', 'cobertura', 'balance', 'capital', 'roic', 'dinamica', 'granos', 'otras', 'riesgo']);
    }
  }
  return { vista, CAPS };
})();
