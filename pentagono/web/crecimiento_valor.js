/* ¿Por qué DESAB crece si el capital nuevo no paga su costo? (pedido de JPR del 02/12/2026).
   Datos: GET /api/pentagono/crecimiento-valor (pentagono/crecimiento_valor.py), que reordena el EVA oficial del 01/12/2026.
   Secciones: venta contra EVA · el mecanismo (diagrama) · seis razones medidas · capital contra NOPAT (dispersión con la vara del WACC)
   · quién financió el crecimiento (cascada) · el EVA de un ejercicio en sus siete maneras · cómo se movió el WACC.
   Regla del proyecto: cada marca con su operación en el globo y drill (tocar un ejercicio lo abre abajo). Sin columnas apiladas.
   Registro: window.RUTAS_EXTRA y window.MENU_EXTRA (1 · Qué pasó › Rentabilidad y valor). */
(function () {
  const nf = d => new Intl.NumberFormat('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const N0 = nf(0), N1 = nf(1), N2 = nf(2), N3 = nf(3);
  const ok = v => v != null && isFinite(v);
  const fx = (v, d) => (d === 0 ? N0 : d === 1 ? N1 : d === 3 ? N3 : N2).format(Math.abs(v));
  const P = (v, d = 1) => ok(v) ? (v < 0 ? '−' : '') + fx(v * 100, d) + ' %' : '–';
  const PP = (v, d = 1) => ok(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + fx(v * 100, d) + ' pp' : '–';
  const M = (v, d = 1) => ok(v) ? (v < 0 ? '−' : '') + fx(v, d) + ' M' : '–';
  const MS = (v, d = 2) => ok(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + fx(v, d) + ' M' : '–';
  const E = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const CLAVE = 'cv-ej', CLAVE_M = 'cv-metodo';
  let SEL = null, MET = 'm1', DATA = null;
  try { SEL = localStorage.getItem(CLAVE); MET = localStorage.getItem(CLAVE_M) || 'm1'; } catch (e) { /* sin almacenamiento */ }
  const css = () => { const c = getComputedStyle(document.documentElement); return n => c.getPropertyValue(n).trim(); };
  const graf = (id, t, sub, alto, fuente) => `<div class="graf"><div class="regla-roja" style="width:22px;height:9px;margin:0 0 6px"></div><h3>${t}</h3><p class="sub">${sub}</p><div id="${id}" style="height:${alto}px"></div>${fuente ? `<div class="fuente">${fuente}</div>` : ''}</div>`;
  const ejes = v => ({
    x: { axisLabel: { fontSize: 10.5, color: v('--gris') }, axisTick: { show: false }, axisLine: { lineStyle: { color: v('--gris2') } } },
    y: { axisLabel: { fontSize: 10.5, color: v('--gris') }, splitLine: { lineStyle: { color: v('--grilla') } }, axisLine: { show: false } }
  });
  const iniciar = el => { const o = echarts.getInstanceByDom(el); if (o) o.dispose(); return echarts.init(el, null, { renderer: 'svg' }); };

  async function vista(app, ctx) {
    const { api, encab, kpi } = ctx;
    if (!DATA) DATA = await api('/api/pentagono/crecimiento-valor');
    const d = DATA, S = d.serie, c = d.crecimiento, ac = d.acumulado;
    if (!S.some(x => x.id === SEL)) SEL = S[S.length - 1].id;
    const a = S[0], b = S[S.length - 1];
    const tit = `Venta, capital y EVA de ${a.id} a ${b.id}: la venta ×${N2.format(c.ventas_x)}, el RONIC ${P(c.ronic)} y el WACC promedio ${P(c.wacc_prom)}`;
    const baj = `Del ${a.id} al ${b.id} la venta pasó de ${M(a.ventas)} a ${M(b.ventas)} y el capital empleado, de ${M(a.K)} a ${M(b.K)}. Ese capital nuevo rindió ${P(c.ronic)} (RONIC; repetible ${P(c.ronic_rep)}) contra un WACC promedio de ${P(c.wacc_prom)}. El EVA acumulado da ${MS(ac.eva, 1)}, pero sin la macro es ${MS(ac.eva_rep, 1)}.`;
    app.innerHTML = `${encab('1 · Qué pasó › Rentabilidad y valor', E(tit), E(baj))}
      <div class="kpis">
        ${kpi('Venta', M(b.ventas), `${a.id} ${M(a.ventas)} · ×${N2.format(c.ventas_x)}`)}
        ${kpi('Capital empleado', M(b.K), `${a.id} ${M(a.K)} · +${M(c.K)}`)}
        ${kpi('RONIC ' + a.id + '→' + b.id, P(c.ronic), 'contra WACC ' + P(c.wacc_prom) + ' · repetible ' + P(c.ronic_rep), c.ronic >= c.wacc_prom ? 'ok' : 'no')}
        ${kpi('EVA acumulado', MS(ac.eva, 1), 'repetible ' + MS(ac.eva_rep, 1), ac.eva_rep >= 0 ? 'ok' : 'no')}
        ${kpi('NOPAT de la macro', M(ac.macro), 'de ' + M(ac.nopat) + ' acumulados (' + P(ac.macro / ac.nopat, 0) + ')')}
        ${kpi('Las 7 maneras del EVA', d.controles.metodos_cierran ? 'cierran' : 'no cierran', d.controles.eva_oficial ? 'iguales al EVA oficial' : 'difieren del oficial', d.controles.metodos_cierran && d.controles.eva_oficial ? 'ok' : 'no')}
      </div>

      <div class="regla-roja"></div><div class="sobre">Venta y EVA</div>
      <h2 class="tit2" style="margin-top:0">Venta ${P(c.ventas_x - 1, 0)} mayor entre ${a.id} y ${b.id}; EVA positivo en ${S.filter(x => x.eva > 0).length} de ${S.length} ejercicios y EVA repetible positivo en ${S.filter(x => x.eva_rep > 0).length}</h2>
      ${graf('cv-venta', 'Venta y EVA por ejercicio', `M USD por ejercicio, ${a.id} a ${b.id} · barras: venta (eje izquierdo) · líneas: EVA y EVA repetible (eje derecho) · tocá un ejercicio para abrir su EVA abajo`, 360, 'Fuente: EVA oficial del 01/12/2026 (capital empleado, promedio de 12 meses; una sola deuda; sin tope de D/PN). Venta: ventas totales del ejercicio.')}

      <div class="regla-roja"></div><div class="sobre">El mecanismo</div>
      <h2 class="tit2" style="margin-top:0">Del financiamiento a la venta, al resultado contable y al costo del capital</h2>
      <p class="nota" style="max-width:1000px">Línea llena: lo que la Dirección ve en el balance y en la caja. Línea de punto: lo que sólo aparece cuando se cobra el costo del capital. Pasá el mouse por un cuadro para ver la cifra.</p>
      <div style="overflow-x:auto;border-top:1px solid var(--regla);border-bottom:1px solid var(--regla);margin:8px 0">
        <svg id="cv-mec" viewBox="0 0 1200 430" style="width:100%;min-width:900px;display:block;font-family:var(--sans)" role="img" aria-label="Diagrama del mecanismo de crecimiento"></svg></div>

      <div class="regla-roja"></div><div class="sobre">Por qué sigue creciendo</div>
      <h2 class="tit2" style="margin-top:0">Seis factores, medidos</h2>
      <div id="cv-raz"></div>

      <div class="regla-roja"></div><div class="sobre">El capital nuevo</div>
      <h2 class="tit2" style="margin-top:0">Con la macro, ${S.filter(x => x.eva > 0).length} de ${S.length} ejercicios pasan la vara del WACC; sin ella, ${S.filter(x => x.eva_rep > 0).length === 1 ? 'sólo uno' : S.filter(x => x.eva_rep > 0).length}</h2>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(420px,100%),1fr));gap:0 28px">
        ${graf('cv-disp', 'Capital empleado contra NOPAT', 'M USD por ejercicio · la recta es el cargo por el capital (WACC promedio × capital): los puntos por encima tienen EVA positivo y por debajo, negativo · círculo lleno: NOPAT total; hueco: repetible', 340, 'Fuente: EVA oficial. NOPAT = resultado operativo después de impuestos; repetible = sin tenencia, remedición, licuación ni intereses en pesos.')}
        ${graf('cv-ronic', 'RONIC a tres años contra WACC', '% anual por ejercicio · RONIC = ΔNOPAT ÷ Δcapital de los últimos tres ejercicios · sin dato si el capital casi no cambió', 340, 'Fuente: EVA oficial. Un RONIC alto con poco capital nuevo (EJ22) es ruido: mirá el acumulado de las razones.')}
      </div>

      <div class="regla-roja"></div><div class="sobre">Quién lo financió</div>
      <h2 class="tit2" style="margin-top:0">El activo creció ${M(c.Kb)}: ${P((b.pnop - a.pnop) / c.Kb, 0)} del patrimonio operativo y ${P(1 - (b.pnop - a.pnop) / c.Kb, 0)} de proveedores, bancos y otras fuentes</h2>
      ${graf('cv-fin', `Del activo operativo bruto del ${a.id} al del ${b.id}`, 'M USD, promedio de 12 meses · cada paso es lo que aportó una fuente · azul: con costo · verde: sin costo · el globo da su costo neto', 330, 'Fuente: capital empleado (usos = fuentes), promedio de 12 meses a junio. Costo neto: después del 35 % de Ganancias; el patrimonio, a su Ke.')}

      <div class="regla-roja"></div><div class="sobre">El EVA, abierto</div>
      <h2 class="tit2" style="margin-top:0" id="cv-eva-t"></h2>
      <div class="ctrl">
        <span class="seg"><button id="cv-ant" title="ejercicio anterior">◀</button><button id="cv-sig" title="ejercicio siguiente">▶</button></span>
        <select id="cv-sel" style="font:inherit;padding:4px 8px;border:1px solid var(--tinta);background:var(--papel);color:var(--tinta)">${S.map(x => `<option value="${x.id}" ${x.id === SEL ? 'selected' : ''}>${x.id}</option>`).join('')}</select>
        <span class="seg" id="cv-met">${S[0].metodos.map((m, k) => `<button data-v="${m.id}" title="${E(m.nombre)}">${k + 1}</button>`).join('')}</span>
        <span class="nota">Siete maneras de calcular el mismo EVA. Elegí una.</span>
      </div>
      <div id="cv-eva"></div>

      <div class="regla-roja"></div><div class="sobre">La vara</div>
      <h2 class="tit2" style="margin-top:0" id="cv-wacc-t"></h2>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(420px,100%),1fr));gap:0 28px">
        ${graf('cv-wacc', 'ROIC contra WACC, Ke y costo de la deuda', '% anual por ejercicio · el WACC es el promedio de lo que cuesta cada fuente, pesado por su parte del capital', 340, 'Fuente: EVA oficial; Ke = Rf + EMBI + βpaís·βL·(1 − R²)·ERP + tamaño + iliquidez (parametros_capital).')}
        ${graf('cv-ke', 'De qué está hecho el Ke', '% anual por ejercicio · cada línea es un componente; el Ke es la suma', 340, 'Fuente: UST 10 años (Rf), EMBI Argentina (JP Morgan), ERP implícita de Damodaran, betas de comparables y del mercado argentino; primas de tamaño 3 pp e iliquidez 2 pp (decisión del 13/10/2026).')}
      </div>
      ${graf('cv-pesos', 'Qué parte del capital pone cada fuente', '% del capital empleado por ejercicio · el patrimonio es la fuente cara: cuando pesa poco, el WACC baja aunque el Ke suba · patrimonio negativo (EJ13–EJ15, EJ17): la deuda financiaba más que todo el negocio', 280, 'Fuente: capital empleado, promedio de 12 meses. Las fuentes sin costo ya están restadas del capital.')}
      <p class="nota">${E(d.fuente)}.</p>
      <div id="cv-tip" style="position:fixed;z-index:60;pointer-events:none;display:none;max-width:360px;background:var(--papel);color:var(--tinta);border-top:2px solid var(--tinta);border-bottom:1px solid var(--regla);padding:8px 10px;font:12.5px/1.45 var(--sans)"></div>`;

    const elegir = id => { SEL = id; try { localStorage.setItem(CLAVE, id); } catch (e) { /* nada */ } evaPanel(app, d); marcar(app, d); };
    app.querySelector('#cv-sel').onchange = ev => elegir(ev.target.value);
    app.querySelector('#cv-ant').onclick = () => { const i = S.findIndex(x => x.id === SEL); if (i > 0) elegir(S[i - 1].id); };
    app.querySelector('#cv-sig').onclick = () => { const i = S.findIndex(x => x.id === SEL); if (i < S.length - 1) elegir(S[i + 1].id); };
    app.querySelectorAll('#cv-met button').forEach(bt => bt.onclick = () => { MET = bt.dataset.v; try { localStorage.setItem(CLAVE_M, MET); } catch (e) { /* nada */ } evaPanel(app, d); });

    graficoVenta(app.querySelector('#cv-venta'), d, elegir);
    mecanismo(app.querySelector('#cv-mec'), d, app.querySelector('#cv-tip'));
    razones(app.querySelector('#cv-raz'), d);
    dispersion(app.querySelector('#cv-disp'), d, elegir);
    ronic(app.querySelector('#cv-ronic'), d, elegir);
    financiamiento(app.querySelector('#cv-fin'), d);
    wacc(app, d, elegir);
    evaPanel(app, d);
    marcar(app, d);
  }

  // ------------------------------------------------------------------ venta y EVA
  function graficoVenta(el, d, elegir) {
    const v = css(), S = d.serie, ch = iniciar(el), X = ejes(v);
    ch.setOption({
      animation: false, grid: { left: 52, right: 52, top: 34, bottom: 30 },
      legend: { top: 0, left: 0, itemWidth: 14, textStyle: { fontSize: 11.5, color: v('--tinta') } },
      tooltip: { trigger: 'axis', formatter: ps => { const x = S[ps[0].dataIndex]; return `<b>${x.id}</b><br>Venta ${M(x.ventas)}${ok(x.g_ventas) ? ' (' + PP(x.g_ventas, 0).replace('pp', '%') + ' contra el anterior)' : ''}<br>EVA = NOPAT ${M(x.nopat, 2)} − WACC ${P(x.wacc, 2)} × capital ${M(x.K)} = <b>${MS(x.eva)}</b><br>EVA repetible = ${M(x.nopat_rep, 2)} − ${M(x.cargo, 2)} = <b>${MS(x.eva_rep)}</b><br><span style="color:${v('--c1')}">Tocá para abrir su EVA</span>`; } },
      xAxis: { type: 'category', data: S.map(x => x.id), ...X.x },
      yAxis: [{ type: 'value', name: 'venta, M USD', nameTextStyle: { fontSize: 10.5, color: v('--gris'), align: 'left' }, ...X.y },
              { type: 'value', name: 'EVA, M USD', nameTextStyle: { fontSize: 10.5, color: v('--gris'), align: 'right' }, ...X.y, splitLine: { show: false } }],
      series: [
        { name: 'Venta', type: 'bar', data: S.map(x => +x.ventas.toFixed(1)), barWidth: '52%', itemStyle: { color: v('--c7') },
          label: { show: true, position: 'top', fontSize: 10, color: v('--gris'), formatter: p => N0.format(p.value) } },
        { name: 'EVA', type: 'line', yAxisIndex: 1, data: S.map(x => +x.eva.toFixed(2)), symbolSize: 7, lineStyle: { width: 2.4, color: v('--c1') }, itemStyle: { color: v('--c1') },
          markLine: { silent: true, symbol: 'none', data: [{ yAxis: 0 }], lineStyle: { color: v('--tinta'), width: 1, type: 'solid' }, label: { show: false } } },
        { name: 'EVA repetible (sin la macro)', type: 'line', yAxisIndex: 1, data: S.map(x => +x.eva_rep.toFixed(2)), symbolSize: 6, lineStyle: { width: 2, type: 'dashed', color: v('--baja') }, itemStyle: { color: v('--baja') } }
      ]
    });
    ch.on('click', p => { const x = S[p.dataIndex]; if (x) elegir(x.id); });
  }

  // ------------------------------------------------------------------ el mecanismo (diagrama)
  function mecanismo(svg, d, tip) {
    const S = d.serie, a = S[0], b = S[S.length - 1], c = d.crecimiento, ac = d.acumulado;
    const fin = Object.fromEntries(c.financiamiento.map(f => [f.nombre, f]));
    const gratis = c.financiamiento.filter(f => f.costo === 0).reduce((s, f) => s + f.delta, 0);
    const out = [], INFO = {}, N = {};
    const caja = (id, x, y, w, h, t, val, sub, o = {}) => {
      N[id] = { x, y, w, h };
      out.push(`<g class="cv-n" data-id="${id}" style="cursor:default"><rect x="${x}" y="${y}" width="${w}" height="${h}" fill="var(--papel)" stroke="${o.punto ? 'var(--gris)' : o.fuerte ? 'var(--tinta)' : 'var(--regla)'}" stroke-width="${o.fuerte ? 1.6 : 1}" ${o.punto ? 'stroke-dasharray="4 3"' : ''}/>`
        + (o.marca ? `<rect x="${x}" y="${y - 1}" width="${w}" height="3" fill="${o.marca}"/>` : '')
        + `<text x="${x + 10}" y="${y + 17}" font-size="11.5" fill="var(--gris)">${E(t)}</text>`
        + `<text x="${x + 10}" y="${y + 40}" font-size="18" font-weight="700" fill="${o.color || 'var(--tinta)'}" style="font-variant-numeric:tabular-nums">${E(val)}</text>`
        + `<text x="${x + 10}" y="${y + 58}" font-size="10.5" fill="var(--gris)">${E(sub)}</text></g>`);
      INFO[id] = o.op;
    };
    const flecha = (p, o = {}) => out.push(`<path d="${p}" fill="none" stroke="${o.color || 'var(--gris)'}" stroke-width="${o.ancho || 1.2}" ${o.punto ? 'stroke-dasharray="5 4"' : ''} marker-end="url(#cv-pta${o.punto ? 'p' : ''})"/>`
      + (o.rot ? `<text x="${o.rx}" y="${o.ry}" font-size="10.5" font-style="italic" text-anchor="middle" fill="var(--gris)">${E(o.rot)}</text>` : ''));
    const bon = b.bonif, pctBon = b.nopat ? bon / b.nopat : null;
    // fila de arriba: el círculo virtuoso que se ve
    caja('prov', 20, 40, 220, 66, 'Proveedores financian', M(gratis + (fin['Proveedores con costo'] || {}).delta || 0), `del aumento del activo, ${a.id}→${b.id}`, { marca: 'var(--c1)', op: `Proveedores con costo +${M((fin['Proveedores con costo'] || {}).delta)} (al ${P((fin['Proveedores con costo'] || {}).costo, 2)} neto) + fuentes sin costo +${M(gratis)} (proveedores sin costo, tasa 0 y deudas del giro). Total del activo bruto: +${M(c.Kb)}.` });
    caja('credito', 320, 40, 220, 66, 'Más crédito y stock', M(c.Kb), `más activo operativo bruto (${a.id}→${b.id})`, { op: `Activo operativo bruto ${M(a.Kb)} → ${M(b.Kb)}: clientes, cheques, stock, bienes de uso y caja. Días de capital neto: ${N0.format(a.dias_capital)} → ${N0.format(b.dias_capital)}.` });
    caja('venta', 620, 40, 220, 66, 'Más venta', '×' + N2.format(c.ventas_x), `${M(a.ventas)} → ${M(b.ventas)}`, { marca: 'var(--c1)', op: `Venta ${a.id} ${M(a.ventas)} → ${b.id} ${M(b.ventas)}: ${P(c.ventas_x - 1, 0)} más.` });
    caja('rebate', 920, 40, 260, 66, 'Rebates y macro', M(ac.macro) + ' + bonif.', 'rentas de la macro acumuladas + rebates por volumen', { op: `Macro acumulada ${a.id}–${b.id}: ${M(ac.macro)} de NOPAT (tenencia, remedición, licuación, intereses en pesos). Servicios y bonificaciones en el ${b.id}: ${M(bon, 2)} de NOPAT${pctBon != null ? ' (' + P(pctBon, 0) + ' del NOPAT)' : ''}.` });
    caja('ganancia', 920, 180, 260, 66, 'Ganancia contable', M(ac.nopat), `NOPAT acumulado; positivo en ${S.filter(x => x.nopat > 0).length} de ${S.length} ejercicios`, { fuerte: true, color: 'var(--sube)', op: `NOPAT acumulado ${a.id}–${b.id}: ${M(ac.nopat)}. La contabilidad no cobra el costo del patrimonio: se ve ganancia.` });
    caja('decision', 470, 180, 300, 66, 'Decisión de crecer', 'ciclo', 'resultado contable positivo y financiación de terceros', { fuerte: true, op: 'El resultado contable y la financiación de proveedores y bancos sostienen el ciclo de crecimiento. El costo del capital se mide abajo.' });
    // fila de abajo: el costo del capital y el EVA
    caja('cargo', 920, 320, 260, 66, 'Costo del capital', M(ac.cargo), `cargo acumulado: dueño ${M(ac.cargo_pn)} + intereses ${M(ac.intereses)}`, { punto: true, op: `Cargo por el capital acumulado = Σ WACC × capital = ${M(ac.cargo)}: patrimonio al Ke ${M(ac.cargo_pn)} + intereses netos de bancos y proveedores ${M(ac.intereses)}.` });
    caja('eva', 470, 320, 300, 66, 'EVA del negocio, sin la macro', MS(ac.eva_rep, 1), `con la macro ${MS(ac.eva, 1)} · ${a.id}–${b.id}`, { punto: true, color: 'var(--baja)', marca: 'var(--baja)', op: `EVA repetible acumulado = NOPAT repetible ${M(ac.nopat_rep)} − cargo ${M(ac.cargo)} = ${MS(ac.eva_rep, 1)}. Con la macro: ${M(ac.nopat)} − ${M(ac.cargo)} = ${MS(ac.eva, 1)}.` });
    caja('ronic', 20, 320, 300, 66, 'Lo que rindió el capital nuevo', P(c.ronic), `RONIC contra WACC ${P(c.wacc_prom)} · repetible ${P(c.ronic_rep)}`, { punto: true, color: 'var(--baja)', op: `RONIC = ΔNOPAT ${M(c.nopat, 2)} ÷ Δcapital ${M(c.K)} = ${P(c.ronic)}; repetible ${M(c.nopat_rep, 2)} ÷ ${M(c.K)} = ${P(c.ronic_rep)}. WACC promedio pesado por capital: ${P(c.wacc_prom)}.` });
    flecha('M240,73 H316', { rot: 'financian', rx: 278, ry: 66 });
    flecha('M540,73 H616', { rot: 'permiten vender', rx: 578, ry: 66 });
    flecha('M840,73 H916', { rot: 'generan', rx: 878, ry: 66 });
    flecha('M1050,106 V176');
    flecha('M920,213 H774', { rot: 'convence', rx: 846, ry: 206, ancho: 1.6, color: 'var(--tinta)' });
    flecha('M470,213 H130 V110', { rot: 'pide más crédito', rx: 300, ry: 206, ancho: 1.6, color: 'var(--tinta)' });
    flecha('M1050,246 V316', { punto: true, rot: 'pero el capital cuesta', rx: 1120, ry: 288 });
    flecha('M920,353 H774', { punto: true, rot: 'se resta', rx: 846, ry: 346 });
    flecha('M470,353 H324', { punto: true, rot: 'explica', rx: 396, ry: 346 });
    flecha('M620,246 V316', { punto: true, color: 'var(--baja)', rot: 'se compara con', rx: 690, ry: 288 });
    svg.innerHTML = `<defs><marker id="cv-pta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="var(--gris)"/></marker>
      <marker id="cv-ptap" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="var(--gris)"/></marker></defs>
      <text x="20" y="22" font-size="11.5" font-weight="700" letter-spacing=".08em" fill="var(--tinta)">LO QUE SE VE</text>
      <text x="20" y="300" font-size="11.5" font-weight="700" letter-spacing=".08em" fill="var(--gris)">CON EL COSTO DEL CAPITAL</text>
      <line x1="20" y1="282" x2="1180" y2="282" stroke="var(--grilla)"/>` + out.join('');
    svg.querySelectorAll('.cv-n').forEach(g => {
      g.addEventListener('mousemove', ev => { tip.innerHTML = E(INFO[g.dataset.id] || ''); tip.style.display = 'block'; tip.style.left = Math.min(ev.clientX + 14, innerWidth - tip.offsetWidth - 8) + 'px'; tip.style.top = (ev.clientY + 14) + 'px'; });
      g.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
    });
  }

  // ------------------------------------------------------------------ las razones
  function razones(el, d) {
    el.innerHTML = `<ol style="list-style:none;padding:0;margin:0;max-width:1080px">${d.razones.map((r, k) => `
      <li style="display:grid;grid-template-columns:44px 1fr;gap:0 14px;padding:14px 0;border-top:${k ? '1px solid var(--grilla)' : '2px solid var(--tinta)'}">
        <div style="font-family:var(--serif);font-size:30px;line-height:1;color:${r.id === 'ronic' ? 'var(--baja)' : 'var(--c1)'}">${k + 1}</div>
        <div><div style="font-family:var(--serif);font-size:19px;font-weight:700;margin-bottom:4px">${E(r.titulo)}</div>
          <div style="font-size:14px;margin-bottom:3px;font-variant-numeric:tabular-nums"><b>${E(r.dato)}</b></div>
          <div class="nota" style="margin:0">${E(r.porque)}</div></div></li>`).join('')}</ol>`;
  }

  // ------------------------------------------------------------------ capital contra NOPAT
  function dispersion(el, d, elegir) {
    const v = css(), S = d.serie, w = d.crecimiento.wacc_prom, ch = iniciar(el), X = ejes(v);
    const kmax = Math.ceil(Math.max(...S.map(x => x.K)) / 5) * 5 + 5;
    ch.setOption({
      animation: false, grid: { left: 44, right: 22, top: 18, bottom: 40 },
      tooltip: { trigger: 'item', formatter: p => { if (p.seriesIndex > 1) return `Vara: WACC promedio ${P(w)} × capital`; const x = S[p.dataIndex], n = p.seriesIndex === 0 ? x.nopat : x.nopat_rep;
        return `<b>${x.id}</b> · ${p.seriesIndex === 0 ? 'NOPAT total' : 'NOPAT repetible'}<br>capital ${M(x.K)} · NOPAT ${M(n, 2)}<br>hacía falta WACC ${P(x.wacc, 2)} × ${M(x.K)} = ${M(x.cargo, 2)}<br>diferencia = <b>${MS(n - x.cargo)}</b>`; } },
      xAxis: { type: 'value', name: 'capital empleado, M USD', nameLocation: 'middle', nameGap: 26, nameTextStyle: { fontSize: 10.5, color: v('--gris') }, min: 0, max: kmax, ...X.y, splitLine: { show: false }, axisLine: { lineStyle: { color: v('--gris2') } } },
      yAxis: { type: 'value', ...X.y },
      series: [
        { name: 'NOPAT', type: 'scatter', data: S.map(x => [x.K, +x.nopat.toFixed(2)]), symbolSize: 10, itemStyle: { color: v('--c1') },
          label: { show: true, position: 'right', fontSize: 10, color: v('--gris'), formatter: p => S[p.dataIndex].id } },
        { name: 'NOPAT repetible', type: 'scatter', data: S.map(x => [x.K, +x.nopat_rep.toFixed(2)]), symbolSize: 8, itemStyle: { color: v('--papel'), borderColor: v('--c1'), borderWidth: 1.5 } },
        { name: 'vara', type: 'line', data: [[0, 0], [kmax, +(w * kmax).toFixed(3)]], symbol: 'none', lineStyle: { color: v('--baja'), width: 1.4 },
          endLabel: { show: true, formatter: 'WACC ' + P(w), color: v('--baja'), fontSize: 10.5 }, markLine: { silent: true, symbol: 'none', data: [{ yAxis: 0 }], lineStyle: { color: v('--tinta'), width: 1, type: 'solid' }, label: { show: false } } }
      ]
    });
    ch.on('click', p => { if (p.seriesIndex < 2) elegir(S[p.dataIndex].id); });
  }

  function ronic(el, d, elegir) {
    const v = css(), S = d.serie, ch = iniciar(el), X = ejes(v);
    const lim = x => ok(x) ? +(Math.max(-60, Math.min(60, x * 100))).toFixed(1) : null;   // recorte visual: el globo da el valor real
    ch.setOption({
      animation: false, grid: { left: 44, right: 18, top: 30, bottom: 30 },
      legend: { top: 0, left: 0, itemWidth: 14, textStyle: { fontSize: 11.5, color: v('--tinta') } },
      tooltip: { trigger: 'axis', formatter: ps => { const k = ps[0].dataIndex, x = S[k], a3 = S[k - 3];
        return `<b>${x.id}</b><br>${a3 && ok(x.ronic3) ? `RONIC = (NOPAT ${M(x.nopat, 2)} − ${M(a3.nopat, 2)}) ÷ (capital ${M(x.K)} − ${M(a3.K)}) = <b>${P(x.ronic3)}</b><br>repetible ${P(x.ronic3_rep)}` : 'sin RONIC a tres años'}<br>WACC ${P(x.wacc, 2)}`; } },
      xAxis: { type: 'category', data: S.map(x => x.id), ...X.x },
      yAxis: { type: 'value', min: -60, max: 60, axisLabel: { fontSize: 10.5, color: v('--gris'), formatter: '{value} %' }, splitLine: { lineStyle: { color: v('--grilla') } } },
      series: [
        { name: 'RONIC 3 años', type: 'bar', data: S.map(x => lim(x.ronic3)), barWidth: '46%', itemStyle: { color: p => (S[p.dataIndex].ronic3 || 0) >= S[p.dataIndex].wacc ? v('--c1') : v('--c7') } },
        { name: 'RONIC repetible', type: 'line', data: S.map(x => lim(x.ronic3_rep)), symbolSize: 5, lineStyle: { width: 1.5, type: 'dashed', color: v('--c5') }, itemStyle: { color: v('--c5') } },
        { name: 'WACC', type: 'line', data: S.map(x => +(x.wacc * 100).toFixed(2)), symbol: 'none', lineStyle: { width: 2, color: v('--baja') } }
      ]
    });
    ch.on('click', p => { const x = S[p.dataIndex]; if (x) elegir(x.id); });
  }

  // ------------------------------------------------------------------ quién financió (cascada)
  function financiamiento(el, d) {
    const v = css(), S = d.serie, a = S[0], b = S[S.length - 1], F = d.crecimiento.financiamiento, ch = iniciar(el), X = ejes(v);
    const pasos = [{ n: 'Activo bruto ' + a.id, v: a.Kb, tot: true }].concat(F.map(f => ({ n: f.nombre, v: f.delta, f }))).concat([{ n: 'Activo bruto ' + b.id, v: b.Kb, tot: true }]);
    let acum = 0; const base = [], alto = [], col = [];
    pasos.forEach(p => {
      if (p.tot) { base.push(0); alto.push(+p.v.toFixed(2)); col.push(v('--c4')); acum = p.v; return; }
      const ini = p.v >= 0 ? acum : acum + p.v; base.push(+ini.toFixed(2)); alto.push(+Math.abs(p.v).toFixed(2));
      col.push(p.v < 0 ? v('--baja') : p.f.costo === 0 ? v('--sube') : v('--c1')); acum += p.v;
    });
    ch.setOption({
      animation: false, grid: { left: 44, right: 18, top: 16, bottom: 58 },
      tooltip: { trigger: 'item', formatter: q => { const p = pasos[q.dataIndex];
        if (p.tot) return `<b>${E(p.n)}</b><br>${M(p.v)}: clientes, cheques, stock, bienes de uso, caja, otros e IVA (promedio de 12 meses)`;
        return `<b>${E(p.n)}</b><br>${b.id} − ${a.id} = <b>${MS(p.v, 1)}</b> (${P(p.f.parte, 0)} del aumento)<br>costo neto ${p.f.costo === 0 ? '0 %' : P(p.f.costo, 2)}${p.n === 'Patrimonio operativo' ? ' (Ke)' : ' después de impuestos'}`; } },
      xAxis: { type: 'category', data: pasos.map(p => p.n), ...X.x, axisLabel: { fontSize: 10, color: v('--gris'), interval: 0, width: 92, overflow: 'break' } },
      yAxis: { type: 'value', ...X.y },
      series: [{ type: 'bar', stack: 'c', data: base, itemStyle: { color: 'transparent' }, silent: true, tooltip: { show: false } },
               { type: 'bar', stack: 'c', data: alto.map((h, k) => ({ value: h, itemStyle: { color: col[k] } })), barWidth: '56%',
                 label: { show: true, position: 'top', fontSize: 10.5, color: v('--tinta'), formatter: q => { const p = pasos[q.dataIndex]; return p.tot ? N1.format(p.v) : (p.v >= 0 ? '+' : '−') + N1.format(Math.abs(p.v)); } } }]
    });
  }

  // ------------------------------------------------------------------ el EVA de un ejercicio, en siete maneras
  function evaPanel(app, d) {
    const v = css(), x = d.serie.find(s => s.id === SEL), m = x.metodos.find(z => z.id === MET) || x.metodos[0];
    app.querySelector('#cv-sel').value = SEL;
    app.querySelectorAll('#cv-met button').forEach(bt => bt.classList.toggle('act', bt.dataset.v === m.id));
    app.querySelector('#cv-eva-t').textContent = `${x.id}: el EVA da ${MS(x.eva)} se lo calcule como se lo calcule (repetible ${MS(x.eva_rep)})`;
    const vals = x.metodos.map(z => z.valor).filter(ok);
    const el = app.querySelector('#cv-eva');
    el.innerHTML = `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(340px,100%),1fr));gap:0 32px;border-top:2px solid var(--tinta);padding-top:12px">
      <div>
        <div class="sobre" style="margin:0">Manera ${x.metodos.indexOf(m) + 1} de 7 · ${E(m.nombre)}</div>
        <div style="font-family:var(--serif);font-size:22px;margin:6px 0 4px">${E(m.formula)}</div>
        <div style="font-size:14px;font-variant-numeric:tabular-nums;color:var(--tinta2)">${E(m.op)}</div>
        <div style="font-family:var(--serif);font-size:40px;margin:8px 0;color:${(m.valor || 0) >= 0 ? 'var(--sube)' : 'var(--baja)'}">${ok(m.valor) ? MS(m.valor, 3) : '–'}</div>
        <p class="nota" style="margin:0 0 10px">${E(m.lectura)}</p>
        <table class="t" style="width:100%"><thead><tr><th style="text-align:left">Manera</th><th>EVA ${x.id}</th></tr></thead><tbody>
          ${x.metodos.map((z, k) => `<tr data-m="${z.id}" style="cursor:pointer${z.id === m.id ? ';font-weight:700' : ''}"><td style="text-align:left">${k + 1}. ${E(z.nombre)}</td><td>${ok(z.valor) ? MS(z.valor, 3) : 'sin ROE'}</td></tr>`).join('')}
        </tbody></table>
        <p class="nota">${vals.length && Math.max(...vals) - Math.min(...vals) < 1e-6 ? '✓ Las ' + vals.length + ' maneras con dato dan el mismo número.' : '✗ Las maneras no coinciden: revisar.'}</p>
      </div>
      <div><div id="cv-eva-g" style="height:360px"></div><p class="nota" id="cv-eva-n"></p></div></div>`;
    el.querySelectorAll('tr[data-m]').forEach(tr => tr.onclick = () => { MET = tr.dataset.m; evaPanel(app, d); });
    dibujarMetodo(el.querySelector('#cv-eva-g'), el.querySelector('#cv-eva-n'), x, m.id, v);
  }

  function dibujarMetodo(g, nota, x, id, v) {
    const ch = iniciar(g), X = ejes(v);
    const cascada = (pasos, sub) => {
      let acum = 0; const base = [], alto = [], col = [];
      pasos.forEach(p => {
        if (p.tot) { base.push(Math.min(0, p.v)); alto.push(Math.abs(p.v)); col.push(p.v >= 0 ? v('--c1') : v('--baja')); acum = p.v; return; }
        const fin = acum + p.v, lo = Math.min(acum, fin); base.push(lo); alto.push(Math.abs(p.v)); col.push(p.v >= 0 ? v('--c3') : v('--c5')); acum = fin;
      });
      // barras flotantes con base negativa: se dibujan con [desde, hasta]
      // lectura dinámica (etiquetas.js): de dónde parte, a dónde llega y el paso que más pesa
      const mov = pasos.filter(p => !p.tot), mas = mov.filter(p => p.v > 0).sort((a, b) => b.v - a.v)[0], men = mov.filter(p => p.v < 0).sort((a, b) => a.v - b.v)[0];
      const lectura = pasos.length > 1 ? `De <b>${E(pasos[0].n)}</b> (${MS(pasos[0].v)}) a <b>${E(pasos[pasos.length - 1].n)}</b> (<b>${MS(pasos[pasos.length - 1].v)}</b>).` +
        (mas ? ` El mayor aporte es ${E(mas.n)}: ${MS(mas.v)}.` : '') + (men ? ` La mayor resta es <b>${E(men.n)}</b>: ${MS(men.v)}.` : '') : '';
      ch.setOption({
        etq: { lectura },
        animation: false, grid: { left: 46, right: 12, top: 18, bottom: 104 },
        tooltip: { trigger: 'item', formatter: q => `<b>${E(pasos[q.dataIndex].n)}</b><br>${E(pasos[q.dataIndex].op || '')}` },
        xAxis: { type: 'category', data: pasos.map(p => p.n), ...X.x, axisLabel: { fontSize: 9.5, color: v('--gris'), interval: 0, rotate: 40, width: 120, overflow: 'truncate' } },
        yAxis: { type: 'value', ...X.y },
        series: [{ type: 'custom', renderItem: (pr, api) => {
          const k = api.value(0), y0 = api.coord([k, base[k]]), y1 = api.coord([k, base[k] + alto[k]]), w = api.size([1, 0])[0] * 0.56;
          return { type: 'rect', shape: { x: y0[0] - w / 2, y: y1[1], width: w, height: Math.max(1, y0[1] - y1[1]) }, style: { fill: col[k] } };
        }, data: pasos.map((p, k) => [k, p.v]), encode: { x: 0, y: 1 },
          label: { show: false } },
        { type: 'scatter', symbolSize: 0, data: pasos.map((p, k) => [k, base[k] + alto[k]]), label: { show: true, position: 'top', fontSize: 10, color: v('--tinta'), formatter: q => (pasos[q.dataIndex].tot ? '' : pasos[q.dataIndex].v >= 0 ? '+' : '−') + N2.format(Math.abs(pasos[q.dataIndex].v)) }, tooltip: { show: false } }]
      });
      nota.textContent = sub;
    };
    const barras = (items, sub) => {
      ch.setOption({
        animation: false, grid: { left: 46, right: 12, top: 26, bottom: 40 },
        tooltip: { trigger: 'item', formatter: q => `<b>${E(items[q.dataIndex].n)}</b><br>${E(items[q.dataIndex].op)}` },
        xAxis: { type: 'category', data: items.map(i => i.n), ...X.x, axisLabel: { fontSize: 10.5, color: v('--gris'), interval: 0 } },
        yAxis: { type: 'value', ...X.y, axisLabel: { fontSize: 10.5, color: v('--gris'), formatter: '{value} %' } },
        series: [{ type: 'bar', barWidth: '42%', data: items.map(i => ({ value: +(i.v * 100).toFixed(2), itemStyle: { color: v(i.c) } })),
          label: { show: true, position: 'top', fontSize: 11, color: v('--tinta'), formatter: q => P(items[q.dataIndex].v, 2) } }]
      });
      nota.textContent = sub;
    };
    const K = x.K;
    if (id === 'm1') cascada([{ n: 'NOPAT', v: x.nopat, tot: true, op: 'resultado operativo después de impuestos = ' + M(x.nopat, 3) },
      { n: 'Cargo por el capital', v: -x.cargo, op: `WACC ${P(x.wacc, 2)} × capital ${M(K, 2)} = ${M(x.cargo, 3)}` },
      { n: 'EVA', v: x.eva, tot: true, op: `${M(x.nopat, 3)} − ${M(x.cargo, 3)} = ${MS(x.eva, 3)}` }], 'Cascada M USD del ejercicio. El cargo es el WACC por el capital empleado promedio de 12 meses.');
    else if (id === 'm2') barras([{ n: 'ROIC', v: x.roic, c: '--c1', op: `NOPAT ${M(x.nopat, 3)} ÷ capital ${M(K, 2)}` }, { n: 'WACC', v: x.wacc, c: '--baja', op: 'costo promedio de las fuentes con costo, sobre el capital empleado' }],
      `Spread ${PP(x.roic - x.wacc, 2)} × capital ${M(K, 2)} = ${MS(x.eva, 3)}. Con spread negativo, más capital es más pérdida.`);
    else if (id === 'm3') barras([{ n: 'Margen NOPAT', v: x.margen, c: '--c1', op: `NOPAT ${M(x.nopat, 3)} ÷ venta ${M(x.ventas)}` },
      { n: 'WACC ÷ rotación', v: x.wacc / x.rotacion, c: '--baja', op: `WACC ${P(x.wacc, 2)} ÷ rotación ${N2.format(x.rotacion)} (venta ÷ capital): lo que cuesta el capital por cada dólar vendido` }],
      `(${P(x.margen, 2)} − ${P(x.wacc / x.rotacion, 2)}) × venta ${M(x.ventas)} = ${MS(x.eva, 3)}. Compara lo que deja cada dólar vendido con lo que cuesta el capital que ese dólar necesita.`);
    else if (id === 'm4') { if (ok(x.roe)) barras([{ n: 'ROE económico', v: x.roe, c: '--c1', op: '(NOPAT − intereses netos) ÷ patrimonio operativo' }, { n: 'Ke', v: x.ke, c: '--baja', op: 'Rf + EMBI + prima del negocio + prima financiera + tamaño + iliquidez' }, { n: 'Costo neto de la deuda', v: x.kd_neto, c: '--c4', op: 'interés de bancos y proveedores con costo × (1 − 35 %) ÷ deuda con costo' }],
      `(${P(x.roe, 2)} − ${P(x.ke, 2)}) × patrimonio operativo ${M(x.pnop, 2)} = ${MS(x.eva, 3)}. El ROE le gana a la deuda (la palanca suma) pero no al Ke.`);
      else { ch.clear(); nota.textContent = `En el ${x.id} el patrimonio operativo es ${M(x.pnop, 2)}: la deuda financiaba más que todo el negocio y no hay ROE. El EVA se lee en dólares con las otras maneras.`; } }
    else if (id === 'm5') barras([{ n: 'ROA operativo', v: x.roa, c: '--c1', op: `NOPAT ÷ usos brutos ${M(x.Kb, 2)}` }, { n: 'WACC bruto', v: x.wacc_b, c: '--baja', op: 'cargo ÷ usos brutos: las fuentes sin costo entran al 0 %' }],
      `(${P(x.roa, 2)} − ${P(x.wacc_b, 2)}) × usos brutos ${M(x.Kb, 2)} = ${MS(x.eva, 3)}. Misma cuenta, con el activo completo.`);
    else if (id === 'm6') cascada([{ n: 'EVA repetible', v: x.eva_rep, tot: true, op: `NOPAT repetible ${M(x.nopat_rep, 3)} − cargo ${M(x.cargo, 3)}` },
      { n: 'Macro', v: x.macro, op: 'tenencia + remedición + licuación + intereses en pesos − provisión de rebates, después de impuestos' },
      { n: 'EVA', v: x.eva, tot: true, op: `${MS(x.eva_rep, 3)} + ${MS(x.macro, 3)}` }], 'Cascada M USD. Lo que el negocio puede repetir más lo que puso (o sacó) la macro.');
    else if (id === 'm7') cascada([...x.causas.map(c => ({ n: c.nombre.replace(' (TC real de EJ26)', ''), v: c.nopat, op: `${c.grupo === 'rep' ? 'repetible' : 'macro'}: ${MS(c.nopat, 3)} después de impuestos` })),
      { n: 'Intereses bancos', v: -x.cargo_b, op: `interés de la cartera × (1 − 35 %) = ${M(x.cargo_b, 3)}` },
      { n: 'Intereses proveedores', v: -x.cargo_p, op: `proveedores con costo × tasa × (1 − 35 %) = ${M(x.cargo_p, 3)}` },
      { n: 'Costo del dueño', v: -x.cargo_pn, op: ok(x.ke) ? `patrimonio operativo ${M(x.pnop, 2)} × Ke ${P(x.ke, 2)} = ${M(x.cargo_pn, 3)}` : 'patrimonio operativo negativo: sin cargo' },
      { n: 'EVA', v: x.eva, tot: true, op: MS(x.eva, 3) }], 'Cascada M USD, después de impuestos: verde azulado suma, ciruela resta. Cada fuente cobra su parte.');
  }

  // ------------------------------------------------------------------ el WACC
  function wacc(app, d, elegir) {
    const v = css(), S = d.serie, X = ejes(v);
    const mx = S.reduce((p, x) => x.wacc > p.wacc ? x : p), mn = S.reduce((p, x) => x.wacc < p.wacc ? x : p);
    const kmx = S.filter(x => ok(x.ke)).reduce((p, x) => x.ke > p.ke ? x : p);
    app.querySelector('#cv-wacc-t').textContent = `El WACC fue de ${P(mn.wacc)} (${mn.id}) a ${P(mx.wacc)} (${mx.id}); el Ke llegó a ${P(kmx.ke, 0)} en el ${kmx.id}, con un patrimonio operativo de ${P(kmx.w_pn, 0)} del capital`;
    const pc = a => a.map(z => ok(z) ? +(z * 100).toFixed(2) : null);
    const lin = (n, data, col, o = {}) => ({ name: n, type: 'line', data: pc(data), symbolSize: o.s || 4, connectNulls: false, lineStyle: { width: o.w || 1.8, color: v(col), type: o.t || 'solid' }, itemStyle: { color: v(col) } });
    const tipS = ps => { const x = S[ps[0].dataIndex]; return `<b>${x.id}</b><br>` + ps.map(p => `${p.marker}${p.seriesName}: ${ok(p.value) ? N2.format(p.value) + ' %' : '–'}`).join('<br>') + `<br><span style="color:${v('--gris')}">WACC = (PN ${M(Math.max(x.pnop, 0), 2)} × Ke + intereses netos ${M(x.cargo_b + x.cargo_p, 3)}) ÷ capital ${M(x.K, 2)}</span>`; };
    const c1 = iniciar(app.querySelector('#cv-wacc'));
    c1.setOption({ animation: false, grid: { left: 44, right: 18, top: 34, bottom: 30 }, legend: { top: 0, left: 0, itemWidth: 14, textStyle: { fontSize: 11, color: v('--tinta') } },
      tooltip: { trigger: 'axis', formatter: tipS }, xAxis: { type: 'category', data: S.map(x => x.id), ...X.x }, yAxis: { type: 'value', max: 60, ...X.y, axisLabel: { fontSize: 10.5, color: v('--gris'), formatter: '{value} %' } },
      series: [lin('ROIC', S.map(x => x.roic), '--c1', { w: 2.4, s: 6 }), lin('ROIC repetible', S.map(x => x.roic_rep), '--c1', { t: 'dashed' }), lin('WACC', S.map(x => x.wacc), '--baja', { w: 2.4, s: 6 }),
               lin('Ke', S.map(x => x.ke), '--tinta'), lin('Costo neto de la deuda', S.map(x => x.kd_neto), '--c4')] });
    c1.on('click', p => elegir(S[p.dataIndex].id));
    const c2 = iniciar(app.querySelector('#cv-ke'));
    c2.setOption({ animation: false, grid: { left: 44, right: 18, top: 34, bottom: 30 }, legend: { top: 0, left: 0, itemWidth: 14, textStyle: { fontSize: 11, color: v('--tinta') } },
      tooltip: { trigger: 'axis', formatter: ps => { const x = S[ps[0].dataIndex]; return `<b>${x.id}</b><br>` + (ok(x.ke) ? `Ke ${P(x.ke, 2)} = Rf ${P(x.rf, 2)} + EMBI ${P(x.embi, 2)} + negocio ${P(x.p_neg, 2)} + deuda ${P(x.p_fin, 2)} (D/PN ${N2.format(x.de)}) + tamaño e iliquidez ${P(x.primas, 0)}` : 'patrimonio operativo negativo: sin Ke'); } },
      xAxis: { type: 'category', data: S.map(x => x.id), ...X.x }, yAxis: { type: 'value', ...X.y, axisLabel: { fontSize: 10.5, color: v('--gris'), formatter: '{value} %' } },
      series: [lin('Riesgo país (EMBI)', S.map(x => x.embi), '--baja', { w: 2.2 }), lin('Prima por la deuda', S.map(x => ok(x.ke) ? x.p_fin : null), '--c5', { w: 2.2 }),
               lin('Prima del negocio', S.map(x => x.p_neg), '--c3'), lin('Tasa libre de riesgo', S.map(x => x.rf), '--c4'), lin('Tamaño e iliquidez', S.map(x => x.primas), '--gris2', { t: 'dashed' })] });
    const c3 = iniciar(app.querySelector('#cv-pesos'));
    c3.setOption({ animation: false, grid: { left: 44, right: 18, top: 34, bottom: 30 }, legend: { top: 0, left: 0, itemWidth: 14, textStyle: { fontSize: 11, color: v('--tinta') } },
      tooltip: { trigger: 'axis', formatter: ps => { const x = S[ps[0].dataIndex]; return `<b>${x.id}</b> · capital ${M(x.K, 2)}<br>patrimonio ${M(Math.max(x.pnop, 0), 2)} (${P(x.w_pn, 0)})<br>bancos con costo ${M(x.bc, 2)} (${P(x.w_bc, 0)})<br>proveedores con costo ${M(x.pc, 2)} (${P(x.w_pc, 0)})`; } },
      xAxis: { type: 'category', data: S.map(x => x.id), ...X.x }, yAxis: { type: 'value', ...X.y, axisLabel: { fontSize: 10.5, color: v('--gris'), formatter: '{value} %' } },
      series: [lin('Patrimonio operativo', S.map(x => x.w_pn), '--tinta', { w: 2.4, s: 6 }), lin('Proveedores con costo', S.map(x => x.w_pc), '--c1', { w: 2 }), lin('Bancos con costo', S.map(x => x.w_bc), '--c4', { w: 2 })] });
  }

  // resalta el ejercicio elegido en el gráfico de venta
  function marcar(app, d) {
    const el = app.querySelector('#cv-venta'), ch = el && echarts.getInstanceByDom(el); if (!ch) return;
    const k = d.serie.findIndex(x => x.id === SEL), v = css();
    ch.setOption({ series: [{ data: d.serie.map((x, i) => ({ value: +x.ventas.toFixed(1), itemStyle: { color: i === k ? v('--c4') : v('--c7') } })) }] });
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['crecimiento-valor', 'Crecimiento y valor', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-porque', 'Valor', [['crecimiento-valor', 'Crecimiento y valor']]]);
})();
