/* Capital empleado de DESAB por usos y por fuentes (pedido de JPR del 30/11/2026).
   Fuentes = deudas financieras + patrimonio neto − activos no operativos.
   Usos = caja operativa + bienes de cambio + clientes − proveedores + bienes de uso + otros activos y pasivos operativos netos.
   Lo negativo (proveedores, deudas del giro, activos no operativos) se dibuja debajo del cero, para que se vea qué resta. */
(function () {
  const COL = { 'Caja operativa': '#7FA6C4', 'Cheques de clientes en cartera': '#4F8FBF', 'Clientes': '#006BA2', 'Bienes de cambio': '#3EBCD2', 'Bienes de uso': '#379A8B', 'Otros activos operativos': '#9CC3DE', 'Posición de IVA': '#6C8EBF',
    'Proveedores': '#B3261E', 'Deudas fiscales y otras del giro': '#E07A73', 'Patrimonio neto': '#1F2E3C', 'Deudas financieras': '#5A6E7A', 'Deudas financieras con costo': '#5A6E7A', 'Préstamos a tasa 0': '#379A8B', 'Proveedores sin costo': '#E58A84', 'Proveedores con costo': '#B3261E', 'Activos no operativos': '#C9A227',
    'Excedente de caja (sobre un mes de estructura)': '#E3C567', 'Cuenta comitente (inversión financiera)': '#C9A227', 'Inversiones en sociedades (ROAGRO, Wetpampean, LS)': '#A8861A', 'Inversiones permanentes (UTE)': '#8A6D12', 'Inversiones en sociedades': '#A8861A', 'Cuenta comitente': '#C9A227', 'Excedente de caja': '#E3C567' };

  async function vista(app, ctx) {
    const { api, encab, kpi, graf, esc, F, D, nivelAsientos } = ctx;
    const G = window.G;
    const d = await api('/api/pentagono/capital-empleado');
    const C0 = d.cierres, ult = C0[C0.length - 1], E = d.ejercicios, e26 = E[E.length - 1];
    const lbl = m => m.endsWith('-06') ? 'EJ' + m.slice(2, 4) : F.mes(m);
    let sel = C0.length - 1;
    const kU = ult.cierre['K usos'], kJ = e26.K;
    app.innerHTML = `${encab('1 · Qué pasó › Rentabilidad y valor', 'El capital que DESAB emplea es ' + F.mu(kU) + ' (' + F.mesL(ult.ym) + '), no ' + F.mu(e26.K_bruto),
      'Por los dos caminos da lo mismo: lo que usa la operación (clientes y sus cheques, stock, bienes de uso, otros créditos, posición de IVA y un mes de estructura de caja, menos proveedores, deudas del giro y préstamos a tasa 0) es lo que ponen el patrimonio y la deuda financiera con costo, descontado lo que no está en el negocio.')}
      <div class="kpis">${kpi('Capital empleado', F.mu(kU), 'al cierre de ' + F.mesL(ult.ym) + ' · usos = fuentes')}${kpi('Capital empleado EJ26', F.mu(kJ), 'promedio jul-25 a jun-26 · antes (bruto) ' + F.mu(e26.K_bruto))}
        ${kpi('ROIC EJ26', F.p(e26.roic), 'NOPAT ' + F.mu(e26.nopat) + ' ÷ ' + F.mu(kJ) + ' · antes ' + F.p(e26.roic_bruto))}${kpi('WACC EJ26', F.p(e26.wacc), 'patrimonio y deuda con costo · antes ' + F.p(e26.wacc_bruto))}
        ${kpi('Spread EJ26', F.pp(e26.spread), 'ROIC − WACC', e26.spread >= 0 ? 'ok' : 'no')}${kpi('EVA EJ26', F.mu(e26.eva), 'NOPAT − WACC × ' + F.mu(kJ) + ' · antes ' + F.mu(e26.eva_bruto), e26.eva >= 0 ? 'ok' : 'no')}</div>
      <div id="ce-costo"></div>
      <div class="regla-roja"></div>
      <div class="sobre">Usos contra fuentes</div><h2 class="tit2" style="margin-top:0">Lo que usa la operación y quién lo pone, al cierre de cada ejercicio</h2>
      <div class="ctrl">Mostrar ${'<span class="seg" id="ce-h"><button data-v="8" class="act">Últimos 8 cierres</button><button data-v="all">Toda la serie</button></span>'}<span class="nota">Arriba, <b>el capital empleado</b>: da lo mismo por los dos caminos. Abajo, un panel por componente, ordenados por tamaño y <b>todos con la misma escala</b> (usos y fuentes): se comparan de un vistazo. Lo que resta va en rojo, debajo del cero. Al lado del nombre, el valor y los días de venta del último cierre. Tocá un punto para abrir ese cierre.</span></div>
      <div class="rejilla r2">
        <div class="graf"><div class="t">Por los usos</div><div class="sub">M USD · caja, clientes, stock y bienes de uso, menos lo que financian los proveedores</div><div id="ce-gu"></div></div>
        <div class="graf"><div class="t">Por las fuentes</div><div class="sub">M USD · patrimonio y bancos, menos lo que no está en el negocio</div><div id="ce-gf"></div></div>
      </div>
      <div class="ley-ce" id="ce-ley" style="display:flex;flex-wrap:wrap;gap:6px 16px;font:12px var(--sans);margin:6px 0 2px"></div>
      <p class="nota">Fuente: mayor de Clarion, saldos en pesos ÷ dólar de cierre de cada mes.</p>
      <div id="ce-det"></div>
      <div class="regla-roja"></div><h2 class="tit2" style="margin-top:0">Rentabilidad con cada definición de capital</h2>
      <div class="tabla-env"><table class="t"><thead><tr><th>Ejercicio</th><th>Capital bruto</th><th>Capital empleado</th><th>NOPAT bruto</th><th>NOPAT empleado</th><th>ROIC bruto</th><th>ROIC empleado</th><th>WACC bruto</th><th>WACC empleado</th><th>Spread empleado</th><th>EVA bruto</th><th>EVA empleado</th></tr></thead><tbody>
        ${E.map(x => `<tr><td>EJ${String(x.ej).slice(2)}</td><td class="n">${F.m(x.K_bruto)}</td><td class="n"><b>${F.m(x.K)}</b></td><td class="n">${F.m(x.nopat_bruto)}</td><td class="n">${F.m(x.nopat)}</td><td class="n">${F.p(x.roic_bruto)}</td><td class="n"><b>${x.roic != null ? F.p(x.roic) : '–'}</b></td><td class="n">${F.p(x.wacc_bruto)}</td><td class="n">${x.wacc != null ? F.p(x.wacc) : '–'}</td><td class="n ${x.spread != null ? F.signo(x.spread) : ''}">${x.spread != null ? F.pp(x.spread) : '–'}</td><td class="n ${F.signo(x.eva_bruto)}">${F.m(x.eva_bruto)}</td><td class="n ${x.eva != null ? F.signo(x.eva) : ''}"><b>${x.eva != null ? F.m(x.eva) : '–'}</b></td></tr>`).join('')}
      </tbody></table></div>
      <p class="nota">M USD, cifras oficiales de cada ejercicio: capital = promedio de los 12 meses (julio a junio) del capital empleado; el gráfico de arriba muestra el cierre de junio. <b>NOPAT empleado</b> = NOPAT bruto − interés implícito de los proveedores con interés × (1 − 35 %): si los proveedores restan en el capital, su costo queda dentro del costo de la mercadería y no se suma al resultado. <b>WACC empleado</b> = patrimonio × Ke + deudas financieras (todas, con y sin costo; Kd = costo efectivo medido de la cartera) × Kd × (1 − 35 %), sobre patrimonio + deudas financieras. <b>Caja operativa</b> = un mes de estructura; lo que sobra es excedente de caja y resta en las fuentes con las inversiones. Cuando el capital empleado es chico o negativo (EJ13–EJ15: los proveedores financiaban más que todo el activo operativo), el ROIC no tiene sentido: se lee el EVA en dólares. ${esc(d.nota)}</p>`;
    // ---------- gráficos propios: etiquetas que no se pisan (sólo en tramos con lugar), totales arriba, mismo eje en usos y fuentes
    const css = getComputedStyle(document.documentElement), SANS = (css.getPropertyValue('--sans') || 'IBM Plex Sans Condensed, Arial Narrow, sans-serif').trim();
    const TINTA = (css.getPropertyValue('--tinta') || '#121212').trim(), GRIS = '#6B6B6B';
    const n1 = v => (Math.abs(v) >= 10 ? v.toFixed(0) : v.toFixed(1)).replace('.', ',');
    const charts = [];
    const montarEC = id => { const el = document.getElementById(id); const old = echarts.getInstanceByDom(el); if (old) old.dispose(); const c = echarts.init(el, null, { renderer: 'svg' }); charts.push(c); return c; };
    window.addEventListener('resize', () => charts.forEach(c => !c.isDisposed() && c.resize()));
    let hor = '8', OPT = null, VD = 1;
    const dv = v => VD > 0 ? Math.round(v / VD).toLocaleString('es-AR') + ' días' : '–';     // M USD → días de venta del cierre
    function apilado() {
      const C1 = hor === 'all' ? C0 : C0.slice(-8), cats = C1.map(c => lbl(c.ym));
      // sin columnas apiladas: una línea por componente (lo que resta, debajo del cero) y el capital empleado como línea negra gruesa.
      // Usos y fuentes comparten la misma escala, para que el mismo capital se vea igual de alto en los dos.
      const todos = d.usos.concat(d.fuentes, ['K usos', 'K fuentes']);
      const vals = C1.flatMap(cc => todos.map(k => cc.cierre[k]).filter(v => v != null && isFinite(v)));
      const top = Math.max(0, ...vals), bot = Math.min(0, ...vals);
      const paso = top - bot > 60 ? 20 : top - bot > 25 ? 10 : 5;
      const ymax = Math.ceil(top * 1.08 / paso) * paso, ymin = Math.floor(bot * 1.08 / paso) * paso;
      // paneles chicos (small multiples): arriba el capital empleado con área; abajo un panel por componente, todos con la misma escala,
      // ordenados por tamaño. Sin leyenda: el nombre va en cada panel con su último valor y sus días de venta.
      const ultC = C1[C1.length - 1], vdU = (ultC.cierre['Ventas 12m'] || 0) / 365;
      const comp = C1.flatMap(cc => d.usos.concat(d.fuentes).map(k => cc.cierre[k]).filter(v => v != null && isFinite(v)));
      const mTop = Math.max(0, ...comp), mBot = Math.min(0, ...comp);
      const mPaso = mTop - mBot > 60 ? 20 : 10, mMax = Math.ceil(mTop / mPaso) * mPaso, mMin = Math.floor(mBot / mPaso) * mPaso;
      const kMax = Math.ceil(Math.max(...C1.map(cc => Math.max(cc.cierre['K usos'] || 0, cc.cierre['K fuentes'] || 0))) * 1.12 / 10) * 10;
      const abrirC = j => { if (j == null || j < 0 || j >= C1.length) return; sel = C0.indexOf(C1[j]); detalle(); document.getElementById('ce-det').scrollIntoView({ behavior: 'smooth', block: 'start' }); };
      const tipo = { backgroundColor: '#fff', borderColor: '#D0CCC4', textStyle: { fontFamily: SANS, color: TINTA, fontSize: 12 } };
      const multiples = (id, ks, tot, nombre) => {
        const el = document.getElementById(id); el.style.height = 'auto';
        const orden = ks.slice().sort((a, b) => Math.abs(ultC.cierre[b] || 0) - Math.abs(ultC.cierre[a] || 0));
        const fmtD = v => vdU > 0 ? Math.round(Math.abs(v) / vdU) + ' d' : '';
        el.innerHTML = `<div id="${id}-k" style="height:190px"></div>
          <div data-sin-cfo style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:14px 20px;margin-top:10px">${orden.map((k, i) => { const v = ultC.cierre[k] || 0;
            return `<div style="border-top:1px solid var(--tinta,#121212);padding-top:5px"><div style="font:600 12px ${SANS};color:${TINTA};white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="${esc(k)}">${esc(k)}</div>
              <div style="font:400 12px ${SANS};color:${v < 0 ? '#B3261E' : '#6B6B6B'};font-variant-numeric:tabular-nums">${v >= 0 ? '' : '−'}${n1(Math.abs(v))} M · ${fmtD(v)}</div><div id="${id}-m${i}" style="height:76px"></div></div>`; }).join('')}</div>`;
        // capital empleado: línea negra con área suave y el valor en cada cierre
        const ck = montarEC(id + '-k');
        ck.setOption({
          animationDuration: 500, textStyle: { fontFamily: SANS }, grid: { left: 4, right: 18, top: 24, bottom: 20, containLabel: true },
          xAxis: { type: 'category', data: cats, boundaryGap: false, axisTick: { show: false }, axisLine: { lineStyle: { color: TINTA } }, axisLabel: { color: GRIS, fontSize: 11, hideOverlap: true } },
          yAxis: { type: 'value', min: Math.min(0, Math.floor(Math.min(...C1.map(cc => cc.cierre[tot] || 0)) / 10) * 10), max: kMax, splitNumber: 3, axisLabel: { show: false }, splitLine: { lineStyle: { color: '#ECEAE5' } } },
          tooltip: { trigger: 'axis', ...tipo, formatter: ps => { const cc = C1[ps[0].dataIndex], vd = (cc.cierre['Ventas 12m'] || 0) / 365; return `<b>${F.mesL(cc.ym)}</b><br>Capital empleado (${nombre}): <b>${F.mu(cc.cierre[tot])}</b>${vd > 0 ? ' · ' + Math.round(cc.cierre[tot] / vd) + ' días de venta' : ''}<div style="color:#6B6B6B;margin-top:3px">= suma de los paneles de abajo · tocá para abrir el cierre</div>`; } },
          series: [{ type: 'line', data: C1.map(cc => cc.cierre[tot]), smooth: 0.25, symbol: 'circle', symbolSize: 6, showSymbol: C1.length <= 12,
            lineStyle: { color: '#000', width: 2.6 }, itemStyle: { color: '#000', borderColor: '#fff', borderWidth: 1.5 },
            areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: 'rgba(0,107,162,0.22)' }, { offset: 1, color: 'rgba(0,107,162,0.02)' }] } },
            label: { show: true, position: 'top', distance: 6, fontFamily: SANS, fontSize: 11.5, fontWeight: 700, color: '#000', formatter: p => n1(p.value) }, labelLayout: { hideOverlap: true } }]
        });
        ck.getZr().on('click', e => { const pt = [e.offsetX, e.offsetY]; if (ck.containPixel({ gridIndex: 0 }, pt)) abrirC(Math.round(ck.convertFromPixel({ xAxisIndex: 0 }, pt[0]))); });
        // un panel por componente, misma escala en todos (usos y fuentes): lo que suma en su color, lo que resta en rojo, debajo del cero
        orden.forEach((k, i) => {
          const m = montarEC(id + '-m' + i), col = COL[k] || '#5A6E7A', datos = C1.map(cc => cc.cierre[k] != null ? cc.cierre[k] : null);
          const neg = (ultC.cierre[k] || 0) < 0, cl = neg ? '#B3261E' : col;
          m.setOption({
            animation: false, grid: { left: 0, right: 0, top: 4, bottom: 4 },
            xAxis: { type: 'category', data: cats, boundaryGap: false, show: false }, yAxis: { type: 'value', min: mMin, max: mMax, show: false },
            tooltip: { trigger: 'axis', ...tipo, formatter: ps => { const cc = C1[ps[0].dataIndex], v = cc.cierre[k], vd = (cc.cierre['Ventas 12m'] || 0) / 365; return `<b>${esc(k)}</b> · ${F.mesL(cc.ym)}<br>${v != null ? (v >= 0 ? '+ ' : '− ') + F.mu(Math.abs(v)) : '–'}${vd > 0 && v != null ? ' · ' + Math.round(v / vd) + ' días de venta' : ''}<br><span style="color:#6B6B6B">${F.p((v || 0) / (cc.cierre[tot] || 1))} del capital empleado · tocá para abrir el cierre</span>`; } },
            series: [{ type: 'line', data: datos, symbol: 'none', smooth: 0.25, lineStyle: { color: cl, width: 1.6 },
              areaStyle: { color: cl, opacity: 0.14, origin: 0 },
              markLine: { silent: true, symbol: 'none', label: { show: false }, lineStyle: { color: '#C9C5BD', width: 1, type: 'solid' }, data: [{ yAxis: 0 }] } }]
          });
          m.getZr().on('click', e => abrirC(Math.round(m.convertFromPixel({ xAxisIndex: 0 }, e.offsetX))));
        });
      };
      multiples('ce-gu', d.usos, 'K usos', 'usos'); multiples('ce-gf', d.fuentes, 'K fuentes', 'fuentes');
      document.getElementById('ce-ley').innerHTML = '';

    }
    // cascada horizontal: los nombres van a la izquierda (no se pisan) y cada tramo lleva su valor al final
    // tramos de la cascada y su rango (para que usos y fuentes compartan la misma escala)
    function tramosH(ks, x, tot) {
      const items = ks.map(k => ({ n: k, v: x[k] })).concat([{ n: 'Capital empleado', v: x[tot], total: true }]);
      let acc = 0; const base = [], val = [];
      items.forEach(it => { if (it.total) { base.push(0); val.push(it.v); } else { const a0 = acc, a1 = acc + it.v; base.push(Math.min(a0, a1)); val.push(Math.abs(it.v)); acc = a1; } });
      return { items, base, val, lo: Math.min(0, ...base), hi: Math.max(...items.map((it, i) => base[i] + val[i])) };
    }
    function cascadaH(id, ks, x, tot, escala) {
      const c = montarEC(id);
      const { items, base, val } = tramosH(ks, x, tot);
      const color = it => it.total ? '#000' : (COL[it.n] || (it.v >= 0 ? '#379A8B' : '#B3261E'));
      const { lo, hi } = escala || tramosH(ks, x, tot);
      c.setOption({
        animationDuration: 500, textStyle: { fontFamily: SANS },
        grid: { left: 180, right: 96, top: 8, bottom: 22, containLabel: false },
        yAxis: { type: 'category', inverse: true, data: items.map(it => it.n), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: TINTA, fontSize: 12, width: 170, overflow: 'break', formatter: v => v === 'Capital empleado' ? '{b|' + v + '}' : v, rich: { b: { fontWeight: 700, fontSize: 12, color: '#000' } } } },
        xAxis: { type: 'value', min: Math.floor(lo / 10) * 10, max: Math.ceil(hi / 10) * 10, interval: 10, axisLabel: { color: GRIS, fontSize: 11, formatter: v => n1(v) }, splitLine: { lineStyle: { color: '#E3E1DC' } } },
        tooltip: { trigger: 'item', backgroundColor: '#fff', borderColor: '#D0CCC4', textStyle: { fontFamily: SANS, color: TINTA, fontSize: 12 }, formatter: p => p.seriesIndex === 1 ? `<b>${esc(items[p.dataIndex].n)}</b><br>${F.mu(items[p.dataIndex].v)}` : '' },
        series: [
          { type: 'bar', stack: 'w', silent: true, itemStyle: { color: 'transparent' }, data: base, barWidth: 18 },
          { type: 'bar', stack: 'w', barWidth: 18, data: items.map((it, i) => ({ value: val[i], itemStyle: { color: color(it) } })),
            label: { show: true, position: 'right', distance: 6, fontFamily: SANS, fontSize: 12, fontWeight: 600, color: TINTA,
              formatter: p => { const it = items[p.dataIndex]; return (it.total ? '' : it.v >= 0 ? '+' : '−') + n1(Math.abs(it.v)) + (VD > 0 ? '  ·  ' + Math.round(it.v / VD) + ' d' : ''); } } }
        ]
      });
    }
    // waterfall horizontal único: arriba los usos (suman los activos operativos, restan las fuentes sin costo) hasta el capital empleado;
    // abajo las fuentes con costo (patrimonio, bancos y proveedores con costo, menos activos financieros y no operativos) hasta el mismo capital
    function financia(x, activos, libres, afin, K, PN, B, Pc, AF, A) {
      const c = montarEC('ce-b'), NL = String.fromCharCode(10);
      const cp = ['Cuenta comitente', 'Excedente de caja'], lp = ['Inversiones en sociedades', 'Inversiones permanentes (UTE)'];
      const sum = ks => ks.reduce((a, k) => a + A(k), 0);
      const nom = { 'Cheques de clientes en cartera': 'Cheques de clientes', 'Otros activos operativos': 'Otros activos operativos', 'Deudas fiscales y otras del giro': 'Deudas fiscales y otras operativas',
        'Préstamos a tasa 0': 'Préstamos de proveedores a tasa 0', 'Deudas financieras con costo': 'Deuda bancaria con costo' };
      const items = [];
      activos.forEach(k => items.push({ n: nom[k] || k, v: x[k] || 0, k, grupo: 'u' }));
      libres.forEach(k => items.push({ n: '− ' + (nom[k] || k), v: -A(k), k, grupo: 'u', libre: true }));
      items.push({ n: 'Capital empleado (usos)', v: x['K usos'], total: true });
      items.push({ n: ' ', v: null, sep: true });
      items.push({ n: 'Patrimonio neto', v: PN, k: 'Patrimonio neto', grupo: 'f' });
      if (B > 0.0005) items.push({ n: 'Deuda bancaria con costo', v: B, k: 'Deudas financieras con costo', grupo: 'f' });
      items.push({ n: 'Proveedores con costo', v: Pc, k: 'Proveedores con costo', grupo: 'f' });
      items.push({ n: '− Activos financieros (corto plazo)', v: -sum(cp), k: 'Cuenta comitente', grupo: 'f' });
      items.push({ n: '− Activos no operativos (largo plazo)', v: -sum(lp), k: 'Inversiones en sociedades', grupo: 'f' });
      items.push({ n: 'Capital empleado (fuentes)', v: x['K fuentes'], total: true });
      let acc = 0; const base = [], val = [];
      items.forEach(it => {
        if (it.sep) { base.push(null); val.push(null); acc = 0; return; }
        if (it.total) { base.push(0); val.push(it.v); return; }
        const a1 = acc + it.v; base.push(Math.min(acc, a1)); val.push(Math.abs(it.v)); acc = a1;
      });
      const hi = Math.max(...items.map((it, i) => (base[i] || 0) + (val[i] || 0)));
      const color = it => it.total ? 'rgba(55,154,139,0.10)' : (COL[it.k] || (it.v >= 0 ? '#379A8B' : '#B3261E'));
      c.setOption({
        animationDuration: 500, textStyle: { fontFamily: SANS },
        grid: { left: 8, right: 120, top: 8, bottom: 24, containLabel: true },
        yAxis: { type: 'category', inverse: true, data: items.map(it => it.n), axisTick: { show: false }, axisLine: { show: false },
          axisLabel: { color: TINTA, fontSize: 12, width: 250, overflow: 'truncate', formatter: v => v.startsWith('Capital empleado') ? '{b|' + v + '}' : v, rich: { b: { fontWeight: 700, color: '#1F6F62', fontSize: 12.5 } } } },
        xAxis: { type: 'value', min: 0, max: Math.ceil(hi / 10) * 10, splitNumber: 7, axisLabel: { color: GRIS, fontSize: 11, formatter: v => n1(v) }, splitLine: { lineStyle: { color: '#E3E1DC' } } },
        tooltip: { trigger: 'item', backgroundColor: '#fff', borderColor: '#D0CCC4', textStyle: { fontFamily: SANS, color: TINTA, fontSize: 12 },
          formatter: p => { const it = items[p.dataIndex]; if (p.seriesIndex !== 1 || it.sep) return ''; return `<b>${esc(it.n)}</b><br>${F.mu(it.v)} · ${dv(it.v)} de venta` + (it.total ? '<br>usos = fuentes' : ''); } },
        series: [
          { type: 'bar', stack: 'w', silent: true, itemStyle: { color: 'transparent' }, data: base, barWidth: 18 },
          { type: 'bar', stack: 'w', barWidth: 18, data: items.map((it, i) => it.sep ? null : ({ value: val[i], itemStyle: it.total ? { color: color(it), borderColor: '#379A8B', borderWidth: 2, borderType: 'dashed' } : { color: color(it) } })),
            label: { show: true, position: 'right', distance: 6, fontFamily: SANS, fontSize: 12, fontWeight: 600, color: TINTA,
              formatter: p => { const it = items[p.dataIndex]; if (it.sep || it.v == null) return ''; return (it.total ? '' : it.v >= 0 ? '+' : '−') + n1(Math.abs(it.v)) + '  ·  ' + Math.round(it.v / VD) + ' d'; } } }
        ]
      });
      const ver = document.getElementById('ce-ver');
      if (ver) ver.innerHTML = `<b>Verificación:</b> usos ${F.mu(x['K usos'])} = fuentes ${F.mu(x['K fuentes'])} · diferencia ${F.mu(x['K usos'] - x['K fuentes'])}. Capital empleado = ${dv(x['K usos'])} de venta (ciclo de efectivo ${dv(x['K usos'] - (x['Bienes de uso'] || 0))} + bienes de uso ${dv(x['Bienes de uso'] || 0)}).`;
    }
    document.querySelectorAll('#ce-h button').forEach(b => b.onclick = () => { document.querySelectorAll('#ce-h button').forEach(z => z.classList.toggle('act', z === b)); hor = b.dataset.v; apilado(); });
    apilado();

    // ---------- ¿rindió el capital más de lo que costó? costo de cada fuente (WACC devengado) contra el ROIC, y el WACC marginal de hoy
    const EJV = E.filter(x => x.cargo != null && x.K > 1 && x.aporte && x.aporte.length === 3);
    let ejSel = EJV.length - 1;
    const CF = { pn: '#1F2E3C', banco: '#5A6E7A', prov: '#9DB4CC', roic: '#006BA2', sube: '#1F7A5A', baja: '#B3261E' };
    const ejL = x => 'EJ' + String(x.ej).slice(2);
    // fuentes de un ejercicio: monto, peso, tasa antes y después de impuestos, aporte al WACC y costo devengado del año
    function fuentesEj(x) {
      const T = x.T != null ? x.T : 0.35, [aPn, aB, aP] = x.aporte, tot = x.wacc && x.cargo ? null : null;
      const fila = (id, n, monto, w, ap, tasa, escudo) => ({ id, n, monto, w, ap, tasa, neta: w > 0 ? ap / w : 0, escudo, cargo: ap * x.K });
      return { T, filas: [
        fila('prov', 'Proveedores con costo' + (x.fuente_prov ? (x.i_prov_medido ? ' · tasa medida (planes del ejercicio)' : ' · tasa estimada (promedio EJ22–EJ26)') : ''), x.prov_con, x.w_prov_con, aP, x.i_prov, true),
        fila('banco', 'Deuda bancaria con costo' + (x.fuente_kd ? (x.kd_medido ? ' · kd medido (cartera real)' : ' · kd estimado (Rf + spread de EJ26)') : ''), x.con_costo, x.w_banco, aB, x.w_banco > 0 ? aB / x.w_banco / (1 - T) : x.kd, true),
        fila('pn', 'Patrimonio neto', x.pn, x.w_eq, aPn, x.ke, false)] };
    }
    function costoFuentes() {
      const el = document.getElementById('ce-costo'); if (!el || !EJV.length) return;
      const x = EJV[ejSel], { T, filas } = fuentesEj(x), Mg = d.marginal;
      const totM = filas.reduce((a, f) => a + (f.monto || 0), 0), ok = x.eva >= 0;
      const tasaMg = { prov: Mg && Mg.i_prov, banco: Mg && Mg.kd, pn: Mg && Mg.ke };
      el.innerHTML = `<div class="regla-roja"></div><div class="sobre">Lo que rinde contra lo que cuesta</div>
        <h2 class="tit2" style="margin-top:0">En ${ejL(x)} el capital rindió ${F.p(x.roic)} y costó ${F.p(x.wacc)}: ${ok ? 'dejó' : 'faltaron'} ${F.mu(Math.abs(x.eva))} ${ok ? 'por encima de su costo' : 'para pagar su costo'}</h2>
        <div class="ctrl">Ejercicio <span class="seg" id="ce-ej">${EJV.map((e, i) => `<button data-i="${i}" class="${i === ejSel ? 'act' : ''}">${ejL(e)}</button>`).join('')}</span></div>
        <div class="tabla-env"><table class="t"><thead><tr><th>Fuente</th><th>Monto (M USD)</th><th>Participación</th><th>Tasa</th><th>Después de impuestos</th><th>Aporte al WACC</th><th>Costo devengado del año</th><th>Tasa marginal hoy</th></tr></thead><tbody>
          ${filas.map(f => `<tr><td class="izq"><span style="display:inline-block;width:10px;height:10px;background:${CF[f.id]};margin-right:6px"></span>${esc(f.n)}</td><td class="n">${F.m(f.monto)}</td><td class="n">${F.p(f.w)}</td>
            <td class="n">${F.p(f.tasa)}${f.id === 'pn' ? ' (Ke)' : ''}</td><td class="n">${F.p(f.neta)}${f.escudo ? ` <span class="nota">× (1 − ${F.p(T)})</span>` : ' <span class="nota">sin escudo</span>'}</td>
            <td class="n">${F.pp(f.ap)}</td><td class="n">${F.mu(f.cargo)}</td><td class="n">${tasaMg[f.id] != null ? F.p(tasaMg[f.id]) : '–'}</td></tr>`).join('')}
          <tr class="tot" style="border-top:2px solid #000"><td class="izq"><b>Fuentes con costo</b></td><td class="n"><b>${F.m(totM)}</b></td><td class="n"><b>100 %</b></td><td></td><td class="n"><b>WACC ${F.p(x.wacc)}</b></td><td class="n"><b>${F.pp(x.wacc)}</b></td><td class="n"><b>${F.mu(x.cargo)}</b></td><td class="n"><b>${Mg ? F.p(Mg.wacc) : '–'}</b></td></tr>
          <tr><td class="izq">ROIC: NOPAT ÷ capital empleado</td><td class="n">${F.m(x.K)}</td><td></td><td></td><td class="n">${F.p(x.roic)}</td><td></td><td class="n">NOPAT ${F.mu(x.nopat)}</td><td></td></tr>
          <tr class="tot"><td class="izq"><b>EVA = (ROIC − WACC) × capital</b></td><td></td><td></td><td></td><td class="n ${F.signo(x.eva)}"><b>${F.pp(x.roic - x.wacc)}</b></td><td></td><td class="n ${F.signo(x.eva)}"><b>${F.mu(x.eva)}</b></td><td></td></tr>
        </tbody></table></div>
        <p class="nota">Participación = monto ÷ fuentes con costo (${F.m(totM)}; los proveedores sin costo, la tasa 0 y las deudas del giro ya restaron en los usos). Aporte = participación × tasa después de impuestos. <b>Costo devengado del año = aporte × capital empleado promedio ${F.mu(x.K)}</b>: el WACC se aplica al capital empleado, no a las fuentes brutas (la diferencia son los activos fuera del negocio). La tasa de los bancos es el interés de toda la deuda bancaria (${F.p(x.kd)} medido) cargado a la parte con costo. ${Mg ? `Tasa marginal hoy: Ke con Rf ${F.p(Mg.rf)}, ERP ${F.p(Mg.erp)} y EMBI ${F.p(Mg.embi)} al ${esc(Mg.fecha_mercado)}; bancos, la tasa de la cartera con costo de ${F.mesL(Mg.mes)}; proveedores, la tasa de ${F.mesL(Mg.mes)}; pesos de la estructura de ${F.mesL(Mg.mes)}.` : ''}</p>
        <div class="rejilla r2">
          <div class="graf"><div class="t">El costo del capital, fuente por fuente, contra lo que rindió</div><div class="sub">${ejL(x)} · ancho = capital que pone cada fuente (M USD) · alto = su costo después de impuestos · área = lo que cuesta por año</div><div id="ce-mk" style="height:380px"></div>
            <p class="nota">Cada rectángulo es peso × tasa: sumados dan el cargo por el capital (${F.mu(x.cargo)} = WACC ${F.p(x.wacc)} × ${F.mu(x.K)}). La línea azul es el ROIC: el área debajo de ella es el NOPAT (${F.mu(x.nopat)}). La franja entre las dos líneas es el EVA. Fuente: mayor de Clarion y costo de capital oficial (parametros_capital).</p></div>
          <div class="graf"><div class="t">¿Rindió el capital más de lo que costó?</div><div class="sub">M USD por ejercicio · punto azul = NOPAT (ROIC × capital) · círculo gris = cargo por el capital (WACC × capital) · la barra entre los dos es el EVA</div><div id="ce-db" style="height:380px"></div>
            <p class="nota">EVA = NOPAT − WACC × capital = (ROIC − WACC) × capital. Verde: el capital rindió más de lo que costó; rojo: menos. Tocá un ejercicio para ver sus fuentes.</p></div>
        </div>
        <div class="recuadro" style="margin-top:8px"><h4 style="margin:0 0 4px">Cómo se llama cada costo y contra qué se compara</h4>
          <p class="nota" style="font-size:13.5px;line-height:1.55"><b>WACC devengado</b> (no «erogado»): lo que costó el capital del ejercicio, peso × tasa de cada fuente con el interés devengado, se haya pagado o no. El patrimonio no eroga nada y igual cuesta su Ke: por eso «erogado» no sirve. Se compara con el <b>ROIC del mismo ejercicio</b>: es la medición del EVA (${ejL(x)}: ${F.p(x.roic)} contra ${F.p(x.wacc)}).<br>
          <b>WACC marginal</b>: lo que cuesta hoy la próxima unidad de financiamiento, con las tasas de hoy (${Mg ? F.p(Mg.wacc) : '–'}). Se compara con el <b>rendimiento de la próxima inversión</b> (RONIC: el ROIC del capital nuevo), no con el ROIC promedio: decide si conviene crecer o tomar deuda. Comparar el ROIC promedio con el costo marginal mezcla la foto con la decisión.</p></div>`;
      el.querySelectorAll('#ce-ej button').forEach(b => b.onclick = () => { ejSel = +b.dataset.i; costoFuentes(); });
      // marimekko: rectángulos de ancho = peso × K y alto = costo neto, ordenados de más barata a más cara
      const fs = filas.slice().sort((a, b) => a.neta - b.neta);
      let x0 = 0; const rect = fs.map(f => { const w = f.w * x.K, r = [x0, x0 + w, f.neta, f.n, f.cargo, f.id, f.w, f.tasa]; x0 += w; return r; });
      const ymax = Math.ceil(Math.max(x.roic, ...fs.map(f => f.neta), Mg ? Mg.ke : 0) * 100 / 2 + 0.5) * 2 / 100;
      const mk = montarEC('ce-mk');
      const lo = Math.min(x.roic, x.wacc), hi = Math.max(x.roic, x.wacc);
      const caro = rect.slice().sort((a, b) => b[2] - a[2])[0];
      mk.setOption({
        etq: { lectura: `Con ${esc(F.mu(x.K))} de capital, el ROIC de <b>${esc(F.p(x.roic))}</b> ${ok ? 'está sobre el' : 'está debajo del'} WACC de <b>${esc(F.p(x.wacc))}</b>: EVA <b>${esc(F.mu(x.eva))}</b> en ${esc(ejL(x))}.` + (caro ? ` La fuente más cara es ${esc(caro[3])} (${esc(F.p(caro[2]))} neto), con ${esc(F.p(caro[6]))} del capital.` : '') },
        animationDuration: 400, textStyle: { fontFamily: SANS },
        grid: { left: 8, right: 118, top: 14, bottom: 30, containLabel: true },
        xAxis: { type: 'value', min: 0, max: x.K, axisLabel: { color: GRIS, fontSize: 11, formatter: v => n1(v) }, splitLine: { show: false }, axisLine: { lineStyle: { color: TINTA } }, name: 'M USD de capital', nameLocation: 'middle', nameGap: 22, nameTextStyle: { color: GRIS, fontSize: 11 } },
        yAxis: { type: 'value', min: 0, max: ymax, axisLabel: { color: GRIS, fontSize: 11, formatter: v => (v * 100).toFixed(0) + ' %' }, splitLine: { lineStyle: { color: '#E3E1DC' } } },
        tooltip: { trigger: 'item', backgroundColor: '#fff', borderColor: '#D0CCC4', textStyle: { fontFamily: SANS, color: TINTA, fontSize: 12 },
          formatter: p => { if (p.seriesName !== 'fuentes') return p.seriesName === 'eva' ? `<b>EVA ${ejL(x)}</b><br>(${F.p(x.roic)} − ${F.p(x.wacc)}) × ${F.mu(x.K)} = <b>${F.mu(x.eva)}</b>` : ''; const r = p.value;
            return `<b>${esc(r[3])}</b><br>peso ${F.p(r[6])} × capital ${F.mu(x.K)} = ${F.mu(r[1] - r[0])}<br>costo ${F.p(r[7])}${r[5] === 'pn' ? ' (Ke)' : ' × (1 − ' + F.p(T) + ')'} = ${F.p(r[2])}<br>costo devengado del año: ${F.mu(r[1] - r[0])} × ${F.p(r[2])} = <b>${F.mu(r[4])}</b>`; } },
        series: [
          { name: 'eva', type: 'custom', z: 1, data: [[0, x.K, lo, hi]], renderItem: (pr, api) => { const a = api.coord([api.value(0), api.value(3)]), b = api.coord([api.value(1), api.value(2)]);
              return { type: 'rect', shape: { x: a[0], y: a[1], width: b[0] - a[0], height: b[1] - a[1] }, style: { fill: ok ? CF.sube : CF.baja, opacity: 0.16 } }; } },
          { name: 'fuentes', type: 'custom', z: 2, data: rect, renderItem: (pr, api) => {
              const a = api.coord([api.value(0), api.value(2)]), b = api.coord([api.value(1), 0]), w = b[0] - a[0], h = b[1] - a[1], r = rect[pr.dataIndex];
              const lab = w > 46 ? [{ type: 'text', style: { x: a[0] + w / 2, y: a[1] - 6, text: F.p(r[2]), fill: TINTA, font: '600 11.5px ' + SANS, textAlign: 'center', textVerticalAlign: 'bottom' } },
                { type: 'text', style: { x: a[0] + w / 2, y: a[1] + h / 2, text: n1(r[4]) + ' M', fill: r[5] === 'prov' ? TINTA : '#fff', font: '700 12px ' + SANS, textAlign: 'center', textVerticalAlign: 'middle' } }] : [];
              return { type: 'group', children: [{ type: 'rect', shape: { x: a[0], y: a[1], width: w, height: h }, style: { fill: CF[r[5]], stroke: '#fff', lineWidth: 1.5 } }, ...lab] }; } },
          { name: 'ROIC', type: 'line', z: 4, symbol: 'none', silent: true, data: [[0, x.roic], [x.K, x.roic]], lineStyle: { color: CF.roic, width: 2.5 },
            endLabel: { show: true, formatter: `ROIC ${F.p(x.roic)}\nNOPAT ${F.mu(x.nopat)}`, color: CF.roic, fontWeight: 700, fontSize: 11.5, fontFamily: SANS } },
          { name: 'WACC', type: 'line', z: 4, symbol: 'none', silent: true, data: [[0, x.wacc], [x.K, x.wacc]], lineStyle: { color: TINTA, width: 1.5, type: 'dashed' },
            endLabel: { show: true, formatter: `WACC ${F.p(x.wacc)}\ncargo ${F.mu(x.cargo)}`, color: TINTA, fontSize: 11.5, fontFamily: SANS, offset: [0, x.roic > x.wacc ? 14 : -14] } }
        ]
      });
      // pesas por ejercicio: NOPAT contra cargo por el capital; la barra que los une es el EVA
      const db = montarEC('ce-db'), cats = EJV.map(ejL);
      const vals = EJV.flatMap(e => [e.nopat, e.cargo]), dmin = Math.min(0, ...vals), dmax = Math.max(...vals);
      db.setOption({
        animationDuration: 400, textStyle: { fontFamily: SANS },
        grid: { left: 8, right: 14, top: 22, bottom: 24, containLabel: true },
        xAxis: { type: 'category', data: cats, axisTick: { show: false }, axisLine: { lineStyle: { color: TINTA } }, axisLabel: { color: TINTA, fontSize: 11.5, interval: 0, hideOverlap: true } },
        yAxis: { type: 'value', min: Math.floor(dmin), max: Math.ceil(dmax + 0.5), axisLabel: { color: GRIS, fontSize: 11, formatter: v => n1(v) }, splitLine: { lineStyle: { color: '#E3E1DC' } } },
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0,0,0,.04)' } }, backgroundColor: '#fff', borderColor: '#D0CCC4', textStyle: { fontFamily: SANS, color: TINTA, fontSize: 12 },
          formatter: ps => { const e = EJV[ps[0].dataIndex]; return `<b>${ejL(e)}</b> · capital empleado ${F.mu(e.K)}<br>NOPAT = ROIC ${F.p(e.roic)} × ${F.mu(e.K)} = <b>${F.mu(e.nopat)}</b><br>cargo = WACC ${F.p(e.wacc)} × ${F.mu(e.K)} = <b>${F.mu(e.cargo)}</b><br>EVA = (${F.p(e.roic)} − ${F.p(e.wacc)}) × ${F.mu(e.K)} = <b style="color:${e.eva >= 0 ? CF.sube : CF.baja}">${F.mu(e.eva)}</b>`; } },
        series: [
          { name: 'EVA', type: 'custom', z: 2, data: EJV.map((e, i) => [i, e.nopat, e.cargo, e.eva]), renderItem: (pr, api) => {
              const a = api.coord([api.value(0), api.value(1)]), b = api.coord([api.value(0), api.value(2)]), pos = api.value(3) >= 0, sel = pr.dataIndex === ejSel;
              const top = Math.min(a[1], b[1]);
              return { type: 'group', children: [
                { type: 'rect', shape: { x: a[0] - 3, y: top, width: 6, height: Math.abs(a[1] - b[1]) }, style: { fill: pos ? CF.sube : CF.baja, opacity: sel ? 0.9 : 0.55 } },
                { type: 'text', style: { x: a[0] + 8, y: (a[1] + b[1]) / 2, text: (pos ? '+' : '−') + n1(Math.abs(api.value(3))), fill: pos ? CF.sube : CF.baja, font: '700 11px ' + SANS, textVerticalAlign: 'middle' } }] }; } },
          { name: 'Cargo por el capital', type: 'scatter', z: 3, symbolSize: 11, data: EJV.map(e => e.cargo), itemStyle: { color: '#fff', borderColor: '#5A6E7A', borderWidth: 2 } },
          { name: 'NOPAT', type: 'scatter', z: 4, symbolSize: 10, data: EJV.map(e => e.nopat), itemStyle: { color: CF.roic } }
        ]
      });
      db.on('click', p => { ejSel = p.dataIndex; costoFuentes(); });
    }
    costoFuentes();
    function detalle() {
      const c = C0[sel], x = c.cierre, el = document.getElementById('ce-det');
      VD = (x['Ventas 12m'] || 0) / 365;
      // ejercicio de referencia para costos y fórmulas: el del cierre (junio) o el último cerrado
      const ejC = +c.ym.slice(0, 4) + (+c.ym.slice(5, 7) >= 7 ? 1 : 0), ER = E.find(e => e.ej === ejC) || E[E.length - 1];
      const ke = ER.ke, ip = x['tasa proveedores con costo'] || ER.i_prov || 0, kdc = (d.cartera && c.ym >= d.cartera.mes ? d.cartera.kd_con_costo : null) || ER.kd || 0, T = 0.35;
      const A = k => Math.abs(x[k] || 0);
      const activos = ['Posición de IVA', 'Caja operativa', 'Cheques de clientes en cartera', 'Clientes', 'Bienes de cambio', 'Otros activos operativos', 'Bienes de uso'];
      const libres = ['Proveedores sin costo', 'Préstamos a tasa 0', 'Deudas fiscales y otras del giro'];
      const afin = ['Cuenta comitente', 'Excedente de caja', 'Inversiones en sociedades', 'Inversiones permanentes (UTE)'];
      const K = x['K usos'], PN = x['Patrimonio neto'], B = A('Deudas financieras con costo'), Pc = A('Proveedores con costo'), AF = afin.reduce((a, k) => a + A(k), 0);
      const costo = { 'Patrimonio neto': ke, 'Deudas financieras con costo': kdc * (1 - T), 'Proveedores con costo': ip * (1 - T) };
      const cAnual = PN * ke + B * kdc * (1 - T) + Pc * ip * (1 - T), wacc = cAnual / (PN + B + Pc);
      const fu = (k, v, cls) => `<tr class="${cls || ''}"><td class="izq">${k}</td><td class="n">${F.mu(v)}</td><td class="n">${dv(v)}</td>`;
      const usosT = activos.map(k => fu(esc(k), x[k] || 0) + '<td></td></tr>').join('') +
        `<tr class="tot"><td class="izq">Activo operativo</td><td class="n">${F.mu(activos.reduce((a, k) => a + (x[k] || 0), 0))}</td><td class="n">${dv(activos.reduce((a, k) => a + (x[k] || 0), 0))}</td><td></td></tr>` +
        libres.map(k => fu('− ' + esc(k), x[k] || 0) + '<td class="n">0 %</td></tr>').join('');
      const fuentesT = ['Patrimonio neto', 'Deudas financieras con costo', 'Proveedores con costo'].map(k => fu(esc(k === 'Deudas financieras con costo' ? 'Deuda bancaria con costo' : k), A(k)) +
        `<td class="n">${F.p(k === 'Patrimonio neto' ? ke : k === 'Proveedores con costo' ? ip : kdc)}${k === 'Patrimonio neto' ? ' (Ke)' : ' × (1 − 35 %)'}</td></tr>`).join('') +
        afin.filter(k => A(k) > 0.0005).map(k => fu('− ' + esc(k), -A(k)) + '<td class="n">fuera del negocio</td></tr>').join('');
      const ext = (ER.margen != null && ER.K) ? { roic: ER.roic, mg: ER.margen, rot: ER.ventas / ER.K, nop: ER.nopat, Ke: ER.K, w: ER.wacc, eva: ER.eva } : null;
      // ROE de la operación financiada: NOPAT − intereses después de impuestos, sobre el patrimonio; D = capital − patrimonio (deuda neta)
      const intDT = (ER.banco || 0) * (ER.kd || 0) * (1 - T) + (ER.prov_con || 0) * (ER.i_prov || 0) * (1 - T);
      const Dn = ER.K - (ER.pn || 0), kdn = Dn ? intDT / Dn : 0, roe = ER.pn ? (ER.nopat - intDT) / ER.pn : null;
      el.innerHTML = `<h3 style="margin-top:14px">${F.mesL(c.ym)}: capital empleado ${F.mu(K)} = ${dv(K)} de venta, financiado al ${F.p(wacc)}</h3>
        <div class="sobre">La igualdad</div>
        <div class="rejilla r2">
          <div><h4>Usos: lo que la operación necesita</h4><div class="tabla-env"><table class="t"><thead><tr><th>Componente</th><th>M USD</th><th>Días de venta</th><th>Costo</th></tr></thead><tbody>${usosT}
            <tr class="tot" style="border-top:2px solid #000"><td class="izq"><b>Capital empleado</b></td><td class="n"><b>${F.mu(K)}</b></td><td class="n"><b>${dv(K)}</b></td><td></td></tr></tbody></table></div></div>
          <div><h4>Fuentes: quién lo financia y a qué costo</h4><div class="tabla-env"><table class="t"><thead><tr><th>Fuente</th><th>M USD</th><th>Días de venta</th><th>Costo</th></tr></thead><tbody>${fuentesT}
            <tr class="tot" style="border-top:2px solid #000"><td class="izq"><b>Capital empleado</b></td><td class="n"><b>${F.mu(x['K fuentes'])}</b></td><td class="n"><b>${dv(x['K fuentes'])}</b></td><td class="n"><b>WACC ${F.p(wacc)}</b></td></tr></tbody></table></div>
            <p class="nota">WACC = (patrimonio ${F.mu(PN)} × ${F.p(ke)} + bancos ${F.mu(B)} × ${F.p(kdc)} × 0,65 + proveedores con costo ${F.mu(Pc)} × ${F.p(ip)} × 0,65) ÷ ${F.mu(PN + B + Pc)} = ${F.mu(cAnual)} por año ÷ ${F.mu(PN + B + Pc)} = <b>${F.p(wacc)}</b>. Usos − fuentes = ${F.mu(K - x['K fuentes'])}.</p></div>
        </div>
        ${(() => {   // a qué tasa se financian los días del capital empleado y cuánto rinden: todo en 12 meses al mes del cierre (Pentágono)
          const fs = ctx.fila ? ctx.fila(c.ym) : null; if (!fs) return '';
          const roic = fs.roic, roicR = fs.roic_rep, w = fs.wacc, K12 = fs.K_p, costo = w * K12, dias12 = K12 / VD, ok = roic >= w;
          return `<div class="recuadro ${ok ? 'especial' : 'alerta'}" style="margin:10px 0 6px"><h3 style="margin:0 0 8px">Los ${Math.round(dias12)} días de capital empleado se financian al ${F.p(w)} y rinden ${F.p(roic)}</h3>
            <div class="kpis">${kpi('Tasa de financiamiento', F.p(w), 'WACC de 12 meses a ' + F.mesL(c.ym) + ' · con los saldos del cierre: ' + F.p(wacc))}${kpi('Costo por año', F.mu(costo), Math.round(costo / dias12 * 1000).toLocaleString('es-AR') + ' mil USD por cada día de capital')}
              ${kpi('Lo que rinde (ROIC)', F.p(roic), '12 meses a ' + F.mesL(c.ym) + ' · repetible ' + F.p(roicR), ok ? 'ok' : 'no')}
              ${kpi('Spread', F.pp(roic - w), 'rinde − cuesta', ok ? 'ok' : 'no')}${kpi('EVA', F.mu(fs.eva), '(ROIC − WACC) × capital promedio ' + F.mu(K12), ok ? 'ok' : 'no')}</div>
            <p class="nota" style="margin-top:6px">Capital empleado promedio de 12 meses ${F.mu(K12)} (${Math.round(dias12)} días de venta; al cierre ${F.mu(K)}, ${dv(K)}). La tasa combina el patrimonio al ${F.p(ke)} (lo que exige el dueño), los proveedores con costo al ${F.p(ip)} (${F.p(ip * 0.65)} después de impuestos) y los bancos al ${F.p(kdc)} (${F.p(kdc * 0.65)}); los proveedores sin costo, la tasa 0 y las deudas del giro ya restaron. ROIC = NOPAT de 12 meses ${F.mu(fs.nopat)} ÷ ${F.mu(K12)}; repetible: sin las rentas de la macro.</p></div>`;
        })()}
        <div class="graf" style="margin-top:8px"><div class="t">Qué financia qué: del activo operativo al capital empleado, y quién lo pone</div><div class="sub">M USD · días de venta al cierre de ${F.mesL(c.ym)} · arriba suman los activos operativos y restan las fuentes sin costo; lo que queda sin financiar (recuadro de puntos) es el capital empleado · abajo, las fuentes con costo llegan al mismo número</div><div id="ce-b" style="height:620px"></div><p class="nota" id="ce-ver" style="margin-top:4px"></p></div>
        <div id="ce-sim"></div>
        <div style="font-size:14.5px;line-height:1.6;columns:2 330px;column-gap:28px;margin:6px 0 4px">
          <p><b>El activo operativo suma ${F.mu(activos.reduce((a, k) => a + (x[k] || 0), 0))}</b> (${dv(activos.reduce((a, k) => a + (x[k] || 0), 0))}). Lo financian sin costo los proveedores sin costo (${F.mu(A('Proveedores sin costo'))}), los préstamos a tasa 0 (${F.mu(A('Préstamos a tasa 0'))}) y las deudas fiscales y del giro (${F.mu(A('Deudas fiscales y otras del giro'))}).</p>
          <p><b>Lo que queda, ${F.mu(K)} (${dv(K)}), es el capital empleado</b>: el ciclo de efectivo (${dv(K - (x['Bienes de uso'] || 0))}) más los bienes de uso (${dv(x['Bienes de uso'] || 0)}). Hoy se financia con costo: proveedores con costo ${F.mu(Pc)} al ${F.p(ip)}, bancos ${F.mu(B)} al ${F.p(kdc)} y patrimonio al ${F.p(ke)}. Cuesta ${F.mu(cAnual)} por año.</p>
          <p style="border-left:3px solid #379A8B;padding-left:10px"><b>Óptimo financiero: préstamos de proveedores a tasa 0 por ${F.mu(K)}</b>, que cubran los ${dv(K)} del capital operativo. Hoy hay ${F.mu(A('Préstamos a tasa 0'))}: faltan ${F.mu(K)} más. Con eso se cancelan los proveedores con costo y los bancos (${F.mu(Pc + B)}: ${F.mu((Pc * ip + B * kdc) * (1 - T))} de intereses por año después de impuestos) y el patrimonio queda libre para lo que no es del negocio (${F.mu(AF)}) o para distribuir.</p>
          <p><b>Activos financieros que restan en las fuentes: ${F.mu(AF)}</b> (corto plazo: comitente y excedente de caja; largo plazo: sociedades y UTE). Su rendimiento no está en el NOPAT.</p>
        </div>
        <div class="regla-roja"></div><div class="sobre">Las fórmulas, con las cifras de ${'EJ' + String(ER.ej).slice(2)}</div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px">
          ${ext ? `<div class="recuadro"><h4 style="margin:0">ROIC = margen × rotación</h4><p style="font-size:22px;margin:6px 0"><b>${F.p(ext.roic)}</b></p><p class="nota">NOPAT ${F.mu(ext.nop)} ÷ capital ${F.mu(ext.Ke)} = margen ${F.p(ext.mg)} × rotación ${F.x(ext.rot)} (venta ${F.mu(ER.ventas)} ÷ capital)</p></div>
          <div class="recuadro"><h4 style="margin:0">WACC = Σ peso × costo</h4><p style="font-size:22px;margin:6px 0"><b>${F.p(ext.w)}</b></p><p class="nota">Patrimonio al Ke ${F.p(ER.ke)}, bancos y proveedores con costo a su tasa × (1 − 35 %); sin costo y tasa 0 fuera (ya restaron en los usos)</p></div>
          <div class="recuadro ${ext.eva >= 0 ? 'especial' : 'alerta'}"><h4 style="margin:0">EVA = (ROIC − WACC) × capital</h4><p style="font-size:22px;margin:6px 0"><b>${F.mu(ext.eva)}</b></p><p class="nota">(${F.p(ext.roic)} − ${F.p(ext.w)}) × ${F.mu(ext.Ke)} = spread ${F.pp(ext.roic - ext.w)}</p></div>
          ${(() => { const DE = Dn / (ER.pn || 1), pal = (ext.roic - kdn) * DE, okE = roe != null && roe >= ER.ke;
            const mN = (ER.nopat - intDT) / ER.ventas, rot = ER.ventas / ER.K, mult = ER.K / (ER.pn || 1);
            return `<div class="recuadro ${okE ? 'especial' : 'alerta'}"><h4 style="margin:0">ROE = ROIC + (ROIC − kd) × D/PN, contra Ke</h4>
              <p style="font-size:22px;margin:6px 0"><b>${roe != null ? F.p(roe) : '–'}</b> <span style="font-size:15px;color:var(--gris)">contra Ke ${F.p(ER.ke)} · ${F.pp((roe || 0) - ER.ke)}</span></p>
              <p class="nota">Rendimiento de la operación (ROIC) ${F.p(ext.roic)} + <b>efecto palanca financiera</b> ${F.pp(pal)} = (${F.p(ext.roic)} − kd neto ${F.p(kdn)}) × ${F.x(DE)}. D = deuda con costo ${F.mu(Dn)} (bancos + proveedores con costo); PN operativo ${F.mu(ER.pn)}. El ROE se compara con el Ke: la deuda que sube el ROE también sube el riesgo y lo que exige el dueño.</p></div>
            <div class="recuadro"><h4 style="margin:0">ROE por DuPont = margen × rotación × multiplicador</h4><p style="font-size:22px;margin:6px 0"><b>${roe != null ? F.p(roe) : '–'}</b></p>
              <p class="nota">Margen neto ${F.p(mN)} (NOPAT ${F.mu(ER.nopat)} − intereses después de impuestos ${F.mu(intDT)}, sobre venta ${F.mu(ER.ventas)}) × rotación ${F.x(rot)} (venta ÷ capital empleado) × multiplicador ${F.x(mult)} (capital empleado ÷ PN). El ROA operativo es el ROIC: ${F.p(ext.roic)} = margen operativo ${F.p(ext.mg)} × rotación ${F.x(rot)}.</p></div>
            ${(() => { const techo = ext.roic * mult, carga = techo ? (roe || 0) / techo : null, intPN = intDT / (ER.pn || 1);
              return `<div class="recuadro"><h4 style="margin:0">ROE = ROIC × multiplicador − intereses</h4><p style="font-size:22px;margin:6px 0"><b>${roe != null ? F.p(roe) : '–'}</b></p>
              <p class="nota">ROA operativo (ROIC) ${F.p(ext.roic)} × multiplicador ${F.x(mult)} = <b>${F.p(techo)}</b>: lo que rendiría el PN si la deuda fuera gratis. Menos intereses después de impuestos sobre PN ${F.pp(-intPN)} = kd neto ${F.p(kdn)} × D/PN ${F.x(DE)}. Carga de intereses (resultado neto ÷ NOPAT) ${carga != null ? F.x(carga) : '–'}: la deuda se lleva el ${carga != null ? F.p(1 - carga) : '–'} del NOPAT. Mientras el ROIC supere al kd neto, multiplicar suma; si queda por debajo, resta.</p></div>`; })()}`; })()}` : ''}
        </div>
        <div class="rejilla r2" style="margin-top:12px">
        <div class="graf"><div class="t">Por los usos</div><div class="sub">M USD · días de venta · del activo operativo al capital empleado</div><div id="ce-u" style="height:360px"></div></div>
        <div class="graf"><div class="t">Por las fuentes</div><div class="sub">M USD · días de venta · de quién lo pone al capital empleado</div><div id="ce-f" style="height:360px"></div></div></div>`;
      financia(x, activos, libres, afin, K, PN, B, Pc, AF, A);
      simulador(c, x, { PN, B, Pc, ke, kdc, ip, T, ER });
      const ru = tramosH(d.usos, x, 'K usos'), rf = tramosH(d.fuentes, x, 'K fuentes');
      const escala = { lo: Math.min(ru.lo, rf.lo), hi: Math.max(ru.hi, rf.hi) };  // misma escala en los dos gráficos
      cascadaH('ce-u', d.usos, x, 'K usos', escala);
      cascadaH('ce-f', d.fuentes, x, 'K fuentes', escala);
    }
    // ---------- simulador de palancas (pedido de JPR del 30/11/2026): achicar el rectángulo de puntos sin vender un peso más.
    // Base: capital, NOPAT, cargo y EVA de 12 meses al mes del cierre (los del recuadro). Cada palanca baja el capital empleado;
    // el capital liberado cancela primero lo más caro de la deuda (bancos, después proveedores con costo) y lo que sobra devuelve patrimonio.
    let PAL = { cli: 0, stk: 0, est: 0, t0: 0 };
    function simulador(c, x, S) {
      const el = document.getElementById('ce-sim'); if (!el || !(VD > 0)) return;
      const fs = ctx.fila ? ctx.fila(c.ym) : null;
      const base = fs && fs.K_p ? { K: fs.K_p, nopat: fs.nopat, wacc: fs.wacc, origen: '12 meses a ' + F.mesL(c.ym) } : { K: S.ER.K, nopat: S.ER.nopat, wacc: S.ER.wacc, origen: 'EJ' + String(S.ER.ej).slice(2) };
      base.cargo = base.wacc * base.K; base.eva = base.nopat - base.cargo; base.roic = base.nopat / base.K;
      const cliB = (x['Clientes'] || 0) + (x['Cheques de clientes en cartera'] || 0), stkB = x['Bienes de cambio'] || 0, CO = x['Caja operativa'] || 0;
      const dCli = Math.floor(cliB / VD), dStk = Math.floor(stkB / VD);
      const tasa = { banco: S.kdc * (1 - S.T), prov: S.ip * (1 - S.T), pn: S.ke };
      // orden de cancelación: la fuente más cara primero entre las deudas; el patrimonio al final (se distribuye o va fuera del negocio)
      const deudas = [['banco', 'Deuda bancaria con costo', S.B], ['prov', 'Proveedores con costo', S.Pc]].sort((a, b) => tasa[b[0]] - tasa[a[0]]);
      const orden = deudas.concat([['pn', 'Patrimonio neto (se devuelve o queda libre)', S.PN]]);
      const cuenta = () => {
        const L = [
          { id: 'cli', n: 'Plazo de clientes', dK: -PAL.cli * VD, op: `${PAL.cli} días × ${F.mu(VD)} de venta por día` },
          { id: 'stk', n: 'Días de stock', dK: -PAL.stk * VD, op: `${PAL.stk} días × ${F.mu(VD)} de venta por día` },
          { id: 'est', n: 'Gastos de estructura', dK: -CO * PAL.est / 100, dN: CO * 12 * PAL.est / 100 * (1 - S.T), op: `caja operativa ${F.mu(CO)} (un mes de estructura) × ${PAL.est} %` },
          { id: 't0', n: 'Financiación sin costo', dK: -PAL.t0, op: `${F.mu(PAL.t0)} más de proveedores sin costo o préstamos a tasa 0` }];
        let libre = -L.reduce((a, p) => a + p.dK, 0); const canc = [];
        orden.forEach(([id, n, saldo]) => { const v = Math.min(libre, Math.max(0, saldo)); if (v > 0.0005) canc.push({ id, n, v, r: tasa[id], ah: v * tasa[id] }); libre -= v; });
        const dN = L.reduce((a, p) => a + (p.dN || 0), 0), ah = canc.reduce((a, q) => a + q.ah, 0);
        const K = base.K + L.reduce((a, p) => a + p.dK, 0), nopat = base.nopat + dN, cargo = base.cargo - ah;
        // EVA de cada palanca: lo que agrega al NOPAT más la parte del ahorro de cargo que le toca por el capital que libera
        const totK = -L.reduce((a, p) => a + p.dK, 0) || 1;
        L.forEach(p => { p.eva = (p.dN || 0) + ah * (-p.dK) / totK; });
        return { L, canc, K, nopat, cargo, wacc: K > 0 ? cargo / K : null, roic: K > 0 ? nopat / K : null, eva: nopat - cargo, ah, dN, caja: -L.slice(0, 3).reduce((a, p) => a + p.dK, 0) };
      };
      const P = [['cli', 'Menos días de clientes', 0, Math.min(90, dCli), 1, v => v + ' días'], ['stk', 'Menos días de stock', 0, Math.min(90, dStk), 1, v => v + ' días'],
        ['est', 'Menos gastos de estructura', 0, 40, 1, v => v + ' %'], ['t0', 'Más financiación sin costo', 0, Math.ceil(Math.min(base.K, S.B + S.Pc)), 0.5, v => F.mu(+v)]];
      el.innerHTML = `<div class="regla-roja"></div><div class="sobre">Simulador de palancas</div>
        <h2 class="tit2" style="margin-top:0" id="sim-tit"></h2>
        <p class="nota" style="margin-top:-4px">Mové las palancas: cada una achica el capital que se financia con costo (el rectángulo de puntos). Base: ${esc(base.origen)} · capital ${F.mu(base.K)} (${Math.round(base.K / VD)} días de venta), ROIC ${F.p(base.roic)}, WACC ${F.p(base.wacc)}, EVA ${F.mu(base.eva)}. Ventas constantes.
          Hoy: clientes y cheques ${dCli} días, stock ${dStk} días, un mes de estructura ${F.mu(CO)}. <button class="btn" style="padding:2px 10px;margin-left:6px" id="sim-cero">Volver a cero</button> <button class="btn" style="padding:2px 10px;margin-left:6px" id="sim-eva0">¿Cuántos días para EVA = 0?</button></p>
        <div class="palancas">${P.map(([k, t, mn, mx, st, fm]) => `<div class="palanca"><label>${t}<b id="sv-${k}">${fm(PAL[k])}</b></label><input type="range" id="sr-${k}" min="${mn}" max="${mx}" step="${st}" value="${Math.min(PAL[k], mx)}"><div class="ef" id="se-${k}"></div></div>`).join('')}</div>
        <div class="kpis" id="sim-k"></div>
        <div class="rejilla r2">
          <div class="graf"><div class="t">El rectángulo de puntos se achica</div><div class="sub">M USD de capital empleado · días de venta · de la base al capital con las palancas</div><div id="sim-gk" style="height:300px"></div></div>
          <div class="graf"><div class="t">Rendimiento contra costo, antes y después</div><div class="sub">% anual · punto azul = ROIC · círculo = WACC · la barra entre los dos es el spread</div><div id="sim-gr" style="height:300px"></div></div>
        </div>
        <div class="tabla-env" id="sim-t"></div>
        <p class="nota">Cómo se calcula: un día de venta = venta de 12 meses ÷ 365 = ${F.mu(VD)}. Clientes y stock se miden en días de venta, como en el gráfico de arriba. Estructura: la caja operativa es un mes de estructura, así que bajar el gasto un X % suma X % × 12 meses × (1 − ${F.p(S.T)}) al NOPAT y libera X % de la caja operativa. La financiación sin costo resta en los usos como los proveedores sin costo; si es «tasa 0» con el costo metido en el precio, no vale: hay que comparar contra el precio de contado. El capital liberado cancela primero la deuda más cara después de impuestos (${orden.slice(0, 2).map(o => esc(o[1].toLowerCase()) + ' ' + F.p(tasa[o[0]])).join(', ')}) y después devuelve patrimonio (Ke ${F.p(S.ke)}). Por eso el WACC en % puede subir aunque el cargo en dólares baje: lo que crea valor es el cargo, no el porcentaje.</p>`;
      const gk = montarEC('sim-gk'), gr = montarEC('sim-gr');
      const pinta = () => {
        const R = cuenta();
        P.forEach(([k, , , , , fm]) => { document.getElementById('sv-' + k).textContent = fm(PAL[k]); const p = R.L.find(q => q.id === k);
          document.getElementById('se-' + k).innerHTML = p.dK ? `capital −${F.mu(-p.dK)}${p.dN ? ' · NOPAT +' + F.mu(p.dN) : ''} · EVA <b>+${F.mu(p.eva)}</b>/año` : ''; });
        const dEva = R.eva - base.eva, ok = R.eva >= 0;
        document.getElementById('sim-tit').textContent = dEva > 0.0005
          ? `Con estas palancas el capital baja ${F.mu(base.K - R.K)} (${Math.round((base.K - R.K) / VD)} días), el ROIC pasa de ${F.p(base.roic)} a ${F.p(R.roic)} y el EVA ${ok ? 'queda en' : 'mejora a'} ${F.mu(R.eva)}`
          : `Sin vender un peso más: cada palanca achica el capital con costo y sube el ROIC`;
        document.getElementById('sim-k').innerHTML = kpi('Capital empleado', F.mu(R.K), Math.round(R.K / VD) + ' días de venta · antes ' + F.mu(base.K)) +
          kpi('ROIC', R.roic != null ? F.p(R.roic) : '–', 'NOPAT ' + F.mu(R.nopat) + ' ÷ ' + F.mu(R.K)) + kpi('WACC', R.wacc != null ? F.p(R.wacc) : '–', 'cargo ÷ capital · antes ' + F.p(base.wacc)) +
          kpi('Cargo por el capital', F.mu(R.cargo), 'antes ' + F.mu(base.cargo) + ' · ahorro ' + F.mu(R.ah)) + kpi('EVA', F.mu(R.eva), 'antes ' + F.mu(base.eva) + ' · ' + (dEva >= 0 ? '+' : '−') + F.mu(Math.abs(dEva)), ok ? 'ok' : 'no') +
          kpi('Caja que libera la operación', F.mu(R.caja), 'clientes + stock + estructura (una sola vez)');
        // cascada del capital: base → cada palanca → nuevo (lo que se achica, en verde)
        const it = [{ n: 'Capital hoy', v: base.K, tot: true }].concat(R.L.filter(p => p.dK).map(p => ({ n: p.n, v: p.dK, op: p.op }))).concat([{ n: 'Capital con palancas', v: R.K, tot: true, nuevo: true }]);
        let acc = 0; const bs = [], vs = [];
        it.forEach(q => { if (q.tot) { bs.push(0); vs.push(q.v); acc = q.v; } else { const a1 = acc + q.v; bs.push(Math.min(acc, a1)); vs.push(Math.abs(q.v)); acc = a1; } });
        const hi = Math.ceil(base.K / 10) * 10;
        gk.setOption({
          animation: false, textStyle: { fontFamily: SANS }, grid: { left: 8, right: 96, top: 6, bottom: 22, containLabel: true },
          yAxis: { type: 'category', inverse: true, data: it.map(q => q.n), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: TINTA, fontSize: 12, width: 200, overflow: 'truncate' } },
          xAxis: { type: 'value', min: 0, max: hi, axisLabel: { color: GRIS, fontSize: 11, formatter: v => n1(v) }, splitLine: { lineStyle: { color: '#E3E1DC' } } },
          tooltip: { trigger: 'item', backgroundColor: '#fff', borderColor: '#D0CCC4', textStyle: { fontFamily: SANS, color: TINTA, fontSize: 12 },
            formatter: p => { if (p.seriesIndex !== 1) return ''; const q = it[p.dataIndex]; return q.tot ? `<b>${esc(q.n)}</b><br>${F.mu(q.v)} · ${Math.round(q.v / VD)} días de venta` : `<b>${esc(q.n)}</b><br>${esc(q.op)} = −${F.mu(-q.v)}`; } },
          series: [{ type: 'bar', stack: 'w', silent: true, itemStyle: { color: 'transparent' }, data: bs, barWidth: 16 },
            { type: 'bar', stack: 'w', barWidth: 16, data: it.map((q, i) => ({ value: vs[i], itemStyle: q.tot ? { color: 'rgba(55,154,139,0.10)', borderColor: q.nuevo ? '#1F7A5A' : '#379A8B', borderWidth: 2, borderType: 'dashed' } : { color: '#1F7A5A' } })),
              label: { show: true, position: 'right', distance: 6, fontFamily: SANS, fontSize: 12, fontWeight: 600, color: TINTA, formatter: p => { const q = it[p.dataIndex]; return (q.tot ? '' : '−') + n1(Math.abs(q.v)) + '  ·  ' + Math.round(Math.abs(q.v) / VD) + ' d'; } } }]
        });
        // pesas: ROIC contra WACC, antes y después
        const filas = [['Hoy', base.roic, base.wacc], ['Con palancas', R.roic, R.wacc]];
        const vals = filas.flatMap(f => [f[1], f[2]]).filter(v => v != null), ymax = Math.ceil(Math.max(...vals) * 100 + 1) / 100, ymin = Math.min(0, Math.floor(Math.min(...vals) * 100) / 100);
        gr.setOption({
          animation: false, textStyle: { fontFamily: SANS }, grid: { left: 8, right: 70, top: 14, bottom: 24, containLabel: true },
          xAxis: { type: 'category', data: filas.map(f => f[0]), axisTick: { show: false }, axisLine: { lineStyle: { color: TINTA } }, axisLabel: { color: TINTA, fontSize: 12 } },
          yAxis: { type: 'value', min: ymin, max: ymax, axisLabel: { color: GRIS, fontSize: 11, formatter: v => (v * 100).toFixed(0) + ' %' }, splitLine: { lineStyle: { color: '#E3E1DC' } } },
          tooltip: { trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0,0,0,.04)' } }, backgroundColor: '#fff', borderColor: '#D0CCC4', textStyle: { fontFamily: SANS, color: TINTA, fontSize: 12 },
            formatter: ps => { const j = ps[0].dataIndex, b = j ? R : base; return `<b>${filas[j][0]}</b><br>ROIC = NOPAT ${F.mu(b.nopat)} ÷ ${F.mu(b.K)} = <b>${F.p(b.roic)}</b><br>WACC = cargo ${F.mu(b.cargo)} ÷ ${F.mu(b.K)} = <b>${F.p(b.wacc)}</b><br>EVA = ${F.mu(b.nopat)} − ${F.mu(b.cargo)} = <b>${F.mu(b.eva)}</b>`; } },
          series: [
            { type: 'custom', z: 2, data: filas.map((f, i) => [i, f[1], f[2]]), renderItem: (pr, api) => { const a = api.coord([api.value(0), api.value(1)]), b = api.coord([api.value(0), api.value(2)]), pos = api.value(1) >= api.value(2);
                return { type: 'group', children: [{ type: 'rect', shape: { x: a[0] - 3, y: Math.min(a[1], b[1]), width: 6, height: Math.abs(a[1] - b[1]) }, style: { fill: pos ? CF.sube : CF.baja, opacity: 0.75 } },
                  { type: 'text', style: { x: a[0] + 12, y: (a[1] + b[1]) / 2, text: (pos ? '+' : '−') + Math.abs((api.value(1) - api.value(2)) * 100).toFixed(1).replace('.', ',') + ' pp', fill: pos ? CF.sube : CF.baja, font: '700 12px ' + SANS, textVerticalAlign: 'middle' } }] }; } },
            { name: 'WACC', type: 'scatter', z: 3, symbolSize: 13, data: filas.map(f => f[2]), itemStyle: { color: '#fff', borderColor: '#5A6E7A', borderWidth: 2 }, label: { show: true, position: 'left', fontFamily: SANS, fontSize: 11.5, color: TINTA, formatter: p => 'WACC ' + F.p(p.value) } },
            { name: 'ROIC', type: 'scatter', z: 4, symbolSize: 12, data: filas.map(f => f[1]), itemStyle: { color: CF.roic }, label: { show: true, position: 'left', fontFamily: SANS, fontSize: 11.5, fontWeight: 700, color: CF.roic, formatter: p => 'ROIC ' + F.p(p.value) } }]
        });
        document.getElementById('sim-t').innerHTML = `<table class="t"><thead><tr><th>Qué se cancela con el capital liberado</th><th>M USD</th><th>Costo después de impuestos</th><th>Ahorro por año</th></tr></thead><tbody>
          ${R.canc.length ? R.canc.map(q => `<tr><td class="izq">${esc(q.n)}</td><td class="n">${F.m(q.v)}</td><td class="n">${F.p(q.r)}</td><td class="n">${F.mu(q.ah)}</td></tr>`).join('') : '<tr><td class="izq" colspan="4">Mové una palanca.</td></tr>'}
          ${R.dN ? `<tr><td class="izq">Menos gasto de estructura (NOPAT)</td><td></td><td></td><td class="n">${F.mu(R.dN)}</td></tr>` : ''}
          <tr class="tot" style="border-top:2px solid #000"><td class="izq"><b>Mejora del EVA</b></td><td class="n"><b>${F.m(base.K - R.K)}</b></td><td></td><td class="n ${F.signo(dEva)}"><b>${F.mu(dEva)}</b></td></tr></tbody></table>`;
      };
      P.forEach(([k]) => { document.getElementById('sr-' + k).oninput = e => { PAL[k] = +e.target.value; pinta(); }; });
      document.getElementById('sim-cero').onclick = () => { PAL = { cli: 0, stk: 0, est: 0, t0: 0 }; simulador(c, x, S); };
      // ¿cuántos días de clientes y stock (por partes iguales) hacen falta para EVA = 0, con las otras palancas como están?
      document.getElementById('sim-eva0').onclick = () => {
        const g0 = PAL.cli, s0 = PAL.stk; let dd = 0;
        for (; dd <= Math.min(90, dCli) + Math.min(90, dStk); dd++) { PAL.cli = Math.min(Math.ceil(dd / 2), dCli, 90); PAL.stk = Math.min(dd - PAL.cli, dStk, 90); if (cuenta().eva >= 0) break; }
        if (cuenta().eva < 0) { PAL.cli = g0; PAL.stk = s0; }
        simulador(c, x, S);
      };
      pinta();
    }
    detalle();
  }
  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['capital-empleado', 'Capital empleado', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-paso', 'Capital y flujos', [['capital-empleado', 'Capital empleado: usos y fuentes']]]);
})();
