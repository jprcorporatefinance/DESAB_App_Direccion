/* Tablero de la Dirección · Caja por unidad: ¿hay que salir a financiar 9,1 M? (29/11/2026)
   La proyección validada (caja multiescala) revisada punto por punto, abierta por unidad de negocio, contra el año anterior, con el
   plan para no tomar la deuda (palancas por unidad, mes a mes contra la caja mínima, al 50/75/100 %) y el seguimiento real contra
   estimado de cada proyección congelada (la de referencia es la del viernes).
   Datos: /api/pentagono/caja-unidades (pentagono/caja_unidades.py). Drill: /api/pentagono/caja-unidades/detalle?fila&mes&unidad.
   Registro: window.RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const AZUL = '#1F4E79', AZUL2 = '#7FA7CF', AZUL3 = '#B9CDE2', VERDE = '#2B8A3E', NEG = '#9B2335', GRIS = '#8C8C8C';
  const UCOL = { fito: '#1F4E79', fert: '#3F6E9E', sem: '#7FA7CF', var: '#A9C2DC', comb: '#5C5C5C', gra: '#8C8C8C', serv: '#B5B5B5', central: '#3D3D3D' };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const m = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, d) + ' M';
  const ms = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, d) + ' M';
  const k = v => v == null || !isFinite(v) ? '–' : Math.abs(v) >= 95000 ? ms(v) : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v) / 1e3, 0) + ' mil';
  const kc = v => v == null || !isFinite(v) ? '–' : Math.abs(v) >= 95000 ? m(v) : nf(Math.abs(v) / 1e3, 0) + ' mil';     // costos: sin signo
  const pc = (v, d = 0) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %';
  const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  const fm = ym => MES[+ym.slice(5, 7) - 1] + '-' + ym.slice(2, 4);
  const fd = d => d ? d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(0, 4) : '–';
  async function api(u) { const r = await fetch(u, { credentials: 'same-origin' }); const j = await r.json(); if (!r.ok || j.error) throw new Error(j.error || r.statusText); return j; }

  function estilos() {
    if ($('#cu-estilos')) return;
    const s = document.createElement('style'); s.id = 'cu-estilos';
    s.textContent = `
.cu-etq{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin:0 0 6px;display:flex;align-items:center;gap:8px}
.cu-etq i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.cu-sec{border-top:2px solid var(--tinta);margin-top:34px;padding-top:8px}
.cu-sec h2{font:400 27px/1.2 var(--serif);margin:2px 0 6px;max-width:1000px}
.cu-sec .baj{font:italic 15.5px/1.5 var(--serif);color:var(--tinta2);margin:0 0 12px;max-width:980px}
.cu-cifras{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:18px 0 8px}
.cu-cifra{padding:12px 18px 12px 0}.cu-cifra+.cu-cifra{padding-left:18px;border-left:1px solid var(--grilla)}
.cu-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.cu-cifra .v{font:400 32px/1.15 var(--serif);color:${AZUL};margin:4px 0}.cu-cifra .v.esp{color:${VERDE}}
.cu-cifra .d{font-size:12.5px;color:var(--tinta2);line-height:1.4}
@media(max-width:900px){.cu-cifras{grid-template-columns:1fr 1fr}.cu-cifra:nth-child(3){padding-left:0;border-left:0}}
.cu-txt{font:17px/1.6 var(--serif);max-width:980px;margin:8px 0}
.cu-txt p{margin:0 0 10px}
.cu-rec{border-top:1px solid var(--tinta);border-bottom:1px solid var(--tinta);padding:10px 0;margin:14px 0;max-width:980px;font-size:14px;line-height:1.5}
.cu-rec.esp{border-color:${VERDE}}.cu-rec.ale{border-color:${NEG}}
.cu-rec b.t{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;display:block;margin-bottom:4px}
.cu-g{height:340px;width:100%}.cu-g.alto{height:420px}.cu-g.bajo{height:280px}
.cu-2{display:grid;grid-template-columns:1fr 1fr;gap:28px}@media(max-width:1000px){.cu-2{grid-template-columns:1fr}}
.cu-t{width:100%;border-collapse:collapse;font:13px/1.4 var(--sans);font-variant-numeric:tabular-nums}
.cu-t th{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--gris);text-align:right;border-bottom:1px solid var(--tinta);padding:6px 8px;vertical-align:bottom}
.cu-t th.izq,.cu-t td.izq{text-align:left}
.cu-t td{text-align:right;border-bottom:1px solid var(--grilla);padding:6px 8px;vertical-align:top}
.cu-t tr.tot td{border-top:1px solid var(--tinta);font-weight:700}
.cu-t tr.meta td{color:${VERDE};font-weight:700}
.cu-t td.clic{cursor:pointer;text-decoration:underline dotted;text-underline-offset:3px}
.cu-t td.neg{color:${NEG}}.cu-t td.esp{color:${VERDE}}
.cu-t .rev{font:700 10px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:${NEG}}
.cu-t .ok{font:700 10px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--gris)}
.cu-env{overflow-x:auto}
.cu-val{border-top:1px solid var(--grilla);padding:10px 0;display:grid;grid-template-columns:170px 1fr;gap:6px 22px;max-width:1100px}
.cu-val .vd{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:${AZUL}}
.cu-val .vd small{display:block;font:400 12px var(--sans);text-transform:none;letter-spacing:0;color:var(--tinta2);margin-top:3px}
.cu-val .r{font:600 14px/1.4 var(--sans)}.cu-val .p{font-size:13px;color:var(--tinta2);line-height:1.45;margin:4px 0}.cu-val .l{font:15.5px/1.5 var(--serif)}
@media(max-width:800px){.cu-val{grid-template-columns:1fr}}
.cu-ctl{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;margin:10px 0}
.cu-l{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--gris)}
.cu-seg{display:inline-flex;border:1px solid var(--tinta)}.cu-seg button{border:0;background:var(--papel);padding:6px 13px;font:600 12px var(--sans);cursor:pointer;color:var(--tinta)}
.cu-seg button+button{border-left:1px solid var(--tinta)}.cu-seg button.on{background:var(--tinta);color:#fff}
.cu-pie{font-size:12px;color:var(--gris);margin:6px 0 0;line-height:1.45;max-width:1100px}
.cu-links{display:flex;flex-wrap:wrap;gap:8px 22px;font:600 13px var(--sans);margin:10px 0}
.cu-docs td.p{font-size:12px;color:var(--tinta2);text-align:left;max-width:420px}
`;
    document.head.appendChild(s);
  }
  const etq = t => `<div class="cu-etq"><i></i>${esc(t)}</div>`;
  const tit = (sec, h2, baj) => `<div class="cu-sec">${etq(sec)}<h2>${h2}</h2>${baj ? `<p class="baj">${baj}</p>` : ''}</div>`;

  // ------------------------------------------------------------------ drill hasta el comprobante
  function nivelDetalle(fila, mes, unidad, nombre) {
    return async c => {
      const d = await api(`/api/pentagono/caja-unidades/detalle?fila=${encodeURIComponent(fila)}&mes=${mes}${unidad ? '&unidad=' + unidad : ''}`);
      const tot = d.docs.reduce((a, x) => a + x.usd, 0);
      c.innerHTML = `<div class="ficha"><h3>${esc(nombre)} · ${fm(mes)}</h3>
        <p class="nota">${d.tipo === 'real' ? 'Real: mayor de bancos por tercero del comprobante.' : d.tipo === 'mixto' ? 'Mes en curso: lo real hasta ayer y lo proyectado desde hoy.' : 'Proyectado: caja por causa, comprobante por comprobante, con el porqué de cada fecha.'} ${esc(d.nota || '')}</p>
        <p class="nota">Suma de lo listado: <b>${k(tot)}</b> USD (${d.docs.length} renglones, los de mayor monto).</p>
        <div class="tabla-env" style="max-height:70vh"><table class="cu-t cu-docs"><thead><tr><th class="izq">Comprobante o grupo</th><th class="izq">Origen</th><th>USD</th><th class="izq">Por qué cae en este mes</th></tr></thead>
        <tbody>${d.docs.map(x => `<tr><td class="izq">${esc(x.doc)}${x.fecha ? '<br><small>' + fd(x.fecha) + '</small>' : ''}</td><td class="izq">${esc(x.tipo === 'real' ? 'Real' : (x.concepto || '') + (x.grupo ? ' › ' + x.grupo : ''))}</td><td class="${x.usd < 0 ? 'neg' : ''}">${k(x.usd)}</td><td class="p">${esc(x.porque || '')}</td></tr>`).join('') || '<tr><td colspan="4" class="izq">Sin comprobantes en este mes.</td></tr>'}</tbody></table></div>
        <p class="cu-pie">${esc(d.fuente)} Para el día por día, <a href="#/vivo-flujo">Flujo de bancos día por día</a>.</p></div>`;
    };
  }
  function nivelUnidad(D, u) {
    return async c => {
      const U = D.unidades.find(x => x.unidad === u), meses = Object.keys(U.mes), nom = {};
      D.filas_def.forEach(f => nom[f.id] = f.nombre);
      const filas = Object.keys(U.filas).filter(f => meses.some(mm => Math.abs(U.filas[f][mm] || 0) >= 1));
      c.innerHTML = `<div class="ficha"><h3>${esc(U.nombre)}: caja de cada mes por concepto</h3>
        <p class="nota">USD. Real hasta ${fd(D.ultimo_real)} y proyectado desde ahí. Tocá una celda para ver los comprobantes.</p>
        <div class="tabla-env"><table class="cu-t"><thead><tr><th class="izq">Concepto</th>${meses.map(mm => `<th>${fm(mm)}${mm > D.ultimo_real.slice(0, 7) ? '<br><small>proy.</small>' : ''}</th>`).join('')}</tr></thead><tbody>
        ${filas.map(f => `<tr><td class="izq">${esc(nom[f] || f)}</td>${meses.map(mm => { const v = U.filas[f][mm] || 0; return `<td class="clic ${v < 0 ? 'neg' : ''}" data-f="${f}" data-m="${mm}">${k(v)}</td>`; }).join('')}</tr>`).join('')}
        <tr class="tot"><td class="izq">Neto de la unidad</td>${meses.map(mm => `<td class="${U.mes[mm] < 0 ? 'neg' : ''}">${k(U.mes[mm])}</td>`).join('')}</tr></tbody></table></div></div>`;
      $$('td.clic', c).forEach(td => td.onclick = () => window.G.abrirDrill && window.G.abrirDrill(U.nombre + ' · ' + (nom[td.dataset.f] || td.dataset.f), nivelDetalle(td.dataset.f, td.dataset.m, ['fito', 'fert', 'sem', 'var', 'comb'].includes(u) ? u : null, nom[td.dataset.f] || td.dataset.f)));
    };
  }

  // ------------------------------------------------------------------ vista
  async function vista(app, ctx) {
    estilos();
    app.innerHTML = ctx.encab('Qué prevemos · Caja', 'Caja por unidad: ¿hay que salir a financiar 9,1 M?', '') + '<p class="cargando">Revisando la proyección, abriéndola por unidad y armando el plan (la primera vez, unos 30 segundos)…</p>';
    let D;
    try { D = await api('/api/pentagono/caja-unidades'); } catch (e) { app.innerHTML += `<div class="aviso">No se pudo leer: ${esc(e.message)}</div>`; return; }
    pintar(app, ctx, D);
  }

  function pintar(app, ctx, D) {
    const B = D.base, C = D.corregida, E = D.plan.escenarios, P75 = E['75'].renovando, P100 = E['100'].renovando, P50 = E['50'].renovando;
    const y75 = P75.desde_mes_proximo, y100 = P100.desde_mes_proximo, y50 = P50.desde_mes_proximo;
    const cmin = D.caja_minima, nec914 = 9.14e6;
    const V = Object.fromEntries(D.validacion.map(v => [v.id, v]));
    const titular = `No hace falta salir a buscar 9,1 M: con las líneas renovadas y el plan en marcha, alcanza un puente de ${m(y75.necesidad, 1)} que pica en diciembre`;
    const bajada = `La necesidad validada, sin hacer nada, es ${m(B.necesidad)} al ${fd(B.fecha_minimo)}; renovando los préstamos que vencen, como se hizo en el último año, baja a ${m(C.necesidad)}. ` +
      `Con el plan al 75 % la caja queda sobre la mínima de ${m(cmin)} desde ${y75.primer_mes_sobre_minima ? fm(y75.primer_mes_sobre_minima) : '–'}; hasta entonces el puente (pico en ${fm(y75.fecha_minimo.slice(0, 7))}, ${P75.dias_bajo_minimo} días debajo de la mínima) cuesta ${kc(P75.costo_descubierto)} USD de descubierto.`;
    app.innerHTML = ctx.encab('Qué prevemos · Caja', titular, bajada) +
      `<div class="cu-cifras">
        <div class="cu-cifra"><div class="n">Lo que leyó el CFO</div><div class="v">${m(nec914)}</div><div class="d">Mínimo del motor que mira sólo bancos, al 14/06/2027</div></div>
        <div class="cu-cifra"><div class="n">Validada, sin hacer nada</div><div class="v">${m(B.necesidad)}</div><div class="d">Caja + bancos, real hasta ${fd(D.ultimo_real)}; día de saldo mínimo ${fd(B.fecha_minimo)}</div></div>
        <div class="cu-cifra"><div class="n">Corregida: líneas renovadas</div><div class="v">${m(C.necesidad)}</div><div class="d">Deuda al nivel de hoy (${m(D.deuda.stock)}); no es deuda nueva</div></div>
        <div class="cu-cifra"><div class="n">Con el plan al 75 %</div><div class="v esp">${m(y75.necesidad)}</div><div class="d">Puente desde diciembre; día de saldo mínimo ${fd(y75.fecha_minimo)}. Al 100 %: ${m(y100.necesidad)}</div></div>
      </div>
      <div class="cu-links"><a href="#/vivo-flujo">Flujo de bancos día por día →</a><a href="#/vivo-caja">Cash flow vivo: escenarios →</a><a href="#/modelo-posicion">Posición de caja →</a><a href="#cu-seg" id="cu-ir-seg">Real contra estimado ↓</a></div>

      ${tit('La cifra', 'La necesidad de 9,14 M baja a ' + m(C.necesidad) + ' antes de mover una sola palanca', 'Cada escalón es una prueba hecha con los datos de la app y de Clarion. Dos cambian la cifra; tres la confirman. Tocá un escalón para ver la prueba.')}
      <div class="graf"><h3>De la necesidad leída a la que hay que cubrir</h3><p class="sub">M USD para llegar a la caja mínima de ${m(cmin)} en el día de saldo mínimo hasta el 30/06/2027; foto del ${fd(D.foto)}.</p><div id="cu-g-casc" class="cu-g"></div>
        <p class="cu-pie">Fuente: caja multiescala (real de Clarion + caja por causa), cronograma de préstamos y mayor 2.1.01.04.001 de Clarion, plan de valor por unidad.</p></div>
      <div id="cu-val"></div>

      ${tit('El año anterior', 'La proyección no exagera los pagos: el faltante sale de la deuda que se cancela y de una caja que hoy arranca baja', '')}
      <div id="cu-aa-txt" class="cu-txt"></div>
      <div class="graf"><h3>Lo proyectado contra lo real de los mismos meses del año anterior</h3><p class="sub">M USD, ${fm(D.anio_anterior.meses[0])} a ${fm(D.anio_anterior.meses.at(-1))} contra los mismos meses de un año antes, por grupo.</p><div id="cu-g-aa" class="cu-g bajo"></div>
        <p class="cu-pie">${esc(D.anio_anterior.nota)}</p></div>

      ${tit('Por unidad', 'Las unidades generan caja; el faltante se arma en la central', 'Las filas de cobros y pagos se abren con claves medidas en el ERP: cada factura cobra en su fecha más sus días de cobro reales y paga a sus días de stock y de proveedor. Sueldos, impuestos, deuda e inversiones quedan en la central.')}
      <div class="cu-2"><div class="graf"><h3>Caja neta de cada unidad hasta junio</h3><p class="sub">M USD, ${fm(D.anio_anterior.meses[0])} a jun-27 proyectado; en gris, los mismos meses del año anterior. Tocá una unidad para abrirla por concepto y por mes.</p><div id="cu-g-uni" class="cu-g"></div></div>
        <div class="graf"><h3>Caja acumulada por unidad, mes a mes</h3><p class="sub">M USD acumulados desde diciembre de 2026, proyectado.</p><div id="cu-g-acum" class="cu-g"></div></div></div>
      <div class="graf"><h3>Caja de cada unidad, mes por mes</h3><p class="sub">USD. Real de jul a nov-26 (nov con proyección desde ${fd(D.ultimo_real)}) y proyectado de dic-26 a jun-27. Tocá un nombre para el detalle por concepto.</p><div class="cu-env" id="cu-t-uni"></div>
        <p class="cu-pie">${esc(D.claves_nota || '')}</p></div>
      <details style="margin:10px 0"><summary class="cu-l" style="cursor:pointer">De sucursal a unidad: cuánto de cada unidad vende cada sucursal</summary><div class="cu-env" id="cu-t-suc"></div></details>

      ${tit('La deuda', 'Vencen ' + m(D.deuda.en_horizonte) + ' antes de junio, no los ' + m(D.deuda.stock) + ' de todo el saldo', '')}
      <div class="cu-2"><div class="graf"><h3>Vencimientos de capital por mes</h3><p class="sub">M USD por fecha de vencimiento; cronograma validado contra el mayor de Clarion. Azul: se renueva en la proyección corregida.</p><div id="cu-g-vto" class="cu-g bajo"></div></div>
        <div class="graf"><h3>Préstamos que entraron y que se pagaron</h3><p class="sub">M USD por mes, últimos 24 meses (mayor 2.1.01.04.001).</p><div id="cu-g-dh" class="cu-g bajo"></div></div></div>

      ${tit('El plan', 'Con stock y cobro en meta, la caja vuelve sobre la mínima en ' + (y75.primer_mes_sobre_minima ? fm(y75.primer_mes_sobre_minima) : '–') + ' sin deuda nueva', 'Las palancas ya medidas en la app, por unidad, con responsable, fecha, caja de cada mes y EVA. Stock y cobro son capital que se libera: no cuestan intereses y suben el EVA por el cargo de capital que dejan de pagar.')}
      <div class="cu-ctl"><span class="cu-l">Ejecución</span><span class="cu-seg" id="cu-pct">${[['0', 'Sin plan'], ['50', '50 %'], ['75', '75 %'], ['100', '100 %']].map(([v, t]) => `<button data-v="${v}" class="${v === '75' ? 'on' : ''}">${t}</button>`).join('')}</span>
        <span class="cu-l">Deuda que vence</span><span class="cu-seg" id="cu-ren">${[['renovando', 'Se renueva'], ['sin_renovar', 'Se paga']].map(([v, t]) => `<button data-v="${v}" class="${v === 'renovando' ? 'on' : ''}">${t}</button>`).join('')}</span></div>
      <div id="cu-plan-cifras"></div>
      <div class="graf"><h3>Saldo de caja y bancos contra la caja mínima</h3><p class="sub">M USD por semana, jul-26 a jun-27: real hasta ${fd(D.ultimo_real)}; desde ahí, sin plan y con el plan al 50, 75 y 100 % (líneas renovadas).</p><div id="cu-g-saldo" class="cu-g alto"></div>
        <p class="cu-pie">La línea gris punteada es la caja mínima (${m(cmin)}). El tope del Director AyF (nivel 2) es ${m(D.tope_nivel2)}.</p></div>
      <div class="cu-2"><div class="graf"><h3>Caja que aporta el plan cada mes</h3><p class="sub">M USD por mes al 100 %, dic-26 a jun-27, por palanca.</p><div id="cu-g-pmes" class="cu-g"></div></div>
        <div class="graf"><h3>Caja a junio contra EVA de cada palanca</h3><p class="sub">Caja que llega antes del 30/06/2027 (M USD) y EVA por año (mil USD).</p><div id="cu-g-disp" class="cu-g"></div></div></div>
      <div class="graf"><h3>Las palancas, una por una</h3><p class="sub">USD. La caja anual es el capital que se libera en el año; la caja a junio es la parte que llega antes del 30/06/2027.</p><div class="cu-env" id="cu-t-plan"></div></div>
      <div id="cu-costo"></div>

      <div id="cu-seg"></div>
      ${tit('Cómo se armó', 'Lo que falta para cerrar la cifra', '')}
      <div class="cu-txt" id="cu-falta"></div>`;

    graficos(D);
    validacion(D, V);
    anioAnterior(D);
    unidades(D);
    deuda(D);
    let pct = '75', ren = 'renovando';
    const plan = () => planVista(D, pct, ren);
    $$('#cu-pct button').forEach(b => b.onclick = () => { $$('#cu-pct button').forEach(x => x.classList.toggle('on', x === b)); pct = b.dataset.v; plan(); });
    $$('#cu-ren button').forEach(b => b.onclick = () => { $$('#cu-ren button').forEach(x => x.classList.toggle('on', x === b)); ren = b.dataset.v; plan(); });
    plan();
    seguimiento(D);
    falta(D);
    $('#cu-ir-seg').onclick = e => { e.preventDefault(); $('#cu-seg').scrollIntoView({ behavior: 'smooth' }); };
  }

  function graficos(D) {
    const G = window.G; if (!G) return;
    const V = Object.fromEntries(D.validacion.map(v => [v.id, v]));
    const B = D.base, C = D.corregida, P = D.plan.escenarios['75'].renovando.desde_mes_proximo;
    const leida = 9.14e6, ren = V.deuda.efecto, fuente = leida - B.necesidad;
    const plan = C.necesidad - P.necesidad;
    const pasos = [
      { n: 'Leída por el CFO', v: leida / 1e6, total: true, color: AZUL2, tip: G.tTip('Necesidad leída por el CFO', [['Caja mínima', m(D.caja_minima)], ['Mínimo del motor causal (sólo bancos)', '−6,19 M al 14/06/2027'], ['Cuenta', '2,95 + 6,19 = 9,14 M']], 'Corrida #170 del CFO digital.'), id: 'fuente' },
      { n: 'Saldo validado (caja + bancos)', v: -fuente / 1e6, color: AZUL, tip: G.tTip('Saldo validado en lugar del motor sólo bancos', [['Cuenta', '9,14 − ' + m(B.necesidad) + ' = ' + m(fuente)]], V.fuente.lectura), id: 'fuente' },
      { n: 'Validada sin hacer nada', v: B.necesidad / 1e6, total: true, color: AZUL, tip: G.tTip('Necesidad validada', [['Día de saldo mínimo', fd(B.fecha_minimo)], ['Saldo', m(B.minimo)], ['Cuenta', m(D.caja_minima) + ' − (' + m(B.minimo) + ') = ' + m(B.necesidad)]]) },
      { n: 'Renovar préstamos con tasa', v: -(B.necesidad - C.necesidad) / 1e6, color: AZUL, tip: G.tTip('Renovar lo que vence', [['Préstamos con tasa que vencen antes de junio', m(ren)], ['Renovado en 12 meses', pc(D.deuda.ratio12)], ['Efecto en el día de saldo mínimo', m(B.necesidad - C.necesidad)]], V.deuda.lectura), id: 'deuda' },
      { n: 'Proveedores (1,987)', v: 0, color: GRIS, tip: G.tTip('Tendencia de proveedores', [['Efecto', '0']], V.proveedores.lectura), id: 'proveedores' },
      { n: '«No se cobra» y crédito', v: 0, color: GRIS, tip: G.tTip('Saldos que no se cobran', [['Efecto', '0']], V.no_se_cobra.lectura), id: 'no_se_cobra' },
      { n: 'Corregida', v: C.necesidad / 1e6, total: true, color: AZUL, tip: G.tTip('Necesidad corregida', [['Día de saldo mínimo', fd(C.fecha_minimo)], ['Saldo', m(C.minimo)], ['Cuenta', m(D.caja_minima) + ' − (' + m(C.minimo) + ') = ' + m(C.necesidad)]]) },
      { n: 'Plan al 75 %', v: -plan / 1e6, color: VERDE, tip: G.tTip('Plan al 75 % desde diciembre', [['Palancas a junio (100 %)', m(D.plan.a_junio_total)], ['Efecto en el día de saldo mínimo desde dic', m(plan)]], 'El día de saldo mínimo pasa a ser ' + fd(P.fecha_minimo) + ': diciembre, antes de que maduren stock y cobro.') },
      { n: 'Puente de diciembre', v: P.necesidad / 1e6, total: true, color: VERDE, tip: G.tTip('Lo que queda', [['Día de saldo mínimo desde diciembre', fd(P.fecha_minimo)], ['Saldo', m(P.minimo)], ['Cuenta', m(D.caja_minima) + ' − ' + m(P.minimo) + ' = ' + m(P.necesidad)]], 'Se cubre con descubierto o acuerdo de corto plazo; no hace falta un préstamo de 9,1 M.') }
    ];
    G.cascada('#cu-g-casc', pasos, { unidad: 'M', rot: 30, medida: 'Necesidad de financiamiento', periodo: 'día de saldo mínimo hasta jun-27',
      alClic: p => { const el = document.getElementById('cu-v-' + (p.id || '')); if (el) { el.scrollIntoView({ behavior: 'smooth', block: 'center' }); el.style.background = 'var(--grilla)'; setTimeout(() => el.style.background = '', 1400); } } });
  }

  function validacion(D, V) {
    const orden = ['fuente', 'deuda', 'proveedores', 'no_se_cobra', 'fotos'];
    $('#cu-val').innerHTML = orden.map(id => { const v = V[id]; return `<div class="cu-val" id="cu-v-${id}"><div class="vd">${esc(v.veredicto)}<small>${v.efecto ? 'efecto ' + ms(v.efecto) : 'sin efecto en la cifra'}</small></div>
      <div><div class="r">${esc(v.reparo)}</div><div class="p">${esc(v.prueba)}</div><div class="l">${esc(v.lectura)}</div></div></div>`; }).join('');
  }

  function anioAnterior(D) {
    const G = window.G, A = D.anio_anterior, aj = A.abr_jun;
    $('#cu-aa-txt').innerHTML = `<p>De abril a junio de 2026 la caja bajó apenas ${m(-aj.real_aa_neto)}; la proyección de abril a junio de 2027 baja ${m(-aj.proy_neto)}. La diferencia no está en la operación: el año pasado lo operativo dio ${ms(aj.real_aa_operativo)}, y la caja se sostuvo porque se rescataron ${m(aj.real_aa_inversiones)} de inversiones mientras se pagaban ${m(-aj.real_aa_deuda)} de préstamos. Este año la operación proyectada da ${ms(aj.proy_operativo)}, se pagan ${m(-aj.proy_deuda)} de deuda y no hay inversiones para rescatar del mismo tamaño (hoy ${m(D.plan.palancas.find(p => p.id === 'inversiones')?.caja_anual || 0)}).</p>`;
    const F = A.filas.filter(f => f.grupo !== 'inversiones' || f.real_aa_total);
    G.barras('#cu-g-aa', { cats: F.map(f => f.nombre), series: [
      { n: 'Proyectado dic-26 a jun-27', d: F.map(f => f.proy_total / 1e6), color: AZUL, tips: F.map(f => G.tTip(f.nombre, [['Proyectado', m(f.proy_total)], ['Año anterior', m(f.real_aa_total)], ['Diferencia', ms(f.proy_total - f.real_aa_total)]].concat(A.meses.map(mm => [fm(mm), k(f.proy[mm]) + ' / ' + k(f.real_aa[mm])])), 'Por mes: proyectado / año anterior.')) },
      { n: 'Real dic-25 a jun-26', tipo: 'ant', d: F.map(f => f.real_aa_total / 1e6), tips: F.map(f => G.tTip(f.nombre + ' · año anterior', [['Real', m(f.real_aa_total)]])) }] },
      { unidad: 'M', horizontal: true, etiq: 250, medida: 'Caja neta por grupo', periodo: '7 meses' });
  }

  function unidades(D) {
    const G = window.G, U = D.unidades, ult = D.ultimo_real.slice(0, 7);
    const meses = Object.keys(U[0].mes), proy = meses.filter(x => x > ult);
    G.barras('#cu-g-uni', { cats: U.map(u => u.nombre.split(' (')[0]), series: [
      { n: 'Proyectado dic-26 a jun-27', d: U.map(u => u.proy_a_junio / 1e6), colores: U.map(u => u.proy_a_junio < 0 ? NEG : AZUL),
        tips: U.map(u => G.tTip(u.nombre, [['Proyectado a junio', m(u.proy_a_junio)], ['Mismos meses del año anterior', u.aa_mismo_periodo == null ? 'sin clave' : m(u.aa_mismo_periodo)], ['Real jul a nov-26', m(u.real_ej27)]].concat(proy.map(mm => [fm(mm), k(u.mes[mm])])), 'Tocá para abrir por concepto.')) },
      { n: 'Año anterior', tipo: 'ant', d: U.map(u => u.aa_mismo_periodo == null ? null : u.aa_mismo_periodo / 1e6), tips: U.map(u => G.tTip(u.nombre + ' · año anterior', [['Real con la clave de ese año', u.aa_mismo_periodo == null ? '–' : m(u.aa_mismo_periodo)]])) }] },
      { unidad: 'M', horizontal: true, etiq: 120, medida: 'Caja neta', periodo: '', alClic: j => G.abrirDrill(U[j].nombre, nivelUnidad(D, U[j].unidad)) });
    G.lineas('#cu-g-acum', { x: proy.map(fm), series: U.map(u => ({ n: u.nombre.split(' (')[0], d: proy.map(mm => u.acum[mm] / 1e6), color: UCOL[u.unidad] })) },
      { unidad: 'M', cero: true, etiquetas: false, tip: i => G.tTip(fm(proy[i]), U.map(u => [u.nombre.split(' (')[0], m(u.acum[proy[i]])])), alClic: i => G.abrirDrill('Central · ' + fm(proy[i]), nivelUnidad(D, 'central')) });
    $('#cu-t-uni').innerHTML = `<table class="cu-t"><thead><tr><th class="izq">Unidad</th>${meses.map(mm => `<th>${fm(mm)}${mm > ult ? '<br><small>proy.</small>' : ''}</th>`).join('')}<th>Jul–nov real</th><th>Dic–jun proy.</th><th>Año ant.</th></tr></thead><tbody>
      ${U.map(u => `<tr><td class="izq clic" data-u="${u.unidad}">${esc(u.nombre.split(' (')[0])}</td>${meses.map(mm => `<td class="${u.mes[mm] < 0 ? 'neg' : ''}">${k(u.mes[mm])}</td>`).join('')}<td>${k(u.real_ej27)}</td><td class="${u.proy_a_junio < 0 ? 'neg' : ''}"><b>${k(u.proy_a_junio)}</b></td><td>${u.aa_mismo_periodo == null ? '–' : k(u.aa_mismo_periodo)}</td></tr>`).join('')}
      <tr class="tot"><td class="izq">Total (flujo de caja y bancos)</td>${meses.map(mm => { const t = U.reduce((a, u) => a + u.mes[mm], 0); return `<td class="${t < 0 ? 'neg' : ''}">${k(t)}</td>`; }).join('')}<td>${k(U.reduce((a, u) => a + u.real_ej27, 0))}</td><td>${k(U.reduce((a, u) => a + u.proy_a_junio, 0))}</td><td></td></tr></tbody></table>`;
    $$('#cu-t-uni td.clic').forEach(td => td.onclick = () => G.abrirDrill(td.textContent, nivelUnidad(D, td.dataset.u)));
    const S = D.mapeo_sucursales;
    $('#cu-t-suc').innerHTML = `<table class="cu-t"><thead><tr><th class="izq">Sucursal</th><th>Ventas 12 m</th><th>Fito</th><th>Fert</th><th>Semillas</th><th>Varios</th><th>Comb.</th></tr></thead><tbody>
      ${S.map(s => `<tr><td class="izq">${esc(s.sucursal)}</td><td>${m(s.ventas_12m)}</td>${['fito', 'fert', 'sem', 'var', 'comb'].map(u => `<td>${s.participacion[u] ? pc(s.participacion[u]) : '–'}</td>`).join('')}</tr>`).join('')}</tbody></table>
      <p class="cu-pie">Ventas de ${fm(D.mapeo_desde)} a los 12 meses cerrados (ERP, facturas y notas de crédito). Sólo la sucursal de combustibles vende una sola unidad: las demás venden las cuatro de insumos, por eso el flujo por sucursal no alcanza para leer las unidades y el reparto se hace por factura.</p>`;
  }

  function deuda(D) {
    const G = window.G, De = D.deuda, ren = new Set(De.renovables.map(x => x.acreedor + x.vto));
    const I = De.instrumentos.filter(x => x.vto > D.ultimo_real).sort((a, b) => a.vto.localeCompare(b.vto));
    G.barras('#cu-g-vto', { cats: I.map(x => x.acreedor + ' · ' + fd(x.vto)), series: [{ n: 'Capital que vence', d: I.map(x => x.usd / 1e6),
      colores: I.map(x => x.vto > '2027-06-30' ? AZUL3 : ren.has(x.acreedor + x.vto) ? AZUL : AZUL2),
      tips: I.map(x => G.tTip(x.acreedor + ' · ' + x.instrumento, [['Capital', m(x.usd)], ['Tasa', pc(x.tasa, 2)], ['Vence', fd(x.vto)], ['Interés al vencimiento', k(x.interes_al_vto)], ['En la corregida', x.vto > '2027-06-30' ? 'vence después de junio' : ren.has(x.acreedor + x.vto) ? 'se renueva' : 'se paga']], (x.supuesto || x.fuente || ''))) }] },
      { unidad: 'M', horizontal: true, etiq: 200, medida: 'Capital por vencimiento', periodo: '' });
    const H = De.historia;
    G.barras('#cu-g-dh', { cats: H.map(h => h.mes), series: [
      { n: 'Préstamos nuevos', d: H.map(h => h.altas / 1e6), color: AZUL, tips: H.map(h => G.tTip(fm(h.mes), [['Entraron', m(h.altas)], ['Se pagaron', m(h.pagos)], ['Neto', ms(h.altas - h.pagos)]])) },
      { n: 'Pagos de capital', d: H.map(h => -h.pagos / 1e6), color: AZUL2, tips: H.map(h => G.tTip(fm(h.mes), [['Se pagaron', m(h.pagos)], ['Entraron', m(h.altas)]])) }] },
      { unidad: 'M', sinHor: true, medida: `Últimos 12 meses: entraron ${m(De.altas12)} y se pagaron ${m(De.pagos12)} (renovado ${pc(De.ratio12)})`, periodo: '' });
  }

  function planVista(D, pct, ren) {
    const G = window.G, E = D.plan.escenarios, X = E[pct][ren], Y = X.desde_mes_proximo, cmin = D.caja_minima;
    $('#cu-plan-cifras').innerHTML = `<div class="cu-cifras">
      <div class="cu-cifra"><div class="n">Saldo mínimo desde diciembre</div><div class="v ${Y.necesidad <= 0 ? 'esp' : ''}">${m(Y.minimo)}</div><div class="d">${fd(Y.fecha_minimo)}</div></div>
      <div class="cu-cifra"><div class="n">Falta para la caja mínima</div><div class="v ${pct !== '0' ? 'esp' : ''}">${m(Y.necesidad)}</div><div class="d">${Y.necesidad > D.tope_nivel2 ? 'supera el tope de ' + m(D.tope_nivel2) + ': va al Directorio' : 'dentro del tope de ' + m(D.tope_nivel2) + ' del Director AyF'}</div></div>
      <div class="cu-cifra"><div class="n">Sobre la mínima desde</div><div class="v">${Y.primer_mes_sobre_minima ? fm(Y.primer_mes_sobre_minima) : 'nunca'}</div><div class="d">${X.dias_bajo_minimo} días debajo hasta junio</div></div>
      <div class="cu-cifra"><div class="n">Costo de cubrir lo que falta</div><div class="v">${kc(X.costo_descubierto)}</div><div class="d">USD con descubierto al ${pc(D.tasas.descubierto, 2)} TNA, día por día</div></div></div>`;
    const S = D.serie, cl = S.map(s => s.d);
    const corte = S.findIndex(s => !s.real);
    const ser = [
      { n: 'Real', d: S.map((s, i) => s.real || i === corte ? (ren === 'renovando' ? s.corregida : s.base) / 1e6 : null), color: '#1D1D1B', ancho: 2.4 },
      { n: 'Sin plan', d: S.map((s, i) => i >= corte ? (ren === 'renovando' ? s.corregida : s.base) / 1e6 : null), color: AZUL2, punteada: true },
      { n: 'Plan 50 %', d: S.map((s, i) => i >= corte ? s.plan50 / 1e6 : null), color: AZUL3 },
      { n: 'Plan 75 %', d: S.map((s, i) => i >= corte ? s.plan75 / 1e6 : null), color: AZUL },
      { n: 'Plan 100 %', d: S.map((s, i) => i >= corte ? s.plan100 / 1e6 : null), color: VERDE },
      { n: 'Caja mínima', d: S.map(() => cmin / 1e6), color: GRIS, punteada: true, ancho: 1.2, sinEtiqueta: false }];
    if (ren === 'sin_renovar') ser.splice(2, 3);    // la serie semanal del plan está calculada con las líneas renovadas
    G.lineas('#cu-g-saldo', { x: cl, series: ser }, { unidad: 'M', cero: true, xFmt: d => d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(2, 4), sinHor: true,
      tip: i => { const s = S[i]; return G.tTip(fd(s.d), [[s.real ? 'Real' : 'Sin plan (renovando)', m(s.corregida)], s.real ? null : ['Sin plan ni renovación', m(s.base)], s.real ? null : ['Plan 50 %', m(s.plan50)], s.real ? null : ['Plan 75 %', m(s.plan75)], s.real ? null : ['Plan 100 %', m(s.plan100)], ['Caja mínima', m(cmin)], ['Falta con el plan al 75 %', s.real ? '–' : m(Math.max(0, cmin - s.plan75))]].filter(Boolean), s.real ? 'Saldo real de caja y bancos (Clarion).' : 'Saldo proyectado + aporte acumulado de las palancas a esa fecha.'); },
      alClic: i => { const s = S[i]; G.abrirDrill('Caja de ' + fm(s.d.slice(0, 7)), nivelUnidad(D, 'central')); } });
    const PL = D.plan.palancas.filter(p => p.en_plan), meses = D.plan.meses;
    G.barras('#cu-g-pmes', { cats: meses, series: PL.map((p, j) => ({ n: p.nombre.split(':')[0], apilado: true, color: [AZUL, AZUL2, AZUL3, '#3F6E9E', VERDE, '#5C5C5C', '#8C8C8C', '#B5B5B5'][j % 8],
      d: meses.map(mm => (p.caja_mes[mm] || 0) / 1e6), tips: meses.map(mm => G.tTip(p.nombre + ' · ' + fm(mm), [['Caja del mes (100 %)', k(p.caja_mes[mm] || 0)], ['Responsable', p.responsable]], p.supuesto)) })) },
      { unidad: 'M', sinHor: true, medida: 'Caja del plan', periodo: 'dic-26 a jun-27' });
    const T = D.plan.palancas;
    G.dispersion('#cu-g-disp', { puntos: T.map(p => ({ x: p.caja_a_junio / 1e6, y: p.eva / 1e3, n: p.nombre.split(':')[0] + (p.tipo === 'stock' ? ' (stock)' : p.tipo === 'cobro' ? ' (cobro)' : ''), color: p.en_plan ? (p.tipo === 'stock' || p.tipo === 'cobro' ? AZUL : AZUL2) : GRIS, r: 8 + Math.sqrt(Math.abs(p.caja_anual) / 1e5) * 2 })) },
      { ux: 'M', uy: 'n', etiquetas: true, rotular: 8 });
    const sel = window.echarts && echarts.getInstanceByDom($('#cu-g-disp'));
    if (sel) sel.setOption({ tooltip: { formatter: x => { const p = T[x.dataIndex]; return G.tTip(p.nombre, [['Caja a junio', m(p.caja_a_junio)], ['Caja anual', m(p.caja_anual)], ['EVA por año', k(p.eva)], ['Cuenta del EVA', p.tipo === 'stock' || p.tipo === 'cobro' ? 'WACC × capital liberado (plan de valor)' : 'ahorro × (1 − 35 %)']], p.evidencia); } } });
    const f = Number(pct) / 100;
    $('#cu-t-plan').innerHTML = `<table class="cu-t"><thead><tr><th class="izq">Palanca</th><th class="izq">Unidad</th><th class="izq">Responsable y fecha</th><th>Caja anual</th><th>Caja a junio</th>${meses.map(mm => `<th>${fm(mm)}</th>`).join('')}<th>EVA/año</th></tr></thead><tbody>
      ${T.map(p => `<tr><td class="izq"><b>${esc(p.nombre)}</b><br><small>${esc(p.accion)}</small>${p.en_plan ? '' : '<br><span class="rev">A confirmar: fuera de la captura</span>'}</td><td class="izq">${esc(nomU(p.unidad))}</td><td class="izq"><small>${esc(p.responsable)}<br>${esc(p.fecha)}</small></td><td>${k(p.caja_anual)}</td><td class="esp">${k(p.caja_a_junio * (p.fijo ? 1 : f))}</td>${meses.map(mm => `<td>${p.caja_mes[mm] ? k(p.caja_mes[mm] * (p.fijo ? 1 : f)) : ''}</td>`).join('')}<td>${k(p.eva)}</td></tr>`).join('')}
      <tr class="tot meta"><td class="izq" colspan="3">Plan al ${pct} % (sin la palanca a confirmar)</td><td>${k(D.plan.anual_stock_cobro)}<br><small>stock + cobro</small></td><td>${k(T.filter(p => p.en_plan).reduce((a, p) => a + p.caja_a_junio * (p.fijo ? 1 : f), 0))}</td>${meses.map(mm => `<td>${k(T.filter(p => p.en_plan).reduce((a, p) => a + (p.caja_mes[mm] || 0) * (p.fijo ? 1 : f), 0))}</td>`).join('')}<td>${k(T.filter(p => p.en_plan).reduce((a, p) => a + p.eva, 0))}</td></tr></tbody></table>
      <p class="cu-pie">El rescate de inversiones entra entero en todos los escenarios (ya existe). La lectura del CFO (12,06 M de stock y cobro contra 9,14) mezclaba el capital del año con la caja de junio: antes del 30/06/2027 llega ${m(T.filter(p => p.tipo === 'stock' || p.tipo === 'cobro').reduce((a, p) => a + p.caja_a_junio, 0))}.</p>`;
    const Z = E['0'][ren];
    $('#cu-costo').innerHTML = `<div class="cu-rec ale"><b class="t">Costo de no hacerlo</b>Sin plan ${ren === 'renovando' ? 'y renovando las líneas' : 'ni renovación'}, faltan ${m(Z.necesidad)} el ${fd(Z.fecha_minimo)} y la caja pasa ${Z.dias_bajo_minimo} días debajo de la mínima. Cubrirlo con descubierto al ${pc(D.tasas.descubierto, 2)} TNA cuesta ${kc(Z.costo_descubierto)} USD hasta junio; con descuento de cheques al ${pc(D.tasas.documentos, 1)}, ${kc(Z.costo_descubierto * D.tasas.documentos / D.tasas.descubierto)}. ${Z.necesidad > D.tope_nivel2 ? 'Supera el tope de ' + m(D.tope_nivel2) + ' del Director AyF: va al Directorio.' : 'Queda dentro del tope de ' + m(D.tope_nivel2) + ' del Director AyF.'}</div>`;
  }
  const nomU = u => ({ fito: 'Fitosanitarios', fert: 'Fertilizantes', sem: 'Semillas', var: 'Varios', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios', central: 'Central' }[u] || u);

  function seguimiento(D) {
    const S = D.seguimiento, C = S.comparaciones || [];
    const el = $('#cu-seg');
    if (!C.length) { el.innerHTML = tit('Real contra estimado', 'Todavía no hay días reales después de la última proyección congelada', S.regla); return; }
    let sel = C.length - 1;
    const pinta = () => {
      const c = C[sel], G = window.G;
      el.innerHTML = tit('Real contra estimado', c.a_revisar.length ? `Desde la foto del ${fd(c.foto)}, ${c.a_revisar.length} familias se desviaron más del 15 %` : `Desde la foto del ${fd(c.foto)}, lo real va como se estimó`, S.regla) +
        `<div class="cu-ctl"><span class="cu-l">Proyección congelada</span><span class="cu-seg" id="cu-cong">${C.map((x, i) => `<button data-i="${i}" class="${i === sel ? 'on' : ''}">${fd(x.foto)}${x.viernes ? ' (viernes)' : ''}</button>`).join('')}</span>
          <span style="font-size:12.5px;color:var(--tinta2)">Real del ${fd(c.desde)} al ${fd(c.hasta)} (${c.n_dias} días). Viernes congelados: ${S.congeladas_viernes.map(fd).join(', ') || '–'}; el próximo se compara cuando haya días reales después.</span></div>
        <div class="cu-2"><div class="graf"><h3>Por familia: estimado y real</h3><p class="sub">M USD del ${fd(c.desde)} al ${fd(c.hasta)}. En rojo oscuro, las que van a revisión.</p><div id="cu-g-seg" class="cu-g"></div></div>
          <div class="graf"><h3>Por unidad</h3><p class="sub">M USD, mismos días; la clave de reparto es la misma en lo estimado y en lo real.</p><div id="cu-g-segu" class="cu-g"></div></div></div>
        <div class="cu-env"><table class="cu-t"><thead><tr><th class="izq">Familia</th><th>Estimado</th><th>Real</th><th>Desvío</th><th>%</th><th class="izq">Estado</th></tr></thead><tbody>
        ${c.familias.filter(f => f.est || f.real).map(f => `<tr><td class="izq">${esc(f.nombre)}</td><td>${k(f.est)}</td><td>${k(f.real)}</td><td class="${f.desvio < 0 ? 'neg' : ''}">${k(f.desvio)}</td><td>${f.desvio_pct == null ? '–' : pc(f.desvio_pct)}</td><td class="izq">${f.revisar ? '<span class="rev">A revisión</span>' : '<span class="ok">En rango</span>'}</td></tr>`).join('')}
        <tr class="tot"><td class="izq">Neto</td><td>${k(c.neto_est)}</td><td>${k(c.neto_real)}</td><td>${k(c.desvio)}</td><td></td><td></td></tr></tbody></table></div>
        <p class="cu-pie">Deuda en la congelada: ${esc(c.deuda || '–')}. Origen: ${esc(c.origen || '–')}. Lo real es el mayor de caja y bancos de Clarion por familia de la contrapartida.</p>`;
      $$('#cu-cong button').forEach(b => b.onclick = () => { sel = +b.dataset.i; pinta(); });
      const F = c.familias.filter(f => f.est || f.real);
      G.barras('#cu-g-seg', { cats: F.map(f => f.nombre.split(' (')[0]), series: [
        { n: 'Estimado', tipo: 'ppto', d: F.map(f => f.est / 1e6), tips: F.map(f => G.tTip(f.nombre, [['Estimado', k(f.est)], ['Real', k(f.real)], ['Desvío', k(f.desvio) + (f.desvio_pct == null ? '' : ' (' + pc(f.desvio_pct) + ')')], ['Regla', '> 15 % y > 50 mil → revisión']])) },
        { n: 'Real', d: F.map(f => f.real / 1e6), colores: F.map(f => f.revisar ? NEG : AZUL), tips: F.map(f => G.tTip(f.nombre, [['Real', k(f.real)], ['Estimado', k(f.est)], ['Desvío', k(f.desvio)]], 'Tocá para ver los comprobantes del mes.')) }] },
        { unidad: 'M', horizontal: true, etiq: 150, medida: 'Caja por familia', periodo: '', alClic: j => { const fid = { cobranzas: 'cob_insumos', valores: 'chq_terceros', proveedores: 'prov_otros', granos: 'gra_pagar', sueldos: 'sueldos', impuestos: 'imp_iva', gastos: 'gastos', deuda: 'fin_capital', otros: 'otros' }[F[j].familia]; if (fid) G.abrirDrill(F[j].nombre, nivelDetalle(fid, c.hasta.slice(0, 7), null, F[j].nombre)); } });
      const Un = (c.unidades || []).filter(u => u.est || u.real);
      G.barras('#cu-g-segu', { cats: Un.map(u => nomU(u.unidad)), series: [
        { n: 'Estimado', tipo: 'ppto', d: Un.map(u => u.est / 1e6), tips: Un.map(u => G.tTip(u.nombre, [['Estimado', k(u.est)], ['Real', k(u.real)], ['Desvío', k(u.desvio)]])) },
        { n: 'Real', d: Un.map(u => u.real / 1e6), colores: Un.map(u => u.revisar ? NEG : AZUL), tips: Un.map(u => G.tTip(u.nombre, [['Real', k(u.real)], ['Estimado', k(u.est)], ['Desvío', k(u.desvio) + (u.desvio_pct == null ? '' : ' (' + pc(u.desvio_pct) + ')')]])) }] },
        { unidad: 'M', horizontal: true, etiq: 110, medida: 'Caja por unidad', periodo: '', alClic: j => G.abrirDrill(nomU(Un[j].unidad), nivelUnidad(D, Un[j].unidad)) });
    };
    pinta();
  }

  function falta(D) {
    $('#cu-falta').innerHTML = `<p><b>Cómo se armó.</b> La base es la caja multiescala de la app (foto del ${fd(D.foto)}, real de Clarion hasta el ${fd(D.ultimo_real)}). La deuda sale del cronograma validado contra el mayor de préstamos; la historia de altas y pagos, de Clarion. Las unidades se abren con las facturas del ERP del mismo mes del año anterior. Las palancas son las del plan de valor (stock al cuartil favorable y cobro a la mediana en los clientes con EVA negativo, por unidad), más el rescate de inversiones y lo de Corteva.</p>
      <p><b>Lo que falta.</b> Confirmar con Compras si los pagos puntuales del último año (Corteva 2,13 M en octubre) fueron adelantos: si lo fueron, el plan suma ${m(D.plan.a_confirmar)} más antes de junio. Confirmar con los bancos la renovación de Nación, Santander y Francés antes de diciembre. El vencimiento de Supervielle no está cargado en la base: la proyección supone 12 meses (vence después de junio).</p>
      <p class="cu-pie">Generado ${esc(D.generado.replace('T', ' '))} en ${nf(D.segundos, 0)} s. <a href="#" id="cu-rehacer">Recalcular ahora</a>.</p>`;
    $('#cu-rehacer').onclick = async e => { e.preventDefault(); e.target.textContent = 'Recalculando…'; try { await api('/api/pentagono/caja-unidades?forzar=1'); location.reload(); } catch (x) { e.target.textContent = 'Error: ' + x.message; } };
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['caja-unidades', 'Caja por unidad: ¿financiar 9,1 M?', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Caja', [['caja-unidades', 'Caja por unidad: ¿financiar 9,1 M?']]]);
})();
