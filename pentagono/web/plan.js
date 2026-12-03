/* DESAB · Plan de creación de valor (fase 7). Portada, unidades de negocio, presupuesto óptimo EJ27, caja multiescala y valor-solvencia.
   Todo en USD. Lee /api/pentagono/plan?parte=… y /api/tesoreria/multiescala. Usa los gráficos editoriales de graf.js (window.G). */
window.PV = (function () {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const F = () => window.G.F;
  const nf = (v, d = 2) => v == null || !isFinite(v) ? '–' : new Intl.NumberFormat('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
  const mu = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + 'USD ' + nf(Math.abs(v), Math.abs(v) >= 10 ? 1 : 2) + ' M';
  const mus = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + 'USD ' + nf(Math.abs(v), Math.abs(v) >= 10 ? 1 : 2) + ' M';
  const pc = v => v == null || !isFinite(v) ? '–' : nf(v * 100, 1) + ' %';
  const sg = v => v == null || !isFinite(v) ? '' : v >= 0 ? 'pos' : 'neg';
  const graf = (id, t, sub, fuente, clase = '') => `<div class="graf"><h3>${t}</h3>${sub ? `<p class="sub">${sub}</p>` : ''}<div class="lienzo ${clase}" id="${id}"></div>${fuente ? `<div class="fuente">${fuente}</div>` : ''}</div>`;
  const encab = (sobre, tit, baj) => `<div class="sobre">${sobre}</div><h1 class="tit">${tit}</h1>${baj ? `<p class="bajada">${baj}</p>` : ''}`;
  const kpi = (l, v, s, sem) => `<div class="kpi"><div class="kl">${sem ? `<span class="sem ${sem}"></span>` : ''}${l}</div><div class="kv">${v}</div><div class="ks">${s || ''}</div></div>`;
  const seg = (id, ops, act) => `<span class="seg" id="${id}">${ops.map(([v, t]) => `<button data-v="${v}" class="${v === act ? 'act' : ''}">${t}</button>`).join('')}</span>`;
  const onSeg = (id, fn) => $$('#' + id + ' button').forEach(b => b.onclick = () => { $$('#' + id + ' button').forEach(x => x.classList.toggle('act', x === b)); fn(b.dataset.v); });
  const sec = (n, sobre, tit) => `<div class="regla-roja"></div><div class="sobre">${n} · ${sobre}</div><h2 class="tit2" style="margin-top:0">${tit}</h2>`;
  const MES = ym => window.G.F.mes(ym);
  const sumaM = (ym, n) => { const d = new Date(+ym.slice(0, 4), +ym.slice(5, 7) - 1 + n, 1); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0'); };
  const cache = {};
  async function api(parte) {
    if (cache[parte]) return cache[parte];
    const r = await fetch('/api/pentagono/plan?parte=' + parte, { credentials: 'same-origin' });
    const j = await r.json();
    if (!r.ok || j.error) throw new Error(j.error || 'No se pudo leer el plan de valor');
    const w = j.wacc ?? (j.presupuesto || {}).wacc;          // WACC del cálculo, no escrito a mano (auditoría 24/11/2026)
    const uvj = (j.unidades || {}).ultima_ventana || ((j.unidad_12m || {}).ventanas || []).slice(-1)[0] || {};
    if (uvj.wacc != null) FU_UN = FU_UN0 + ` WACC del Pentágono (costo efectivo medido): ${pc(uvj.wacc)} en los 12 meses a ${MES(uvj.ym)}` + (w != null ? `; ${pc(w)} en el último ejercicio cerrado (composición por factura).` : '.');
    else if (w != null) FU_UN = FU_UN0 + ` WACC ${pc(w)} (costo efectivo medido, el del Pentágono).`;
    const vu = uvj.ym;
    if (vu) UV = MES(vu);                                     // ventana de los óptimos por unidad (plan_valor/datos/unidades.json)
    AVISO_UN = (j.unidades || {}).aviso_vencido || j.aviso_vencido || AVISO_UN;
    return (cache[parte] = j);
  }
  const NOM = { fito: 'Fitosanitarios', fert: 'Fertilizantes', sem: 'Semillas', var: 'Varios', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios' };
  const ORDEN = ['fito', 'fert', 'sem', 'var', 'comb', 'gra', 'serv'];
  const GRUPO = { servicio: 'Servicio al cliente', cobro: 'Cobro', stock: 'Stock', compra: 'Compra', financiacion: 'Financiación', precio: 'Precio', escala: 'Escala', riesgo: 'Riesgo' };
  const FU_UN0 = 'Fuente: EVA oficial de cada unidad del pentágono (12 meses móviles, Σ = DESAB) y EVA por factura con costeo por actividad (motor de mix, EJ26), réplica de Clarion.';
  let UV = 'la última ventana';
  let AVISO_UN = null;   // óptimos por unidad armados con una ventana anterior al último mes del Pentágono
  let FU_UN = FU_UN0 + ' WACC: costo efectivo medido (el del Pentágono).';
  const nav = (act) => `<div class="ctrl" style="margin:8px 0 2px">${[['plan', 'Portada del plan'], ['plan-unidades', 'Unidades de negocio'], ['plan-presupuesto', 'Presupuesto óptimo EJ27'], ['plan-caja', 'Caja multiescala'], ['plan-valor', 'Valor y solvencia'], ['plan-eva', 'EVA positivo']]
    .map(([h, t]) => `<a class="nota" href="#/${h}" style="margin-right:14px;${h === act ? 'font-weight:700;color:var(--tinta)' : ''}">${t}</a>`).join('')}</div>`;

  async function guardarVersion(msg, luego) {
    const nombre = prompt('Nombre de la versión (por ejemplo «Presupuesto aprobado diciembre»):', '');
    if (!nombre) return;
    const nota = prompt('Nota (qué cambió o por qué se guarda):', '') || '';
    msg.textContent = 'Guardando la versión…';
    const r = await fetch('/api/pentagono/plan/versiones/fijar', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nombre, nota }) });
    const j = await r.json();
    if (!r.ok || j.error) { msg.textContent = j.error || 'No se pudo guardar.'; return; }
    msg.textContent = 'Versión ' + j.id + ' guardada.';
    Object.keys(cache).forEach(k => delete cache[k]);
    if (luego) luego();
  }

  // =================================================================== 1 · portada
  async function vPlan(app) {
    const P = await api('portada');
    const op = P.unidades.optimos, pr = P.presupuesto, cj = pr.caja, sv = pr.solvencia || {};
    const evaU = ORDEN.map(h => (op[h] || {}).eva_unidad_12m || 0);
    const evaHoy = evaU.reduce((a, b) => a + b, 0);
    const palU = ORDEN.map(h => (op[h] || {}).eva_palancas_sin_doble_conteo || 0);
    const cajaLib = -(pr.palancas || []).reduce((a, p) => a + (p.capital_fin || 0), 0);
    const anual = pr.eva_palancas_anual_pleno;
    app.innerHTML = `${AVISO_UN ? `<div class="aviso">${esc(AVISO_UN)}</div>` : ''}${encab('Plan de creación de valor · EJ27', 'Sin subir precios ni tomar deuda, DESAB puede llevar el EVA a positivo este ejercicio',
      `Las palancas del plan suman ${mus(anual)} de EVA por año a régimen y liberan ${mu(cajaLib)} de capital. Con ellas la caja del EJ27 no se vuelve negativa: el mínimo pasa de ${mu(cj.base.minimo.usd_m)} a ${mu(cj.optimo.minimo.usd_m)}. Cifras en USD.`)}
      ${nav('plan')}
      <div class="kpis k6">${kpi('EVA de las unidades', mus(evaHoy), '12 meses a octubre de 2026', evaHoy >= 0 ? 'ok' : 'no')}
        ${kpi('EVA de las palancas', mus(anual), 'por año a régimen; ' + mus(pr.eva_palancas_ej27) + ' en EJ27', 'ok')}
        ${kpi('Capital que se libera', mu(cajaLib), 'stock y cobro a junio de 2027')}
        ${kpi('Caja mínima del EJ27', mu(cj.optimo.minimo.usd_m), 'base ' + mu(cj.base.minimo.usd_m) + ' · mínimo exigido ' + mu(cj.caja_minima), cj.optimo.minimo.usd_m >= 0 ? 'av' : 'no')}
        ${kpi('Altman Z″', nf(sv.ej27_optimo && sv.ej27_optimo.z), 'EJ26 ' + nf(sv.ej26 && sv.ej26.z) + ' · base EJ27 ' + nf(sv.ej27_base && sv.ej27_base.z), 'ok')}
        ${kpi('Deuda bancaria nueva', 'USD 0', 'techo de Donaldson negativo', 'ok')}</div>
      <div class="rejilla r2" style="margin-top:14px">
        ${graf('pv-casc', 'Del EVA de hoy al EVA con el plan', `M USD por año, después de impuestos: EVA de las unidades (12 meses a ${UV}) más cada palanca sin doble conteo`, FU_UN, 'alto')}
        ${graf('pv-un', 'Cada unidad hoy y con sus palancas', 'EVA en M USD por año; tocá una barra para abrir la unidad', FU_UN, 'alto')}</div>
      ${sec(1, 'Restricciones', 'El plan respeta cuatro límites')}
      <div class="tabla-env"><table class="t"><tbody>${Object.entries(P.restricciones || {}).map(([k, v]) => `<tr><td class="izq"><b>${esc(k[0].toUpperCase() + k.slice(1))}</b></td><td class="izq">${esc(v)}</td></tr>`).join('')}</tbody></table></div>
      ${sec(2, 'Gemelo digital', 'Lo que propusieron los agentes y en qué estado está')}
      <p class="lead">Cada propuesta salió del mellizo digital con las herramientas de la plataforma, pasó por la escala de autorizaciones y espera la decisión de la persona que corresponde. Montos en USD.</p>
      <div class="tabla-env" style="max-height:520px"><table class="t"><thead><tr><th>#</th><th>Propuesta</th><th>Propone</th><th>EVA por año</th><th>Caja</th><th>Decide</th><th>Último dictamen</th></tr></thead><tbody>
        ${(P.propuestas || []).filter(p => p.id >= 15).map(p => `<tr><td>${p.id}</td><td class="izq">${esc(p.titulo)}</td><td class="izq">${esc(p.agente)}</td><td class="${sg(p.eva)}">${p.eva ? 'USD ' + window.G.F.usd(p.eva) : '–'}</td><td class="${sg(p.caja)}">${p.caja ? 'USD ' + window.G.F.usd(p.caja) : '–'}</td><td class="izq">${esc(p.aprueba)}</td><td class="izq" title="${esc(p.ultimo_dictamen ? p.ultimo_dictamen.motivo : '')}">${p.ultimo_dictamen ? esc(p.ultimo_dictamen.puesto + ': ' + p.ultimo_dictamen.dictamen.replace('_', ' ')) : '–'}</td></tr>`).join('')}</tbody></table></div>
      <div class="fuente">Fuente: bandeja del mellizo digital (agentes.sqlite). Las corridas del 22/11/2026 se hicieron desde Claude Code con el plan Team, con las mismas herramientas del motor.</div>
      ${sec(3, 'Valor', 'Dos tasas que no se mezclan')}
      <div class="recuadro"><p>${esc((P.valor.lectura || [])[0] || '')}</p></div>
      <p class="lead">${esc((P.valor.lectura || [])[1] || '')}</p>`;
    // cascada
    const pasos = [{ n: 'EVA hoy', v: evaHoy, total: true, color: evaHoy >= 0 ? G.C.sube : G.C.baja, tip: G.tTip(`EVA de las unidades · 12 meses a ${UV}`, ORDEN.map((h, i) => [NOM[h], mus(evaU[i])])) }];
    const porG = {};
    ORDEN.forEach(h => ((op[h] || {}).palancas || []).forEach(p => { if (p.eva == null) return; const k = h + '|' + p.grupo; porG[k] = Math.max(porG[k] || 0, p.eva); }));
    const agg = {};
    Object.entries(porG).forEach(([k, v]) => { const g = k.split('|')[1]; agg[g] = (agg[g] || 0) + v; });
    Object.entries(agg).filter(([, v]) => Math.abs(v) > 0.004).sort((a, b) => b[1] - a[1]).forEach(([g, v]) => pasos.push({ n: GRUPO[g] || g, v,
      tip: G.tTip(GRUPO[g] || g, ORDEN.filter(h => porG[h + '|' + g]).map(h => [NOM[h], mus(porG[h + '|' + g])]), 'Por unidad se toma la mayor palanca del grupo (sin doble conteo)') }));
    const fin = pasos.reduce((a, p) => a + (p.total ? p.v : p.v), 0);
    pasos.push({ n: 'Con el plan', v: fin, total: true, color: fin >= 0 ? G.C.sube : G.C.baja, tip: G.tTip('EVA con el plan', [['EVA hoy', mus(evaHoy)], ['+ palancas', mus(fin - evaHoy)], ['= EVA con el plan', mus(fin)]]) });
    G.cascada('#pv-casc', pasos, { unidad: 'M', medida: 'EVA por año', periodo: `12 m a ${UV} → régimen`, rot: 30 });
    G.barras('#pv-un', { cats: ORDEN.map(h => NOM[h]), series: [
      { n: 'EVA hoy (12 m)', d: evaU, tipo: 'real', tips: ORDEN.map((h, i) => G.tTip(NOM[h], [[`EVA 12 m a ${UV}`, mus(evaU[i])], ['ROIC repetible', pc((op[h] || {}).roic_rep_12m)]])) },
      { n: 'Con palancas', d: evaU.map((v, i) => v + palU[i]), color: '#2B8A3E', tips: ORDEN.map((h, i) => G.tTip(NOM[h], [['EVA hoy', mus(evaU[i])], ['+ palancas sin doble conteo', mus(palU[i])], ['= con palancas', mus(evaU[i] + palU[i])]])) }] },
      { unidad: 'M', medida: 'EVA por año', periodo: `12 m a ${UV} y con palancas`, alClic: i => { sessionStorage.setItem('pv-u', ORDEN[i]); location.hash = '#/plan-unidades'; } });
  }

  // =================================================================== 2 · unidades
  async function vUnidades(app) {
    const U = await api('unidades');
    let h = sessionStorage.getItem('pv-u') || 'fito';
    app.innerHTML = `${AVISO_UN ? `<div class="aviso">${esc(AVISO_UN)}</div>` : ''}${encab('Plan de valor · Unidades de negocio', 'Cada unidad, con sus productos, clientes y proveedores',
      'La historia de la operación desde EJ11, la composición de EJ26 con el costo de cada actividad y las palancas de cada unidad, con su EVA y su caja. Cifras en USD.')}
      ${nav('plan-unidades')}
      <div class="ctrl">Unidad ${seg('pu-u', ORDEN.map(x => [x, NOM[x]]), h)}</div><div id="pu-c"></div>`;
    onSeg('pu-u', v => { h = v; sessionStorage.setItem('pv-u', v); pintar(); });
    function pintar() {
      const o = U.optimos[h] || {}, c = (U.composicion.EJ26 || {})[h], hi = U.historia_operacion[h] || [], pv = ((U.proveedores || {})[h] || {})['2026'];
      const cd = c && c.clientes_destructores, ca = cd && cd.causa || {};
      const tit = {
        fito: 'El EVA de Fitosanitarios lo explica el costo de atender a 1.201 clientes chicos, no el margen',
        fert: 'Fertilizantes inmoviliza 130 días de stock contra 84 en sus mejores años',
        sem: 'Semillas crea valor con actividades, pero depende de un solo proveedor',
        var: 'Varios es chico: su palanca es el stock', comb: 'Combustibles es la unidad que mejor rinde y la más expuesta a un solo proveedor',
        gra: 'Granos gana con escala y servicio, no con el precio', serv: 'Servicios es recupero de logística: no es una unidad para crecer sola' }[h];
      $('#pu-c').innerHTML = `<h2 class="tit2">${tit}</h2>
        <div class="kpis k6">${kpi('EVA de la unidad', mus(o.eva_unidad_12m), `12 meses a ${UV} (oficial)`, (o.eva_unidad_12m || 0) >= 0 ? 'ok' : 'no')}
          ${kpi('ROIC repetible', pc(o.roic_rep_12m), 'contra WACC ' + pc((((U.unidad_12m || {}).ventanas || []).slice(-1)[0] || {}).wacc ?? U.wacc) + ' (mismos 12 meses)')}
          ${kpi('Palancas', mus(o.eva_palancas_sin_doble_conteo), 'EVA por año, sin doble conteo', 'ok')}
          ${kpi('Caja que liberan', mu(o.caja_palancas), 'capital de trabajo')}
          ${c ? kpi('Clientes con EVA negativo', cd.n + ' de ' + c.clientes.n, 'EVA ' + mus(cd.eva) + ' en EJ26', 'no') : kpi('Lectura', '—', '')}
          ${pv ? kpi('Proveedores', pv.proveedores + ' · Corteva ' + pc(pv.corteva_pct), 'concentración ' + nf(pv.hhi, 2)) : kpi('Proveedores', '—', '')}</div>
        ${o.lectura ? `<div class="recuadro"><p>${esc(o.lectura)}</p></div>` : ''}
        ${hi.length ? `<div class="rejilla r2" style="margin-top:14px">${graf('pu-h', 'Ventas y EVA de la operación por ejercicio', 'M USD por ejercicio (julio–junio); EJ27 parcial a la fecha', FU_UN, 'alto')}${graf('pu-d', 'Días de cobro y de stock', 'Días; cobro ponderado por venta, stock ponderado por costo', FU_UN, 'alto')}</div>` : ''}
        ${c ? `<div class="rejilla r2" style="margin-top:14px">${graf('pu-b', 'Curva ballena de clientes', '% de clientes ordenados de mayor a menor EVA contra el EVA acumulado, M USD, EJ26 con actividades', FU_UN, 'alto')}${graf('pu-k', 'De qué está hecho el EVA de los clientes con EVA negativo', 'M USD después de impuestos, EJ26', FU_UN, 'alto')}</div>` : ''}
        ${sec('A', 'Palancas', 'Qué cambiar, cuánto vale y qué riesgo tiene')}
        <div class="tabla-env"><table class="t"><thead><tr><th>Palanca</th><th>Grupo</th><th>EVA por año</th><th>Caja</th><th>Riesgo</th><th>Evidencia</th></tr></thead><tbody>
          ${(o.palancas || []).map(p => `<tr><td class="izq">${esc(p.t)}</td><td class="izq">${esc(GRUPO[p.grupo] || p.grupo)}</td><td class="${sg(p.eva)}">${mus(p.eva)}</td><td>${p.caja ? mu(p.caja) : '–'}</td><td class="izq">${esc(p.riesgo)}</td><td class="izq nota">${esc(p.evidencia)}</td></tr>`).join('')}</tbody></table></div>
        ${c ? `${sec('B', 'Productos', 'Los 25 productos de más venta, contra el margen que paga su capital')}
        <div class="tabla-env" style="max-height:420px"><table class="t"><thead><tr><th>Producto</th><th>Venta EJ26</th><th>Margen</th><th>Margen mínimo</th><th>EVA (miles USD)</th><th>Clientes</th></tr></thead><tbody>
          ${c.productos_top.map(p => `<tr><td class="izq">${esc(p.producto)}</td><td>${mu(p.ventas)}</td><td class="${p.margen_pct >= p.m_min ? 'pos' : 'neg'}">${pc(p.margen_pct)}</td><td>${pc(p.m_min)}</td><td class="${sg(p.eva)}">${nf(p.eva, 1)}</td><td>${p.clientes}</td></tr>`).join('')}</tbody></table></div>
        <p class="nota">Margen mínimo = WACC × capital del producto ÷ venta ÷ (1 − t). ${c.productos_bajo_minimo.n} productos con ${mu(c.productos_bajo_minimo.ventas)} de venta quedan debajo.</p>` : ''}
        ${pv ? `${sec('C', 'Proveedores', 'A quién le compra la unidad y con qué plan')}
        <div class="rejilla r2"><div class="tabla-env"><table class="t"><thead><tr><th>Proveedor</th><th>Compras EJ26</th><th>%</th><th>Notas de crédito</th></tr></thead><tbody>
          ${pv.top.map(t => `<tr><td class="izq">${esc(t.nombre)}</td><td>${mu(t.usd)}</td><td>${pc(t.pct)}</td><td>${t.nc ? mu(t.nc) : '–'}</td></tr>`).join('')}</tbody></table></div>
          <div class="tabla-env"><table class="t"><thead><tr><th>Plan</th><th>Compras</th><th>Tasa implícita</th></tr></thead><tbody>
          ${pv.planes.map(t => `<tr><td class="izq">${t.grupo === 'corteva' ? 'Corteva' : 'Resto'} · condición ${t.cond}</td><td>${mu(t.usd)}</td><td>${t.tasa == null ? '–' : pc(t.tasa)}</td></tr>`).join('')}</tbody></table></div></div>
        <p class="nota">Compras brutas ${mu(pv.compras_brutas)} y notas de crédito de proveedores ${mu(pv.notas_credito)} en EJ26. Tasa implícita: precio financiado contra contado del mismo producto y mes (financiamiento/medir.py).</p>` : ''}`;
      if (hi.length) {
        const x = hi.map(r => 'EJ' + String(r.ej).slice(2));
        G.barras('#pu-h', { cats: x, series: [{ n: 'Ventas', d: hi.map(r => r.ventas), tipo: 'real', tips: hi.map(r => G.tTip('EJ' + String(r.ej).slice(2), [['Ventas', mu(r.ventas)], ['Margen', mu(r.margen) + ' (' + pc(r.margen_pct) + ')'], ['+ interés de proveedores', mu(r.interes_prov)], ['− WACC × capital ' + mu(r.capital), ''], ['= EVA de la operación', mus(r.eva_operacion)]])) }] },
          { unidad: 'M', medida: 'Ventas', lineas: [{ n: 'EVA de la operación', d: hi.map(r => r.eva_operacion), color: '#2B8A3E' }] });
        G.lineas('#pu-d', { x, series: [{ n: 'Días de cobro', d: hi.map(r => r.dias_cobro) }, { n: 'Días de stock', d: hi.map(r => r.dias_stock), color: '#2B8A3E' }] }, { unidad: 'd' });
      }
      if (c) {
        const cv = c.clientes.curva;
        G.lineas('#pu-b', { x: cv.map(p => nf(p.pct * 100, 0) + ' %'), series: [{ n: 'EVA acumulado', d: cv.map(p => p.eva), area: true }] }, { unidad: 'M', marcas: [] });
        G.barras('#pu-k', { cats: ['Margen + bonificación', 'Actividades (pedidos chicos)', 'Otras actividades', 'Cargo de capital neto', 'EVA'], series: [{ n: 'M USD',
          d: [ca.margen_mas_bonif, -ca.actividades_en_pedidos_chicos, -(ca.actividades - ca.actividades_en_pedidos_chicos), -ca.cargo_capital_neto, cd.eva],
          colores: [G.C.sube, G.C.baja, G.C.baja, G.C.baja, cd.eva >= 0 ? G.C.sube : G.C.baja],
          tips: [G.tTip('Margen + bonificación', [['(margen + bonif.) × (1 − t)', mu(ca.margen_mas_bonif)]]), G.tTip('Pedidos chicos', [['actividades en facturas < 1.000 USD × (1 − t)', mu(ca.actividades_en_pedidos_chicos)]]),
            G.tTip('Otras actividades', [['actividades restantes × (1 − t)', mu(ca.actividades - ca.actividades_en_pedidos_chicos)]]), G.tTip('Capital', [['WACC × capital − interés de proveedores', mu(ca.cargo_capital_neto)]]),
            G.tTip('EVA de los clientes con EVA negativo', [['Clientes', String(cd.n)], ['EVA', mus(cd.eva)], ['Valor de dejarlos', mu(ca.valor_de_dejarlos) + ' (sólo lo evitable)']])] }] },
          { unidad: 'M', medida: 'Clientes con EVA negativo', periodo: 'EJ26', rot: 20 });
      }
    }
    pintar();
  }

  // =================================================================== 3 · presupuesto
  async function vPresupuesto(app) {
    const P = await api('presupuesto');
    const m = P.meses, b = P.eerr.base, o = P.eerr.optimo;
    const L = ['Ventas', 'Costo de ventas', 'Bonificaciones y recuperos', 'Otros ingresos operativos', 'Gastos: variable', 'Gastos: fijo', 'Gastos: semifijo y no recurrente', 'Amortizaciones', 'Resultados financieros'];
    const res = s => m.map((_, i) => L.reduce((a, k) => a + ((s.mes[k] || [])[i] || 0), 0));
    const rb = res(b), ro = res(o);
    // estado de resultados de gestión: real desde EJ11 y todos los presupuestos con las mismas líneas (pentagono/resultados.py)
    const RR = await (async () => { const r = await fetch('/api/pentagono/resultados', { credentials: 'same-origin' }); const j = await r.json(); if (!r.ok || j.error) throw new Error(j.error || 'resultados'); return j; })();
    const NIV = [['Ventas', 'Ventas'], ['Margen bruto', 'Utilidad bruta'], ['Contribución marginal', 'Utilidad marginal'], ['Gastos de estructura', 'Gastos fijos (estructura)'],
      ['EBITDA', 'EBITDA'], ['EBIT', 'EBIT'], ['NOPAT', 'NOPAT'], ['EBT', 'EBT'], ['Resultado neto', 'Utilidad neta']];
    const IXR = Object.fromEntries(RR.meses.map((x, i) => [x, i]));
    const mesesEj = e => Array.from({ length: 12 }, (_, i) => { const mm = (i + 6) % 12 + 1, y = e - 1 + (i >= 6 ? 1 : 0); return y + '-' + String(mm).padStart(2, '0'); });
    const ejHasta = +RR.hasta.slice(0, 4) + (+RR.hasta.slice(5, 7) >= 7 ? 1 : 0);
    const EJS = []; for (let e = 2011; e <= Math.max(ejHasta, 2027); e++) EJS.push(e);
    const PRES = (RR.presupuestos || []).filter(p => p.meses && p.meses.length && p.lineas);
    // lo real llega hasta el último mes con costo cargado que el presupuesto ya toma como real (no los meses a medio cargar)
    const ORG = (RR.presupuestos || []).find(p => p.id === 'org');
    const CIE = await (async () => { try { const r = await fetch('/api/pentagono/cierre', { credentials: 'same-origin' }); return await r.json(); } catch (e) { return {}; } })();
    const REAL_HASTA = (ORG && ORG.real_hasta) || RR.cerrado || RR.hasta;
    const CERRADO = CIE.cerrado_hasta || null;                                     // cierre contable formal
    const realDe = (l, x) => { const a = RR.real[l]; const i = IXR[x]; return a && i != null && x <= REAL_HASTA ? a[i] : null; };
    const presDe = (p, l, x) => { if (!p || !p.lineas[l]) return null; const i = p.meses.indexOf(x); return i >= 0 ? p.lineas[l][i] : null; };
    const st = { ej: 2027, cmp: 'real-base', niv: 'Resultado neto', pid: '' };
    const verSel = () => PRES.find(p => p.id === st.pid && String(p.id).startsWith('ver')) || PRES.find(p => String(p.id).startsWith('ver') && p.ej === st.ej);
    const opciones = e => {
      const ps = PRES.filter(p => p.ej === e);
      if (e === 2027) return [['real-base', 'Real contra base'], ['real-opt', 'Real contra óptimo'], ['real-mod', 'Real contra estimación estadística'],
        ['real-ver', 'Real contra una versión'], ['opt-base', 'Óptimo contra base'], ['mod-base', 'Estimación contra base'], ['real-ant', 'Real contra año anterior']];
      return (ps.length ? [['real-pres', 'Real contra presupuesto']] : []).concat([['real-ant', 'Real contra año anterior']]);
    };
    app.innerHTML = `${encab('Plan de valor · Presupuesto y resultados', 'Con las palancas el EJ27 cierra con ' + mu(o.total.resultado) + ' antes de impuesto, contra ' + mu(b.total.resultado) + ' de la base',
      `La base es el presupuesto por organigrama y no cambia con el plan. El óptimo es esa misma base más las palancas. Elegí el ejercicio, qué comparar y el nivel del estado de resultados. Lo real va desde EJ11. USD.`)}
      ${nav('plan-presupuesto')}
      <div class="ctrl">Ejercicio <select id="pp-ej">${EJS.map(e => `<option value="${e}" ${e === st.ej ? 'selected' : ''}>EJ${String(e).slice(2)} (${e - 1}/${String(e).slice(2)})</option>`).join('')}</select>
        <b style="margin-left:12px">Comparar</b> <span id="pp-cmpw"></span> <select id="pp-pid" style="display:none;max-width:320px"></select></div>
      <div class="ctrl">Nivel ${seg('pp-n', NIV, st.niv)}</div>
      <div class="recuadro especial"><p><b>Cambiar lo futuro.</b> La estimación de los meses que faltan se edita partida por partida en el
        <a href="/#/ppto-org" target="_blank">presupuesto por organigrama</a> (cliente × rubro, cuenta × concepto): cada cambio queda guardado con su autor,
        su fecha y la aprobación de la cadena de mando. Después de editar, <button type="button" id="pp-rec" class="btn-mes">recalculá el plan con los cambios</button>
        y la base, el óptimo y estas comparaciones se actualizan. <button type="button" id="pp-ver" class="btn-mes">Guardar una versión</button> congela el presupuesto
        (base, óptimo y estimación) y la caja día por día para compararlos después contra lo real. <span id="pp-rec-m" class="nota"></span></p></div>
      <div id="pp-k"></div>
      <div class="rejilla r2" style="margin-top:14px">${graf('pp-r', '<span id="pp-rt">Mes a mes</span>', '<span id="pp-rs"></span>', 'Fuente: estado de resultados de gestión (réplica de Clarion desde jul-22; antes, la serie del Tablero Dirección), presupuesto por organigrama y plan de valor.', 'alto')}
        ${graf('pp-ac', 'Acumulado del ejercicio', 'M USD acumulados desde julio; sólida la primera serie, con contorno la segunda', '', 'alto')}</div>
      <div class="rejilla r2" style="margin-top:14px">${graf('pp-dv', '<span id="pp-dvt">Desvío mes a mes</span>', 'M USD; verde = favorable, rojo = desfavorable (IBCS). En gastos, gastar menos es favorable.', '', 'alto')}
        ${graf('pp-dva', 'Desvío acumulado', 'M USD acumulados desde julio; verde = favorable, rojo = desfavorable', '', 'alto')}</div>
      ${sec(1, 'Estado de resultados', 'Los nueve niveles, mes por mes, con su desvío')}
      <div class="tabla-env" id="pp-t"></div>
      ${sec('B', 'Exactitud', 'Qué tan bien estima cada método, probado contra lo real de 13 ejercicios')}
      <p class="lead">Para cada ejercicio de EJ14 a EJ26, cada método pronosticó los doce meses sólo con lo que se sabía en el junio anterior, y se comparó contra lo real de Clarion. La estimación estadística usa el ganador de cada línea.</p>
      <div class="tabla-env" id="pp-bt"></div>
      ${sec(2, 'Palancas', 'Qué agrega cada palanca al resultado del EJ27')}
      ${graf('pp-p', 'Palancas mes a mes', 'Efecto en el resultado antes de impuesto, M USD; stock y cobro mueven capital, no resultado', 'Fuente: plan_valor/presupuesto.py', 'alto')}
      ${sec(3, 'Apertura', 'De la unidad al cliente, y del concepto a la cuenta')}
      <p class="lead">Insumos por rubro, plaza y cliente (los 40 de más venta de cada rubro) del presupuesto EJ27. Tocá un cliente para abrir su ficha y bajar a las facturas en la plataforma. Gastos por concepto y cuenta.</p>
      <div id="pp-a"></div>`;
    const pal = P.palancas.filter(p => p.pl_mes.some(v => v));
    G.barras('#pp-p', { cats: m, series: pal.map((p, i) => ({ n: p.t, d: p.pl_mes, apilado: true, color: G.C.s[i % 8] })) }, { unidad: 'M' });
    function series(nivel) {
      const mm = mesesEj(st.ej), ps = PRES.filter(p => p.ej === st.ej);
      const base = PRES.find(p => p.id === 'org'), opt = PRES.find(p => p.id === 'plan_optimo'), pres = PRES.find(p => p.id === st.pid) || ps.find(p => p.completo) || ps[0];
      const ant = x => realDe(nivel, (+x.slice(0, 4) - 1) + x.slice(4));
      const R_ = x => realDe(nivel, x);
      const def = {
        'real-base': [['Real', R_], ['Base (organigrama)', x => presDe(base, nivel, x)]],
        'real-opt': [['Real', R_], ['Óptimo del plan', x => presDe(opt, nivel, x)]],
        'opt-base': [['Óptimo del plan', x => presDe(opt, nivel, x)], ['Base (organigrama)', x => presDe(base, nivel, x)]],
        'real-pres': [['Real', R_], [pres ? pres.nombre : 'Presupuesto', x => presDe(pres, nivel, x)]],
        'real-mod': [['Real', R_], ['Estimación estadística', x => presDe(PRES.find(p => p.id === 'modelo'), nivel, x)]],
        'mod-base': [['Estimación estadística', x => presDe(PRES.find(p => p.id === 'modelo'), nivel, x)], ['Base (organigrama)', x => presDe(base, nivel, x)]],
        'real-ver': [['Real', R_], [verSel() ? verSel().nombre : 'Versión (no hay guardadas)', x => presDe(verSel(), nivel, x)]],
        'real-ant': [['Real', R_], ['Real año anterior', ant]] }[st.cmp];
      return { mm, a: { n: def[0][0], d: mm.map(def[0][1]) }, b: { n: def[1][0], d: mm.map(def[1][1]) }, pres };
    }
    function pintar() {
      const ops = opciones(st.ej);
      if (!ops.some(o_ => o_[0] === st.cmp)) st.cmp = ops[0][0];
      $('#pp-cmpw').innerHTML = seg('pp-cmp', ops, st.cmp);
      onSeg('pp-cmp', v => { st.cmp = v; pintar(); });
      const ps = PRES.filter(p => p.ej === st.ej && (st.cmp === 'real-ver' ? String(p.id).startsWith('ver') : !String(p.id).startsWith('ver')));
      const sel = $('#pp-pid');
      sel.style.display = (st.cmp === 'real-pres' && ps.length > 1) || st.cmp === 'real-ver' ? '' : 'none';
      sel.innerHTML = ps.length ? ps.map(p => `<option value="${p.id}" ${p.id === st.pid ? 'selected' : ''}>${esc(p.nombre)}</option>`).join('') : '<option value="">Todavía no hay versiones guardadas</option>';
      sel.onchange = () => { st.pid = sel.value; pintar(); };
      const S_ = series(st.niv), lbl = (NIV.find(n => n[0] === st.niv) || [])[1];
      const M6 = v => v == null ? null : v / 1e6;
      const sum = d => d.reduce((x, v) => v == null ? x : x + v, 0), hay = d => d.some(v => v != null);
      const sa = sum(S_.a.d), sb = sum(S_.b.d.map((v, i) => S_.a.d[i] == null && S_.a.n === 'Real' ? null : v));      // mismo período que lo real
      const sbAll = sum(S_.b.d);
      const desv = sa - sb;
      const favorable = st.niv === 'Gastos de estructura' ? desv >= 0 : desv >= 0;
      $('#pp-k').innerHTML = `<div class="kpis k4">${kpi(lbl + ' · ' + S_.a.n, hay(S_.a.d) ? mu(M6(sa)) : '–', S_.a.n === 'Real' ? 'meses con real del EJ' + String(st.ej).slice(2) : 'ejercicio')}
        ${kpi(lbl + ' · ' + S_.b.n, hay(S_.b.d) ? mu(M6(sb)) : 'sin dato', S_.a.n === 'Real' ? 'mismos meses · ejercicio ' + mu(M6(sbAll)) : 'ejercicio')}
        ${kpi('Desvío', hay(S_.a.d) && hay(S_.b.d) ? mus(M6(desv)) : '–', S_.a.n + ' − ' + S_.b.n, hay(S_.b.d) ? (favorable ? 'ok' : 'no') : '')}
        ${kpi('Desvío %', hay(S_.b.d) && sb && Math.abs(sb) >= 0.1 * Math.abs(sa) && Math.abs(sb) >= 5e4 ? nf(desv / Math.abs(sb) * 100, 1) + ' %' : 'no aplica', hay(S_.b.d) && sb && (Math.abs(sb) < 0.1 * Math.abs(sa) || Math.abs(sb) < 5e4) ? S_.b.n.toLowerCase() + ' cercano a cero' : 'sobre ' + S_.b.n.toLowerCase())}</div>
        ${S_.pres && S_.pres.nota && st.cmp === 'real-pres' ? `<p class="nota">${esc(S_.pres.nota)}</p>` : ''}
        ${st.niv === 'NOPAT' ? `<p class="nota">${esc('NOPAT real: método del pentágono ((resultado + interés implícito de proveedores) × 0,65). NOPAT de los presupuestos: EBIT × 0,65.')}</p>` : ''}`;
      $('#pp-rt').textContent = lbl + ': ' + S_.a.n.toLowerCase() + ' contra ' + S_.b.n.toLowerCase();
      $('#pp-rs').textContent = 'M USD por mes, EJ' + String(st.ej).slice(2) + ' (julio a junio); real hasta ' + MES(REAL_HASTA);
      const tipo = n => /^Real$/.test(n) ? 'real' : 'ppto';
      G.barras('#pp-r', { cats: S_.mm, series: [
        { n: S_.b.n, d: S_.b.d.map(M6), tipo: S_.b.n === 'Real año anterior' ? 'ant' : 'ppto' },
        { n: S_.a.n, d: S_.a.d.map(M6), tipo: tipo(S_.a.n) === 'real' ? 'real' : undefined, color: tipo(S_.a.n) === 'real' ? undefined : '#2B8A3E',
          tips: S_.mm.map((x, i) => G.tTip(MES(x) + ' · ' + lbl, [[S_.a.n, mu(M6(S_.a.d[i]))], [S_.b.n, mu(M6(S_.b.d[i]))], ['Desvío = ' + S_.a.n + ' − ' + S_.b.n, S_.a.d[i] == null || S_.b.d[i] == null ? '–' : mus(M6(S_.a.d[i] - S_.b.d[i]))]])) }] }, { unidad: 'M' });
      const acum = d => { let x = 0; return d.map(v => v == null ? null : (x += v) / 1e6); };
      G.lineas('#pp-ac', { x: S_.mm, series: [{ n: S_.a.n, d: acum(S_.a.d), color: tipo(S_.a.n) === 'real' ? '#1D1D1B' : '#2B8A3E' }, { n: S_.b.n, d: acum(S_.b.d), color: '#A7A9AC', punteada: true }] }, { unidad: 'M', xFmt: MES });
      // IBCS: desvío = primera serie − segunda; favorable verde y desfavorable rojo (en gastos la línea ya viene negativa: un desvío positivo es menos gasto)
      const dv = S_.mm.map((x, i) => S_.a.d[i] == null || S_.b.d[i] == null ? null : (S_.a.d[i] - S_.b.d[i]) / 1e6);
      let ac_ = 0; const dva = dv.map(v => v == null ? null : (ac_ += v));
      const colD = v => v == null ? '#ccc' : v >= 0 ? G.C.sube : G.C.baja;
      $('#pp-dvt').textContent = 'Desvío mes a mes: ' + S_.a.n.toLowerCase() + ' − ' + S_.b.n.toLowerCase();
      G.barras('#pp-dv', { cats: S_.mm, series: [{ n: 'Desvío', d: dv, colores: dv.map(colD),
        tips: S_.mm.map((x, i) => G.tTip(MES(x) + ' · ' + lbl, [[S_.a.n, mu(M6(S_.a.d[i]))], ['− ' + S_.b.n, mu(M6(S_.b.d[i]))], ['= Desvío', dv[i] == null ? '–' : mus(dv[i])], ['Lectura', dv[i] == null ? 'sin dato' : dv[i] >= 0 ? 'favorable' : 'desfavorable']])) }] }, { unidad: 'M' });
      G.barras('#pp-dva', { cats: S_.mm, series: [{ n: 'Desvío acumulado', d: dva, colores: dva.map(colD),
        tips: S_.mm.map((x, i) => G.tTip('Acumulado a ' + MES(x), [['Desvío acumulado', dva[i] == null ? '–' : mus(dva[i])]])) }] }, { unidad: 'M' });
      // tabla: los nueve niveles, primera serie, segunda serie y desvío
      const filas = NIV.map(([k, n]) => { const s = series(k); return { n, a: s.a, b: s.b }; });
      $('#pp-t').innerHTML = `<table class="t"><thead><tr><th>Nivel (M USD)</th><th></th>${S_.mm.map(x => `<th class="${x <= REAL_HASTA ? '' : 'nota'}">${MES(x)}${CERRADO && x > CERRADO && x <= REAL_HASTA ? '<div class="chico">provisorio</div>' : ''}</th>`).join('')}<th>EJ${String(st.ej).slice(2)}</th></tr></thead><tbody>
        ${filas.map(f => { const dd = f.a.d.map((v, i) => v == null || f.b.d[i] == null ? null : v - f.b.d[i]);
          return `<tr class="sub"><td class="izq" rowspan="3"><b>${f.n}</b></td><td class="izq">${f.a.n}</td>${f.a.d.map(v => `<td>${v == null ? '–' : nf(v / 1e6)}</td>`).join('')}<td><b>${hay(f.a.d) ? nf(sum(f.a.d) / 1e6) : '–'}</b></td></tr>
            <tr><td class="izq nota">${esc(f.b.n)}</td>${f.b.d.map(v => `<td class="nota">${v == null ? '–' : nf(v / 1e6)}</td>`).join('')}<td class="nota">${hay(f.b.d) ? nf(sum(f.b.d) / 1e6) : '–'}</td></tr>
            <tr><td class="izq nota">Desvío</td>${dd.map(v => `<td class="${sg(v)}">${v == null ? '' : nf(v / 1e6)}</td>`).join('')}<td class="${sg(sum(dd))}">${hay(dd) ? nf(sum(dd) / 1e6) : ''}</td></tr>`; }).join('')}</tbody></table>
        <p class="nota">Real hasta ${MES(REAL_HASTA)} (último mes con costo cargado que el presupuesto ya toma como real)${CERRADO && REAL_HASTA > CERRADO ? `; desde ${MES(sumaM(CERRADO, 1))} es <b>provisorio</b>: el cierre contable formal llega a ${MES(CERRADO)}` : ''}. Los meses posteriores, aunque tengan movimientos, quedan fuera porque están incompletos. Todo en USD. Utilidad bruta = ventas − costo; utilidad marginal = utilidad bruta + bonificaciones y otros ingresos − gastos variables; gastos fijos = fijos + semifijos; EBIT = EBITDA + amortizaciones; EBT = EBIT + resultados financieros; utilidad neta = EBT − impuesto.</p>`;
    }
    $('#pp-rec').onclick = async () => {
      const m_ = $('#pp-rec-m'); m_.textContent = 'Recalculando…';
      const r = await fetch('/api/pentagono/plan/recalcular', { method: 'POST', credentials: 'same-origin' }); const j = await r.json();
      if (!r.ok || j.error) { m_.textContent = j.error || 'No se pudo recalcular.'; return; }
      Object.keys(cache).forEach(k => delete cache[k]);
      m_.textContent = 'Listo: base ' + mu(j.resultado_base) + ' y óptimo ' + mu(j.resultado_optimo) + ' antes de impuesto (' + j.generado.replace('T', ' ') + ').';
      setTimeout(() => vPresupuesto(app), 900);
    };
    $('#pp-ver').onclick = () => guardarVersion($('#pp-rec-m'), () => setTimeout(() => vPresupuesto(app), 500));
    (async () => { try { const r = await fetch('/api/pentagono/plan?parte=backtest', { credentials: 'same-origin' }); const j = await r.json(); if (!r.ok || j.error) throw new Error(j.error);
      const NM = { anio_anterior: 'Año anterior', tendencia: 'Año anterior × tendencia', perfil3: 'Perfil estacional de 3 años', media12: 'Promedio de 12 meses', holt_winters: 'Holt-Winters',
        proporcion_ventas: '% de la venta (estacional)', proporcion12: '% de la venta (12 meses)', mezcla: 'Mezcla', compuesto: 'Mejor método por línea' };
      const fila = (k, v) => { const g = v.metodos[0], aa = v.metodos.find(m => m.metodo === 'anio_anterior') || {};
        return `<tr><td class="izq">${esc(k)}</td><td class="izq"><b>${esc(NM[v.ganador] || v.ganador)}</b></td><td>${pc(g.error_anual_mediano)}</td><td>${nf(g.error_anual_musd_mediano)}</td><td>${pc(g.wape_mediano)}</td><td class="nota">${pc(aa.error_anual_mediano)}</td></tr>`; };
      $('#pp-bt').innerHTML = `<table class="t"><thead><tr><th>Línea o nivel</th><th>Método ganador</th><th>Error del total del ejercicio</th><th>En M USD</th><th>Error mes a mes</th><th>Con el año anterior</th></tr></thead><tbody>
        ${Object.entries(j.lineas).map(([k, v]) => fila(k, v)).join('')}<tr><td colspan="6" class="nota izq"><b>Niveles</b></td></tr>${Object.entries(j.niveles).map(([k, v]) => fila(k, v)).join('')}</tbody></table>
        <p class="nota">Mediana de los ejercicios ${j.ejercicios_de_prueba[0]}–${j.ejercicios_de_prueba[j.ejercicios_de_prueba.length - 1]}. Error del total = |pronóstico − real| ÷ |real| del ejercicio; mes a mes = Σ|error mensual| ÷ Σ|real|. EBITDA, EBIT y EBT son números chicos: su error en % es alto aunque en USD sea de alrededor de 1 M.</p>`;
    } catch (e) { $('#pp-bt').innerHTML = '<p class="nota">Todavía no se corrió la prueba de métodos (python -m plan_valor.backtest).</p>'; } })();
    $('#pp-ej').onchange = () => { st.ej = +$('#pp-ej').value; st.pid = ''; pintar(); };
    onSeg('pp-n', v => { st.niv = v; pintar(); });
    pintar();
    $('#pp-a').innerHTML = P.arbol.map(r => `<details><summary><b>${esc(r.rubro)}</b> · ventas ${mu(r.ventas)} · margen ${mu(r.margen)}</summary>
      <div class="rejilla r12"><div class="tabla-env"><table class="t"><thead><tr><th>Plaza</th><th>Ventas</th><th>Margen</th></tr></thead><tbody>${r.plazas.map(p => `<tr><td class="izq">${esc(p.plaza)}</td><td>${mu(p.ventas)}</td><td>${mu(p.margen)}</td></tr>`).join('')}</tbody></table></div>
      <div class="tabla-env" style="max-height:380px"><table class="t"><thead><tr><th>Cliente</th><th>Plaza</th>${m.map(x => `<th>${MES(x)}</th>`).join('')}<th>Margen EJ27</th></tr></thead><tbody>
        ${r.clientes.map(c => `<tr><td class="izq">${c.drill ? `<a href="/#/clientes?cliente=${c.cliente}" target="_blank">${esc(c.cliente)}</a>` : esc(c.cliente)}</td><td class="izq">${esc(c.plaza)}</td>${c.ventas_mes.map(v => `<td>${nf(v, 0)}</td>`).join('')}<td>${mu(c.margen)}</td></tr>`).join('')}</tbody></table>
        <p class="nota">Ventas mensuales en miles de USD.</p></div></div></details>`).join('')
      + Object.entries(P.cuentas).filter(([k]) => k.startsWith('Gastos') || k === 'Amortizaciones' || k === 'Resultados financieros').map(([k, rows]) => `<details><summary><b>${esc(k)}</b> · ${mu(rows.reduce((a, r) => a + r.total, 0))} (las 60 cuentas más grandes)</summary>
      <div class="tabla-env" style="max-height:380px"><table class="t"><thead><tr><th>Cuenta</th>${m.map(x => `<th>${MES(x)}</th>`).join('')}<th>EJ27</th></tr></thead><tbody>${rows.map(r => `<tr><td class="izq">${esc(r.cuenta)}</td>${r.mes.map(v => `<td class="${sg(v)}">${nf(v, 0)}</td>`).join('')}<td>${mu(r.total)}</td></tr>`).join('')}</tbody></table>
      <p class="nota">Miles de USD por mes.</p></div></details>`).join('');
  }

  // =================================================================== 4 · caja multiescala
  async function vCaja(app) {
    const P = await api('presupuesto');
    const cj = P.caja, d = cj.diario;
    let esc_ = 'mes';
    const negM = Object.entries(cj.base.mensual || {}).find(([m, v]) => m > (cj.ultimo_real || '').slice(0, 7) && v.min < 0);
    app.innerHTML = `${encab('Plan de valor · Caja del EJ27', (negM ? 'Sin el plan la caja se vuelve negativa en ' + window.G.F.mesL(negM[0]) : 'Sin el plan la caja queda debajo del mínimo') + '; con el plan se sostiene sin deuda nueva',
      `Base: caja día por día validada contra el mayor de Clarion (real hasta el ${esc(cj.ultimo_real)}). Mínimo sin el plan ${mu(cj.base.minimo.usd_m)} el ${esc(cj.base.minimo.fecha)}; con el plan ${mu(cj.optimo.minimo.usd_m)} el ${esc(cj.optimo.minimo.fecha)}. USD al dólar BNA divisa del día.`)}
      ${nav('plan-caja')}
      <div class="kpis k6">${kpi('Mínimo sin el plan', mu(cj.base.minimo.usd_m), cj.base.minimo.fecha, 'no')}${kpi('Mínimo con el plan', mu(cj.optimo.minimo.usd_m), cj.optimo.minimo.fecha, 'av')}
        ${kpi('Si el plan rinde la mitad', mu(cj.optimo_mitad.minimo.usd_m), cj.optimo_mitad.minimo.fecha, 'av')}${kpi('Días debajo del mínimo', String(cj.optimo.dias_bajo_minimo), 'base ' + cj.base.dias_bajo_minimo + ' días')}
        ${kpi('Caja mínima exigida', mu(cj.caja_minima), 'política de Tesorería')}${kpi('Renovaciones del EJ27', mu(cj.renovaciones.reduce((a, r) => a + r.usd_m, 0)), cj.renovaciones.length + ' préstamos, sin deuda nueva')}</div>
      ${graf('pc-d', 'Saldo de caja y bancos, día por día: lo real contra lo estimado y contra el plan', `M USD. Negra: lo real hasta el ${esc(cj.ultimo_real)}. Gris punteada: lo que se había estimado para cada día con la proyección congelada antes (existe desde el 08/11). Azul oscuro escalonada: el saldo de cada mes en el presupuesto EJ27 congelado el 27/10. Desde el último día real: sin el plan, con el plan y con la mitad del plan. Roja: caja mínima`, 'Fuente: tesorería · caja multiescala (mayor de Clarion al BNA del día, con FCI), proyecciones congeladas, meta del presupuesto EJ27 (27/10) y palancas del plan.', 'xalto')}
      <div class="tabla-env" id="pc-rc"></div>
      ${sec('·', 'El plan','En qué consiste el plan: nueve palancas y la renovación de la deuda, sin deuda nueva')}
      <div id="pc-plan"><div class="cargando">Leyendo el plan…</div></div>
      ${graf('pc-mov', 'Movimiento de cada día y acumulado del ejercicio', 'M USD: barras = flujo neto del día con el plan; línea = acumulado desde el 1/7/2026', 'Fuente: caja multiescala y palancas del plan.', 'alto')}
      ${sec('A', 'Puntos clave', 'Dónde cada palanca libera caja, dónde la consume y qué vence')}
      <div class="tabla-env" id="pc-hit"></div>
      ${sec(1, 'Conceptos', 'Real contra presupuestado, concepto por concepto, en la escala que elijas')}
      <div class="ctrl">Escala ${seg('pc-e', [['dia', 'Día'], ['semana', 'Semana'], ['mes', 'Mes'], ['trimestre', 'Trimestre'], ['anio', 'Año']], esc_)}
        <select id="pc-m" style="display:none"></select>
        <b style="margin-left:12px">Comparar contra</b> <select id="pc-v"><option value="">Proyección congelada antes de cada día</option></select>
        <button type="button" id="pc-gv" class="btn-mes">Guardar una versión</button> <span id="pc-gvm" class="nota"></span>
        <span class="nota" style="margin-left:auto">En la escala diaria, tocá un día futuro de «Real o estimado» para cambiar la estimación. Cada cambio se guarda con su motivo.</span></div>
      ${graf('pc-gb', 'Qué entra, qué sale y con cuánto se cierra cada período', 'M USD: barras = entradas (arriba) y salidas (abajo) por grupo; línea negra = saldo al cierre; línea roja = caja mínima. Columnas desde el último día real, estimadas', 'Fuente: caja multiescala (mayor de Clarion al BNA del día y proyección validada), caja base sin las palancas del plan.', 'alto')}
      ${graf('pc-gc', 'Del saldo inicial al saldo final, grupo por grupo', 'M USD en todo el rango de la escala elegida. Tocá un grupo para abrirlo en sus conceptos', '', 'alto')}
      <p class="nota" id="pc-gcn" style="margin-top:-6px"></p>
      <div class="tabla-env" id="pc-t"><div class="cargando">Leyendo la caja…</div></div>
      ${sec('B', 'Exactitud', 'Cómo se estima lo que todavía no tiene comprobante, y qué tan bien acierta')}
      <p class="lead">La caja tiene dos capas. Lo <b>registrado</b> en Clarion que impacta en el futuro entra tal cual: cheques propios y de terceros por su fecha, facturas abiertas con la curva real de pago de cada cliente y proveedor, la deuda por su cronograma y los granos. Lo <b>estimado</b> es lo que todavía no tiene comprobante. Para eso se probaron ocho métodos en cada cierre de mes desde 2013: cada uno pronosticó los 6 meses siguientes sólo con lo que se sabía a ese cierre, y se usa el que menos erró en cada familia.</p>
      <div class="tabla-env" id="pc-bt"></div>
      ${sec(2, 'Historial', 'Cada cambio de estimación, con quién, cuándo y por qué')}
      <div class="tabla-env" id="pc-h" style="max-height:300px"></div>
      <div class="recuadro alerta"><p><b>Diciembre es el punto débil.</b> Stock y cobro recién empiezan a liberar caja: hay ${cj.optimo.dias_bajo_minimo} días debajo de la caja mínima. Se cubre con el plan de caja a 4 semanas del CFO (adelantar cobros grandes y correr pagos postergables), nunca alargando el plazo de Corteva.</p></div>`;
    // los elementos se buscan dentro de la pantalla (no en todo el documento) y nunca devuelven null: si una parte falta,
    // esa parte queda vacía y el resto de la pantalla se dibuja igual (29/11/2026: «Cannot set properties of null» en la 8790)
    const $ = (s, r = app) => (r && r.querySelector(s)) || document.querySelector(s) || document.createElement('div');
    const xs = d.dias.map(x => x.slice(8, 10) + '/' + x.slice(5, 7));
    const lbl = x => x.slice(8, 10) + '/' + x.slice(5, 7);
    // puntos clave: mes en que cada palanca libera (−capital) o consume caja, renovaciones y vencimientos, y los mínimos
    const hitos = [];
    (P.palancas || []).forEach(p => {
      let prev = 0;
      (p.capital_mes || []).forEach((k, i) => {
        const dk = k - prev; prev = k;
        const caja_ = -dk + (p.pl_mes[i] || 0) * 0.65;
        if (Math.abs(caja_) >= 0.05) hitos.push({ dia: P.meses[i] + '-01', mes: P.meses[i], t: p.t, caja: caja_, tipo: caja_ >= 0 ? 'libera' : 'consume' });
      });
    });
    (cj.renovaciones || []).forEach(r => hitos.push({ dia: r.vto, mes: r.vto.slice(0, 7), t: 'Vence ' + r.acreedor + ' (' + (r.tasa ? nf(r.tasa * 100, 2) + ' %' : 'tasa 0') + '): se renueva sin deuda nueva', caja: 0, venc: -r.usd_m, tipo: 'vence' }));
    hitos.sort((a, b) => a.dia < b.dia ? -1 : a.dia > b.dia ? 1 : 0);
    const marcas = [];
    const vistos = new Set();
    hitos.forEach(h => { if (h.dia > cj.ultimo_real && !vistos.has(h.mes + h.tipo)) { vistos.add(h.mes + h.tipo); marcas.push({ x: lbl(h.dia), n: h.tipo === 'vence' ? 'vence deuda' : h.tipo === 'libera' ? 'libera' : 'consume' }); } });
    marcas.push({ x: lbl(cj.base.minimo.fecha), n: 'mínimo sin plan' }, { x: lbl(cj.optimo.minimo.fecha), n: 'mínimo con plan' });
    // real contra estimado y contra el plan: la curva real sólo hasta el último día; las proyecciones arrancan ese día (no pisan lo real)
    const ur = cj.ultimo_real, iur = d.dias.indexOf(ur);
    const desdeUR = a => a.map((v, i) => i >= iur ? v : null);
    const real = d.base.map((v, i) => i <= iur ? v : null);
    const dibujarSaldo = (est, meta, metaNom) => {
      const series = [{ n: 'Real', d: real, color: '#1D1D1B', ancho: 2.8, z: 6, sinEtiqueta: true }];
      if (est && est.some(v => v != null)) series.push({ n: 'Estimado antes de cada día', d: est, color: '#6B6B6B', punteada: true, ancho: 1.6, sinEtiqueta: true });
      if (meta) series.push({ n: 'Presupuesto EJ27 (27/10)', d: meta, color: '#0B3C6E', punteada: true, ancho: 1.4, step: 'end' });
      series.push({ n: 'Sin el plan', d: desdeUR(d.base), color: '#A7A9AC' }, { n: 'Con el plan', d: desdeUR(d.optimo), color: '#2B8A3E' }, { n: 'Mitad del plan', d: desdeUR(d.mitad), color: '#1F5FA8', punteada: true },
        { n: 'Caja mínima', d: d.dias.map(() => cj.caja_minima), color: '#C8102E', punteada: true });
      const tipS = i => G.tTip(d.dias[i], series.filter(s => s.d[i] != null).map(s => [s.n, mu(s.d[i])]).concat(real[i] != null && est && est[i] != null ? [['Real − estimado', mus(real[i] - est[i])]] : [])
        .concat(real[i] != null && meta && meta[i] != null ? [['Real − presupuesto', mus(real[i] - meta[i])]] : []));
      G.lineas($('#pc-d'), { x: xs, series }, { unidad: 'M', marcas, tip: tipS });
      // cuadro mes a mes de lo ya pasado
      const fm = {};
      d.dias.forEach((x, i) => { if (i <= iur) fm[x.slice(0, 7)] = i; });
      $('#pc-rc').innerHTML = `<table class="t"><thead><tr><th>Saldo al cierre (M USD)</th>${Object.keys(fm).map(m => `<th>${MES(m)}${fm[m] === iur && d.dias[iur].slice(8) !== String(new Date(+m.slice(0, 4), +m.slice(5, 7), 0).getDate()) ? ' (al ' + d.dias[iur].slice(8, 10) + ')' : ''}</th>`).join('')}</tr></thead><tbody>
        <tr class="tot"><td class="izq">Real</td>${Object.values(fm).map(i => `<td class="${sg(real[i])}">${nf(real[i])}</td>`).join('')}</tr>
        <tr><td class="izq">Estimado antes de cada día (proyección congelada)</td>${Object.values(fm).map(i => `<td class="nota">${est && est[i] != null ? nf(est[i]) : '–'}</td>`).join('')}</tr>
        <tr><td class="izq">Real − estimado</td>${Object.values(fm).map(i => `<td class="${est && est[i] != null ? sg(real[i] - est[i]) : ''}">${est && est[i] != null ? nf(real[i] - est[i]) : ''}</td>`).join('')}</tr>
        ${meta ? `<tr><td class="izq">Presupuesto EJ27 (meta congelada el 27/10)</td>${Object.values(fm).map(i => `<td class="nota">${nf(meta[i])}</td>`).join('')}</tr>
        <tr><td class="izq">Real − presupuesto</td>${Object.values(fm).map(i => `<td class="${sg(real[i] - meta[i])}">${nf(real[i] - meta[i])}</td>`).join('')}</tr>` : ''}</tbody></table>
        <p class="nota">Lo estimado antes de cada día es la proyección de caja congelada más reciente anterior a ese día; la primera se congeló el 07/11, así que de julio a octubre no hay una estimación diaria con la misma definición de caja. ${meta ? `El presupuesto es «${esc(metaNom)}»: su saldo de disponibilidades al cierre de cada mes ya supone financiamiento para no bajar de la caja mínima, por eso no baja de USD 2,95 M.` : 'No se pudo leer la meta del presupuesto.'} El plan de valor empieza a mover la caja después del último día real: para lo pasado, real y «sin el plan» son lo mismo.</p>`;
    };
    dibujarSaldo(null, null, '');
    (async () => {
      let est = null, meta = null, metaNom = '';
      try {
        // proyección congelada antes de cada día (caja multiescala): sólo existe desde la primera foto congelada
        const r = await fetch('/api/tesoreria/multiescala?escala=dia&hasta=' + ur, { credentials: 'same-origin' }); const j = await r.json();
        if (r.ok && !j.error) { const m = {}; (j.periodos || []).forEach((p, i) => { const s = (j.saldos || [])[i] || {}; if (s.saldo_final_proyectado != null && p.desde <= ur) m[p.desde] = s.saldo_final_proyectado / 1e6; });
          est = d.dias.map(x => m[x] != null ? m[x] : null); }
      } catch (e) { }
      try {
        const l = await (await fetch('/api/metas', { credentials: 'same-origin' })).json();
        const lista = l.metas || l || [];
        const pr = (Array.isArray(lista) ? lista : []).find(x => x.principal) || (Array.isArray(lista) ? lista[0] : null);
        if (pr) {
          const mt0 = await (await fetch('/api/metas/' + pr.id, { credentials: 'same-origin' })).json(), mt = mt0.meta || mt0;
          const dat = mt.datos || mt, disp = ((dat.balance || {})['Disponibilidades']) || null, ms = dat.meses || [];
          if (disp) { metaNom = mt.nombre || pr.nombre || 'Meta del presupuesto'; meta = d.dias.map(x => { const k = ms.indexOf(x.slice(0, 7)); return k < 0 ? null : disp[k] / 1e6; }); }
        }
      } catch (e) { }
      dibujarSaldo(est, meta, metaNom);
    })();
    // en qué consiste el plan
    (() => {
      const T1 = 0.65;
      const filasP = (P.palancas || []).map(p => {
        const capFin = (p.capital_mes || []).slice(-1)[0] || 0, res = (p.pl_mes || []).reduce((a, v) => a + v, 0) * T1;
        const k0 = (p.capital_mes || []).findIndex(v => Math.abs(v) > 1e-6), k1 = (p.pl_mes || []).findIndex(v => Math.abs(v) > 1e-6);
        const ini = [k0, k1].filter(k => k >= 0).sort((a, b) => a - b)[0];
        return { p, caja: -capFin + res, capital: -capFin, res, desde: ini != null && P.meses ? P.meses[ini] : null };
      });
      const totCaja = filasP.reduce((a, x) => a + x.caja, 0), totEva = filasP.reduce((a, x) => a + (x.p.eva_ej27 || 0), 0);
      const ren = (cj.renovaciones || []).reduce((a, r) => a + r.usd_m, 0);
      const COMO = { stock: 'Llevar el stock de cada rubro al cuartil favorable de su propia historia, con metas mensuales por sucursal. Libera el capital inmovilizado en mercadería.',
        cobro: 'Bajar los días de cobro de 105 a 85 a junio de 2027: seguimiento de la cartera vencida, límites de crédito y cobro de las facturas en su fecha.',
        atencion: 'Atender a cada segmento con su costo: pedido mínimo para los clientes chicos y canal de retiro, para no pagar la logística de pedidos que no la cubren.',
        compra: 'Renegociar con los proveedores, o dejar de vender, los productos que hoy quedan debajo del margen mínimo.',
        granos: 'Captar como cuota una parte de la cosecha de los clientes de insumos (canje y acopio), con el margen por tonelada que paga el negocio.',
        z41: 'Negociar con Corteva un punto menos de tasa en el plan Z41 de financiación.',
        backoffice: 'Centralizar la administración de las sucursales en la casa central: de 23 a 16 personas.',
        plazas: 'Convertir Marcos Juárez, General Villegas y Teodelina a una estructura liviana: tres ejercicios seguidos con EVA negativo.' };
      $('#pc-plan').innerHTML = `<p class="lead">El plan son nueve medidas del plan de creación de valor, cada una con su mes de arranque y su rampa, y la renovación de los préstamos que vencen en el EJ27 (propuesta 36) sin tomar deuda nueva. Dos liberan caja porque bajan el capital de trabajo (stock y cobro); las otras siete la generan con más resultado. En el EJ27 suman <b>${mus(totCaja)}</b> de caja y <b>${mus(totEva)}</b> de EVA; la renovación sostiene otros <b>${mu(ren)}</b> que, sin el plan, salen de la caja al vencer. «Mitad del plan» supone que todas rinden la mitad o tardan el doble.</p>
        <table class="t"><thead><tr><th>Medida</th><th>En qué consiste</th><th>Desde</th><th>Capital que libera</th><th>Resultado después de impuestos</th><th>Caja en el EJ27</th><th>EVA en el EJ27</th></tr></thead><tbody>
        ${filasP.sort((a, b) => b.caja - a.caja).map(x => `<tr><td class="izq"><b>${esc(x.p.t)}</b>${x.p.prop ? ` <span class="nota">(prop. ${x.p.prop})</span>` : ''}</td><td class="izq">${esc(COMO[x.p.id] || '')}</td><td>${x.desde ? MES(x.desde) : '–'}</td>
          <td>${Math.abs(x.capital) > 1e-6 ? mus(x.capital) : '–'}</td><td>${Math.abs(x.res) > 1e-6 ? mus(x.res) : '–'}</td><td class="${sg(x.caja)}"><b>${mus(x.caja)}</b></td><td class="${sg(x.p.eva_ej27)}">${mus(x.p.eva_ej27)}</td></tr>`).join('')}
        <tr class="tot"><td class="izq" colspan="5">Las nueve medidas</td><td>${mus(totCaja)}</td><td>${mus(totEva)}</td></tr>
        <tr><td class="izq"><b>Renovar los vencimientos del EJ27</b> <span class="nota">(prop. 36)</span></td><td class="izq">${(cj.renovaciones || []).map(r => esc(r.acreedor) + ' ' + mu(r.usd_m) + ' (' + esc(r.vto) + ')').join(' · ')}</td><td>al vencer</td><td>–</td><td>–</td><td>${mus(ren)}</td><td>–</td></tr></tbody></table>
        <p class="nota">M USD. Caja = capital que se libera a junio de 2027 + resultado del EJ27 después de impuestos (tasa 35 %; el impuesto se paga en el ejercicio siguiente). EVA = resultado después de impuestos − WACC × capital. Fuente: plan de creación de valor (plan_valor/presupuesto.py), palancas calibradas en unidades de negocio y causas y soluciones.</p>`;
    })();
    const mov = d.optimo.map((v, i) => i ? v - d.optimo[i - 1] : 0);
    const acu = d.optimo.map(v => v - d.optimo[0]);
    G.barras($('#pc-mov'), { cats: xs, series: [{ n: 'Movimiento del día', d: mov, colores: mov.map(v => v >= 0 ? G.C.sube : G.C.baja),
      tips: mov.map((v, i) => G.tTip(d.dias[i], [['Movimiento del día', mus(v)], ['Acumulado del ejercicio', mus(acu[i])], ['Saldo con el plan', mu(d.optimo[i])], ['Falta para la caja mínima', d.optimo[i] < cj.caja_minima ? mu(cj.caja_minima - d.optimo[i]) : '—']])) }] },
      { unidad: 'M', etiquetas: false, lineas: [{ n: 'Acumulado', d: acu, color: '#1D1D1B' }] });
    let ac = 0;
    $('#pc-hit').innerHTML = `<table class="t"><thead><tr><th>Desde</th><th>Qué pasa</th><th>Efecto en caja</th><th>Acumulado de las palancas</th></tr></thead><tbody>
      ${hitos.map(h => { ac += h.caja; return `<tr class="${h.tipo === 'consume' || h.tipo === 'vence' ? '' : ''}"><td>${h.tipo === 'vence' ? esc(h.dia) : MES(h.mes)}</td><td class="izq">${h.tipo === 'libera' ? '<b>Libera</b> · ' : h.tipo === 'consume' ? '<b>Consume</b> · ' : ''}${esc(h.t)}</td>
        <td class="${h.tipo === 'vence' ? 'neg' : sg(h.caja)}">${h.tipo === 'vence' ? mus(h.venc) + ' (vencimiento)' : mus(h.caja)}</td><td>${h.tipo === 'vence' ? '' : mus(ac)}</td></tr>`; }).join('')}</tbody></table>
      <p class="nota">M USD. Libera = baja de capital (stock y deudores) más el resultado después de impuestos de la palanca en el mes; consume = lo contrario. Los vencimientos del EJ27 se renuevan (propuesta 36) y no toman deuda nueva.</p>`;
    const NOMF = {};
    const MESES27 = Array.from({ length: 12 }, (_, i) => { const mm = (i + 6) % 12 + 1, y = 2026 + (i >= 6 ? 1 : 0); return y + '-' + String(mm).padStart(2, '0'); });
    const selM = $('#pc-m');
    selM.innerHTML = MESES27.map(x => `<option value="${x}">${MES(x)}</option>`).join('');
    selM.value = (cj.ultimo_real || '2026-11').slice(0, 7);
    let escAct = esc_;
    async function historial() {
      try {
        const r = await fetch('/api/pentagono/plan/caja/historial', { credentials: 'same-origin' }); const j = await r.json();
        const h = j.historial || [];
        $('#pc-h').innerHTML = !h.length ? '<p class="nota">Todavía no hay cambios de estimación: la caja futura es la proyección validada.</p>'
          : `<table class="t"><thead><tr><th>Cuándo</th><th>Quién</th><th>Concepto</th><th>Día</th><th>Antes</th><th>Ahora</th><th>Proyección</th><th>Motivo</th></tr></thead><tbody>
            ${h.map(x => `<tr><td class="izq">${esc(x.creado.replace('T', ' '))}</td><td class="izq">${esc(x.usuario)}</td><td class="izq">${esc(NOMF[x.concepto] || x.concepto)}</td><td>${esc(x.dia)}</td><td>USD ${window.G.F.usd(x.anterior_usd)}</td><td><b>${x.borra ? 'volvió a la proyección' : 'USD ' + window.G.F.usd(x.valor_usd)}</b></td><td class="nota">USD ${window.G.F.usd(x.proyeccion_usd)}</td><td class="izq">${esc(x.motivo)}</td></tr>`).join('')}</tbody></table>`;
      } catch (e) { $('#pc-h').innerHTML = '<p class="nota">No se pudo leer el historial.</p>'; }
    }
    // gráficos de la escala elegida: barras por grupo (entradas arriba, salidas abajo) con el saldo al cierre, y cascada con drill
    const COLG = ['#1F5FA8', '#6A9BD1', '#2B8A3E', '#0B3C6E', '#9DB9DD', '#5B7FA6', '#8FBF9A', '#3E6E9E', '#B7C7D9', '#7A8FA6'];
    function graficos(e, j, per, sal, filas) {
      const M = v => v == null ? null : v / 1e6;
      const etqG = p => e === 'mes' ? MES(p.clave) : e === 'semana' ? p.clave.slice(8, 10) + '/' + p.clave.slice(5, 7) : e === 'dia' ? p.clave.slice(8, 10) + '/' + p.clave.slice(5, 7) : e === 'anio' ? 'EJ27' : p.clave;
      const cats = per.map(p => etqG(p) + (p.tipo === 'proyectado' ? '·e' : p.tipo === 'mixto' ? '·r/e' : ''));
      const grupos = [];
      filas.forEach(f => { let g = grupos.find(x => x.n === f.grupo); if (!g) grupos.push(g = { n: f.grupo, filas: [] }); g.filas.push(f); });
      grupos.forEach(g => { g.d = per.map((_, i) => g.filas.reduce((a, f) => a + (f.celdas[i].valor || 0), 0)); g.tot = g.d.reduce((a, v) => a + v, 0); });
      const gs = grupos.filter(g => g.d.some(v => Math.abs(v) >= 500));
      const tip = i => G.tTip(per[i].desde + (per[i].hasta !== per[i].desde ? ' a ' + per[i].hasta : '') + ' · ' + (per[i].tipo === 'real' ? 'real' : per[i].tipo === 'mixto' ? 'real y estimado' : 'estimado'),
        gs.map(g => [g.n, mus(M(g.d[i]))]).concat([['Movimiento neto', mus(M(sal[i].flujo_neto))], ['Saldo al cierre', mu(M(sal[i].saldo_final))], ['Saldo mínimo', mu(M(sal[i].saldo_minimo)) + ' (' + sal[i].fecha_minimo + ')'],
          ['A financiar para la caja mínima', sal[i].faltante_max > 0 ? mu(M(sal[i].faltante_max)) : '—']]));
      G.barras($('#pc-gb'), { cats, series: gs.map((g, k) => ({ n: g.n, d: g.d.map(M), apilado: true, color: COLG[k % COLG.length], tips: per.map((_, i) => tip(i)) })) },
        { unidad: 'M', etiquetas: false, lineas: [{ n: 'Saldo al cierre', d: sal.map(s => M(s.saldo_final)), color: '#1D1D1B' }, { n: 'Caja mínima', d: sal.map(s => M(s.caja_minima)), color: '#C8102E', punteada: true }],
          periodo: per.length ? per[0].desde + ' a ' + per[per.length - 1].hasta : '' });
      const ini = sal.length ? sal[0].saldo_inicial : 0, fin = sal.length ? sal[sal.length - 1].saldo_final : 0;
      const rango = per.length ? per[0].desde + ' a ' + per[per.length - 1].hasta : '';
      const abrir = g => {
        const pasos = [{ n: 'Saldo inicial', v: M(ini), total: true }];
        if (g) {
          const ant = gs.slice(0, gs.indexOf(g)).reduce((a, x) => a + x.tot, 0);
          if (Math.abs(ant) >= 500) pasos.push({ n: 'Grupos anteriores', v: M(ant), color: '#B7C7D9' });
          const cs = g.filas.map(f => ({ f, t: f.celdas.reduce((a, c) => a + (c.valor || 0), 0) }));
          cs.filter(x => Math.abs(x.t) >= 500).forEach(x => pasos.push({ n: x.f.nombre.replace(/\s*\(.*\)$/, ''), v: M(x.t), tip: G.tTip(x.f.nombre, [['En el rango', mus(M(x.t))]]) }));
          const chicos = cs.filter(x => Math.abs(x.t) < 500).reduce((a, x) => a + x.t, 0);
          if (Math.abs(chicos) >= 1) pasos.push({ n: 'Resto del grupo', v: M(chicos), color: '#B7C7D9' });
          const pos = gs.slice(gs.indexOf(g) + 1).reduce((a, x) => a + x.tot, 0);
          if (Math.abs(pos) >= 500) pasos.push({ n: 'Grupos siguientes', v: M(pos), color: '#B7C7D9' });
        } else gs.forEach(x => pasos.push({ n: x.n, v: M(x.tot), g: x.n, tip: G.tTip(x.n, [['En el rango', mus(M(x.tot))]].concat(x.filas.map(f => [f.nombre.replace(/\s*\(.*\)$/, ''), mus(M(f.celdas.reduce((a, c) => a + (c.valor || 0), 0)))]))) }));
        const resto = fin - ini - gs.reduce((a, x) => a + x.tot, 0);       // grupos de menos de USD 500 en todos los períodos
        if (Math.abs(resto) >= 500) pasos.push({ n: 'Otros menores', v: M(resto), color: '#B7C7D9' });
        pasos.push({ n: 'Saldo final', v: M(fin), total: true });
        G.cascada($('#pc-gc'), pasos, { unidad: 'M', periodo: rango, alClic: p => { if (!g && p.g) abrir(gs.find(x => x.n === p.g)); else if (g) abrir(null); } });
        $('#pc-gcn').innerHTML = g ? `Abierto: <b>${esc(g.n)}</b>. Tocá cualquier escalón para volver a los grupos.` : '';
      };
      abrir(null);
    }
    async function tabla(e) {
      escAct = e;
      const t = $('#pc-t');
      selM.style.display = e === 'dia' ? '' : 'none';
      try {
        let q = 'escala=' + e + ($('#pc-v').value ? '&version=' + $('#pc-v').value : '');
        if (e === 'dia') { const m0 = selM.value, fin = new Date(+m0.slice(0, 4), +m0.slice(5, 7), 0).getDate(); q += '&desde=' + m0 + '-01&hasta=' + m0 + '-' + String(fin).padStart(2, '0'); }
        const r = await fetch('/api/pentagono/plan/caja?' + q, { credentials: 'same-origin' });
        const j = await r.json();
        if (!r.ok || j.error) throw new Error(j.error || 'sin datos');
        const per = j.periodos || [], sal = j.saldos || [];
        const filas = (j.filas || []).filter(f => f.celdas.some(c => c.valor || c.presupuestado));
        filas.forEach(f => NOMF[f.id] = f.nombre);
        try { graficos(e, j, per, sal, filas); } catch (gErr) { console.error(gErr); }
        const u = x => x == null ? '–' : window.G.F.usd(x);
        const etq = p => e === 'mes' ? MES(p.clave) : e === 'semana' ? p.clave.slice(8, 10) + '/' + p.clave.slice(5, 7) : e === 'dia' ? p.clave.slice(8, 10) : p.clave;
        const sum = (f, k) => f.celdas.reduce((a, c) => a + (c[k] || 0), 0);
        let grupo = '';
        t.innerHTML = `<table class="t"><thead><tr><th>Concepto (USD)</th><th></th>${per.map(p => `<th class="${p.tipo === 'proyectado' ? 'nota' : ''}" title="${esc(p.desde + ' a ' + p.hasta + ' · ' + p.tipo)}">${esc(etq(p))}</th>`).join('')}<th>Total</th></tr></thead><tbody>
          <tr><td class="izq" colspan="2"><b>Saldo inicial</b></td>${sal.map(s => `<td>${u(s.saldo_inicial)}</td>`).join('')}<td></td></tr>
          ${filas.map(f => { const g = f.grupo !== grupo ? (grupo = f.grupo, `<tr><td class="izq nota" colspan="${per.length + 3}"><b>${esc(f.grupo)}</b></td></tr>`) : '';
            return g + `<tr class="sub"><td class="izq" rowspan="3">${esc(f.nombre)}</td><td class="izq nota">Real o estimado</td>
              ${f.celdas.map((c, i) => { const fut = e === 'dia' && per[i].desde >= j.editable_desde;
                return `<td class="${sg(c.valor)} ${fut ? 'pc-ed' : ''}" ${fut ? `data-f="${f.id}" data-d="${per[i].desde}" data-v="${c.valor}" style="cursor:pointer;${c.editado ? 'font-weight:700;text-decoration:underline' : ''}" title="Tocá para cambiar la estimación"` : ''}>${u(c.valor)}</td>`; }).join('')}<td><b>${u(f.total)}</b></td></tr>
              <tr><td class="izq nota">Presupuestado</td>${f.celdas.map(c => `<td class="nota">${u(c.presupuestado)}</td>`).join('')}<td class="nota">${u(sum(f, 'presupuestado'))}</td></tr>
              <tr><td class="izq nota">Desvío</td>${f.celdas.map(c => `<td class="${sg(c.desvio_ppto)}">${c.desvio_ppto ? u(c.desvio_ppto) : ''}</td>`).join('')}<td class="${sg(sum(f, 'desvio_ppto'))}">${u(sum(f, 'desvio_ppto'))}</td></tr>`; }).join('')}
          <tr class="tot"><td class="izq" colspan="2">Movimiento neto del período</td>${sal.map(s => `<td class="${sg(s.flujo_neto)}">${u(s.flujo_neto)}</td>`).join('')}<td></td></tr>
          <tr><td class="izq" colspan="2">Acumulado del ejercicio (desde el 1/7)</td>${sal.map(s => `<td class="${sg(s.saldo_final - (j.saldo_inicial_ej || sal[0].saldo_inicial))}">${u(s.saldo_final - (j.saldo_inicial_ej || sal[0].saldo_inicial))}</td>`).join('')}<td></td></tr>
          <tr class="tot"><td class="izq" colspan="2">Saldo final · real o estimado</td>${sal.map(s => `<td class="${sg(s.saldo_final)}">${u(s.saldo_final)}</td>`).join('')}<td></td></tr>
          <tr><td class="izq" colspan="2">Saldo final · presupuestado</td>${sal.map(s => `<td class="nota">${u(s.saldo_final_presupuestado)}</td>`).join('')}<td></td></tr>
          <tr><td class="izq" colspan="2">Saldo mínimo del período</td>${sal.map(s => `<td class="${s.saldo_minimo < s.caja_minima ? 'neg' : ''}" title="${esc(s.fecha_minimo)}">${u(s.saldo_minimo)}</td>`).join('')}<td></td></tr>
          <tr><td class="izq" colspan="2">Días debajo de la caja mínima</td>${sal.map(s => `<td>${s.dias_bajo_minimo}</td>`).join('')}<td></td></tr>
          <tr><td class="izq" colspan="2"><b>A financiar</b> (para llegar a la caja mínima)</td>${sal.map(s => `<td class="${s.faltante_max > 0 ? 'neg' : ''}" title="día de saldo mínimo del período: ${esc(s.fecha_minimo)}">${s.faltante_max > 0 ? u(s.faltante_max) : '—'}</td>`).join('')}<td></td></tr></tbody></table>
          <p class="nota">USD al dólar BNA divisa del día. Real hasta el ${esc(j.ultimo_real)}; columnas en gris, estimadas. Presupuestado = la proyección congelada antes de cada día (en los días futuros, la proyección sin los cambios). Desvío = real o estimado − presupuestado. ${j.ajustes_vigentes ? `<b>${j.ajustes_vigentes} días con la estimación cambiada</b> (subrayados).` : ''} Esta tabla es la caja base, sin las palancas del plan.</p>`;
        $$('.pc-ed', t).forEach(td => td.onclick = async () => {
          const nom = NOMF[td.dataset.f], dia = td.dataset.d;
          const v = prompt(`${nom} · ${dia}\nEstimación actual: USD ${window.G.F.usd(+td.dataset.v)}\n\nNuevo valor en USD (cobros positivos, pagos negativos). Dejalo vacío para volver a la proyección:`, String(Math.round(+td.dataset.v)));
          if (v === null) return;
          const motivo = prompt('Motivo del cambio (queda en el historial):', '');
          if (!motivo) { alert('Sin motivo no se guarda el cambio.'); return; }
          const valor = v.trim() === '' ? null : Number(v.replace(/\./g, '').replace(',', '.'));
          if (valor !== null && !isFinite(valor)) { alert('El valor no es un número.'); return; }
          const r2 = await fetch('/api/pentagono/plan/caja/ajuste', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ concepto: td.dataset.f, dia, valor_usd: valor, motivo }) });
          const j2 = await r2.json();
          if (!r2.ok || j2.error) { alert(j2.error || 'No se pudo guardar.'); return; }
          tabla(escAct); historial();
        });
      } catch (err) { t.innerHTML = `<p class="nota">No se pudo leer la caja (${esc(err.message)}).</p>`; }
    }
    selM.onchange = () => tabla('dia');
    (async () => { try { const r = await fetch('/api/pentagono/plan?parte=backtest_caja', { credentials: 'same-origin' }); const j = await r.json(); if (!r.ok || j.error) throw new Error(j.error);
      const NM = { vigente: 'Regla anterior (½ año anterior × tendencia + ½ promedio de 3 meses)', anio_anterior: 'Mismo mes del año anterior', tendencia: 'Año anterior × tendencia de 12 meses',
        media3: 'Promedio de 3 meses', media12: 'Promedio de 12 meses', perfil3: 'Nivel de 12 meses × perfil estacional de 3 años', holt_winters: 'Holt-Winters', mezcla: 'Mezcla de tendencia, perfil y promedio de 3 meses' };
      const FN = { clientes: 'Cobranzas de clientes', proveedores: 'Pagos a proveedores y cheques propios', sueldos: 'Sueldos y cargas', impuestos: 'Impuestos', gastos: 'Gastos', otros: 'Otros movimientos' };
      $('#pc-bt').innerHTML = `<table class="t"><thead><tr><th>Familia</th><th>Método que se usa</th><th>Error en 6 meses</th><th>Regla anterior</th><th>Año anterior</th><th>Flujo medio de un mes</th></tr></thead><tbody>
        ${Object.entries(j.familias).map(([k, v]) => { const m = Object.fromEntries(v.metodos.map(x => [x.metodo, x])), g = m[v.ganador];
          return `<tr class="${v.mejora_vs_vigente_musd > 0.2 ? 'destacada' : ''}"><td class="izq">${esc(FN[k] || k)}</td><td class="izq"><b>${esc(NM[v.ganador] || v.ganador)}</b></td><td>${mu(g.error_6m_mediano_musd)}</td><td class="nota">${mu(m.vigente.error_6m_mediano_musd)}</td><td class="nota">${mu(m.anio_anterior.error_6m_mediano_musd)}</td><td>${mu(v.flujo_medio_mensual_musd)}</td></tr>`; }).join('')}</tbody></table>
        <p class="nota">Error mediano del acumulado de 6 meses en ${j.cortes} cierres de mes (${MES(j.meses[0])} a ${MES(j.meses[1])}), en USD. La regla anterior se usaba hasta el 22/11/2026; desde entonces cada familia usa su ganador.</p>`;
    } catch (e) { $('#pc-bt').innerHTML = '<p class="nota">Todavía no se corrió la prueba de métodos de la caja.</p>'; } })();
    (async () => { try { const r = await fetch('/api/pentagono/plan/versiones', { credentials: 'same-origin' }); const j = await r.json();
      $('#pc-v').innerHTML = '<option value="">Proyección congelada antes de cada día</option>' + (j.versiones || []).map(v => `<option value="${v.id}">Versión ${v.id} · ${esc(v.nombre)} (${esc(v.creado.slice(0, 10))}, ${esc(v.usuario)})</option>`).join(''); } catch (e) { } })();
    $('#pc-v').onchange = () => tabla(escAct);
    $('#pc-gv').onclick = () => guardarVersion($('#pc-gvm'), () => setTimeout(() => vCaja(app), 500));
    tabla(esc_); onSeg('pc-e', tabla); historial();
  }


  // =================================================================== 5 · valor y solvencia
  async function vValor(app) {
    const V = await api('valor');
    const al = (V.altman && V.altman.anual) || [], cf = (V.cfroi && V.cfroi.hist) || [], ap = V.apv || {}, de = V.decisiones || [];
    const ze = al.filter(r => r.ej >= 2013);
    app.innerHTML = `${encab('Plan de valor · Valor y solvencia', 'El valor sale del margen y de liberar capital, no del tamaño',
      esc((V.lectura || [])[0] || ''))}
      ${nav('plan-valor')}
      <div class="kpis k6">${kpi('Ku de mercado', pc(V.tasas && V.tasas.mercado && V.tasas.mercado.ku ? V.tasas.mercado.ku.valor : null), 'valúa (Damodaran–Pereiro)')}
        ${kpi('WACC efectivo', pc(V.tasas && V.tasas.efectivo && V.tasas.efectivo.wacc.valor), 'mide el EVA')}
        ${kpi('APV status quo', mu(ap.status_quo && ap.status_quo.APV), 'patrimonio ' + mu(ap.status_quo && ap.status_quo.E), 'no')}
        ${kpi('APV con el plan', mu(ap.plan && ap.plan.APV), 'patrimonio ' + mu(ap.plan && ap.plan.E), 'av')}
        ${kpi('Altman Z″ EJ26', nf(al.length ? al[al.length - 1].z : null), al.length ? al[al.length - 1].bre : '')}
        ${kpi('Techo de deuda', 'negativo', 'Donaldson: sin deuda nueva', 'no')}</div>
      <div class="rejilla r2" style="margin-top:14px">${graf('pvv-z', 'Altman Z″ por ejercicio', 'Índice para mercados emergentes, contable y repetible (sin rentas macro)', 'Fuente: valuacion/valor_solvencia.py con balances de la réplica de Clarion.', 'alto')}
        ${graf('pvv-c', 'CFROI por ejercicio contra la tasa de mercado de cada año', '% real sobre activos brutos (Madden); la tasa cambia con el riesgo país, la tasa libre de riesgo y la prima de mercado de cada ejercicio', 'Fuente: valuacion/valor_solvencia.py.', 'alto')}</div>
      ${sec(1, 'Decisiones', 'Qué sube el valor sin bajar la solvencia')}
      <div class="tabla-env"><table class="t"><thead><tr><th>Decisión</th><th>Δ patrimonio</th><th>Z″ mínimo 5 años</th><th>PD máxima</th><th>¿Sube el valor?</th><th>¿Cuida la solvencia?</th></tr></thead><tbody>
        ${de.map(x => `<tr class="${x.sube_valor && x.no_empeora_solvencia ? 'destacada' : ''}"><td class="izq">${esc(x.decision)}</td><td class="${sg(x.dE)}">${mus(x.dE)}</td><td>${nf(x.z_min)}</td><td>${pc(x.pd_max)}</td><td>${x.sube_valor ? 'Sí' : 'No'}</td><td>${x.no_empeora_solvencia ? 'Sí' : 'No'}</td></tr>`).join('')}</tbody></table></div>
      ${sec(2, 'Lectura', 'Lo que dice la valuación')}
      ${(V.lectura || []).slice(1).map(t => `<p class="lead">${esc(t)}</p>`).join('')}
      ${sec(3, 'Sensibilidad', 'El riesgo país de noviembre todavía no está confirmado')}
      <div class="tabla-env"><table class="t"><thead><tr><th>Caso</th><th>Ku</th><th>Patrimonio status quo</th><th>Con el plan</th><th>Óptimo</th></tr></thead><tbody>
        ${(V.sensibilidad || []).map(s => `<tr><td class="izq">${esc(s.caso)}</td><td>${pc(s.ku)}</td><td class="${sg(s.status_quo)}">${mu(s.status_quo)}</td><td class="${sg(s.plan)}">${mu(s.plan)}</td><td class="${sg(s.optimo)}">${mu(s.optimo)}</td></tr>`).join('')}</tbody></table></div>`;
    G.lineas('#pvv-z', { x: ze.map(r => 'EJ' + String(r.ej).slice(2)), series: [{ n: 'Z″ contable', d: ze.map(r => r.z) }, { n: 'Z″ repetible', d: ze.map(r => r.z_repetible), color: '#2B8A3E' }] }, { unidad: 'x' });
    const TA = Object.fromEntries((V.cfroi.tasa_real_anual || []).map(t => [t.ej, t]));
    const tasaEj = e => TA[e] ? TA[e].tasa_real : V.cfroi.tasa_real;
    G.lineas('#pvv-c', { x: cf.map(r => 'EJ' + String(r.ej).slice(2)), series: [{ n: 'CFROI', d: cf.map(r => r.cfroi) },
      { n: 'Tasa real de mercado de cada año', d: cf.map(r => tasaEj(r.ej)), color: '#C8102E', punteada: true }] },
      { unidad: 'p', tip: i => { const r = cf[i], t = TA[r.ej] || {}; return G.tTip('EJ' + String(r.ej).slice(2), [['CFROI', pc(r.cfroi)], ['Tasa real de mercado', pc(tasaEj(r.ej))],
        ['Rf (Treasury 10 años)', pc(t.rf)], ['ERP implícita', pc(t.erp)], ['Riesgo país (EMBI)', pc(t.embi)], ['Inflación esperada EE.UU.', pc(t.pi_esperada)], ['Spread CFROI − tasa', pc(r.cfroi - tasaEj(r.ej))]]); } });
  }

  // =================================================================== 6 · EVA positivo
  async function vEva(app) {
    const J = await api('eva');
    const E = J.eva, RC = J.causas, e = E.empresa, esc_ = E.escenarios;
    const FACT = { alta: 'Alta', media: 'Media', baja: 'Baja' };
    const colF = f => f === 'alta' ? '#2B8A3E' : f === 'media' ? '#1F5FA8' : '#B07A2A';
    app.innerHTML = `${encab('Plan de valor · EVA positivo', `Con las palancas factibles el ROIC repetible pasa de ${pc(e.roic_rep)} a ${pc(esc_.alta_y_media.roic)} y supera al WACC de ${pc(E.wacc)}`,
      `En los 12 meses a ${MES(e.ym)} el ROIC fue ${pc(e.roic)}: lo que depende de DESAB dio ${pc(e.roic_rep)} y la macro restó ${pc(-e.roic_norep)}. El EVA repetible fue ${mus(e.eva_rep)}. Con todas las palancas llega a ${mus(E.eva_con_palancas)}; con las de factibilidad alta y media, ${mus(esc_.alta_y_media.eva)}. USD.`)}
      ${nav('plan-eva')}
      <div class="kpis k6">${kpi('ROIC 12 meses', pc(e.roic), 'a ' + MES(e.ym), e.roic >= e.wacc ? 'ok' : 'no')}${kpi('Repetible', pc(e.roic_rep), 'depende de DESAB', e.roic_rep >= e.wacc ? 'ok' : 'no')}
        ${kpi('WACC', pc(E.wacc), 'todas las fuentes')}${kpi('EVA repetible hoy', mus(e.eva_rep), 'capital ' + mu(e.K), 'no')}
        ${kpi('Con todas las palancas', mus(E.eva_con_palancas), 'ROIC ' + pc(E.roic_con_palancas) + ' · capital ' + mu(E.K_con_palancas), 'ok')}
        ${kpi('Si todo rinde la mitad', mus(esc_.todo_a_la_mitad.eva), 'ROIC ' + pc(esc_.todo_a_la_mitad.roic), esc_.todo_a_la_mitad.eva >= 0 ? 'ok' : 'av')}</div>
      <div class="rejilla r2" style="margin-top:14px">${graf('pe-casc', 'Del EVA repetible de hoy al EVA positivo', 'M USD por año, después de impuestos; cada escalón es una palanca, con su factibilidad', 'Fuente: plan_valor/eva_positivo.py sobre el pentágono (12 meses) y las palancas medidas por unidad.', 'alto')}
        ${graf('pe-esc', 'Cuánto EVA según qué se logra', 'M USD por año; WACC ' + pc(E.wacc), '', 'alto')}</div>
      ${sec(1, 'Causas', 'Por qué el ROIC fue negativo')}
      <p class="lead">Cada causa, en M USD antes de impuesto y en puntos de ROIC sobre un capital de ${mu(e.K)}. Abrí cada una para ver qué unidad, qué plaza y qué cuentas la producen. Las no repetibles las puso la macro: no se corrigen con el presupuesto.</p>
      <div id="pe-c"></div>
      ${sec(2, 'Unidades y plazas', 'EVA por unidad y por plaza')}
      <div class="rejilla r2"><div class="tabla-env" id="pe-u"></div><div class="tabla-env" id="pe-p"></div></div>
      ${sec(3, 'Mínima unidad', 'Los clientes y los productos que explican la pérdida')}
      <div class="tabla-env" id="pe-m"></div>
      ${sec(4, 'Presupuesto', 'Dónde cambia el presupuesto para tener EVA positivo, y quién responde')}
      <p class="lead">Cada palanca, llevada a las partidas del presupuesto por organigrama donde actúa, con su área, su responsable y su factibilidad. Alta: depende de una decisión interna con evidencia en el ERP. Media: depende de clientes o de un tercero. Baja: decisión estructural del Directorio.</p>
      <div class="tabla-env" id="pe-a"></div>
      <div class="tabla-env" id="pe-k" style="margin-top:10px"></div>
      <details style="margin-top:10px"><summary><b>Partida por partida</b> (las de más peso de cada palanca)</summary><div class="tabla-env" id="pe-d" style="max-height:420px"></div></details>
      <div class="recuadro especial"><p><b>Control.</b> El presupuesto «Plan de valor · óptimo» ya incluye estas palancas. Guardá una versión con el nombre «Presupuesto EVA positivo» desde <a href="#/plan-presupuesto">Presupuesto</a> y compará lo real contra ella mes a mes, por nivel, con los gráficos de desvío (IBCS).</p></div>`;
    // cascada
    const pasos = E.puente.map(p => p.total ? { n: p.t.replace('EVA repetible ', ''), v: p.usd_m, total: true, color: p.usd_m >= 0 ? G.C.sube : G.C.baja, tip: G.tTip(p.t, [['EVA', mus(p.usd_m)]]) }
      : { n: p.t.split(':')[0].split('(')[0].slice(0, 28), v: p.usd_m, color: colF(p.factibilidad), tip: G.tTip(p.t, [['EVA por año', mus(p.usd_m)], ['Factibilidad', FACT[p.factibilidad] || '–']]) });
    G.cascada('#pe-casc', pasos, { unidad: 'M', medida: 'EVA repetible', periodo: '12 m a ' + MES(e.ym) + ' → régimen', rot: 35 });
    const EN = [['solo_alta', 'Sólo factibilidad alta'], ['alta_y_media', 'Alta y media'], ['todo', 'Todas'], ['todo_a_la_mitad', 'Todas, a la mitad']];
    G.barras('#pe-esc', { cats: ['Hoy'].concat(EN.map(x => x[1])), series: [{ n: 'EVA repetible', d: [e.eva_rep].concat(EN.map(x => esc_[x[0]].eva)),
      colores: [e.eva_rep].concat(EN.map(x => esc_[x[0]].eva)).map(v => v >= 0 ? G.C.sube : G.C.baja),
      tips: [G.tTip('Hoy', [['ROIC repetible', pc(e.roic_rep)], ['EVA', mus(e.eva_rep)]])].concat(EN.map(x => G.tTip(x[1], [['NOPAT', mu(esc_[x[0]].nopat)], ['Capital', mu(esc_[x[0]].K)], ['ROIC', pc(esc_[x[0]].roic)], ['EVA = NOPAT − WACC × capital', mus(esc_[x[0]].eva)]]))) }] }, { unidad: 'M' });
    // causas
    $('#pe-c').innerHTML = RC.causas.map(c => `<details><summary><b>${esc(c.causa)}</b> · ${mus(c.usd)} · ${c.pp_roic >= 0 ? '+' : ''}${nf(c.pp_roic * 100, 1)} pp de ROIC · ${c.repetible ? 'repetible' : '<i>macro</i>'}</summary>
      <p class="nota">${esc(c.explica || '')} ${c.repetible ? '<b>Palanca:</b> ' + esc(c.palanca) : ''}</p>
      <div class="rejilla r3"><div class="tabla-env"><table class="t"><thead><tr><th>Unidad / rubro</th><th>M USD</th></tr></thead><tbody>${c.por_unidad.concat(c.por_rubro).map(u => `<tr><td class="izq">${esc(u.nombre)}</td><td class="${sg(u.usd)}">${nf(u.usd)}</td></tr>`).join('')}</tbody></table></div>
        <div class="tabla-env"><table class="t"><thead><tr><th>Plaza (EVA más bajo)</th><th>M USD</th></tr></thead><tbody>${c.plazas_peores.map(u => `<tr><td class="izq">${esc(u.plaza)}</td><td class="${sg(u.usd)}">${nf(u.usd)}</td></tr>`).join('')}</tbody></table></div>
        <div class="tabla-env"><table class="t"><thead><tr><th>Cuenta</th><th>USD</th></tr></thead><tbody>${(RC.cuentas[c.causa] || []).map(x => `<tr><td class="izq">${esc(x.cuenta || x.error || '')}</td><td class="${sg(x.usd)}">${x.usd != null ? window.G.F.usd(x.usd) : ''}</td></tr>`).join('') || '<tr><td class="nota izq">Tocá la causa en ROIC repetible para ver sus cuentas.</td><td></td></tr>'}</tbody></table></div></div></details>`).join('')
      + `<p class="nota">${RC.diagnostico.map(esc).join('<br>')}</p>`;
    $('#pe-u').innerHTML = `<table class="t"><thead><tr><th>Unidad o rubro</th><th>Ventas</th><th>Capital</th><th>ROIC repetible</th><th>EVA repetible</th></tr></thead><tbody>
      ${RC.unidades.map(u => `<tr><td class="izq">${u.tipo === 'rubro' ? '· ' : ''}${esc(u.nombre)}</td><td>${mu(u.ventas)}</td><td>${mu(u.K)}</td><td class="${(u.roic_rep || 0) >= E.wacc ? 'pos' : 'neg'}">${pc(u.roic_rep)}</td><td class="${sg(u.eva_rep)}">${mus(u.eva_rep)}</td></tr>`).join('')}</tbody></table>`;
    $('#pe-p').innerHTML = `<table class="t"><thead><tr><th>Plaza</th><th>Ventas</th><th>Días de cobro</th><th>ROIC repetible</th><th>EVA repetible</th></tr></thead><tbody>
      ${RC.plazas.map(p => `<tr><td class="izq">${esc(p.plaza)}</td><td>${mu(p.ventas)}</td><td>${nf(p.dias_cobro, 0)}</td><td class="${(p.roic_rep || 0) >= E.wacc ? 'pos' : 'neg'}">${pc(p.roic_rep)}</td><td class="${sg(p.eva_rep)}">${mus(p.eva_rep)}</td></tr>`).join('')}</tbody></table>`;
    const NOMR = { fito: 'Fitosanitarios', fert: 'Fertilizantes', sem: 'Semillas', var: 'Varios', comb: 'Combustibles' };
    $('#pe-m').innerHTML = `<table class="t"><thead><tr><th>Rubro</th><th>Clientes con EVA negativo</th><th>EVA de esos clientes</th><th>De eso, pedidos chicos</th><th>Productos bajo margen mínimo</th><th>Productos de menor EVA (miles USD)</th></tr></thead><tbody>
      ${Object.entries(RC.minima_unidad).map(([h, m]) => `<tr><td class="izq">${esc(NOMR[h] || h)}</td><td>${m.clientes_que_destruyen} de ${m.clientes}</td><td class="neg">${mus(m.eva_destruido)}</td><td>${m.causa && m.causa.actividades_en_pedidos_chicos != null ? mu(m.causa.actividades_en_pedidos_chicos) : '–'}</td>
        <td>${m.productos_bajo_minimo.n} · ${mu(m.productos_bajo_minimo.ventas)}</td><td class="izq nota">${m.peores_productos.map(p => esc(p.producto) + ' ' + nf(p.eva, 0)).join(' · ')}</td></tr>`).join('')}</tbody></table>
      <p class="nota">EVA por factura con costeo por actividad (EJ26). La ficha de cada cliente está en la plataforma.</p>`;
    $('#pe-a').innerHTML = `<table class="t"><thead><tr><th>Área</th><th>Responsable</th><th>Palancas</th><th>Efecto a régimen (antes de impuesto)</th><th>Efecto en EJ27</th></tr></thead><tbody>
      ${E.areas.filter(a => Math.abs(a.regimen_usd) >= 1000).map(a => `<tr><td class="izq">${esc(a.entidad)}</td><td class="izq">${esc(a.responsable || a.nodo)}</td><td class="izq nota">${a.palancas.map(esc).join(' · ')}</td><td class="pos">USD ${window.G.F.usd(a.regimen_usd)}</td><td>USD ${window.G.F.usd(a.ej27_usd)}</td></tr>`).join('')}</tbody></table>`;
    $('#pe-k').innerHTML = `<table class="t"><thead><tr><th>Capital</th><th>Área</th><th>Capital que se libera</th><th>EVA por año</th><th>Factibilidad</th><th>Por qué</th></tr></thead><tbody>
      ${E.capital.map(c => `<tr><td class="izq">${esc(c.titulo)}</td><td class="izq">${esc(c.area)}</td><td>${mu(-c.capital_fin_musd)}</td><td class="pos">${mus(c.eva_anual_musd)}</td><td>${FACT[c.factibilidad]}</td><td class="izq nota">${esc(c.por_que)}</td></tr>`).join('')}</tbody></table>`;
    $('#pe-d').innerHTML = `<table class="t"><thead><tr><th>Palanca</th><th>Partida</th><th>Área</th><th>Responsable</th><th>Línea</th><th>A régimen</th><th>EJ27</th><th>Factibilidad</th></tr></thead><tbody>
      ${E.partidas.sort((a, b) => b.regimen - a.regimen).slice(0, 150).map(p => `<tr><td class="izq">${esc(p.titulo)}</td><td class="izq">${esc(p.detalle || p.partida)}</td><td class="izq">${esc(p.entidad)}</td><td class="izq">${esc(p.responsable || p.nodo)}</td><td class="izq">${esc(p.linea)}</td><td>USD ${window.G.F.usd(p.regimen)}</td><td>USD ${window.G.F.usd(p.ej27)}</td><td>${FACT[p.factibilidad]}</td></tr>`).join('')}</tbody></table>`;
  }

  return { vPlan, vUnidades, vPresupuesto, vCaja, vValor, vEva };
})();
