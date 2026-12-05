/* Tablero de la Dirección · Flujo de bancos día por día (#/vivo-flujo), 26/11/2026.
   El saldo de las cuentas bancarias con cuatro capas: histórico (mayor de Clarion), lo que se proyectó y no se dio (fantasma), lo firme
   (ya emitido, con fecha) y lo estimado (encima, con el escenario elegido). La deuda bancaria no se toma: se ve como el faltante para la
   caja mínima y su costo. La banda dice cuánto tener en pesos (pico de 15 días, regla de la posición óptima) y cuánto en dólares.
   Cada barra abre sus comprobantes. Datos: /api/pentagono/vivo/flujo (pentagono/flujo_bancos.py). Gráfico con G.montar + G.marco. */
(function () {
  /* «Recalcular ahora»: marca el pedido para que el servidor recalcule en el momento y vuelve a pintar la pantalla */
  document.addEventListener('click', e => { if (e.target && e.target.id === 'fb-forzar') { e.preventDefault(); window.__fbForzar = true; window.dispatchEvent(new HashChangeEvent('hashchange')); } });

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const C = { tinta: '#121212', azul: '#1F4E79', naranja: '#D9822B', verde: '#2B8A3E', rojo: '#C8102E', rojo2: '#E8A6A6', verde2: '#9CC9A6',
    gris: '#8C8C8C', ambar: '#E0A100' };
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const fm = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, Math.abs(v) >= 1e7 ? 1 : 2) + ' M';
  const fs = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + (Math.abs(v) < 5000 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, Math.abs(v) >= 1e7 ? 1 : 2) + ' M');
  const fu = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + 'USD ' + nf(Math.abs(v));
  const fecha = s => { if (!s) return '–'; const d = s.slice(0, 10).split('-'); return d[2] + '/' + d[1] + '/' + d[0] + (s.length > 10 ? ' ' + s.slice(11, 16) : ''); };
  const dm = s => s.slice(8, 10) + '/' + s.slice(5, 7);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const M = v => v == null || !isFinite(v) ? null : v / 1e6;
  const LS = k => { try { return localStorage.getItem('fb-' + k); } catch (e) { return null; } };
  const LSg = (k, v) => { try { localStorage.setItem('fb-' + k, v); } catch (e) { } };

  function estilos() {
    if ($('#fb-estilos')) return;
    const s = document.createElement('style'); s.id = 'fb-estilos';
    s.textContent = `
.fb-ctrl{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;font-size:12.5px;margin:8px 0}
.fb-l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600}
.fb-sello{font-size:12px;color:var(--tinta2);border-top:1px solid var(--grilla);border-bottom:1px solid var(--grilla);padding:7px 0;margin:6px 0 12px;line-height:1.55}
.fb-lienzo{width:100%;height:600px}
@media(max-width:800px){.fb-lienzo{height:520px}}
.fb-ley{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:11.5px;color:var(--tinta2);margin:4px 0 2px}
.fb-ley i{display:inline-block;width:14px;height:3px;vertical-align:middle;margin-right:5px}
.fb-ley i.b{height:10px;width:8px}
.fb-dos{display:grid;grid-template-columns:1fr 1fr;gap:28px;margin-top:18px}
@media(max-width:900px){.fb-dos{grid-template-columns:1fr}}
.fb-caja{border-top:2px solid var(--tinta);padding-top:10px}
.fb-caja h3{font:700 15px var(--sans);margin:0 0 6px}
.fb-caja p{font-size:13px;line-height:1.55;margin:4px 0}
.fb-reco{border-left:4px solid var(--roja,#E3120B);padding:8px 14px;background:#FBFAF7;font-size:14px;line-height:1.55;margin:8px 0}
.fb-modal{position:fixed;inset:0;background:rgba(0,0,0,.35);z-index:9000;display:flex;justify-content:flex-end}
.fb-panel{background:var(--papel,#fff);width:min(760px,100%);height:100%;overflow:auto;padding:18px 22px;box-shadow:-4px 0 18px rgba(0,0,0,.15)}
.fb-panel h2{font:700 22px var(--serif);margin:4px 0 2px}
.fb-panel .x{float:right;font:600 13px var(--sans);border:1px solid var(--tinta);background:#fff;padding:4px 10px;cursor:pointer}
.fb-panel details{border-bottom:1px solid var(--grilla);padding:6px 0}
.fb-panel summary{cursor:pointer;font-size:13px;display:flex;justify-content:space-between;gap:10px}
.fb-panel .doc{font-size:12px;color:var(--tinta2);padding:4px 0 4px 14px;border-left:2px solid var(--grilla);margin:4px 0}
.fb-num{font-variant-numeric:tabular-nums;white-space:nowrap}
`;
    document.head.appendChild(s);
  }

  async function pedir(url) {
    const r = await fetch(url, { credentials: 'same-origin' });
    let j = null; try { j = await r.json(); } catch (e) { }
    if (!r.ok || !j || j.ok === false) throw new Error((j && j.error) || ('HTTP ' + r.status));
    return j;
  }

  async function vista(app, ctx, opt = {}) {
    estilos();
    const EMB = !!opt.embed;
    const { encab, kpi } = ctx;
    let esc0 = LS('esc') || 'base';
    let modo = LS('modo') || 'capa', catSel = LS('cat') || 'todas', conGranos = LS('granos') === '1', DATA = null, SUPQ = '';
    const PAL = ['#1F4E79', '#C8102E', '#2B8A3E', '#D9822B', '#6F4E9C', '#0B7A75', '#8C6D1F', '#5C5C5C', '#B0306A'];
    app.innerHTML = (EMB ? `<p class="lead" style="margin-top:4px"><b>Las cuentas bancarias hasta el 30/06/2027:</b> lo real, lo que se esperaba y no se dio, lo firme y lo estimado con su banda de probabilidad, la caja mínima, el primer día de riesgo y la decisión de liquidez. <a href="#/vivo-flujo">Abrir la pantalla completa →</a></p>` : encab('Qué prevemos · Caja', 'Flujo de bancos día por día',
      'El saldo de las cuentas bancarias, desde la historia real hasta junio: lo que pasó, lo que se esperaba y no se dio, lo ya emitido con fecha y lo estimado encima. La deuda bancaria no se toma: se ve cuánto faltaría para no bajar de la caja mínima y cuánto costaría, y antes van las palancas. La banda dice cuánto tener en pesos y cuánto en dólares cada día.')) +
      `<div class="fb-ctrl"><span class="fb-l">Escenario</span><span class="seg" id="fb-esc">${[['base', 'Base'], ['pesimista', 'Pesimista'], ['optimista', 'Optimista'], ['propio', 'Propio']].map(([v, t]) => `<button data-v="${v}" class="${v === esc0 ? 'act' : ''}">${t}</button>`).join('')}</span>
        <a href="#/vivo-caja" style="font-size:12.5px">Escenarios y sensibilidad →</a> <a href="#/caja-unidades" style="font-size:12.5px;margin-left:14px">Caja por unidad, plan y real contra estimado →</a></div>
       <div id="fb-cuerpo"><p class="cargando">Armando el flujo (la primera vez, unos 20 segundos)…</p></div>`;
    $$('#fb-esc button').forEach(b => b.onclick = () => { $$('#fb-esc button').forEach(x => x.classList.toggle('act', x === b)); esc0 = b.dataset.v; LSg('esc', esc0); cargar(); });

    async function cargar() {
      const cuerpo = $('#fb-cuerpo');
      cuerpo.querySelector('.fb-lienzo') ? cuerpo.style.opacity = .5 : 0;
      const FZ = window.__fbForzar ? '&forzar=1' : ''; window.__fbForzar = false;
      let D; try { D = await pedir('/api/pentagono/vivo/flujo?escenario=' + esc0 + SUPQ + FZ); } catch (e) { cuerpo.innerHTML = `<div class="aviso">No se pudo armar el flujo: ${esc(e.message)}</div>`; return; }
      cuerpo.style.opacity = 1;
      DATA = D;
      pintar(cuerpo, D);
    }

    function pintar(cuerpo, D) {
      const H = D.historia, P = D.proyeccion, Q = D.deuda, PO = D.posicion || {}, CO = D.conciliacion || {};
      const nP = P.dias.length, iMin = P.saldo_estimado.reduce((a, v, i, x) => v < x[a] ? i : a, 0);
      const mc = CO.mayor_cierre_ayer || {};
      cuerpo.innerHTML = `
        <div class="fb-sello"><b>Hoy en banco ${fm(D.saldo_hoy)}</b> (foto de Tesorería del ${fecha(D.hoy)}: pesos ${fm((CO.por_moneda || {}).ARS)}, dólares ${fm((CO.por_moneda || {}).USD)}) · mayor de Clarion al cierre de ayer ${fm(mc.total_usd)} (pesos ${nf((mc.pesos_ars || 0) / 1e6, 1)} M$ al BNA ${nf(mc.tc, 1)}; dólares ${fm(mc.dolares_usd)}) · escenario <b>${esc(D.escenario.nombre)}</b>${D.escenario.desde ? ', cambios desde ' + esc(D.escenario.desde) : ''}.${D.calculado ? ` · <span style="color:#666">calculado ${esc(D.calculado.slice(8, 10) + '/' + D.calculado.slice(5, 7) + ' ' + D.calculado.slice(11, 16))}${D.recalculando ? ' · <b>actualizando en segundo plano</b> (recargá en un minuto)' : ''}</span> <a href="#" id="fb-forzar" style="font-size:12px">Recalcular ahora</a>` : ''}
          ${D.aviso_historia ? `<br><span style="color:${C.rojo}">${esc(D.aviso_historia)}</span>` : ''}</div>
        <div id="fb-oficial"></div>
        <div class="kpis k6">
          ${kpi('Hoy en banco', fm(D.saldo_hoy), `pesos ${fm((CO.por_moneda || {}).ARS)} · dólares ${fm((CO.por_moneda || {}).USD)}`)}
          ${kpi('Saldo firme al ' + dm(D.hasta), fm(P.saldo_firme[nP - 1]), 'sólo lo ya emitido, con fecha')}
          ${kpi('Saldo estimado mínimo', fm(P.saldo_estimado[iMin]), fecha(P.dias[iMin]) + ' · con lo estimado y el escenario', P.saldo_estimado[iMin] < D.caja_minima ? 'no' : 'ok')}
          ${kpi('Faltaría para la caja mínima', fm(Q.pico), Q.dia_pico ? `pico ${fecha(Q.dia_pico)} · ${Q.dias_bajo_minimo} días bajo ${fm(D.caja_minima)}` : 'nunca baja de la caja mínima', Q.pico > 0 ? 'no' : 'ok')}
          ${kpi('Costo si se cubriera con deuda', fu(Q.costo_usd), `a la tasa efectiva de la cartera (${nf(Q.tasa * 100, 2)} %) · la regla es no tomarla`)}
          ${kpi('Pesos a tener hoy (bancos)', fm(P.en_pesos[0]), `pagos en pesos de los próximos 15 días desde hoy (sueldos, cargas, impuestos y gastos), con tope en lo disponible en bancos · el resto (${fm(P.en_dolares[0])}) en dólares. No es el pico de 15 días de la posición óptima, que toma la quincena más cargada del horizonte y toda la liquidez`)}
        </div>
        <div class="graf" style="margin-top:12px"><h3>Saldo de las cuentas bancarias y movimientos de cada día</h3>
          <p class="sub">Arriba el saldo de cierre de cada día; abajo las entradas y salidas. Tocá una barra para ver los comprobantes. Arrastrá la regla de abajo para ver otro tramo.</p>
          <div class="fb-ctrl"><span class="fb-l">Barras por</span><span class="seg" id="fb-modo">${[['capa', 'Certeza (firme · probable · posible)'], ['categoria', 'Categoría']].map(([v, t]) => `<button data-v="${v}" class="${v === modo ? 'act' : ''}">${t}</button>`).join('')}</span>
            <span class="fb-l">Categoría</span><select id="fb-cat" style="font:500 12.5px var(--sans);padding:4px 6px;border:1px solid var(--tinta)"><option value="todas">Todas (apiladas)</option>${D.categorias.map(c => `<option value="${c.id}" ${c.id === catSel ? 'selected' : ''}>${esc(c.nombre)} (por subcategoría)</option>`).join('')}</select>
            <label style="font-size:12.5px"><input type="checkbox" id="fb-gra" ${conGranos ? 'checked' : ''}> Granos: liquidaciones de exportadores (informativo, no suma)</label></div>
          <div class="fb-ley"><span><i style="background:${C.tinta}"></i>Histórico (mayor)</span><span><i style="background:${C.gris};border-top:1px dashed ${C.gris};height:0"></i>Se esperaba y no se dio</span><span><i style="background:none;border-top:2px dashed ${C.azul};height:0"></i>Firme (emitido)</span><span><i style="background:none;border-top:2px dotted ${C.naranja};height:0"></i>Estimado (esperado)</span><span><i style="background:${C.naranja};height:8px;opacity:.18"></i>Banda P10–P90 (Monte Carlo)</span><span><i style="background:none;border-top:2px dashed ${C.verde};height:0"></i>Con el plan para cubrir el faltante</span><span><i style="background:${C.rojo};height:8px;opacity:.25"></i>Faltante para la caja mínima</span><span><i style="background:${C.ambar};height:8px;opacity:.35"></i>Tener en pesos</span><span><i style="background:${C.azul};height:8px;opacity:.15"></i>Tener en dólares</span>
            <span><i class="b" style="background:${C.verde}"></i>Entra firme</span><span><i class="b" style="background:${C.verde};opacity:.45;border:1px dashed ${C.verde}"></i>Entra probable</span><span><i class="b" style="background:#fff;border:1px dashed ${C.verde}"></i>Entra posible</span><span><i class="b" style="background:${C.rojo}"></i>Sale firme</span><span><i class="b" style="background:${C.rojo};opacity:.45;border:1px dashed ${C.rojo}"></i>Sale probable</span><span><i class="b" style="background:#fff;border:1px dashed ${C.rojo}"></i>Sale posible</span><span><i class="b" style="background:#fff;border:1px solid ${C.gris}"></i>No se dio</span><span><i class="b" style="background:rgba(111,78,156,.25);border:1px solid #6F4E9C"></i>Endoso: no pasa por el banco (entra y sale)</span></div>
          <div class="fb-ley" id="fb-ley-cat"></div>
          <div class="fb-lienzo" id="fb-g"></div>
          <div class="fuente">Fuente: histórico, ${esc(D.fuentes.historia)}; barras históricas, ${esc(D.fuentes.barras_historia)}; no se dio, ${esc(D.fuentes.fantasma)}; firme y estimado, ${esc(D.fuentes.proyeccion)}; escenario, ${esc(D.fuentes.escenario)}. USD; las cuentas en pesos al dólar BNA de cada día.</div></div>
        <div class="fb-dos">
          <div class="fb-caja"><h3>Posición: pesos o dólares</h3><div id="fb-pos"></div></div>
          <div class="fb-caja"><h3>Antes de tomar deuda</h3><div id="fb-deuda"></div></div></div>
        <div class="seccion" style="margin-top:22px"><div class="graf"><h3>Los próximos días, uno por uno</h3><p class="sub">Saldo de cierre de cada día con su tipo: histórico, firme o estimado.</p><div class="tabla-env" id="fb-tabla"></div></div></div>
        <div class="seccion" id="fx-plan" style="margin-top:22px"></div>
        <div class="seccion" id="fx-decision"></div>
        <div class="seccion" id="fx-endosos"></div>
        <div class="seccion" id="fx-fuentes"></div>
        <div class="seccion" id="fx-diaria"></div>
        <div class="seccion"><div class="graf"><h3>Por categoría y subcategoría</h3><p class="sub">Sin consolidar: cada medio y cada destino por separado. Tocá una categoría para abrir sus subcategorías. USD.</p><div class="tabla-env" id="fb-cat-t"></div></div></div>
        <div class="seccion" id="fb-granos"></div>
        <div class="seccion" id="fx-modelos"></div>
        <div class="seccion"><div class="graf"><h3>Llegar al saldo de las cuentas bancarias</h3><p class="sub">Arranque de la proyección (foto de Tesorería de hoy) contra el mayor de Clarion al cierre de ayer, cuenta por cuenta.</p><div class="tabla-env" id="fb-conc"></div></div></div>`;
      $$('#fb-modo button').forEach(b => b.onclick = () => { $$('#fb-modo button').forEach(x => x.classList.toggle('act', x === b)); modo = b.dataset.v; LSg('modo', modo); grafico(DATA); });
      $('#fb-cat').onchange = () => { catSel = $('#fb-cat').value; LSg('cat', catSel); if (catSel !== 'todas' && modo !== 'categoria') { modo = 'categoria'; LSg('modo', modo); $$('#fb-modo button').forEach(x => x.classList.toggle('act', x.dataset.v === modo)); } grafico(DATA); };
      $('#fb-gra').onchange = () => { conGranos = $('#fb-gra').checked; LSg('granos', conGranos ? '1' : '0'); grafico(DATA); };
      grafico(D);
      if (EMB) ['#fb-tabla', '#fb-cat-t', '#fb-conc', '#fx-fuentes', '#fx-diaria', '#fx-modelos', '#fb-granos'].forEach(id => { const e = $(id); if (!e) return; const g = e.closest('.seccion') || e; g.remove(); });
      posicion(D); deuda(D);
      if (window.POSICION_OFICIAL_FRANJA && D.escenario.id === 'base') window.POSICION_OFICIAL_FRANJA($('#fb-oficial'), ctx, Q.pico, 'Esta pantalla mira sólo bancos (foto de la mañana) y');
      if (!EMB) { tabla(D); categorias(D); granos(D); conciliacion(D); }
      const X = window.FLUJO_EXT;
      if (X) {
        const seguro = (f, ...a) => { try { f(...a); } catch (e) { console.error(e); } };
        if (X.plan) seguro(X.plan, D, $('#fx-plan'), ctx, () => cargar());
        seguro(X.decision, D, $('#fx-decision'), ctx, q => { SUPQ = Object.entries(q).map(([k, v]) => '&' + k + '=' + encodeURIComponent(v)).join(''); cargar(); });
        seguro(X.endosos, D, $('#fx-endosos'));
        if (!EMB) { seguro(X.fuentes, D, $('#fx-fuentes'), ctx); seguro(X.tablaDiaria, D, $('#fx-diaria')); seguro(X.modelos, D, $('#fx-modelos')); }
      }
    }

    function grafico(D) {
      const G = window.G, H = D.historia, P = D.proyeccion;
      const dias = H.dias.concat(P.dias), nH = H.dias.length, nP = P.dias.length;
      const pad = (arr, antes) => antes ? arr.concat(Array(nP).fill(null)) : Array(nH).fill(null).concat(arr);
      // la línea firme y la estimada arrancan en el cierre de ayer (escalón continuo)
      const unir = arr => Array(nH - 1).fill(null).concat([H.saldo[nH - 1]]).concat(arr);
      const sHist = pad(H.saldo.map(M), true), sFant = pad(H.fantasma.map(M), true);
      const sFirme = unir(P.saldo_firme).map(M), sEst = unir(P.saldo_estimado).map(M);
      const base = pad(P.saldo_estimado.map(v => M(Math.min(v, D.caja_minima))), false);
      const falta = pad(P.deuda_necesaria.map(v => v > 0 ? M(v) : 0), false);
      const pPes = pad(P.en_pesos.map(M), false), pUsd = pad(P.en_dolares.map(M), false);
      const AB = (D.riesgo || {}).abanico;
      const f10 = AB ? unir(AB.p10).map(M) : null, fAncho = AB ? unir(AB.p90.map((v, i) => v - AB.p10[i])).map((v, i) => i < nH - 1 ? null : (i === nH - 1 ? 0 : M(v))) : null;
      const bar = (arr, antes) => pad(arr.map(v => v ? M(v) : null), antes);
      const umbral = 0.4;   // M USD: las barras más grandes llevan su monto
      const etq = { show: true, fontSize: 9.5, color: C.tinta, formatter: p => p.value != null && Math.abs(p.value) >= umbral ? (p.value > 0 ? '+' : '−') + nf(Math.abs(p.value), 1) : '' };
      const sb = (n, data, color, extra) => Object.assign({ name: n, type: 'bar', xAxisIndex: 1, yAxisIndex: 1, stack: 'mov', data, itemStyle: { color }, barMaxWidth: 14, barGap: '-100%', z: 4,
        label: Object.assign({}, etq, { position: 'inside' }), labelLayout: { hideOverlap: true } }, extra || {});
      const META = {};
      let barras;
      const NOMSUB = {}, CATDE = {};
      D.categorias.forEach(cg => cg.subs.forEach(x => { NOMSUB[x.id] = x.nombre; CATDE[x.id] = cg.id; }));
      if (modo === 'categoria') {
        const grupos = catSel === 'todas' ? D.categorias.map(cg => ({ id: cg.id, nombre: cg.nombre, subs: cg.subs.map(x => x.id), cat: cg.id }))
          : (D.categorias.find(cg => cg.id === catSel) || { subs: [] }).subs.map(x => ({ id: x.id, nombre: x.nombre, subs: [x.id], cat: catSel, sub: x.id }));
        const suma = (src, ids, k) => { const n = k ? nP : nH, out = Array(n).fill(0); ids.forEach(id => { const v = src[id]; if (!v) return; const a = k ? v[k] : v; for (let i = 0; i < n; i++) out[i] += a[i] || 0; }); return out; };
        barras = []; const ley = [];
        grupos.forEach((g, j) => {
          const col = PAL[j % PAL.length];
          const r = suma(H.por_sub, g.subs), f = suma(P.por_sub, g.subs, 'firme'), e = suma(P.por_sub, g.subs, 'estimado');
          if (![...r, ...f, ...e].some(v => Math.abs(v) > 0.5)) return;
          ley.push(`<span><i class="b" style="background:${col}"></i>${esc(g.nombre)}</span>`);
          [['real', r, true, .45], ['firme', f, false, 1], ['estimado', e, false, .5]].forEach(([t, arr, antes, op]) => {
            if (!arr.some(v => Math.abs(v) > 0.5)) return;
            const nom = `${g.nombre} · ${t === 'real' ? 'real' : t}`;
            META[nom] = { tipo: t, cat: g.cat, sub: g.sub || null, nombre: g.nombre };
            barras.push(sb(nom, bar(arr, antes), col, { itemStyle: t === 'estimado' ? { color: 'rgba(255,255,255,.85)', borderColor: col, borderType: 'dashed', borderWidth: 1.2 } : { color: col, opacity: op }, label: { show: false } }));
          });
        });
        $('#fb-ley-cat').innerHTML = ley.join('') + `<span style="color:${C.gris}">tono apagado = real · pleno = firme · contorno a rayas = estimado</span>`;
      } else {
        $('#fb-ley-cat').innerHTML = '';
        const pc = P.por_cert || {}, cz = k => pc[k] || Array(nP).fill(0);
        const est = (col, cert) => cert === 'firme' ? { color: col } : cert === 'probable' ? { color: col, opacity: .45, borderColor: col, borderType: 'dashed', borderWidth: 1 } : { color: 'rgba(255,255,255,.9)', borderColor: col, borderType: 'dashed', borderWidth: 1.2 };
        barras = [sb('Entró (real)', bar(H.entradas, true), C.verde2, { tipo: 'real' }), sb('Salió (real)', bar(H.salidas, true), C.rojo2, { tipo: 'real' })];
        [['firme', 'Entra firme', 'Sale firme'], ['probable', 'Entra probable', 'Sale probable'], ['posible', 'Entra posible', 'Sale posible']].forEach(([ce, ni, no]) => {
          const ing = cz(ce + '|cobros').map((v, i) => v + (ce === 'posible' ? Math.max((pc['posible|escenario'] || [])[i] || 0, 0) : 0));
          const egr = cz(ce + '|pagos').map((v, i) => v + (ce === 'posible' ? Math.min((pc['posible|escenario'] || [])[i] || 0, 0) : 0));
          barras.push(sb(ni, bar(ing, false), C.verde, { itemStyle: est(C.verde, ce) }));
          barras.push(sb(no, bar(egr, false), C.rojo, { itemStyle: est(C.rojo, ce) }));
          META[ni] = { tipo: 'c_' + ce, signo: 'in' }; META[no] = { tipo: 'c_' + ce, signo: 'out' };
        });
      }
      barras.push(Object.assign(sb('No se dio', bar(H.no_se_dio, true), '#fff', { tipo: 'no_se_dio' }), { stack: 'ns', z: 1, itemStyle: { color: 'rgba(255,255,255,0)', borderColor: C.gris, borderWidth: 1, borderType: 'dashed' }, label: { show: false } }));
      const EH = (D.endosos_hist || {}).dias || {};
      if (Object.keys(EH).length) {
        const eIn = H.dias.map(d => EH[d] ? EH[d].total : null), eOut = eIn.map(v => v == null ? null : -v);
        const estE = { color: 'rgba(111,78,156,.18)', borderColor: '#6F4E9C', borderWidth: 1, decal: { symbol: 'rect', dashArrayX: [1, 0], dashArrayY: [2, 3], rotation: -0.78, color: 'rgba(111,78,156,.55)' } };
        barras.push(Object.assign(sb('Endoso: entra el cheque del cliente (no pasa por el banco)', bar(eIn, true), '#6F4E9C'), { stack: 'end', z: 2, itemStyle: estE, label: { show: false } }));
        barras.push(Object.assign(sb('Endoso: sale al proveedor (no pasa por el banco)', bar(eOut, true), '#6F4E9C'), { stack: 'end', z: 2, itemStyle: estE, label: { show: false } }));
      }
      const GR = D.granos || {};
      if (conGranos && GR.liquidaciones_dia) {
        barras.push(Object.assign(sb('Granos: liquidaciones de exportadores (informativo)', bar(GR.liquidaciones_dia, false), '#fff'),
          { stack: 'gra', itemStyle: { color: 'rgba(111,78,156,.12)', borderColor: '#6F4E9C', borderWidth: 1 }, label: { show: false } }));
      }
      const c = G.montar('#fb-g'); if (!c) return;
      const i0 = Math.max(0, nH - 30), i1 = Math.min(dias.length - 1, nH + 60);
      const tipo = i => i < nH ? 'histórico' : 'proyectado';
      c.setOption({
        animationDuration: 300, textStyle: { fontFamily: 'Helvetica Neue,Arial,sans-serif', color: C.tinta },
        axisPointer: { link: [{ xAxisIndex: 'all' }] },
        grid: [{ left: 48, right: 80, top: 26, height: '52%' }, { left: 48, right: 80, top: '66%', height: '22%' }],
        xAxis: [{ type: 'category', data: dias, gridIndex: 0, axisLabel: { show: false }, axisTick: { show: false }, axisLine: { lineStyle: { color: '#BBB' } } },
          { type: 'category', data: dias, gridIndex: 1, axisLabel: { formatter: v => dm(v), fontSize: 10.5, color: '#3D3D3D' }, axisLine: { lineStyle: { color: '#BBB' } } }],
        yAxis: [{ type: 'value', gridIndex: 0, name: 'saldo, M USD', nameTextStyle: { fontSize: 10, color: C.gris }, axisLabel: { fontSize: 10.5, formatter: v => nf(v, 1) }, splitLine: { lineStyle: { color: '#ECECEC' } } },
          { type: 'value', gridIndex: 1, name: 'movimientos', nameTextStyle: { fontSize: 10, color: C.gris }, axisLabel: { fontSize: 10, formatter: v => nf(v, 1) }, splitLine: { lineStyle: { color: '#F2F2F2' } } }],
        dataZoom: [{ type: 'inside', xAxisIndex: [0, 1], startValue: i0, endValue: i1 }, { type: 'slider', xAxisIndex: [0, 1], startValue: i0, endValue: i1, bottom: 4, height: 16, labelFormatter: v => dm(dias[v] || '') }],
        tooltip: { trigger: 'axis', confine: true, backgroundColor: '#fff', borderColor: C.tinta, borderWidth: 1, textStyle: { fontSize: 12, color: C.tinta },
          formatter: ps => { const i = ps[0].dataIndex, d = dias[i]; const f = []; const add = (t, v) => { if (v != null && v !== 0) f.push(`<tr><td>${t}</td><td style="text-align:right;padding-left:12px">${fs(v * 1e6)}</td></tr>`); };
            let cab;
            if (i < nH) { cab = `Cierre <b>${fm(H.saldo[i])}</b> · histórico`; if (H.fantasma[i] != null) add('Se esperaba (saldo)', H.fantasma[i] / 1e6 - H.saldo[i] / 1e6); add('Entradas', M(H.entradas[i])); add('Salidas', M(H.salidas[i])); add('No se dio', M(H.no_se_dio[i])); }
            else { const k = i - nH; cab = `Cierre firme <b>${fm(P.saldo_firme[k])}</b> · estimado <b>${fm(P.saldo_estimado[k])}</b>` + (AB ? `<br>P10 ${fm(AB.p10[k])} · P90 ${fm(AB.p90[k])} · P(bajo la mínima) ${nf(AB.p_bajo_minimo[k] * 100, 0)} % · P(descubierto) ${nf(AB.p_descubierto[k] * 100, 0)} %` : ''); add('Entra firme', M(P.firme_in[k])); add('Entra estimado', M(P.est_in[k])); add('Sale firme', M(P.firme_out[k])); add('Sale estimado', M(P.est_out[k])); if (P.deuda_necesaria[k] > 0) add('Faltaría para la caja mínima', M(P.deuda_necesaria[k])); add('Tener en pesos', M(P.en_pesos[k])); }
            if (modo === 'categoria') { const pc = ps.filter(x => META[x.seriesName] && x.value); if (pc.length) { f.push('<tr><td colspan="2" style="padding-top:4px;color:#8C8C8C">por categoría</td></tr>'); pc.forEach(x => add(x.seriesName, x.value)); } }
            if (conGranos && GR.liquidaciones_dia && i >= nH && GR.liquidaciones_dia[i - nH]) add('Granos: liquidación de exportadores (informativo)', M(GR.liquidaciones_dia[i - nH]));
            const ed = i < nH ? EH[H.dias[i]] : null;
            if (ed && ed.total) { f.push(`<tr><td colspan="2" style="padding-top:4px;color:#6F4E9C">Endosos (no pasan por el banco; neto 0): ${fs(ed.total)} en ${ed.n} valores</td></tr>`);
              ed.cheques.slice(0, 3).forEach(c => f.push(`<tr><td style="font-size:11px;color:#555">${esc(c.tipo || '')} ${esc(c.nro || '')} · ${esc(c.cliente || '—')} → ${esc(c.proveedor || '—')}</td><td style="text-align:right;padding-left:12px;font-size:11px">${fs(c.usd)}</td></tr>`)); }
            return `<div style="font-weight:700;margin-bottom:3px">${fecha(d)}</div><div style="margin-bottom:4px">${cab}</div><table>${f.join('')}</table><div style="color:${C.gris};font-size:11px;margin-top:4px">Tocá una barra para ver los comprobantes</div>`; } },
        series: [
          { name: 'Tener en pesos', type: 'line', step: 'end', stack: 'pos', data: pPes, symbol: 'none', lineStyle: { width: 0 }, areaStyle: { color: C.ambar, opacity: .22 }, silent: true, z: 1 },
          { name: 'Tener en dólares', type: 'line', step: 'end', stack: 'pos', data: pUsd, symbol: 'none', lineStyle: { width: 0 }, areaStyle: { color: C.azul, opacity: .08 }, silent: true, z: 1 },
          { name: 'base faltante', type: 'line', step: 'end', stack: 'falta', stackStrategy: 'all', data: base, symbol: 'none', lineStyle: { width: 0 }, silent: true, z: 1 },
          { name: 'Faltante para la caja mínima', type: 'line', step: 'end', stack: 'falta', stackStrategy: 'all', data: falta, symbol: 'none', lineStyle: { width: 0 }, areaStyle: { color: C.rojo, opacity: .14 }, silent: true, z: 1 },
          ...(AB ? [{ name: 'base banda', type: 'line', step: 'end', stack: 'fan', stackStrategy: 'all', data: f10, symbol: 'none', lineStyle: { width: 0 }, silent: true, z: 2 },
            { name: 'Banda P10–P90', type: 'line', step: 'end', stack: 'fan', stackStrategy: 'all', data: fAncho, symbol: 'none', lineStyle: { width: 0 }, areaStyle: { color: C.naranja, opacity: .16 }, silent: true, z: 2 }] : []),
          { name: 'Se esperaba y no se dio', type: 'line', step: 'end', data: sFant, symbol: 'none', connectNulls: false, lineStyle: { width: 1.4, type: 'dashed', color: C.gris }, z: 3 },
          { name: 'Histórico', type: 'line', step: 'end', data: sHist, symbol: 'none', lineStyle: { width: 2.2, color: C.tinta }, z: 5,
            markLine: { silent: true, symbol: 'none', data: [
              { xAxis: D.hoy, lineStyle: { color: C.tinta, width: 1.2 }, label: { formatter: `HOY EN BANCO\n${fm(D.saldo_hoy)}`, position: 'insideEndTop', fontSize: 10.5, fontWeight: 700, color: C.tinta } },
              { yAxis: M(D.caja_minima), lineStyle: { color: C.rojo, type: 'dashed', width: 1 }, label: { formatter: 'caja mínima ' + nf(D.caja_minima / 1e6, 2), position: 'insideStartTop', fontSize: 10, color: C.rojo } },
              { yAxis: 0, lineStyle: { color: C.tinta, width: .8 }, label: { show: false } }]
              .concat(AB && AB.punto_riesgo_cero && AB.punto_riesgo_cero !== D.hoy ? [{ xAxis: AB.punto_riesgo_cero, lineStyle: { color: C.rojo, width: 1, type: 'dashed' }, label: { formatter: 'riesgo de descubierto\n(P10 < 0) ' + dm(AB.punto_riesgo_cero), position: 'insideEndBottom', fontSize: 10, color: C.rojo } }] : [])
              .concat(AB && AB.punto_riesgo_minimo && AB.punto_riesgo_minimo !== D.hoy ? [{ xAxis: AB.punto_riesgo_minimo, lineStyle: { color: C.rojo, width: 1, type: 'dotted' }, label: { formatter: 'punto de riesgo ' + dm(AB.punto_riesgo_minimo), position: 'insideEndTop', fontSize: 10, color: C.rojo } }] : []) } },
          { name: 'Firme', type: 'line', step: 'end', data: sFirme, symbol: 'none', lineStyle: { width: 2, color: C.azul, type: 'dashed' }, z: 4,
            endLabel: { show: true, formatter: p => 'firme ' + nf(p.value, 2), color: C.azul, fontSize: 10.5, fontWeight: 600 } },
          ...(D.plan && D.plan.con ? [{ name: 'Con plan', type: 'line', step: 'end', data: unir(D.plan.con.saldo_con_plan).map(M), symbol: 'none', lineStyle: { width: 2.2, color: C.verde, type: [8, 3, 2, 3] }, z: 4,
            endLabel: { show: true, formatter: p => 'con plan ' + nf(p.value, 2), color: C.verde, fontSize: 10.5, fontWeight: 600 } }] : []),
          { name: 'Estimado', type: 'line', step: 'end', data: sEst, symbol: 'none', lineStyle: { width: 2.4, color: C.naranja, type: 'dotted' }, z: 4,
            endLabel: { show: true, formatter: p => 'estim. ' + nf(p.value, 2), color: C.naranja, fontSize: 10.5, fontWeight: 600 } },
          ...barras
        ]
      }, true);
      const TIPO = { 'Entró (real)': 'real', 'Salió (real)': 'real', 'Entra firme': 'firme', 'Sale firme': 'firme', 'Entra estimado': 'estimado', 'Sale estimado': 'estimado', 'No se dio': 'no_se_dio', 'Se esperaba y no se dio': 'no_se_dio', 'Histórico': 'real', 'Firme': 'firme', 'Estimado': 'estimado' };
      c.off('click');
      c.on('click', p => {
        const m = META[p.seriesName];
        if (m) return abrir(dias[p.dataIndex], m.tipo, p.seriesName, m.cat ? { cat: m.cat, sub: m.sub, signo: p.value > 0 ? 'in' : p.value < 0 ? 'out' : '' } : { signo: m.signo });
        if (/^Granos/.test(p.seriesName)) return ($('#fb-granos') || document.body).scrollIntoView({ behavior: 'smooth' });
        if (/^Endoso/.test(p.seriesName)) return abrir(dias[p.dataIndex], 'endoso', 'Endosos de cheques y cupones de terceros');
        const t = TIPO[p.seriesName]; if (t) abrir(dias[p.dataIndex], t, p.seriesName);
      });
      G.marco('#fb-g', { medida: 'saldo de bancos y movimientos', unidad: 'M', periodo: `${fecha(H.dias[0])} a ${fecha(D.hasta)} · ${tipo(0)} y proyectado` });
    }

    async function abrir(dia, tipo, serie, filtro) {
      const NOMSUB = {}, NOMCAT = {};
      (DATA ? DATA.categorias : []).forEach(cg => { NOMCAT[cg.id] = cg.nombre; cg.subs.forEach(x => { NOMSUB[x.id] = x.nombre; }); });
      const pasa = x => !filtro || ((!filtro.sub || x.sub === filtro.sub) && (!filtro.cat || x.cat === filtro.cat || (x.sub && (DATA.categorias.find(cg => cg.id === filtro.cat) || { subs: [] }).subs.some(y => y.id === x.sub))));
      let m = $('#fb-modal'); if (m) m.remove();
      m = document.createElement('div'); m.id = 'fb-modal'; m.className = 'fb-modal';
      m.innerHTML = `<div class="fb-panel"><button class="x">Cerrar</button><div class="sobre">${esc(serie)}</div><h2>${fecha(dia)}</h2><div id="fb-det"><p class="cargando">Buscando comprobantes…</p></div></div>`;
      document.body.appendChild(m);
      m.onclick = e => { if (e.target === m || e.target.classList.contains('x')) m.remove(); const b = e.target.closest && e.target.closest('[data-comp]'); if (b) composicion(dia, b.dataset.comp); };
      if (tipo === 'endoso') return abrirEndoso(dia);
      const sg = filtro && filtro.signo != null ? filtro.signo : (/^(Entr)/.test(serie) ? 'in' : /^(Sal)/.test(serie) ? 'out' : '');
      let R; try { R = await pedir(`/api/pentagono/vivo/flujo/detalle?dia=${dia}&tipo=${tipo}&signo=${sg}`); } catch (e) { $('#fb-det').innerHTML = `<div class="aviso">${esc(e.message)}</div>`; return; }
      const el = $('#fb-det');
      if (filtro && tipo !== 'no_se_dio') {
        R.filas = R.filas.map(f => f.grupos ? Object.assign({}, f, { grupos: f.grupos.filter(g => pasa({ sub: g.sub, cat: null })) }) : f)
          .filter(f => f.grupos ? f.grupos.length : pasa(f));
        R.filas.forEach(f => { if (f.grupos) f.usd = f.grupos.reduce((a, g) => a + (g.usd || 0), 0); });
      }
      if (!R.filas.length) { el.innerHTML = `<p class="fb-nota">No hay movimientos de este tipo ese día.</p><p class="fuente">${esc(R.fuente)}</p>`; return; }
      if (tipo === 'real') {
        const subsDia = [...new Set(R.filas.map(f => f.sub))].filter(x => ['cob_trf', 'cob_chq', 'cob_tar', 'cob_gra', 'prov_trf', 'prov_chp', 'prov_gra'].includes(x));
        el.innerHTML = `<div class="fb-ctrl" style="flex-wrap:wrap"><span class="fb-l">Abrir por cliente o proveedor</span>${subsDia.map(x => `<button class="pv-btn sec" data-comp="${x}">${esc(NOMSUB[x] || x)}</button>`).join('')}</div><div id="fb-comp"></div><p style="font-size:12px;color:var(--gris)">${esc(R.fuente)}</p><table class="t"><thead><tr><th>Banco</th><th style="text-align:left">Categoría · qué</th><th>USD</th><th>$</th></tr></thead><tbody>` +
          R.filas.slice().sort((a, b) => (a.cat || '').localeCompare(b.cat || '') || Math.abs(b.usd) - Math.abs(a.usd)).map(f => `<tr><td style="white-space:normal">${esc(f.banco)}</td><td style="text-align:left;white-space:normal"><b>${esc(NOMCAT[f.cat] || '')} › ${esc(NOMSUB[f.sub] || '')}</b><br>${esc(f.familia)}<br><span style="color:var(--gris);font-size:11.5px">${esc(f.comprobante)}</span></td><td class="fb-num">${nf(f.usd)}</td><td class="fb-num">${nf(f.ars)}</td></tr>`).join('') + '</tbody></table>';
      } else if (tipo === 'no_se_dio') {
        el.innerHTML = `<p style="font-size:12px;color:var(--gris)">${esc(R.fuente)}. Positivo: se esperaba más caja de la que hubo.</p><table class="t"><thead><tr><th>Concepto</th><th>Proyectado</th><th>Real</th><th>No se dio</th></tr></thead><tbody>` +
          R.filas.map(f => `<tr><td style="white-space:normal">${esc(f.concepto)}</td><td class="fb-num">${nf(f.proyectado)}</td><td class="fb-num">${nf(f.real)}</td><td class="fb-num"><b>${nf(f.no_se_dio)}</b></td></tr>`).join('') + '</tbody></table>';
      } else {
        const comp = {}; let totC = 0;
        R.filas.forEach(f => (f.grupos || []).forEach(g => { const k = g.nombre || '—'; comp[k] = comp[k] || { usd: 0, conceptos: new Set(), est: false }; comp[k].usd += g.usd || 0; comp[k].conceptos.add(f.concepto); if (f.capa === 'estimado') comp[k].est = true; totC += g.usd || 0; }));
        const lista = Object.entries(comp).sort((a, b) => Math.abs(b[1].usd) - Math.abs(a[1].usd));
        const top = lista.slice(0, 15), resto = lista.slice(15).reduce((a, x) => a + x[1].usd, 0);
        const tablaComp = `<h3 style="font:700 14px var(--sans);margin:8px 0 4px">Composición por cliente o proveedor</h3><table class="t"><thead><tr><th style="text-align:left">Contraparte</th><th>USD</th><th>% del total</th><th style="text-align:left">Concepto</th></tr></thead><tbody>` +
          top.map(([k, x]) => `<tr><td style="text-align:left;white-space:normal">${esc(k)}${x.est ? ' <span style="color:var(--gris);font-size:11px">(estimado)</span>' : ''}</td><td class="fb-num">${nf(x.usd)}</td><td>${totC ? nf(x.usd / totC * 100, 1) : '–'} %</td><td style="text-align:left;white-space:normal;font-size:11.5px">${esc([...x.conceptos].join(' · '))}</td></tr>`).join('') +
          (lista.length > 15 ? `<tr><td style="text-align:left">Resto (${lista.length - 15})</td><td class="fb-num">${nf(resto)}</td><td>${totC ? nf(resto / totC * 100, 1) : '–'} %</td><td></td></tr>` : '') +
          `<tr style="font-weight:700;border-top:2px solid #121212"><td style="text-align:left">Total (cierra con la barra)</td><td class="fb-num">${nf(totC)}</td><td>100 %</td><td></td></tr></tbody></table><h3 style="font:700 14px var(--sans);margin:14px 0 4px">Por concepto, contraparte y comprobante</h3>`;
        el.innerHTML = `<p style="font-size:12px;color:var(--gris)">${esc(R.fuente)}. USD.</p>` + tablaComp + R.filas.slice().sort((a, b) => (a.cat || '').localeCompare(b.cat || '')).map(f => `<div class="fb-l" style="margin-top:12px">${esc(NOMCAT[f.cat] || '')}</div><h3 style="font:700 14px var(--sans);margin:2px 0 4px">${esc(f.concepto)} <span class="fb-num" style="float:right">${nf(f.usd)}</span></h3>` +
          f.grupos.map(g => `<details><summary><span>${esc(g.nombre)} <span style="color:var(--gris);font-size:11.5px">· ${esc(NOMSUB[g.sub] || '')}</span></span><span class="fb-num">${nf(g.usd)}</span></summary>${g.porque ? `<div class="doc">${esc(g.porque)}</div>` : ''}${(g.comprobantes || []).map(dc => `<div class="doc"><b>${esc(dc.nombre)}</b> · <span class="fb-num">${nf(dc.usd)}</span>${dc.porque ? '<br>' + esc(dc.porque) : ''}</div>`).join('')}</details>`).join('')).join('');
      }
    }

    /* composición por cliente o proveedor de una subcategoría real del día (pentagono/flujo_composicion.py): 15 + resto, cierra con el mayor */
    async function composicion(dia, sub, destino) {
      const el = destino || $('#fb-comp'); if (!el) return;
      el.innerHTML = '<p class="cargando">Buscando contrapartes en Clarion…</p>';
      let R; try { R = await pedir(`/api/pentagono/vivo/flujo/composicion?desde=${dia}&hasta=${dia}&sub=${sub}`); } catch (e) { el.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; return; }
      const filas = (R.filas || []), resto = R.resto || {}, ctl = R.control || {};
      el.innerHTML = `<h3 style="font:700 14px var(--sans);margin:10px 0 4px">${esc(R.nombre || sub)}: ${fu(R.total)}</h3>
        <table class="t"><thead><tr><th style="text-align:left">Contraparte</th><th>USD</th><th>%</th><th style="text-align:left">Condición o plan</th><th style="text-align:left">Comprobantes</th></tr></thead><tbody>` +
        filas.map(x => `<tr><td style="text-align:left;white-space:normal">${esc(x.contraparte || '—')}</td><td class="fb-num">${nf(x.usd)}</td><td>${nf((x.pct || 0) * 100, 1)} %</td><td style="text-align:left;white-space:normal;font-size:11.5px">${esc(x.condicion || '')}</td><td style="text-align:left;white-space:normal;font-size:11.5px">${(x.comprobantes || []).slice(0, 4).map(c => `${esc(c.cbte || '')}${c.facturas ? ' → ' + c.facturas.slice(0, 4).map(ff => esc(ff.cbte) + (ff.plan ? ' (' + esc(ff.plan) + ')' : '')).join(', ') : ''}${c.librador ? ' · librador ' + esc(c.librador) : ''}${c.vence ? ' · vence ' + fecha(c.vence) : ''}`).join('<br>')}</td></tr>`).join('') +
        (resto && resto.usd ? `<tr><td style="text-align:left">${esc(resto.contraparte || 'Resto')}${resto.n ? ' (' + resto.n + ')' : ''}</td><td class="fb-num">${nf(resto.usd)}</td><td>${nf((resto.pct || 0) * 100, 1)} %</td><td></td><td></td></tr>` : '') +
        `<tr style="font-weight:700;border-top:2px solid #121212"><td style="text-align:left">Total</td><td class="fb-num">${nf(R.total)}</td><td>100 %</td><td colspan="2" style="text-align:left;font-weight:400;font-size:11.5px">${ctl.cierra ? '✓ cierra con el mayor' : '⚠ no cierra con el mayor'} (${fu(ctl.suma_mayor)})</td></tr></tbody></table>
        <p style="font-size:11.5px;color:var(--gris)">${esc(R.fuente || '')}</p>`;
    }

    /* endosos de un día: cheques con librador y proveedor; neto 0 en el banco */
    async function abrirEndoso(dia) {
      const el = $('#fb-det'), E = ((DATA.endosos_hist || {}).dias || {})[dia];
      if (!E) { el.innerHTML = '<p>No hay endosos ese día.</p>'; return; }
      el.innerHTML = `<p style="font-size:13px">Cheques y cupones de clientes que se entregaron a proveedores: <b>${fu(E.total)}</b> en ${E.n} valores. No pasan por el banco: entran (cobranza del cliente) y salen (pago al proveedor) el mismo día; el neto en el saldo bancario es 0.</p>
        <table class="t"><thead><tr><th>Valor</th><th style="text-align:left">Cliente (librador)</th><th style="text-align:left">Proveedor que lo recibió</th><th>Vence</th><th>USD</th><th>Orden de pago</th></tr></thead><tbody>` +
        E.cheques.map(c => `<tr><td>${esc(c.tipo || '')} ${esc(c.nro || '')}${c.echeq ? ' (e-cheq)' : ''}</td><td style="text-align:left;white-space:normal">${esc(c.cliente || '—')}</td><td style="text-align:left;white-space:normal">${esc(c.proveedor || '—')}</td><td>${fecha(c.vence)}</td><td class="fb-num">${nf(c.usd)}</td><td>${esc(c.comprobante || '')}</td></tr>`).join('') +
        `</tbody></table>${E.n > E.cheques.length ? `<p style="font-size:11.5px;color:var(--gris)">Los ${E.cheques.length} más grandes de ${E.n}.</p>` : ''}<div id="fb-comp-end"></div>`;
      composicion(dia, 'prov_end', $('#fb-comp-end'));
    }

    function posicion(D) {
      const PO = D.posicion || {}, P = D.proyeccion, el = $('#fb-pos');
      if (PO.error) { el.innerHTML = `<div class="aviso">Posición óptima no disponible: ${esc(PO.error)}</div>`; return; }
      const nom = { dolares_en_cuenta: 'dólares en cuenta', dolares_invertidos: 'dólares invertidos (T-bills / ON cortas, 48 h)', pesos_en_cuenta: 'pesos en cuenta', pesos_fci_dinero: 'pesos en FCI de dinero', pesos_plazo_fijo: 'pesos a plazo fijo', dolar_sintetico: 'dólar sintético' };
      const mez = m => Object.entries(m || {}).filter(([, v]) => v > 0.005).map(([k, v]) => `${nf(v * 100, 0)} % ${nom[k] || k}`).join(', ') || '–';
      const L = PO.liquidez_hoy || {}, R = PO.reparto || {};
      el.innerHTML = `<div class="fb-reco"><b>Recomendación del día (${fecha(PO.hoy)}): ${PO.recomendacion === 'moverse' ? 'moverse' : 'quedarse'}.</b> Hoy: ${mez(PO.mezcla_actual)}. Conviene: ${mez(PO.mezcla_optima)}. Mejora esperada ${fu(PO.mejora_esperada_usd)} al ${fecha(PO.hasta)}; en el peor 5 % de los escenarios se pierde ${fu(PO.mejora_peor5_usd)} menos; mover cuesta ${fu(PO.costo_usd)}.</div>
        <p>Regla: los pesos del pico de 15 días de sueldos, cargas, impuestos y gastos se tienen en pesos (FCI de dinero, T+0); el resto, en lo que diga el modelo. El colchón por el error de la proyección (${fm(R.colchon_liquido_por_error_de_proyeccion_usd)}) va en algo líquido.</p>
        <p>Liquidez de hoy según el modelo (incluye caja y FCI, no sólo bancos): pesos ${fm(L.pesos_usd)}, dólares ${fm(L.dolares_usd)}; cheques en cartera ${fm(L.cheques_usd)} aparte. En el gráfico, la banda ámbar es lo que conviene tener en pesos cada día (${fm(P.en_pesos[0])} hoy) y la azul, lo que puede estar en dólares.</p>
        <p class="fuente">Fuente: tesoreria/posicion_optima, generada ${fecha(PO.generado)}. <a href="#/posicion-optima">Ver la posición óptima →</a></p>`;
    }

    function deuda(D) {
      const Q = D.deuda, el = $('#fb-deuda');
      el.innerHTML = `<p>${esc(Q.regla)}</p>
        <p>${Q.pico > 0 ? `Con el escenario <b>${esc(D.escenario.nombre)}</b>, el saldo estimado queda bajo la caja mínima desde el <b>${fecha(Q.primer_dia)}</b> (${Q.dias_bajo_minimo} días; ${Q.dias_descubierto} en descubierto). Para no bajar de ${fm(D.caja_minima)} harían falta hasta <b>${fm(Q.pico)}</b> (${fecha(Q.dia_pico)}), que a ${nf(Q.tasa * 100, 2)} % anual costarían <b>${fu(Q.costo_usd)}</b> hasta el ${fecha(D.hasta)}.` : 'El saldo estimado no baja de la caja mínima: no hace falta deuda.'}</p>
        ${Q.cronograma && Q.cronograma.renovacion ? (() => { const C = Q.cronograma, R = C.renovacion;
          const ej = Object.entries(R.por_ejercicio || {}).map(([k, v]) => `${k} ${nf((v.parte || 0) * 100, 0)} % de ${fm(v.cancelado_usd)}`).join(' · ');
          return `<p><b>Préstamos que vencen hasta el ${fecha(D.hasta)}:</b> ${fm(C.vencimientos_usd)} de capital (cronograma validado de la caja multiescala: la tabla de deuda más ${fm(C.del_mayor_usd)} de préstamos del mayor que la tabla no tiene). La base supone que se renueva el <b>${nf(R.parte * 100, 1)} %</b> de cada préstamo bancario con tasa (tabla única de parámetros de caja; el tasa 0 y los pagarés se pagan), lo que se renovó préstamo por préstamo con cualquier banco a ±${R.ventana_dias} días en los últimos ${R.meses} meses (${R.desde ? fecha(R.desde) + ' a ' + fecha(R.hasta) : 'sin conexión'}: ${fm(R.renovado_usd || 0)} renovados sobre ${fm(R.cancelado_usd || 0)} cancelados${ej ? '; ' + ej : ''}): <b>${fm(C.renovado_base_usd)}</b> entran el día del vencimiento como cobro probable. El resto lo cubre la palanca B del plan.</p>
            <p class="fuente">Fuente: ${esc(R.fuente || '')}. <a href="#/posicion-oficial">Posición oficial →</a></p>`; })() : ''}
        <p>El orden de las palancas, de la más barata a la más cara: <b>1)</b> cobrar a término lo vencido y lo que vence (facturas firmes de la proyección); <b>2)</b> comprar al ritmo de la venta (las compras estimadas son la salida más grande); <b>3)</b> usar el plazo de los proveedores que lo toleran sin perder precio; <b>4)</b> la posición: pesos sólo los del pico de 15 días. Recién después, deuda.</p>
        <p class="fuente"><a href="#/m/teso-planificador">Planificador de caja →</a> · <a href="#/m/teso-proyeccion">Proyección de tesorería →</a></p>`;
    }

    function tabla(D) {
      const H = D.historia, P = D.proyeccion, nH = H.dias.length, filas = [];
      for (let i = Math.max(0, nH - 7); i < nH; i++) filas.push({ d: H.dias[i], t: 'histórico', ent: H.entradas[i], sal: H.salidas[i], s: H.saldo[i], f: H.fantasma[i], ns: H.no_se_dio[i] });
      for (let k = 0; k < Math.min(P.dias.length, 30); k++) filas.push({ d: P.dias[k], t: P.est_in[k] || P.est_out[k] ? 'estimado' : 'firme', ent: P.firme_in[k] + P.est_in[k], sal: P.firme_out[k] + P.est_out[k], firme: P.saldo_firme[k], s: P.saldo_estimado[k], falta: P.deuda_necesaria[k], pes: P.en_pesos[k] });
      $('#fb-tabla').innerHTML = `<table class="t"><thead><tr><th>Día</th><th>Tipo</th><th>Entradas</th><th>Salidas</th><th>Cierre firme</th><th>Cierre</th><th>Se esperaba / no se dio</th><th>Faltaría para la caja mínima</th><th>Tener en pesos</th></tr></thead><tbody>` +
        filas.map(f => `<tr${f.d === D.hoy ? ' style="border-top:2px solid #121212"' : ''}><td>${fecha(f.d)}</td><td style="color:${f.t === 'histórico' ? C.tinta : f.t === 'firme' ? C.azul : C.naranja}">${f.t}</td><td>${fm(f.ent)}</td><td>${fm(f.sal)}</td><td>${f.firme != null ? fm(f.firme) : '–'}</td><td><b>${fm(f.s)}</b></td><td>${f.f != null ? fm(f.f) + ' / ' + fs(f.ns) : '–'}</td><td>${f.falta ? fm(f.falta) : '–'}</td><td>${f.pes != null ? fm(f.pes) : '–'}</td></tr>`).join('') + '</tbody></table>';
    }

    function categorias(D) {
      const H = D.historia, P = D.proyeccion, nH = H.dias.length, nP = P.dias.length;
      const sumH = (v, k) => v ? v.slice(Math.max(0, nH - k)).reduce((a, x) => a + x, 0) : 0;
      const sumP = (v, k) => v ? v.slice(0, Math.min(nP, k)).reduce((a, x) => a + x, 0) : 0;
      const fila = ids => { const z = { r30: 0, f7: 0, e7: 0, f30: 0, e30: 0, fT: 0, eT: 0 };
        ids.forEach(id => { z.r30 += sumH(H.por_sub[id], 30); const q = P.por_sub[id]; if (q) { z.f7 += sumP(q.firme, 7); z.e7 += sumP(q.estimado, 7); z.f30 += sumP(q.firme, 30); z.e30 += sumP(q.estimado, 30); z.fT += sumP(q.firme, nP); z.eT += sumP(q.estimado, nP); } }); return z; };
      const td = v => `<td class="fb-num" style="color:${v < 0 ? C.rojo : 'inherit'}">${Math.abs(v) < 0.5 ? '–' : fs(v)}</td>`;
      const celdas = z => [z.r30, z.f7, z.e7, z.f30, z.e30, z.fT, z.eT].map(td).join('');
      let html = `<table class="t"><thead><tr><th>Categoría</th><th>Real 30 días</th><th>Firme 7 d</th><th>Estimado 7 d</th><th>Firme 30 d</th><th>Estimado 30 d</th><th>Firme a ${dm(D.hasta)}</th><th>Estimado a ${dm(D.hasta)}</th></tr></thead><tbody>`;
      D.categorias.forEach(cg => {
        const ids = cg.subs.map(x => x.id), z = fila(ids);
        if (![z.r30, z.fT, z.eT].some(v => Math.abs(v) > 0.5)) return;
        html += `<tr class="fb-cat" data-c="${cg.id}" style="cursor:pointer;font-weight:700"><td>▸ ${esc(cg.nombre)}</td>${celdas(z)}</tr>`;
        cg.subs.forEach(x => { const zs = fila([x.id]); if (![zs.r30, zs.fT, zs.eT].some(v => Math.abs(v) > 0.5)) return;
          html += `<tr class="fb-sub" data-c="${cg.id}" style="display:none"><td style="padding-left:22px">${esc(x.nombre)}</td>${celdas(zs)}</tr>`; });
      });
      const T = fila(Object.keys(Object.assign({}, H.por_sub, P.por_sub)));
      html += `<tr style="border-top:2px solid #121212;font-weight:700"><td>Total (cambio del saldo)</td>${celdas(T)}</tr></tbody></table>
        <p style="font-size:11.5px;color:var(--gris);margin-top:6px">Real: mayor de bancos por familia de la contrapartida (directo_real3). Firme y estimado: caja por causa, abierta por comprobante (Corteva, e-cheq, cupones); los impuestos se abren con las claves de la caja multiescala de cada día. Los «impuestos sin abrir» son los pagos del mayor que no distinguen el impuesto.</p>`;
      $('#fb-cat-t').innerHTML = html;
      $$('#fb-cat-t .fb-cat').forEach(tr => tr.onclick = () => { const ab = tr.dataset.ab !== '1'; tr.dataset.ab = ab ? '1' : '0'; tr.cells[0].textContent = (ab ? '▾ ' : '▸ ') + tr.cells[0].textContent.slice(2);
        $$(`#fb-cat-t .fb-sub[data-c="${tr.dataset.c}"]`).forEach(x => x.style.display = ab ? '' : 'none'); });
    }

    function granos(D) {
      const G = window.G, GR = D.granos || {}, el = $('#fb-granos');
      if (GR.error) { el.innerHTML = `<div class="graf"><h3>Granos: posición y liquidaciones</h3><div class="aviso">No se pudo leer la posición de granos: ${esc(GR.error)}</div></div>`; return; }
      const pos = GR.posicion || [], cal = GR.calendario || [];
      const tot = k => pos.reduce((a, x) => a + (x[k] || 0), 0);
      const t0 = v => v == null || !isFinite(v) ? '–' : nf(v, 0) + ' t';
      const liqT = (GR.liquidaciones_dia || []).reduce((a, x) => a + x, 0);
      el.innerHTML = `<div class="graf"><h3>Granos: posición y liquidaciones esperadas</h3>
        <p class="sub">Información aparte: <b>no suma a la caja de hoy ni al saldo bancario</b>. ${esc((GR.nota || '').replace(/^Informativo: no suma a la caja de hoy ni al saldo bancario\. /, ''))}</p>
        <div class="kpis k4">${kpi('Pendiente de entregar a exportadores', t0(tot('pendiente_entrega_t')), 'valor a pizarra ' + fm(tot('pendiente_entrega_usd')))}
          ${kpi('Liquidaciones esperadas hasta ' + dm(D.hasta), fm(liqT), `contratos abiertos al vencer la entrega · ${fm(GR.vencidas_sin_entregar_usd)} vencidos sin entregar (${t0(GR.vencidas_sin_entregar_t)})`)}
          ${kpi('Recibido de clientes sin fijar', t0(tot('recibido_sin_fijar_t')), 'recibido − comprado con precio (campañas abiertas)')}
          ${kpi('Canje esperado de clientes', fm(GR.canje_total_usd), 'deuda que se pagará con granos, por conducta de 24 meses')}</div>
        <div class="tabla-env" style="margin-top:10px"><table class="t"><thead><tr><th>Cereal</th><th>Campaña</th><th>Recibido de clientes</th><th>Comprado con precio</th><th>Recibido sin fijar</th><th>Vendido</th><th>Vendido sin fijar</th><th>Pendiente de entrega</th><th>Posición con precio</th><th>Pizarra USD/t</th><th>Pendiente a pizarra</th><th>Posición a pizarra</th></tr></thead><tbody>` +
        pos.map(x => `<tr><td>${esc(x.cereal)}</td><td>${esc(x.cosecha)}</td><td>${t0(x.recibido_t)}</td><td>${t0(x.comprado_precio_t)}</td><td>${t0(x.recibido_sin_fijar_t)}</td><td>${t0(x.vendido_t)}</td><td>${t0(x.vendido_sin_fijar_t)}</td><td>${t0(x.pendiente_entrega_t)}</td><td style="color:${x.posicion_precio_t < 0 ? C.rojo : 'inherit'}">${t0(x.posicion_precio_t)}</td><td>${x.pizarra_usd == null ? 'sin pizarra' : nf(x.pizarra_usd, 2)}</td><td>${fu(x.pendiente_entrega_usd)}</td><td>${fu(x.posicion_precio_usd)}</td></tr>`).join('') +
        `</tbody></table></div>
        <p style="font-size:11.5px;color:var(--gris)">Posición con precio = comprado con precio − vendido con precio (negativa: DESAB vendió con precio más de lo que compró con precio; lo que falta se compra al productor al precio del día). Pizarra de Rosario: ${(GR.pizarra || []).map(z => `${esc(z.grano)} ${nf(z.usd, 2)} (${fecha(z.fecha)}${z.estimado ? ', estimada' : ''})`).join(' · ')}.</p>
        <div class="lienzo" id="fb-g-gra" style="height:300px;margin-top:10px"></div>
        <div class="tabla-env" style="margin-top:10px"><table class="t"><thead><tr><th>Mes</th><th>Entregas pendientes</th><th>Liquidación esperada</th><th>Fijaciones pendientes</th><th>Canje esperado</th><th>Canje en USD</th></tr></thead><tbody>` +
        cal.map(m => `<tr><td>${m.mes.slice(5, 7)}/${m.mes.slice(0, 4)}</td><td>${t0(m.entregas_t)}</td><td>${fu(m.entregas_usd)}</td><td>${t0(m.fijaciones_t)}</td><td>${t0(m.canje_t)}</td><td>${fu(m.canje_usd)}</td></tr>`).join('') + `</tbody></table></div>
        <details style="margin-top:10px"><summary class="fb-l" style="cursor:pointer">Contratos abiertos con entrega o fijación pendiente (${(GR.contratos || []).length})</summary><div class="tabla-env"><table class="t"><thead><tr><th>Contrato</th><th>Cereal</th><th>Campaña</th><th>Tipo</th><th style="text-align:left">Exportador</th><th>Entrega hasta</th><th>Fijación hasta</th><th>Pendiente</th><th>Sin fijar</th><th>Precio USD/t</th><th>Valor</th></tr></thead><tbody>` +
        (GR.contratos || []).map(x => `<tr><td>${esc(x.nro)}</td><td>${esc(x.cereal)}</td><td>${esc(x.cosecha)}</td><td>${esc(x.tipo)}</td><td style="text-align:left;white-space:normal">${esc(x.exportador)}</td><td>${fecha(x.entrega_hasta)}</td><td>${fecha(x.fijacion_hasta)}</td><td>${t0(x.t_pendientes)}</td><td>${t0(x.t_sin_fijar)}</td><td>${x.precio_usd ? nf(x.precio_usd, 2) : (x.precio_fuente === 'pizarra' ? 'a pizarra' : 'sin precio')}</td><td>${fu(x.usd)}</td></tr>`).join('') + `</tbody></table></div></details>
        <details style="margin-top:6px"><summary class="fb-l" style="cursor:pointer">Clientes que más van a pagar con granos</summary><div class="tabla-env"><table class="t"><thead><tr><th style="text-align:left">Cliente</th><th>Plaza</th><th>Cereal</th><th>Deuda</th><th>Parte en granos</th><th>Canje esperado</th><th>Toneladas</th></tr></thead><tbody>` +
        (GR.clientes_canje || []).map(x => `<tr><td style="text-align:left;white-space:normal">${esc(x.cliente)}</td><td>${esc(x.plaza)}</td><td>${esc(x.cereal)}</td><td>${fu(x.deuda_usd)}</td><td>${nf((x.parte_granos || 0) * 100, 0)} %</td><td>${fu(x.canje_usd)}</td><td>${t0(x.t)}</td></tr>`).join('') + `</tbody></table></div></details>
        <div class="fuente">Fuente: ${esc(GR.fuente || '')}${GR.aviso ? ' · ' + esc(GR.aviso) : ''}.</div></div>`;
      if (cal.length) {
        G.barras('#fb-g-gra', { cats: cal.map(m => m.mes.slice(5, 7) + '/' + m.mes.slice(2, 4)), series: [
          { n: 'Liquidación de exportadores (contratos)', d: cal.map(m => M(m.entregas_usd)), color: '#6F4E9C' },
          { n: 'Canje esperado de clientes', d: cal.map(m => M(m.canje_usd)), color: '#B9A6D6' }] }, { unidad: 'M', etiquetas: false });
        G.marco('#fb-g-gra', { medida: 'granos por mes (informativo, no suma a la caja)', unidad: 'M', periodo: 'contratos abiertos y canje esperado',
          items: [{ n: 'Liquidación de exportadores', c: '#6F4E9C' }, { n: 'Canje esperado de clientes', c: '#B9A6D6' }] });
      }
    }

    function conciliacion(D) {
      const CO = D.conciliacion || {}, mc = CO.mayor_cierre_ayer || {};
      const cs = (CO.cuentas || []).filter(x => Math.abs(x.foto_hoy_usd || 0) >= 1 || Math.abs(x.mayor_cierre_ayer_usd || 0) >= 1);
      $('#fb-conc').innerHTML = `<table class="t"><thead><tr><th>Cuenta</th><th>Moneda</th><th>Mayor al cierre de ayer</th><th>En pesos</th><th>Foto de hoy (arranque)</th><th>Diferencia</th></tr></thead><tbody>` +
        cs.map(x => `<tr><td style="white-space:normal">${esc(x.nombre)} <span style="color:var(--gris);font-size:11px">${esc(x.cuenta)}</span></td><td>${x.moneda}</td><td>${fu(x.mayor_cierre_ayer_usd)}</td><td>${x.mayor_cierre_ayer_ars != null ? '$ ' + nf(x.mayor_cierre_ayer_ars) : '–'}</td><td>${fu(x.foto_hoy_usd)}</td><td style="color:${Math.abs(x.diferencia_usd || 0) > 1000 ? C.rojo : 'inherit'}">${x.diferencia_usd == null ? '–' : fu(x.diferencia_usd)}</td></tr>`).join('') +
        `<tr><td><b>Total bancos</b></td><td></td><td><b>${fu(mc.total_usd)}</b></td><td>$ ${nf(mc.pesos_ars)}</td><td><b>${fu(CO.total_bancos)}</b></td><td><b>${fu(CO.diferencia_arranque)}</b></td></tr></tbody></table>
        <p class="pv-nota" style="font-size:12px;color:var(--gris)">La diferencia es lo que se movió hoy hasta la foto y el cambio del día (pesos al BNA de ayer ${nf(mc.tc, 1)} contra ${nf(CO.tc, 1)} de la foto). Fuera de bancos, la foto tiene caja ${fu(CO.caja)} e inversiones ${fu(CO.inversiones)}; la caja multiescala (disponible completo) cerró el ${fecha((CO.multiescala || {}).dia)} en ${fu((CO.multiescala || {}).saldo)}.</p>`;
    }

    cargar();
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['vivo-flujo', 'Flujo de bancos día por día', (app, ctx) => vista(app, ctx)]);
  window.FLUJO_EMBED = (el, ctx) => { if (el) vista(el, ctx, { embed: true }).catch(e => { el.innerHTML = `<div class="aviso">${esc(e.message || e)}</div>`; }); };
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Caja', [['vivo-flujo', 'Flujo de bancos día por día']]]);
})();
