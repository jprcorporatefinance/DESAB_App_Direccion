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
  const cache = {};
  async function api(parte) {
    if (cache[parte]) return cache[parte];
    const r = await fetch('/api/pentagono/plan?parte=' + parte, { credentials: 'same-origin' });
    const j = await r.json();
    if (!r.ok || j.error) throw new Error(j.error || 'No se pudo leer el plan de valor');
    return (cache[parte] = j);
  }
  const NOM = { fito: 'Fitosanitarios', fert: 'Fertilizantes', sem: 'Semillas', var: 'Varios', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios' };
  const ORDEN = ['fito', 'fert', 'sem', 'var', 'comb', 'gra', 'serv'];
  const GRUPO = { servicio: 'Servicio al cliente', cobro: 'Cobro', stock: 'Stock', compra: 'Compra', financiacion: 'Financiación', precio: 'Precio', escala: 'Escala', riesgo: 'Riesgo' };
  const FU_UN = 'Fuente: EVA oficial de cada unidad del pentágono (12 meses móviles, Σ = DESAB) y EVA por factura con costeo por actividad (motor de mix, EJ26), réplica de Clarion. WACC 4,97 % (costo efectivo medido el 20/11/2026).';
  const nav = (act) => `<div class="ctrl" style="margin:8px 0 2px">${[['plan', 'Portada del plan'], ['plan-unidades', 'Unidades de negocio'], ['plan-presupuesto', 'Presupuesto óptimo EJ27'], ['plan-caja', 'Caja multiescala'], ['plan-valor', 'Valor y solvencia']]
    .map(([h, t]) => `<a class="nota" href="#/${h}" style="margin-right:14px;${h === act ? 'font-weight:700;color:var(--tinta)' : ''}">${t}</a>`).join('')}</div>`;

  // =================================================================== 1 · portada
  async function vPlan(app) {
    const P = await api('portada');
    const op = P.unidades.optimos, pr = P.presupuesto, cj = pr.caja, sv = pr.solvencia || {};
    const evaU = ORDEN.map(h => (op[h] || {}).eva_unidad_12m || 0);
    const evaHoy = evaU.reduce((a, b) => a + b, 0);
    const palU = ORDEN.map(h => (op[h] || {}).eva_palancas_sin_doble_conteo || 0);
    const cajaLib = -(pr.palancas || []).reduce((a, p) => a + (p.capital_fin || 0), 0);
    const anual = pr.eva_palancas_anual_pleno;
    app.innerHTML = `${encab('Plan de creación de valor · EJ27', 'Sin subir precios ni tomar deuda, DESAB puede dejar de destruir valor este ejercicio',
      `Las palancas del plan suman ${mus(anual)} de EVA por año a régimen y liberan ${mu(cajaLib)} de capital. Con ellas la caja del EJ27 no se vuelve negativa: el mínimo pasa de ${mu(cj.base.minimo.usd_m)} a ${mu(cj.optimo.minimo.usd_m)}. Cifras en USD.`)}
      ${nav('plan')}
      <div class="kpis k6">${kpi('EVA de las unidades', mus(evaHoy), '12 meses a octubre de 2026', evaHoy >= 0 ? 'ok' : 'no')}
        ${kpi('EVA de las palancas', mus(anual), 'por año a régimen; ' + mus(pr.eva_palancas_ej27) + ' en EJ27', 'ok')}
        ${kpi('Capital que se libera', mu(cajaLib), 'stock y cobro a junio de 2027')}
        ${kpi('Caja mínima del EJ27', mu(cj.optimo.minimo.usd_m), 'base ' + mu(cj.base.minimo.usd_m) + ' · mínimo exigido ' + mu(cj.caja_minima), cj.optimo.minimo.usd_m >= 0 ? 'av' : 'no')}
        ${kpi('Altman Z″', nf(sv.ej27_optimo && sv.ej27_optimo.z), 'EJ26 ' + nf(sv.ej26 && sv.ej26.z) + ' · base EJ27 ' + nf(sv.ej27_base && sv.ej27_base.z), 'ok')}
        ${kpi('Deuda bancaria nueva', 'USD 0', 'techo de Donaldson negativo', 'ok')}</div>
      <div class="rejilla r2" style="margin-top:14px">
        ${graf('pv-casc', 'Del EVA de hoy al EVA con el plan', 'M USD por año, después de impuestos: EVA de las unidades (12 meses a oct-26) más cada palanca sin doble conteo', FU_UN, 'alto')}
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
    const pasos = [{ n: 'EVA hoy', v: evaHoy, total: true, color: evaHoy >= 0 ? G.C.sube : G.C.baja, tip: G.tTip('EVA de las unidades · 12 meses a oct-26', ORDEN.map((h, i) => [NOM[h], mus(evaU[i])])) }];
    const porG = {};
    ORDEN.forEach(h => ((op[h] || {}).palancas || []).forEach(p => { if (p.eva == null) return; const k = h + '|' + p.grupo; porG[k] = Math.max(porG[k] || 0, p.eva); }));
    const agg = {};
    Object.entries(porG).forEach(([k, v]) => { const g = k.split('|')[1]; agg[g] = (agg[g] || 0) + v; });
    Object.entries(agg).filter(([, v]) => Math.abs(v) > 0.004).sort((a, b) => b[1] - a[1]).forEach(([g, v]) => pasos.push({ n: GRUPO[g] || g, v,
      tip: G.tTip(GRUPO[g] || g, ORDEN.filter(h => porG[h + '|' + g]).map(h => [NOM[h], mus(porG[h + '|' + g])]), 'Por unidad se toma la mayor palanca del grupo (sin doble conteo)') }));
    const fin = pasos.reduce((a, p) => a + (p.total ? p.v : p.v), 0);
    pasos.push({ n: 'Con el plan', v: fin, total: true, color: fin >= 0 ? G.C.sube : G.C.baja, tip: G.tTip('EVA con el plan', [['EVA hoy', mus(evaHoy)], ['+ palancas', mus(fin - evaHoy)], ['= EVA con el plan', mus(fin)]]) });
    G.cascada('#pv-casc', pasos, { unidad: 'M', medida: 'EVA por año', periodo: '12 m a oct-26 → régimen', rot: 30 });
    G.barras('#pv-un', { cats: ORDEN.map(h => NOM[h]), series: [
      { n: 'EVA hoy (12 m)', d: evaU, tipo: 'real', tips: ORDEN.map((h, i) => G.tTip(NOM[h], [['EVA 12 m a oct-26', mus(evaU[i])], ['ROIC repetible', pc((op[h] || {}).roic_rep_12m)]])) },
      { n: 'Con palancas', d: evaU.map((v, i) => v + palU[i]), color: '#2B8A3E', tips: ORDEN.map((h, i) => G.tTip(NOM[h], [['EVA hoy', mus(evaU[i])], ['+ palancas sin doble conteo', mus(palU[i])], ['= con palancas', mus(evaU[i] + palU[i])]])) }] },
      { unidad: 'M', medida: 'EVA por año', periodo: '12 m a oct-26 y con palancas', alClic: i => { sessionStorage.setItem('pv-u', ORDEN[i]); location.hash = '#/plan-unidades'; } });
  }

  // =================================================================== 2 · unidades
  async function vUnidades(app) {
    const U = await api('unidades');
    let h = sessionStorage.getItem('pv-u') || 'fito';
    app.innerHTML = `${encab('Plan de valor · Unidades de negocio', 'Cada unidad, con sus productos, clientes y proveedores',
      'La historia de la operación desde EJ11, la composición de EJ26 con el costo de cada actividad y las palancas de cada unidad, con su EVA y su caja. Cifras en USD.')}
      ${nav('plan-unidades')}
      <div class="ctrl">Unidad ${seg('pu-u', ORDEN.map(x => [x, NOM[x]]), h)}</div><div id="pu-c"></div>`;
    onSeg('pu-u', v => { h = v; sessionStorage.setItem('pv-u', v); pintar(); });
    function pintar() {
      const o = U.optimos[h] || {}, c = (U.composicion.EJ26 || {})[h], hi = U.historia_operacion[h] || [], pv = ((U.proveedores || {})[h] || {})['2026'];
      const cd = c && c.clientes_destructores, ca = cd && cd.causa || {};
      const tit = {
        fito: 'Fitosanitarios no pierde por margen: pierde por el costo de atender a 1.201 clientes chicos',
        fert: 'Fertilizantes inmoviliza 130 días de stock contra 84 en sus mejores años',
        sem: 'Semillas crea valor con actividades, pero depende de un solo proveedor',
        var: 'Varios es chico: su palanca es el stock', comb: 'Combustibles es la unidad que mejor rinde y la más expuesta a un solo proveedor',
        gra: 'Granos gana con escala y servicio, no con el precio', serv: 'Servicios es recupero de logística: no es una unidad para crecer sola' }[h];
      $('#pu-c').innerHTML = `<h2 class="tit2">${tit}</h2>
        <div class="kpis k6">${kpi('EVA de la unidad', mus(o.eva_unidad_12m), '12 meses a oct-26 (oficial)', (o.eva_unidad_12m || 0) >= 0 ? 'ok' : 'no')}
          ${kpi('ROIC repetible', pc(o.roic_rep_12m), 'contra WACC ' + pc(U.wacc))}
          ${kpi('Palancas', mus(o.eva_palancas_sin_doble_conteo), 'EVA por año, sin doble conteo', 'ok')}
          ${kpi('Caja que liberan', mu(o.caja_palancas), 'capital de trabajo')}
          ${c ? kpi('Clientes que destruyen', cd.n + ' de ' + c.clientes.n, 'EVA ' + mus(cd.eva) + ' en EJ26', 'no') : kpi('Lectura', '—', '')}
          ${pv ? kpi('Proveedores', pv.proveedores + ' · Corteva ' + pc(pv.corteva_pct), 'concentración ' + nf(pv.hhi, 2)) : kpi('Proveedores', '—', '')}</div>
        ${o.lectura ? `<div class="recuadro"><p>${esc(o.lectura)}</p></div>` : ''}
        ${hi.length ? `<div class="rejilla r2" style="margin-top:14px">${graf('pu-h', 'Ventas y EVA de la operación por ejercicio', 'M USD por ejercicio (julio–junio); EJ27 parcial a la fecha', FU_UN, 'alto')}${graf('pu-d', 'Días de cobro y de stock', 'Días; cobro ponderado por venta, stock ponderado por costo', FU_UN, 'alto')}</div>` : ''}
        ${c ? `<div class="rejilla r2" style="margin-top:14px">${graf('pu-b', 'Curva ballena de clientes', '% de clientes ordenados de mayor a menor EVA contra el EVA acumulado, M USD, EJ26 con actividades', FU_UN, 'alto')}${graf('pu-k', 'Por qué destruyen los que destruyen', 'M USD después de impuestos, EJ26', FU_UN, 'alto')}</div>` : ''}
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
            G.tTip('EVA de los clientes que destruyen', [['Clientes', String(cd.n)], ['EVA', mus(cd.eva)], ['Valor de dejarlos', mu(ca.valor_de_dejarlos) + ' (sólo lo evitable)']])] }] },
          { unidad: 'M', medida: 'Clientes que destruyen valor', periodo: 'EJ26', rot: 20 });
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
    app.innerHTML = `${encab('Plan de valor · Presupuesto óptimo EJ27', 'Con las palancas el EJ27 cierra con ' + mu(o.total.resultado) + ' de resultado, contra ' + mu(b.total.resultado) + ' de la base',
      `Base: presupuesto por organigrama (real hasta ${MES(P.cerrado)} y proyección). Óptimo: la base más las palancas del plan con su calendario. EVA de las palancas: ${mus(P.eva_palancas_ej27)} en EJ27 y ${mus(P.eva_palancas_anual_pleno)} por año a régimen. USD.`)}
      ${nav('plan-presupuesto')}
      <div class="kpis k6">${kpi('Ventas', mu(o.total.Ventas), 'base ' + mu(b.total.Ventas))}${kpi('Margen bruto', mu(o.total.margen_bruto), 'base ' + mu(b.total.margen_bruto))}
        ${kpi('Gasto variable', mu(o.total['Gastos: variable']), 'base ' + mu(b.total['Gastos: variable']))}${kpi('Resultado antes de impuesto', mu(o.total.resultado), 'base ' + mu(b.total.resultado), o.total.resultado >= 0 ? 'ok' : 'no')}
        ${kpi('EVA de las palancas', mus(P.eva_palancas_ej27), 'EJ27; ' + mus(P.eva_palancas_anual_pleno) + ' a régimen', 'ok')}${kpi('Capital que se libera', mu(-(P.palancas || []).reduce((a, p) => a + p.capital_fin, 0)), 'a junio de 2027')}</div>
      <div class="rejilla r2" style="margin-top:14px">${graf('pp-r', 'Resultado mensual: base y óptimo', 'M USD antes de impuesto, jul-26 a jun-27', 'Fuente: presupuesto por organigrama (presupuesto_org) y palancas del plan (plan_valor).', 'alto')}
        ${graf('pp-p', 'Palancas mes a mes', 'Efecto en el resultado antes de impuesto, M USD; stock y cobro mueven capital, no resultado', 'Fuente: plan_valor/presupuesto.py', 'alto')}</div>
      ${sec(1, 'Estado de resultados', 'Línea por línea, mes por mes')}
      <div class="ctrl">Ver ${seg('pp-v', [['optimo', 'Óptimo'], ['base', 'Base'], ['dif', 'Diferencia']], 'optimo')}</div>
      <div class="tabla-env" id="pp-t"></div>
      ${sec(2, 'Apertura', 'De la unidad al cliente, y del concepto a la cuenta')}
      <p class="lead">Insumos por rubro, plaza y cliente (los 40 de más venta de cada rubro). Tocá un cliente para abrir su ficha y bajar a las facturas en la plataforma. Gastos por concepto y cuenta.</p>
      <div id="pp-a"></div>`;
    G.barras('#pp-r', { cats: m, series: [{ n: 'Base', d: rb, tipo: 'ppto' }, { n: 'Óptimo', d: ro, color: '#2B8A3E', tips: m.map((x, i) => G.tTip(MES(x), [['Base', mu(rb[i])], ['+ palancas', mus(ro[i] - rb[i])], ['= Óptimo', mu(ro[i])]])) }] }, { unidad: 'M' });
    const pal = P.palancas.filter(p => p.pl_mes.some(v => v));
    G.barras('#pp-p', { cats: m, series: pal.map((p, i) => ({ n: p.t, d: p.pl_mes, apilado: true, color: G.C.s[i % 8] })) }, { unidad: 'M' });
    function tabla(v) {
      const val = (k, i) => v === 'dif' ? ((o.mes[k] || [])[i] || 0) - ((b.mes[k] || [])[i] || 0) : ((P.eerr[v].mes[k] || [])[i] || 0);
      const tot = k => m.reduce((a, _, i) => a + val(k, i), 0);
      const resv = i => L.reduce((a, k) => a + val(k, i), 0);
      $('#pp-t').innerHTML = `<table class="t"><thead><tr><th>Línea (M USD)</th>${m.map(x => `<th class="${x <= P.cerrado ? '' : 'nota'}">${MES(x)}</th>`).join('')}<th>EJ27</th></tr></thead><tbody>
        ${L.map(k => `<tr><td class="izq">${k}</td>${m.map((_, i) => `<td class="${sg(val(k, i))}">${nf(val(k, i))}</td>`).join('')}<td><b>${nf(tot(k))}</b></td></tr>`).join('')}
        <tr class="tot"><td class="izq">Resultado antes de impuesto</td>${m.map((_, i) => `<td class="${sg(resv(i))}">${nf(resv(i))}</td>`).join('')}<td><b>${nf(m.reduce((a, _, i) => a + resv(i), 0))}</b></td></tr></tbody></table>
        <p class="nota">Meses en gris: proyección. Real hasta ${MES(P.cerrado)}.</p>`;
    }
    tabla('optimo'); onSeg('pp-v', tabla);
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
    app.innerHTML = `${encab('Plan de valor · Caja del EJ27', 'Sin el plan la caja se vuelve negativa en diciembre; con el plan se sostiene sin deuda nueva',
      `Base: caja día por día validada contra el mayor de Clarion (real hasta el ${esc(cj.ultimo_real)}). Mínimo sin el plan ${mu(cj.base.minimo.usd_m)} el ${esc(cj.base.minimo.fecha)}; con el plan ${mu(cj.optimo.minimo.usd_m)} el ${esc(cj.optimo.minimo.fecha)}. USD al dólar BNA divisa del día.`)}
      ${nav('plan-caja')}
      <div class="kpis k6">${kpi('Mínimo sin el plan', mu(cj.base.minimo.usd_m), cj.base.minimo.fecha, 'no')}${kpi('Mínimo con el plan', mu(cj.optimo.minimo.usd_m), cj.optimo.minimo.fecha, 'av')}
        ${kpi('Si el plan rinde la mitad', mu(cj.optimo_mitad.minimo.usd_m), cj.optimo_mitad.minimo.fecha, 'av')}${kpi('Días debajo del mínimo', String(cj.optimo.dias_bajo_minimo), 'base ' + cj.base.dias_bajo_minimo + ' días')}
        ${kpi('Caja mínima exigida', mu(cj.caja_minima), 'política de Tesorería')}${kpi('Renovaciones del EJ27', mu(cj.renovaciones.reduce((a, r) => a + r.usd_m, 0)), cj.renovaciones.length + ' préstamos, sin deuda nueva')}</div>
      ${graf('pc-d', 'Saldo de caja y bancos, día por día', 'M USD; real hasta el último día cerrado y proyección; la línea punteada es la caja mínima', 'Fuente: tesorería · caja multiescala (mayor de Clarion al BNA del día) y palancas del plan.', 'xalto')}
      ${sec(1, 'Conceptos', 'Cobros y pagos por concepto, en la escala que elijas')}
      <div class="ctrl">Escala ${seg('pc-e', [['semana', 'Semana'], ['mes', 'Mes'], ['trimestre', 'Trimestre'], ['anio', 'Año']], esc_)}</div>
      <div class="tabla-env" id="pc-t"><div class="cargando">Leyendo la caja…</div></div>
      <div class="recuadro alerta"><p><b>Diciembre es el punto débil.</b> Stock y cobro recién empiezan a liberar caja: hay ${cj.optimo.dias_bajo_minimo} días debajo de la caja mínima. Se cubre con el plan de caja a 4 semanas del CFO (adelantar cobros grandes y correr pagos postergables), nunca alargando el plazo de Corteva.</p></div>`;
    const xs = d.dias.map(x => x.slice(8, 10) + '/' + x.slice(5, 7));
    G.lineas('#pc-d', { x: xs, series: [{ n: 'Sin el plan', d: d.base, color: '#A7A9AC' }, { n: 'Con el plan', d: d.optimo, color: '#2B8A3E' }, { n: 'Mitad del plan', d: d.mitad, color: '#1F5FA8', punteada: true },
      { n: 'Caja mínima', d: d.dias.map(() => cj.caja_minima), color: '#C8102E', punteada: true }] }, { unidad: 'M' });
    async function tabla(e) {
      const t = $('#pc-t');
      try {
        const r = await fetch('/api/tesoreria/multiescala?escala=' + e, { credentials: 'same-origin' });
        const j = await r.json();
        if (!r.ok || j.error) throw new Error(j.error || 'sin datos');
        const per = j.periodos || [], filas = (j.filas || []).filter(f => f.celdas.some(c => c.valor)), sal = j.saldos || [];
        const u = x => x == null ? '–' : window.G.F.usd(x);
        const etq = p => e === 'mes' ? MES(p.clave) : e === 'semana' ? p.clave.slice(8, 10) + '/' + p.clave.slice(5, 7) : p.clave;
        const tip = c => `Real ${u(c.real)} · proyectado ${u(c.proyectado_dias_reales != null ? c.proyectado_dias_reales : c.proyectado)} · desvío ${u(c.desvio)}`;
        let grupo = '';
        t.innerHTML = `<table class="t"><thead><tr><th>Concepto (USD)</th>${per.map(p => `<th class="${p.tipo === 'proyectado' ? 'nota' : ''}" title="${esc(p.desde + ' a ' + p.hasta + ' · ' + p.tipo)}">${esc(etq(p))}</th>`).join('')}<th>Total</th></tr></thead><tbody>
          <tr><td class="izq"><b>Saldo inicial</b></td>${sal.map(s => `<td>${u(s.saldo_inicial)}</td>`).join('')}<td></td></tr>
          ${filas.map(f => { const g = f.grupo !== grupo ? (grupo = f.grupo, `<tr><td class="izq nota" colspan="${per.length + 2}"><b>${esc(f.grupo)}</b></td></tr>`) : '';
            return g + `<tr><td class="izq">${esc(f.nombre)}</td>${f.celdas.map(c => `<td class="${sg(c.valor)}" title="${esc(tip(c))}">${u(c.valor)}</td>`).join('')}<td><b>${u(f.total)}</b></td></tr>`; }).join('')}
          <tr class="tot"><td class="izq">Saldo final</td>${sal.map(s => `<td class="${sg(s.saldo_final)}">${u(s.saldo_final)}</td>`).join('')}<td></td></tr>
          <tr><td class="izq">Saldo mínimo del período</td>${sal.map(s => `<td class="${s.saldo_minimo < s.caja_minima ? 'neg' : ''}" title="${esc(s.fecha_minimo)}">${u(s.saldo_minimo)}</td>`).join('')}<td></td></tr>
          <tr><td class="izq">Días debajo de la caja mínima</td>${sal.map(s => `<td>${s.dias_bajo_minimo}</td>`).join('')}<td></td></tr></tbody></table>
          <p class="nota">Sin las palancas del plan: es la caja base validada. Real hasta el ${esc(j.ultimo_real)}; columnas en gris, proyectadas. Pasá el mouse por una celda para ver real, proyectado y desvío.</p>`;
      } catch (err) { t.innerHTML = `<p class="nota">No se pudo leer la caja multiescala (${esc(err.message)}). La ruta /api/tesoreria/multiescala necesita la plataforma reiniciada.</p>`; }
    }
    tabla(esc_); onSeg('pc-e', tabla);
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
        ${graf('pvv-c', 'CFROI por ejercicio', '% real sobre activos brutos (Madden) contra la tasa real de mercado', 'Fuente: valuacion/valor_solvencia.py.', 'alto')}</div>
      ${sec(1, 'Decisiones', 'Qué sube el valor sin empeorar la solvencia')}
      <div class="tabla-env"><table class="t"><thead><tr><th>Decisión</th><th>Δ patrimonio</th><th>Z″ mínimo 5 años</th><th>PD máxima</th><th>¿Sube el valor?</th><th>¿Cuida la solvencia?</th></tr></thead><tbody>
        ${de.map(x => `<tr class="${x.sube_valor && x.no_empeora_solvencia ? 'destacada' : ''}"><td class="izq">${esc(x.decision)}</td><td class="${sg(x.dE)}">${mus(x.dE)}</td><td>${nf(x.z_min)}</td><td>${pc(x.pd_max)}</td><td>${x.sube_valor ? 'Sí' : 'No'}</td><td>${x.no_empeora_solvencia ? 'Sí' : 'No'}</td></tr>`).join('')}</tbody></table></div>
      ${sec(2, 'Lectura', 'Lo que dice la valuación')}
      ${(V.lectura || []).slice(1).map(t => `<p class="lead">${esc(t)}</p>`).join('')}
      ${sec(3, 'Sensibilidad', 'El riesgo país de noviembre todavía no está confirmado')}
      <div class="tabla-env"><table class="t"><thead><tr><th>Caso</th><th>Ku</th><th>Patrimonio status quo</th><th>Con el plan</th><th>Óptimo</th></tr></thead><tbody>
        ${(V.sensibilidad || []).map(s => `<tr><td class="izq">${esc(s.caso)}</td><td>${pc(s.ku)}</td><td class="${sg(s.status_quo)}">${mu(s.status_quo)}</td><td class="${sg(s.plan)}">${mu(s.plan)}</td><td class="${sg(s.optimo)}">${mu(s.optimo)}</td></tr>`).join('')}</tbody></table></div>`;
    G.lineas('#pvv-z', { x: ze.map(r => 'EJ' + String(r.ej).slice(2)), series: [{ n: 'Z″ contable', d: ze.map(r => r.z) }, { n: 'Z″ repetible', d: ze.map(r => r.z_repetible), color: '#2B8A3E' }] }, { unidad: 'x' });
    G.lineas('#pvv-c', { x: cf.map(r => 'EJ' + String(r.ej).slice(2)), series: [{ n: 'CFROI', d: cf.map(r => r.cfroi) }, { n: 'Tasa real de mercado', d: cf.map(() => V.cfroi.tasa_real), color: '#C8102E', punteada: true }] }, { unidad: 'p' });
  }

  return { vPlan, vUnidades, vPresupuesto, vCaja, vValor };
})();
