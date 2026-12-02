/* Tablero de la Dirección · Por qué cambia el ROIC repetible.
   Un ejercicio contra otro (el anterior, el mejor o cualquiera): el árbol del ROIC (margen × rotación) con cajas y flechas,
   el puente exacto de la variación, el mapa margen × rotación de todos los ejercicios, el mapa de calor de todas las variaciones,
   los negocios (desde EJ23) y, para lo no repetible, la macro que lo explica y cómo cubrirse.
   Datos: /api/pentagono/porque (pentagono/porque.py). Registro: window.RUTAS_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const VERDE = '#2B8A3E', ROJO = '#C8102E', AZUL = '#1F4E79', GRIS = '#6E6E6E', TINTA = '#121212', PAPEL = '#FFFFFF';
  const CORTO = { 'Margen insumos a reposición': 'Margen de insumos', 'Margen granos': 'Margen de granos', 'Servicios y bonificaciones': 'Servicios y bonificaciones',
    'Estructura (TC real de EJ26)': 'Gastos de estructura', 'Financiación de proveedores': 'Financiación de proveedores',
    'Provisión de rebates al cierre': 'Provisión de rebates', 'K:credito': 'Crédito a clientes', 'K:inventario': 'Stock', 'K:bienes_uso': 'Bienes de uso', 'K:caja_otros': 'Caja y otros del giro', 'K:proveedores': 'Proveedores sin costo' };
  const QUE = {   // qué lo mueve y qué palanca lo repite
    'Margen insumos a reposición': 'precio contra costo de reposición y mezcla de productos; palanca: cotizador con piso a reposición',
    'Margen granos': 'comisión y diferencia de compraventa de granos; palanca: originar con margen, no con volumen',
    'Servicios y bonificaciones': 'rebates de proveedores (negociación anual por volumen) y servicios cobrados; palanca: negociar el rebate y cobrar el servicio',
    'Estructura (TC real de EJ26)': 'gasto de operar a dólar real; palanca: que la estructura no crezca más que la venta',
    'Financiación de proveedores': 'interés implícito en el plazo de los proveedores; sube con las tasas en dólares y con el saldo con costo',
    'K:credito': 'cuenta corriente + cheques de clientes por vencer (en cartera, endosados o descontados); palanca: cobrar en plazo, crédito por calificación',
    'K:inventario': 'días de stock; palanca: comprar contra demanda, no por bonificación de volumen',
    'K:bienes_uso': 'inversión fija sobre la venta', 'K:caja_otros': 'un mes de estructura, IVA y otros activos del giro, menos deudas fiscales',
    'K:proveedores': 'proveedores sin costo, tasa 0 y cheques endosados: financian el ciclo (más días = más financiación, resta capital)' };
  const UN = { ins: 'Insumos', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios' };
  const leerLS = k => { try { return localStorage.getItem('pq-' + k); } catch (e) { return null; } };
  const guardar = (k, v) => { try { localStorage.setItem('pq-' + k, v); } catch (e) { } };

  function estilos() {
    if ($('#pq-estilos')) return;
    const s = document.createElement('style'); s.id = 'pq-estilos';
    s.textContent = `
.pq-ejes{display:flex;gap:4px;align-items:flex-end;margin:14px 0 6px;overflow-x:auto;padding-bottom:4px}
.pq-ej{flex:1 0 58px;border:1px solid var(--regla,#D9D9D9);background:#fff;cursor:pointer;padding:6px 4px 5px;text-align:center;font:600 11.5px/1.2 var(--sans);color:var(--tinta2);transition:all .15s}
.pq-ej .b{height:46px;margin-bottom:4px;position:relative}
.pq-ej .b i{position:absolute;left:50%;width:18px;transform:translateX(-50%)}
.pq-ej .b .cero{position:absolute;left:4px;right:4px;border-top:1px solid #9A9A9A}
.pq-ej .v{font-weight:500;font-size:11px;color:var(--gris)}
.pq-ej:hover{border-color:var(--tinta)}
.pq-ej.on{border:2px solid var(--tinta);background:#F7F5F0}
.pq-ej.cmp{border:2px dashed ${AZUL}}
.pq-ctrl{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;font-size:12.5px;margin:8px 0 4px}
.pq-ctrl .l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600}
.pq-seg{display:inline-flex;border:1px solid var(--tinta)}
.pq-seg button{border:0;background:#fff;padding:5px 11px;font:500 12px var(--sans);cursor:pointer;color:var(--tinta)}
.pq-seg button.on{background:var(--tinta);color:#fff}
.pq-tarjetas{display:grid;grid-template-columns:repeat(3,1fr);gap:0;border-top:2px solid var(--tinta);margin:16px 0 6px}
.pq-tar{padding:12px 16px 14px;border-right:1px solid var(--grilla)}
.pq-tar:last-child{border-right:0}
.pq-tar .n{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.pq-tar .v{font:700 30px/1.1 var(--serif);margin:4px 0}
.pq-tar .d{font-size:12.5px;color:var(--tinta2);line-height:1.45}
@media(max-width:900px){.pq-tarjetas{grid-template-columns:1fr}.pq-tar{border-right:0;border-bottom:1px solid var(--grilla)}}
.pq-arbol{width:100%;height:auto;display:block}
.pq-arbol .caja{cursor:default}
.pq-calor{border-collapse:collapse;font-size:12px;width:100%}
.pq-calor th{font:600 11px var(--sans);text-align:right;padding:6px 6px;border-bottom:1px solid var(--tinta);white-space:nowrap;cursor:pointer}
.pq-calor th:first-child,.pq-calor td:first-child{text-align:left;white-space:nowrap}
.pq-calor td{padding:6px 6px;text-align:right;border-bottom:1px solid #F0F0F0;font-variant-numeric:tabular-nums}
.pq-calor tr.g td{font-weight:700;border-top:1px solid var(--tinta);background:#FAF8F3}
.pq-calor th.on{background:var(--tinta);color:#fff}
.pq-lectura{border-left:3px solid var(--roja,#E3120B);padding:10px 16px;margin:14px 0;background:#FBFAF7;font-size:14px;line-height:1.6;max-width:980px}
.pq-lectura b{color:var(--tinta)}
.pq-cob{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:10px}
.pq-cob>div{border-top:2px solid var(--tinta);padding:10px 2px}
.pq-cob h4{font:700 16px/1.2 var(--serif);margin:2px 0 6px}
.pq-cob p{font-size:12.8px;line-height:1.5;margin:4px 0;color:var(--tinta2)}
.pq-cob .t{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris);margin-top:8px}
@media(max-width:1000px){.pq-cob{grid-template-columns:1fr}}
.pq-sel{display:flex;gap:16px;flex-wrap:wrap;align-items:center;font-size:12.5px;margin:6px 0}
`;
    document.head.appendChild(s);
  }

  const fx = { p: v => v == null || !isFinite(v) ? '–' : (v * 100).toLocaleString('es-AR', { maximumFractionDigits: 1, minimumFractionDigits: 1 }) + ' %',
    pp: v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v * 100).toLocaleString('es-AR', { maximumFractionDigits: 1, minimumFractionDigits: 1 }) + ' pp',
    x: v => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: 2, minimumFractionDigits: 2 }) + ' x',
    d: v => v == null || !isFinite(v) ? '–' : Math.round(v).toLocaleString('es-AR') + ' días',
    m: v => v == null || !isFinite(v) ? '–' : 'USD ' + v.toLocaleString('es-AR', { maximumFractionDigits: Math.abs(v) >= 10 ? 1 : 2, minimumFractionDigits: Math.abs(v) >= 10 ? 1 : 2 }) + ' M',
    r: v => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: 2, minimumFractionDigits: 2 }) };
  const flecha = (v, bueno) => v == null || Math.abs(v) < 1e-9 ? '' : `<span style="color:${(bueno == null ? v > 0 : bueno) ? VERDE : ROJO}">${v > 0 ? '▲' : '▼'}</span>`;
  const colorEf = (v, tope = 0.04) => { if (v == null || !isFinite(v)) return 'transparent'; const a = Math.min(Math.abs(v) / tope, 1) * 0.78 + 0.04; return v >= 0 ? `rgba(43,138,62,${a})` : `rgba(200,16,46,${a})`; };
  const tintaEf = (v, tope = 0.04) => Math.abs(v || 0) / tope > 0.55 ? '#fff' : TINTA;

  // ======================================================================= vista
  async function vista(app, ctx) {
    estilos();
    const { api, cache, encab, kpi, graf, esc } = ctx, G = window.G;
    app.innerHTML = '<div class="cargando">Armando el árbol del ROIC de cada ejercicio…</div>';
    let D;
    try { D = await cache('porque', () => api('/api/pentagono/porque')); }
    catch (e) { app.innerHTML = `<p class="nota">No se pudo leer el análisis: ${esc(e.message || e)}</p>`; return; }
    const { S: SS, desdeHor, horTxt, ej: ejDe, sumaMes } = ctx;
    // Mes y Ver del Tablero: ejercicios cerrados a ese mes y dentro del horizonte; «12 meses» sólo si el mes elegido es el último medido
    const ej0 = SS && SS.mes && SS.hor !== 'serie' && desdeHor ? ejDe(desdeHor()) : 0;
    const FIL0 = D.filas.filter(f => !SS || !SS.mes || (f.clave === '12m' ? SS.mes >= f.ym : f.ym <= SS.mes && f.ej >= ej0));
    // el ejercicio en curso todavía no cerró: se agrega el último cerrado a ese mes como base de comparación
    if (!FIL0.some(f => f.clave !== '12m')) { const ce = D.filas.filter(f => f.clave !== '12m' && (!SS || !SS.mes || f.ym <= SS.mes)).pop(); if (ce) FIL0.unshift(ce); }
    const T = D.t, REP = D.rep, NOREP = D.norep, FIL = FIL0.length ? FIL0 : D.filas, BY = Object.fromEntries(FIL.map(f => [f.clave, f]));
    const CER = FIL.filter(f => f.clave !== '12m');
    let sel = leerLS('sel'); if (!BY[sel]) sel = BY.EJ23 ? 'EJ23' : FIL[FIL.length - 1].clave;
    let modo = leerLS('modo') || 'ant', otro = leerLS('otro') || D.mejor;
    const roicR = f => (1 - T) * f.margen_rep * f.rotacion;

    app.innerHTML = `${encab('Por qué pasó · Rentabilidad', 'Por qué cambia el ROIC repetible', 'El ROIC repetible es lo que DESAB rinde por su operación, sin la macro. Se arma con dos cosas: cuánto deja cada dólar vendido (margen) y cuántas veces se vende el capital en el año (rotación). Elegí un ejercicio y contra qué compararlo: el árbol, el puente y los negocios muestran qué cambió y cuánto pesó cada causa.')}
      <div class="pq-ctrl"><span class="l">Ejercicio</span><span class="nota">Tocá una columna; la barra es su ROIC repetible.${horTxt ? ' Horizonte: ' + esc(horTxt()) + ' (se cambia arriba, en «Ver»).' : ''}${SS && SS.mes && D.filas.some(f => f.clave === '12m' && f.ym > SS.mes) ? ' Los 12 meses móviles se miden al último mes cerrado; a ' + esc(G.F.mesL(SS.mes)) + ' se ven los ejercicios cerrados a ese mes.' : ''}</span></div>
      <div class="pq-ejes" id="pq-ejes"></div>
      <div class="pq-ctrl"><span class="l">Comparar contra</span><span class="pq-seg" id="pq-modo">
        <button data-v="ant">el ejercicio anterior</button><button data-v="mejor">el mejor ejercicio (${D.mejor})</button><button data-v="otro">otro</button></span>
        <select id="pq-otro" style="display:none">${CER.map(f => `<option value="${f.clave}">${f.clave}</option>`).join('')}</select></div>
      <div id="pq-kpi"></div>
      <div class="pq-tarjetas" id="pq-tar"></div>
      <div class="pq-lectura" id="pq-lect"></div>
      <p class="nota" style="margin:6px 0 0">La <b>provisión de rebates al cierre</b> (lo que se provisiona a fin de mes y se revierte al mes siguiente) se trata como <b>no repetible</b>: es calendario, no un rebate ganado. Desde junio de 2018, primera provisión registrada. Pesó +2,05 M en EJ23, +1,94 M en EJ18 y −1,09 M en EJ26.</p>
      <div class="regla-roja"></div><div class="sobre">El árbol del ROIC repetible</div>
      <h2 class="tit2" style="margin-top:0" id="pq-atit">Qué cambió, rama por rama</h2>
      <p class="lead">ROIC repetible = (1 − 35 %) × margen repetible × rotación. Cada hoja muestra su valor en los dos ejercicios y, a la derecha, cuántos puntos de ROIC movió. Las hojas de margen están en % de la venta; las de capital, en días de venta. La suma de las barras es la variación del ROIC, exacta.</p>
      <div id="pq-arbol"></div>
      <div class="rejilla r12" style="margin-top:18px">
        ${graf('pq-puente', 'El puente, de un ejercicio al otro', 'Puntos de ROIC repetible que aporta cada causa; verde suma, rojo resta', 'Fuente: Pentágono del Valor (serie mensual conciliada con el anual oficial)', 'alto')}
        ${graf('pq-mapa', 'Margen × rotación: todos los ejercicios', 'Cada punto es un ejercicio; las curvas unen las combinaciones que dan el mismo ROIC', 'Margen repetible después de impuesto contra rotación del capital', 'alto')}
      </div>
      <div class="regla-roja"></div><div class="sobre">Todos los ejercicios a golpe de vista</div>
      <h2 class="tit2" style="margin-top:0">Qué movió el ROIC repetible cada año</h2>
      <p class="lead">Cada columna es la variación contra el ejercicio anterior, en puntos de ROIC. Verde: la causa subió el ROIC; rojo: lo bajó; cuanto más intenso, más pesó. Tocá una columna para abrir ese ejercicio arriba.</p>
      <div class="tabla-env" id="pq-calor"></div>
      ${graf('pq-evol', 'Margen y ROIC repetible por ejercicio', 'Barra: lo que deja cada dólar vendido. Línea negra: el ROIC, que es la barra multiplicada por la rotación. Donde la línea queda muy por encima de la barra, rotó mucho el capital', '', 'alto')}
      <div id="pq-neg"></div>
      <div class="regla-roja"></div><div class="sobre">Lo no repetible</div>
      <h2 class="tit2" style="margin-top:0">Qué de la macro explica lo que no se repite</h2>
      <p class="lead">Las cuatro rentas de la macro (tenencia de stock, remedición en pesos, intereses en pesos y licuación de la estructura), en % de la venta, junto a las variables de cada ejercicio: tipo de cambio, inflación, tasas locales y de EE. UU., riesgo país, precios de los granos, actividad y empleo del agro y la cosecha.</p>
      <div class="tabla-env" id="pq-macro"></div>
      <h3 class="tit2" style="font-size:21px">Qué variable mueve cada renta</h3>
      <p class="lead">Flechas de cada variable a cada renta: verde, se mueven juntas; roja, en sentido contrario; el grosor es la fuerza de la relación (correlación de 13 ejercicios: es una pista, no una ley). Se dibujan las de |r| ≥ 0,40. Tocá una renta para ver sólo sus flechas.</p>
      <div id="pq-mec"></div>
      <div class="pq-sel">Ver el detalle: <select id="pq-sv">${D.variables.map(v => `<option value="${v[0]}">${esc(v[1])}</option>`).join('')}</select> contra
        <select id="pq-sc">${NOREP.concat(['norep_total', 'rep_total']).map(k => `<option value="${esc(k)}">${esc(k === 'norep_total' ? 'Todo lo no repetible' : k === 'rep_total' ? 'Margen repetible (control)' : k)}</option>`).join('')}</select></div>
      ${graf('pq-disp', '', '', 'Fuentes: INDEC (EMAE, IPC), SIPA, Ministerio de Agricultura, BCRA, BNA, JP Morgan (EMBI), FRED (Fed, CPI, precios FMI)', 'alto')}
      <div class="regla-roja"></div><div class="sobre">Cómo cubrirse</div>
      <h2 class="tit2" style="margin-top:0">Las coberturas, renta por renta</h2>
      <div id="pq-cob"></div>`;

    // ---------------------------------------------------------------- selector de ejercicios
    const maxR = Math.max(...FIL.map(f => Math.abs(roicR(f)))) || 0.1;
    const pintaEjes = () => {
      const cmp = comp();
      $('#pq-ejes').innerHTML = FIL.map(f => { const r = roicR(f), h = Math.abs(r) / maxR * 21;
        return `<button class="pq-ej ${f.clave === sel ? 'on' : ''} ${cmp && f.clave === cmp.clave ? 'cmp' : ''}" data-c="${f.clave}" title="${esc(f.lbl)}: ROIC repetible ${fx.p(r)}">
          <div class="b"><span class="cero" style="bottom:23px"></span><i style="bottom:${r >= 0 ? 23 : 23 - h}px;height:${Math.max(h, 1)}px;background:${r >= 0 ? (f.clave === D.mejor ? VERDE : '#5B86B0') : ROJO}"></i></div>
          ${f.clave === '12m' ? '12 m' : f.clave}<div class="v">${fx.p(r)}</div></button>`; }).join('');
      $$('#pq-ejes .pq-ej').forEach(b => b.onclick = () => { sel = b.dataset.c; guardar('sel', sel); pintar(); });
    };
    const comp = () => {
      const f = BY[sel];
      if (modo === 'mejor') return sel === D.mejor ? null : BY[D.mejor];
      if (modo === 'otro') return otro === sel ? null : BY[otro];
      if (f.clave === '12m') { const a = FIL.find(z => z.clave === 'EJ' + String(f.ej - 1).slice(2)); return a || null; }
      const i = FIL.indexOf(f); return i > 0 ? FIL[i - 1] : null;
    };
    // puente exacto (igual que porque.py) entre dos filas cualesquiera
    const puente = (a, b) => {
      const k0 = a.K / a.ventas, k1 = b.K / b.ventas, inv = (1 / k0 + 1 / k1) / 2, Mm = (a.margen_rep + b.margen_rep) / 2, ef = {};
      REP.forEach(k => ef[k] = (1 - T) * (b.causas[k] / b.ventas - a.causas[k] / a.ventas) * inv);
      D.partes.forEach(([p]) => ef['K:' + p] = (1 - T) * Mm * (-(b.partes[p] / b.ventas - a.partes[p] / a.ventas)) / (k0 * k1));
      let ins = null;
      if (a.tasa_margen_insumos != null && b.tasa_margen_insumos != null) ins = { tasa: (1 - T) * (b.tasa_margen_insumos - a.tasa_margen_insumos) * (a.mezcla_insumos + b.mezcla_insumos) / 2 * inv, mezcla: (1 - T) * (b.mezcla_insumos - a.mezcla_insumos) * (a.tasa_margen_insumos + b.tasa_margen_insumos) / 2 * inv };
      return { ef, ins, r0: roicR(a), r1: roicR(b) };
    };
    const valor = (f, k) => k.startsWith('K:') ? f.dias[k.slice(2)] : f.causas[k] / f.ventas;
    const fval = k => k.startsWith('K:') ? fx.d : fx.p;

    // ---------------------------------------------------------------- todo lo que depende del ejercicio elegido
    const pintar = () => {
      const f = BY[sel], c = comp();
      pintaEjes();
      $$('#pq-modo button').forEach(b => b.classList.toggle('on', b.dataset.v === modo));
      $('#pq-otro').style.display = modo === 'otro' ? '' : 'none'; $('#pq-otro').value = otro;
      const r1 = roicR(f), r0 = c ? roicR(c) : null;
      $('#pq-kpi').innerHTML = `<div class="kpis">${kpi('ROIC repetible', fx.p(r1), c ? `${c.clave}: ${fx.p(r0)} · ${fx.pp(r1 - r0)}` : esc(f.lbl), r1 >= f.wacc ? 'ok' : 'no')}
        ${kpi('Margen repetible', fx.p(f.margen_rep), (c ? `${c.clave}: ${fx.p(c.margen_rep)} · ` : '') + 'de la venta, antes de impuesto')}
        ${kpi('Rotación', fx.x(f.rotacion), (c ? `${c.clave}: ${fx.x(c.rotacion)} · ` : '') + 'venta ÷ capital')}
        ${kpi('Capital en días de venta', fx.d(f.dias_total), c ? `${c.clave}: ${fx.d(c.dias_total)}` : '')}
        ${kpi('Venta', fx.m(f.ventas), c ? `${c.clave}: ${fx.m(c.ventas)} · ${fx.pp(f.ventas / c.ventas - 1).replace(' pp', ' %')}` : '')}</div>`;
      if (!c) { ['#pq-tar', '#pq-arbol'].forEach(s => $(s).innerHTML = ''); $('#pq-lect').innerHTML = 'No hay con qué comparar: elegí otro ejercicio o «otro».'; }
      else {
        const P = puente(c, f), ef = Object.entries(P.ef).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
        // tarjetas: las tres causas que más pesaron
        $('#pq-tar').innerHTML = ef.slice(0, 3).map(([k, v]) => `<div class="pq-tar"><div class="n">${esc(CORTO[k] || k)}</div><div class="v" style="color:${v >= 0 ? VERDE : ROJO}">${fx.pp(v)}</div>
          <div class="d">${k.startsWith('K:') ? `${fx.d(valor(c, k))} → ${fx.d(valor(f, k))}` : `${fx.p(valor(c, k))} → ${fx.p(valor(f, k))} de la venta`}${k === 'Margen insumos a reposición' && P.ins ? ` · tasa ${fx.pp(P.ins.tasa)}, mezcla ${fx.pp(P.ins.mezcla)}` : ''}<br><i>${esc(QUE[k] || '')}</i></div></div>`).join('');
        $('#pq-lect').innerHTML = lectura(f, c, P);
        arbol(f, c, P);
        const pasos = [{ n: c.clave === '12m' ? '12 m' : c.clave, v: P.r0, total: true, color: GRIS }]
          .concat(ef.filter(([, v]) => Math.abs(v) >= 0.0005).sort((a, b) => (a[0].startsWith('K:') - b[0].startsWith('K:')) || (b[1] - a[1]))
            .map(([k, v]) => ({ n: CORTO[k] || k, v, k, tip: G.tTip(CORTO[k] || k, [[c.clave, fval(k)(valor(c, k))], [f.clave, fval(k)(valor(f, k))], ['Puntos de ROIC', fx.pp(v)]], esc(QUE[k] || '')) })))
          .concat([{ n: f.clave === '12m' ? '12 m' : f.clave, v: P.r1, total: true, color: P.r1 >= 0 ? '#5B86B0' : ROJO }]);
        const rgo = z => z.clave === '12m' ? [sumaMes ? sumaMes(z.ym, -11) : z.ym, z.ym] : [`${z.ej - 1}-07`, `${z.ej}-06`];
        G.cascada('#pq-puente', pasos, { unidad: 'pp', rot: 35, medida: 'Puntos de ROIC repetible por causa', periodo: `${c.lbl} → ${f.lbl}`,
          drill: p => !p || !ctx.nivelLista ? null : p.k && !p.k.startsWith('K:') && ctx.nivelCausa ? { titulo: p.k + ' · ' + f.lbl, nivel: ctx.nivelCausa(p.k, ...rgo(f)) }
            : p.total ? { titulo: 'ROIC de ' + p.n, nivel: ctx.nivelRoic((p.n === (f.clave === '12m' ? '12 m' : f.clave) ? rgo(f) : rgo(c))[1]) } : null });
      }
      mapa(f, c);
      $$('#pq-calor th[data-c]').forEach(th => th.classList.toggle('on', th.dataset.c === sel));
      negocios(f, c);
    };

    // ---------------------------------------------------------------- lectura en palabras
    function lectura(f, c, P) {
      const pos = Object.entries(P.ef).filter(([, v]) => v > 0.002).sort((a, b) => b[1] - a[1]);
      const neg = Object.entries(P.ef).filter(([, v]) => v < -0.002).sort((a, b) => a[1] - b[1]);
      const mg = REP.reduce((a, k) => a + P.ef[k], 0), cap = D.partes.reduce((a, [p]) => a + P.ef['K:' + p], 0);
      const li = ([k, v]) => `<b>${esc(CORTO[k] || k)}</b> ${fx.pp(v)} (${k.startsWith('K:') ? fx.d(valor(c, k)) + ' → ' + fx.d(valor(f, k)) : fx.p(valor(c, k)) + ' → ' + fx.p(valor(f, k)) + ' de la venta'})`;
      let t = `<b>${esc(f.lbl)} contra ${esc(c.lbl)}:</b> el ROIC repetible pasó de ${fx.p(P.r0)} a ${fx.p(P.r1)} (${fx.pp(P.r1 - P.r0)}). `;
      t += `El margen explica ${fx.pp(mg)} y el capital ${fx.pp(cap)}. `;
      if (pos.length) t += `Lo subieron: ${pos.slice(0, 4).map(li).join('; ')}. `;
      if (neg.length) t += `Lo bajaron: ${neg.slice(0, 4).map(li).join('; ')}. `;
      if (P.ins && Math.abs(P.ins.mezcla) > 0.003) t += `En el margen de insumos, ${fx.pp(P.ins.tasa)} es la tasa (cuánto deja cada dólar de insumos: ${fx.p(c.tasa_margen_insumos)} → ${fx.p(f.tasa_margen_insumos)}) y ${fx.pp(P.ins.mezcla)} es la mezcla (los insumos pasaron de ${fx.p(c.mezcla_insumos)} a ${fx.p(f.mezcla_insumos)} de la venta: ${f.mezcla_insumos > c.mezcla_insumos ? 'menos granos, que dejan poco, sube el margen promedio' : 'más granos, que dejan poco, baja el margen promedio'}). `;
      const eB = f.bonificaciones_sin_prov != null && c.bonificaciones_sin_prov != null;
      if (eB) t += `Rebates de proveedores sin la provisión de cierre: ${fx.m(c.bonificaciones_sin_prov)} (${fx.p(c.bonificaciones_sin_prov / c.ventas)}) → ${fx.m(f.bonificaciones_sin_prov)} (${fx.p(f.bonificaciones_sin_prov / f.ventas)} de la venta)${Math.abs(f.provision || 0) >= 0.1 || Math.abs(c.provision || 0) >= 0.1 ? `; la provisión de cierre (${fx.m(c.provision)} → ${fx.m(f.provision)}) va a lo no repetible` : ''}. `;
      if (f.macro && c.macro && f.macro.cosecha && c.macro.cosecha) t += `Contexto: cosecha ${Math.round(c.macro.cosecha)} → ${Math.round(f.macro.cosecha)} Mt; actividad agrícola ${fx.pp(f.macro.emae_agro).replace(' pp', ' %')}. `;
      const est = c.causas['Estructura (TC real de EJ26)'] / c.ventas, est1 = f.causas['Estructura (TC real de EJ26)'] / f.ventas;
      t += `La estructura pasó de ${fx.p(-est)} a ${fx.p(-est1)} de la venta.`;
      return t;
    }

    // ---------------------------------------------------------------- árbol con cajas y flechas (SVG)
    function arbol(f, c, P) {
      const W = 1180, hojasM = REP.map(k => k), hojasK = D.partes.map(([p]) => 'K:' + p);
      const hojas = hojasM.concat(hojasK), H0 = 56, GAP = 8, top = 30;
      const altoTot = top + hojas.length * (H0 + GAP) + 26, Hh = altoTot;
      const yH = i => top + i * (H0 + GAP) + (i >= hojasM.length ? 18 : 0);
      const X0 = 10, X1 = 240, X2 = 520, X3 = 860, wB = 200, wH = 320, wBar = 300;
      const maxEf = Math.max(0.01, ...Object.values(P.ef).map(Math.abs));
      const yM = (yH(0) + yH(hojasM.length - 1) + H0) / 2, yK = (yH(hojasM.length) + yH(hojas.length - 1) + H0) / 2, yR = (yM + yK) / 2;
      const mg = REP.reduce((a, k) => a + P.ef[k], 0), cap = D.partes.reduce((a, [p]) => a + P.ef['K:' + p], 0);
      const caja = (x, y, w, h, t1, t2, t3, col) => `<g class="caja"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="2" fill="#fff" stroke="${col || TINTA}" stroke-width="${col ? 1.6 : 1}"/>
        <text x="${x + 10}" y="${y + 17}" font-family="IBM Plex Sans,Helvetica Neue,Arial" font-size="12.5" font-weight="700" fill="${TINTA}">${t1}</text>
        <text x="${x + 10}" y="${y + 33}" font-family="IBM Plex Sans,Helvetica Neue,Arial" font-size="11.5" fill="#3D3D3D">${t2 || ''}</text>
        ${t3 ? `<text x="${x + 10}" y="${y + 49}" font-family="IBM Plex Sans,Helvetica Neue,Arial" font-size="11" fill="${GRIS}">${t3}</text>` : ''}</g>`;
      const curva = (xa, ya, xb, yb, col) => `<path d="M${xa},${ya} C${(xa + xb) / 2},${ya} ${(xa + xb) / 2},${yb} ${xb},${yb}" fill="none" stroke="${col || '#9A9A9A'}" stroke-width="1.2" marker-end="url(#pq-fl)"/>`;
      const tsp = s => esc(s);
      let s = `<svg class="pq-arbol" viewBox="0 0 ${W} ${Hh}" xmlns="http://www.w3.org/2000/svg"><defs><marker id="pq-fl" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#9A9A9A"/></marker></defs>`;
      s += `<text x="${X3}" y="16" font-family="IBM Plex Sans,Arial" font-size="11" font-weight="700" fill="${GRIS}" letter-spacing=".06em">PUNTOS DE ROIC QUE MOVIÓ (${esc(c.clave)} → ${esc(f.clave)})</text>`;
      s += `<line x1="${X3 + wBar / 2}" y1="24" x2="${X3 + wBar / 2}" y2="${Hh - 8}" stroke="#BDBDBD" stroke-width="1"/>`;
      // raíz
      s += caja(X0, yR - 34, wB, 68, 'ROIC repetible', `${fx.p(P.r0)} → <tspan font-weight="700">${fx.p(P.r1)}</tspan>`, `${fx.pp(P.r1 - P.r0)}`, P.r1 - P.r0 >= 0 ? VERDE : ROJO);
      // nivel 1
      s += caja(X1, yM - 30, wB + 20, 60, '(1 − t) × Margen repetible', `${fx.p(c.margen_rep)} → ${fx.p(f.margen_rep)} de la venta`, `aporta ${fx.pp(mg)}`, mg >= 0 ? VERDE : ROJO);
      s += caja(X1, yK - 30, wB + 20, 60, '× Rotación del capital', `${fx.x(c.rotacion)} → ${fx.x(f.rotacion)} (${fx.d(c.dias_total)} → ${fx.d(f.dias_total)})`, `aporta ${fx.pp(cap)}`, cap >= 0 ? VERDE : ROJO);
      s += curva(X0 + wB, yR, X1 - 2, yM) + curva(X0 + wB, yR, X1 - 2, yK);
      // hojas
      hojas.forEach((k, i) => {
        const y = yH(i), v0 = valor(c, k), v1 = valor(f, k), e = P.ef[k], esK = k.startsWith('K:');
        const d = v1 - v0, buena = esK ? d < 0 : d > 0;
        const sub = k === 'Margen insumos a reposición' && P.ins ? `tasa ${fx.p(c.tasa_margen_insumos)}→${fx.p(f.tasa_margen_insumos)} · mezcla ${fx.p(c.mezcla_insumos)}→${fx.p(f.mezcla_insumos)}` :
          k === 'Servicios y bonificaciones' && f.bonificaciones_sin_prov != null && c.bonificaciones_sin_prov != null ? `rebates sin provisión ${fx.p(c.bonificaciones_sin_prov / c.ventas)}→${fx.p(f.bonificaciones_sin_prov / f.ventas)} · resto ${fx.p((c.causas[k] - c.bonificaciones_sin_prov) / c.ventas)}→${fx.p((f.causas[k] - f.bonificaciones_sin_prov) / f.ventas)}` :
          k === 'Margen granos' && f.tasa_margen_granos != null && c.tasa_margen_granos != null ? `sobre la venta de granos ${fx.p(c.tasa_margen_granos)}→${fx.p(f.tasa_margen_granos)}` :
          k === 'K:credito' && f.dias_ctacte != null && c.dias_ctacte != null ? `cuenta corriente ${fx.d(c.dias_ctacte)}→${fx.d(f.dias_ctacte)} · cheques ${fx.d(c.dias['credito'] - c.dias_ctacte)}→${fx.d(f.dias['credito'] - f.dias_ctacte)}` : esK ? (esc(QUE[k]).split(';')[0]) : '';
        s += curva(X1 + wB + 20, esK ? yK : yM, X2 - 2, y + H0 / 2);
        s += `<g><title>${esc((CORTO[k] || k) + ': ' + (QUE[k] || ''))}</title>` + caja(X2, y, wH, H0, tsp(CORTO[k] || k), `${(esK ? fx.d : fx.p)(v0)} → <tspan font-weight="700">${(esK ? fx.d : fx.p)(v1)}</tspan> ${esK ? '' : 'de la venta'} <tspan fill="${buena ? VERDE : ROJO}">${Math.abs(d) < 1e-9 ? '' : d > 0 ? '▲' : '▼'}</tspan>`, sub) + '</g>';
        const w = Math.abs(e) / maxEf * (wBar / 2 - 40), xm = X3 + wBar / 2, yb = y + H0 / 2 - 9;
        s += `<line x1="${X2 + wH}" y1="${y + H0 / 2}" x2="${e >= 0 ? xm : xm - w}" y2="${y + H0 / 2}" stroke="#E0E0E0" stroke-dasharray="2 3"/>`;
        s += `<rect x="${e >= 0 ? xm : xm - w}" y="${yb}" width="${Math.max(w, 1)}" height="18" fill="${e >= 0 ? VERDE : ROJO}"/>`;
        s += `<text x="${e >= 0 ? xm + w + 6 : xm - w - 6}" y="${yb + 13}" text-anchor="${e >= 0 ? 'start' : 'end'}" font-family="IBM Plex Sans,Arial" font-size="12" font-weight="700" fill="${e >= 0 ? VERDE : ROJO}">${fx.pp(e)}</text>`;
      });
      s += `<text x="${X2}" y="${yH(hojasM.length) - 6}" font-family="IBM Plex Sans,Arial" font-size="10.5" font-weight="700" fill="${GRIS}" letter-spacing=".06em">CAPITAL, EN DÍAS DE VENTA (MÁS DÍAS = MENOS ROTACIÓN)</text>`;
      s += `<text x="${X2}" y="${top - 8}" font-family="IBM Plex Sans,Arial" font-size="10.5" font-weight="700" fill="${GRIS}" letter-spacing=".06em">MARGEN, EN % DE LA VENTA</text>`;
      $('#pq-arbol').innerHTML = s + '</svg>';
      $('#pq-atit').textContent = `Qué cambió de ${c.lbl} a ${f.lbl}, rama por rama`;
    }

    // ---------------------------------------------------------------- mapa margen × rotación
    function mapa(f, c) {
      const pts = FIL.map(z => ({ x: z.rotacion, y: (1 - T) * z.margen_rep, n: z.clave === '12m' ? '12 m' : z.clave, r: z.clave === sel ? 16 : c && z.clave === c.clave ? 13 : 9,
        color: z.clave === sel ? ROJO : c && z.clave === c.clave ? AZUL : z.clave === D.mejor ? VERDE : '#A7A9AC', op: 1,
        tip: G.tTip(z.lbl, [['Margen repetible (después de impuesto)', fx.p((1 - T) * z.margen_rep)], ['Rotación', fx.x(z.rotacion)], ['= ROIC repetible', fx.p(roicR(z))], ['WACC', fx.p(z.wacc)], ['Capital', fx.d(z.dias_total)]]) }));
      const ch = G.dispersion('#pq-mapa', { puntos: pts }, { ux: 'x', uy: 'p', xt: 'Rotación (venta ÷ capital)', yt: 'Margen repetible después de impuesto', etiquetas: true,
        alClic: p => { const z = FIL.find(q => (q.clave === '12m' ? '12 m' : q.clave) === p.n); if (z) { sel = z.clave; guardar('sel', sel); pintar(); } },
        leyenda: [{ n: 'Elegido', c: ROJO }, { n: 'Comparado', c: AZUL }, { n: 'Mejor ejercicio', c: VERDE }, { n: 'ROIC constante', c: '#9A9A9A', k: 'lin dash' }] });
      if (!ch) return;
      const xs = pts.map(p => p.x), x0 = Math.min(...xs) * 0.85, x1 = Math.max(...xs) * 1.08, iso = [0.05, 0.10, 0.15];
      const op = ch.getOption(), ser = op.series.slice();
      iso.forEach(r => { const d = []; for (let i = 0; i <= 40; i++) { const x = x0 + (x1 - x0) * i / 40; d.push([x, r / x]); }
        ser.push({ type: 'line', data: d, symbol: 'none', silent: true, z: 1, lineStyle: { color: r === 0.05 ? ROJO : '#9A9A9A', type: 'dashed', width: 1 },
          endLabel: { show: true, formatter: 'ROIC ' + Math.round(r * 100) + ' %' + (r === 0.05 ? ' ≈ WACC' : ''), color: r === 0.05 ? ROJO : GRIS, fontSize: 10.5 } }); });
      if (c) ser.push({ type: 'lines', coordinateSystem: 'cartesian2d', silent: true, z: 5, symbol: ['none', 'arrow'], symbolSize: 9, lineStyle: { color: TINTA, width: 1.6 },
        data: [{ coords: [[c.rotacion, (1 - T) * c.margen_rep], [f.rotacion, (1 - T) * f.margen_rep]] }] });
      ch.setOption({ series: ser });
    }

    // ---------------------------------------------------------------- mapa de calor de todas las variaciones
    function calor() {
      const cols = FIL.filter(z => z.vs);
      const filas = REP.concat(D.partes.map(([p]) => 'K:' + p));
      const td = v => `<td style="background:${colorEf(v)};color:${tintaEf(v)}">${fx.pp(v).replace(' pp', '')}</td>`;
      $('#pq-calor').innerHTML = `<table class="pq-calor"><thead><tr><th>Puntos de ROIC repetible</th>${cols.map(z => `<th data-c="${z.clave}" title="${esc(z.vs.desde + ' → ' + z.clave)}">${z.clave === '12m' ? '12 m*' : z.clave}</th>`).join('')}</tr></thead><tbody>
        <tr class="g"><td>ROIC repetible del ejercicio</td>${cols.map(z => `<td style="color:${roicR(z) >= z.wacc ? VERDE : TINTA}">${fx.p(roicR(z))}</td>`).join('')}</tr>
        <tr class="g"><td>Variación contra el anterior</td>${cols.map(z => td(z.vs.roic1 - z.vs.roic0)).join('')}</tr>
        <tr><td style="font-weight:700;padding-top:10px">Margen</td>${cols.map(z => td(REP.reduce((a, k) => a + z.vs.efectos[k], 0))).join('')}</tr>
        ${REP.map(k => `<tr><td>&nbsp;&nbsp;${esc(CORTO[k])}</td>${cols.map(z => td(z.vs.efectos[k])).join('')}</tr>`).join('')}
        <tr><td style="font-weight:700;padding-top:10px">Capital (rotación)</td>${cols.map(z => td(D.partes.reduce((a, [p]) => a + z.vs.efectos['K:' + p], 0))).join('')}</tr>
        ${D.partes.map(([p, n]) => `<tr><td>&nbsp;&nbsp;${esc(n)}</td>${cols.map(z => td(z.vs.efectos['K:' + p])).join('')}</tr>`).join('')}
        <tr class="g"><td>Venta (M USD)</td>${cols.map(z => `<td>${z.ventas.toLocaleString('es-AR', { maximumFractionDigits: 0 })}</td>`).join('')}</tr>
        <tr><td>Estructura ÷ venta</td>${cols.map(z => `<td>${fx.p(-z.causas['Estructura (TC real de EJ26)'] / z.ventas)}</td>`).join('')}</tr>
        <tr><td>Rebates sin provisión ÷ venta</td>${cols.map(z => `<td>${z.bonificaciones_sin_prov != null ? fx.p(z.bonificaciones_sin_prov / z.ventas) : '–'}</td>`).join('')}</tr>
        <tr><td>Provisión de rebates ÷ venta <span class="nota">(no repetible)</span></td>${cols.map(z => `<td>${z.provision ? fx.p(z.provision / z.ventas) : '–'}</td>`).join('')}</tr>
        <tr><td>Insumos ÷ venta (mezcla)</td>${cols.map(z => `<td>${fx.p(z.mezcla_insumos)}</td>`).join('')}</tr>
        <tr><td>Días de capital</td>${cols.map(z => `<td>${Math.round(z.dias_total)}</td>`).join('')}</tr></tbody></table>
        <p class="nota" style="margin-top:6px">* 12 meses a ${esc(FIL[FIL.length - 1].ym)} contra el ejercicio anterior completo. Cada variación se reparte exacta: la suma de las filas de margen y de capital da la variación del ROIC.</p>`;
      $$('#pq-calor th[data-c]').forEach(th => th.onclick = () => { sel = th.dataset.c; modo = 'ant'; guardar('sel', sel); guardar('modo', modo); pintar(); window.scrollTo({ top: 0, behavior: 'smooth' }); });
      // evolución: margen (barras) y rotación (línea) con el ROIC repetible
      G.barras('#pq-evol', { cats: FIL.map(z => z.clave === '12m' ? '12 m' : z.clave), series: [
        { n: 'Margen repetible después de impuesto', d: FIL.map(z => (1 - T) * z.margen_rep), color: '#9DBCE0', tips: FIL.map(z => G.tTip(z.lbl, [['Margen repetible después de impuesto', fx.p((1 - T) * z.margen_rep)], ['× rotación', fx.x(z.rotacion)], ['= ROIC repetible', fx.p(roicR(z))], ['WACC', fx.p(z.wacc)]], 'El ROIC es el margen multiplicado por la rotación: con la misma barra, más rotación da más ROIC.')) }] },
        { unidad: 'p', lineas: [{ n: 'ROIC repetible = margen × rotación', d: FIL.map(roicR), color: TINTA }, { n: 'WACC', d: FIL.map(z => z.wacc), color: ROJO, punteada: true }],
          alClic: j => { sel = FIL[j].clave; guardar('sel', sel); pintar(); } });
    }

    // ---------------------------------------------------------------- negocios
    function negocios(f, c) {
      const el = $('#pq-neg');
      const conU = FIL.filter(z => z.unidades);
      if (!conU.length) { el.innerHTML = ''; return; }
      const ids = Object.keys(conU[0].unidades);
      el.innerHTML = `<div class="regla-roja"></div><div class="sobre">Por negocio · desde EJ23</div><h2 class="tit2" style="margin-top:0">Cada negocio, su margen y su rotación</h2>
        <p class="lead">Insumos, Combustibles, Granos y Servicios tienen ROIC distintos porque combinan distinto margen y distinta rotación. La venta total suma insumos, combustibles y granos; los servicios se miden por sus ingresos.</p>
        <div class="tabla-env" id="pq-nt"></div><div class="rejilla r12" style="margin-top:12px">
        ${graf('pq-nr', 'EVA repetible por negocio', 'M USD por ejercicio: lo que cada negocio crea o destruye sin la macro; la suma es el EVA repetible de DESAB', '', 'alto')}
        ${graf('pq-nv', 'Peso de cada negocio en la venta', '% de la venta total por ejercicio', '', 'alto')}</div>`;
      const u1 = f.unidades, u0 = c && c.unidades;
      const vtot = z => ['ins', 'comb', 'gra'].reduce((a, u) => a + ((z.unidades[u] || {}).ventas || 0), 0);
      if (u1) {
        $('#pq-nt').innerHTML = `<table class="pq-calor"><thead><tr><th>${esc(f.lbl)}${u0 ? ' contra ' + esc(c.clave) : ''}</th><th>Venta</th><th>Peso en la venta</th><th>Margen repetible</th><th>Rotación</th><th>ROIC repetible</th><th>EVA repetible</th><th>Días de cobro</th><th>Días de stock</th></tr></thead><tbody>
          ${ids.map(u => { const a = u1[u], b = u0 && u0[u], pv = u === 'serv' ? null : a.ventas / vtot(f), pv0 = b && u !== 'serv' ? b.ventas / vtot(c) : null;
            const dlt = (x, y, fmt, bueno) => y == null ? '' : `<br><span class="nota">${fmt(y)} ${flecha(x - y, bueno == null ? x > y : bueno(x, y))}</span>`;
            return `<tr><td><b>${UN[u] || u}</b></td><td>${fx.m(a.ventas)}${dlt(a.ventas, b && b.ventas, fx.m)}</td><td>${pv != null ? fx.p(pv) : '<span class="nota">fuera de la venta</span>'}${dlt(pv, pv0, fx.p, () => true)}</td>
              <td>${fx.p(a.margen_rep)}${dlt(a.margen_rep, b && b.margen_rep, fx.p)}</td><td>${fx.x(a.rotacion)}${dlt(a.rotacion, b && b.rotacion, fx.x)}</td>
              <td style="font-weight:700;color:${a.roic_rep >= f.wacc ? VERDE : ROJO}">${fx.p(a.roic_rep)}${dlt(a.roic_rep, b && b.roic_rep, fx.p)}</td><td>${fx.m(a.eva_rep)}${dlt(a.eva_rep, b && b.eva_rep, fx.m)}</td>
              <td>${fx.d(a.dias.deudores)}${dlt(a.dias.deudores, b && b.dias.deudores, fx.d, (x, y) => x < y)}</td><td>${fx.d(a.dias.inventario)}${dlt(a.dias.inventario, b && b.dias.inventario, fx.d, (x, y) => x < y)}</td></tr>`; }).join('')}</tbody></table>
          <p class="nota">Margen repetible = NOPAT repetible ÷ venta del negocio (después de impuesto); rotación = venta ÷ capital del negocio. ${u0 ? 'Debajo de cada cifra, la de ' + esc(c.clave) + '.' : 'El ejercicio de comparación no tiene apertura por negocio.'}</p>`;
      } else $('#pq-nt').innerHTML = `<p class="nota">${esc(f.lbl)} no tiene apertura por negocio (empieza en EJ23, con la venta por factura del ERP). Elegí EJ23 o posterior.</p>`;
      const cats = conU.map(z => z.clave === '12m' ? '12 m' : z.clave), COLU = { ins: '#1F4E79', comb: '#B07A2A', gra: '#7FA6C4', serv: '#8C8C8C' };
      G.barras('#pq-nr', { cats, series: ids.map(u => ({ n: UN[u] || u, d: conU.map(z => z.unidades[u].eva_rep), apilado: true, color: COLU[u], tips: conU.map(z => G.tTip((UN[u] || u) + ' · ' + z.lbl, [['EVA repetible', fx.m(z.unidades[u].eva_rep)], ['ROIC repetible', fx.p(z.unidades[u].roic_rep)], ['Margen repetible', fx.p(z.unidades[u].margen_rep)], ['Rotación', fx.x(z.unidades[u].rotacion)], ['Capital', fx.m(z.unidades[u].K)]])) })) },
        { unidad: 'M', lineas: [{ n: 'EVA repetible de DESAB', d: conU.map(z => ids.reduce((a, u) => a + z.unidades[u].eva_rep, 0)), color: TINTA }] });
      G.barras('#pq-nv', { cats, series: ['ins', 'comb', 'gra'].filter(u => ids.includes(u)).map(u => ({ n: UN[u], d: conU.map(z => z.unidades[u].ventas / vtot(z)), apilado: true, color: COLU[u] })) }, { unidad: 'p' });
    }

    // ---------------------------------------------------------------- macro
    const VAR = Object.fromEntries(D.variables.map(v => [v[0], v]));
    const fmtV = (vid, v) => v == null ? '–' : VAR[vid] && VAR[vid][2] === 'pb' ? Math.round(v).toLocaleString('es-AR') : fx.p(v);
    function macro() {
      const cols = CER.filter(z => z.macro);
      const tdC = v => `<td style="background:${colorEf(v, 0.03)};color:${tintaEf(v, 0.03)}">${fx.p(v)}</td>`;
      const tdV = (vid, vals, v) => { const ok = vals.filter(x => x != null); if (v == null || ok.length < 2) return `<td>${fmtV(vid, v)}</td>`;
        const mn = Math.min(...ok), mx = Math.max(...ok), a = mx > mn ? (v - mn) / (mx - mn) : 0;
        return `<td style="background:rgba(31,78,121,${0.06 + a * 0.55});color:${a > 0.62 ? '#fff' : TINTA}">${fmtV(vid, v)}</td>`; };
      const piezas = D.remedicion_piezas || {};
      const pzs = ['Diferencia de cambio de ventas (clientes)', 'Diferencia de cambio de compras (proveedores)'];
      $('#pq-macro').innerHTML = `<table class="pq-calor"><thead><tr><th>Lo no repetible, % de la venta</th>${cols.map(z => `<th>${z.clave}</th>`).join('')}</tr></thead><tbody>
        <tr class="g"><td>Total no repetible</td>${cols.map(z => tdC(z.margen_norep)).join('')}</tr>
        ${NOREP.map(k => `<tr><td>${esc(k)}</td>${cols.map(z => tdC(z.causas[k] / z.ventas)).join('')}</tr>` +
          (k === 'Remedición en pesos' ? pzs.map(p => `<tr><td class="nota">&nbsp;&nbsp;${esc(p.replace('Diferencia de cambio de ', 'dif. de cambio de '))}</td>${cols.map(z => { const v = (piezas[String(z.ej)] || {})[p]; return v == null ? '<td class="nota">–</td>' : `<td class="nota">${fx.p(v / z.ventas)}</td>`; }).join('')}</tr>`).join('') : '')).join('')}
        <tr class="g"><td>La macro del ejercicio</td>${cols.map(() => '<td></td>').join('')}</tr>
        ${D.variables.map(([vid, n, , q]) => { const vals = cols.map(z => z.macro[vid]); return `<tr><td title="${esc(q)}">${esc(n)}</td>${cols.map((z, i) => tdV(vid, vals, vals[i])).join('')}</tr>`; }).join('')}
        <tr><td title="Producción de soja + maíz + trigo de la campaña cosechada en el ejercicio">Cosecha (millones de t)</td>${cols.map(z => `<td>${z.macro.cosecha ? Math.round(z.macro.cosecha) : '–'}</td>`).join('')}</tr>
        </tbody></table><p class="nota" style="margin-top:6px">Rentas: verde suma, rojo resta. Variables: más azul, valor más alto de la serie. Pasá el cursor por el nombre de una variable para ver cómo se mide. La remedición se abre en sus dos piezas mayores (manual, capítulo 3).</p>`;
    }
    let foco = null;
    function mecanismo() {
      const CA = NOREP.concat(['norep_total']), V = D.variables, W = 1180, fil = 28, H = Math.max(V.length, CA.length * 3) * fil + 40;
      const xV = 20, wV = 250, xC = 860, wC = 300;
      const yV = i => 26 + i * fil, yC = i => 26 + (H - 76) / (CA.length - 1) * i;
      const nomC = k => k === 'norep_total' ? 'Todo lo no repetible' : k;
      let s = `<svg class="pq-arbol" viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg">`;
      const lineas = [];
      CA.forEach((k, j) => V.forEach(([vid], i) => { const r = ((D.correlaciones[k] || {})[vid] || {}).r; if (r != null && Math.abs(r) >= 0.4) lineas.push({ k, j, vid, i, r }); }));
      lineas.forEach(L => { const apag = foco && foco !== L.k; const xa = xV + wV, ya = yV(L.i) + 11, xb = xC - 4, yb = yC(L.j) + 18;
        s += `<path d="M${xa},${ya} C${(xa + xb) / 2},${ya} ${(xa + xb) / 2},${yb} ${xb},${yb}" fill="none" stroke="${L.r > 0 ? VERDE : ROJO}" stroke-width="${1 + (Math.abs(L.r) - 0.4) * 9}" opacity="${apag ? 0.07 : 0.55}"><title>${esc(VAR[L.vid][1] + ' → ' + nomC(L.k) + ': r = ' + fx.r(L.r))}</title></path>`;
        if (!apag && foco) s += `<text x="${(xa + xb) / 2}" y="${(ya + yb) / 2 - 3}" font-size="11" font-weight="700" fill="${L.r > 0 ? VERDE : ROJO}" font-family="IBM Plex Sans,Arial" text-anchor="middle">r ${fx.r(L.r)}</text>`; });
      V.forEach(([vid, n], i) => { const on = !foco || lineas.some(L => L.vid === vid && L.k === foco);
        s += `<g opacity="${on ? 1 : 0.35}"><rect x="${xV}" y="${yV(i)}" width="${wV}" height="22" fill="#F4F6F9" stroke="#C9D3DF"/><text x="${xV + 8}" y="${yV(i) + 15}" font-size="12" font-family="IBM Plex Sans,Arial" fill="${TINTA}">${esc(n)}</text></g>`; });
      CA.forEach((k, j) => { const on = !foco || foco === k;
        s += `<g class="pq-ca" data-k="${esc(k)}" style="cursor:pointer" opacity="${on ? 1 : 0.4}"><rect x="${xC}" y="${yC(j)}" width="${wC}" height="36" fill="${foco === k ? TINTA : '#fff'}" stroke="${TINTA}" stroke-width="1.3"/>
          <text x="${xC + 12}" y="${yC(j) + 23}" font-size="13" font-weight="700" font-family="IBM Plex Sans,Arial" fill="${foco === k ? '#fff' : TINTA}">${esc(nomC(k))}</text></g>`; });
      s += `<text x="${xV}" y="14" font-size="10.5" font-weight="700" fill="${GRIS}" font-family="IBM Plex Sans,Arial" letter-spacing=".06em">VARIABLE MACRO DEL EJERCICIO</text><text x="${xC}" y="14" font-size="10.5" font-weight="700" fill="${GRIS}" font-family="IBM Plex Sans,Arial" letter-spacing=".06em">RENTA NO REPETIBLE (% DE LA VENTA)</text>`;
      $('#pq-mec').innerHTML = s + '</svg>';
      $$('#pq-mec .pq-ca').forEach(g => g.onclick = () => { foco = foco === g.dataset.k ? null : g.dataset.k; mecanismo(); if (foco) { $('#pq-sc').value = foco; const best = V.map(([vid]) => [vid, Math.abs(((D.correlaciones[foco] || {})[vid] || {}).r || 0)]).sort((a, b) => b[1] - a[1])[0]; if (best) $('#pq-sv').value = best[0]; disp(); } });
    }
    function disp() {
      const vid = $('#pq-sv').value, k = $('#pq-sc').value, cols = CER.filter(z => z.macro && z.macro[vid] != null);
      const y = z => k === 'norep_total' ? z.margen_norep : k === 'rep_total' ? z.margen_rep : z.causas[k] / z.ventas;
      const r = ((D.correlaciones[k] || {})[vid] || {}).r;
      const g = $('#pq-disp').closest('.graf');
      g.querySelector('h3').textContent = `${VAR[vid][1]} contra ${k === 'norep_total' ? 'todo lo no repetible' : k === 'rep_total' ? 'el margen repetible' : k.toLowerCase()}`;
      let sub = g.querySelector('.sub'); if (!sub) { sub = document.createElement('p'); sub.className = 'sub'; g.querySelector('h3').after(sub); }
      sub.textContent = `Un punto por ejercicio · correlación r = ${r != null ? fx.r(r) : '–'} (${cols.length} ejercicios) · ${VAR[vid][3]}`;
      G.dispersion('#pq-disp', { puntos: cols.map(z => ({ x: z.macro[vid], y: y(z), n: z.clave, r: z.clave === sel ? 14 : 9, color: z.clave === sel ? ROJO : AZUL,
        tip: G.tTip(z.lbl, [[VAR[vid][1], fmtV(vid, z.macro[vid])], ['Renta, % de la venta', fx.p(y(z))]]) })) },
        { ux: VAR[vid][2] === 'pb' ? 'n' : 'p', uy: 'p', xt: VAR[vid][1], yt: '% de la venta', etiquetas: true });
    }

    // ---------------------------------------------------------------- coberturas
    function coberturas() {
      const ult = CER[CER.length - 1] || FIL[FIL.length - 1], E = D.exposicion || {}, CH = D.cobertura_hoy || {};
      if (!ult) { $('#pq-cob').innerHTML = '<p class="nota">No hay ejercicios en el horizonte elegido para medir las rentas de la macro. Elegí «Toda la serie» o «Ejercicio anterior y actual» arriba.</p>'; return; }
      const rr = (k, v) => { const r = ((D.correlaciones[k] || {})[v] || {}).r; return r == null ? '' : `r ${fx.r(r)}`; };
      const tarjeta = (t, qm, num, como, regla) => `<div><h4>${t}</h4><p>${qm}</p><div class="t">Cuánto pesa</div><p>${num}</p><div class="t">Cómo cubrirse</div><p>${como}</p><div class="t">Regla</div><p><b>${regla}</b></p></div>`;
      const pct = (k, z) => fx.p(z.causas[k] / z.ventas);
      $('#pq-cob').innerHTML = `<p class="lead">Cada renta de la macro tiene un canal y un instrumento. ${CH.lectura ? '<b>Hoy:</b> ' + esc(CH.lectura) + ` (dólar futuro a 12 meses ${CH.futuro_12m ? esc(String(CH.futuro_12m.ajuste)) : ''}, devaluación implícita ${fx.p(CH.dev_implicita_futuro)} contra ${fx.p(CH.rem_dev)} que espera el REM).` : ''} <a href="#/manual-cobertura">Manual, capítulo 4: qué operación hacer en cada escenario →</a></p>
      <div class="pq-cob">
        ${tarjeta('Remedición en pesos', `Facturamos en dólares y cobramos en pesos al cambio del día de cobro; pagamos a proveedores también al cambio del pago. Si cobramos más tarde de lo que pagamos, o el cliente no reconoce la diferencia de cambio, perdemos cuando el dólar sube. Se mueve con la inflación (${rr('Remedición en pesos', 'inflacion')}), la tasa local (${rr('Remedición en pesos', 'badlar')}) y el riesgo país (${rr('Remedición en pesos', 'embi')}).`,
          `${ult.clave}: ${pct('Remedición en pesos', ult)} de la venta; en la historia, de ${fx.p(Math.min(...CER.map(z => z.causas['Remedición en pesos'] / z.ventas)))} a ${fx.p(Math.max(...CER.map(z => z.causas['Remedición en pesos'] / z.ventas)))}.`,
          'Igualar plazos: que el plazo de cobro en pesos no supere el de pago en pesos. Nota de débito por diferencia de cambio emitida el día del cobro, sin excepciones. Para la posición neta que quede, dólar futuro (A3/ROFEX) a la fecha de cobro.', 'Toda venta en pesos lleva cláusula de tipo de cambio del día de pago; la posición neta en pesos se cubre si el futuro cuesta menos que la devaluación esperada.')}
        ${tarjeta('Tenencia de stock', `El stock se compró a un costo en pesos; si el dólar sube más que ese costo antes de vender, se gana; si el peso se aprecia (tipo de cambio real a la baja), se pierde. Va con el tipo de cambio real (${rr('Tenencia de stock', 'tcr')}) y en contra del riesgo país (${rr('Tenencia de stock', 'embi')}).`,
          `Stock hoy ${fx.m(E.inventario)}; ${ult.clave}: ${pct('Tenencia de stock', ult)} de la venta.`,
          'Precio de lista en dólares a costo de reposición (no al costo histórico). Stock en dólares financiado con proveedores en dólares: la deuda y el stock se compensan. Menos días de stock cuando el tipo de cambio real viene bajando.', 'No se compra stock por especulación cambiaria: se compra contra demanda, y lo que se tiene se financia en la misma moneda en que se valúa.')}
        ${tarjeta('Intereses en pesos', `Intereses cobrados a clientes que financiamos en pesos, menos el costo financiero comercial. Ganan cuando la tasa que cobramos supera la inflación; pierden con tasas reales negativas. Relación débil con la macro (${rr('Intereses en pesos', 'tasa_real')} con la tasa real): depende más de cómo fijamos la tasa.`,
          `${ult.clave}: ${pct('Intereses en pesos', ult)} de la venta.`,
          'Tasa del financiamiento en pesos atada a TAMAR o BADLAR más un margen, nunca fija en contextos de inflación alta. Descontar cheques a tasa de mercado sólo si la tasa cobrada al cliente la cubre.', 'Ninguna financiación en pesos a tasa fija por más de 30 días; la tasa se revisa con la TAMAR de cada semana.')}
        ${tarjeta('Licuación de la estructura', `Los gastos en pesos valen menos en dólares cuando el dólar sube más que los salarios y los precios; con el peso apreciándose pasa lo contrario: la estructura se encarece en dólares. Va con el riesgo país (${rr('Licuación de estructura', 'embi')}) y los precios de los granos (${rr('Licuación de estructura', 'maiz_var')}).`,
          `Estructura de 12 meses ${fx.m(E.estructura_12m)} (${fx.p(E.estructura_12m / E.ventas_12m)} de la venta); ${ult.clave}: ${pct('Licuación de estructura', ult)} de la venta.`,
          'Presupuestar la estructura en dólares al tipo de cambio real de hoy (como hace la plataforma). Parte variable de la remuneración atada al margen en dólares. Contratos de servicios con ajuste por debajo de la inflación.', 'La estructura se decide en dólares reales: si la licuación desaparece, el gasto tiene que seguir pagándose con el margen repetible.')}
        ${tarjeta('Costo del capital: riesgo país y tasa de la Fed', `El riesgo país y la tasa de EE. UU. suben el WACC y el interés implícito de los proveedores (la financiación de proveedores sube con la Fed: ${rr('rep_total', 'fed')} contra el margen repetible).`,
          `WACC ${ult.clave}: ${fx.p(ult.wacc)}.`,
          'Tomar deuda en dólares a tasa fija y largo plazo cuando el riesgo país está bajo. Negociar con proveedores con interés la tasa explícita, no escondida en el precio.', 'Cada punto de riesgo país que baja se aprovecha para alargar plazos; nunca se financia capital de trabajo permanente con deuda de corto plazo.')}
        ${tarjeta('El ciclo del agro: cosecha, precios y empleo', `La cosecha, el precio de los granos y la actividad del agro mueven la venta, la cobranza y la mezcla (más granos, que dejan poco, bajan el margen promedio). En EJ23, con la sequía, cayó la venta de granos y subió el margen promedio.`,
          `Cosecha ${CER.filter(z => z.macro && z.macro.cosecha).slice(-3).map(z => z.clave + ' ' + Math.round(z.macro.cosecha) + ' Mt').join(' · ')}.`,
          'Canje de insumos por granos con el precio fijado en futuros (A3) el día del canje. Límites de crédito por cliente atados a su cosecha esperada. Seguro de rinde o paramétrico para los clientes de mayor deuda.', 'El crédito se da contra cosecha cubierta: ningún canje queda abierto a precio sin cobertura.')}
      </div>`;
    }

    // ---------------------------------------------------------------- eventos
    $$('#pq-modo button').forEach(b => b.onclick = () => { modo = b.dataset.v; guardar('modo', modo); pintar(); });
    $('#pq-otro').onchange = () => { otro = $('#pq-otro').value; guardar('otro', otro); pintar(); };
    $('#pq-sv').onchange = disp; $('#pq-sc').onchange = disp;
    calor(); macro(); mecanismo(); coberturas();
    pintar();
    disp();
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['porque-roic', 'Por qué cambia el ROIC repetible', (app, ctx) => vista(app, ctx)]);
})();
