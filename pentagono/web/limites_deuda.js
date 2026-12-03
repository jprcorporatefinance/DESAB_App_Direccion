/* ¿Cuánto le prestan los bancos a DESAB? Deuda contra patrimonio, venta, EBITDA, NOPAT y EVA (pedido de JPR del 02/12/2026).
   Datos: GET /api/pentagono/limites-deuda (pentagono/limites_deuda.py). Cada indicador en dos medidas: deuda bancaria (la que ve el banco)
   y deuda que paga interés (bancos + proveedores con costo, la del EVA), con el límite de referencia en línea de punto roja.
   Registro: window.RUTAS_EXTRA y window.MENU_EXTRA (1 · Qué pasó › Rentabilidad y valor). */
(function () {
  const nf = d => new Intl.NumberFormat('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const N0 = nf(0), N1 = nf(1), N2 = nf(2);
  const ok = v => v != null && isFinite(v);
  const fx = (v, d) => (d === 0 ? N0 : d === 1 ? N1 : N2).format(Math.abs(v));
  const P = (v, d = 1) => ok(v) ? (v < 0 ? '−' : '') + fx(v * 100, d) + ' %' : '–';
  const M = (v, d = 2) => ok(v) ? (v < 0 ? '−' : '') + fx(v, d) + ' M' : '–';
  const MS = (v, d = 2) => ok(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + fx(v, d) + ' M' : '–';
  const V = (v, d = 2) => ok(v) ? (v < 0 ? '−' : '') + fx(v, d) + ' veces' : 'sin dato';
  const E = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const css = () => { const c = getComputedStyle(document.documentElement); return n => c.getPropertyValue(n).trim(); };
  const iniciar = el => { const o = echarts.getInstanceByDom(el); if (o) o.dispose(); return echarts.init(el, null, { renderer: 'svg' }); };
  const graf = (id, t, sub, alto, fuente) => `<div class="graf"><div class="regla-roja" style="width:22px;height:9px;margin:0 0 6px"></div><h3>${t}</h3><p class="sub">${sub}</p><div id="${id}" style="height:${alto}px"></div>${fuente ? `<div class="fuente">${fuente}</div>` : ''}</div>`;

  async function vista(app, ctx) {
    const { api, encab, kpi } = ctx;
    const d = await api('/api/pentagono/limites-deuda');
    const S = d.serie, h = d.hoy || S[S.length - 1], R = d.referencias;
    const T = S.concat(d.hoy ? [d.hoy] : []);
    const tit = `Deuda bancaria: ${V(h.r_pn)} el patrimonio computable; con proveedores con costo: ${V(h.r_pn_eva, 1)} el patrimonio y ${V(h.r_ebitda_eva, 1)} el EBITDA`;
    const baj = `${h.id}. La deuda bancaria (${M(h.deuda_bancaria)}) se compara abajo con cada límite de referencia. La deuda que paga interés suma ${M(h.deuda_eva)}, porque los proveedores con costo financian ${M(h.prov_con)} dentro del precio. Los bancos no la miden. EVA del período: ${MS(h.eva)}.`;
    app.innerHTML = `${encab('1 · Qué pasó › Rentabilidad y valor', E(tit), E(baj))}
      <div class="kpis">
        ${kpi('Deuda bancaria ÷ patrimonio', V(h.r_pn), 'con prov. con costo ' + V(h.r_pn_eva, 1) + ' · BCRA: 1 por banco, 3 con directorio', ok(h.r_pn) && h.r_pn <= 1 ? 'ok' : 'no')}
        ${kpi('Deuda bancaria ÷ venta', P(h.r_ventas), 'con prov. ' + P(h.r_ventas_eva) + ' · BNA: 3 meses = 25 %', h.r_ventas <= R.ventas.valor ? 'ok' : 'no')}
        ${kpi('Deuda bancaria ÷ EBITDA', V(h.r_ebitda), 'con prov. ' + V(h.r_ebitda_eva, 1) + ' · FIX BBB: 3,1', ok(h.r_ebitda) && h.r_ebitda <= R.ebitda.valor ? 'ok' : 'no')}
        ${kpi('Deuda bancaria ÷ NOPAT', ok(h.r_nopat) ? N1.format(h.r_nopat) + ' años' : 'sin dato', 'con prov. ' + (ok(h.r_nopat_eva) ? N1.format(h.r_nopat_eva) + ' años' : '–') + ' · sin referencia bancaria')}
        ${kpi('EVA', MS(h.eva), 'repetible ' + MS(h.eva_rep) + ' · los bancos no lo miran', h.eva >= 0 ? 'ok' : 'no')}
        ${kpi('Lo que prestaría un banco', M(h.limite.pn_max, 1), 'BCRA con directorio, por banco · básico ' + M(h.limite.pn_basico, 1))}
      </div>

      <div class="regla-roja"></div><div class="sobre">Las varas de los bancos</div>
      <h2 class="tit2" style="margin-top:0">Cuatro reglas de referencia y lo que mide cada una</h2>
      <div class="tabla-env"><table class="t" style="max-width:1200px"><thead><tr><th style="text-align:left">Indicador</th><th style="text-align:left">Límite de referencia</th><th>Límite</th><th>DESAB, deuda bancaria</th><th>DESAB, con proveedores con costo</th><th style="text-align:left;min-width:260px">Qué pregunta</th></tr></thead><tbody>
        <tr><td style="text-align:left">Deuda ÷ patrimonio computable</td><td style="text-align:left">${E(R.pn_basico.nombre)} / ${E(R.pn_max.nombre)}</td><td>1 / 3 veces</td><td><b>${V(h.r_pn)}</b></td><td>${V(h.r_pn_eva, 1)}</td><td style="text-align:left;white-space:normal">¿Cuánto pone el dueño por cada peso que pone el banco?</td></tr>
        <tr><td style="text-align:left">Deuda ÷ venta anual</td><td style="text-align:left">${E(R.ventas.nombre)}</td><td>25 %</td><td><b>${P(h.r_ventas)}</b></td><td>${P(h.r_ventas_eva)}</td><td style="text-align:left;white-space:normal">¿La deuda es proporcional al tamaño del negocio?</td></tr>
        <tr><td style="text-align:left">Deuda ÷ EBITDA</td><td style="text-align:left">${E(R.ebitda.nombre)}</td><td>3,1 veces</td><td><b>${V(h.r_ebitda)}</b></td><td>${V(h.r_ebitda_eva, 1)}</td><td style="text-align:left;white-space:normal">¿En cuántos años la caja operativa paga la deuda?</td></tr>
        <tr><td style="text-align:left">Deuda ÷ NOPAT</td><td style="text-align:left">sin referencia bancaria</td><td>–</td><td><b>${ok(h.r_nopat) ? N1.format(h.r_nopat) + ' años' : '–'}</b></td><td>${ok(h.r_nopat_eva) ? N1.format(h.r_nopat_eva) + ' años' : '–'}</td><td style="text-align:left;white-space:normal">¿Cuántos años de resultado después de impuestos hacen falta?</td></tr>
        <tr><td style="text-align:left">EVA</td><td style="text-align:left">los bancos no lo usan</td><td>≥ 0</td><td><b>${MS(h.eva)}</b></td><td>repetible ${MS(h.eva_rep)}</td><td style="text-align:left;white-space:normal">¿Endeudarse para crecer crea valor? Un banco puede prestar aunque no lo cree.</td></tr>
      </tbody></table></div>
      <p class="nota" style="max-width:1100px">${d.notas.map(E).join(' ')} Fuentes: <a href="${R.pn_basico.url}" target="_blank" rel="noopener">BCRA, Graduación del crédito</a> · <a href="${R.ventas.url}" target="_blank" rel="noopener">Banco Nación, créditos PyME</a> · <a href="${R.ebitda.url}" target="_blank" rel="noopener">FIX SCR vía Ámbito</a>.</p>

      <div class="regla-roja"></div><div class="sobre">La evolución</div>
      <h2 class="tit2" style="margin-top:0">${tituloHist(S)}</h2>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(440px,100%),1fr));gap:0 28px">
        ${graf('ld-pn', 'Deuda ÷ patrimonio computable', 'veces, escala logarítmica, balance de cierre de junio · patrimonio computable = patrimonio − participaciones en sociedades y UTE (BCRA 5.2.1.1) · sin dato con patrimonio negativo (EJ11–EJ15)', 320, E(R.pn_basico.fuente) + '. ' + E(R.pn_max.fuente) + '.')}
        ${graf('ld-v', 'Deuda ÷ venta anual', '% de la venta del ejercicio · línea de punto: 3 meses de venta (25 %)', 320, E(R.ventas.fuente) + '.')}
        ${graf('ld-e', 'Deuda ÷ EBITDA', 'veces, escala logarítmica · EBITDA = NOPAT oficial ÷ 0,65 + amortizaciones (estimadas antes del EJ21) · sin dato con EBITDA negativo', 320, E(R.ebitda.fuente) + '. Amortizaciones del mayor EJ21–EJ26; antes, ' + P(d.tasa_amortizacion_estimada) + ' de los bienes de uso.')}
        ${graf('ld-n', 'Deuda ÷ NOPAT: años de repago', 'años, escala logarítmica · NOPAT oficial del ejercicio · sin dato con NOPAT negativo · no hay referencia bancaria', 320, 'Fuente: EVA oficial del 01/12/2026. NOPAT = resultado operativo después de impuestos, con la macro.')}
      </div>
      ${graf('ld-eva', 'Deuda contra EVA', 'M USD por ejercicio · barras: deuda bancaria y deuda que paga interés (cierre de junio) · líneas: EVA y EVA repetible del ejercicio', 340, 'Fuente: EVA oficial del 01/12/2026; saldos de cierre del capital empleado.')}
      <div class="regla-roja"></div><div class="sobre">Cuánto prestarían</div>
      <h2 class="tit2" style="margin-top:0">A ${E(h.id)}, tope de cada regla y deuda de DESAB</h2>
      ${graf('ld-tope', 'Tope de deuda según cada regla, contra lo que DESAB debe', 'M USD · ' + E(h.id) + ' · las reglas del BCRA son por banco', 300, 'Fuente: límites de referencia de la tabla de arriba aplicados al patrimonio computable, la venta y el EBITDA de DESAB.')}
      <div class="regla-roja"></div><div class="sobre">El detalle</div>
      <h2 class="tit2" style="margin-top:0">Todos los ejercicios</h2>
      <div class="tabla-env"><table class="t"><thead><tr><th style="text-align:left">Período</th><th>Venta</th><th>Patrimonio comp.</th><th>Deuda bancaria</th><th>+ prov. con costo</th><th>EBITDA</th><th>NOPAT</th><th>EVA</th><th>D/PN</th><th>D/venta</th><th>D/EBITDA</th><th>D/NOPAT</th><th>D/PN con prov.</th><th>D/EBITDA con prov.</th></tr></thead><tbody>
        ${T.map(x => `<tr><td style="text-align:left">${E(x.id)}</td><td>${N1.format(x.ventas)}</td><td>${N2.format(x.rpc)}</td><td>${N2.format(x.deuda_bancaria)}</td><td>${N2.format(x.deuda_eva)}</td><td>${N2.format(x.ebitda)}${x.amort_estimada ? '*' : ''}</td><td>${N2.format(x.nopat)}</td><td class="${x.eva >= 0 ? 'pos' : 'neg'}">${N2.format(x.eva)}</td><td>${ok(x.r_pn) ? N2.format(x.r_pn) : '–'}</td><td>${P(x.r_ventas)}</td><td>${ok(x.r_ebitda) ? N2.format(x.r_ebitda) : '–'}</td><td>${ok(x.r_nopat) ? N1.format(x.r_nopat) : '–'}</td><td>${ok(x.r_pn_eva) ? N1.format(x.r_pn_eva) : '–'}</td><td>${ok(x.r_ebitda_eva) ? N1.format(x.r_ebitda_eva) : '–'}</td></tr>`).join('')}
      </tbody></table></div>
      <p class="nota">M USD; saldos al cierre de junio (hoy: al último mes presentable) y resultados del ejercicio (hoy: 12 meses). * amortización estimada. ${E(d.fuente)}.</p>`;

    const v = css();
    linea(app.querySelector('#ld-pn'), T, 'r_pn', 'r_pn_eva', [[1, 'BCRA básico 1'], [3, 'BCRA con directorio 3']], true, x => V(x), (x, k) => k === 'r_pn' ? `deuda bancaria ${M(x.deuda_bancaria)} ÷ patrimonio computable ${M(x.rpc)}` : `(bancos ${M(x.deuda_bancaria)} + proveedores con costo ${M(x.prov_con)}) ÷ ${M(x.rpc)}`, v);
    linea(app.querySelector('#ld-v'), T, 'r_ventas', 'r_ventas_eva', [[0.25, 'BNA 3 meses de venta']], false, x => P(x), (x, k) => `${k === 'r_ventas' ? 'deuda bancaria ' + M(x.deuda_bancaria) : 'bancos + proveedores con costo ' + M(x.deuda_eva)} ÷ venta ${M(x.ventas, 1)}`, v, true);
    linea(app.querySelector('#ld-e'), T, 'r_ebitda', 'r_ebitda_eva', [[3.1, 'FIX BBB(arg) 3,1']], true, x => V(x), (x, k) => `${k === 'r_ebitda' ? 'deuda bancaria ' + M(x.deuda_bancaria) : 'deuda que paga interés ' + M(x.deuda_eva)} ÷ EBITDA ${M(x.ebitda)} (NOPAT ${M(x.nopat)} ÷ 0,65 + amortizaciones ${M(x.amort)}${x.amort_estimada ? ', estimadas' : ''})`, v);
    linea(app.querySelector('#ld-n'), T, 'r_nopat', 'r_nopat_eva', [], true, x => ok(x) ? N1.format(x) + ' años' : 'sin dato', (x, k) => `${k === 'r_nopat' ? 'deuda bancaria ' + M(x.deuda_bancaria) : 'deuda que paga interés ' + M(x.deuda_eva)} ÷ NOPAT ${M(x.nopat)}`, v);
    deudaEva(app.querySelector('#ld-eva'), T, v);
    topes(app.querySelector('#ld-tope'), h, R, v);
  }

  function tituloHist(S) {
    const sobre = S.filter(x => ok(x.r_pn) && x.r_pn > 3).map(x => x.id);
    return sobre.length ? `Deuda bancaria por encima de 3 veces el patrimonio computable en ${sobre.join(', ')}` : 'Deuda bancaria por debajo de 3 veces el patrimonio computable en todos los ejercicios';
  }

  function linea(el, T, k1, k2, refs, log, fmt, op, v, pct) {
    const ch = iniciar(el), mul = pct ? 100 : 1;
    const val = k => T.map(x => ok(x[k]) && (!log || x[k] > 0) ? +(x[k] * mul).toFixed(3) : null);
    ch.setOption({
      animation: false, grid: { left: 48, right: 18, top: 30, bottom: 30 },
      legend: { top: 0, left: 0, itemWidth: 14, textStyle: { fontSize: 11, color: v('--tinta') } },
      tooltip: { trigger: 'axis', formatter: ps => { const x = T[ps[0].dataIndex]; return `<b>${E(x.id)}</b><br>` + [[k1, 'Deuda bancaria'], [k2, 'Con proveedores con costo']].map(([k, n]) => `${n}: <b>${fmt(x[k])}</b><br><span style="color:${v('--gris')}">${E(op(x, k))}</span>`).join('<br>'); } },
      xAxis: { type: 'category', data: T.map(x => x.id.startsWith('EJ') ? x.id : 'hoy'), axisLabel: { fontSize: 10.5, color: v('--gris') }, axisTick: { show: false }, axisLine: { lineStyle: { color: v('--gris2') } } },
      yAxis: { type: log ? 'log' : 'value', logBase: 10, min: log ? 0.1 : 0, axisLabel: { fontSize: 10.5, color: v('--gris'), formatter: pct ? '{value} %' : (z => N1.format(z)) }, splitLine: { lineStyle: { color: v('--grilla') } } },
      series: [
        { name: 'Deuda bancaria', type: 'line', data: val(k1), symbolSize: 6, connectNulls: false, lineStyle: { width: 2.4, color: v('--c1') }, itemStyle: { color: v('--c1') },
          markLine: refs.length ? { silent: true, symbol: 'none', lineStyle: { color: v('--baja'), type: 'dashed', width: 1.4 }, label: { position: 'insideEndTop', color: v('--baja'), fontSize: 10.5, formatter: p => p.name },
            data: refs.map(([y, n]) => ({ yAxis: y * mul, name: n })) } : undefined },
        { name: 'Con proveedores con costo', type: 'line', data: val(k2), symbolSize: 5, connectNulls: false, lineStyle: { width: 1.8, type: 'dashed', color: v('--c8') }, itemStyle: { color: v('--c8') } }
      ]
    });
  }

  function deudaEva(el, T, v) {
    const ch = iniciar(el);
    ch.setOption({
      animation: false, grid: { left: 48, right: 52, top: 34, bottom: 30 },
      legend: { top: 0, left: 0, itemWidth: 14, textStyle: { fontSize: 11, color: v('--tinta') } },
      tooltip: { trigger: 'axis', formatter: ps => { const x = T[ps[0].dataIndex]; return `<b>${E(x.id)}</b><br>Deuda bancaria ${M(x.deuda_bancaria)} (tasa 0 ${M(x.tasa0)})<br>+ proveedores con costo ${M(x.prov_con)} = ${M(x.deuda_eva)}<br>EVA <b>${MS(x.eva)}</b> · repetible ${MS(x.eva_rep)}<br>EVA ÷ deuda bancaria ${P(x.eva_sobre_deuda)}`; } },
      xAxis: { type: 'category', data: T.map(x => x.id.startsWith('EJ') ? x.id : 'hoy'), axisLabel: { fontSize: 10.5, color: v('--gris') }, axisTick: { show: false }, axisLine: { lineStyle: { color: v('--gris2') } } },
      yAxis: [{ type: 'value', name: 'deuda, M USD', nameTextStyle: { fontSize: 10.5, color: v('--gris'), align: 'left' }, axisLabel: { fontSize: 10.5, color: v('--gris') }, splitLine: { lineStyle: { color: v('--grilla') } } },
              { type: 'value', name: 'EVA, M USD', nameTextStyle: { fontSize: 10.5, color: v('--gris'), align: 'right' }, axisLabel: { fontSize: 10.5, color: v('--gris') }, splitLine: { show: false } }],
      series: [
        { name: 'Deuda bancaria', type: 'bar', data: T.map(x => +x.deuda_bancaria.toFixed(2)), barGap: '10%', itemStyle: { color: v('--c1') } },
        { name: 'Deuda que paga interés', type: 'bar', data: T.map(x => +x.deuda_eva.toFixed(2)), itemStyle: { color: v('--c7') } },
        { name: 'EVA', type: 'line', yAxisIndex: 1, data: T.map(x => +x.eva.toFixed(2)), symbolSize: 6, lineStyle: { width: 2.2, color: v('--tinta') }, itemStyle: { color: v('--tinta') },
          markLine: { silent: true, symbol: 'none', data: [{ yAxis: 0 }], lineStyle: { color: v('--gris'), width: 1, type: 'solid' }, label: { show: false } } },
        { name: 'EVA repetible', type: 'line', yAxisIndex: 1, data: T.map(x => +x.eva_rep.toFixed(2)), symbolSize: 5, lineStyle: { width: 1.8, type: 'dashed', color: v('--baja') }, itemStyle: { color: v('--baja') } }
      ]
    });
  }

  function topes(el, h, R, v) {
    const ch = iniciar(el);
    const it = [
      { n: 'BCRA básico (1 × patrimonio)', v: h.limite.pn_basico, op: `1 × patrimonio computable ${M(h.rpc)}`, c: '--c4' },
      { n: 'BCRA con directorio (3 ×)', v: h.limite.pn_max, op: `3 × ${M(h.rpc)} · por banco`, c: '--c4' },
      { n: 'BNA: 3 meses de venta', v: h.limite.ventas, op: `25 % × venta ${M(h.ventas, 1)}`, c: '--c4' },
      { n: 'FIX: 3,1 × EBITDA', v: h.limite.ebitda, op: `3,1 × EBITDA ${M(h.ebitda)}`, c: '--c4' },
      { n: 'DESAB: deuda bancaria', v: h.deuda_bancaria, op: 'deudas financieras del balance, con tasa 0', c: '--c1' },
      { n: 'DESAB: con proveedores con costo', v: h.deuda_eva, op: `bancos ${M(h.deuda_bancaria)} + proveedores con costo ${M(h.prov_con)}`, c: '--tinta' }
    ];
    ch.setOption({
      animation: false, grid: { left: 210, right: 70, top: 6, bottom: 24 },
      tooltip: { trigger: 'item', formatter: q => `<b>${E(it[q.dataIndex].n)}</b><br>${M(it[q.dataIndex].v)}<br><span style="color:${v('--gris')}">${E(it[q.dataIndex].op)}</span>` },
      xAxis: { type: 'value', axisLabel: { fontSize: 10.5, color: v('--gris') }, splitLine: { lineStyle: { color: v('--grilla') } } },
      yAxis: { type: 'category', inverse: true, data: it.map(i => i.n), axisLabel: { fontSize: 11, color: v('--tinta') }, axisTick: { show: false }, axisLine: { show: false } },
      series: [{ type: 'bar', barWidth: '58%', data: it.map(i => ({ value: +i.v.toFixed(2), itemStyle: { color: v(i.c) } })),
        label: { show: true, position: 'right', fontSize: 11, color: v('--tinta'), formatter: q => M(it[q.dataIndex].v, 1) } }]
    });
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['limites-deuda', '¿Cuánto le prestan los bancos?', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Riesgo, solvencia y deuda', [['limites-deuda', '¿Cuánto le prestan los bancos?']]]);
})();
