/* Tablero de la Dirección · Flujo de bancos: paneles de decisión (27/11/2026).
   window.FLUJO_EXT = { decision, endosos, fuentes, tablaDiaria, modelos } — los llama flujo_bancos.js con los datos de
   /api/pentagono/vivo/flujo (pentagono/flujo_bancos.py, flujo_riesgo.py, flujo_modelos.py). Gráficos con G.montar + G.marco (botón del CFO).
   Código visual fijo: real lleno; estimado punteado o con contorno a rayas; banda P10–P90 como área clara; granos en violeta, sin sumar. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const C = { tinta: '#121212', azul: '#1F4E79', naranja: '#D9822B', verde: '#2B8A3E', rojo: '#C8102E', gris: '#8C8C8C', violeta: '#6F4E9C' };
  const PAL = ['#1F4E79', '#C8102E', '#2B8A3E', '#D9822B', '#6F4E9C', '#0B7A75', '#8C6D1F', '#5C5C5C', '#B0306A', '#3E7CB1', '#9C6644', '#4D7C0F'];
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const fm = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + (Math.abs(v) < 5000 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, Math.abs(v) >= 1e7 ? 1 : 2) + ' M');
  const fs = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + (Math.abs(v) < 5000 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, Math.abs(v) >= 1e7 ? 1 : 2) + ' M');
  const fu = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + 'USD ' + nf(Math.abs(v));
  const fp = (v, d = 0) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const dm = s => s ? s.slice(8, 10) + '/' + s.slice(5, 7) : '';
  const fecha = s => { if (!s) return '–'; const d = s.slice(0, 10).split('-'); return d[2] + '/' + d[1] + '/' + d[0]; };
  const M = v => v == null || !isFinite(v) ? null : v / 1e6;

  function estilos() {
    if ($('#fx-estilos')) return;
    const s = document.createElement('style'); s.id = 'fx-estilos';
    s.textContent = `
.fx-mult{display:grid;grid-template-columns:repeat(3,1fr);gap:18px 22px}
@media(max-width:1100px){.fx-mult{grid-template-columns:repeat(2,1fr)}} @media(max-width:700px){.fx-mult{grid-template-columns:1fr}}
.fx-mini h4{font:700 12.5px var(--sans);margin:0 0 2px} .fx-mini .s{font-size:11px;color:var(--gris);margin:0 0 4px}
.fx-mini .lz{height:190px}
.fx-sup{display:flex;flex-wrap:wrap;gap:8px 18px;font-size:12px;margin:8px 0}
.fx-sup label{display:flex;gap:6px;align-items:center} .fx-sup input{width:64px;font:600 12px var(--sans);text-align:right;padding:3px 5px;border:1px solid var(--regla,#ccc)}
.fx-tbl td.pr,.fx-tbl th.pr{background:#F3F3F1} .fx-tbl th.pr{color:#555}
.fx-reco{border-left:4px solid var(--roja,#E3120B);padding:10px 14px;background:#FBFAF7;font-size:14px;line-height:1.55;margin:8px 0}
`;
    document.head.appendChild(s);
  }

  /* ------------------------------------------------------------ decisión de liquidez */
  function decision(D, el, ctx, recargar) {
    estilos();
    const R = D.riesgo || {};
    if (R.error) { el.innerHTML = `<div class="graf"><h3>Decisión de liquidez</h3><div class="aviso">${esc(R.error)}</div></div>`; return; }
    const De = R.decision, A = R.abanico, SUP = R.supuestos || {};
    let hz = 'cierre';
    const nomH = { '30': '30 días', '60': '60 días', '90': '90 días', cierre: 'hasta el ' + fecha(D.hasta) };
    el.innerHTML = `<div class="graf"><h3>Decisión de liquidez: cuánto tener líquido y dónde poner el resto</h3>
      <p class="sub">Cada estrategia corre sobre los mismos ${nf(2000)} futuros del Monte Carlo del saldo (escenario <b>${esc(D.escenario.nombre)}</b>). El faltante contra la caja mínima se cubre con la fuente más barata: ${esc(De.escalera)}.</p>
      <div class="kpis k4">${ctx.kpi('Punto de riesgo', A.punto_riesgo_minimo ? fecha(A.punto_riesgo_minimo) : 'no hay', 'primer día con P10 bajo la caja mínima', A.punto_riesgo_minimo ? 'no' : 'ok')}
        ${ctx.kpi('Riesgo de descubierto', A.punto_riesgo_cero ? fecha(A.punto_riesgo_cero) : 'no hay', 'primer día con P10 bajo cero', A.punto_riesgo_cero ? 'no' : 'ok')}
        ${ctx.kpi('P(descubierto) a 30 días', fp((A.p_descubierto_alguna_vez || {})['30']), `a 90 días ${fp((A.p_descubierto_alguna_vez || {})['90'])} · al cierre ${fp((A.p_descubierto_alguna_vez || {}).cierre)}`)}
        ${ctx.kpi('Faltante esperado', fm(De.faltante_usd_dias / Math.max(1, D.proyeccion.dias.length)), `promedio diario contra la caja mínima · ${fu(De.faltante_usd_dias)} USD·día`)}</div>
      <div class="fx-reco"><b>Recomendación:</b> ${esc(De.fundamento)}</div>
      <div class="fb-ctrl"><span class="fb-l">Horizonte</span><span class="seg" id="fx-hz">${Object.keys(nomH).map(k => `<button data-v="${k}" class="${k === hz ? 'act' : ''}">${nomH[k]}</button>`).join('')}</span></div>
      <div class="tabla-env" id="fx-estr" style="margin-top:6px"></div>
      <div class="lienzo" id="fx-front" style="height:340px;margin-top:12px"></div>
      <h4 style="font:700 13px var(--sans);margin:16px 0 4px">Si falta, ¿de dónde sale? Costo de cubrir todo el faltante con cada fuente (${nomH.cierre})</h4>
      <div class="tabla-env"><table class="t"><thead><tr><th>Fuente</th><th>Tasa anual (USD)</th><th>Capacidad</th><th>Costo hasta el cierre</th><th style="text-align:left">De dónde sale la tasa</th></tr></thead><tbody>${(De.costo_por_fuente || []).map(f => `<tr><td>${esc(f.fuente)}</td><td>${fp(f.tasa, 2)}</td><td>${f.capacidad == null ? 'sin tope' : fm(f.capacidad)}</td><td>${fu(f.costo_cierre)}</td><td style="text-align:left;white-space:normal">${esc(f.nota)}</td></tr>`).join('')}</tbody></table></div>
      <h4 style="font:700 13px var(--sans);margin:16px 0 4px">Supuestos editables (lo que no sale de datos)</h4>
      <div class="fx-sup">${Object.entries(SUP).map(([k, v]) => `<label title="${esc(v.nota)}">${esc({ rechazo_cheques: 'Rechazo de cheques', tasa_descuento_cheques: 'Tasa de descuento de cheques', tasa_descubierto: 'Tasa del descubierto', rho_posible: 'Correlación cobros–pagos posibles' }[k] || k)} <input data-k="${k}" type="number" step="0.01" value="${v.valor}"></label>`).join('')}<button class="pv-btn sec" id="fx-sup-ok">Recalcular</button></div>
      <p style="font-size:11.5px;color:var(--gris)">${Object.values(SUP).map(v => esc(v.nota)).join(' · ')}</p>
      <p style="font-size:11.5px;color:var(--gris)">Calibración del abanico: σ de lo posible ${nf((R.sigma_posible || 0) * 100, 0)} % y de lo probable ${nf((R.sigma_probable || 0) * 100, 0)} % por mes, elegidos para reproducir el error medido del pronóstico de caja (walk-forward, 170 cortes): ${Object.entries(R.calibracion || {}).map(([h, c]) => `${h} días: medido ${fm(c.objetivo_sigma)}, simulado ${fm(c.simulado_sigma)}`).join(' · ')}. ${esc(De.eva)} Tasas de inversión: ${esc((De.parametros || {}).fuente_tasas || '')}.</p></div>`;
    const pintar = () => {
      const E = De.estrategias;
      $('#fx-estr').innerHTML = `<table class="t"><thead><tr><th>Estrategia</th><th>Monto</th><th>Liquidez</th><th>Rendimiento</th><th>Costo del faltante</th><th>Neto contra «a la vista»</th><th>Efecto en el resultado neto</th><th>P(bajo la mínima)</th><th>P(descubierto)</th><th>Días bajo la mínima</th></tr></thead><tbody>` +
        E.map(e => { const h = e.horizontes[hz] || {}; const rec = e.id === De.recomendada;
          return `<tr${rec ? ' style="background:#FBFAF7;font-weight:700"' : ''}><td style="white-space:normal;min-width:220px">${rec ? '★ ' : ''}${esc(e.estrategia)}${e.tasa != null ? `<br><span style="color:var(--gris);font-weight:400;font-size:11px">tasa esperada ${fp(e.tasa, 2)}${e.tasa_p5 != null ? ` · peor 5 % ${fp(e.tasa_p5, 0)}` : ''}</span>` : ''}</td><td>${fm(e.monto)}</td><td>${esc(e.liquidez)}</td><td>${fu(h.rendimiento)}</td><td>${fu(h.costo_faltante)}</td><td style="color:${h.neto_incremental < 0 ? C.rojo : C.verde}">${fu(h.neto_incremental)}</td><td>${fu(h.resultado_neto_incremental)}</td><td>${fp(h.p_bajo_minimo)}</td><td>${fp(h.p_descubierto)}</td><td>${nf(h.dias_bajo_minimo, 0)}</td></tr>`; }).join('') + '</tbody></table>';
      const G = window.G, c = G.montar('#fx-front'); if (!c) return;
      const pts = E.map(e => { const h = e.horizontes[hz] || {}; return { name: e.estrategia, value: [h.costo_faltante, h.rendimiento], rec: e.id === De.recomendada, p: h.p_descubierto }; });
      c.setOption({ textStyle: { fontFamily: 'Helvetica Neue,Arial,sans-serif', color: C.tinta }, grid: { left: 64, right: 20, top: 26, bottom: 48 },
        xAxis: { type: 'value', name: 'costo esperado del faltante (USD)', nameLocation: 'middle', nameGap: 30, nameTextStyle: { fontSize: 10.5, color: C.gris }, axisLabel: { fontSize: 10, formatter: v => nf(v / 1e3, 0) + ' mil' }, splitLine: { lineStyle: { color: '#EEE' } }, scale: true },
        yAxis: { type: 'value', name: 'rendimiento esperado (USD)', nameTextStyle: { fontSize: 10.5, color: C.gris }, axisLabel: { fontSize: 10, formatter: v => nf(v / 1e3, 1) + ' mil' }, splitLine: { lineStyle: { color: '#EEE' } }, scale: true },
        tooltip: { trigger: 'item', backgroundColor: '#fff', borderColor: C.tinta, borderWidth: 1, textStyle: { fontSize: 12, color: C.tinta }, formatter: p => `<b>${esc(p.name)}</b><br>Rendimiento ${fu(p.value[1])}<br>Costo del faltante ${fu(p.value[0])}<br>Neto ${fu(p.value[1] - p.value[0])}<br>P(descubierto) ${fp(p.data.p)}` },
        series: [{ type: 'scatter', data: pts.map(p => ({ name: p.name, value: p.value, p: p.p, symbolSize: p.rec ? 16 : 10, itemStyle: { color: p.rec ? C.rojo : C.azul } })),
          label: { show: true, fontSize: 9.5, color: '#3D3D3D', position: 'right', formatter: p => p.name.length > 34 ? p.name.slice(0, 32) + '…' : p.name }, labelLayout: { hideOverlap: true } }] });
      G.marco('#fx-front', { medida: 'liquidez contra rentabilidad', unidad: 'usd', periodo: nomH[hz], items: [{ n: 'Recomendada', c: C.rojo }, { n: 'Otras estrategias', c: C.azul }] });
    };
    $$('#fx-hz button').forEach(b => b.onclick = () => { $$('#fx-hz button').forEach(x => x.classList.toggle('act', x === b)); hz = b.dataset.v; pintar(); });
    $('#fx-sup-ok').onclick = () => { const q = {}; $$('.fx-sup input').forEach(i => { q[i.dataset.k] = i.value; }); recargar(q); };
    pintar();
  }

  /* ------------------------------------------------------------ endosos y cartera */
  function endosos(D, el) {
    estilos();
    const E = (D.riesgo || {}).endosos || {}, EH = (D.endosos_hist || {}).dias ? D.endosos_hist : null, CTd = D.cobranzas_totales || {};
    const mm = s => s ? s.slice(5, 7) + '/' + s.slice(2, 4) : '';
    const CT = (CTd.meses || []).length ? `<h4 style="font:700 13px var(--sans);margin:12px 0 4px">Cobranzas totales = por banco + endosadas (y lo que queda en cartera)</h4>
      <table class="t"><thead><tr><th>Mes</th><th>Cobrado total</th><th>Transferencias</th><th>Cheques recibidos</th><th>Cupones recibidos</th><th>Por banco</th><th>Endosado a proveedores</th><th>Variación de la cartera</th><th>Pagos a proveedores totales</th><th>de eso, endosos</th></tr></thead><tbody>` +
      CTd.meses.slice().reverse().map(x => { const c = x.cobranzas || {}, d = x.destino || {}, p = x.pagos_proveedores || {}; return `<tr><td>${mm(x.mes)}</td><td><b>${fm(c.total)}</b></td><td>${fm(c.transferencias_banco)}</td><td>${fm(c.cheques_recibidos)}</td><td>${fm(c.cupones_recibidos)}</td><td>${fm(d.por_banco)}</td><td>${fm(d.endosadas)}</td><td>${fm(d.en_cartera_variacion)}</td><td><b>${fm(p.total)}</b></td><td>${fm(p.endosos_cartera)}</td></tr>`; }).join('') +
      `</tbody></table><p style="font-size:11.5px;color:var(--gris)">Los cheques y cupones que se endosan no pasan por el banco: mirar sólo «por banco» hace leer la cobranza más chica de lo que fue. Oct-26: cobrado 8,45 M, por banco 3,01 M, endosado 6,01 M. El criterio anterior (CLI bruto en todas las cuentas: 6,80 M) dejaba afuera 1,88 M de transferencias que el reparto del mayor anota como «acreditación». Fuente: ${esc(CTd.fuente || '')}.</p>` : '';
    const sem = E.por_semana_deposito || [];
    el.innerHTML = `<div class="graf"><h3>Cheques de terceros: endosar, depositar o descontar</h3>
      <p class="sub">Un cheque endosado a un proveedor no pasa por el banco: deja de ser una entrada futura y cancela un pago. ${esc(E.lectura || '')}</p>
      <div class="kpis k4">
        <div class="kpi"><div class="kl">Cartera hoy</div><div class="kv">${fm(E.total_usd)}</div><div class="ks">${nf(E.cheques)} cheques y cupones</div></div>
        <div class="kpi"><div class="kl">Entran a cartera hasta el cierre</div><div class="kv">${fm(E.entran_usd)}</div><div class="ks">cheques y cupones de clientes (caja por causa)</div></div>
        <div class="kpi"><div class="kl">Se endosarían a proveedores</div><div class="kv">${fm(E.se_endosan_usd)}</div><div class="ks">no pasan por el banco · neto 0 en el saldo</div></div>
        <div class="kpi"><div class="kl">Se depositarían</div><div class="kv">${fm(E.se_depositan_usd)}</div><div class="ks">cuota de depósito: cheques ${fp((E.cuota_deposito || {}).cheque)} · cupones ${fp((E.cuota_deposito || {})['cupón'])}</div></div></div>
      ${EH ? `<p style="font-size:12.5px">En el gráfico principal, los endosos de los últimos 60 días van como barra violeta rayada que entra y sale (neto 0 en el banco); tocala para ver cada cheque con su librador y el proveedor que lo recibió.</p>` : `<p style="font-size:12px;color:var(--gris)">Endosos cheque por cheque no disponibles: ${esc((D.endosos_hist || {}).error || '')}</p>`}
      ${CT ? `<div class="tabla-env" style="margin-top:10px">${CT}</div>` : ''}
      <p style="font-size:11.5px;color:var(--gris)">Fuente: caja por causa (tesoreria/caja_causal), cartera al ${fecha(D.hoy)}. La decisión de descontar está evaluada arriba, en la decisión de liquidez.</p></div>`;
  }

  /* ------------------------------------------------------------ un gráfico por fuente (pequeños múltiplos, semanal) */
  function fuentes(D, el, ctx) {
    estilos();
    const MO = D.modelos || {}, H = D.historia, P = D.proyeccion, nH = H.dias.length;
    const F = MO.fuentes || {};
    const claves = Object.keys(F);
    if (MO.error || !claves.length) { el.innerHTML = `<div class="graf"><h3>Cada fuente, real y estimado hasta el cierre</h3><div class="aviso">${esc(MO.error || 'Sin modelos')}</div></div>`; return; }
    const semanas = dias => { const k = []; const idx = {}; dias.forEach((d, i) => { const t = new Date(d + 'T12:00:00'); const lun = new Date(t - ((t.getDay() + 6) % 7) * 864e5).toISOString().slice(0, 10); if (!(lun in idx)) { idx[lun] = k.length; k.push(lun); } }); return { k, idx }; };
    const todos = H.dias.slice(Math.max(0, nH - 26 * 7)).concat(P.dias);
    const S = semanas(todos);
    const agr = (dias, arr) => { const out = Array(S.k.length).fill(null); dias.forEach((d, i) => { const t = new Date(d + 'T12:00:00'); const lun = new Date(t - ((t.getDay() + 6) % 7) * 864e5).toISOString().slice(0, 10); const j = S.idx[lun]; if (j == null || arr[i] == null) return; out[j] = (out[j] || 0) + arr[i]; }); return out; };
    const sumaSubs = (src, subs, k, n) => { const out = Array(n).fill(0); subs.forEach(id => { const v = src[id]; if (!v) return; const a = k ? v[k] : v; for (let i = 0; i < n; i++) out[i] += a[i] || 0; }); return out; };
    let sel = 'todas';
    el.innerHTML = `<div class="graf"><h3>Cada fuente, real y estimado hasta el cierre</h3>
      <p class="sub">Por semana. Real en barra llena; lo firme de la caja por causa en barra con borde; lo estimado con contorno a rayas; la banda clara es el P10–P90 del modelo estadístico elegido por backtest para esa fuente, y la línea punteada su mediana. ${esc(MO.chronos && MO.chronos.disponible ? 'Chronos-2 corrió localmente.' : '')}</p>
      <div class="fb-ctrl"><span class="fb-l">Fuente</span><select id="fx-fuente" style="font:500 12.5px var(--sans);padding:4px 6px;border:1px solid var(--tinta)"><option value="todas">Todas (pequeños múltiplos)</option>${claves.map(k => `<option value="${k}">${esc(F[k].nombre)}</option>`).join('')}</select></div>
      <div id="fx-mult"></div>
      <p style="font-size:11.5px;color:var(--gris)">Fuente: real, mayor de bancos (directo_real3); firme y estimado, caja por causa; banda, pentagono/flujo_modelos.py (backtest walk-forward, generado ${esc((MO.generado || '').slice(0, 16).replace('T', ' '))}). La caja por causa y el modelo son dos estimaciones distintas: cuando se separan, mirar la de menor error en la nota de método.</p></div>`;
    const dibujar = () => {
      const ks = sel === 'todas' ? claves : [sel];
      $('#fx-mult').className = sel === 'todas' ? 'fx-mult' : '';
      $('#fx-mult').innerHTML = ks.map((k, j) => `<div class="fx-mini"><h4>${esc(F[k].nombre)}</h4><div class="s">modelo: ${esc(F[k].modelo)} · P50 al cierre ${fm(F[k].total_p50)} (P10 ${fm(F[k].total_p10)} · P90 ${fm(F[k].total_p90)})</div><div class="lz" id="fx-m-${j}" style="height:${sel === 'todas' ? 190 : 340}px"></div></div>`).join('');
      ks.forEach((k, j) => {
        const f = F[k], col = PAL[j % PAL.length];
        const real = agr(H.dias, sumaSubs(H.por_sub, f.subs, null, nH));
        const firme = agr(P.dias, sumaSubs(P.por_sub, f.subs, 'firme', P.dias.length));
        const estim = agr(P.dias, sumaSubs(P.por_sub, f.subs, 'estimado', P.dias.length));
        const p10 = agr(P.dias, f.p10), p50 = agr(P.dias, f.p50), p90 = agr(P.dias, f.p90);
        const c = window.G.montar('#fx-m-' + j); if (!c) return;
        const kv = S.k.map(dm);
        c.setOption({ textStyle: { fontFamily: 'Helvetica Neue,Arial,sans-serif', color: C.tinta }, grid: { left: 40, right: 10, top: 12, bottom: 22 },
          xAxis: { type: 'category', data: kv, axisLabel: { fontSize: 9, color: '#555' }, axisLine: { lineStyle: { color: '#BBB' } } },
          yAxis: { type: 'value', axisLabel: { fontSize: 9, formatter: v => nf(v / 1e6, 1) }, splitLine: { lineStyle: { color: '#EEE' } } },
          tooltip: { trigger: 'axis', backgroundColor: '#fff', borderColor: C.tinta, borderWidth: 1, textStyle: { fontSize: 11.5, color: C.tinta },
            formatter: ps => { const i = ps[0].dataIndex; return `<b>semana del ${fecha(S.k[i])}</b><br>` + [['Real', real[i]], ['Firme', firme[i]], ['Estimado', estim[i]], ['Modelo P10', p10[i]], ['Modelo P50', p50[i]], ['Modelo P90', p90[i]]].filter(x => x[1] != null && x[1] !== 0).map(x => `${x[0]}: ${fs(x[1])}`).join('<br>'); } },
          series: [
            { type: 'line', stack: 'b', stackStrategy: 'all', data: p10.map(v => v == null ? null : v), symbol: 'none', lineStyle: { width: 0 }, silent: true },
            { type: 'line', stack: 'b', stackStrategy: 'all', data: p90.map((v, i) => v == null || p10[i] == null ? null : v - p10[i]), symbol: 'none', lineStyle: { width: 0 }, areaStyle: { color: col, opacity: .13 }, silent: true },
            { name: 'Real', type: 'bar', stack: 'r', data: real, itemStyle: { color: col }, barMaxWidth: 10 },
            { name: 'Firme', type: 'bar', stack: 'r', data: firme, itemStyle: { color: col, opacity: .75 }, barMaxWidth: 10 },
            { name: 'Estimado', type: 'bar', stack: 'r', data: estim, itemStyle: { color: 'rgba(255,255,255,.9)', borderColor: col, borderType: 'dashed', borderWidth: 1 }, barMaxWidth: 10 },
            { name: 'Modelo P50', type: 'line', data: p50, symbol: 'none', lineStyle: { color: col, type: 'dotted', width: 1.6 } }] });
        window.G.marco('#fx-m-' + j, { medida: f.nombre, unidad: 'M', periodo: 'por semana, real y estimado' });
      });
    };
    $('#fx-fuente').onchange = () => { sel = $('#fx-fuente').value; dibujar(); };
    dibujar();
  }

  /* ------------------------------------------------------------ tabla diaria por categoría hasta el cierre */
  function tablaDiaria(D, el) {
    estilos();
    const H = D.historia, P = D.proyeccion, nH = H.dias.length;
    const desde = Math.max(0, nH - 31);
    const dH = H.dias.slice(desde), dP = P.dias;
    const PC = P.por_sub_cert || {};
    const val = (id, k, j) => { if (k === 'h') return (H.por_sub[id] || [])[desde + j] || 0; const z = PC[id]; return z ? (z.firme[j] || 0) + (z.probable[j] || 0) + (z.posible[j] || 0) : 0; };
    const certDe = (ids, j) => { let f = 0, p = 0, q = 0; ids.forEach(id => { const z = PC[id]; if (!z) return; f += Math.abs(z.firme[j] || 0); p += Math.abs(z.probable[j] || 0); q += Math.abs(z.posible[j] || 0); }); const t = f + p + q; if (!t) return ''; return f / t > .66 ? 'firme' : (f + p) / t > .66 ? 'probable' : 'posible'; };
    const celda = (v, pr, cert) => `<td class="${pr ? 'pr' : ''}" ${cert ? `title="${cert}"` : ''} style="${v < 0 ? 'color:#C8102E;' : ''}${cert === 'posible' ? 'font-style:italic;' : ''}">${Math.abs(v) < 500 ? '' : nf(v / 1e3, 0)}</td>`;
    let html = `<table class="t fx-tbl"><thead><tr><th>Categoría (miles de USD)</th>${dH.map(d => `<th>${dm(d)}</th>`).join('')}${dP.map(d => `<th class="pr">${dm(d)}</th>`).join('')}</tr>
      <tr><th style="font-weight:400;color:var(--gris)">tipo</th>${dH.map(() => '<th style="font-weight:400">real</th>').join('')}${dP.map(() => '<th class="pr" style="font-weight:400">proyectado</th>').join('')}</tr></thead><tbody>`;
    D.categorias.forEach(cg => {
      const ids = cg.subs.map(x => x.id);
      const filaH = dH.map((_, j) => ids.reduce((a, id) => a + val(id, 'h', j), 0)), filaP = dP.map((_, j) => ids.reduce((a, id) => a + val(id, 'p', j), 0));
      if (![...filaH, ...filaP].some(v => Math.abs(v) > 500)) return;
      html += `<tr style="font-weight:700"><td>${esc(cg.nombre)}</td>${filaH.map(v => celda(v, false)).join('')}${filaP.map((v, j) => celda(v, true, certDe(ids, j))).join('')}</tr>`;
      cg.subs.forEach(x => { const fh = dH.map((_, j) => val(x.id, 'h', j)), fp_ = dP.map((_, j) => val(x.id, 'p', j)); if (![...fh, ...fp_].some(v => Math.abs(v) > 500)) return;
        html += `<tr><td style="padding-left:16px;font-size:12px">${esc(x.nombre)}</td>${fh.map(v => celda(v, false)).join('')}${fp_.map((v, j) => celda(v, true, certDe([x.id], j))).join('')}</tr>`; });
    });
    const sal = dH.map((_, j) => H.saldo[desde + j]), sp = P.saldo_estimado;
    html += `<tr style="border-top:2px solid #121212;font-weight:700"><td>Saldo de cierre</td>${sal.map(v => celda(v, false)).join('')}${sp.map(v => celda(v, true)).join('')}</tr></tbody></table>`;
    el.innerHTML = `<div class="graf"><h3>Ingresos y egresos por categoría, día por día hasta el cierre</h3>
      <p class="sub">Real hasta ${fecha(H.dias[nH - 1])} (últimos 31 días) y proyectado hasta el ${fecha(D.hasta)} en fondo gris. Itálica: el día está dominado por lo posible; pasá el mouse para ver la certeza (firme, probable o posible).</p>
      <div class="tabla-env" style="max-height:560px">${html}</div></div>`;
  }

  /* ------------------------------------------------------------ nota de método: errores de los modelos */
  function modelos(D, el) {
    const MO = D.modelos || {};
    if (MO.error) { el.innerHTML = ''; return; }
    const E = MO.errores;
    let filas = [];
    if (Array.isArray(E)) filas = E;
    else if (E && typeof E === 'object') Object.entries(E).forEach(([cat, mods]) => Object.entries(mods || {}).forEach(([mod, hz]) => filas.push({ categoria: cat, modelo: mod, ...Object.fromEntries(Object.entries(hz || {}).map(([h, v]) => [h, v])) })));
    const hs = ['30', '90', '180'];
    const v = (x, h) => { const z = x[h] || x['h' + h] || {}; const mae = z.mae_usd != null ? z.mae_usd : z.mae; const rel = z.relativo != null ? z.relativo : z.rel; return mae == null ? '–' : `${nf(mae / 1e3, 0)} · ${nf(rel, 2)}`; };
    const nomCat = k => (MO.fuentes && MO.fuentes[k] && MO.fuentes[k].nombre) || k;
    el.innerHTML = `<details class="graf" style="padding-bottom:6px"><summary style="cursor:pointer;font:700 15px var(--sans)">Nota de método: qué modelo proyecta cada fuente y con qué error</summary>
      <p style="font-size:12.5px;line-height:1.55;max-width:1050px">${esc((MO.metodo || '').slice(0, 1400))}</p>
      <p style="font-size:12px;color:var(--gris)">Chronos: ${esc(MO.chronos ? (MO.chronos.disponible ? 'disponible · ' + (MO.chronos.version || '') : 'no disponible · ' + (MO.chronos.motivo || '')) : '–')} · orígenes del backtest: ${esc(Array.isArray(MO.origenes) ? MO.origenes.length + ' (' + MO.origenes[0] + ' a ' + MO.origenes[MO.origenes.length - 1] + ')' : (MO.origenes || ''))}. Error: MAE de la suma del período en miles de USD · error relativo (MAE ÷ promedio del valor absoluto real).</p>
      <div class="tabla-env"><table class="t"><thead><tr><th>Fuente</th><th>Modelo</th><th>30 días</th><th>90 días</th><th>180 días</th></tr></thead><tbody>${filas.map(x => `<tr${(MO.elegido || {})[x.categoria] === x.modelo ? ' style="font-weight:700"' : ''}><td>${esc(nomCat(x.categoria))}</td><td>${esc(x.modelo)}${(MO.elegido || {})[x.categoria] === x.modelo ? ' ★' : ''}</td>${hs.map(h => `<td>${v(x, h)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
  }

  /* ------------------------------------------------------------ plan para cubrir el faltante (pentagono/flujo_plan.py) */
  function plan(D, el, ctx, recargar) {
    estilos();
    const PL = D.plan || {};
    if (PL.error || !PL.con) { el.innerHTML = `<div class="graf"><h3>Plan para cubrir el faltante</h3><div class="aviso">${esc(PL.error || 'Sin plan')}</div></div>`; return; }
    let cual = 'con';
    const ME = PL.metas || {};
    const pintar = () => {
      const P = PL[cual], R = P.resumen, F = P.palancas.find(x => x.id === 'F'), Fd = F.detalle;
      const mm = s => s.slice(5, 7) + '/' + s.slice(2, 4);
      el.innerHTML = `<div class="graf"><h3>Plan para cubrir el faltante de la caja bancaria</h3>
        <p class="sub">Del saldo bancario estimado sin plan (escenario <b>${esc(D.escenario.nombre)}</b>) al saldo con cada palanca, contra la caja mínima de ${fm(P.parametros.caja_minima)}. Cada palanca con su responsable, su porcentaje de ejecución y su fuente; la línea comprometida sólo cubre lo que todavía falte.</p>
        <div class="fx-reco"><b>Regla:</b> ${esc(P.regla)} <b>Hoy:</b> ${esc(ME.regla_estado || '')}</div>
        <div class="fb-ctrl"><span class="fb-l">Ejecución</span><span class="seg" id="fx-pl-cual">${[['con', 'Palancas como están cargadas'], ['mitad', 'Palancas a la mitad']].map(([v, t]) => `<button data-v="${v}" class="${v === cual ? 'act' : ''}">${t}</button>`).join('')}</span></div>
        <div class="kpis k6">
          ${ctx.kpi('Mínimo sin plan', fm(R.min_sin_plan), fecha(R.dia_min_sin_plan) + ` · ${R.dias_bajo_minimo_sin_plan} días bajo la mínima`, R.min_sin_plan < 0 ? 'no' : 'ok')}
          ${ctx.kpi('Mínimo con plan, sin línea', fm(R.min_con_plan_sin_linea), fecha(R.dia_min_con_plan_sin_linea) + ` · ${R.dias_bajo_minimo_con_plan_sin_linea} días bajo la mínima`, R.min_con_plan_sin_linea < 0 ? 'no' : R.min_con_plan_sin_linea < P.parametros.caja_minima ? 'av' : 'ok')}
          ${ctx.kpi('Uso de la línea', fm(Fd.pico), Fd.pico > 1 ? `pico ${fecha(Fd.dia_pico)} · ${Fd.dias_uso} días · desde ${fecha(Fd.primer_dia)}` : 'no hace falta', Fd.pico > 1 ? 'av' : 'ok')}
          ${ctx.kpi('Saldo a junio con plan', fm(R.fin_con_plan), 'sin plan ' + fm(R.fin_sin_plan))}
          ${ctx.kpi('Costo del plan', fu(R.costo_total), `renovar ${fu(R.costo_por_palanca.B)} · línea ${fu(R.costo_por_palanca.F)} · cartera ${fu(R.costo_por_palanca.E)}; resultado neto ${fu(R.efecto_resultado_neto)}`)}
          ${ctx.kpi('Efecto en el EVA', fs(R.eva_ej27_por_capital), `EJ27 por el capital que liberan C y D; año pleno ${fs(R.eva_anual_pleno_por_capital)}`, 'ok')}</div>
        <div class="lienzo" id="fx-pl-g" style="height:360px;margin-top:10px"></div>
        <h4 style="font:700 13px var(--sans);margin:14px 0 4px">Puente mensual: saldo sin plan → aporte acumulado de cada palanca → saldo con plan (fin de mes, M USD)</h4>
        <div class="tabla-env"><table class="t"><thead><tr><th>Mes</th><th>Sin plan</th>${'ABCDE'.split('').map(k => `<th title="${esc(P.palancas.find(x => x.id === k).nombre)}">${k}</th>`).join('')}<th>Con plan sin línea</th><th>F · línea</th><th>Con plan</th><th>Caja mínima</th></tr></thead><tbody>` +
          P.puente.map(x => `<tr><td>${mm(x.mes)}</td><td style="color:${x.sin_plan < 0 ? '#C8102E' : 'inherit'}">${nf(x.sin_plan / 1e6, 2)}</td>${'ABCDE'.split('').map(k => `<td>${Math.abs(x[k]) < 500 ? '–' : '+' + nf(x[k] / 1e6, 2)}</td>`).join('')}<td style="color:${x.con_plan_sin_linea < 0 ? '#C8102E' : 'inherit'}">${nf(x.con_plan_sin_linea / 1e6, 2)}</td><td>${x.F > 1 ? nf(x.F / 1e6, 2) : '–'}</td><td><b>${nf(x.con_plan / 1e6, 2)}</b></td><td>${nf(x.caja_minima / 1e6, 2)}</td></tr>`).join('') + `</tbody></table></div>
        <h4 style="font:700 13px var(--sans);margin:14px 0 4px">Palancas: responsable, ejecución, aporte y costo</h4>
        <div class="tabla-env"><table class="t"><thead><tr><th>Palanca</th><th style="text-align:left">Responsable</th><th>Ejecución</th><th>Monto</th><th>Aporte a junio</th><th>Costo</th><th style="text-align:left">De dónde sale</th></tr></thead><tbody>` +
          P.palancas.map(p => `<tr><td style="white-space:normal;min-width:200px"><b>${p.id}</b> · ${esc(p.nombre)}</td><td style="text-align:left;white-space:normal">${esc(p.responsable)}</td>
            <td><input data-pl="${p.id}" data-k="pct" type="number" step="5" min="0" max="100" value="${nf((PL.parametros.palancas[p.id] || {}).pct * 100 || 0, 0).replace('.', '')}" style="width:58px;text-align:right" ${cual === 'mitad' ? 'disabled' : ''}> %</td>
            <td>${['C', 'D'].includes(p.id) ? `<input data-pl="${p.id}" data-k="monto" type="number" step="100000" value="${(PL.parametros.palancas[p.id] || {}).monto || ''}" style="width:96px;text-align:right" ${cual === 'mitad' ? 'disabled' : ''}>` : fm(p.id === 'A' ? p.detalle.monto : p.id === 'B' ? p.detalle.monto : p.id === 'E' ? p.detalle.capacidad : p.detalle.linea)}</td>
            <td>${p.id === 'F' ? 'pico ' + fm(p.aporte_total) : fs(p.aporte_total)}</td><td>${fu(p.costo)}</td><td style="text-align:left;white-space:normal;font-size:11.5px">${esc(p.nota)}${p.id === 'E' && p.detalle.lectura ? ' · ' + esc(p.detalle.lectura) : ''}${p.id === 'B' ? '<br>' + (p.detalle.vencimientos || []).map(v => `${fecha(v.fecha)} ${fm(v.usd)} (tasa ${nf(v.tasa * 100, 2)} %)`).join(' · ') : ''}</td></tr>`).join('') +
          `</tbody></table></div>
        <div class="fb-ctrl"><button class="pv-btn" id="fx-pl-ok" ${cual === 'mitad' ? 'disabled' : ''}>Guardar las palancas y recalcular</button><span id="fx-pl-msg" class="pv-msg"></span>${PL.parametros.guardado ? `<span style="font-size:11.5px;color:var(--gris)">Guardado por ${esc(PL.parametros.guardado.usuario)} el ${fecha(PL.parametros.guardado.modificado)}</span>` : ''}</div>
        <h4 style="font:700 13px var(--sans);margin:14px 0 4px">Metas mensuales e indicador real contra meta (se actualiza con la foto diaria de Tesorería y la serie del Pentágono)</h4>
        <div class="tabla-env"><table class="t"><thead><tr><th>Palanca</th><th style="text-align:left">Indicador</th><th>Real</th><th>Estado</th>${(ME.meses || []).map(m => `<th>${mm(m)}</th>`).join('')}</tr></thead><tbody>` +
          (ME.palancas || []).map(x => `<tr><td><b>${x.id}</b></td><td style="text-align:left;white-space:normal">${esc(x.indicador)}${x.nota ? `<br><span style="font-size:11px;color:var(--gris)">${esc(x.nota)}</span>` : ''}</td><td>${x.real == null ? '–' : nf(x.real, x.real < 20 ? 2 : 1)}${x.real_fecha ? `<br><span style="font-size:10.5px;color:var(--gris)">${esc(x.real_fecha)}</span>` : ''}</td><td style="color:${x.en_meta ? '#2B8A3E' : '#C8102E'};font-weight:700">${x.en_meta ? 'en meta' : 'fuera de meta'}</td>${(x.meta || []).map(v => `<td>${v == null ? '–' : nf(v, v < 20 ? 2 : 1)}</td>`).join('')}</tr>`).join('') + `</tbody></table></div>
        <p style="font-size:11.5px;color:var(--gris)">${esc(R.eva_nota)} Tasas: renovación a la tasa de cada préstamo; línea a la tasa efectiva de la cartera (${fp(P.parametros.kd, 2)}); WACC de las fuentes con costo ${fp(P.parametros.wacc_cc, 2)}. Fuente: pentagono/flujo_plan.py sobre el saldo bancario estimado del flujo.</p></div>`;
      const G = window.G, c = G.montar('#fx-pl-g');
      if (c) {
        const cats = P.puente.map(x => mm(x.mes)), colP = { A: '#1F4E79', B: '#0B7A75', C: '#2B8A3E', D: '#6F8E23', E: '#8C6D1F' };
        c.setOption({ textStyle: { fontFamily: 'Helvetica Neue,Arial,sans-serif', color: '#121212' }, grid: { left: 48, right: 90, top: 24, bottom: 28 },
          tooltip: { trigger: 'axis', backgroundColor: '#fff', borderColor: '#121212', borderWidth: 1, textStyle: { fontSize: 12, color: '#121212' } },
          xAxis: { type: 'category', data: cats, axisLabel: { fontSize: 11 } }, yAxis: { type: 'value', axisLabel: { fontSize: 10.5, formatter: v => nf(v, 1) }, splitLine: { lineStyle: { color: '#EEE' } } },
          series: 'ABCDE'.split('').map(k => ({ name: k + ' · ' + P.palancas.find(x => x.id === k).nombre, type: 'bar', stack: 'pal', data: P.puente.map(x => M(x[k] - (P.puente[P.puente.indexOf(x)] ? 0 : 0))), itemStyle: { color: colP[k], opacity: .85 }, barMaxWidth: 26 }))
            .concat([{ name: 'F · línea', type: 'bar', stack: 'pal', data: P.puente.map(x => M(x.F)), itemStyle: { color: 'rgba(200,16,46,.15)', borderColor: '#C8102E', borderType: 'dashed', borderWidth: 1 }, barMaxWidth: 26 },
              { name: 'Sin plan', type: 'line', data: P.puente.map(x => M(x.sin_plan)), lineStyle: { color: '#8C8C8C', width: 2 }, itemStyle: { color: '#8C8C8C' }, endLabel: { show: true, formatter: p => 'sin plan ' + nf(p.value, 1), fontSize: 10.5, color: '#8C8C8C' } },
              { name: 'Con plan', type: 'line', data: P.puente.map(x => M(x.con_plan)), lineStyle: { color: '#2B8A3E', width: 2.4 }, itemStyle: { color: '#2B8A3E' }, endLabel: { show: true, formatter: p => 'con plan ' + nf(p.value, 1), fontSize: 10.5, color: '#2B8A3E' } },
              { name: 'Caja mínima', type: 'line', data: P.puente.map(x => M(x.caja_minima)), symbol: 'none', lineStyle: { color: '#C8102E', type: 'dashed', width: 1 } }]) });
        G.marco('#fx-pl-g', { medida: 'plan para cubrir el faltante', unidad: 'M', periodo: 'fin de cada mes, EJ27', items: 'ABCDE'.split('').map(k => ({ n: k, c: colP[k] })).concat([{ n: 'F · línea', c: '#C8102E' }, { n: 'Sin plan', c: '#8C8C8C' }, { n: 'Con plan', c: '#2B8A3E' }]) });
      }
      $$('#fx-pl-cual button').forEach(b => b.onclick = () => { cual = b.dataset.v; pintar(); });
      const ok = $('#fx-pl-ok');
      if (ok) ok.onclick = async () => {
        const pal = {};
        $$('[data-pl]', el).forEach(i => { const k = i.dataset.pl; pal[k] = pal[k] || {}; const v = parseFloat(String(i.value).replace(',', '.')); if (isFinite(v)) pal[k][i.dataset.k] = i.dataset.k === 'pct' ? v / 100 : v; });
        $('#fx-pl-msg').textContent = 'Guardando…';
        try {
          const r = await fetch('/api/pentagono/vivo/flujo/plan', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ palancas: pal }) });
          const j = await r.json(); if (!r.ok || j.ok === false) throw new Error(j.error || r.status);
          $('#fx-pl-msg').textContent = 'Guardado. Recalculando…'; recargar();
        } catch (e) { $('#fx-pl-msg').textContent = 'No se pudo guardar: ' + e.message; }
      };
    };
    pintar();
  }

  window.FLUJO_EXT = { decision, endosos, fuentes, tablaDiaria, modelos, plan };
})();
