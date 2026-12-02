/* Cómo se forma el valor en DESAB: flujograma ROE contra Ke (pedido de JPR del 01/12/2026).
   Datos: GET /api/pentagono/formacion-valor?periodo= (pentagono/formacion_valor.py). Cuadros y flechas en SVG:
   línea llena = suma o producto directo; línea de punto = relación que no es una suma (apalancamiento sobre el Ke,
   fuentes sin costo, lo no controlable y los controles). Cada cuadro: valor, operación al pasar el mouse, fuente y drill.
   Registro: window.RUTAS_EXTRA y window.MENU_EXTRA (1 · Qué pasó › Rentabilidad y valor, al lado del capital empleado). */
(function () {
  const nf = d => new Intl.NumberFormat('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const N1 = nf(1), N2 = nf(2), N0 = nf(0), N3 = nf(3);
  const ok = v => v != null && isFinite(v);
  const P = (v, d = 2) => ok(v) ? (v < 0 ? '−' : '') + (d === 0 ? N0 : d === 1 ? N1 : N2).format(Math.abs(v * 100)) + ' %' : '–';
  const PP = (v, d = 1) => ok(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + (d === 2 ? N2 : N1).format(Math.abs(v * 100)) + ' pp' : '–';
  const M = (v, d = 2) => ok(v) ? (v < 0 ? '−' : '') + (d === 3 ? N3 : d === 1 ? N1 : N2).format(Math.abs(v)) + ' M' : '–';
  const MS = (v, d = 2) => ok(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + (d === 3 ? N3 : N2).format(Math.abs(v)) + ' M' : '–';
  const X = v => ok(v) ? N2.format(v) : '–';
  const E = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const CLAVE = 'fv-periodo';
  let SEL = null;
  try { SEL = localStorage.getItem(CLAVE); } catch (e) { /* sin almacenamiento */ }

  // ---------------------------------------------------------------- geometría del lienzo (unidades del viewBox)
  const W = 1500, H = 1500;
  const C = { c1: [0, 232], c2: [300, 200], c3: [560, 190], c4: [815, 298], c5: [1162, 160], c6: [1348, 152] };
  const KY = 1090, KS = 56;   // franja del Ke: primera fila y paso

  async function vista(app, ctx) {
    const { api, encab, kpi } = ctx;
    const url = '/api/pentagono/formacion-valor' + (SEL ? '?periodo=' + encodeURIComponent(SEL) : '');
    const d = await api(url);
    SEL = d.periodo.id;
    try { localStorage.setItem(CLAVE, SEL); } catch (e) { /* nada */ }
    const r = d.r, per = d.periodo, A = d.anterior, ent = d.entradas;
    const tipo = per.tipo, lista = d.periodos.filter(p => p.tipo === tipo), i = lista.findIndex(p => p.id === per.id);
    const crea = r.eva >= 0;
    const tit = r.roe != null
      ? `El dueño gana ${P(r.roe, 1)} y exige ${P(r.ke, 1)}: la operación ${crea ? 'crea' : 'destruye'} ${M(Math.abs(r.eva))} de valor`
      : `Con patrimonio operativo negativo no hay ROE: el valor se lee en dólares (EVA ${M(r.eva)})`;
    const baj = `${E(per.titulo)}. El ROE económico (${P(r.roe, 1)}; repetible ${P(r.roe_rep, 1)}) sale del rendimiento del activo operativo (${P(r.roa)}) más el spread de cada fuente que lo financia. Se compara con el Ke (${P(r.ke)}), que suma la tasa libre de riesgo, el riesgo país, la prima del negocio, la del endeudamiento y las de tamaño e iliquidez. La diferencia por el patrimonio operativo (${M(r.pnop)}) es el EVA.`;
    const nOk = d.controles.filter(c => c.ok).length;
    app.innerHTML = `${encab('1 · Qué pasó › Rentabilidad y valor', E(tit), baj)}
      <div class="ctrl" id="fv-ctrl">
        <span class="seg" id="fv-tipo"><button data-v="ej" class="${tipo === 'ej' ? 'act' : ''}">Ejercicios</button><button data-v="12m" class="${tipo === '12m' ? 'act' : ''}">12 meses móviles</button></span>
        <span class="seg"><button id="fv-ant" ${i <= 0 ? 'disabled' : ''} title="período anterior">◀</button><button id="fv-sig" ${i >= lista.length - 1 ? 'disabled' : ''} title="período siguiente">▶</button></span>
        <select id="fv-sel" style="font:inherit;padding:4px 8px;border:1px solid var(--tinta);background:var(--papel);color:var(--tinta)">${lista.map(p => `<option value="${p.id}" ${p.id === per.id ? 'selected' : ''}>${E(p.titulo)}</option>`).join('')}</select>
        <span class="nota">${A ? 'Las flechitas ▲▼ comparan con ' + E(A.titulo) + '.' : ''} Línea llena: suma o producto directo. Línea de punto: relación que no es una suma (apalancamiento sobre el Ke, fuentes sin costo, lo que no depende de DESAB, controles).</span>
      </div>
      <div class="kpis">
        ${kpi('ROE económico', P(r.roe, 1), 'repetible ' + P(r.roe_rep, 1), r.roe != null && r.roe >= r.ke ? 'ok' : 'no')}
        ${kpi('Ke · vara del dueño', P(r.ke, 1), r.tope ? 'D/PN ' + X(r.de_raw) + ' con tope en 3 · sin tope ' + P(r.ke_sin_tope, 1) : 'D/PN ' + X(r.de_raw))}
        ${kpi('Brecha del dueño', PP(r.brecha), 'repetible ' + PP(r.brecha_rep), r.brecha != null && r.brecha >= 0 ? 'ok' : 'no')}
        ${kpi('EVA', MS(r.eva), 'repetible ' + MS(r.eva_rep) + ' · M USD del período', crea ? 'ok' : 'no')}
        ${kpi('ROA operativo', P(r.roa), 'contra WACC bruto ' + P(r.wacc_b))}
        ${kpi('Controles', nOk + ' de ' + d.controles.length, nOk === d.controles.length ? 'todos cierran' : 'hay diferencias', nOk === d.controles.length ? 'ok' : 'no')}
      </div>
      <div class="regla-roja"></div>
      <div class="sobre">El flujograma</div>
      <h2 class="tit2" style="margin-top:0">De cada causa del margen y cada día de capital hasta el EVA</h2>
      <p class="nota" style="max-width:1100px"><b>${E(d.formula.roe)}</b> · <b>${E(d.formula.ke)}</b> · <b>${E(d.formula.eva)}</b>. Pasá el mouse por un cuadro para ver la cuenta y la fuente; tocalo para abrir la pantalla que lo explica.</p>
      <div style="overflow-x:auto;-webkit-overflow-scrolling:touch;border-top:1px solid var(--regla);border-bottom:1px solid var(--regla);margin:10px 0 6px">
        <svg id="fv-svg" viewBox="0 0 ${W} ${H}" style="width:100%;min-width:1080px;display:block;font-family:var(--sans)" role="img" aria-label="Flujograma de la formación del valor"></svg>
      </div>
      <p class="nota">Fuente: ${E(d.fuente.capital)}. Resultado: ${E(d.fuente.resultado)}. Mercado: ${E(d.fuente.mercado)}. M USD; tasas anuales.</p>
      <div class="regla-roja"></div><div class="sobre">Palancas</div>
      <h2 class="tit2" style="margin-top:0">Qué mueve el ROE, la vara y el EVA, recalculando todo el árbol</h2>
      <div id="fv-pal"></div>
      <div class="regla-roja"></div><div class="sobre">Serie</div>
      <h2 class="tit2" style="margin-top:0">${tipo === 'ej' ? 'ROE contra Ke por ejercicio' : 'ROE contra Ke en 12 meses móviles'}</h2>
      <div class="graf"><div class="t">ROE económico, ROE repetible y Ke</div><div class="sub">% anual · ${tipo === 'ej' ? 'EJ13 a EJ26' : '12 meses móviles por mes'} · tocá un punto para abrir ese período</div><div id="fv-serie" style="height:320px"></div>
        <p class="nota">Sin dato cuando el patrimonio operativo es negativo (EJ13–EJ15 y EJ17): los proveedores financiaban más que el activo operativo y el ROE no tiene sentido. Fuente: el mismo cálculo de esta pantalla para cada período.</p></div>
      <div class="regla-roja"></div><div class="sobre">Integridad</div>
      <h2 class="tit2" style="margin-top:0">${nOk === d.controles.length ? 'Los ' + nOk + ' controles cierran: las tres miradas del EVA dan el mismo número' : 'Hay controles que no cierran'}</h2>
      <div id="fv-ctl"></div>
      <div id="fv-conc"></div>
      <div id="fv-tip" style="position:fixed;z-index:60;pointer-events:none;display:none;max-width:360px;background:var(--papel);color:var(--tinta);border-top:2px solid var(--tinta);border-bottom:1px solid var(--regla);padding:8px 10px;font:12.5px/1.45 var(--sans);box-shadow:0 2px 8px rgba(0,0,0,.08)"></div>`;

    const ir = id => { SEL = id; vista(app, ctx); };
    app.querySelectorAll('#fv-tipo button').forEach(b => b.onclick = () => {
      const t = b.dataset.v; if (t === tipo) return;
      const L = d.periodos.filter(p => p.tipo === t);
      const cand = t === 'ej' ? L.find(p => p.ym === per.ym) || L[L.length - 1] : L.find(p => p.ym === per.ym) || L[L.length - 1];
      ir(cand.id);
    });
    app.querySelector('#fv-sel').onchange = ev => ir(ev.target.value);
    app.querySelector('#fv-ant').onclick = () => i > 0 && ir(lista[i - 1].id);
    app.querySelector('#fv-sig').onclick = () => i < lista.length - 1 && ir(lista[i + 1].id);

    dibujar(app.querySelector('#fv-svg'), d, app.querySelector('#fv-tip'));
    palancas(app.querySelector('#fv-pal'), d);
    controles(app.querySelector('#fv-ctl'), d);
    conciliacion(app.querySelector('#fv-conc'), d);
    serie(app.querySelector('#fv-serie'), d, ir);
  }

  // ---------------------------------------------------------------- el flujograma
  function dibujar(svg, d, tip) {
    const r = d.r, e = d.entradas, A = d.anterior, T = e.T, pf = d.parametros_fuente || {};
    const out = [];
    const nodos = {};
    const V = 'var(--tinta)', G2 = 'var(--gris)', RG = 'var(--regla)', SU = 'var(--sube)', BA = 'var(--baja)', AZ = 'var(--c1)';
    const col = v => !ok(v) ? G2 : v > 1e-9 ? SU : v < -1e-9 ? BA : G2;
    // flecha de variación contra el período anterior; «bueno» dice si subir es bueno (+1) o malo (−1)
    const delta = (v, a, bueno, fmt) => {
      if (!ok(v) || !ok(a)) return '';
      const dv = v - a; if (Math.abs(dv) < 5e-5) return '';
      const c = dv * bueno > 0 ? SU : BA;
      return `<tspan fill="${c}">${dv > 0 ? '▲' : '▼'} ${fmt(dv)}</tspan>`;
    };
    // cuadro: x,y,w,h; tit; val (texto con tspan); der (texto a la derecha); sub (tercera línea); opciones
    const caja = (id, x, y, w, h, o) => {
      nodos[id] = { x, y, w, h };
      const dash = o.punto ? ' stroke-dasharray="4 3"' : '';
      const sw = o.fuerte ? 1.6 : 1;
      const sc = o.fuerte ? V : o.punto ? G2 : RG;
      const tope = o.marca ? `<rect x="${x}" y="${y - 1}" width="${w}" height="3" fill="${o.marca}"/>` : '';
      let t = `<g class="fv-n" data-id="${id}" style="cursor:${o.drill ? 'pointer' : 'default'}">`
        + `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="var(--papel)" stroke="${sc}" stroke-width="${sw}"${dash}/>` + tope
        + `<text x="${x + 9}" y="${y + 15}" font-size="11" fill="${G2}" letter-spacing=".02em">${E(o.tit)}</text>`
        + `<text x="${x + 9}" y="${y + (o.grande ? 42 : 34)}" font-size="${o.grande ? 22 : 15}" font-weight="700" fill="${o.cval || V}" style="font-variant-numeric:tabular-nums">${o.val}</text>`;
      if (o.der) t += `<text x="${x + w - 8}" y="${y + (o.grande ? 42 : 34)}" font-size="11.5" text-anchor="end" fill="${o.cder || G2}" style="font-variant-numeric:tabular-nums">${o.der}</text>`;
      (o.lineas || []).forEach((l, k) => { t += `<text x="${x + 9}" y="${y + (o.grande ? 62 : 52) + k * 15}" font-size="10.5" fill="${G2}" style="font-variant-numeric:tabular-nums">${l}</text>`; });
      t += '</g>';
      out.push(t);
      INFO[id] = { tit: o.tip_tit || o.tit, op: o.op, fuente: o.fuente, drill: o.drill };
    };
    const INFO = {};
    // conector: sale del borde derecho del origen, corre horizontal y entra por el borde izquierdo del destino
    const flecha = (a, b, o = {}) => {
      const A0 = nodos[a], B0 = nodos[b]; if (!A0 || !B0) return;
      const x1 = A0.x + A0.w, y1 = A0.y + (o.ya != null ? o.ya : A0.h / 2), x2 = B0.x - 2, y2 = B0.y + (o.yb != null ? o.yb : B0.h / 2);
      const xm = Math.max(x1 + 12, x2 - (o.curva || 46));
      const p = `M${x1},${y1} H${xm} C${xm + (x2 - xm) * 0.55},${y1} ${xm + (x2 - xm) * 0.45},${y2} ${x2},${y2}`;
      out.push(`<path d="${p}" fill="none" stroke="${o.color || G2}" stroke-width="${o.ancho || 1}" ${o.punto ? 'stroke-dasharray="4 3"' : ''} marker-end="url(#fv-pta${o.punto ? 'p' : ''})"/>`);
      if (o.rot) out.push(`<text x="${(xm + x2) / 2}" y="${(y1 + y2) / 2 - 5}" font-size="10.5" text-anchor="middle" fill="${G2}" font-style="italic">${E(o.rot)}</text>`);
    };
    const rotulo = (x, y, t, s) => out.push(`<text x="${x}" y="${y}" font-size="11.5" font-weight="700" fill="${V}" letter-spacing=".08em">${E(t.toUpperCase())}</text>` + (s ? `<text x="${x}" y="${y + 15}" font-size="11" fill="${G2}" font-style="italic">${E(s)}</text>` : ''));

    // ---- franja 1: causas del margen
    const [x1, w1] = C.c1, [x2, w2] = C.c2, [x3, w3] = C.c3, [x4, w4] = C.c4, [x5, w5] = C.c5, [x6, w6] = C.c6;
    rotulo(x1, 18, 'De qué gana', 'causas del resultado, después de impuestos');
    const cRep = r.causas.filter(c => c.grupo === 'rep'), cNo = r.causas.filter(c => c.grupo === 'norep');
    const fc = d.fuente.resultado;
    cRep.forEach((c, k) => caja(c.id, x1, 40 + k * 52, w1, 46, {
      tit: c.nombre.replace(' (TC real de EJ26)', ''), val: PP(c.margen, 2).replace(' pp', ' % venta'), cval: col(c.margen),
      der: c.roe != null ? 'ROE ' + PP(c.roe) : M(c.nopat), cder: col(c.roe),
      op: `${M(c.pre, 3)} antes de impuestos × (1 − ${P(T, 0)}) = ${M(c.nopat, 3)} de NOPAT. ÷ venta ${M(r.ventas, 1)} = ${PP(c.margen, 2)} de margen; ÷ usos brutos ${M(r.Kb)} = ${PP(c.roa, 2)} de ROA; ÷ PN operativo ${M(r.pnop)} = ${PP(c.roe, 2)} de ROE.`,
      fuente: fc, drill: '#/porque-roic' }));
    out.push(`<rect x="${x1 - 6}" y="308" width="${w1 + 12}" height="${5 * 52 + 34}" fill="none" stroke="${G2}" stroke-dasharray="2 4"/>`);
    out.push(`<text x="${x1}" y="326" font-size="11" fill="${G2}" font-style="italic">No repetible: la macro, no depende de DESAB</text>`);
    cNo.forEach((c, k) => caja(c.id, x1, 336 + k * 52, w1, 46, {
      tit: c.nombre, val: PP(c.margen, 2).replace(' pp', ' % venta'), cval: col(c.margen), punto: true,
      der: c.roe != null ? 'ROE ' + PP(c.roe) : M(c.nopat), cder: col(c.roe),
      op: `${M(c.pre, 3)} antes de impuestos × (1 − ${P(T, 0)}) = ${M(c.nopat, 3)}. ÷ venta ${M(r.ventas, 1)} = ${PP(c.margen, 2)}; ÷ PN operativo ${M(r.pnop)} = ${PP(c.roe, 2)} de ROE. Renta de la macro: no se repite.`,
      fuente: fc, drill: '#/porque-roic' }));
    caja('margen', x2, 250, w2, 112, {
      tit: 'Margen NOPAT', val: P(r.margen), grande: true, fuerte: true, marca: AZ,
      der: delta(r.margen, A && A.margen, 1, v => PP(v, 2)),
      lineas: ['repetible ' + P(r.margen_rep), 'NOPAT ' + M(r.nopat) + ' ÷ venta ' + M(r.ventas, 1)],
      op: `NOPAT ${M(r.nopat, 3)} (repetible ${M(r.nopat_rep, 3)} + no repetible ${M(r.norep, 3)}) ÷ venta de 12 meses ${M(r.ventas, 1)} = ${P(r.margen)}.`,
      fuente: fc, drill: '#/roic' });
    r.causas.forEach(c => flecha(c.id, 'margen', { punto: c.grupo === 'norep', curva: 50 }));

    // ---- franja 2: días de capital
    rotulo(x1, 630, 'Cuánto capital usa', 'días de venta de cada uso, promedio de 12 meses');
    r.dias.forEach((u, k) => caja('d_' + u.id, x1, 650 + k * 52, w1, 46, {
      tit: u.nombre, val: N0.format(u.dias) + ' días', der: M(u.monto), cder: G2,
      op: `${M(u.monto, 3)} promedio de 12 meses ÷ venta ${M(r.ventas, 1)} × 365 = ${N1.format(u.dias)} días de venta.`,
      fuente: d.fuente.capital, drill: '#/capital-empleado' }));
    caja('rot', x2, 770, w2, 112, {
      tit: 'Rotación del activo bruto', val: X(r.rotacion) + ' veces', grande: true, fuerte: true, marca: AZ,
      der: delta(r.rotacion, A && A.rotacion, 1, v => (v > 0 ? '+' : '−') + N2.format(Math.abs(v))),
      lineas: ['usos brutos ' + M(r.Kb), N0.format(r.dias_total) + ' días de venta'],
      op: `Venta ${M(r.ventas, 1)} ÷ usos brutos ${M(r.Kb)} = ${X(r.rotacion)} veces = 365 ÷ ${N1.format(r.dias_total)} días.`,
      fuente: d.fuente.capital, drill: '#/capital-empleado' });
    r.dias.forEach(u => flecha('d_' + u.id, 'rot', { curva: 50 }));

    // ---- ROA
    caja('roa', x3, 512, w3, 112, {
      tit: 'ROA operativo', val: P(r.roa), grande: true, fuerte: true, marca: AZ,
      der: delta(r.roa, A && A.roa, 1, v => PP(v, 2)), lineas: ['repetible ' + P(r.roa_rep), 'margen × rotación'],
      op: `Margen ${P(r.margen)} × rotación ${X(r.rotacion)} = ${P(r.roa)} = NOPAT ${M(r.nopat, 3)} ÷ usos brutos ${M(r.Kb, 3)}. Lo que rinde el activo operativo entero, antes de restar ninguna fuente.`,
      fuente: d.fuente.resultado + '; ' + d.fuente.capital, drill: '#/roic' });
    flecha('margen', 'roa', { rot: '×', ancho: 1.4, color: V });
    flecha('rot', 'roa', { rot: '×', ancho: 1.4, color: V });

    // ---- fuentes
    rotulo(x4, 180, 'Quién lo financia', 'monto · participación · costo neto · aporte al ROE');
    const fa = A ? A.fuentes : {};
    r.fuentes.forEach((f, k) => {
      const y = 200 + k * 80, sinCosto = ['ps', 't0', 'dg'].includes(f.id);
      if (f.id === 'pn') {
        caja('f_pn', x4, y, w4, 70, { tit: 'Patrimonio operativo', val: M(f.monto), der: 'base: ROA ' + P(r.roa), cder: V, fuerte: true,
          lineas: [P(f.w, 1) + ' de los usos · PN ' + M(e.pn) + ' − no operativos ' + M(e.af)],
          op: `Patrimonio neto ${M(e.pn, 3)} − activos no operativos ${M(e.af, 3)} (${Object.entries(e.no_op || {}).map(([k, v]) => k.replace(/ \(.*\)/, '') + ' ' + M(v)).join(', ')}) = ${M(f.monto, 3)}. Participación ${P(f.w, 1)} de los usos brutos. Recibe el ROA de su parte y se queda con el spread de las demás.`,
          fuente: d.fuente.capital, drill: '#/capital-empleado' });
      } else {
        caja('f_' + f.id, x4, y, w4, 70, {
          tit: f.nombre, val: M(f.monto) + ' · ' + P(f.w, 1), punto: sinCosto, der: f.aporte != null ? 'ROE ' + PP(f.aporte, 2) : '–', cder: col(f.aporte),
          lineas: [`k ${P(f.k)} → neto ${P(f.kn)} · spread ${PP(f.spread, 2)} · D/PN ${X(f.dpn)}`],
          op: `(ROA ${P(r.roa)} − costo neto ${P(f.kn)}) × ${M(f.monto, 3)} ÷ PN op ${M(r.pnop, 3)} = ${PP(f.spread, 2)} × ${X(f.dpn)} = ${PP(f.aporte, 2)} de ROE (repetible ${PP(f.aporte_rep, 2)}).` +
            (f.id === 'bc' ? ` Costo = interés de toda la cartera (${P(e.kd_tot)} sobre ${M(e.bc + e.t0)}) ÷ la parte con costo ${M(e.bc)} = ${P(f.k)}.` : '') +
            (sinCosto ? ' Sin costo: aporta el ROA entero, multiplicado por su peso sobre el patrimonio.' : '') +
            (fa && ok(fa[f.id]) ? ` Período anterior: ${PP(fa[f.id], 2)}.` : ''),
          fuente: f.id === 'bc' ? d.fuente.kd : f.id === 'pc' ? d.fuente.ip : d.fuente.capital,
          drill: f.id === 'ps' || f.id === 't0' ? '#/financiamiento-cero' : f.id === 'pc' ? '#/pagos-proveedores' : '#/capital-empleado' });
      }
      flecha('roa', 'f_' + f.id, { curva: 40 });
    });

    // ---- ROE
    const macro = ok(r.roe) && ok(r.roe_rep) ? r.roe - r.roe_rep : null;
    caja('roe', x5, 370, w5, 150, {
      tit: 'ROE económico', val: P(r.roe), grande: true, fuerte: true, marca: AZ,
      lineas: ['repetible ' + P(r.roe_rep), 'macro ' + PP(macro), A ? 'antes ' + P(A.roe) : '', r.roe == null ? 'PN operativo ≤ 0' : ''].filter(Boolean),
      op: r.roe != null ? `ROA ${P(r.roa)} + Σ aportes de las fuentes (${r.fuentes.filter(f => f.id !== 'pn').map(f => PP(f.aporte, 2)).join(' ')}) = ${P(r.roe)}. Control: (NOPAT ${M(r.nopat, 3)} − intereses netos ${M(r.int_net, 3)}) ÷ PN op ${M(r.pnop, 3)} = ${P(r.roe)}.` : 'El patrimonio operativo es negativo: los proveedores financian más que todo el activo operativo. El ROE no tiene sentido; se lee el EVA en dólares.',
      fuente: 'cálculo de esta pantalla', drill: '#/capital-empleado' });
    r.fuentes.forEach(f => flecha('f_' + f.id, 'roe', { punto: ['ps', 't0', 'dg'].includes(f.id), curva: 40, color: f.id === 'pn' ? V : G2 }));

    // ---- D/PN para el Ke (debajo de las fuentes)
    caja('dpn', x4, 860, w4, 84, {
      tit: 'Apalancamiento que ve el Ke', val: 'D/PN ' + X(r.de_raw) + (r.tope ? ' → 3,00' : ''), punto: true,
      lineas: [`bancos ${M(e.bc)} + proveedores con costo ${M(e.pc)}`, r.tope ? 'con tope en 3 (regla del modelo)' : 'debajo del tope de 3'],
      op: `(bancos con costo ${M(e.bc, 3)} + proveedores con costo ${M(e.pc, 3)}) ÷ PN operativo ${M(r.pnop, 3)} = ${X(r.de_raw)}${r.tope ? '; el modelo lo topa en 3 (sin tope, Ke ' + P(r.ke_sin_tope) + ')' : ''}. Las fuentes sin costo no apalancan el Ke: son pasivos operativos y su efecto ya está en el ROA.`,
      fuente: 'parametros_capital.py (sin tope de D/PN desde el 01/12/2026) y capital empleado', drill: '#/costo-capital' });
    { // una sola barra de punto a la derecha: patrimonio, bancos y proveedores con costo forman el D/PN que ve el Ke
      const xx = x4 + w4 + 14, b = nodos.dpn, ys = ['f_pn', 'f_bc', 'f_pc'].map(id => nodos[id].y + nodos[id].h - 14);
      ys.forEach(y => out.push(`<path d="M${x4 + w4},${y} H${xx}" stroke="${AZ}" stroke-dasharray="3 3" fill="none"/>`));
      out.push(`<path d="M${xx},${ys[0]} V${b.y + b.h / 2} H${b.x + b.w + 3}" fill="none" stroke="${AZ}" stroke-dasharray="3 3" marker-end="url(#fv-ptaa)"/>`);
    }

    // ---- franja del Ke
    rotulo(x1, KY - 30, 'Lo que exige el dueño', 'Ke = cada componente sumado; ▲ sube la vara, ▼ la baja');
    const KA = A ? A.ke_comp : {};
    const cK = Object.fromEntries(r.ke_comp.map(c => [c.id, c]));
    const ent = (id, fila, tit, val, op, fu, punto, ante) => caja(id, x1, KY + fila * KS, w1, 46, { tit, val, punto, der: ante || '', op, fuente: fu, drill: '#/costo-capital' });
    ent('k_erp', 0, 'Prima de mercado (ERP)', P(e.erp), `Prima de riesgo implícita de EE. UU. del período: ${P(e.erp)}. Multiplica a todas las betas.`, d.fuente.mercado + '. Hoy: ' + (pf.erp || ''), true);
    ent('k_bp', 1, 'βpaís (Argentina contra S&P 500)', N3.format(e.bp), `Pendiente de los retornos mensuales en USD de ARGT contra el S&P 500: ${N3.format(e.bp)}. Lleva la beta de comparables globales al mercado argentino.`, pf.beta_pais || '', true);
    ent('k_r2', 2, '(1 − R²) saca el riesgo país', N3.format(1 - e.r2), `1 − R² ${N3.format(e.r2)} = ${N3.format(1 - e.r2)}: la parte de la volatilidad argentina que el EMBI no explica. Evita contar dos veces el riesgo país.`, pf.r2 || '', true);
    ent('k_bu', 3, 'βu del negocio (comparables)', N3.format(e.bu), `Beta sin deuda, mediana de comparables cotizantes: ${N3.format(e.bu)}.`, pf.beta_u || '', false);
    ent('k_rf', 4, 'Tasa libre de riesgo (Rf)', P(e.rf), cK.rf.op, d.fuente.mercado, true, delta(cK.rf.valor, KA.rf, -1, v => PP(v, 2)));
    ent('k_embi', 5, 'Riesgo país (EMBI)', P(e.embi), cK.embi.op + '. No depende de DESAB.', d.fuente.mercado, true, delta(cK.embi.valor, KA.embi, -1, v => PP(v, 2)));
    ent('k_t', 6, 'Impuesto (1 − T): escudo', P(1 - T, 0), `Ganancias ${P(T, 0)}: la deuda apalanca la beta por (1 − T) = ${P(1 - T, 0)} (Hamada). El escudo baja la prima financiera.`, 'impuesto a las ganancias', false);
    caja('k_neg', x2, KY, w2, 100, {
      tit: 'Prima del negocio', val: P(r.p_neg), grande: true, marca: AZ, der: delta(r.p_neg, KA.p_neg, -1, v => PP(v, 2)),
      lineas: ['βpaís × βu × (1 − R²) × ERP'], op: cK.p_neg.op, fuente: pf.beta_u || '', drill: '#/costo-capital' });
    caja('k_tam', x2, KY + 2 * KS, w2, 46, { tit: 'Prima por tamaño', val: P(e.tam), op: cK.tam.op, fuente: 'decisión de JPR (13/10/2026)', drill: '#/costo-capital' });
    caja('k_ili', x2, KY + 3 * KS, w2, 46, { tit: 'Prima por iliquidez', val: P(e.ili), op: cK.ili.op, fuente: 'decisión de JPR (13/10/2026)', drill: '#/costo-capital' });
    ['k_erp', 'k_bp', 'k_r2', 'k_bu'].forEach(id => flecha(id, 'k_neg', { curva: 50 }));
    caja('k_ku', x3, KY + 2 * KS - 20, w3, 100, {
      tit: 'Ku: sin deuda', val: P(r.ku), grande: true, lineas: ['Rf + EMBI + negocio + primas'],
      op: `Rf ${P(e.rf)} + EMBI ${P(e.embi)} + prima del negocio ${P(r.p_neg)} + tamaño ${P(e.tam)} + iliquidez ${P(e.ili)} = ${P(r.ku)}. Lo que exigiría el dueño si DESAB no tuviera deuda.`,
      fuente: 'parametros_capital.ku', drill: '#/costo-capital' });
    ['k_neg', 'k_tam', 'k_ili'].forEach(id => flecha(id, 'k_ku', { curva: 46 }));
    flecha('k_rf', 'k_ku', { curva: 60 });
    flecha('k_embi', 'k_ku', { curva: 60, punto: true });
    const pfin = cK.p_fin_b.valor + cK.p_fin_p.valor, pfinA = KA.p_fin_b != null ? KA.p_fin_b + KA.p_fin_p : null;
    caja('k_fin', x3, KY + 5 * KS - 14, w3, 112, {
      tit: 'Prima financiera', val: P(pfin), grande: true, marca: AZ, der: delta(pfin, pfinA, -1, v => PP(v, 2)),
      lineas: ['bancos ' + P(cK.p_fin_b.valor), 'proveedores ' + P(cK.p_fin_p.valor), 'βL ' + X(r.bl) + ' · beta efectiva ' + X(r.beta_ef)],
      op: `Prima del negocio ${P(r.p_neg)} × (1 − T) ${P(1 - T, 0)} × D/PN ${X(r.de)} = ${P(pfin)}. Se reparte por deuda: bancos ${P(cK.p_fin_b.valor)}, proveedores con costo ${P(cK.p_fin_p.valor)}. βL = βu ${N3.format(e.bu)} × [1 + ${P(1 - T, 0)} × ${X(r.de)}] = ${N3.format(r.bl)}; beta efectiva = βpaís × βL × (1 − R²) = ${N3.format(r.beta_ef)}.`,
      fuente: 'Hamada sobre parametros_capital.py', drill: '#/costo-capital' });
    flecha('k_neg', 'k_fin', { curva: 46, ya: 90, rot: '× (1 − T)·D/PN' });
    flecha('k_t', 'k_fin', { curva: 60 });
    { const a = nodos.dpn, b = nodos.k_fin;     // D/PN baja hasta la prima financiera: línea de punto, es el apalancamiento
      out.push(`<path d="M${a.x + 40},${a.y + a.h} V${b.y + 22} H${b.x + b.w + 3}" fill="none" stroke="${AZ}" stroke-width="1.2" stroke-dasharray="5 3" marker-end="url(#fv-ptaa)"/>`);
      out.push(`<text x="${a.x + 48}" y="${a.y + a.h + 22}" font-size="10.5" fill="${AZ}" font-style="italic">apalancamiento: sube la prima de la acción</text>`); }
    caja('ke', x5, KY + 2 * KS, w5, 150, {
      tit: 'Ke · vara del dueño', val: P(r.ke), grande: true, fuerte: true, marca: 'var(--roja)',
      lineas: ['Ku ' + P(r.ku, 1) + ' + fin. ' + P(pfin, 1), r.tope ? 'sin tope ' + P(r.ke_sin_tope) : '', A ? 'antes ' + P(A.ke) : '', A ? `<tspan>${delta(r.ke, A.ke, -1, v => PP(v, 2))}</tspan>` : ''].filter(Boolean),
      op: `Rf ${P(e.rf)} + EMBI ${P(e.embi)} + prima del negocio ${P(r.p_neg)} + prima financiera ${P(pfin)} + tamaño ${P(e.tam)} + iliquidez ${P(e.ili)} = ${P(r.ke)}.`,
      fuente: 'parametros_capital.py (Pereiro: riesgo país una sola vez; primas en la tasa)', drill: '#/costo-capital' });
    flecha('k_ku', 'ke', { curva: 60, ancho: 1.4, color: V });
    flecha('k_fin', 'ke', { curva: 60, ancho: 1.4, color: V });

    // ---- cierre: EVA
    rotulo(x6, 700, 'El valor', 'ROE contra Ke');
    caja('brecha', x6, 720, w6, 100, {
      tit: 'ROE − Ke', val: PP(r.brecha), grande: true, cval: col(r.brecha), fuerte: true, lineas: ['repetible ' + PP(r.brecha_rep)],
      op: r.roe != null ? `ROE ${P(r.roe)} − Ke ${P(r.ke)} = ${PP(r.brecha, 2)}. ROE = Ke exactamente cuando ROIC = WACC (${P(r.wacc)}).` : 'Sin ROE: patrimonio operativo negativo.',
      fuente: 'cálculo de esta pantalla', drill: '#/spread' });
    flecha('roe', 'brecha', { curva: 40, ancho: 1.4, color: V });
    flecha('ke', 'brecha', { curva: 40, ancho: 1.4, color: V });
    caja('eva', x6, 870, w6, 120, {
      tit: 'EVA del período', val: MS(r.eva), grande: true, cval: col(r.eva), fuerte: true, marca: crea(r) ? SU : BA,
      lineas: ['repetible ' + MS(r.eva_rep), d.conciliacion ? 'oficial ' + MS(d.conciliacion.eva_oficial) : '', A ? 'antes ' + MS(A.eva) : ''].filter(Boolean),
      op: `(ROE − Ke) ${PP(r.brecha, 2)} × PN operativo ${M(r.pnop, 3)} = ${MS(r.eva, 3)} = NOPAT ${M(r.nopat, 3)} − cargo ${M(r.cargo, 3)} (PN op × Ke + intereses netos).`,
      fuente: 'cálculo de esta pantalla', drill: '#/spread' });
    out.push(`<path d="M${x6 + 60},820 V868" stroke="${V}" stroke-width="1.4" fill="none" marker-end="url(#fv-pta)"/><text x="${x6 + 68}" y="848" font-size="10.5" fill="${G2}" font-style="italic">× PN op ${M(r.pnop)}</text>`);
    caja('waccb', x6, 1040, w6, 84, {
      tit: 'ROA − WACC bruto', val: PP(r.roa - r.wacc_b, 2), cval: col(r.roa - r.wacc_b), punto: true, lineas: ['WACC bruto ' + P(r.wacc_b), '× usos brutos ' + M(r.Kb)],
      op: `(ROA ${P(r.roa)} − WACC bruto ${P(r.wacc_b)}) × usos brutos ${M(r.Kb, 3)} = ${MS((r.roa - r.wacc_b) * r.Kb, 3)}. WACC bruto = Σ participación × costo neto de las seis fuentes.`,
      fuente: 'cálculo de esta pantalla', drill: '#/capital-empleado' });
    caja('roicw', x6, 1140, w6, 84, {
      tit: 'ROIC − WACC', val: PP(ok(r.roic) && ok(r.wacc) ? r.roic - r.wacc : null, 2), cval: col(ok(r.roic) && ok(r.wacc) ? r.roic - r.wacc : null), punto: true,
      lineas: ['ROIC ' + P(r.roic) + ' · WACC ' + P(r.wacc), '× capital empleado ' + M(r.K)],
      op: `(ROIC ${P(r.roic)} − WACC ${P(r.wacc)}) × capital empleado ${M(r.K, 3)} = ${MS(ok(r.roic) ? (r.roic - r.wacc) * r.K : null, 3)}. El mismo cargo sobre el capital neto.`,
      fuente: 'cálculo de esta pantalla', drill: '#/capital-empleado' });
    const nOk = d.controles.filter(c => c.ok).length;
    caja('ctl', x6, 1240, w6, 84, {
      tit: 'Controles de integridad', val: `${nOk} de ${d.controles.length} ${nOk === d.controles.length ? '✓' : '✗'}`, cval: nOk === d.controles.length ? SU : BA, punto: true,
      lineas: ['usos = fuentes', 'ROE y EVA por varios caminos'],
      op: d.controles.map(c => (c.ok ? '✓ ' : '✗ ') + c.nombre).join(' · '), fuente: 'ver la tabla de integridad debajo', drill: null });
    ['waccb', 'roicw', 'ctl'].forEach(id => { const a = nodos[id]; out.push(`<path d="M${a.x + a.w - 20},${a.y} V${a.y - 14}" stroke="${G2}" stroke-dasharray="3 3" fill="none"/>`); });
    out.push(`<path d="M${x6 + w6 - 20},1026 V992" stroke="${G2}" stroke-dasharray="3 3" fill="none" marker-end="url(#fv-ptap)"/><text x="${x6 + 6}" y="1022" font-size="10.5" fill="${G2}" font-style="italic">mismo número</text>`);

    const defs = `<defs>
      <marker id="fv-pta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--gris)"/></marker>
      <marker id="fv-ptap" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,1 L9,5 L0,9" fill="none" stroke="var(--gris)" stroke-width="1.4"/></marker>
      <marker id="fv-ptaa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--c1)"/></marker></defs>`;
    // las flechas van debajo de los cuadros
    const cajas = out.filter(s => s.startsWith('<g class="fv-n"')), resto = out.filter(s => !s.startsWith('<g class="fv-n"'));
    svg.innerHTML = defs + resto.join('') + cajas.join('');

    // globo con la cuenta y la fuente; clic = drill
    svg.querySelectorAll('.fv-n').forEach(g => {
      const inf = INFO[g.dataset.id]; if (!inf) return;
      g.addEventListener('mousemove', ev => {
        tip.innerHTML = `<b>${E(inf.tit)}</b><div style="margin:4px 0">${E(inf.op || '')}</div>${inf.fuente ? `<div style="color:var(--gris)">Fuente: ${E(inf.fuente)}</div>` : ''}${inf.drill ? `<div style="color:var(--c1);margin-top:3px">Tocá para abrir ${E(inf.drill)}</div>` : ''}`;
        tip.style.display = 'block';
        const tw = tip.offsetWidth, th = tip.offsetHeight;
        let x = ev.clientX + 14, y = ev.clientY + 14;
        if (x + tw > innerWidth - 8) x = ev.clientX - tw - 14;
        if (y + th > innerHeight - 8) y = ev.clientY - th - 14;
        tip.style.left = Math.max(8, x) + 'px'; tip.style.top = Math.max(8, y) + 'px';
        g.querySelector('rect').setAttribute('stroke-width', '2');
      });
      g.addEventListener('mouseleave', () => { tip.style.display = 'none'; const rc = g.querySelector('rect'); rc.setAttribute('stroke-width', rc.getAttribute('stroke') === 'var(--tinta)' ? '1.6' : '1'); });
      if (inf.drill) g.addEventListener('click', () => { tip.style.display = 'none'; location.hash = inf.drill; });
    });
  }
  const crea = r => r.eva >= 0;

  // ---------------------------------------------------------------- palancas
  function palancas(el, d) {
    const L = d.palancas, mx = Math.max(...L.map(p => Math.abs(p.d_eva || 0)), 1e-9);
    const barra = v => { const w = Math.abs(v || 0) / mx * 120; return `<span style="display:inline-block;height:9px;width:${w}px;background:${v >= 0 ? 'var(--sube)' : 'var(--baja)'};vertical-align:middle;margin-right:6px"></span>`; };
    el.innerHTML = `<div class="tabla-env"><table class="t"><thead><tr><th>Palanca</th><th>Qué es</th><th>ΔROE</th><th>ΔROE repetible</th><th>ΔKe</th><th>ΔKe sin tope</th><th>ΔEVA por año</th></tr></thead><tbody>
      ${L.map(p => `<tr data-ir="${p.drill}" style="cursor:pointer" title="Recalcula todo el árbol con la entrada cambiada. ROE ${P(p.roe)} · Ke ${P(p.ke)} · EVA ${MS(p.eva, 3)}. Tocá para abrir ${p.drill}">
        <td class="izq"><b>${E(p.nombre)}</b>${p.controlable ? '' : ' <span class="nota">(no controlable)</span>'}</td><td class="izq nota">${E(p.que)}</td>
        <td class="n ${p.d_roe >= 0 ? 'pos' : 'neg'}">${PP(p.d_roe, 2)}</td><td class="n ${p.d_roe_rep >= 0 ? 'pos' : 'neg'}">${PP(p.d_roe_rep, 2)}</td>
        <td class="n">${PP(p.d_ke, 2)}</td><td class="n">${PP(p.d_ke_sin_tope, 2)}</td>
        <td class="n">${barra(p.d_eva)}<b>${MS(p.d_eva, 3)}</b></td></tr>`).join('')}
      </tbody></table></div>
      <p class="nota">Cada palanca cambia una entrada y recalcula el árbol entero con las mismas fórmulas. El capital liberado (un día de venta = ${M(d.r.ventas / 365, 3)}) cancela primero la deuda con costo más cara después de impuestos y después devuelve patrimonio. ${d.r.tope ? `<b>Con D/PN ${X(d.r.de_raw)} el tope de 3 está activo</b>: más o menos deuda no mueve el Ke del modelo. La columna «sin tope» muestra lo que haría la vara sin esa regla; por eso la palanca de endeudarse se ve mejor de lo que es.` : ''}</p>`;
    el.querySelectorAll('tr[data-ir]').forEach(t => t.onclick = () => { location.hash = t.dataset.ir; });
  }

  // ---------------------------------------------------------------- controles
  function controles(el, d) {
    el.innerHTML = `<div class="tabla-env"><table class="t"><thead><tr><th></th><th>Control</th><th>Un lado</th><th>Otro lado</th><th>Diferencia</th><th>Qué compara</th></tr></thead><tbody>
      ${d.controles.map(c => `<tr><td style="color:${c.ok ? 'var(--sube)' : 'var(--baja)'};font-weight:700">${c.ok ? '✓' : '✗'}</td><td class="izq"><b>${E(c.nombre)}</b></td>
        <td class="n">${N3.format(c.a * (Math.abs(c.a) < 2 && !/Usos|Capital|EVA/.test(c.nombre) ? 100 : 1))}${Math.abs(c.a) < 2 && !/Usos|Capital|EVA/.test(c.nombre) ? ' %' : ''}</td>
        <td class="n">${N3.format(c.b * (Math.abs(c.b) < 2 && !/Usos|Capital|EVA/.test(c.nombre) ? 100 : 1))}${Math.abs(c.b) < 2 && !/Usos|Capital|EVA/.test(c.nombre) ? ' %' : ''}</td>
        <td class="n">${c.dif.toExponential(1)}</td><td class="izq nota">${E(c.op)}</td></tr>`).join('')}
      </tbody></table></div>
      <p class="nota">Montos en M USD y tasas en %. Tolerancia: una millonésima. El control de usos contra fuentes lee los saldos guardados con seis decimales.</p>`;
  }

  function conciliacion(el, d) {
    const c = d.conciliacion; if (!c) { el.innerHTML = ''; return; }
    el.innerHTML = `<div class="nota-ed"><b>Contra el EVA oficial.</b> Esta pantalla da ${MS(c.eva, 3)}; el oficial del mismo período da ${MS(c.eva_oficial, 3)} (diferencia ${MS(c.dif, 3)}). Ke oficial ${P(c.ke_oficial)}, WACC oficial ${P(c.wacc_oficial)}. ${E(c.por_que)}</div>`;
  }

  // ---------------------------------------------------------------- serie (ECharts)
  function serie(el, d, ir) {
    if (!window.echarts || !el) return;
    const t = d.periodo.tipo, S = d.serie.filter(x => x.tipo === t);
    const old = echarts.getInstanceByDom(el); if (old) old.dispose();
    const ch = echarts.init(el, null, { renderer: 'svg' });
    const css = getComputedStyle(document.documentElement), v = n => css.getPropertyValue(n).trim();
    const lab = x => x.id.startsWith('EJ') ? x.id : x.id.slice(5, 7) + '/' + x.id.slice(2, 4);
    const pct = a => a.map(x => ok(x) ? +(x * 100).toFixed(2) : null);
    const sel = S.findIndex(x => x.id === d.periodo.id);
    ch.setOption({
      animation: false, grid: { left: 44, right: 18, top: 28, bottom: 34 },
      tooltip: { trigger: 'axis', formatter: ps => { const x = S[ps[0].dataIndex]; return `<b>${x.id}</b><br>ROE ${P(x.roe)} · repetible ${P(x.roe_rep)}<br>Ke ${P(x.ke)}<br>ROE − Ke ${PP(ok(x.roe) ? x.roe - x.ke : null, 2)}<br>EVA ${MS(x.eva, 3)} (repetible ${MS(x.eva_rep, 3)})`; } },
      legend: { top: 0, left: 0, textStyle: { fontSize: 11.5 }, itemWidth: 14 },
      xAxis: { type: 'category', data: S.map(lab), axisLabel: { fontSize: 10.5 }, axisTick: { show: false }, axisLine: { lineStyle: { color: v('--gris2') } } },
      yAxis: { type: 'value', axisLabel: { fontSize: 10.5, formatter: '{value} %' }, splitLine: { lineStyle: { color: v('--grilla') } } },
      series: [
        { name: 'ROE económico', type: 'line', data: pct(S.map(x => x.roe)), symbolSize: 5, lineStyle: { width: 2, color: v('--c1') }, itemStyle: { color: v('--c1') }, connectNulls: false,
          markPoint: sel >= 0 && ok(S[sel].roe) ? { symbol: 'circle', symbolSize: 11, data: [{ coord: [sel, +(S[sel].roe * 100).toFixed(2)] }], itemStyle: { color: v('--c1') }, label: { show: false } } : undefined },
        { name: 'ROE repetible', type: 'line', data: pct(S.map(x => x.roe_rep)), symbolSize: 4, lineStyle: { width: 1.5, type: 'dashed', color: v('--c3') }, itemStyle: { color: v('--c3') } },
        { name: 'Ke', type: 'line', data: pct(S.map(x => x.ke)), symbolSize: 4, lineStyle: { width: 2, color: v('--tinta') }, itemStyle: { color: v('--tinta') } }
      ]
    });
    ch.on('click', p => { const x = S[p.dataIndex]; if (x) ir(x.id); });
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['formacion-valor', 'Cómo se forma el valor: ROE contra Ke', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-paso', 'Rentabilidad y valor', [['formacion-valor', 'Cómo se forma el valor: ROE contra Ke']]]);
})();
