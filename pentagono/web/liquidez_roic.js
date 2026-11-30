/* Tablero de la Dirección · «¿Más líquido y menos rentable?» (27/11/2026, pedido de JPR).
   Un solo gráfico con dos ejes proporcionales (los dos parten del mismo cero y guardan la misma relación mínimo/máximo):
   a la izquierda el ROIC (total o repetible) contra el WACC, con la zona entre ambos en verde cuando el ROIC supera al WACC
   (crea valor) y en rojo cuando no (destruye); a la derecha el saldo de caja consolidado (bancos + caja + cartera), real y proyectado.
   Granularidad: mes, trimestre o ejercicio. Unidad: con una unidad elegida el ROIC es el de esa unidad (desde EJ23, pentagono/negocios);
   la caja y el WACC son de la empresa entera (una sola tesorería y una sola financiación).
   Datos: /api/pentagono/serie (ROIC y WACC de 12 meses), /api/pentagono/negocios (por unidad), /api/tesoreria/pronostico (caja). */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const VERDE = '#1F7A5A', ROJO = '#C8102E', AZUL = '#006BA2', TINTA = '#121212', GRIS = '#8A8A8A';
  const NOMU = { cons: 'Consolidado', ins: 'Insumos', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios' };
  const st = { gran: 'mes', medida: 'rep' };

  async function vista(app, ctx) {
    const { S, api, cache, F, esc } = ctx;
    const uni = S.uni || 'cons';
    app.innerHTML = `
      <div class="kicker">1 · Qué pasó · Rentabilidad y valor</div>
      <h1>¿Más líquido y menos rentable?</h1>
      <p class="baj">El ROIC contra el WACC y, en el mismo gráfico, la caja. Verde: el negocio rinde más de lo que cuesta el capital (crea valor); rojo: rinde menos (destruye). La línea azul es la caja: si sube mientras el rojo se agranda, la empresa se está poniendo más líquida y menos rentable.</p>
      <div class="ctrl">Ver ${seg('lr-g', [['mes', 'Mes'], ['tri', 'Trimestre'], ['ej', 'Ejercicio']], st.gran)} &nbsp; ROIC ${seg('lr-m', [['rep', 'Repetible'], ['tot', 'Total']], st.medida)}
        <span class="nota">Unidad: <b>${NOMU[uni]}</b>${uni !== 'cons' ? ' (desde EJ23; la caja y el WACC son de la empresa entera)' : ''}. Mes y horizonte se eligen arriba.</span></div>
      <div id="lr-k"></div>
      <div class="graf"><h3>ROIC y WACC (eje izquierdo) contra la caja (eje derecho)</h3>
        <p class="sub" id="lr-sub"></p>
        <div class="leyenda"><span><i style="background:${TINTA}"></i>ROIC</span><span><i style="background:${GRIS}"></i>WACC</span><span><i style="background:${VERDE};opacity:.35"></i>Crea valor</span><span><i style="background:${ROJO};opacity:.3"></i>Destruye valor</span><span><i style="background:${AZUL}"></i>Caja (real)</span><span><i style="border-top:2px dashed ${AZUL};background:none;height:0"></i>Caja proyectada</span></div>
        <div class="lienzo xalto" id="lr-c" style="height:460px"></div>
        <div class="fuente">ROIC y WACC: 12 meses móviles, pentágono de DESAB (réplica de Clarion); por unidad, pentagono/negocios. Caja: saldo consolidado de tesorería (bancos + caja + cartera) al cierre de cada período, USD; lo proyectado sale del pronóstico de tesorería. Los dos ejes parten del mismo cero y guardan la misma proporción mínimo/máximo.</div></div>
      <div id="lr-lec" style="margin-top:14px"></div>`;
    $$('#lr-g button').forEach(b => b.onclick = () => { st.gran = b.dataset.v; vista(app, ctx); });
    $$('#lr-m button').forEach(b => b.onclick = () => { st.medida = b.dataset.v; vista(app, ctx); });

    const serie = await cache('serie:' + S.mes, () => api('/api/pentagono/serie?mes=' + S.mes)).catch(() => null) || S.serie;
    const meses = (serie && serie.meses) || [];
    const caja = await cache('lr-caja', () => api('/api/tesoreria/pronostico?' + new URLSearchParams({ agr: 'mes', desde: '2014-01-01' })));
    const neg = uni !== 'cons' ? await cache('lr-neg:' + S.mes, () => api('/api/pentagono/negocios?mes=' + S.mes)) : null;

    // ---- filas mensuales: ROIC (empresa o unidad), WACC, caja real y proyectada
    const CJ = {}; (caja.periodos || []).forEach(p => { CJ[p.k] = { r: p.saldo_real, p: p.saldo_proy }; });
    const U = {}; if (neg) (neg.historia || []).forEach(h => { const z = (h.u || {})[uni]; if (z) U[h.ym] = z; });
    const desde = ctx.desdeHor ? ctx.desdeHor() : '0000-00';
    const base = meses.filter(m => m.roic != null && m.wacc != null && m.ym <= S.mes && m.ym >= desde).map(m => {
      const z = U[m.ym];
      const roic = uni === 'cons' ? (st.medida === 'rep' ? m.roic_rep : m.roic) : (z ? (st.medida === 'rep' ? z.roic_rep : z.roic) : null);
      return { ym: m.ym, roic, wacc: m.wacc, caja: CJ[m.ym] ? CJ[m.ym].r : null, proy: null };
    }).filter(f => uni === 'cons' || f.roic != null);
    // caja proyectada después del mes elegido (sin ROIC)
    const futuro = Object.keys(CJ).filter(k => k > S.mes && CJ[k].p != null).sort().map(k => ({ ym: k, roic: null, wacc: null, caja: null, proy: CJ[k].p }));
    if (base.length && futuro.length) base[base.length - 1].proy = base[base.length - 1].caja;
    let filas = base.concat(futuro);
    // ---- granularidad: fin de trimestre o de ejercicio (junio), más el último mes elegido
    const esFin = ym => st.gran === 'mes' ? true : st.gran === 'tri' ? ['03', '06', '09', '12'].includes(ym.slice(5, 7)) : ym.slice(5, 7) === '06';
    if (st.gran !== 'mes') filas = filas.filter((f, i) => esFin(f.ym) || f.ym === S.mes);
    const lab = ym => st.gran === 'ej' ? (ym.slice(5, 7) === '06' ? 'EJ' + ym.slice(2, 4) : F.mes(ym)) : F.mes(ym);
    if (!filas.length) { $('#lr-c').innerHTML = '<p class="nota">No hay datos para este horizonte y esta unidad.</p>'; return; }

    // ---- ejes proporcionales: mismo cero y misma relación mínimo/máximo
    const R = filas.flatMap(f => [f.roic, f.wacc]).filter(v => v != null), Cj = filas.flatMap(f => [f.caja, f.proy]).filter(v => v != null).map(v => v / 1e6);
    const rMax = Math.max(0.01, ...R), rMin = Math.min(0, ...R), cMax = Math.max(0.1, ...Cj), cMin = Math.min(0, ...Cj);
    const neg_ = Math.max(-rMin / rMax, -cMin / cMax);          // fracción negativa común
    const L = { max: rMax * 1.08, min: -neg_ * rMax * 1.08 }, Rr = { max: cMax * 1.08, min: -neg_ * cMax * 1.08 };

    const x = filas.map(f => lab(f.ym));
    const roic = filas.map(f => f.roic), wacc = filas.map(f => f.wacc);
    const cajaR = filas.map(f => f.caja == null ? null : f.caja / 1e6), cajaP = filas.map(f => f.proy == null ? null : f.proy / 1e6);
    const pc = v => v == null ? '–' : (v * 100).toFixed(1).replace('.', ',') + ' %', mu = v => v == null ? '–' : v.toFixed(1).replace('.', ',') + ' M';
    const el = $('#lr-c'); const ch = echarts.init(el, null, { renderer: 'svg' });
    ch.setOption({
      animation: false, grid: { left: 54, right: 64, top: 24, bottom: 36 },
      tooltip: { trigger: 'axis', backgroundColor: '#fff', borderColor: TINTA, borderWidth: 1, extraCssText: 'border-radius:0',
        formatter: ps => { const i = ps[0].dataIndex, f = filas[i]; const sp = f.roic != null ? f.roic - f.wacc : null;
          return `<b>${x[i]}</b><br>ROIC ${st.medida === 'rep' ? 'repetible ' : ''}${pc(f.roic)} · WACC ${pc(f.wacc)}<br>${sp == null ? '' : `<span style="color:${sp >= 0 ? VERDE : ROJO}">Spread ${(sp * 100).toFixed(1).replace('.', ',')} pp: ${sp >= 0 ? 'crea' : 'destruye'} valor</span><br>`}Caja ${f.caja != null ? mu(f.caja / 1e6) : f.proy != null ? mu(f.proy / 1e6) + ' (proyectada)' : '–'}`; } },
      xAxis: { type: 'category', data: x, boundaryGap: false, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { color: '#3D3D3D', fontSize: 10.5 } },
      yAxis: [
        { type: 'value', min: L.min, max: L.max, axisLabel: { formatter: v => (v * 100).toFixed(0) + ' %', color: '#3D3D3D', fontSize: 10.5 }, splitLine: { lineStyle: { color: '#E6E3DD' } }, name: 'ROIC y WACC', nameTextStyle: { color: '#666', fontSize: 10.5, align: 'left' } },
        { type: 'value', min: Rr.min, max: Rr.max, axisLabel: { formatter: v => v.toFixed(0) + ' M', color: AZUL, fontSize: 10.5 }, splitLine: { show: false }, name: 'Caja (M USD)', nameTextStyle: { color: AZUL, fontSize: 10.5, align: 'right' } }],
      series: [
        /* zona entre ROIC y WACC, tramo por tramo: verde si el ROIC supera al WACC, rojo si no; en el cruce se parte el tramo */
        { type: 'custom', silent: true, z: 1, data: filas.map((f, i) => [i]).slice(0, -1),
          renderItem: (params, api) => {
            const i = api.value(0), a0 = filas[i], a1 = filas[i + 1];
            if (!a0 || !a1 || a0.roic == null || a1.roic == null) return null;
            const P = (k, v) => api.coord([k, v]);
            const d0 = a0.roic - a0.wacc, d1 = a1.roic - a1.wacc, col = d => d >= 0 ? 'rgba(31,122,90,0.30)' : 'rgba(200,16,46,0.24)';
            const poli = (pts, c) => ({ type: 'polygon', shape: { points: pts }, style: { fill: c } });
            if (Math.sign(d0) === Math.sign(d1) || d0 === 0 || d1 === 0)
              return poli([P(i, a0.roic), P(i + 1, a1.roic), P(i + 1, a1.wacc), P(i, a0.wacc)], col(d0 + d1));
            const t = d0 / (d0 - d1), xm = i + t, ym = a0.wacc + t * (a1.wacc - a0.wacc);
            return { type: 'group', children: [poli([P(i, a0.roic), P(xm, ym), P(i, a0.wacc)], col(d0)), poli([P(xm, ym), P(i + 1, a1.roic), P(i + 1, a1.wacc)], col(d1))] };
          } },
        { name: 'WACC', type: 'line', data: wacc, symbol: 'none', lineStyle: { color: GRIS, width: 1.6, type: [4, 3] } },
        { name: 'ROIC', type: 'line', data: roic, symbol: 'none', lineStyle: { color: TINTA, width: 2.2 }, endLabel: { show: true, formatter: p => p.value == null ? '' : 'ROIC ' + pc(p.value), color: TINTA, fontSize: 10.5, fontWeight: 600 } },
        { name: 'Caja', type: 'line', yAxisIndex: 1, data: cajaR, symbol: 'none', lineStyle: { color: AZUL, width: 2 }, endLabel: { show: true, formatter: p => p.value == null ? '' : 'Caja ' + mu(p.value), color: AZUL, fontSize: 10.5, fontWeight: 600 } },
        { name: 'Caja proyectada', type: 'line', yAxisIndex: 1, data: cajaP, symbol: 'none', lineStyle: { color: AZUL, width: 2, type: [5, 4] }, endLabel: { show: true, formatter: p => p.value == null ? '' : 'Proyectada ' + mu(p.value), color: AZUL, fontSize: 10.5 } },
        { type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } }]
    });
    window.addEventListener('resize', () => ch.resize());
    $('#lr-sub').textContent = `${st.medida === 'rep' ? 'ROIC repetible' : 'ROIC total'} de 12 meses ${uni === 'cons' ? 'de la empresa' : 'de ' + NOMU[uni]} y WACC de la empresa · caja consolidada · ${x[0]} a ${x[x.length - 1]}${ctx.horTxt ? ' · ' + ctx.horTxt() : ''}`;

    // ---- lectura: ¿más líquido y menos rentable? correlación y cambio en el período
    const reales = filas.filter(f => f.roic != null && f.caja != null);
    let lec = '';
    if (reales.length >= 4) {
      const a = reales.map(f => f.caja / 1e6), b = reales.map(f => f.roic - f.wacc);
      const ma = a.reduce((s, v) => s + v, 0) / a.length, mb = b.reduce((s, v) => s + v, 0) / b.length;
      const cov = a.reduce((s, v, i) => s + (v - ma) * (b[i] - mb), 0), r = cov / Math.sqrt(a.reduce((s, v) => s + (v - ma) ** 2, 0) * b.reduce((s, v) => s + (v - mb) ** 2, 0));
      const i0 = reales[0], i1 = reales[reales.length - 1], dC = (i1.caja - i0.caja) / 1e6, dS = (i1.roic - i1.wacc) - (i0.roic - i0.wacc);
      const verdes = reales.filter(f => f.roic >= f.wacc).length;
      lec = `<div class="recuadro-resumen"><b>Lectura.</b> De ${lab(i0.ym)} a ${lab(i1.ym)} la caja ${dC >= 0 ? 'subió' : 'bajó'} ${Math.abs(dC).toFixed(1).replace('.', ',')} M (de ${mu(i0.caja / 1e6)} a ${mu(i1.caja / 1e6)}) y el spread ${st.medida === 'rep' ? 'repetible ' : ''}${dS >= 0 ? 'mejoró' : 'empeoró'} ${Math.abs(dS * 100).toFixed(1).replace('.', ',')} pp (de ${(((i0.roic - i0.wacc) * 100).toFixed(1)).replace('.', ',')} a ${(((i1.roic - i1.wacc) * 100).toFixed(1)).replace('.', ',')} pp).
        Creó valor en ${verdes} de ${reales.length} períodos. Correlación entre caja y spread: <b>${r.toFixed(2).replace('.', ',')}</b> ${r < -0.3 ? '(más caja vino con menos rentabilidad)' : r > 0.3 ? '(caja y rentabilidad se movieron juntas)' : '(sin relación clara)'}.
        <br><br><b>Por qué puede pasar.</b> La caja de DESAB no entra en el capital que se le cobra al negocio (deudores, stock, bienes de uso y un mes de estructura): una caja alta no baja el ROIC por sí misma. Lo que la vuelve un problema es <i>de dónde sale</i> y <i>qué rinde</i>: si la financian los proveedores (hoy 140 días de plazo) mientras el margen repetible cae, la empresa acumula liquidez prestada y el negocio rinde menos que el WACC; y si esos fondos quedan en pesos o sin colocar, rinden por debajo de su costo (los pesos ociosos costaron 4,58 M desde EJ15, posición financiera óptima). Para separar las dos cosas, mirá la caja contra el capital en
        <a href="#/spread">Spread y EVA</a>, la posición en <a href="#/posicion-optima">Posición financiera óptima</a> y las causas del margen en <a href="#/roic">ROIC repetible</a>.</div>`;
    }
    $('#lr-lec').innerHTML = lec;
  }
  function seg(id, ops, act) { return `<span class="seg" id="${id}">${ops.map(([v, t]) => `<button data-v="${v}" class="${v === act ? 'act' : ''}">${t}</button>`).join('')}</span>`; }
  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['liquidez-roic', '¿Más líquido y menos rentable?', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-paso', 'Rentabilidad y valor', [['liquidez-roic', 'Liquidez contra rentabilidad']]]);
})();
