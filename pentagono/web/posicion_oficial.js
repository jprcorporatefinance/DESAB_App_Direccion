/* Caja · Posición financiera oficial (#/posicion-oficial), 29/11/2026.
   La única cifra de caja de DESAB: caja multiescala validada + tabla única de parámetros (pentagono/parametros_caja.py). Con el puente
   desde cada cifra que circuló, lo que falta conciliar, el plan óptimo (programación lineal) y el control de lo real contra lo estimado.
   Datos: /api/pentagono/posicion-oficial y /api/pentagono/posicion-oficial/optimo (pentagono/posicion_oficial.py). Gráficos con G.* */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const fm = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + (Math.abs(v) < 5000 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, 2) + ' M');
  const fs = v => v == null || !isFinite(v) ? '–' : (v > 0.5 ? '+' : v < -0.5 ? '−' : '') + (Math.abs(v) < 5000 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, 2) + ' M');
  const fp = (v, d = 0) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %';
  const fecha = s => { if (!s) return '–'; const d = String(s).slice(0, 10).split('-'); return d[2] + '/' + d[1] + '/' + d[0]; };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const M = v => v == null || !isFinite(v) ? null : v / 1e6;

  function estilos() {
    if ($('#po-estilos')) return;
    const s = document.createElement('style'); s.id = 'po-estilos';
    s.textContent = `.po-sello{font-size:12px;color:var(--tinta2);border-top:1px solid var(--grilla);border-bottom:1px solid var(--grilla);padding:7px 0;margin:6px 0 12px;line-height:1.55}
.po-dec{border-left:4px solid var(--roja,#E3120B);padding:10px 16px;background:#FBFAF7;font-size:15px;line-height:1.55;margin:10px 0}
.po-pu{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px;margin:8px 0}
.po-pu .c{border-top:2px solid var(--tinta);padding:8px 0 0}.po-pu h4{font:600 13px var(--sans);margin:0 0 6px}
.po-pu table{width:100%;font-size:12.5px;border-collapse:collapse}.po-pu td{padding:3px 0;border-bottom:1px solid var(--grilla);vertical-align:top}
.po-pu td.n{text-align:right;white-space:nowrap;padding-left:10px;font-variant-numeric:tabular-nums}.po-pu tr.t td{font-weight:700;border-bottom:1px solid var(--tinta)}
.po-ok{color:#2B8A3E;font-weight:600}.po-no{color:#C8102E;font-weight:600}
.po-ctrl{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;font-size:12.5px;margin:6px 0}
.po-l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600}
.po-t td.izq{text-align:left;white-space:normal}.po-t tr.rev td{background:#FDF1EF}.po-t tr.clic{cursor:pointer}`;
    document.head.appendChild(s);
  }

  async function vista(app, ctx) {
    estilos();
    const { encab, kpi, graf, D, api } = ctx;
    app.innerHTML = encab('Caja · Posición financiera oficial', 'Una sola cifra de caja',
      'La necesidad de fondos de DESAB medida una sola vez, con una sola tabla de parámetros, y el puente desde cada cifra que circuló hasta ésta. Con el plan que cubre la caja mínima todos los días al menor costo y el control diario de lo real contra lo estimado.') +
      `<div id="po-c"><p class="cargando">Armando la posición oficial…</p></div>`;
    let O;
    async function cargar(rehacer) {
      const c = $('#po-c'); c.style.opacity = .5;
      try { O = await api('/api/pentagono/posicion-oficial' + (rehacer ? '?rehacer=1' : '')); } catch (e) { c.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message)}</div>`; c.style.opacity = 1; return; }
      c.style.opacity = 1;
      if (O.error) { c.innerHTML = `<div class="aviso">${esc(O.error)}</div>`; return; }
      pintar(c, O);
    }

    function pintar(c, O) {
      const of = O.oficial, op = O.optimo || {}, P = O.parametros, R = P.renovacion_medida || {}, ac = O.a_conciliar || {};
      const ren = (P.renovacion_medida && P.renovacion_medida.parte) || P.renovacion.prestamo_con_tasa.parte;
      c.innerHTML = `<div class="po-sello">Foto de Tesorería del <b>${fecha(O.foto)}</b>; real del mayor de Clarion hasta el ${fecha(O.ultimo_real)}; caja multiescala generada ${esc((O.multiescala_generada || '').replace('T', ' '))}; posición armada ${esc((O.generado || '').replace('T', ' '))}. Universo: ${esc(P.universo.nombre)}. Caja mínima ${fm(O.caja_minima)}. Horizonte al ${fecha(O.serie.dias[O.serie.dias.length - 1])}. Todas las pantallas de caja y el CFO leen esta cifra. <button class="pv-btn sec" id="po-re" title="Vuelve a leer la multiescala, la caja por unidad y el flujo de bancos (≈ 1 minuto)">Rehacer</button>${O.aviso_actualizar ? ' <b>' + esc(O.aviso_actualizar) + '</b>' : ''}</div>
        <div class="po-dec"><b>Necesidad oficial: ${fm(of.necesidad)}.</b> El peor día es el ${fecha(of.fecha_minimo)}: el disponible baja a ${fm(of.minimo)} y faltan ${fm(of.necesidad)} para la caja mínima de ${fm(O.caja_minima)}. Ya cuenta que se renueva el ${fp(ren, 1)} de los préstamos bancarios con tasa que vencen (${fm(of.renovado_hasta_minimo)} antes de ese día); el tasa 0 y los pagarés se pagan. Con el error medido del pronóstico, entre ${fm(O.riesgo.necesidad_p10)} y ${fm(O.riesgo.necesidad_p90)} (P10–P90).
          ${op.palancas ? `<br>El plan óptimo la cubre: palancas que liberan ${fm(op.palancas.reduce((a, p) => a + p.caja_a_junio, 0))} a junio y una línea de hasta ${fm(op.linea.pico)} (${op.linea.dias_uso} días); costo financiero ${fm(op.costo_total)} hasta junio, EVA de las palancas ${fm(op.eva_anual)} por año.` : ''}</div>
        <div class="kpis k6">
          ${kpi('Necesidad oficial', fm(of.necesidad), `caja mínima − saldo mínimo · ${fecha(of.fecha_minimo)}`, of.necesidad > 0 ? 'no' : 'ok')}
          ${kpi('Saldo mínimo', fm(of.minimo), `sin renovar ${fm(O.sin_renovar.minimo)}`, of.minimo >= O.caja_minima ? 'ok' : 'no')}
          ${kpi('Rango P10–P90', fm(O.riesgo.necesidad_p10) + ' a ' + fm(O.riesgo.necesidad_p90), 'error medido del pronóstico del saldo', 'av')}
          ${kpi('Renovación en la base', fp(ren, 1), `préstamos con tasa · ${fm(of.renovado_total)} hasta junio`, '')}
          ${kpi('Línea del plan óptimo', op.linea ? fm(op.linea.pico) : '–', op.linea ? `tope ${fm(op.linea.tope)} · ${op.linea.dias_uso} días · costo ${fm(op.linea.costo)}` : '', op.linea && op.linea.pico <= op.linea.tope ? 'ok' : 'no')}
          ${kpi('EVA del plan', op.eva_anual != null ? fm(op.eva_anual) : '–', 'por año, palancas de capital de trabajo', 'ok')}
        </div>
        ${(O.avisos || []).length ? `<div class="aviso">${O.avisos.map(esc).join('<br>')}</div>` : ''}
        <div style="margin-top:12px">${graf('po-g', 'Disponible día por día hasta el cierre del ejercicio', 'Oficial (renovando la parte medida), sin renovar, banda P10–P90 y con el plan óptimo. La línea roja es la caja mínima.', 'Fuente: caja multiescala (mayor de Clarion + caja por causa), parámetros de caja y plan óptimo.', 'alto')}</div>
        <h2 class="sec-t">El puente: de cada cifra que circuló a la oficial</h2>
        <p class="nota">Cada cifra arranca donde se citó y suma las diferencias con su nombre. Todas llegan a ${fm(of.necesidad)}. Las diferencias venían de tres definiciones: qué parte de la deuda se renueva, qué se cuenta como caja (sólo bancos o todo el disponible) y si se cita el saldo mínimo o la necesidad (saldo mínimo + caja mínima).</p>
        <div class="po-pu">${O.puente.map(v => `<div class="c"><h4>${esc(v.nombre)}</h4><table>
          <tr class="t"><td>Cifra citada${v.cuando ? ' (' + esc(v.cuando) + ')' : ''}</td><td class="n">${fm(v.cifra)}</td></tr>
          ${v.pasos.map(p => `<tr><td>${esc(p.paso)}</td><td class="n">${fs(p.valor)}</td></tr>`).join('')}
          <tr class="t"><td>Posición oficial ${v.cierra ? '<span class="po-ok">✓ cierra</span>' : '<span class="po-no">no cierra</span>'}</td><td class="n">${fm(v.llega)}</td></tr></table></div>`).join('')}</div>
        <h2 class="sec-t">Lo que falta conciliar</h2>
        <p>La foto de Tesorería de la mañana suma ${fm(ac.foto_tesoreria)} (bancos ${fm(ac.bancos_foto)}, caja ${fm(ac.caja_foto)}, inversiones ${fm(ac.inversiones_foto)}); el disponible del mayor al ${fecha(ac.dia_mayor)} es ${fm(ac.disponible_mayor)}. Diferencia: <b>${fs(ac.diferencia)}</b>. ${esc(ac.regla)}</p>
        <h2 class="sec-t">El plan óptimo</h2>
        <div class="po-ctrl"><span class="po-l">Ejecución de las palancas</span>${[1, 0.75, 0.5].map(x => `<button class="pv-btn sec${x === (O.ejecucion || 1) ? ' act' : ''}" data-ej="${x}">${x * 100} %</button>`).join('')}<span class="nota">${esc(op.objetivo || '')}. Restricciones: ${esc((op.restricciones || []).join(' '))}</span></div>
        <div id="po-op"></div>
        <h2 class="sec-t">Control: lo real contra lo estimado</h2>
        <div id="po-ct"></div>
        <h2 class="sec-t">La tabla única de parámetros</h2>
        <div id="po-par"></div>`;
      $('#po-re').onclick = () => cargar(true);
      $$('[data-ej]').forEach(b => b.onclick = async () => {
        $$('[data-ej]').forEach(x => x.classList.toggle('act', x === b));
        $('#po-op').style.opacity = .5;
        try { const r = await api('/api/pentagono/posicion-oficial/optimo?ejecucion=' + b.dataset.ej); if (!r.error) { O.optimo = r; plan(r); grafico(O); } } finally { $('#po-op').style.opacity = 1; }
      });
      grafico(O); plan(op); control(O.control); parametros(P);
    }

    function grafico(O) {
      const S = O.serie, op = O.optimo || {}, rp = S.real_previo || {};
      const dr = Object.keys(rp).sort(), x = dr.concat(S.dias), n0 = dr.length, pad = a => Array(n0).fill(null).concat(a);
      G.lineas('#po-g', { x, series: [
        { n: 'Real (mayor)', d: dr.map(d => M(rp[d])).concat(Array(S.dias.length).fill(null)), color: '#0B0B0B' },
        { n: 'Oficial', d: pad(S.saldo.map(M)), color: '#1F4E79', ancho: 2.6 },
        { n: 'Sin renovar', d: pad(S.saldo_sin_renovar.map(M)), color: '#8C8C8C', punteada: true },
        { n: 'P10', d: pad(S.p10.map(M)), color: '#9DB7D5', punteada: true, ancho: 1.2, sinEtiqueta: true },
        { n: 'P90', d: pad(S.p90.map(M)), color: '#9DB7D5', punteada: true, ancho: 1.2, sinEtiqueta: true },
      ].concat(op.saldo_con_palancas ? [{ n: 'Con las palancas del plan', d: pad(op.saldo_con_palancas.map(M)), color: '#2B8A3E' }] : []) },
      { unidad: 'M', umbral: M(O.caja_minima), umbralTxt: 'Caja mínima', marcas: [{ x: O.oficial.fecha_minimo, n: 'peor día' }, { x: S.dias[0], n: 'hoy' }], xFmt: fecha });
      G.marco('#po-g', { medida: 'Disponible', unidad: 'M', periodo: fecha(x[0]) + ' a ' + fecha(x[x.length - 1]) });
    }

    function plan(op) {
      const el = $('#po-op');
      if (!op || op.error) { el.innerHTML = `<div class="aviso">${esc((op || {}).error || 'Sin plan')}</div>`; return; }
      const tot = op.palancas.reduce((a, p) => a + p.caja_a_junio, 0);
      el.innerHTML = `<div class="tabla-env"><table class="t po-t"><thead><tr><th style="text-align:left">Palanca</th><th>Uso</th><th>Caja a junio</th><th>Costo a junio</th><th>EVA por año</th><th style="text-align:left">Responsable</th><th style="text-align:left">Fuente</th></tr></thead><tbody>
        ${op.palancas.map(p => `<tr><td class="izq">${esc(p.nombre)}${p.supuesto ? ' <i>(supuesto)</i>' : ''}${p.accion ? '<br><span class="nota">' + esc(p.accion) + '</span>' : ''}</td><td>${fp(p.uso)}</td><td>${fm(p.caja_a_junio)}</td><td>${fm(p.costo)}</td><td>${fm(p.eva_anual)}</td><td class="izq">${esc(p.responsable || '')}</td><td class="izq nota">${esc(p.fuente || '')}</td></tr>`).join('')}
        <tr><td class="izq"><b>Línea comprometida</b> (tasa ${fp(op.linea.tasa, 2)}; tope ${fm(op.linea.tope)})</td><td>${op.linea.dias_uso} días</td><td>pico ${fm(op.linea.pico)}${op.linea.dia_pico ? ' el ' + fecha(op.linea.dia_pico) : ''}</td><td>${fm(op.linea.costo)}</td><td>–</td><td class="izq">Director de Administración y Finanzas</td><td class="izq nota">se toma sólo lo que falta cada día y se devuelve cuando sobra</td></tr>
        ${op.descubierto.pico > 1 ? `<tr class="rev"><td class="izq"><b>Descubierto</b> (holgura, ${fp(op.descubierto.tasa, 2)})</td><td>${op.descubierto.dias} días</td><td>pico ${fm(op.descubierto.pico)}</td><td>${fm(op.descubierto.costo)}</td><td>–</td><td></td><td class="izq nota">aparece sólo si ni las palancas ni la línea alcanzan</td></tr>` : ''}
        <tr style="font-weight:700"><td class="izq">Total</td><td></td><td>${fm(tot)}</td><td>${fm(op.costo_total)}</td><td>${fm(op.eva_anual)}</td><td></td><td></td></tr></tbody></table></div>
        <p class="nota">Las palancas de capital de trabajo no cuestan intereses y crean EVA (capital liberado × WACC): el optimizador las usa enteras hasta el tope de ejecución elegido. Entre las fuentes con costo elige la más barata cada día. El costo financiero queda fuera del NOPAT en la medición oficial del EVA.</p>`;
    }

    function control(CT) {
      const el = $('#po-ct');
      const F = (CT.fotos || []).filter(f => f.dias_comparados);
      const ref = (CT.fotos || []).find(f => f.foto === CT.referencia);
      el.innerHTML = `<p class="nota">${esc(CT.nota)} Va a revisión todo desvío mayor a ${fp(CT.umbral.desvio_pct)} y a ${fm(CT.umbral.desvio_usd)}. Fuente: ${esc(CT.fuente)}.</p>
        <div class="tabla-env"><table class="t po-t"><thead><tr><th style="text-align:left">Foto congelada</th><th>Días comparados</th><th>Saldo estimado</th><th>Saldo real</th><th>Desvío</th><th>Conceptos a revisar</th></tr></thead><tbody>
        ${(CT.fotos || []).map(f => `<tr class="clic${f.foto === CT.referencia ? ' rev' : ''}" data-f="${f.foto}"><td class="izq">${fecha(f.foto)}${f.viernes ? ' (viernes, referencia)' : ''}${f.foto === CT.referencia ? ' · <b>la que se muestra</b>' : ''}</td><td>${f.dias_comparados ? f.dias_comparados + ' (' + fecha(f.desde) + ' a ' + fecha(f.hasta) + ')' : 'todavía no hay real'}</td><td>${f.dias_comparados ? fm(f.saldo_estimado) : '–'}</td><td>${f.dias_comparados ? fm(f.saldo_real) : '–'}</td><td>${f.dias_comparados ? fs(f.desvio_saldo) : '–'}</td><td>${f.revisar || 0}</td></tr>`).join('')}</tbody></table></div>
        <div id="po-ct-d"></div>`;
      const det = f => {
        if (!f || !f.dias_comparados) { $('#po-ct-d').innerHTML = ''; return; }
        $('#po-ct-d').innerHTML = `<h3 style="font:700 14px var(--sans);margin:12px 0 4px">Foto del ${fecha(f.foto)}: por concepto, del ${fecha(f.desde)} al ${fecha(f.hasta)}</h3>
          <div class="tabla-env"><table class="t po-t"><thead><tr><th style="text-align:left">Concepto</th><th>Estimado</th><th>Real</th><th>Desvío</th><th>%</th><th>Estado</th></tr></thead><tbody>
          ${f.conceptos.map(x => `<tr class="${x.revisar ? 'rev' : ''}"><td class="izq">${esc(x.nombre)}</td><td>${fm(x.estimado)}</td><td>${fm(x.real)}</td><td>${fs(x.desvio)}</td><td>${x.desvio_pct == null ? '–' : fp(x.desvio_pct)}</td><td>${x.revisar ? '<b>a revisar</b>' : 'dentro del margen'}</td></tr>`).join('')}</tbody></table></div>`;
      };
      det(ref);
      $$('#po-ct tr[data-f]').forEach(tr => tr.onclick = () => det((CT.fotos || []).find(f => f.foto === tr.dataset.f)));
    }

    function parametros(P) {
      const R = P.renovacion_medida || {};
      const alt = (R.alternativas || []).filter(a => a.ventana === 90 || a.medida || a.ventana === 30);
      $('#po-par').innerHTML = `<div class="tabla-env"><table class="t po-t"><tbody>
        <tr><td class="izq"><b>Universo</b></td><td class="izq">${esc(P.universo.nombre)}</td><td class="izq nota">${esc(P.universo.fuente)}</td></tr>
        <tr><td class="izq"><b>Caja mínima</b></td><td class="izq">${fm(P.caja_minima.usd)}</td><td class="izq nota">${esc(P.caja_minima.fuente)}</td></tr>
        <tr><td class="izq"><b>Renovación: préstamos con tasa</b></td><td class="izq">${fp(R.parte || P.renovacion.prestamo_con_tasa.parte, 1)} (${esc(R.regla || '')}: ${fm(R.renovado_usd)} renovados sobre ${fm(R.cancelado_usd)} cancelados)</td><td class="izq nota">${esc(R.fuente || P.renovacion.prestamo_con_tasa.fuente)} · medido ${esc((R.medido || '').replace('T', ' '))}</td></tr>
        <tr><td class="izq"><b>Renovación: pagarés</b></td><td class="izq">${fp(P.renovacion.pagare.parte)} (medido ${fp(R.pagare_parte)})</td><td class="izq nota">${esc(P.renovacion.pagare.fuente)}</td></tr>
        <tr><td class="izq"><b>Renovación: tasa 0</b></td><td class="izq">${fp(P.renovacion.tasa0.parte)}</td><td class="izq nota">${esc(P.renovacion.tasa0.fuente)}</td></tr>
        ${Object.entries(P.exclusiones).map(([k, v]) => `<tr><td class="izq"><b>Exclusión</b></td><td class="izq">${esc(k.replace(/_/g, ' '))}</td><td class="izq nota">${esc(v)}</td></tr>`).join('')}
        ${Object.entries(P.tasas).map(([k, v]) => `<tr><td class="izq"><b>Tasa ${esc(k)}</b></td><td class="izq">${fp(v.tasa, 2)}</td><td class="izq nota">${esc(v.fuente)}</td></tr>`).join('')}
        <tr><td class="izq"><b>Tope de la línea</b></td><td class="izq">${fm(P.tope_linea.usd)}</td><td class="izq nota">${esc(P.tope_linea.fuente)}</td></tr>
        <tr><td class="izq"><b>Control</b></td><td class="izq">desvío &gt; ${fp(P.control.desvio_pct)} y &gt; ${fm(P.control.desvio_usd)}; referencia: ${esc(P.control.referencia)}</td><td class="izq nota">${esc(P.control.fuente)}</td></tr>
        </tbody></table></div>
        <h3 style="font:700 14px var(--sans);margin:12px 0 4px">Por qué ${fp(R.parte, 1)} y no 103 % ni 35,7 %: la misma historia medida de varias formas (préstamos bancarios, sin pagarés)</h3>
        <div class="tabla-env"><table class="t po-t"><thead><tr><th style="text-align:left">Medida</th><th>12 meses</th><th>24 meses</th><th>36 meses</th></tr></thead><tbody>
        ${[['cualquiera', 90, 'Préstamo por préstamo, cualquier banco, ±90 días (la elegida: DESAB rota de banco)'], ['mismo', 90, 'Préstamo por préstamo, mismo banco, ±90 días'], ['cualquiera', 30, 'Préstamo por préstamo, cualquier banco, ±30 días (el alta suele llegar entre 30 y 90 días después)'], ['mismo', 30, 'Mismo banco, ±30 días']].map(([b, w, t]) =>
          `<tr><td class="izq">${esc(t)}</td>${[12, 24, 36].map(m => { const a = alt.find(z => z.meses === m && z.ventana === w && z.banco === b); return `<td>${a ? fp(a.parte) : '–'}</td>`; }).join('')}</tr>`).join('')}
        <tr><td class="izq">Altas ÷ cancelaciones (cuenta la deuda nueva como renovación: así salía el 103 %)</td>${[12, 24, 36].map(m => { const a = alt.find(z => z.meses === m && z.medida); return `<td>${a ? fp(a.parte) : '–'}</td>`; }).join('')}</tr>
        </tbody></table></div>
        <p class="nota">Fuente: ${esc(R.fuente || '')}. Tabla en pentagono/parametros_caja.py; la cifra se calcula en pentagono/posicion_oficial.py.</p>`;
    }
    cargar();
  }

  /* para otras pantallas de caja: una franja con la cifra oficial y la diferencia con la que muestran */
  window.POSICION_OFICIAL_FRANJA = async function (el, ctx, propia, txtPropia) {
    if (!el) return;
    try {
      const O = await ctx.api('/api/pentagono/posicion-oficial');
      if (!O || !O.oficial) return;
      const n = O.oficial.necesidad, d = propia != null ? propia - n : null;
      el.innerHTML = `<div class="po-dec" style="font-size:13.5px"><b>Posición oficial: necesidad ${fm(n)}</b> (peor día ${fecha(O.oficial.fecha_minimo)}, disponible del mayor, renovando la parte medida de la deuda).${d != null ? ` ${esc(txtPropia || 'Esta pantalla')} muestra ${fm(propia)}: ${fs(d)} de diferencia, explicada en el puente.` : ''} <a href="#/posicion-oficial">Ver la posición oficial y el puente →</a></div>`;
    } catch (e) { /* sin posición oficial: no se muestra */ }
  };

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['posicion-oficial', 'Posición financiera oficial', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Caja', [['posicion-oficial', 'Posición financiera oficial']]]);
})();
