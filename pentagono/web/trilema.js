/* DESAB · Motor UI del Trilema de Valor Corporativo (Rentabilidad EVA · Liquidez FCFF/FCFE/FCFD · Solvencia Merton EM)
   + Simulador Acoplado en vivo + Consultor RAG (e:\LECTURA OBLIGADA) */
window.T = (function () {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const fmtM = v => (v == null || isNaN(v)) ? '–' : (v < 0 ? '−' : '') + 'USD ' + Math.abs(v).toFixed(2).replace('.', ',') + ' M';
  const fmtMs = v => (v == null || isNaN(v)) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + 'USD ' + Math.abs(v).toFixed(2).replace('.', ',') + ' M';
  const fmtP = v => (v == null || isNaN(v)) ? '–' : (v * 100).toFixed(1).replace('.', ',') + ' %';
  const fmtP2 = v => (v == null || isNaN(v)) ? '–' : (v * 100).toFixed(2).replace('.', ',') + ' %';
  const fmtPP = v => (v == null || isNaN(v)) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v * 100).toFixed(2).replace('.', ',') + ' pp';
  const fmtN = (v, d = 2) => (v == null || isNaN(v)) ? '–' : Number(v).toFixed(d).replace('.', ',');
  const sgn = v => v > 0 ? 'pos' : v < 0 ? 'neg' : '';

  let _cache = null;
  async function cargar() {
    if (_cache) return _cache;
    const r = await fetch('/api/pentagono/trilema', { credentials: 'same-origin' });
    const j = await r.json();
    if (!r.ok || j.error) throw new Error(j.error || 'Error al cargar Trilema');
    _cache = j;
    return j;
  }

  /* Estilo "The Economist · Graphic Detail" para todos los gráficos ECharts */
  const ECO_TIP = {
    backgroundColor: '#FFFFFF', borderColor: '#121212', borderWidth: 1, borderRadius: 0,
    padding: [8, 12], textStyle: { color: '#121212', fontFamily: 'IBM Plex Sans, sans-serif', fontSize: 12 },
    extraCssText: 'box-shadow: 0 4px 16px rgba(0,0,0,0.08)'
  };
  const ECO_Y = (extra = {}) => Object.assign({
    type: 'value', position: 'right',
    axisLine: { show: false }, axisTick: { show: false },
    axisLabel: { color: '#555555', fontFamily: 'IBM Plex Sans, sans-serif', fontSize: 11.5 },
    splitLine: { lineStyle: { color: '#E2DFD9', width: 1 } }
  }, extra);
  const ECO_X = (data, extra = {}) => Object.assign({
    type: 'category', data,
    axisLine: { lineStyle: { color: '#121212', width: 1.2 } },
    axisTick: { show: true, length: 4, lineStyle: { color: '#121212' } },
    axisLabel: { color: '#333333', fontFamily: 'IBM Plex Sans, sans-serif', fontSize: 11.5 },
    splitLine: { show: false }
  }, extra);
  const ECO_LEG = {
    left: 0, top: 0, itemWidth: 14, itemHeight: 3, itemGap: 16,
    textStyle: { color: '#333333', fontFamily: 'IBM Plex Sans, sans-serif', fontSize: 12 }
  };

  function chart(sel, opt) {
    const el = typeof sel === 'string' ? $(sel) : sel;
    if (!el || !window.echarts) return null;
    const prev = echarts.getInstanceByDom(el);
    if (prev) prev.dispose();
    const inst = echarts.init(el);
    if (opt.tooltip) opt.tooltip = Object.assign({}, ECO_TIP, opt.tooltip);
    inst.setOption(opt);
    window.addEventListener('resize', () => inst && !inst.isDisposed() && inst.resize());
    return inst;
  }

  /* ------------------------------------------------------------------ Banda 3 Pilares para Portada */
  async function bandaPortada(container) {
    try {
      const D = await cargar();
      const r = D.resumen_actual;
      const ma = r.merton_agro, mb = r.merton_banco;
      const p5 = D.prospectivo_5a;
      const evSem = r.eva_12m >= 0 ? 'ok' : 'no';
      const liqSem = r.fcff_ej >= 0 ? 'ok' : 'no';
      const solSem = ma.sem;
      container.innerHTML = `
        <div class="sobre" style="margin-top:4px">El Trilema del Valor · Equilibrio Rentabilidad · Liquidez · Solvencia</div>
        <div class="tri-banda">
          <div class="tri-card rent" data-ir="#/pentagono">
            <div class="tc-kicker"><span>I · Rentabilidad Económica (EVA)</span><span class="badge ${evSem}">${r.eva_12m >= 0 ? 'Crea valor' : 'Destruye valor'}</span></div>
            <div class="tc-val ${sgn(r.eva_12m)}">${fmtMs(r.eva_12m)}</div>
            <div class="tc-sub">Spread 12m <b>${fmtPP(r.spread_12m)}</b> (ROIC repetible ${fmtP(r.roic_rep_12m)} vs WACC ${fmtP(r.wacc_12m)}).</div>
            <div class="tc-foot"><span>EVA repetible: <b>${fmtMs(r.eva_rep_12m)}</b></span><span>Abrir Pentágono →</span></div>
          </div>
          <div class="tri-card liq" data-ir="#/flujos">
            <div class="tc-kicker"><span>II · Liquidez Estructural (3 Flujos)</span><span class="badge ${liqSem}">FCFF = FCFE + FCFD</span></div>
            <div class="tc-val ${sgn(r.fcff_ej)}">${fmtM(r.fcff_ej)}</div>
            <div class="tc-sub">EJ${D.ultimo_ej}: FCFE <b>${fmtM(r.fcfe_ej)}</b> · FCFD d/imp <b>${fmtM(r.fcfd_ej)}</b> · Escudo fiscal ${fmtM(r.escudo_fiscal_ej)}.</div>
            <div class="tc-foot"><span>Brecha crecimiento g−g*: <b>${fmtPP(r.brecha_g)}</b></span><span>Abrir 3 Flujos →</span></div>
          </div>
          <div class="tri-card solv" data-ir="#/merton">
            <div class="tc-kicker"><span>III · Solvencia Estructural (Merton EM)</span><span class="badge ${solSem}">Rating ${esc(ma.rating)} · Z″ ${fmtN(r.z2)}</span></div>
            <div class="tc-val">${fmtP2(ma.pd)} <span style="font-size:15px;font-weight:400;color:var(--gris)">PD 1a agro</span></div>
            <div class="tc-sub">DD agro <b>${fmtN(ma.dd)}σ</b> (vs bancaria ${fmtN(mb.dd)}σ, ${esc(mb.rating)}). PD 5a: Inercial <b>${fmtP(p5.inercial.pd_5a)}</b> → Plan <b>${fmtP(p5.plan.pd_5a)}</b>.</div>
            <div class="tc-foot"><span>Equity Call Merton: <b>${fmtM(ma.equity_call)}</b></span><span>Abrir Merton →</span></div>
          </div>
        </div>`;
      $$('[data-ir]', container).forEach(x => x.onclick = () => location.hash = x.dataset.ir);
    } catch (e) {
      container.innerHTML = '';
    }
  }

  /* ------------------------------------------------------------------ VISTA: TRILEMA & SIMULADOR ACOPLADO */
  async function vTrilema(app) {
    const D = await cargar();
    const tri = D.triangulo, r = D.resumen_actual, b = D.base_simulador;
    const ma = r.merton_agro;
    // cifras de los textos: del cálculo, no escritas a mano (auditoría 24/11/2026)
    const fl0 = (D.flujos_anuales || [])[(D.flujos_anuales || []).length - 1] || {};
    const iProv = fl0.i_prov != null ? fmtP(fl0.i_prov) : 'su tasa medida';
    const EL = Object.fromEntries((D.elasticidades || []).map(e => [e.palanca.split(' (')[0], e]));
    const hint = (k, campo, div, txt) => EL[k] ? txt(fmtN(Math.abs(EL[k][campo] / div), 2)) : '';
    app.innerHTML = `
      <div class="sobre">Consultoría de Finanzas Corporativas · Interrelaciones Sistémicas</div>
      <h1 class="tit">El Trilema del Valor: Rentabilidad, Liquidez y Solvencia</h1>
      <p class="bajada">Las decisiones de margen, capital de trabajo y fondeo no operan aisladas: un spread negativo se propaga al FCFF, exige más crédito comercial con costo (${iProv} USD, costo efectivo medido), comprime la distancia al default de Merton y reduce el valor del patrimonio. Equilibrar los tres vértices es la condición para crear valor sostenible para los dueños.</p>

      <div class="kpis k4">
        <div class="kpi"><div class="kl"><span class="sem ${tri.equilibrio >= 65 ? 'ok' : tri.equilibrio >= 45 ? 'av' : 'no'}"></span>Índice de Equilibrio</div><div class="kv">${fmtN(tri.equilibrio, 1)} / 100</div><div class="ks">Promedio de los 3 vértices</div></div>
        <div class="kpi clic" data-ir="#/pentagono"><div class="kl"><span class="sem ${r.eva_12m >= 0 ? 'ok' : 'no'}"></span>I · Rentabilidad (EVA)</div><div class="kv ${sgn(r.eva_12m)}">${fmtMs(r.eva_12m)}</div><div class="ks">Puntaje ${fmtN(tri.rentabilidad, 1)} · Spread rep ${fmtPP(r.spread_rep_12m)}</div></div>
        <div class="kpi clic" data-ir="#/flujos"><div class="kl"><span class="sem ${r.fcff_ej >= 0 ? 'ok' : 'no'}"></span>II · Liquidez (FCFF)</div><div class="kv ${sgn(r.fcff_ej)}">${fmtM(r.fcff_ej)}</div><div class="ks">Puntaje ${fmtN(tri.liquidez, 1)} · FCFE ${fmtM(r.fcfe_ej)}</div></div>
        <div class="kpi clic" data-ir="#/merton"><div class="kl"><span class="sem ${ma.sem}"></span>III · Solvencia (Merton EM)</div><div class="kv">${fmtN(ma.dd)}σ · ${esc(ma.rating)}</div><div class="ks">Puntaje ${fmtN(tri.solvencia, 1)} · PD 1a ${fmtP2(ma.pd)}</div></div>
      </div>

      <div class="rejilla r2" style="margin-top:20px">
        <div class="graf">
          <h3>Triángulo de Equilibrio Financiero</h3>
          <p class="sub">Desempeño actual vs meta de equilibrio (80/100 en los tres vértices)</p>
          <div class="lienzo" id="tri-radar"></div>
          <div class="fuente">Fuente: Manual JPR (Tarea 2.7.3) · Rentabilidad (EVA), Liquidez (FCFF/FCFE/FCFD), Solvencia (Merton EM).</div>
        </div>
        <div class="graf">
          <h3>Alertas sistémicas del Trilema</h3>
          <p class="sub">Tensiones activas entre crecimiento, capital de trabajo y riesgo de fondeo</p>
          <div style="padding-top:4px">
            ${D.alertas.map(a => `
              <div style="border-left:3px solid var(--${a.sem});background:var(--papel);padding:10px 12px;margin-bottom:10px;border-top:1px solid var(--grilla);border-right:1px solid var(--grilla);border-bottom:1px solid var(--grilla)">
                <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:var(--${a.sem})">${esc(a.vertice)} · ${esc(a.titulo)}</div>
                <div style="font-size:12.5px;color:var(--tinta2);margin-top:3px">${esc(a.detalle)}</div>
              </div>`).join('')}
          </div>
          <div class="fuente">Criterio McKinsey / Donaldson / Vicentin: la fragilidad nace en la intersección de los tres vértices.</div>
        </div>
      </div>

      <div class="regla-roja"></div>
      <div class="sobre">Dinámica de Sistemas Corporativos</div>
      <h2 class="tit2" style="margin-top:0">Del círculo vicioso (Doom Loop) al círculo virtuoso de valor</h2>
      <div class="loop-grid">
        <div class="loop-card">
          <h4>El Círculo Vicioso (Escenario Inercial)</h4>
          <p class="nota">Lo que ocurre si se crece con ROIC repetible debajo del WACC y ciclo estirado:</p>
          <div class="loop-steps">
            <span class="loop-step">ROIC &lt; WACC (EVA &lt; 0)</span><span class="loop-arr">→</span>
            <span class="loop-step">Crecer consume FCFF</span><span class="loop-arr">→</span>
            <span class="loop-step">Más proveedores con costo (${iProv})</span><span class="loop-arr">→</span>
            <span class="loop-step">Sube F y baja DD Merton</span><span class="loop-arr">→</span>
            <span class="loop-step">Sube WACC / PD 5a = ${fmtP(D.prospectivo_5a.inercial.pd_5a)}</span>
          </div>
        </div>
        <div class="loop-card virt">
          <h4>El Círculo Virtuoso (Plan de Equilibrio)</h4>
          <p class="nota">Secuencia óptima de palancas: primero margen y caja de ciclo, luego desapalancamiento caro:</p>
          <div class="loop-steps">
            <span class="loop-step">Margen a reposición + DSO/DIO</span><span class="loop-arr">→</span>
            <span class="loop-step">FCFF positivo masivo</span><span class="loop-arr">→</span>
            <span class="loop-step">Cancela proveedor caro</span><span class="loop-arr">→</span>
            <span class="loop-step">Expande DD &amp; baja WACC</span><span class="loop-arr">→</span>
            <span class="loop-step">EVA &gt; 0 · PD 5a = ${fmtP(D.prospectivo_5a.plan.pd_5a)}</span>
          </div>
        </div>
      </div>

      <div class="regla-roja"></div>
      <div class="sobre">Laboratorio del Directorio · Simulación en Vivo</div>
      <h2 class="tit2" style="margin-top:0">Simulador Acoplado de los Tres Vértices</h2>
      <p class="lead">Mové las seis palancas estratégicas y observá el impacto simultáneo y exacto sobre <b>EVA</b>, los tres flujos (<b>FCFF = FCFE + FCFD</b>), la <b>Probabilidad de Default de Merton</b> y el <b>Valor Intrínseco del Patrimonio</b>.</p>
      <div class="ctrl">
        <button class="btn" id="sim-reset">Escenario Base (Hoy)</button>
        <button class="btn roja" id="sim-plan">Cargar Plan de Equilibrio</button>
        <button class="btn" id="sim-crisis">Estrés Crisis Argentina (+350 bps EMBI)</button>
      </div>
      <div class="sim-box">
        <div class="sim-sliders">
          <div class="sim-sl"><label>Margen insumos a reposición <span class="sv" id="sv-mg">0,0 pp</span></label><input type="range" id="sl-mg" min="-2" max="3" step="0.1" value="0"><div class="sl-hint">${hint('Margen insumos', 'd_eva', 1, v => `±1 pp ≈ ±USD ${v} M de EVA anual`)}</div></div>
          <div class="sim-sl"><label>Días de cobro (DSO) <span class="sv" id="sv-dso">0 d</span></label><input type="range" id="sl-dso" min="-35" max="25" step="1" value="0"><div class="sl-hint">${hint('Días de cobro', 'd_fcff', 15, v => `Cada día de cobro ≈ USD ${v} M de caja`)}</div></div>
          <div class="sim-sl"><label>Días de stock (DIO) <span class="sv" id="sv-dio">0 d</span></label><input type="range" id="sl-dio" min="-20" max="20" step="1" value="0"><div class="sl-hint">${hint('Días de stock', 'd_fcff', 10, v => `Cada día de inventario ≈ USD ${v} M de caja`)}</div></div>
          <div class="sim-sl"><label>Gastos de estructura fija <span class="sv" id="sv-est">0 %</span></label><input type="range" id="sl-est" min="-20" max="15" step="1" value="0"><div class="sl-hint">${hint('Estructura fija', 'd_eva', 1, v => `−10 % de estructura ≈ +USD ${v} M EVA`)}</div></div>
          <div class="sim-sl"><label>Proveedores con interés (${iProv}) <span class="sv" id="sv-prov">0 %</span></label><input type="range" id="sl-prov" min="-50" max="20" step="5" value="0"><div class="sl-hint">Sustituir fondeo comercial caro</div></div>
          <div class="sim-sl"><label>Shock Riesgo País (EMBI) <span class="sv" id="sv-embi">0 bps</span></label><input type="range" id="sl-embi" min="-300" max="600" step="25" value="0"><div class="sl-hint">Afecta WACC, volatilidad σ_A y Merton</div></div>
        </div>
        <div class="sim-out" id="sim-out"></div>
      </div>

      <div class="regla-roja"></div>
      <div class="sobre">Sensibilidades Cruzadas</div>
      <h2 class="tit2" style="margin-top:0">Matriz de Elasticidades (6 palancas × 3 vértices)</h2>
      <p class="lead">Efecto marginal de cada palanca aislada. Nótese el trade-off estructural de sustituir proveedores caros sin liberar capital de trabajo previo: mejora EVA y FCFE pero endurece la barrera de exigibilidad bancaria.</p>
      <div class="tabla-env">
        <table class="t">
          <thead><tr><th>Palanca estratégica</th><th>Δ EVA (M USD)</th><th>Δ Spread</th><th>Δ FCFF (M)</th><th>Δ FCFE (M)</th><th>Δ DD Merton</th><th>Δ PD Agro</th><th>Δ Equity Call (M)</th></tr></thead>
          <tbody>
            ${D.elasticidades.map(e => `<tr>
              <td class="izq"><b>${esc(e.palanca)}</b></td>
              <td class="${sgn(e.d_eva)}">${fmtMs(e.d_eva)}</td>
              <td class="${sgn(e.d_spread_pp)}">${e.d_spread_pp > 0 ? '+' : ''}${fmtN(e.d_spread_pp)} pp</td>
              <td class="${sgn(e.d_fcff)}">${fmtMs(e.d_fcff)}</td>
              <td class="${sgn(e.d_fcfe)}">${fmtMs(e.d_fcfe)}</td>
              <td class="${sgn(e.d_dd)}">${e.d_dd > 0 ? '+' : ''}${fmtN(e.d_dd)}σ</td>
              <td class="${sgn(-e.d_pd_pp)}">${e.d_pd_pp > 0 ? '+' : ''}${fmtN(e.d_pd_pp)} pp</td>
              <td class="${sgn(e.d_equity)}"><b>${fmtMs(e.d_equity)}</b></td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>

      <div class="regla-roja"></div>
      <div class="sobre">Base de Conocimiento · RAG Lectura Obligada</div>
      <h2 class="tit2" style="margin-top:0">Biblioteca JPR en Vivo (1.230 libros + 1.373 notas)</h2>
      <p class="lead">Consultá directamente el acervo teórico de <span class="mono">e:\\LECTURA OBLIGADA</span> (Damodaran, McKinsey, Pereiro, Altman, Donaldson, Madden, Asquith &amp; Weiss, Beneish, El Pentágono del Valor) para respaldar cada decisión del Directorio con cita y página exacta.</p>
      <div class="rag-box">
        <div class="rag-bar">
          <input type="text" id="rag-q" placeholder="Ej.: Merton private default, FCFF FCFE FCFD, country risk lambda, ROIC growth, Beneish M-score…">
          <button class="btn roja" id="rag-go">Consultar biblioteca</button>
        </div>
        <div class="rag-chips">
          <span class="rag-chip" data-q="Merton distance default private">Merton privado</span>
          <span class="rag-chip" data-q="FCFF FCFE FCFD">FCFF = FCFE + FCFD</span>
          <span class="rag-chip" data-q="ROIC WACC growth value">McKinsey Key Value Driver</span>
          <span class="rag-chip" data-q="country risk lambda emerging">Pereiro / Damodaran EM</span>
          <span class="rag-chip" data-q="Beneish M-score earnings manipulation">Beneish M-Score</span>
          <span class="rag-chip" data-q="recession cash flow debt capacity">Donaldson Capacidad Deuda</span>
        </div>
        <div class="rag-list" id="rag-res">
          ${D.citas_rag.map(c => `<div class="rag-card">
            <div class="rc-meta"><span>${esc(c.eje || c.tema)}</span><span>DOC ${c.doc_id} · p. ${c.pagina}</span></div>
            <div class="rc-tit">${esc(c.titulo)}</div>
            <p class="rc-txt">${esc(c.extracto)}</p>
          </div>`).join('')}
        </div>
      </div>`;

    // Radar del Triángulo
    chart('#tri-radar', {
      tooltip: {},
      radar: {
        indicator: [
          { name: 'Rentabilidad (EVA)', max: 100 },
          { name: 'Liquidez (3 Flujos)', max: 100 },
          { name: 'Solvencia (Merton)', max: 100 }
        ],
        splitNumber: 4,
        axisName: { color: '#111315', fontWeight: 600, fontFamily: 'IBM Plex Sans', fontSize: 12 },
        splitArea: { areaStyle: { color: ['#FCFBF8', '#F3EFE8'] } },
      },
      series: [{
        type: 'radar',
        data: [
          { value: [tri.rentabilidad, tri.liquidez, tri.solvencia], name: 'DESAB Hoy', lineStyle: { color: '#E3120B', width: 2.5 }, areaStyle: { color: 'rgba(227,18,11,0.14)' }, itemStyle: { color: '#E3120B' } },
          { value: [80, 80, 80], name: 'Meta Equilibrio (80)', lineStyle: { color: '#0B4F6C', width: 1.5, type: 'dashed' }, areaStyle: { color: 'rgba(11,79,108,0.04)' }, itemStyle: { color: '#0B4F6C' } }
        ]
      }]
    });

    // Simulador acoplado en vivo
    let timer = null;
    const sliders = {
      d_margen_pp: $('#sl-mg'), d_dso: $('#sl-dso'), d_dio: $('#sl-dio'),
      d_est_pct: $('#sl-est'), d_prov_pct: $('#sl-prov'), d_embi_bps: $('#sl-embi')
    };
    const lbls = () => {
      $('#sv-mg').textContent = (+sliders.d_margen_pp.value).toFixed(1).replace('.', ',') + ' pp';
      $('#sv-dso').textContent = sliders.d_dso.value + ' d';
      $('#sv-dio').textContent = sliders.d_dio.value + ' d';
      $('#sv-est').textContent = sliders.d_est_pct.value + ' %';
      $('#sv-prov').textContent = sliders.d_prov_pct.value + ' %';
      $('#sv-embi').textContent = sliders.d_embi_bps.value + ' bps';
    };
    const correrSim = async () => {
      lbls();
      const body = {};
      Object.entries(sliders).forEach(([k, el]) => body[k] = +el.value);
      try {
        const res = await fetch('/api/pentagono/trilema/simular', {
          method: 'POST', credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
        });
        const s = await res.json();
        const sr = s.rentabilidad, sl = s.liquidez, ss = s.solvencia, sm = ss.merton_agro;
        $('#sim-out').innerHTML = `
          <div class="sim-kpi"><div class="sk-l">EVA Repetible</div><div class="sk-v ${sgn(sr.eva)}">${fmtMs(sr.eva)}</div><div class="sk-d">Δ ${fmtMs(sr.d_eva)} · Spread ${fmtPP(sr.spread)}</div></div>
          <div class="sim-kpi"><div class="sk-l">FCFF · Caja Liberada</div><div class="sk-v ${sgn(sl.fcff)}">${fmtM(sl.fcff)}</div><div class="sk-d">FCFE ${fmtM(sl.fcfe)} · FCFD ${fmtM(sl.fcfd_d_imp)}</div></div>
          <div class="sim-kpi"><div class="sk-l">Merton Agro (DD · PD)</div><div class="sk-v">${fmtN(sm.dd)}σ · ${fmtP2(sm.pd)}</div><div class="sk-d">Rating <b>${esc(sm.rating)}</b> · ΔPD ${ss.d_pd_agro_pp > 0 ? '+' : ''}${fmtN(ss.d_pd_agro_pp)} pp · Z″ ${fmtN(ss.z2)}</div></div>
          <div class="sim-kpi"><div class="sk-l">Valor Equity (Merton Call)</div><div class="sk-v ${sgn(ss.d_equity)}">${fmtM(sm.equity_call)}</div><div class="sk-d">Δ Equity ${fmtMs(ss.d_equity)} · Neto DLOM ${fmtM(sm.equity_neto_dlom)}</div></div>`;
      } catch (e) { console.error(e); }
    };
    Object.values(sliders).forEach(el => el.oninput = () => { lbls(); clearTimeout(timer); timer = setTimeout(correrSim, 90); });
    const setVals = v => { Object.entries(v).forEach(([k, x]) => { if (sliders[k]) sliders[k].value = x; }); correrSim(); };
    $('#sim-reset').onclick = () => setVals({ d_margen_pp: 0, d_dso: 0, d_dio: 0, d_est_pct: 0, d_prov_pct: 0, d_embi_bps: 0 });
    $('#sim-plan').onclick = () => setVals({ d_margen_pp: 1.4, d_dso: -20, d_dio: -10, d_est_pct: -8, d_prov_pct: -20, d_embi_bps: 0 });
    $('#sim-crisis').onclick = () => setVals({ d_margen_pp: -0.6, d_dso: 15, d_dio: 8, d_est_pct: 0, d_prov_pct: 0, d_embi_bps: 350 });
    correrSim();

    // Consultor RAG
    const buscarRag = async q => {
      if (!q.trim()) return;
      $('#rag-q').value = q;
      $('#rag-res').innerHTML = '<div class="nota">Buscando en 1.230 libros y 1.373 notas de e:\\LECTURA OBLIGADA…</div>';
      const r = await fetch('/api/pentagono/rag?k=6&q=' + encodeURIComponent(q), { credentials: 'same-origin' });
      const j = await r.json();
      if (!j.resultados || !j.resultados.length) {
        $('#rag-res').innerHTML = '<div class="nota">Sin coincidencias exactas. Probá términos técnicos en inglés (ej. "Merton default", "working capital", "WACC emerging").</div>';
        return;
      }
      $('#rag-res').innerHTML = j.resultados.map(c => `<div class="rag-card">
        <div class="rc-meta"><span>${esc(c.tema || c.tipo)} · ${esc(c.autor)}</span><span>DOC ${c.doc_id} · p. ${c.pagina}</span></div>
        <div class="rc-tit">${esc(c.titulo)}</div>
        <p class="rc-txt">${esc(c.extracto)}</p>
      </div>`).join('');
    };
    $('#rag-go').onclick = () => buscarRag($('#rag-q').value);
    $('#rag-q').onkeydown = e => { if (e.key === 'Enter') buscarRag($('#rag-q').value); };
    $$('.rag-chip').forEach(ch => ch.onclick = () => buscarRag(ch.dataset.q));
  }

  /* ------------------------------------------------------------------ VISTA: LIQUIDEZ & 3 FLUJOS (FCFF/FCFE/FCFD) */
  async function vFlujos(app) {
    const D = await cargar();
    const fl = D.flujos_anuales;
    const u = fl[fl.length - 1];
    app.innerHTML = `
      <div class="sobre">Vértice II · Liquidez Estructural &amp; Generación de Caja</div>
      <h1 class="tit">Los Tres Flujos: FCFF, FCFE y FCFD</h1>
      <p class="bajada">La contabilidad puede mostrar utilidad mientras la empresa se queda sin caja. Reconciliamos exactamente el flujo disponible para la firma (<b>FCFF</b>), el flujo hacia/desde acreedores financieros y comerciales (<b>FCFD</b>) y el flujo residual para los accionistas (<b>FCFE</b>), verificando la identidad de Asquith &amp; Weiss con el escudo fiscal explícito.</p>

      <p class="nota"><b>Capital bruto · mirada de crédito.</b> Esta pantalla responde «¿puede pagar?», por eso usa el capital bruto (${fmtN(u.K, 1)} M en EJ${u.ej}: incluye lo que financian los proveedores sin costo) y su WACC sobre ese capital (${fmtP(u.wacc)}). Es otra base, no la medición oficial: su EVA de EJ${u.ej} (${fmtN(u.eva, 2)} M) no reemplaza al oficial, que es el WACC devengado sobre el capital empleado (#/capital-empleado). Para medir se usa el WACC devengado; para decidir, el WACC marginal.</p>
      <div class="ctrl">
        <span class="check-badge">✓ Check exacto EJ${u.ej}: FCFF − (FCFE + FCFD d/imp) = ${fmtN(u.check_after_tax, 4)}</span>
        <span class="check-badge">✓ Pre-impuesto: (FCFF + Escudo I·t) − (FCFE + FCFD bruto) = ${fmtN(u.check_pre_tax, 4)}</span>
        <a class="btn" href="#/caja">Ver Caja Diaria (Flujo Directo) →</a>
      </div>

      <div class="kpis k5">
        <div class="kpi"><div class="kl">FCFF (EJ${u.ej})</div><div class="kv ${sgn(u.fcff)}">${fmtM(u.fcff)}</div><div class="ks">NOPAT ${fmtM(u.nopat)} − ΔK ${fmtM(u.dK)}</div></div>
        <div class="kpi"><div class="kl">FCFD d/impuestos</div><div class="kv">${fmtM(u.fcfd_d_imp)}</div><div class="ks">Intereses(1−t) − ΔDeuda total</div></div>
        <div class="kpi"><div class="kl">FCFE (Accionistas)</div><div class="kv ${sgn(u.fcfe)}">${fmtM(u.fcfe)}</div><div class="ks">FCFF − FCFD d/impuestos</div></div>
        <div class="kpi"><div class="kl">Escudo Fiscal (I·t)</div><div class="kv pos">${fmtM(u.escudo_fiscal)}</div><div class="ks">Puente FCFD bruto (${fmtM(u.fcfd_bruto)})</div></div>
        <div class="kpi"><div class="kl">Paradoja Crecimiento</div><div class="kv ${u.brecha_g > 0 ? 'neg' : 'pos'}">${fmtPP(u.brecha_g)}</div><div class="ks">Ventas ${fmtP(u.g_ventas)} vs g* ${fmtP(u.g_sostenible)}</div></div>
      </div>

      <div class="nota-ed">
        <b>Clave de lectura (Asquith &amp; Weiss, p. 445 · Manual JPR Tarea 2.5):</b> Cuando <b>FCFD &gt; 0</b> la empresa está devolviendo capital + intereses netos a sus acreedores (desapalancando); cuando <b>FCFD &lt; 0</b> los acreedores (bancos o proveedores) están inyectando fondeo neto para cubrir un FCFF negativo. La diferencia entre <span class="mono">FCFD bruto</span> y <span class="mono">FCFD d/imp</span> es exactamente el escudo fiscal de los intereses (<span class="mono">I · t = ${fmtM(u.escudo_fiscal)}</span>).
      </div>

      <div class="rejilla r2" style="margin-top:16px">
        <div class="graf">
          <h3>Reconciliación Histórica de los Tres Flujos</h3>
          <p class="sub">M USD por ejercicio · FCFF (línea negra) = FCFE (verde) + FCFD d/imp (azul)</p>
          <div class="lienzo alto" id="fl-hist"></div>
          <div class="fuente">Fuente: Serie Rentabilidad DESAB (roic_descompuesto.json) + CapEx/Amortizaciones Clarion.</div>
        </div>
        <div class="graf">
          <h3>Paradoja del Crecimiento: Ventas reales (g) vs Sostenible (g*)</h3>
          <p class="sub">% anual · Cuando g &gt; g* = ROE·(1−payout), crecer consume caja y exige deuda</p>
          <div class="lienzo alto" id="fl-g"></div>
          <div class="fuente">Fuente: Manual JPR (Tarea 2.5.1) · Retención prudente 85 %.</div>
        </div>
      </div>

      <div class="rejilla r2" style="margin-top:18px">
        <div class="graf">
          <h3>Abanico Prospectivo FCFF a 5 años (Plan vs Inercial)</h3>
          <p class="sub">Mediana P50 y banda P10–P90 (Monte Carlo 4.000 trayectorias correlacionadas)</p>
          <div class="lienzo" id="fl-fan"></div>
          <div class="fuente">Fuente: Motor estocástico Trilema (Cholesky + t-Student riesgo país, semilla 2026).</div>
        </div>
        <div class="graf">
          <h3>Puente de Caja EJ${u.ej}: de NOPAT a FCFE</h3>
          <p class="sub">M USD · Conversión económica hasta el flujo libre del accionista</p>
          <div class="lienzo" id="fl-wf"></div>
          <div class="fuente">Identidad exacta: NOPAT − ΔK = FCFF; FCFF − FCFD d/imp = FCFE.</div>
        </div>
      </div>

      <div class="regla-roja"></div>
      <h2 class="tit2" style="margin-top:0">Tabla de Reconciliación Completa (EJ2012–EJ${u.ej})</h2>
      <div class="tabla-env">
        <table class="t">
          <thead><tr><th>Ejercicio</th><th>Ventas</th><th>NOPAT</th><th>ΔK</th><th>FCFF</th><th>FCFD d/imp</th><th>FCFE</th><th>Escudo I·t</th><th>g ventas</th><th>g* sost.</th><th>DSCR</th></tr></thead>
          <tbody>
            ${fl.slice().reverse().map(x => `<tr>
              <td><b>EJ${x.ej}</b></td><td>${fmtN(x.ventas, 1)}</td><td>${fmtN(x.nopat, 2)}</td><td>${fmtN(x.dK, 2)}</td>
              <td class="${sgn(x.fcff)}"><b>${fmtN(x.fcff, 2)}</b></td><td>${fmtN(x.fcfd_d_imp, 2)}</td>
              <td class="${sgn(x.fcfe)}"><b>${fmtN(x.fcfe, 2)}</b></td><td>${fmtN(x.escudo_fiscal, 2)}</td>
              <td>${fmtP(x.g_ventas)}</td><td>${fmtP(x.g_sostenible)}</td><td>${fmtN(x.dscr, 2)}x</td>
            </tr>`).join('')}
          </tbody>
        </table>
      </div>`;

    const ejs = fl.map(x => 'EJ' + String(x.ej).slice(2));
    chart('#fl-hist', {
      tooltip: { trigger: 'axis' },
      legend: ECO_LEG,
      grid: { left: 8, right: 44, top: 34, bottom: 26 },
      xAxis: ECO_X(ejs),
      yAxis: ECO_Y(),
      series: [
        { name: 'FCFE (Accionistas)', type: 'bar', stack: 'f', barMaxWidth: 22, data: fl.map(x => x.fcfe), itemStyle: { color: '#379A8B' } },
        { name: 'FCFD d/imp (Acreedores)', type: 'bar', stack: 'f', barMaxWidth: 22, data: fl.map(x => x.fcfd_d_imp), itemStyle: { color: '#006BA2' } },
        { name: 'FCFF (Firma)', type: 'line', data: fl.map(x => x.fcff), symbol: 'circle', symbolSize: 5, lineStyle: { color: '#121212', width: 2.5 }, itemStyle: { color: '#121212' } }
      ]
    });

    chart('#fl-g', {
      tooltip: { trigger: 'axis', valueFormatter: v => (v * 100).toFixed(1) + '%' },
      legend: ECO_LEG,
      grid: { left: 8, right: 44, top: 34, bottom: 26 },
      xAxis: ECO_X(ejs),
      yAxis: ECO_Y({ axisLabel: { color: '#555555', fontSize: 11.5, formatter: v => Math.round(v * 100) + '%' } }),
      series: [
        { name: 'Crecimiento ventas (g)', type: 'bar', barMaxWidth: 20, data: fl.map(x => x.g_ventas), itemStyle: { color: '#B4BDC2' } },
        { name: 'Crecimiento sostenible (g*)', type: 'line', data: fl.map(x => x.g_sostenible), symbol: 'none', lineStyle: { color: '#E3120B', width: 2.5 }, itemStyle: { color: '#E3120B' } }
      ]
    });

    const p5i = D.prospectivo_5a.inercial.anios, p5p = D.prospectivo_5a.plan.anios;
    chart('#fl-fan', {
      tooltip: { trigger: 'axis' },
      legend: ECO_LEG,
      grid: { left: 8, right: 44, top: 34, bottom: 26 },
      xAxis: ECO_X(p5p.map(x => 'EJ' + x.ej)),
      yAxis: ECO_Y(),
      series: [
        { name: 'Plan P50', type: 'line', data: p5p.map(x => x.fcff_p50), symbol: 'circle', symbolSize: 5, lineStyle: { color: '#006BA2', width: 2.5 }, itemStyle: { color: '#006BA2' } },
        { name: 'Plan P10 (estrés)', type: 'line', data: p5p.map(x => x.fcff_p10), symbol: 'none', lineStyle: { color: '#006BA2', width: 1.2, type: 'dashed' }, itemStyle: { color: '#006BA2' } },
        { name: 'Inercial P50', type: 'line', data: p5i.map(x => x.fcff_p50), symbol: 'circle', symbolSize: 5, lineStyle: { color: '#E3120B', width: 2.5 }, itemStyle: { color: '#E3120B' } },
        { name: 'Inercial P10 (estrés)', type: 'line', data: p5i.map(x => x.fcff_p10), symbol: 'none', lineStyle: { color: '#E3120B', width: 1.2, type: 'dashed' }, itemStyle: { color: '#E3120B' } }
      ]
    });

    chart('#fl-wf', {
      tooltip: { trigger: 'axis' },
      grid: { left: 8, right: 44, top: 24, bottom: 28 },
      xAxis: ECO_X(['NOPAT', '− ΔCapital (K)', 'FCFF', '− FCFD d/imp', 'FCFE']),
      yAxis: ECO_Y(),
      series: [{
        type: 'bar', barMaxWidth: 38,
        data: [
          { value: u.nopat, itemStyle: { color: '#121212' } },
          { value: -u.dK, itemStyle: { color: -u.dK >= 0 ? '#379A8B' : '#E3120B' } },
          { value: u.fcff, itemStyle: { color: '#006BA2' } },
          { value: -u.fcfd_d_imp, itemStyle: { color: '#758D99' } },
          { value: u.fcfe, itemStyle: { color: u.fcfe >= 0 ? '#379A8B' : '#E3120B' } }
        ],
        label: { show: true, position: 'top', color: '#121212', fontWeight: 600, fontFamily: 'IBM Plex Sans', fontSize: 11.5, formatter: p => fmtN(p.value, 2) }
      }]
    });
  }

  /* ------------------------------------------------------------------ VISTA: SOLVENCIA & MERTON EM */
  async function vMerton(app) {
    const D = await cargar();
    const fl = D.flujos_anuales, u = fl[fl.length - 1];
    const ma = u.merton_agro, mb = u.merton_banco;
    const p5i = D.prospectivo_5a.inercial, p5p = D.prospectivo_5a.plan;
    const cal = D.calidad_contable;

    app.innerHTML = `
      <div class="sobre">Vértice III · Solvencia Estructural en Mercados Emergentes</div>
      <h1 class="tit">Modelo de Merton Privado &amp; Riesgo de Solvencia</h1>
      <p class="bajada">En empresas cerradas de mercados emergentes no existe precio de acción diario. Adaptamos el modelo estructural de Merton (KMV + Damodaran + Pereiro + Manual JPR) estimando el valor económico de los activos <b>V<sub>A</sub></b>, la volatilidad de activos <b>σ<sub>A</sub></b> ajustada por riesgo país y comparando <b>dos barreras de default</b>: la lente bancaria tradicional frente a la <b>lente agro-integral</b> que incorpora el crédito comercial de proveedores.</p>

      <div class="nota-ed">
        <b>El hallazgo crítico de solvencia (Lección Vicentin / Molinos Cañuelas):</b> Si sólo se mira la deuda bancaria (USD ${fmtN(u.d_banco, 2)} M), DESAB parece <b>${esc(mb.rating)}</b> (DD ${fmtN(mb.dd)}σ, PD ${fmtP2(mb.pd)}). Pero los proveedores financian <b>USD ${fmtN(u.d_prov_con + u.d_prov_sin, 1)} M</b> (${fmtN((u.d_prov_con + u.d_prov_sin) / Math.max(1, u.d_prov_con + u.d_prov_sin + u.d_banco + u.pn) * 100, 0)} % del fondeo, con USD ${fmtN(u.d_prov_con, 1)} M al ${fmtP(u.i_prov)} USD, costo efectivo medido). Al incluir la exigibilidad del crédito comercial en el punto de default KMV (F = USD ${fmtN(ma.F, 1)} M), la Distance-to-Default cae a <b>${fmtN(ma.dd)}σ</b> (PD 1 año <b>${fmtP2(ma.pd)}</b>, Rating <b>${esc(ma.rating)}</b>).
      </div>

      <div class="kpis k5">
        <div class="kpi"><div class="kl"><span class="sem ${ma.sem}"></span>Distance to Default (Agro)</div><div class="kv">${fmtN(ma.dd)} σ</div><div class="ks">V_A ${fmtM(ma.V)} vs Barrera F ${fmtM(ma.F)}</div></div>
        <div class="kpi"><div class="kl"><span class="sem ${ma.sem}"></span>PD Merton 1 año (Agro)</div><div class="kv">${fmtP2(ma.pd)}</div><div class="ks">Calificación sintética <b>${esc(ma.rating)}</b> · σ_A ${fmtP(ma.sigma_A)}</div></div>
        <div class="kpi"><div class="kl">Equity como Call Europea</div><div class="kv">${fmtM(ma.equity_call)}</div><div class="ks">Neto DLOM Finnerty (${fmtP(ma.dlom)}): <b>${fmtM(ma.equity_neto_dlom)}</b></div></div>
        <div class="kpi"><div class="kl"><span class="sem ${u.z2 >= 5.85 ? 'ok' : u.z2 >= 4.35 ? 'av' : 'no'}"></span>Altman Z″ Emergentes</div><div class="kv">${fmtN(u.z2)}</div><div class="ks">≥ 5,85 segura · 4,35–5,85 gris · Cobertura ${fmtN(u.cobertura)}x · ${esc(u.altman_version || '')}</div></div>
        <div class="kpi clic" data-ir="#/eecc"><div class="kl"><span class="sem ${cal.beneish_alerta ? 'av' : 'ok'}"></span>Calidad Contable (Beneish)</div><div class="kv">${fmtN(cal.beneish_m)}</div><div class="ks">Umbral −1,78 · IIC ${cal.iic != null ? fmtN(cal.iic) + 'x' : '–'} · Ver RT 54 →</div></div>
      </div>

      <div class="rejilla r2" style="margin-top:18px">
        <div class="graf">
          <h3>Merton Prospectivo: Curva de Probabilidad de Default a 5 años</h3>
          <p class="sub">PD acumulada (%) · Monte Carlo 4.000 trayectorias (Cholesky + t-Student riesgo país)</p>
          <div class="lienzo alto" id="me-pd5"></div>
          <div class="fuente">Fuente: Manual JPR Tarea 3.17 · Inercial PD 5a: ${fmtP(p5i.pd_5a)} vs Plan de Equilibrio: ${fmtP(p5p.pd_5a)}.</div>
        </div>
        <div class="graf">
          <h3>Evolución Histórica: Distance-to-Default (DD) vs Altman Z″</h3>
          <p class="sub">Doble triangulación estructural · Lente Agro-Integral (σ) y Z″ Emergentes</p>
          <div class="lienzo alto" id="me-hist"></div>
          <div class="fuente">Fuente: Serie EJ2012–EJ${u.ej} · DD = [ln(V_A/F) + (μ − σ²/2)T] / (σ√T).</div>
        </div>
      </div>

      <div class="regla-roja"></div>
      <h2 class="tit2" style="margin-top:0">Comparativo de Lentes Merton &amp; Triangulación de Solvencia (EJ${u.ej})</h2>
      <div class="rejilla r2">
        <div class="tabla-env">
          <table class="t">
            <thead><tr><th>Parámetro Merton Privado EM</th><th>Lente Bancaria</th><th>Lente Agro-Integral</th></tr></thead>
            <tbody>
              <tr><td class="izq">Valor económico de activos (V<sub>A</sub>)</td><td>${fmtM(mb.V)}</td><td><b>${fmtM(ma.V)}</b></td></tr>
              <tr><td class="izq">Barrera de default KMV (F)</td><td>${fmtM(mb.F)}</td><td><b>${fmtM(ma.F)}</b></td></tr>
              <tr><td class="izq">Palanca estructural (F / V<sub>A</sub>)</td><td>${fmtP(mb.palanca_VF)}</td><td><b>${fmtP(ma.palanca_VF)}</b></td></tr>
              <tr><td class="izq">Volatilidad de activos EM (σ<sub>A</sub>)</td><td>${fmtP(mb.sigma_A)}</td><td>${fmtP(ma.sigma_A)}</td></tr>
              <tr><td class="izq">Distance to Default (DD)</td><td>${fmtN(mb.dd)} σ</td><td><b>${fmtN(ma.dd)} σ</b></td></tr>
              <tr><td class="izq">Probabilidad de Default 1 año (PD)</td><td class="pos">${fmtP2(mb.pd)}</td><td class="${ma.sem === 'ok' ? 'pos' : 'neg'}"><b>${fmtP2(ma.pd)}</b></td></tr>
              <tr><td class="izq">Calificación sintética implícita</td><td><span class="badge ${mb.sem}">${esc(mb.rating)}</span></td><td><span class="badge ${ma.sem}">${esc(ma.rating)}</span></td></tr>
              <tr><td class="izq">Spread de crédito implícito</td><td>${fmtP2(mb.spread_credito)}</td><td><b>${fmtP2(ma.spread_credito)}</b></td></tr>
              <tr><td class="izq">Valor del Equity como Call (E<sub>0</sub>)</td><td>${fmtM(mb.equity_call)}</td><td><b>${fmtM(ma.equity_call)}</b></td></tr>
              <tr><td class="izq">Put de Default (costo de quiebra)</td><td>${fmtM(mb.put_default)}</td><td>${fmtM(ma.put_default)}</td></tr>
              <tr class="tot"><td class="izq">Equity Neto de DLOM Finnerty (${fmtP(ma.dlom)})</td><td>${fmtM(mb.equity_neto_dlom)}</td><td>${fmtM(ma.equity_neto_dlom)}</td></tr>
            </tbody>
          </table>
        </div>
        <div class="tabla-env">
          <table class="t">
            <thead><tr><th>Control de Calidad Contable &amp; Cierre</th><th>Valor</th><th>Referencia / Lectura</th></tr></thead>
            <tbody>
              <tr><td class="izq">Beneish M-Score (calidad de utilidades)</td><td class="${cal.beneish_alerta ? 'neg' : 'pos'}"><b>${fmtN(cal.beneish_m)}</b></td><td class="izq">Umbral −1,78 (${cal.beneish_alerta ? 'Revisar devengamientos' : 'Sin señal de manipulación'})</td></tr>
              <tr><td class="izq">DSRI (crecimiento días de cobro)</td><td>${fmtN(cal.dsri)}</td><td class="izq">Normal ≈ 1,00 · &gt; 1,25 alerta cartera</td></tr>
              <tr><td class="izq">GMI (deterioro margen bruto)</td><td>${fmtN(cal.gmi)}</td><td class="izq">&gt; 1,05 margen en compresión</td></tr>
              <tr><td class="izq">TATA (devengamientos / activos)</td><td>${fmtN(cal.tata)}</td><td class="izq">Brecha entre utilidad contable y caja</td></tr>
              <tr><td class="izq">Índice de Ilusión Contable (IIC)</td><td>${cal.iic != null ? fmtN(cal.iic) + 'x' : '–'}</td><td class="izq">ROIC reportado ÷ ROIC repetible</td></tr>
              <tr><td class="izq">Altman Z″ Emergentes (EM-Score)</td><td><b>${fmtN(u.z2)}</b></td><td class="izq">≥ 5,85 segura · 4,35–5,85 gris · &lt; 4,35 crítica · ${esc(u.altman_version || '')}</td></tr>
              <tr><td class="izq">Cobertura de intereses (EBIT / I)</td><td><b>${fmtN(u.cobertura)}x</b></td><td class="izq">Base rating sintético Damodaran</td></tr>
              ${cal.cierre_ultimo && cal.cierre_ultimo.mes ? `<tr class="clic" data-ir="#/cierre"><td class="izq"><b>Último cierre contable/impositivo (${esc(cal.cierre_ultimo.mes)})</b></td><td><b>${cal.cierre_ultimo.controles_ok}/${cal.cierre_ultimo.controles_tot}</b></td><td class="izq">Controles OK · ${cal.cierre_ultimo.alertas || 0} alertas · Abrir Cierre →</td></tr>` : ''}
            </tbody>
          </table>
        </div>
      </div>`;

    chart('#me-pd5', {
      tooltip: { trigger: 'axis', valueFormatter: v => (v * 100).toFixed(1) + '%' },
      legend: ECO_LEG,
      grid: { left: 8, right: 46, top: 34, bottom: 26 },
      xAxis: ECO_X(p5i.anios.map(x => 'Año ' + x.t + ' (EJ' + x.ej + ')')),
      yAxis: ECO_Y({ max: 1, axisLabel: { color: '#555555', fontSize: 11.5, formatter: v => Math.round(v * 100) + '%' } }),
      series: [
        { name: 'Escenario Inercial', type: 'line', data: p5i.anios.map(x => x.pd_acumulada), symbol: 'circle', symbolSize: 6, lineStyle: { color: '#E3120B', width: 2.8 }, itemStyle: { color: '#E3120B' }, areaStyle: { color: 'rgba(227,18,11,0.06)' } },
        { name: 'Plan de Equilibrio', type: 'line', data: p5p.anios.map(x => x.pd_acumulada), symbol: 'circle', symbolSize: 6, lineStyle: { color: '#006BA2', width: 2.8 }, itemStyle: { color: '#006BA2' }, areaStyle: { color: 'rgba(0,107,162,0.06)' } }
      ]
    });

    chart('#me-hist', {
      tooltip: { trigger: 'axis' },
      legend: ECO_LEG,
      grid: { left: 36, right: 42, top: 48, bottom: 26 },
      xAxis: ECO_X(fl.map(x => 'EJ' + String(x.ej).slice(2))),
      yAxis: [
        ECO_Y({ position: 'right', name: 'DD (σ)', nameGap: 10, nameTextStyle: { color: '#006BA2', fontSize: 11 } }),
        ECO_Y({ position: 'left', name: 'Z″', nameGap: 10, nameTextStyle: { color: '#758D99', fontSize: 11 }, splitLine: { show: false } })
      ],
      series: [
        { name: 'DD Merton Agro (σ)', type: 'line', yAxisIndex: 0, data: fl.map(x => x.merton_agro.dd), symbol: 'circle', symbolSize: 5, lineStyle: { color: '#006BA2', width: 2.5 }, itemStyle: { color: '#006BA2' } },
        { name: 'Altman Z″ EM', type: 'bar', yAxisIndex: 1, barMaxWidth: 18, data: fl.map(x => x.z2), itemStyle: { color: 'rgba(180,189,194,0.55)' } }
      ]
    });
  }

  return { cargar, bandaPortada, vTrilema, vFlujos, vMerton };
})();
