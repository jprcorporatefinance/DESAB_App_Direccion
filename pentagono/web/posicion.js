/* Tablero de la Dirección · Posición financiera óptima.
   ¿En qué conviene tener la liquidez hasta una fecha (por defecto 90 días), medido en dólares? La parte determinística (liquidez real
   de Clarion, pesos que pide la caja diaria, colchón por el error de la proyección, tasas, futuro, REM, costos) y la estocástica
   (devaluación entrenada con la historia 2014→hoy, riesgo de salto político, 20.000 escenarios), la mezcla óptima contra la actual,
   las alternativas operativas, la historia de los pesos de DESAB y el backtest de la regla.
   Datos: /api/tesoreria/posicion-optima (tesoreria/posicion_optima.py, posicion_historia.py). Registro: window.RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const VERDE = '#2B8A3E', ROJO = '#C8102E', AZUL = '#1F4E79', AZUL2 = '#7FA7CF', GRIS = '#8C8C8C', TINTA = '#121212';
  const NOM = { dolares_en_cuenta: 'Dólares en cuenta', dolares_invertidos: 'Dólares invertidos (T-bills / ON cortas)', pesos_en_cuenta: 'Pesos en cuenta',
    pesos_fci_dinero: 'Pesos en FCI de dinero', pesos_plazo_fijo: 'Pesos a plazo fijo / caución', dolar_sintetico: 'Dólar sintético (pesos a plazo + futuro A3)' };
  const COL = { dolares_en_cuenta: AZUL, dolares_invertidos: '#0B3A66', pesos_en_cuenta: '#E0A100', pesos_fci_dinero: '#B07D00', pesos_plazo_fijo: '#8A5A00', dolar_sintetico: '#6B8E23' };
  const FUENTE = { modelo: 'Modelo entrenado (2014→hoy)', paridad_tasas: 'Paridad de tasas (TAMAR vs Fed)', paridad_inflacion: 'Paridad de inflaciones',
    momento: 'Momento (último año)', futuro_A3: 'Dólar futuro A3', REM: 'REM (consultoras)' };
  const leerLS = k => { try { return localStorage.getItem('po-' + k); } catch (e) { return null; } };
  const guardar = (k, v) => { try { localStorage.setItem('po-' + k, v); } catch (e) { } };
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const fx = { p: (v, d = 1) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %', u: v => v == null || !isFinite(v) ? '–' : 'USD ' + nf(v),
    mu: v => v == null || !isFinite(v) ? '–' : 'USD ' + nf(v / 1e6, 2) + ' M', tc: v => v == null ? '–' : '$ ' + nf(v, 1),
    s: v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + 'USD ' + nf(Math.abs(v)) };

  function estilos() {
    if ($('#po-estilos')) return;
    const s = document.createElement('style'); s.id = 'po-estilos';
    s.textContent = `
.po-ctrl{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;font-size:12.5px;margin:10px 0 4px}
.po-ctrl .l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600}
.po-ctrl input[type=date]{font:500 13px var(--sans);padding:4px 6px;border:1px solid var(--tinta)}
.po-ctrl button{font:600 12px var(--sans);padding:6px 12px;border:1px solid var(--tinta);background:var(--tinta);color:#fff;cursor:pointer}
.po-ctrl button.sec{background:#fff;color:var(--tinta)}
.po-kpis{display:grid;grid-template-columns:repeat(5,1fr);border-top:2px solid var(--tinta);margin:14px 0 6px}
.po-kpi{padding:10px 14px 12px;border-right:1px solid var(--grilla)}.po-kpi:last-child{border-right:0}
.po-kpi .n{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.po-kpi .v{font:700 26px/1.1 var(--serif);margin:4px 0}
.po-kpi .d{font-size:12px;color:var(--tinta2);line-height:1.4}
@media(max-width:1000px){.po-kpis{grid-template-columns:1fr 1fr}.po-kpi{border-bottom:1px solid var(--grilla)}}
.po-veredicto{border-left:4px solid var(--roja,#E3120B);padding:12px 18px;margin:16px 0;background:#FBFAF7;font-size:15px;line-height:1.6;max-width:1050px}
.po-veredicto b{color:var(--tinta)}
.po-mix{margin:8px 0 4px}
.po-mix .fila{display:grid;grid-template-columns:150px 1fr 230px;gap:12px;align-items:center;margin:8px 0;font-size:12.5px}
.po-mix .barra{display:flex;height:30px;border:1px solid var(--tinta)}
.po-mix .barra i{display:flex;align-items:center;justify-content:center;color:#fff;font:600 11px var(--sans);font-style:normal;overflow:hidden;white-space:nowrap}
.po-ley{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:11.5px;color:var(--tinta2);margin-top:6px}
.po-ley span::before{content:'';display:inline-block;width:10px;height:10px;margin-right:5px;vertical-align:-1px;background:var(--c)}
.po-t{border-collapse:collapse;font-size:12.5px;width:100%}
.po-t th{font:600 11px var(--sans);text-align:right;padding:6px 8px;border-bottom:1px solid var(--tinta);white-space:nowrap}
.po-t th:first-child,.po-t td:first-child{text-align:left}
.po-t td{padding:6px 8px;text-align:right;border-bottom:1px solid #EFEFEF;font-variant-numeric:tabular-nums}
.po-t tr.on td{background:#F2F6FB;font-weight:600}
.po-t td.neg{color:${ROJO}}.po-t td.pos{color:${VERDE}}
.po-t td.txt{text-align:left;color:var(--tinta2);font-size:12px;max-width:420px}
.po-2{display:grid;grid-template-columns:1fr 1fr;gap:22px}
@media(max-width:1000px){.po-2{grid-template-columns:1fr}}
.po-caja{border-top:2px solid var(--tinta);padding-top:6px}
.po-caja h3{font:700 18px/1.25 var(--serif);margin:4px 0 4px}
.po-caja .baj{font-style:italic;color:var(--tinta2);font-size:13px;margin:0 0 8px;line-height:1.45}
.po-graf{height:300px}
.po-graf.alto{height:380px}
.po-cuenta{font:500 12.5px/1.6 var(--sans);background:#F7F7F5;border:1px solid #E6E6E6;padding:10px 14px;margin:8px 0;white-space:normal}
details.po-met{margin:18px 0;font-size:12.5px}details.po-met summary{cursor:pointer;font-weight:700}
details.po-met pre{white-space:pre-wrap;font-size:11.5px;background:#FAFAFA;border:1px solid #EEE;padding:10px}
`;
    document.head.appendChild(s);
  }

  function hoyMas(d) { const x = new Date(); x.setDate(x.getDate() + d); return x.toISOString().slice(0, 10); }

  async function vista(app, ctx) {
    estilos();
    const { api, encab, esc } = ctx, G = window.G;
    let hasta = leerLS('hasta'); if (!hasta || hasta <= hoyMas(6)) hasta = '';
    app.innerHTML = `${encab('Qué prevemos · Caja', 'Posición financiera óptima', 'Con la liquidez real de hoy y lo que viene en la caja diaria, ¿en qué conviene tener la plata hasta la fecha que elijas, medido en dólares, que es la moneda del negocio? Una parte es cierta (saldos, pesos que hay que pagar, tasas, futuro, costos) y otra se estima (la devaluación, con un modelo entrenado en la historia y el riesgo de salto). Se recalcula todos los días a 90 días.')}
      <div class="po-ctrl"><span class="l">Hasta</span><input type="date" id="po-hasta" value="${hasta || hoyMas(90)}" min="${hoyMas(7)}" max="${hoyMas(365)}">
        <button id="po-calc">Calcular</button><button class="sec" id="po-90">Referencia 90 días</button><span class="nota" id="po-est"></span></div>
      <div id="po-cuerpo"><div class="cargando">Calculando la posición óptima (20.000 escenarios)…</div></div>`;
    const cargar = async h => {
      $('#po-cuerpo').innerHTML = '<div class="cargando">Calculando la posición óptima (20.000 escenarios)…</div>';
      let O, H, B;
      try {
        [O, H, B] = await Promise.all([api('/api/tesoreria/posicion-optima' + (h ? '?hasta=' + h : '')),
          api('/api/tesoreria/posicion-optima?parte=historia').catch(() => null), api('/api/tesoreria/posicion-optima?parte=backtest').catch(() => null)]);
        if (O && O.ok === false) throw new Error(O.error);
      } catch (e) { $('#po-cuerpo').innerHTML = `<p class="nota">No se pudo calcular: ${esc(e.message || e)}</p>`; return; }
      pintar(O, H, B, ctx);
    };
    $('#po-calc').onclick = () => { hasta = $('#po-hasta').value; guardar('hasta', hasta); cargar(hasta); };
    $('#po-90').onclick = () => { hasta = ''; guardar('hasta', ''); $('#po-hasta').value = hoyMas(90); cargar(''); };
    cargar(hasta);
  }

  function pintar(O, H, B, ctx) {
    const { esc } = ctx, G = window.G;
    const D = O.devaluacion, AH = D.al_horizonte, OP = O.optimizacion, R = O.reparto, L = O.liquidez_hoy, N = O.necesidades, MK = O.mercado;
    const opt = OP.optimo, act = OP.actual;
    const mueve = OP.recomendacion === 'moverse';
    const topOpt = Object.entries(opt.mezcla).sort((a, b) => b[1] - a[1]);
    const pesosHoy = (L.pesos_usd || 0) + (L.pesos_invertidos_usd || 0);
    const usdHoy = L.dolares_usd || 0;
    $('#po-est').textContent = `Calculado ${O.generado.replace('T', ' ')} · ${O.dias} días (${O.hoy} → ${O.hasta})`;

    const kpi = (n, v, d, color) => `<div class="po-kpi"><div class="n">${n}</div><div class="v" style="${color ? 'color:' + color : ''}">${v}</div><div class="d">${d}</div></div>`;
    const ver = `<div class="po-veredicto"><b>${mueve ? 'Moverse' : 'Quedarse'}:</b> de los ${fx.u(R.a_optimizar_usd)} que no hacen falta en pesos en los próximos 15 días, lo óptimo a ${O.dias} días es
      ${topOpt.map(([k, w]) => `<b>${nf(w * 100)} % en ${esc(NOM[k] || k)}</b> (${fx.u(w * R.a_optimizar_usd)})`).join(', ')}.
      Hoy están ${Object.entries(act.mezcla).map(([k, w]) => `${nf(w * 100)} % en ${esc((NOM[k] || k).toLowerCase())}`).join(' y ')}.
      Moverse cuesta ${fx.u(opt.costo_usd)} (spread de cambio e impuesto a los débitos y créditos) y mejora el resultado esperado en <b>${fx.s(OP.mejora_esperada_usd)}</b>;
      en el peor 5 % de los escenarios (devaluación brusca) evita perder <b>${fx.u(OP.mejora_en_el_peor_5pct_usd)}</b>.
      Se reservan en pesos ${fx.u(R.reservado_pesos_pico_15d_usd)} (el pico de 15 días: la quincena más cargada de sueldos, cargas, impuestos y gastos del horizonte, sobre toda la liquidez; el flujo de bancos muestra los próximos 15 días desde hoy, sólo bancos) y ${fx.u(R.colchon_liquido_por_error_de_proyeccion_usd)} tienen que quedar líquidos por el error de la proyección de caja.</div>`;

    // -------------------------------------------------------------- mezcla actual vs óptima
    const barra = (mez, monto) => `<div class="barra">${Object.entries(mez).filter(([, w]) => w > 0.004).map(([k, w]) =>
      `<i style="width:${w * 100}%;background:${COL[k] || GRIS}" title="${esc(NOM[k] || k)}: ${nf(w * 100)} % · ${fx.u(w * monto)}">${w > 0.12 ? nf(w * 100) + ' %' : ''}</i>`).join('')}</div>`;
    const claves = [...new Set([...Object.keys(act.mezcla), ...Object.keys(opt.mezcla)])];
    const mix = `<div class="po-mix">
      <div class="fila"><b>Hoy</b>${barra(act.mezcla, R.a_optimizar_usd)}<span>esperado ${fx.s(act.esperado_usd)} · peor 5 % ${fx.s(act.cvar5_usd)}</span></div>
      <div class="fila"><b>Óptimo (λ ${nf(OP.lambda, 0)})</b>${barra(opt.mezcla, R.a_optimizar_usd)}<span>esperado ${fx.s(opt.esperado_usd)} · peor 5 % ${fx.s(opt.cvar5_usd)}</span></div>
      <div class="po-ley">${claves.map(k => `<span style="--c:${COL[k] || GRIS}">${esc(NOM[k] || k)}</span>`).join('')}</div></div>`;
    const sens = O.sensibilidad_aversion_al_riesgo || {};
    const sensT = `<table class="po-t"><thead><tr><th>Aversión al riesgo (λ)</th><th>Mezcla óptima</th></tr></thead><tbody>${Object.entries(sens).map(([k, m]) =>
      `<tr class="${Number(k.split('_')[1]) === OP.lambda ? 'on' : ''}"><td>${k.split('_')[1]}${k.split('_')[1] === '0.0' ? ' (sólo el promedio)' : ''}</td><td class="txt">${Object.entries(m).map(([i, w]) => `${nf(w * 100)} % ${esc(NOM[i] || i)}`).join(' · ')}</td></tr>`).join('')}</tbody></table>`;

    // -------------------------------------------------------------- alternativas financieras
    const alt = O.alternativas_financieras;
    const altT = `<table class="po-t"><thead><tr><th>Instrumento</th><th>Moneda</th><th>Liquidez</th><th>Esperado</th><th>Mediana</th><th>Peor 5 % (p5)</th><th>CVaR 5 %</th><th>Prob. de perder</th><th>Sobre ${fx.mu(R.a_optimizar_usd)}</th></tr></thead><tbody>${alt.map(a =>
      `<tr class="${opt.mezcla[a.instrumento] ? 'on' : ''}"><td>${esc(NOM[a.instrumento] || a.instrumento)}</td><td>${a.moneda}</td><td>${esc(a.liquidez)}</td><td class="${a.esperado < 0 ? 'neg' : 'pos'}">${fx.p(a.esperado, 2)}</td><td>${fx.p(a.p50, 2)}</td><td class="${a.p5 < 0 ? 'neg' : ''}">${fx.p(a.p5, 1)}</td><td class="${a.cvar5 < 0 ? 'neg' : ''}">${fx.p(a.cvar5, 1)}</td><td>${fx.p(a.prob_perder_vs_cero, 0)}</td><td>${fx.s(a.esperado * R.a_optimizar_usd)}</td></tr>`).join('')}</tbody></table>
      <p class="nota">Resultado en dólares al ${O.hasta}, antes de los costos de entrar y salir. Pesos: tasa del instrumento contra la devaluación de cada escenario. Dólar sintético: pesos a plazo fijo más compra de dólar futuro; el resultado en dólares queda fijo. TAMAR ${fx.p(MK.tamar)}; FCI de dinero ≈ TAMAR − ${fx.p(O.costos.fci_pesos_spread)}.</p>`;

    // -------------------------------------------------------------- devaluación
    const FU = Object.entries(D.fuentes_a_3_meses);
    const ah = AH;
    const devTxt = `<div class="po-cuenta">Devaluación a 3 meses = Σ fuente × peso = ${FU.map(([k, v]) => `${fx.p(v.dev)} × ${nf(v.peso, 3)}`).join(' + ')} = <b>${fx.p(D.media_3m_combinada, 2)}</b>.
      Los pesos son la inversa del error cuadrático de cada fuente en ${D.precision_walk_forward_3m.meses} meses de prueba sin mirar el futuro (RMSE: modelo ${fx.p(D.precision_walk_forward_3m.rmse.modelo)}, paridad de tasas ${fx.p(D.precision_walk_forward_3m.rmse.uip)}, paridad de inflaciones ${fx.p(D.precision_walk_forward_3m.rmse.ppp)}, momento ${fx.p(D.precision_walk_forward_3m.rmse.momento)}; combinado ${fx.p(D.precision_walk_forward_3m.rmse_combinado)}). El futuro A3 y el REM, sin historia larga para medirlos, entran con el peso de la paridad de tasas.<br>
      Al ${O.hasta}: esperada ${fx.p(ah.esperada)} (dólar ${fx.tc(ah.tc_esperado)}), mediana ${fx.p(ah.mediana)} (${fx.tc(ah.tc_mediana)}), entre ${fx.p(ah.p5)} y ${fx.p(ah.p95)} en el 90 % de los escenarios (${fx.tc(ah.tc_p5)} a ${fx.tc(ah.tc_p95)}).
      Probabilidad de un salto de más de ${fx.p(D.umbral_salto, 0)} en 3 meses: <b>${fx.p(D.prob_salto_3m, 0)}</b> hoy contra ${fx.p(D.prob_salto_historica_3m, 0)} en la historia${ah.prob_supera_banda != null ? `; probabilidad de terminar arriba de la banda (${fx.tc(MK.banda_superior)}): ${fx.p(ah.prob_supera_banda, 0)}` : ''}.</div>`;
    const V = O.variables_hoy || {}, CO = D.coeficientes_modelo || {};
    const VN = { brecha: ['Brecha (libre ÷ oficial − 1)', 'p'], embi_k: ['Riesgo país (miles de pb)', 'n'], d_embi3_k: ['Cambio del riesgo país en 3 meses (miles de pb)', 'n'],
      tasa_real: ['Tasa real (BADLAR − inflación 12 m)', 'p'], inflacion: ['Inflación mensual', 'p'], desalineo_tcr: ['Desalineo del tipo de cambio real (log, vs 5 años)', 'n'],
      emae_yoy: ['Actividad (EMAE, interanual)', 'p'], eleccion_6m: ['Elección nacional en 6 meses o menos', 'n'], dev_pasada3: ['Devaluación de los últimos 3 meses', 'p'] };
    const varT = `<table class="po-t"><thead><tr><th>Variable del modelo</th><th>Hoy</th><th>Efecto en la devaluación a 3 m por unidad</th><th>Aporte hoy</th></tr></thead><tbody>${Object.entries(VN).map(([k, [n, u]]) =>
      `<tr><td>${n}</td><td>${u === 'p' ? fx.p(V[k], 1) : nf(V[k], 3)}</td><td>${nf(CO[k], 3)}</td><td class="${(CO[k] || 0) * (V[k] || 0) > 0 ? 'neg' : 'pos'}">${fx.p((CO[k] || 0) * (V[k] || 0), 1)}</td></tr>`).join('')}</tbody></table>
      <p class="nota">Signo: positivo = empuja a más devaluación. El aporte es coeficiente × valor de hoy, sin la constante. Con datos diarios de hoy: dólar ${fx.tc(O.datos_diarios.tc)}, libre ${fx.tc(O.datos_diarios.blue)}, riesgo país ${nf(O.datos_diarios.embi)} pb.</p>`;

    // -------------------------------------------------------------- necesidades y caja
    const det = N.detalle_usd || {};
    const NOMN = { sueldos: 'Sueldos', cargas: 'Cargas sociales', imp_iva: 'IVA', imp_ganancias: 'Ganancias', imp_iibb_cm: 'IIBB Convenio', imp_iibb_agente: 'IIBB como agente',
      imp_otros: 'Otros impuestos', gastos: 'Gastos', fin_intereses: 'Intereses bancarios' };
    const necT = `<table class="po-t"><thead><tr><th>Pesos que hay que pagar hasta el ${O.hasta}</th><th>USD</th></tr></thead><tbody>${Object.entries(det).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]).map(([k, v]) =>
      `<tr><td>${NOMN[k] || k}</td><td>${fx.u(v)}</td></tr>`).join('')}<tr class="on"><td>Total</td><td>${fx.u(N.pesos_necesarios_usd)}</td></tr></tbody></table>
      <p class="nota">De la caja diaria proyectada (Caja multiescala). Cobros y proveedores van atados al dólar del día: no son exposición en pesos. Pico de 15 días: ${fx.u(N.pico_15_dias_usd)}. Error de la proyección usado: ${fx.u(N.error_30d_usado)} a 30 días → colchón ${fx.u(N.colchon_error_proyeccion_usd)} al horizonte.</p>`;
    const liqT = `<table class="po-t"><thead><tr><th>Liquidez real al ${L.fecha} (Clarion)</th><th>USD</th></tr></thead><tbody>
      <tr><td>Pesos (caja, bancos, comitentes, fondos a rendir)</td><td>${fx.u(L.pesos_usd)}</td></tr><tr><td>Pesos invertidos (FCI, bonos, plazos fijos)</td><td>${fx.u(L.pesos_invertidos_usd)}</td></tr>
      <tr><td>Dólares (bancos, cajas de seguridad, comitentes)</td><td>${fx.u(L.dolares_usd)}</td></tr><tr class="on"><td>Total líquido</td><td>${fx.u(R.total_liquido_usd)}</td></tr>
      <tr><td>Cheques de terceros (aparte: son cobranza)</td><td>${fx.u(L.cheques_usd)}</td></tr></tbody></table>
      <p class="nota">Pesos al dólar ${fx.tc(L.tc)}. Hoy en pesos: ${fx.p(pesosHoy / (pesosHoy + usdHoy), 0)} de la liquidez.</p>`;

    // -------------------------------------------------------------- operativas
    const opT = `<table class="po-t"><thead><tr><th>Alternativa</th><th>Rendimiento en USD al horizonte</th><th>Riesgo</th><th>Liquidez</th><th>Cuándo conviene</th></tr></thead><tbody>${O.alternativas_operativas.map(a =>
      `<tr><td>${esc(a.alternativa)}</td><td>${typeof a.rendimiento_usd === 'number' ? fx.p(a.rendimiento_usd, 2) : esc(a.rendimiento_usd)}</td><td class="txt">${esc(a.riesgo)}</td><td>${esc(a.liquidez)}</td><td class="txt">${esc(a.nota)}</td></tr>`).join('')}</tbody></table>`;

    // -------------------------------------------------------------- historia y backtest
    let hist = '<p class="nota">Sin historia.</p>';
    if (H && H.por_ejercicio) {
      const P = H.por_ejercicio, T = H.total_desde_EJ15 || {}, CM = H.carry_mercado || {};
      hist = `<div class="po-cuenta">Desde EJ15, los <b>pesos sin invertir</b> (caja y bancos) le costaron a DESAB <b>${fx.s(T.resultado_pesos_ociosos_usd)}</b> de devaluación; los pesos invertidos (FCI, plazos fijos) dejaron ${fx.s(T.resultado_pesos_invertidos_usd)}. Total contra haber tenido dólares: <b>${fx.s(T.resultado_total_vs_dolares_usd)}</b>.
        En el mercado, un peso a tasa rindió en dólares a favor en ${CM.meses_a_favor_de_pesos} de ${CM.meses} meses (mediana ${fx.p(CM.mediana_mensual, 1)} por mes), pero el promedio es ${fx.p(CM.promedio_mensual, 2)} por los saltos: el peor mes, ${CM.peor_mes && CM.peor_mes.mes}, ${fx.p(CM.peor_mes && CM.peor_mes.carry, 0)}. Es la forma típica del carry: muchas ganancias chicas y pocas pérdidas grandes.</div>
        <div class="po-2"><div><div id="po-g-hist" class="po-graf"></div></div><div><div id="po-g-carry" class="po-graf"></div></div></div>
        <table class="po-t"><thead><tr><th>Ejercicio</th><th>Pesos sin invertir (prom.)</th><th>Pesos invertidos (prom.)</th><th>Dólares (prom.)</th><th>Devaluación</th><th>Tasa FCI</th><th>Carry en USD</th><th>Resultado pesos sin invertir</th><th>Resultado pesos invertidos</th></tr></thead><tbody>${P.map(p =>
          `<tr><td>${p.ejercicio}</td><td>${fx.u(p.pesos_ociosos_promedio_usd)}</td><td>${fx.u(p.pesos_invertidos_promedio_usd)}</td><td>${fx.u(p.dolares_promedio_usd)}</td><td>${fx.p(p.devaluacion_oficial, 0)}</td><td>${fx.p(p.tasa_fci_acumulada, 0)}</td><td class="${p.carry_usd_de_un_peso_a_tasa < 0 ? 'neg' : 'pos'}">${fx.p(p.carry_usd_de_un_peso_a_tasa, 1)}</td><td class="neg">${fx.s(p.resultado_pesos_ociosos_usd)}</td><td class="${p.resultado_pesos_invertidos_usd < 0 ? 'neg' : 'pos'}">${fx.s(p.resultado_pesos_invertidos_usd)}</td></tr>`).join('')}</tbody></table>
        <p class="nota">Saldos de fin de mes de Clarion. Tasa del FCI = BADLAR − 2 pp (DESAB no registra por separado el rendimiento de sus fondos). EJ27 parcial.</p>`;
    }
    let bt = '';
    if (B && B.resultados) {
      const Rr = B.resultados;
      bt = `<table class="po-t"><thead><tr><th>Estrategia (${B.desde} a ${B.hasta}, ${B.meses} meses)</th><th>1 USD termina en</th><th>Meses en pesos</th></tr></thead><tbody>
        ${['lambda_0', 'lambda_1', 'lambda_3', 'lambda_6'].filter(k => Rr[k]).map(k => `<tr class="${k === 'lambda_' + OP.lambda ? 'on' : ''}"><td>Regla del modelo con λ = ${k.split('_')[1]}${k === 'lambda_0' ? ' (sólo el promedio)' : ''}</td><td>${nf(Rr[k].un_dolar_termina_en, 3)}</td><td>${Rr[k].meses_en_pesos}</td></tr>`).join('')}
        <tr><td>Siempre dólares invertidos</td><td>${nf(Rr.siempre_dolares_invertidos, 3)}</td><td>0</td></tr><tr><td>Siempre pesos en FCI</td><td>${nf(Rr.siempre_pesos_fci, 3)}</td><td>${B.meses}</td></tr></tbody></table>
        <p class="nota">${esc(B.nota || '')} Cada mes se decide sólo con los datos y los errores conocidos hasta ese momento.</p>`;
    }

    // -------------------------------------------------------------- posición cambiaria del balance
    let camb = '<p class="nota">No se pudo medir la posición cambiaria del balance.</p>';
    const CB = O.cobertura_balance;
    if (CB && !CB.error) {
      const CL = { USD: 'En dólares', ATADO: 'Atado al dólar', PESOS: 'Fijo en pesos' };
      const filasR = CB.por_rubro.map(r => `<tr><td>${CL[r.clase] || r.clase}</td><td>${r.lado}</td><td class="txt">${esc(r.rubro)}</td><td class="${r.usd < 0 ? 'neg' : ''}">${fx.u(r.usd)}</td></tr>`).join('');
      const cub = CB.cubrir_con_futuro.map(c => `<tr class="${c.cubierto === 1 ? 'on' : ''}"><td>${nf(c.cubierto * 100)} %</td><td>${fx.u(c.monto_cubierto_usd)}</td><td class="neg">${fx.s(c.esperado_usd)}</td><td class="neg">${fx.s(c.peor_5pct_usd)}</td><td>${fx.u(c.costo_comision_usd)}</td><td>${fx.u(c.garantia_inmovilizada_usd)}</td></tr>`).join('');
      const rem = (CB.remedicion_por_pieza_M_usd || []);
      const piezas = rem.length ? Object.keys(rem[0]).filter(k => k !== 'ejercicio') : [];
      const remT = rem.length ? `<table class="po-t"><thead><tr><th>Remedición contable (M USD)</th>${rem.map(z => `<th>${z.ejercicio}</th>`).join('')}</tr></thead><tbody>${piezas.map(p =>
        `<tr><td>${esc(p)}</td>${rem.map(z => `<td class="${(z[p] || 0) < 0 ? 'neg' : 'pos'}">${z[p] == null ? '–' : nf(z[p], 2)}</td>`).join('')}</tr>`).join('')}</tbody></table>
        <p class="nota">Es el espejo contable: las compras y los préstamos en dólares pierden cuando el dólar sube; las ventas en dólares y la mercadería ganan. EJ27 parcial.</p>` : '';
      camb = `<div class="po-kpis" style="grid-template-columns:repeat(4,1fr)">
          ${kpi('Posición neta en pesos', fx.mu(CB.posicion_pesos_neta_usd), CB.posicion_pesos_neta_usd > 0 ? 'largo pesos: la devaluación resta' : 'corto pesos: la devaluación suma', CB.posicion_pesos_neta_usd > 0 ? ROJO : VERDE)}
          ${kpi('Dólares monetarios netos', fx.mu(CB.dolares_monetarios_netos_usd), 'cobrar en USD − deber en USD (proveedores, préstamos)', CB.dolares_monetarios_netos_usd < 0 ? ROJO : VERDE)}
          ${kpi('Mercadería atada al dólar', fx.mu(CB.mercaderia_usd), 'precio de lista en USD: cubre como un dólar')}
          ${kpi('Posición neta en dólares', fx.mu(CB.posicion_dolares_neta_usd), 'dólares monetarios + mercadería')}
        </div>
        <div class="po-cuenta">${esc(CB.lectura)} La caja que la mezcla óptima pasa a dólares (${fx.u(CB.caja_que_pasa_a_dolares_usd)}) baja esa posición a <b>${fx.u(CB.posicion_en_pesos_que_queda_usd)}</b>: son cheques de terceros, cuentas a cobrar en pesos y créditos fiscales, menos deudas en pesos. Esos pesos no ganan interés: en dólares pierden la devaluación entera.</div>
        <div class="po-2"><div><table class="po-t"><thead><tr><th>Clase</th><th>Lado</th><th>Rubro</th><th>USD</th></tr></thead><tbody>${filasR}</tbody></table></div>
          <div><div id="po-g-camb-hist" class="po-graf"></div><div id="po-g-sens" class="po-graf"></div></div></div>
        <h4 style="font:700 15px var(--serif);margin:14px 0 4px">Cubrir con dólar futuro lo que sigue en pesos (${fx.u(CB.posicion_en_pesos_que_queda_usd)}, hasta el ${O.hasta})</h4>
        <table class="po-t"><thead><tr><th>Cubierto</th><th>Monto</th><th>Resultado esperado</th><th>Peor 5 % (CVaR)</th><th>Comisiones</th><th>Garantía inmovilizada</th></tr></thead><tbody>${cub}</tbody></table>
        <p class="nota">${esc(CB.formula_cubierto)}. Devaluación que cobra el futuro al horizonte: ${fx.p(CB.devaluacion_implicita_futuro)}. Cubrir no mejora el esperado (el mercado ya cobra la devaluación esperada): achica la cola. La garantía rinde caución mientras está depositada.</p>
        <div class="po-cuenta"><b>Regla:</b> ${esc(CB.regla)}</div>${remT}`;
    }

    const met = `<details class="po-met"><summary>Método, supuestos y costos</summary><pre>${esc(O.metodo || '')}</pre>
      <table class="po-t"><thead><tr><th>Costo o supuesto</th><th>Valor</th></tr></thead><tbody>${Object.entries(O.costos).filter(([k]) => k !== 'nota').map(([k, v]) => `<tr><td>${esc(k.replace(/_/g, ' '))}</td><td>${typeof v === 'number' ? fx.p(v, 2) : esc(v)}</td></tr>`).join('')}</tbody></table>
      <p class="nota">${esc(O.costos.nota || '')}</p></details>`;

    $('#po-cuerpo').innerHTML = `
      <div class="po-kpis">
        ${kpi('Liquidez real hoy', fx.mu(R.total_liquido_usd), `${fx.p(pesosHoy / (pesosHoy + usdHoy), 0)} en pesos · ${fx.mu(usdHoy)} en dólares`)}
        ${kpi('Pesos que hacen falta (pico de 15 días)', fx.mu(R.reservado_pesos_pico_15d_usd), `la quincena más cargada de pagos en pesos hasta el ${O.hasta}, sobre toda la liquidez; ${fx.mu(N.pesos_necesarios_usd)} en todo el período. El flujo de bancos muestra otra cifra: los próximos 15 días desde hoy, sólo bancos`)}
        ${kpi('Devaluación al horizonte', fx.p(AH.mediana), `mediana; esperada ${fx.p(AH.esperada)}, p95 ${fx.p(AH.p95)} (${fx.tc(AH.tc_p95)})`)}
        ${kpi('Riesgo de salto (3 m)', fx.p(D.prob_salto_3m, 0), `histórico ${fx.p(D.prob_salto_historica_3m, 0)}; salto = más de ${fx.p(D.umbral_salto, 0)}`, D.prob_salto_3m > D.prob_salto_historica_3m ? ROJO : VERDE)}
        ${kpi('Recomendación', mueve ? 'Moverse' : 'Quedarse', `mejora esperada ${fx.s(OP.mejora_esperada_usd)}; costo ${fx.u(opt.costo_usd)}`, mueve ? ROJO : VERDE)}
      </div>
      ${ver}
      <section class="po-caja"><h3>Hoy contra el óptimo</h3><p class="baj">La plata que no hace falta en pesos, repartida como está hoy y como conviene, con su resultado esperado y el de los peores escenarios. El óptimo maximiza resultado esperado − λ × pérdida en el peor 5 %.</p>${mix}
        <div class="po-2"><div>${sensT}<p class="nota">Con λ = 0 sólo importa el promedio; cuanto más alto, más pesa la cola (devaluación brusca). Se usa λ = ${nf(OP.lambda, 0)} porque la caja está por debajo de la mínima.</p></div><div>${liqT}</div></div></section>
      <section class="po-caja"><h3>La posición cambiaria del balance</h3><p class="baj">La caja es una parte. El balance entero: qué está en dólares, qué está atado al dólar (la mercadería) y qué está fijo en pesos, cuánto resta cada punto de devaluación y cuánto cuesta cubrirlo.</p>${camb}</section>
      <section class="po-caja"><h3>Qué rinde cada instrumento hasta el ${O.hasta}</h3><p class="baj">Medido en dólares, en 20.000 escenarios de devaluación: el promedio engaña si no se mira la cola.</p>${altT}<div id="po-g-alt" class="po-graf"></div></section>
      <section class="po-caja"><h3>La devaluación: qué dice cada fuente y cuánto puede pasar</h3><p class="baj">Parte del mercado (futuro, REM), parte de la teoría (paridades) y parte de la historia (modelo entrenado y momento), pesadas por cuánto acertó cada una.</p>
        <div class="po-2"><div><div id="po-g-fuentes" class="po-graf"></div></div><div><div id="po-g-dist" class="po-graf"></div></div></div>${devTxt}${varT}</section>
      <section class="po-caja"><h3>Cuánta plata hace falta en pesos y cómo viene la caja</h3><p class="baj">Lo determinístico: lo que hay que pagar en pesos sí o sí, y el saldo que proyecta la caja diaria al fin de cada mes.</p>
        <div class="po-2"><div>${necT}</div><div><div id="po-g-caja" class="po-graf"></div></div></div></section>
      <section class="po-caja"><h3>Otras formas de usar la plata, con la misma vara</h3><p class="baj">Pagar a Corteva, usar su tasa 0, comprar mercadería, dar crédito cobrándolo, aportar a una SGR o invertir en bienes de uso: rendimiento en dólares al horizonte, después de costos.</p>${opT}</section>
      <section class="po-caja"><h3>Lo que le pasó a DESAB por estar en pesos</h3><p class="baj">Saldos de fin de mes desde 2010 contra la devaluación y la tasa de cada mes: de ahí aprende el modelo.</p>${hist}</section>
      <section class="po-caja"><h3>¿Habría funcionado la regla?</h3><p class="baj">La misma decisión mes a mes desde 2017, con lo que se sabía en cada momento y el costo de cambiar de moneda.</p>${bt}</section>
      ${met}`;

    // -------------------------------------------------------------- gráficos
    G.barras('#po-g-alt', { cats: alt.map(a => NOM[a.instrumento] || a.instrumento), series: [
      { n: 'Esperado', d: alt.map(a => a.esperado), colores: alt.map(a => a.esperado < 0 ? ROJO : AZUL) },
      { n: 'Peor 5 % (p5)', d: alt.map(a => a.p5), color: '#E8A0A8' }] }, { unidad: 'p', horizontal: true, etiq: 230, medida: 'Resultado en USD al horizonte', periodo: '' });
    G.barras('#po-g-fuentes', { cats: FU.map(([k]) => FUENTE[k] || k), series: [{ n: 'Devaluación a 3 meses', d: FU.map(([, v]) => v.dev),
      colores: FU.map(([k]) => k === 'modelo' ? ROJO : k === 'futuro_A3' || k === 'REM' ? AZUL : AZUL2),
      tips: FU.map(([k, v]) => G.tTip(FUENTE[k] || k, [['Devaluación a 3 meses', fx.p(v.dev, 2)], ['Peso en la combinación', nf(v.peso, 3)]])) }] },
      { unidad: 'p', horizontal: true, etiq: 200, medida: 'Devaluación a 3 meses por fuente', periodo: '' });
    const hgm = AH.histograma;
    if (hgm) {
      const cats = hgm.n.map((_, i) => (hgm.bordes[i] + hgm.bordes[i + 1]) / 2);
      G.barras('#po-g-dist', { cats: cats.map(v => fx.p(v, 0)), series: [{ n: 'Escenarios', d: hgm.n, colores: cats.map(v => v > D.umbral_salto ? ROJO : v < 0 ? VERDE : AZUL),
        tips: hgm.n.map((n, i) => G.tTip('Devaluación entre ' + fx.p(hgm.bordes[i]) + ' y ' + fx.p(hgm.bordes[i + 1]), [['Escenarios', nf(n)], ['Probabilidad', fx.p(n / 20000)], ['Dólar', fx.tc(MK.spot * (1 + hgm.bordes[i])) + ' a ' + fx.tc(MK.spot * (1 + hgm.bordes[i + 1]))]])) }] },
        { unidad: 'n', medida: `Devaluación al ${O.hasta} en 20.000 escenarios (rojo = salto)`, periodo: '', ancho: 14 });
    }
    const FM = N.saldo_proyectado_fin_de_mes_usd || {};
    G.barras('#po-g-caja', { cats: Object.keys(FM), series: [{ n: 'Saldo de caja proyectado', d: Object.values(FM).map(v => v / 1e6),
      colores: Object.values(FM).map(v => v < N.caja_minima_usd ? ROJO : AZUL) }] },
      { unidad: 'M', lineas: [{ n: 'Caja mínima', d: Object.keys(FM).map(() => N.caja_minima_usd / 1e6), color: GRIS, punteada: true }], medida: 'Saldo de caja a fin de mes (M USD)', periodo: '' });
    if (CB && !CB.error) {
      const HC = CB.historia || [];
      if (HC.length) G.barras('#po-g-camb-hist', { cats: HC.map(h => h.fecha), series: [
        { n: 'Posición neta en pesos', d: HC.map(h => h.pesos_neta / 1e6), colores: HC.map(h => h.pesos_neta > 0 ? ROJO : VERDE) },
        { n: 'Dólares monetarios netos', d: HC.map(h => h.usd_monetaria / 1e6), color: AZUL2 },
        { n: 'Mercadería', d: HC.map(h => h.mercaderia / 1e6), color: '#0B3A66' }] }, { unidad: 'M', medida: 'Posición cambiaria del balance (M USD)', periodo: '' });
      G.barras('#po-g-sens', { cats: CB.sensibilidad.map(x => (x.devaluacion > 0 ? '+' : '') + nf(x.devaluacion * 100) + ' %'), series: [{ n: 'Resultado de la posición en pesos', d: CB.sensibilidad.map(x => x.resultado_usd / 1e6),
        colores: CB.sensibilidad.map(x => x.resultado_usd < 0 ? ROJO : VERDE) }] }, { unidad: 'M', medida: 'Qué hace cada devaluación con la posición en pesos de hoy (M USD)', periodo: '' });
    }
    if (H && H.por_ejercicio) {
      const P = H.por_ejercicio;
      G.barras('#po-g-hist', { cats: P.map(p => p.ejercicio), series: [
        { n: 'Pesos sin invertir', d: P.map(p => p.resultado_pesos_ociosos_usd / 1e6), color: ROJO, apilado: true },
        { n: 'Pesos invertidos', d: P.map(p => p.resultado_pesos_invertidos_usd / 1e6), color: '#B07D00', apilado: true }] },
        { unidad: 'M', medida: 'Resultado de estar en pesos contra dólares (M USD)', periodo: '' });
      G.barras('#po-g-carry', { cats: P.map(p => p.ejercicio), series: [{ n: 'Carry de un peso a tasa, en USD', d: P.map(p => p.carry_usd_de_un_peso_a_tasa),
        colores: P.map(p => p.carry_usd_de_un_peso_a_tasa < 0 ? ROJO : VERDE) }] },
        { unidad: 'p', lineas: [{ n: 'Devaluación', d: P.map(p => p.devaluacion_oficial), color: TINTA }], medida: 'Tasa en pesos medida en dólares, por ejercicio', periodo: '' });
    }
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['posicion-optima', 'Posición financiera óptima', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Financiamiento y posición', [['posicion-optima', 'Posición financiera óptima']]]);
})();
