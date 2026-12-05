/* Tablero de la Dirección · «¿Cubrimos las obligaciones?» › Equilibrio contra obligaciones (05/12/2026, pedido de JPR, entrega 3).
   Tres paneles con el mismo eje de meses y, los dos de arriba, la misma escala en M USD (gramática IBCS dentro de la paleta editorial):
     1. Venta contra los tres puntos de equilibrio (económico, financiero y de caja). Real: barra negra llena; mismo período del año
        anterior: barra gris; presupuesto: barra con contorno; ventana de 12 meses que mezcla real y presupuesto: barra rayada.
     2. Obligaciones del período (lo pagado a proveedores + las obligaciones de caja que no dependen de la venta: sueldos, gastos
        que salen de caja, intereses netos, ganancias, inversiones y dividendos) contra la cobranza.
     3. Lo que sobra o falta: cobranza − obligaciones (verde sobra, rojo falta).
   Vista «12 meses móviles» (sumas de 12 meses: el punto = fijos de 12 meses ÷ margen de contribución de 12 meses) o «Mes a mes»
   (el punto del mes, con la mezcla del mes). En las dos vistas, un punto que pasa 1,35 veces la mayor venta, cobranza u obligación
   (margen casi nulo o negativo) se marca con un triángulo arriba; el valor está en el detalle.
   Datos: /api/punto_equilibrio/datos?vid=N (módulo punto_equilibrio: real cerrado + versión del presupuesto), el mismo cálculo de la
   pantalla «Punto de equilibrio» (pe = máx(fijos, 0) ÷ contribución/venta). Versiones: /api/estado. Nada se recalcula en el servidor. */
(function () {
  const VERDE = '#1F7A5A', ROJO = '#C8102E', AZUL = '#006BA2', AZUL_OSC = '#0B3C5D', TINTA = '#121212', GRIS = '#8A8A8A', GRIS_PY = '#BDBDBD';
  const UMB = [
    { k: 'economico', n: 'Económico', c: GRIS, t: [6, 3], w: 1.8, que: 'la contribución paga la estructura y las amortizaciones (EBIT = 0)' },
    { k: 'financiero', n: 'Financiero', c: AZUL_OSC, t: [2, 3], w: 2, que: 'además paga el resultado financiero neto (resultado antes de impuestos = 0)' },
    { k: 'caja', n: 'De caja', c: VERDE, t: 'solid', w: 2.4, que: 'paga todas las obligaciones de caja que no dependen de la venta' },
  ];
  const st = { modo: '12m', vid: null };
  const M1 = v => v == null || !isFinite(v) ? '–' : (v / 1e6).toFixed(1).replace('.', ',') + ' M';
  const M2 = v => v == null || !isFinite(v) ? '–' : (v / 1e6).toFixed(2).replace('.', ',') + ' M';
  // sin decimales, salvo cerca de 100 % (o de 0 %), donde el redondeo cambiaría la lectura (99,9 % no es «100 %»)
  const P0 = v => v == null || !isFinite(v) ? '–' : (Math.abs(Math.abs(v) - 1) < 0.005 || Math.abs(v) < 0.005) && Math.abs(v) !== 1 && v !== 0 ? (v * 100).toFixed(1).replace('.', ',') + ' %' : (v * 100).toFixed(0) + ' %';
  const P1 = v => v == null || !isFinite(v) ? '–' : (v * 100).toFixed(1).replace('.', ',') + ' %';
  const sig = (ym, n) => { const [a, m] = ym.split('-').map(Number), t = a * 12 + (m - 1) + n; return Math.floor(t / 12) + '-' + String(t % 12 + 1).padStart(2, '0'); };

  /* Un mes del módulo → venta, contribución, fijos de los tres umbrales, cobranza y obligaciones (todo en USD) */
  function mesBase(x) {
    const V = x.familias.reduce((a, g) => a + Math.max(g.venta, 0), 0), C = x.familias.reduce((a, g) => a + g.contrib, 0);
    const U = x.umbrales, c = x.caja || {};
    const F = { economico: U.economico.total, financiero: U.financiero.total, caja: U.caja.total };
    return { ym: x.ym, real: x.fuente === 'real', V, C, F, U, cob: c.cobranza, prov: c.pago_proveedores, fij: U.caja.total, x };
  }
  const punto = (F, r) => r > 0 ? Math.max(F, 0) / r : null;

  async function vista(app, ctx) {
    const { api, cache, encab } = ctx;
    app.innerHTML = `${encab('1 · Qué pasó · ¿Cubrimos las obligaciones?', 'Equilibrio contra obligaciones',
      'Cuánto había que vender para cubrir la estructura, el costo financiero y la caja, contra lo que se vendió; y, debajo, si lo que se cobró alcanzó para lo que había que pagar. Los dos paneles de arriba usan la misma escala.')}
      <div id="eo-ctl" class="ctrl"></div><div id="eo-cont"><p class="nota">Leyendo el punto de equilibrio…</p></div>`;
    let est;
    try { est = await cache('eo-estado', () => api('/api/estado')); } catch (e) { est = { versiones: [] }; }
    const vs = est.versiones || [];
    if (st.vid == null) { const v = vs.find(z => z.estado === 'aprobado') || vs.find(z => z.optimizada) || vs[0]; st.vid = v ? v.id : ''; }
    const pintarCtl = () => {
      $('#eo-ctl').innerHTML = `Ver <span class="seg" id="eo-m">${[['12m', '12 meses móviles'], ['mes', 'Mes a mes']].map(([v, t]) => `<button data-v="${v}" class="${v === st.modo ? 'act' : ''}">${t}</button>`).join('')}</span>
        &nbsp; Presupuesto para lo que viene <select id="eo-v" style="max-width:420px">${vs.map(v => `<option value="${v.id}" ${String(v.id) === String(st.vid) ? 'selected' : ''}>${v.id} · ${ctx.esc(v.nombre)}${v.estado === 'aprobado' ? ' ✔' : ''}</option>`).join('')}</select>
        <span class="nota">Empresa entera (el punto de equilibrio no se abre por unidad). Mes y horizonte se eligen arriba.</span>`;
      $$('#eo-m button').forEach(b => b.onclick = () => { st.modo = b.dataset.v; pintarCtl(); dibujar(); });
      $('#eo-v').onchange = e => { st.vid = e.target.value; dibujar(); };
    };
    const dibujar = async () => {
      const cont = $('#eo-cont');
      const viejo = cont.querySelector('.eo-c'); if (viejo && echarts.getInstanceByDom(viejo)) echarts.getInstanceByDom(viejo).dispose();
      cont.innerHTML = '<p class="nota">Leyendo el punto de equilibrio…</p>';
      let D;
      try { D = await cache('eo-pe:' + st.vid, () => api('/api/punto_equilibrio/datos' + (st.vid ? '?vid=' + st.vid : ''))); }
      catch (e) { cont.innerHTML = `<div class="aviso">No se pudo leer el punto de equilibrio: ${ctx.esc(e.message || e)}</div>`; return; }
      grafico(cont, ctx, D);
    };
    pintarCtl(); await dibujar();
  }

  function grafico(cont, ctx, D) {
    const { S, F, D: DR, esc } = ctx;
    const base = D.meses.map(mesBase), porYm = {}; base.forEach(b => porYm[b.ym] = b);
    // ---- períodos: el mes, o la ventana de 12 meses que termina en el mes (sólo si los 12 meses existen y son consecutivos)
    const per = [];
    for (const b of base) {
      let g = [b];
      if (st.modo === '12m') {
        g = []; for (let k = 11; k >= 0; k--) { const z = porYm[sig(b.ym, -k)]; if (!z) { g = null; break; } g.push(z); }
        if (!g) continue;
      }
      const sum = f => g.reduce((a, z) => a + (f(z) || 0), 0), V = sum(z => z.V), C = sum(z => z.C), r = V > 0 ? C / V : 0;
      const Fk = {}; UMB.forEach(u => Fk[u.k] = sum(z => z.F[u.k]));
      const pe = {}; UMB.forEach(u => pe[u.k] = punto(Fk[u.k], r));
      const nR = g.filter(z => z.real).length;
      const cob = g.some(z => z.cob == null) ? null : sum(z => z.cob), prov = sum(z => z.prov), fij = sum(z => z.fij);
      const py = st.modo === 'mes' ? (porYm[sig(b.ym, -12)] || null) : null;
      per.push({ ym: b.ym, g, V, C, r, F: Fk, pe, cob, prov, fij, obl: prov + fij, nR, tipo: nR === g.length ? 'real' : nR === 0 ? 'plan' : 'mixto', py: py ? py.V : null });
    }
    const desde = ctx.desdeHor ? ctx.desdeHor() : '0000-00';
    const P = per.filter(p => p.ym >= desde);
    if (!P.length) { cont.innerHTML = '<p class="nota">No hay meses para este horizonte.</p>'; return; }
    const lab = ym => F.mes(ym), x = P.map(p => lab(p.ym));

    // ---- escala común de los paneles 1 y 2; en «mes a mes» los puntos fuera de escala se marcan con un triángulo arriba
    const vis = P.flatMap(p => [p.V, p.py, p.cob, p.obl]).filter(v => v != null && isFinite(v));
    const peTodos = P.flatMap(p => UMB.map(u => p.pe[u.k])).filter(v => v != null);
    // tope: el mayor de venta, cobranza y obligaciones × 1,35 (o el mayor punto, si queda debajo); lo que pasa el tope se marca
    let top = Math.min(Math.max(...vis, ...peTodos), Math.max(...vis) * 1.35) * 1.06;
    const fuera = v => v != null && v > top;
    const dif = P.map(p => p.cob == null ? null : p.cob - p.obl);
    // escala simétrica del panel de abajo, redondeada a 1, 2 o 5 × 10ⁿ para que sólo se lean −X, 0 y X
    const dCrudo = Math.max(0.1e6, ...dif.filter(v => v != null).map(Math.abs)) * 1.1, e10 = Math.pow(10, Math.floor(Math.log10(dCrudo)));
    const dMax = [1, 2, 5, 10].map(k => k * e10).find(v => v >= dCrudo);
    const iCorte = P.map(p => p.ym <= S.mes).lastIndexOf(true);

    // ---- estilo de cada barra de venta: real lleno, presupuesto con contorno, mezcla rayada (IBCS)
    const rayado = { symbol: 'rect', symbolSize: 1, dashArrayX: [1, 0], dashArrayY: [2, 3], rotation: -Math.PI / 4, color: 'rgba(18,18,18,.55)', backgroundColor: '#fff' };
    const estiloVenta = p => p.tipo === 'real' ? { color: TINTA } : p.tipo === 'plan' ? { color: '#fff', borderColor: TINTA, borderWidth: 1.2 } : { color: '#fff', borderColor: TINTA, borderWidth: 1, decal: rayado };
    const estiloObl = (p, c) => p.tipo === 'real' ? { color: c } : p.tipo === 'plan' ? { color: '#fff', borderColor: c, borderWidth: 1.2 } : { color: '#fff', borderColor: c, borderWidth: 1, decal: Object.assign({}, rayado, { color: c }) };

    const titPer = st.modo === '12m' ? '12 meses a ' : '';
    const ult = P[iCorte >= 0 ? iCorte : P.length - 1];
    const ms = ult.pe.caja ? ult.V / ult.pe.caja - 1 : null, cubre = ult.cob != null && ult.obl ? ult.cob / ult.obl : null;
    const titulo = `${st.modo === '12m' ? 'En los 12 meses a ' : 'En '}${F.mesL ? F.mesL(ult.ym) : lab(ult.ym)} se vendieron ${M1(ult.V)}; el equilibrio de caja pedía ${M1(ult.pe.caja)}${ms != null ? ` (margen de seguridad ${P0(ms)})` : ''} y la cobranza cubrió ${P0(cubre)} de las obligaciones`;
    cont.innerHTML = `
      <div class="graf"><h3>${esc(titulo)}</h3>
        <p class="sub">${st.modo === '12m' ? 'Sumas de 12 meses móviles: el punto = fijos de 12 meses ÷ margen de contribución de 12 meses' : 'Cada mes con su propia mezcla y su propio margen'} · M USD · ${x[0]} a ${x[x.length - 1]} · presupuesto v${esc(String((D.version || {}).id || ''))} desde ${lab(sig(D.cerrado, 1))}</p>
        <div class="leyenda">
          <span><i style="background:${TINTA}"></i>Venta real</span>${st.modo === 'mes' ? `<span><i style="background:${GRIS_PY}"></i>Mismo mes del año anterior</span>` : ''}
          <span><i style="background:#fff;border:1.2px solid ${TINTA}"></i>Presupuesto</span>${st.modo === '12m' ? `<span><i style="background:repeating-linear-gradient(-45deg,#555 0 1px,#fff 1px 4px);border:1px solid ${TINTA}"></i>Real + presupuesto</span>` : ''}
          ${UMB.map(u => `<span><i style="border-top:${u.w}px ${u.t === 'solid' ? 'solid' : u.t[0] > 3 ? 'dashed' : 'dotted'} ${u.c};background:none;height:0"></i>Equilibrio ${u.n.toLowerCase()}</span>`).join('')}
          <span><i style="background:${AZUL}"></i>Pagado a proveedores</span><span><i style="background:${AZUL_OSC}"></i>Otras obligaciones de caja</span>
          <span><i style="border-top:2px solid ${TINTA};background:none;height:0"></i>Cobranza</span><span><i style="background:${VERDE}"></i><i style="background:${ROJO};margin-left:-4px"></i>Sobra o falta</span></div>
        <div class="lienzo xalto eo-c" style="height:660px"></div>
        <div class="fuente">Punto de equilibrio: módulo punto_equilibrio de la plataforma (mismo cálculo que la pantalla «Punto de equilibrio»): venta y contribución por familia (venta − costo − gastos variables + bonificaciones de proveedores a la tasa del ejercicio), fijos de cada umbral y obligaciones de caja; meses cerrados desde la foto de lo real (hasta ${lab(D.cerrado)}), los siguientes desde la versión del presupuesto elegida. Punto = máx(fijos, 0) ÷ (contribución ÷ venta). Obligaciones = pagado a proveedores (compras menos el aumento de la deuda comercial) + obligaciones de caja que no dependen de la venta (sueldos y gastos que salen de caja, intereses netos de lo cobrado a clientes, ganancias, inversiones y dividendos; sin la cancelación de deuda bancaria, que es renovable). Cobranza = venta menos el aumento de los créditos por ventas (con IVA y granos). Cobranza y pagado a proveedores son estimaciones por variación de balance, no pagos registrados uno a uno (para eso, ¿Alcanzan los fondos?). El equilibrio de caja puede quedar debajo del financiero porque sus fijos no incluyen amortizaciones. Foto de lo real del ${esc(String(D.foto || '').slice(8, 10) + '/' + String(D.foto || '').slice(5, 7) + '/' + String(D.foto || '').slice(0, 4))}: con otra foto o con cambios de criterio del módulo, los puntos de un mismo período pueden diferir de corridas anteriores. Triángulo arriba: el punto queda fuera de escala (margen casi nulo o negativo en el período); el valor, en el detalle. Tocá un período para ver de qué está hecho.</div></div>
      <div class="eo-lec" style="margin-top:14px"></div>`;

    const tt = i => {
      const p = P[i], fil = (n, v, c, extra) => `<tr><td style="padding-right:10px${c ? ';color:' + c : ''}">${n}</td><td style="text-align:right">${v}</td>${extra != null ? `<td style="text-align:right;padding-left:8px;color:#666">${extra}</td>` : ''}</tr>`;
      const tipo = p.tipo === 'real' ? 'real' : p.tipo === 'plan' ? 'presupuesto' : `${p.nR} meses reales + ${p.g.length - p.nR} del presupuesto`;
      let h = `<b>${titPer}${lab(p.ym)}</b> <span style="color:#666">(${tipo})</span><table style="font-size:11.5px;margin-top:3px">`;
      h += fil('Venta', M1(p.V)) + (p.py != null ? fil('Mismo mes año anterior', M1(p.py), '#777') : '') + fil('Contribución ÷ venta', P1(p.r), null, `${M2(p.C)} ÷ ${M1(p.V)}`);
      UMB.forEach(u => { const pe = p.pe[u.k]; h += fil('Equilibrio ' + u.n.toLowerCase(), pe == null ? 'sin punto' : M1(pe), u.c, pe == null ? 'margen ≤ 0' : `${M2(p.F[u.k])} ÷ ${P1(p.r)}${pe ? ' · venta ' + (p.V >= pe ? '+' : '') + P0(p.V / pe - 1) : ''}`); });
      h += `<tr><td colspan="3" style="border-top:1px solid #ddd;padding-top:2px"></td></tr>` + fil('Cobranza', M1(p.cob)) + fil('Pagado a proveedores', M1(p.prov), AZUL) + fil('Otras obligaciones de caja', M1(p.fij), AZUL_OSC);
      const d = p.cob == null ? null : p.cob - p.obl;
      if (d != null) h += fil(d >= 0 ? 'Sobra' : 'Falta', `<b style="color:${d >= 0 ? VERDE : ROJO}">${M2(d)}</b>`, null, `${M1(p.cob)} − ${M1(p.obl)}`);
      return h + '</table><span style="color:#666;font-size:11px">Tocá para ver de qué está hecho.</span>';
    };

    const el = cont.querySelector('.eo-c'), ch = echarts.init(el, null, { renderer: 'svg' });
    const gl = { left: 62, right: 118 };
    const ejeX = (gi, mostrar) => ({ type: 'category', gridIndex: gi, data: x, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { show: mostrar, color: '#3D3D3D', fontSize: 10.5 } });
    const ejeY = (gi, nombre, min, max, fmt) => ({ type: 'value', gridIndex: gi, min, max, splitNumber: 4, interval: gi === 2 ? max : undefined, name: nombre, nameTextStyle: { color: '#666', fontSize: 10.5, align: 'left' }, axisLabel: { formatter: fmt, color: '#3D3D3D', fontSize: 10.5, showMaxLabel: gi === 2, showMinLabel: gi === 2 }, splitLine: { lineStyle: { color: '#E6E3DD' } } });
    const fM = v => (v / 1e6).toFixed(top < 30e6 ? 0 : 0) + ' M';
    const serieUmb = u => ({ name: 'Equilibrio ' + u.n.toLowerCase(), type: 'line', xAxisIndex: 0, yAxisIndex: 0, z: 5, connectNulls: false, step: st.modo === 'mes' ? 'middle' : false,
      data: P.map(p => fuera(p.pe[u.k]) ? null : p.pe[u.k]), symbol: 'none', lineStyle: { color: u.c, width: u.w, type: u.t } });
    const marcaFuera = u => ({ type: 'scatter', xAxisIndex: 0, yAxisIndex: 0, z: 6, silent: true, symbol: 'triangle', symbolSize: 7, itemStyle: { color: u.c },
      data: P.map((p, i) => fuera(p.pe[u.k]) ? [i, top * 0.985] : null).filter(Boolean) });
    ch.setOption({
      animation: false, etq: false,
      grid: [{ ...gl, top: 34, height: 270 }, { ...gl, top: 350, height: 170 }, { ...gl, top: 560, bottom: 28 }],
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, backgroundColor: '#fff', borderColor: TINTA, borderWidth: 1, extraCssText: 'border-radius:0', confine: true, formatter: ps => tt(ps[0].dataIndex) },
      xAxis: [ejeX(0, false), ejeX(1, false), ejeX(2, true)],
      yAxis: [ejeY(0, 'Venta y equilibrios (M USD)', 0, top, fM), ejeY(1, 'Obligaciones y cobranza (M USD)', 0, top, fM),
        ejeY(2, 'Sobra o falta (M USD)', -dMax, dMax, v => (v / 1e6).toFixed(Math.abs(dMax) < 3e6 ? 1 : 0).replace('.', ',') + ' M')],
      series: [
        ...(st.modo === 'mes' ? [{ name: 'Año anterior', type: 'bar', xAxisIndex: 0, yAxisIndex: 0, barWidth: '34%', barGap: '-55%', z: 2, data: P.map(p => p.py), itemStyle: { color: GRIS_PY } }] : []),
        { name: 'Venta', type: 'bar', xAxisIndex: 0, yAxisIndex: 0, barWidth: st.modo === 'mes' ? '46%' : '62%', z: 3, data: P.map(p => ({ value: p.V, itemStyle: estiloVenta(p) })),
          markLine: iCorte >= 0 && iCorte < P.length - 1 ? { silent: true, symbol: 'none', lineStyle: { color: '#666', width: 1, type: [3, 3] }, label: { formatter: 'Mes elegido', position: 'insideEndTop', color: '#666', fontSize: 10, backgroundColor: 'rgba(255,255,255,.9)', padding: [1, 3] }, data: [{ xAxis: iCorte }] } : undefined },
        ...UMB.map(serieUmb), ...UMB.map(marcaFuera),
        { name: 'Pagado a proveedores', type: 'bar', stack: 'obl', xAxisIndex: 1, yAxisIndex: 1, barWidth: '62%', data: P.map(p => ({ value: p.prov, itemStyle: estiloObl(p, AZUL) })) },
        { name: 'Otras obligaciones de caja', type: 'bar', stack: 'obl', xAxisIndex: 1, yAxisIndex: 1, data: P.map(p => ({ value: Math.max(p.fij, 0), itemStyle: estiloObl(p, AZUL_OSC) })) },
        { name: 'Cobranza', type: 'line', xAxisIndex: 1, yAxisIndex: 1, z: 5, data: P.map(p => p.cob), symbol: st.modo === 'mes' ? 'rect' : 'none', symbolSize: 4, lineStyle: { color: TINTA, width: 2 }, itemStyle: { color: TINTA } },
        { name: 'Sobra o falta', type: 'bar', xAxisIndex: 2, yAxisIndex: 2, barWidth: '62%',
          data: dif.map((v, i) => v == null ? null : { value: v, itemStyle: P[i].tipo === 'real' ? { color: v >= 0 ? VERDE : ROJO } : { color: '#fff', borderColor: v >= 0 ? VERDE : ROJO, borderWidth: 1.2 } }) },
        { type: 'line', xAxisIndex: 2, yAxisIndex: 2, data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } },
      ],
    });
    // rótulos finales de los tres puntos, en el último período, separados en vertical para no pisarse
    const iF = P.length - 1, finales = UMB.map(u => ({ u, v: P[iF].pe[u.k] })).filter(z => z.v != null && !fuera(z.v)).sort((a, b) => b.v - a.v);
    if (finales.length) {
      const px = finales.map(z => ch.convertToPixel({ xAxisIndex: 0, yAxisIndex: 0 }, [iF, z.v])[1]);
      for (let k = 1; k < px.length; k++) if (px[k] - px[k - 1] < 15) px[k] = px[k - 1] + 15;
      const x0 = ch.getWidth() - gl.right + 6;                    // en el margen derecho, fuera de las barras
      ch.setOption({ graphic: finales.map((z, k) => ({ type: 'text', left: x0, top: px[k] - 7, silent: true, z: 20,
        style: { text: z.u.n + ' ' + M1(z.v), fill: z.u.c, font: '600 10.5px sans-serif' } })) });
    }
    window.addEventListener('resize', () => ch.resize());

    // ---- drill: el período → sus meses (12 m) → la composición del mes (fijos de cada umbral y obligaciones)
    const nivelMes = b => async c => {
      const U = b.U, filaP = (n, v) => `<tr><td>${esc(n)}</td><td class="num">${M2(v)}</td></tr>`;
      const r = b.V > 0 ? b.C / b.V : 0;
      let h = `<p class="nota">${b.real ? 'Mes cerrado (foto de lo real)' : 'Mes del presupuesto v' + esc(String((D.version || {}).id || ''))}. Venta ${M2(b.V)}, contribución ${M2(b.C)} (${P1(r)} de la venta).</p>`;
      UMB.forEach(u => { const pe = punto(U[u.k].total, r);
        h += `<h4 style="margin:12px 0 4px;color:${u.c}">Equilibrio ${u.n.toLowerCase()}: ${pe == null ? 'sin punto (margen ≤ 0)' : M2(pe)}</h4><p class="nota" style="margin:0 0 4px">${u.que}. Punto = ${M2(U[u.k].total)} ÷ ${P1(r)}.</p>
          <table class="t"><tbody>${Object.entries(U[u.k].partes || {}).map(([n, v]) => filaP(n, v)).join('')}<tr class="tot"><td>Fijos del umbral</td><td class="num">${M2(U[u.k].total)}</td></tr></tbody></table>`; });
      const cj = b.x.caja || {};
      h += `<h4 style="margin:14px 0 4px">Cobranza contra obligaciones</h4><table class="t"><tbody>${filaP('Cobranza del mes', cj.cobranza)}${filaP('Pagado a proveedores', -(cj.pago_proveedores || 0))}${filaP('Otras obligaciones de caja (umbral de caja)', -U.caja.total)}<tr class="tot"><td>${cj.cobranza - cj.pago_proveedores - U.caja.total >= 0 ? 'Sobra' : 'Falta'}</td><td class="num">${M2(cj.cobranza - cj.pago_proveedores - U.caja.total)}</td></tr></tbody></table>
        <p class="nota" style="margin-top:10px">Por familia, unidades en el punto y mezcla óptima: <a href="#/m/punto-equilibrio">Punto de equilibrio de un mes, por familia</a> (elegí ${lab(b.ym)} en su selector de mes).${b.real ? ' Las obligaciones por factura, vencimiento a vencimiento: <a href="#/cobertura-vencimientos">¿Alcanzan los fondos?</a>' : ''}</p>`;
      c.innerHTML = h;
    };
    const nivelPer = p => async c => {
      c.innerHTML = `<p class="nota">Los 12 meses de la ventana. Tocá un mes para ver de qué están hechos sus puntos y sus obligaciones.</p>
        <table class="t"><thead><tr><th>Mes</th><th class="num">Venta</th><th class="num">Contrib. %</th>${UMB.map(u => `<th class="num" style="color:${u.c}">Eq. ${u.n.toLowerCase()}</th>`).join('')}<th class="num">Cobranza</th><th class="num">Obligaciones</th><th class="num">Sobra / falta</th></tr></thead><tbody>
        ${p.g.map((b, j) => { const r = b.V > 0 ? b.C / b.V : 0, d = b.cob == null ? null : b.cob - b.prov - b.fij; return `<tr class="clic" data-j="${j}"><td>${lab(b.ym)}${b.real ? '' : ' <span class="nota">ppto.</span>'}</td><td class="num">${M2(b.V)}</td><td class="num">${P1(r)}</td>${UMB.map(u => `<td class="num">${M2(punto(b.F[u.k], r))}</td>`).join('')}<td class="num">${M2(b.cob)}</td><td class="num">${M2(b.prov + b.fij)}</td><td class="num" style="color:${d == null ? '' : d >= 0 ? VERDE : ROJO}">${M2(d)}</td></tr>`; }).join('')}
        <tr class="tot"><td>12 meses</td><td class="num">${M2(p.V)}</td><td class="num">${P1(p.r)}</td>${UMB.map(u => `<td class="num">${M2(p.pe[u.k])}</td>`).join('')}<td class="num">${M2(p.cob)}</td><td class="num">${M2(p.obl)}</td><td class="num">${M2(p.cob == null ? null : p.cob - p.obl)}</td></tr></tbody></table>
        <p class="nota">El punto de 12 meses no es la suma de los puntos de cada mes: es la suma de los fijos ÷ el margen de los 12 meses juntos.</p>`;
      c.querySelectorAll('tr.clic').forEach(t => t.onclick = () => { const b = p.g[+t.dataset.j]; DR.sumar(lab(b.ym), nivelMes(b)); });
    };
    if (DR) ch.getZr().on('click', e => {
      let q = null; for (const gi of [0, 1, 2]) { q = ch.convertFromPixel({ gridIndex: gi }, [e.offsetX, e.offsetY]); if (q && ch.containPixel({ gridIndex: gi }, [e.offsetX, e.offsetY])) break; q = null; }
      if (!q) return; const p = P[Math.round(q[0])]; if (!p) return;
      ch.dispatchAction({ type: 'hideTip' });
      if (st.modo === '12m') DR.abrir('Equilibrio · 12 meses a ' + lab(p.ym), nivelPer(p)); else DR.abrir('Equilibrio · ' + lab(p.ym), nivelMes(p.g[0]));
    });

    // ---- lectura neutral: cuántos períodos reales quedaron debajo de cada punto y cuántos con falta de cobranza
    const reales = P.filter(p => p.tipo === 'real' && p.ym <= S.mes);
    if (reales.length >= 3) {
      const deb = u => reales.filter(p => p.pe[u.k] == null || p.V < p.pe[u.k]).length, falta = reales.filter(p => p.cob != null && p.cob < p.obl).length;
      const plan = P.filter(p => p.tipo !== 'real');
      const unidad = st.modo === '12m' ? 'ventanas de 12 meses' : 'meses';
      cont.querySelector('.eo-lec').innerHTML = `<div class="recuadro-resumen"><b>Lectura.</b> De ${reales.length} ${unidad} cerrados (${x[P.indexOf(reales[0])]} a ${x[P.indexOf(reales[reales.length - 1])]}), la venta quedó debajo del equilibrio económico en ${deb(UMB[0])}, del financiero en ${deb(UMB[1])} y del de caja en ${deb(UMB[2])}; la cobranza no alcanzó las obligaciones en ${falta}.
        En el último, ${lab(ult.ym)}, la venta fue ${M1(ult.V)} con un margen de contribución de ${P1(ult.r)}: con un punto más de margen (${P1(ult.r + 0.01)}) el equilibrio de caja pasaría de ${M1(ult.pe.caja)} a ${M1(punto(ult.F.caja, ult.r + 0.01))}.
        ${plan.length ? `Con el presupuesto v${esc(String((D.version || {}).id || ''))}, ${plan.filter(p => p.pe.caja != null && p.V >= p.pe.caja).length} de ${plan.length} ${unidad} proyectados superan el equilibrio de caja y en ${plan.filter(p => p.cob != null && p.cob < p.obl).length} la cobranza queda debajo de las obligaciones.` : ''}
        La relación entre las dos mitades: superar el equilibrio de caja dice que el negocio genera lo suficiente si cobra y paga al mismo ritmo; el panel de abajo muestra si de verdad cobró a tiempo para pagar lo que vencía.</div>`;
    }
  }

  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['equilibrio-obligaciones', 'Equilibrio contra obligaciones', (app, ctx) => vista(app, ctx)]);
})();
