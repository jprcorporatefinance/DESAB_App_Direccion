/* Tablero de la Dirección · «¿Más líquido y menos rentable?» (27/11/2026, pedido de JPR).
   Un solo gráfico con dos ejes proporcionales (los dos parten del mismo cero y guardan la misma relación mínimo/máximo):
   a la izquierda el ROIC (total o repetible) contra el WACC, con la zona entre ambos en verde cuando el ROIC supera al WACC
   (EVA positivo) y en rojo cuando no (EVA negativo); a la derecha la caja DISPONIBLE (bancos, caja, fondos a rendir, comitentes y FCI; sin cartera de cheques), real y proyectada.
   Corregido el 01/12/2026: antes mostraba el saldo del pronóstico de tesorería, que sumaba ≈ 16 M de cheques en cartera.
   Granularidad: mes, trimestre o ejercicio. Unidad: con una unidad elegida el ROIC es el de esa unidad (desde EJ23, pentagono/negocios);
   la caja y el WACC son de la empresa entera (una sola tesorería y una sola financiación).
   Datos: /api/pentagono/serie (ROIC y WACC de 12 meses), /api/pentagono/negocios (por unidad), /api/pentagono/caja-disponible (caja disponible real
   reconstruida desde el mayor y proyectada con la posición oficial, pentagono/caja_disponible.py). */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const VERDE = '#1F7A5A', ROJO = '#C8102E', AZUL = '#006BA2', TINTA = '#121212', GRIS = '#8A8A8A';
  const NOMU = { cons: 'Consolidado', ins: 'Insumos', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios' };
  const st = { gran: 'mes', medida: 'rep' };

  async function vista(app, ctx) {
    app.innerHTML = `
      <div class="kicker">1 · Qué pasó · Rentabilidad y valor</div>
      <h1>¿Más líquido y menos rentable?</h1>
      <p class="baj">El ROIC contra el WACC y, en el mismo gráfico, la caja. Verde: el negocio rinde más de lo que cuesta el capital (EVA positivo); rojo: rinde menos (EVA negativo). La línea azul es la caja disponible (bancos, caja e inversiones, sin los cheques en cartera); la línea fina, la caja mínima de Tesorería. Si la caja sube mientras el rojo se agranda, la empresa se está poniendo más líquida y menos rentable.</p>
      <div id="lr-cont"></div>`;
    return grafico($('#lr-cont'), ctx);
  }

  /* El gráfico solo, dentro de cualquier contenedor (03/12/2026: lo usa también «ROIC repetible › Serie histórica»).
     opt.titulo: h3 del gráfico; opt.lectura: false para no escribir la lectura de abajo. Tocar un período abre el ROIC de 12 meses a ese mes hasta el comprobante. */
  async function grafico(cont, ctx, opt = {}) {
    const { S, api, cache, F, esc } = ctx;
    const q = s => cont.querySelector(s);
    const uni = S.uni || 'cons';
    const viejo = q('.lr-c'); if (viejo && echarts.getInstanceByDom(viejo)) echarts.getInstanceByDom(viejo).dispose();
    cont.innerHTML = `
      <div class="ctrl">Ver ${seg('lr-g', [['mes', 'Mes a mes'], ['tri', 'Trimestre'], ['ej', 'Ejercicio (anual)']], st.gran)} &nbsp; ROIC ${seg('lr-m', [['rep', 'Repetible'], ['tot', 'Total']], st.medida)}
        <span class="nota">Unidad: <b>${NOMU[uni]}</b>${uni !== 'cons' ? ' (desde EJ23; la caja y el WACC son de la empresa entera)' : ''}. Mes y horizonte se eligen arriba.</span></div>
      <div class="graf"><h3>${opt.titulo || 'ROIC y WACC (eje izquierdo) contra la caja disponible (eje derecho)'}</h3>
        <p class="sub lr-sub"></p>
        <div class="leyenda"><span><i style="background:${TINTA}"></i>ROIC</span><span><i style="border-top:2px dashed ${GRIS};background:none;height:0"></i>WACC</span><span><i style="background:${VERDE};opacity:.35"></i>ROIC sobre el WACC: crea valor</span><span><i style="background:${ROJO};opacity:.3"></i>ROIC debajo del WACC: destruye valor</span><span><i style="background:${AZUL}"></i>Caja disponible (real)</span><span><i style="border-top:2px dashed ${AZUL};background:none;height:0"></i>Proyectada (posición oficial)</span><span><i style="border-top:1px solid ${AZUL};background:none;height:0;opacity:.6"></i>Caja mínima</span><span><i style="background:${VERDE}"></i><i style="background:${ROJO};margin-left:-4px"></i>EVA ${st.medida === 'rep' ? 'repetible' : 'total'} de 12 meses (abajo, M USD)</span></div>
        <div class="lienzo xalto lr-c" style="height:580px"></div>
        <div class="fuente">ROIC y WACC: 12 meses móviles, pentágono de DESAB (réplica de Clarion); por unidad, pentagono/negocios. EVA de 12 meses = (ROIC − WACC) × capital promedio, serie del Tablero. Caja disponible: saldo del mayor de Clarion de bancos, caja, fondos a rendir, comitentes y FCI al cierre de cada período, USD (cuentas en pesos al BNA divisa del día 1 del mes siguiente); no incluye la cartera de cheques de terceros, que se endosa como medio de pago. Ejercicios cerrados: hacia atrás desde el asiento de cierre (EJ13–EJ26 cuadran al dólar); ejercicio en curso: caja multiescala. Proyectado: posición financiera oficial con la renovación de préstamos de la tabla única (saldo a fin de mes; el mínimo del mes en el detalle). Los dos ejes parten del mismo cero y guardan la misma proporción mínimo/máximo.</div></div>
      <div class="lr-lec" style="margin-top:14px"></div>`;
    cont.querySelectorAll('#lr-g button').forEach(b => b.onclick = () => { st.gran = b.dataset.v; grafico(cont, ctx, opt); });
    cont.querySelectorAll('#lr-m button').forEach(b => b.onclick = () => { st.medida = b.dataset.v; grafico(cont, ctx, opt); });

    const serie = await cache('serie:' + S.mes, () => api('/api/pentagono/serie?mes=' + S.mes)).catch(() => null) || S.serie;
    const meses = (serie && serie.meses) || [];
    const caja = await cache('lr-disp', () => api('/api/pentagono/caja-disponible'));
    const neg = uni !== 'cons' ? await cache('lr-neg:' + S.mes, () => api('/api/pentagono/negocios?mes=' + S.mes)) : null;

    // ---- filas mensuales: ROIC (empresa o unidad), WACC, caja real y proyectada
    const CJ = {}; Object.entries(caja.meses || {}).forEach(([k, v]) => { CJ[k] = { r: v.disponible, d: v }; });
    Object.entries(caja.proyectado || {}).forEach(([k, v]) => { if (k > (caja.ultimo_real || '').slice(0, 7)) CJ[k] = Object.assign(CJ[k] || {}, { p: v.fin, pd: v }); });
    const CMIN = (caja.posicion_oficial || {}).caja_minima || null;
    const U = {}; if (neg) (neg.historia || []).forEach(h => { const z = (h.u || {})[uni]; if (z) U[h.ym] = z; });
    const desde = ctx.desdeHor ? ctx.desdeHor() : '0000-00';
    const base = meses.filter(m => m.roic != null && m.wacc != null && m.ym <= S.mes && m.ym >= desde).map(m => {
      const z = U[m.ym];
      const roic = uni === 'cons' ? (st.medida === 'rep' ? m.roic_rep : m.roic) : (z ? (st.medida === 'rep' ? z.roic_rep : z.roic) : null);
      const eva = uni === 'cons' ? (st.medida === 'rep' ? m.eva_rep : m.eva) : (z ? (st.medida === 'rep' ? z.eva_rep : z.eva) : null);
      return { ym: m.ym, roic, wacc: m.wacc, K: uni === 'cons' ? m.K_p : (z ? z.K : null), eva: eva == null ? null : eva, caja: CJ[m.ym] ? CJ[m.ym].r : null, proy: null };
    }).filter(f => uni === 'cons' || f.roic != null);
    // caja proyectada después del mes elegido (sin ROIC)
    // después del mes elegido: la caja real que ya hay (sin ROIC todavía) y luego la proyectada
    const futuro = Object.keys(CJ).filter(k => k > S.mes && (CJ[k].r != null || CJ[k].p != null)).sort().map(k => ({ ym: k, roic: null, wacc: null, caja: CJ[k].r != null ? CJ[k].r : null, proy: CJ[k].r == null ? CJ[k].p : null }));
    let filas0 = base.concat(futuro);
    const iu = filas0.map(f => f.caja != null).lastIndexOf(true);
    if (iu >= 0 && iu < filas0.length - 1 && filas0[iu + 1].proy != null) filas0[iu].proy = filas0[iu].caja;
    let filas = filas0;
    // ---- granularidad: fin de trimestre o de ejercicio (junio), más el último mes elegido
    const esFin = ym => st.gran === 'mes' ? true : st.gran === 'tri' ? ['03', '06', '09', '12'].includes(ym.slice(5, 7)) : ym.slice(5, 7) === '06';
    if (st.gran !== 'mes') {
      filas = filas.filter((f, i) => esFin(f.ym) || f.ym === S.mes).map(f => Object.assign({}, f));
      // la proyección arranca en el último cierre real que quedó en la vista (si no, el tramo punteado queda suelto)
      const ur = filas.map(f => f.caja != null).lastIndexOf(true);
      if (ur >= 0 && filas.slice(ur + 1).some(f => f.proy != null)) filas[ur].proy = filas[ur].caja;
    }
    // en la vista por ejercicio, el mes elegido que no es junio es una ventana de 12 meses: se rotula así para no confundirlo con un ejercicio
    const lab = ym => st.gran === 'ej' ? (ym.slice(5, 7) === '06' ? 'EJ' + ym.slice(2, 4) : (ym === S.mes ? '12 m a ' : '') + F.mes(ym)) : F.mes(ym);
    if (!filas.length) { q('.lr-c').innerHTML = '<p class="nota">No hay datos para este horizonte y esta unidad.</p>'; return; }

    // ---- ejes proporcionales: mismo cero y misma relación mínimo/máximo
    const R = filas.flatMap(f => [f.roic, f.wacc]).filter(v => v != null), Cj = filas.flatMap(f => [f.caja, f.proy]).concat(CMIN ? [CMIN] : []).filter(v => v != null).map(v => v / 1e6);
    const rMax = Math.max(0.01, ...R), rMin = Math.min(0, ...R), cMax = Math.max(0.1, ...Cj), cMin = Math.min(0, ...Cj);
    const neg_ = Math.max(-rMin / rMax, -cMin / cMax);          // fracción negativa común
    const L = { max: rMax * 1.08, min: -neg_ * rMax * 1.08 }, Rr = { max: cMax * 1.08, min: -neg_ * cMax * 1.08 };

    // EVA de 12 meses (M USD) para el panel de abajo; escala propia, con el cero siempre a la vista
    const eva = filas.map(f => f.roic == null || f.eva == null ? null : f.eva);
    const Ev = eva.filter(v => v != null), iUlt = eva.map(v => v != null).lastIndexOf(true);
    const eMax = Math.max(0.2, ...Ev), eMin = Math.min(-0.2, ...Ev), ePad = (eMax - eMin) * 0.22;
    const E = { max: eMax + ePad, min: eMin - ePad };
    const x = filas.map(f => lab(f.ym));

    const roic = filas.map(f => f.roic), wacc = filas.map(f => f.wacc);
    const cajaR = filas.map(f => f.caja == null ? null : f.caja / 1e6), cajaP = filas.map(f => f.proy == null ? null : f.proy / 1e6);
    const iCaja = cajaR.map(v => v != null).lastIndexOf(true);
    // el último saldo real puede ser de un mes sin cerrar (ultimo_real = fecha del saldo): se rotula con la fecha
    const ultParcial = caja.ultimo_real && caja.ultimo_real.slice(8, 10) < '28' ? caja.ultimo_real : null;
    const iRoic = roic.map(v => v != null).lastIndexOf(true);
    const pc = v => v == null ? '–' : (v * 100).toFixed(1).replace('.', ',') + ' %', mu = v => v == null ? '–' : v.toFixed(1).replace('.', ',') + ' M';
    const mu2 = v => (v / 1e6).toFixed(2).replace('.', ',') + ' M';
    const detCaja = f => { const c = CJ[f.ym] || {};
      if (f.caja != null) { const d = c.d || {}; const ab = d.bancos != null ? ` <span style="color:#666">(bancos ${mu2(d.bancos)} · caja ${mu2(d.caja || 0)} · inversiones ${mu2(d.inversiones || 0)})</span>` : '';
        return `Caja disponible ${mu2(f.caja)}${ab}`; }
      if (f.proy != null) { const p = c.pd || {}; return `Caja disponible proyectada ${mu2(f.proy)} a fin de mes${p.minimo != null ? `<br>Mínimo del mes ${mu2(p.minimo)} el ${p.dia_minimo.slice(8, 10)}/${p.dia_minimo.slice(5, 7)}` : ''}${CMIN && p.minimo != null && p.minimo < CMIN ? `<br><span style="color:${ROJO}">Por debajo de la caja mínima (${mu2(CMIN)})</span>` : ''}`; }
      return 'Caja disponible –'; };
    const el = q('.lr-c'); const ch = echarts.init(el, null, { renderer: 'svg' });
    ch.setOption({
      animation: false, etq: false, grid: [{ left: 54, right: 112, top: 40, height: 340 }, { left: 54, right: 112, top: 430, bottom: 30 }],
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      tooltip: { trigger: 'axis', backgroundColor: '#fff', borderColor: TINTA, borderWidth: 1, extraCssText: 'border-radius:0',
        formatter: ps => { const i = ps[0].dataIndex, f = filas[i]; const sp = f.roic != null ? f.roic - f.wacc : null;
          return `<b>${x[i]}</b><br>ROIC ${st.medida === 'rep' ? 'repetible ' : ''}${pc(f.roic)} · WACC ${pc(f.wacc)}<br>${sp == null ? '' : `<span style="color:${sp >= 0 ? VERDE : ROJO}">Spread ${(sp * 100).toFixed(1).replace('.', ',')} pp: ${sp >= 0 ? 'crea' : 'destruye'} valor</span><br>${f.eva != null ? `EVA de 12 meses ${f.eva.toFixed(2).replace('.', ',')} M = spread × capital promedio ${f.K != null ? f.K.toFixed(1).replace('.', ',') + ' M' : ''}<br>` : ''}`}${detCaja(f)}${f.roic != null && ctx.nivelRoic ? '<br><span style="color:#666;font-size:11px">ROIC y WACC: 12 meses a fin de ' + x[i] + '. Tocá para abrir el ROIC hasta el comprobante.</span>' : ''}`; } },
      xAxis: [{ type: 'category', data: x, boundaryGap: true, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { show: false } },
        { type: 'category', gridIndex: 1, data: x, boundaryGap: true, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { color: '#3D3D3D', fontSize: 10.5 } }],
      yAxis: [
        { type: 'value', min: L.min, max: L.max, axisLabel: { formatter: v => (v * 100).toFixed(0) + ' %', color: '#3D3D3D', fontSize: 10.5, showMaxLabel: false, showMinLabel: false }, splitLine: { lineStyle: { color: '#E6E3DD' } }, name: 'ROIC y WACC', nameTextStyle: { color: '#666', fontSize: 10.5, align: 'left' } },
        { type: 'value', min: Rr.min, max: Rr.max, axisLabel: { formatter: v => (Rr.max - Rr.min < 15 ? v.toFixed(1).replace('.', ',') : v.toFixed(0)) + ' M', color: AZUL, fontSize: 10.5, showMaxLabel: false, showMinLabel: false }, splitLine: { show: false }, name: 'Caja (M USD)', nameTextStyle: { color: AZUL, fontSize: 10.5, align: 'right' } },
        { type: 'value', gridIndex: 1, min: E.min, max: E.max, splitNumber: 2, axisLabel: { formatter: v => v.toFixed(Math.abs(E.max - E.min) < 6 ? 1 : 0).replace('.', ',') + ' M', color: '#3D3D3D', fontSize: 10.5, showMaxLabel: false, showMinLabel: false }, splitLine: { lineStyle: { color: '#E6E3DD' } }, name: st.medida === 'rep' ? 'EVA repetible de 12 meses' : 'EVA total de 12 meses', nameTextStyle: { color: '#666', fontSize: 10.5, align: 'left' } }],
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
        { name: 'ROIC', type: 'line', data: roic, symbol: 'none', lineStyle: { color: TINTA, width: 2.2 },
          markPoint: iRoic < 0 ? undefined : { silent: true, symbol: 'circle', symbolSize: 5, itemStyle: { color: TINTA },
            label: { show: true, position: 'top', distance: 16, formatter: 'ROIC ' + pc(roic[iRoic]), color: TINTA, fontSize: 10.5, fontWeight: 600, backgroundColor: 'rgba(255,255,255,.9)', padding: [1, 3] },
            data: [{ coord: [iRoic, roic[iRoic]] }] } },
        /* rótulo en el último cierre real de caja (endLabel no lo muestra cuando la serie termina en nulos) */
        { name: 'Caja', type: 'line', yAxisIndex: 1, data: cajaR, symbol: 'none', lineStyle: { color: AZUL, width: 2 },
          markPoint: iCaja < 0 ? undefined : { silent: true, symbol: 'circle', symbolSize: 5, itemStyle: { color: AZUL },
            label: { show: true, position: 'bottom', distance: 10, formatter: 'Caja ' + mu(cajaR[iCaja]) + (ultParcial && filas[iCaja].ym === ultParcial.slice(0, 7) ? ' al ' + ultParcial.slice(8, 10) + '/' + ultParcial.slice(5, 7) : ''), color: AZUL, fontSize: 10.5, fontWeight: 600, backgroundColor: 'rgba(255,255,255,.9)', padding: [1, 3] },
            data: [{ coord: [iCaja, cajaR[iCaja]] }] } },
        { name: 'Caja proyectada', type: 'line', yAxisIndex: 1, data: cajaP, symbol: 'none', lineStyle: { color: AZUL, width: 2, type: [5, 4] }, endLabel: { show: true, formatter: p => p.value == null ? '' : 'Proyectada ' + mu(p.value), color: AZUL, fontSize: 10.5, backgroundColor: 'rgba(255,255,255,.9)', padding: [1, 3] } },
        { type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } },
        /* EVA de 12 meses en M USD, en su propio panel: verde crea, rojo destruye; rótulo sólo en el último período (y en todos si son ejercicios) */
        { name: 'EVA', type: 'bar', xAxisIndex: 1, yAxisIndex: 2, barMaxWidth: 26, barCategoryGap: '30%',
          data: eva.map((v, i) => v == null ? null : { value: v, itemStyle: { color: v >= 0 ? VERDE : ROJO, opacity: i === iUlt ? 1 : 0.78 },
            label: { show: st.gran === 'ej' || i === iUlt, position: v >= 0 ? 'top' : 'bottom', formatter: p => p.value.toFixed(2).replace('.', ','), color: v >= 0 ? VERDE : ROJO, fontSize: 10, fontWeight: i === iUlt ? 600 : 400 } }) },
        { type: 'line', xAxisIndex: 1, yAxisIndex: 2, data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } },
        { type: 'line', yAxisIndex: 1, data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: AZUL, width: 1, opacity: .6 }, label: { show: !!CMIN, position: 'insideStartTop', formatter: 'Caja mínima ' + (CMIN ? mu2(CMIN) : ''), color: AZUL, fontSize: 10, backgroundColor: 'rgba(255,255,255,.9)', padding: [1, 3] }, data: CMIN ? [{ yAxis: CMIN / 1e6 }] : [] } }]
    });
    window.addEventListener('resize', () => ch.resize());
    // drill: tocar cualquier punto del período abre el ROIC de 12 meses a ese mes (repetible / no repetible → causas → cuentas → comprobante)
    if (ctx.D && ctx.nivelRoic) ch.getZr().on('click', e => {
      const p = ch.convertFromPixel({ gridIndex: 0 }, [e.offsetX, e.offsetY]) || ch.convertFromPixel({ gridIndex: 1 }, [e.offsetX, e.offsetY]); if (!p) return;
      const f = filas[Math.round(p[0])]; if (!f || f.roic == null) return;
      ctx.D.abrir('ROIC de 12 meses a ' + F.mesL(f.ym), ctx.nivelRoic(f.ym));
    });
    q('.lr-sub').textContent = `${st.medida === 'rep' ? 'ROIC repetible' : 'ROIC total'} de 12 meses ${uni === 'cons' ? 'de la empresa' : 'de ' + NOMU[uni]} y WACC de la empresa · caja disponible (sin cartera)${ultParcial ? `, real hasta el ${ultParcial.slice(8, 10)}/${ultParcial.slice(5, 7)}/${ultParcial.slice(2, 4)} (después del mes elegido y del último cierre)` : ''} · ${x[0]} a ${x[x.length - 1]}${ctx.horTxt ? ' · ' + ctx.horTxt() : ''}`;

    // ---- lectura: ¿más líquido y menos rentable? correlación y cambio en el período
    const reales = filas.filter(f => f.roic != null && f.caja != null);
    let lec = '';
    if (reales.length >= 4) {
      const a = reales.map(f => f.caja / 1e6), b = reales.map(f => f.roic - f.wacc);
      const ma = a.reduce((s, v) => s + v, 0) / a.length, mb = b.reduce((s, v) => s + v, 0) / b.length;
      const cov = a.reduce((s, v, i) => s + (v - ma) * (b[i] - mb), 0), r = cov / Math.sqrt(a.reduce((s, v) => s + (v - ma) ** 2, 0) * b.reduce((s, v) => s + (v - mb) ** 2, 0));
      const i0 = reales[0], i1 = reales[reales.length - 1], dC = (i1.caja - i0.caja) / 1e6, dS = (i1.roic - i1.wacc) - (i0.roic - i0.wacc);
      const verdes = reales.filter(f => f.roic >= f.wacc).length;
      lec = `<div class="recuadro-resumen"><b>Lectura.</b> De ${lab(i0.ym)} a ${lab(i1.ym)} la caja ${dC >= 0 ? 'subió' : 'bajó'} ${Math.abs(dC).toFixed(1).replace('.', ',')} M (de ${mu(i0.caja / 1e6)} a ${mu(i1.caja / 1e6)}) y el spread ${st.medida === 'rep' ? 'repetible ' : ''}${dS >= 0 ? 'subió' : 'bajó'} ${Math.abs(dS * 100).toFixed(1).replace('.', ',')} pp (de ${(((i0.roic - i0.wacc) * 100).toFixed(1)).replace('.', ',')} a ${(((i1.roic - i1.wacc) * 100).toFixed(1)).replace('.', ',')} pp).
        Creó valor en ${verdes} de ${reales.length} períodos. Correlación entre caja y spread: <b>${r.toFixed(2).replace('.', ',')}</b> ${r < -0.3 ? '(más caja vino con menos rentabilidad)' : r > 0.3 ? '(caja y rentabilidad se movieron juntas)' : '(sin relación clara)'}.
        <br><br><b>Cuánta caja hubo de verdad.</b> La caja disponible promedió ${mu(ma)} (máximo ${mu(Math.max(...a))}) y estuvo por debajo de la caja mínima de Tesorería${CMIN ? ` (${mu2(CMIN)})` : ''} en ${CMIN ? reales.filter(f => f.caja < CMIN).length : '–'} de ${reales.length} cierres. ${(() => { const pr = Object.values(caja.proyectado || {}); if (!pr.length) return ''; const mn = pr.reduce((m, v) => v.minimo < m.minimo ? v : m); return `La posición oficial proyecta un mínimo de ${mu2(mn.minimo)} el ${mn.dia_minimo.slice(8, 10)}/${mn.dia_minimo.slice(5, 7)}/${mn.dia_minimo.slice(2, 4)}, con la renovación de préstamos de la tabla única.`; })()}
        DESAB nunca tuvo mucha plata en el banco: la liquidez que se veía era la cartera de cheques de clientes, que se endosa a proveedores, y el plazo que dan los proveedores. Funcionó porque el capital de trabajo se financió con cheques y con proveedores, no porque sobrara caja.
        <br><br><b>Por qué puede pasar.</b> La caja de DESAB no entra en el capital que se le cobra al negocio (deudores, stock, bienes de uso y un mes de estructura): una caja alta no baja el ROIC por sí misma. Lo que la vuelve un problema es <i>de dónde sale</i> y <i>qué rinde</i>: si la financian los proveedores (hoy 140 días de plazo) mientras el margen repetible cae, la empresa acumula liquidez prestada y el negocio rinde menos que el WACC; y si esos fondos quedan en pesos o sin colocar, rinden por debajo de su costo (los pesos ociosos costaron 4,58 M desde EJ15, posición financiera óptima). Para separar las dos cosas, mirá la caja contra el capital en
        <a href="#/spread">Spread y EVA</a>, la posición en <a href="#/posicion-optima">Posición financiera óptima</a> y las causas del margen en <a href="#/roic">ROIC repetible</a>.</div>`;
    }
    q('.lr-lec').innerHTML = opt.lectura === false ? '' : lec;
  }
  function seg(id, ops, act) { return `<span class="seg" id="${id}">${ops.map(([v, t]) => `<button data-v="${v}" class="${v === act ? 'act' : ''}">${t}</button>`).join('')}</span>`; }
  window.LiquidezRoic = { grafico };
  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['liquidez-roic', '¿Más líquido y menos rentable?', (app, ctx) => vista(app, ctx)]);
  // 03/12/2026: ya no va en el menú; es «Serie histórica» dentro de ROIC repetible (#/roic?p=serie). El link viejo sigue andando.
})();
