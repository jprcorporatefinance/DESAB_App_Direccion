/* Tablero de la Dirección · Motor de proyección integrada (Fase 8, 30/11/2026).
   Cuatro pantallas que comparten un mismo escenario (la lista de cambios sobre la base de los modelos):
     #/motor-venta       presupuesto: venta por rubro, plaza, familia o cliente × tiempo, editable, con el panel de indicadores en vivo
     #/motor-caja        caja: flujo por concepto (método directo) y saldo por banco, del día al ejercicio
     #/motor-estados     estado de resultados y situación patrimonial (rubro → subrubro → cuenta → asientos), editables
     #/motor-escenarios  palancas con su rango histórico, trazado de impacto, tornado, mapa de valor, precio-cantidad-mezcla y escenarios grabados
   Celdas: real en tinta, proyectado en azul con fondo, editado por el usuario en verde. Clic = drill-down; doble clic = editar.
   Datos: /api/pentagono/motor/<método> (pentagono/motor_proy.py → motor_proyeccion/servicio.py). Gráficos con G.* (graf.js). */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const M2 = v => v == null || !isFinite(v) ? '–' : nf(v / 1e6, 2);
  const fm = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + (Math.abs(v) < 5e4 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, 2) + ' M');
  const fs = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '±') + (Math.abs(v) < 5e4 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, 2) + ' M');
  const fp = (v, d = 1) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %';
  const fpp = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '±') + nf(Math.abs(v) * 100, 2) + ' pp';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  const DIA = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'];
  const rotulo = p => {
    if (/^\d{4}-\d{2}-\d{2}$/.test(p)) { const d = new Date(p + 'T12:00'); return DIA[d.getDay()] + ' ' + p.slice(8, 10) + '/' + p.slice(5, 7); }
    if (/^\d{4}-\d{2}$/.test(p)) return MES[+p.slice(5, 7) - 1] + ' ' + p.slice(2, 4);
    if (/^\d{4}-T\d$/.test(p)) return p.slice(6) + 'T ' + p.slice(2, 4);
    return p;
  };
  const AZUL = '#1F4E79', VERDE = '#1F7A5A', GRIS = '#8C8C8C';
  const API = '/api/pentagono/motor/';

  /* ------------------------------------------------------------ estado compartido: el escenario en curso */
  const MO = window.MOTOR = window.MOTOR || { cambios: [], est: null, prop: null, oyentes: new Set(), reparto: 'proyectado' };
  try { MO.cambios = JSON.parse(localStorage.getItem('motor_cambios') || '[]'); } catch (e) { MO.cambios = []; }
  const guardarLocal = () => { try { localStorage.setItem('motor_cambios', JSON.stringify(MO.cambios)); } catch (e) { } };
  let ctxG = null;
  const pedir = (met, params, post) => ctxG.api(API + met + (post ? '' : '?' + new URLSearchParams(Object.fromEntries(Object.entries(params || {}).map(([k, v]) => [k, typeof v === 'object' ? JSON.stringify(v) : v])))),
    post ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(params || {}) } : undefined);
  async function estado() { if (!MO.est) MO.est = await pedir('estado', {}); return MO.est; }
  async function recalcular() {
    MO.prop = await pedir('propagar', { cambios: MO.cambios }, true);
    MO.oyentes.forEach(f => { try { f(); } catch (e) { console.error(e); } });
    return MO.prop;
  }
  function fijar(cambios) { MO.cambios = cambios; guardarLocal(); return recalcular(); }
  const sumar = c => fijar(MO.cambios.concat([c]));

  const NOMBRE_IMP = { dias_cobro: 'Días de cobro', dias_inventario: 'Días de inventario', dias_proveedores: 'Días de proveedores', margen_bruto: 'Margen bruto',
    estructura: 'Gastos de estructura', capex: 'Inversión en bienes de uso', kd: 'Tasa de la deuda bancaria', caja_minima: 'Caja mínima' };
  const perTxt = p => !p || p === 'todo' ? 'todo el horizonte' : /^EJ/.test(p) ? p : /-T/.test(p) ? rotulo(p) : rotulo(p);
  function describir(c) {
    if (c.tipo === 'venta') {
      const n = c.nodo === 'Total' ? 'Venta total' : c.nodo.replace('Rubro: ', '').replace('Plaza: ', '');
      const v = c.modo === 'pct' ? (c.valor >= 0 ? '+' : '−') + nf(Math.abs(c.valor) * 100, 1) + ' %' : c.modo === 'delta' ? fs(c.valor) : '= ' + fm(c.valor);
      return `${n} · ${perTxt(c.periodo)}: ${v}${c.modo !== 'pct' || c.reparto !== 'proyectado' ? ' (reparto ' + ({ proyectado: 'según la proyección', igual: 'en partes iguales', historia: 'según el año anterior' }[c.reparto] || c.reparto) + ')' : ''}`;
    }
    const n = NOMBRE_IMP[c.impulsor] || c.impulsor;
    const v = /^dias/.test(c.impulsor) ? (c.valor >= 0 ? '+' : '−') + nf(Math.abs(c.valor), 0) + ' días' : c.impulsor === 'margen_bruto' ? (c.valor >= 0 ? '+' : '−') + nf(Math.abs(c.valor), 2) + ' pp'
      : c.impulsor === 'kd' ? fp(c.valor, 2) : c.impulsor === 'caja_minima' ? fm(c.valor) : (c.valor >= 0 ? '+' : '−') + nf(Math.abs(c.valor) * 100, 1) + ' %';
    return `${n} · ${perTxt(c.periodo)}: ${v}`;
  }

  /* ------------------------------------------------------------ estilos propios (sobre los tokens del Tablero) */
  function estilos() {
    if ($('#mp-estilos')) return;
    const s = document.createElement('style'); s.id = 'mp-estilos';
    s.textContent = `
.mp-ctrl{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;font-size:12.5px;margin:10px 0}
.mp-l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600;margin-right:6px}
.mp-btn{font:600 12px var(--sans);padding:5px 12px;border:1px solid var(--tinta);background:var(--tinta);color:#fff;cursor:pointer}
.mp-btn.sec{background:#fff;color:var(--tinta)} .mp-btn:disabled{opacity:.4;cursor:default}
.mp-barra{border-top:1px solid var(--tinta);border-bottom:1px solid var(--regla);padding:10px 0;margin:8px 0 14px;font-size:13px}
.mp-barra .fila{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}
.mp-chip{display:inline-flex;align-items:center;gap:6px;border:1px solid ${VERDE};color:${VERDE};padding:2px 4px 2px 9px;font-size:12px;background:#F2F8F4}
.mp-chip button{border:0;background:none;color:${VERDE};cursor:pointer;font-size:14px;line-height:1;padding:0 3px}
.mp-avisos{margin:8px 0 0;padding:0;list-style:none;font-size:12px;color:#8A5A00}
.mp-avisos li:before{content:'▲ ';font-size:9px}
.mp-traz{border-left:3px solid var(--roja);padding:4px 0 4px 14px;margin:10px 0;font-size:13.5px;line-height:1.6;color:var(--tinta2);max-width:1080px}
.mp-traz b{color:var(--tinta)}
.mp-ley{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:11.5px;color:var(--gris);margin:6px 0}
.mp-ley i{display:inline-block;width:22px;height:12px;vertical-align:-2px;margin-right:5px;border:1px solid var(--regla)}
table.mp-g td.c{cursor:pointer;min-width:74px}
table.mp-g td.c:hover{outline:1px solid var(--tinta);outline-offset:-1px}
table.mp-g td.c.p{background:#F2F6FA;color:${AZUL}}
table.mp-g td.c.x{background:linear-gradient(90deg,#fff 50%,#F2F6FA 50%);color:${AZUL}}
table.mp-g td.c.e{background:#E8F4EC;color:${VERDE};font-weight:700;box-shadow:inset 0 -2px 0 ${VERDE}}
table.mp-g td.c.ed{cursor:cell}
table.mp-g th.p{color:${AZUL};border-top:3px solid ${AZUL}} table.mp-g th.x{border-top:3px dashed ${AZUL}} table.mp-g th.r{border-top:3px solid var(--tinta)}
table.mp-g tr.n0 td{font-weight:700;border-top:1px solid var(--tinta)} table.mp-g tr.sub td{font-weight:700}
table.mp-g tr.n1 td:first-child{padding-left:16px} table.mp-g tr.n2 td:first-child{padding-left:32px;color:var(--tinta2)}
table.mp-g tr.ctrl td{color:var(--gris);font-style:italic;font-weight:400}
table.mp-g td:first-child{min-width:250px;max-width:330px;white-space:normal}
table.mp-g .tg{display:inline-block;width:14px;cursor:pointer;color:var(--gris);font-size:10px}
table.mp-g td.c input{width:86px;font:600 12.5px var(--sans);text-align:right;border:1px solid ${VERDE};padding:2px 4px}
.mp-kpis{display:grid;grid-template-columns:repeat(8,1fr);border-top:2px solid var(--tinta);border-bottom:1px solid var(--regla);margin:6px 0 4px}
.mp-kpis>div{padding:9px 10px 8px;border-right:1px solid var(--grilla)} .mp-kpis>div:last-child{border-right:0}
.mp-kpis .kl{font-size:10.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--gris);font-weight:600}
.mp-kpis .kv{font:400 24px var(--serif);line-height:1.2;margin:2px 0} .mp-kpis .kd{font-size:11.5px;color:var(--gris)}
.mp-kpis .kd b.s{color:${VERDE}} .mp-kpis .kd b.b{color:var(--baja)}
@media (max-width:980px){.mp-kpis{grid-template-columns:repeat(2,1fr)}}
.mp-pal{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:4px 30px;margin:6px 0}
.mp-pal .pz{border-top:1px solid var(--grilla);padding:8px 0}
.mp-pal .pz .t{display:flex;justify-content:space-between;font-size:13px;font-weight:600}
.mp-pal .pz .t b{font:600 13px var(--sans);color:${VERDE}}
.mp-pal input[type=range]{width:100%;accent-color:${AZUL}}
.mp-pal .r{display:flex;justify-content:space-between;font-size:11px;color:var(--gris)}
.mp-pal .fuera{color:var(--baja)}`;
    document.head.appendChild(s);
  }

  /* ------------------------------------------------------------ barra del escenario y panel de indicadores en vivo */
  const KPIS = [
    ['eva', 'EVA EJ27', v => fm(v), (a, b) => fs(a - b)], ['roic', 'ROIC abierto', v => fp(v), (a, b) => fpp(a - b)], ['wacc', 'WACC', v => fp(v, 2), (a, b) => fpp(a - b)],
    ['margen', 'Margen NOPAT', v => fp(v, 2), (a, b) => fpp(a - b)], ['rotacion', 'Rotación', v => nf(v, 2) + ' x', (a, b) => (a - b >= 0 ? '+' : '−') + nf(Math.abs(a - b), 2)],
    ['ccc', 'Ciclo de caja', v => nf(v, 0) + ' días', (a, b) => (a - b >= 0 ? '+' : '−') + nf(Math.abs(a - b), 0) + ' días'],
    ['ventas', 'Ventas EJ27', v => fm(v), (a, b) => fs(a - b)], ['z2', 'Z″ de Altman', v => nf(v, 2), (a, b) => (a - b >= 0 ? '+' : '−') + nf(Math.abs(a - b), 2)]];
  function panelVivo(el) {
    const P = MO.prop, E = MO.est;
    if (!P) { el.innerHTML = '<p class="cargando">Propagando…</p>'; return; }
    const I = P.indicadores, B = P.indicadores_base;
    const mejor = (k, d) => (k === 'ccc' ? -d : k === 'wacc' ? -d : d);
    el.innerHTML = `<div class="mp-kpis">${KPIS.map(([k, t, f, df]) => {
      const d = (I[k] ?? 0) - (B[k] ?? 0), hay = MO.cambios.length && Math.abs(d) > 1e-9;
      return `<div title="${esc((E.formulas || {})[k] || '')}"><div class="kl">${t}</div><div class="kv">${f(I[k])}</div><div class="kd">${hay ? `<b class="${mejor(k, d) >= 0 ? 's' : 'b'}">${df(I[k], B[k])}</b> contra la base` : 'base ' + f(B[k])}</div></div>`;
    }).join('')}</div>
    <div class="nota" style="max-width:none">EJ27 = julio de 2026 a junio de 2027: real de julio a ${rotulo(E.hasta)}, proyectado después. ROIC y EVA con la medición oficial (capital bruto, WACC efectivo de la tabla única). Pasá el mouse por cada indicador para ver su fórmula. Recalculado en ${nf(P.segundos, 1)} s.</div>
    ${MO.cambios.length ? `<div class="mp-traz"><b>Trazado del impacto.</b> ${esc(P.trazado.texto)}</div>` : ''}`;
  }
  function barra(el, alCambiar) {
    const pinta = () => {
      const P = MO.prop || {};
      el.innerHTML = `<div class="mp-barra"><div class="fila"><span class="mp-l">Escenario</span>
        ${MO.cambios.length ? MO.cambios.map((c, i) => `<span class="mp-chip">${esc(describir(c))}<button data-i="${i}" title="Quitar este cambio">×</button></span>`).join('') : '<span style="color:var(--gris)">La base de los modelos, sin cambios. Editá una celda proyectada (doble clic) o mové una palanca.</span>'}
        <span style="flex:1"></span>
        <select id="mp-cargar" title="Abrir un escenario grabado"><option value="">Abrir un escenario grabado…</option>${(MO.est.escenarios || []).map(e => `<option value="${e.id}">${esc(e.nombre)} · ${esc(e.autor || '')} · ${esc((e.creado || '').slice(0, 10))}</option>`).join('')}</select>
        <button class="mp-btn sec" id="mp-base" ${MO.cambios.length ? '' : 'disabled'}>Volver a la base</button>
        <button class="mp-btn" id="mp-grabar" ${MO.cambios.length ? '' : 'disabled'}>Guardar escenario</button></div>
        ${(P.avisos || []).length ? `<ul class="mp-avisos">${P.avisos.map(a => `<li>${esc(a)} (fuera del rango histórico: se calcula igual)</li>`).join('')}</ul>` : ''}</div>`;
      $$('.mp-chip button', el).forEach(b => b.onclick = async () => { const c = MO.cambios.slice(); c.splice(+b.dataset.i, 1); await fijar(c); alCambiar && alCambiar(); });
      $('#mp-base', el).onclick = async () => { await fijar([]); alCambiar && alCambiar(); };
      $('#mp-cargar', el).onchange = async e => { const x = (MO.est.escenarios || []).find(z => String(z.id) === e.target.value); if (x) { await fijar(x.cambios); alCambiar && alCambiar(); } };
      $('#mp-grabar', el).onclick = async () => {
        const nombre = prompt('Nombre del escenario (queda grabado con tu usuario, la fecha y la base de datos vigente):');
        if (!nombre) return;
        const nota = prompt('Nota (opcional):') || '';
        const r = await pedir('guardar', { nombre, nota, cambios: MO.cambios }, true);
        MO.est.escenarios = r.escenarios; pinta();
      };
    };
    pinta();
    return pinta;
  }

  /* ------------------------------------------------------------ grilla jerárquica × tiempo */
  function grilla(el, D, op) {
    const abiertos = op.abiertos;
    const hijos = {}; D.filas.forEach(f => { if (f.padre) (hijos[f.padre] = hijos[f.padre] || []).push(f.id); });
    const visible = f => { let p = f.padre; while (p) { if (!abiertos.has(p)) return false; p = (D.filas.find(x => x.id === p) || {}).padre; } return true; };
    const cls = (c, f, j) => c.tipo === 'real' || f.solo_real ? 'r' : (f.edit || [])[j] ? 'e' : c.tipo === 'mixto' ? 'x' : 'p';
    const div = op.div || 1e6, dec = op.dec != null ? op.dec : 2;
    const fmtC = v => v == null ? '' : nf(v / div, dec);
    el.innerHTML = `<div class="mp-ley"><span><i style="background:#fff"></i>Real (Clarion)</span><span><i style="background:#F2F6FA"></i>Proyectado (modelos)</span><span><i style="background:#E8F4EC;border-color:${VERDE}"></i>Editado en el escenario</span>${op.ley || ''}<span>${op.unidadTxt || 'Millones de USD'} · clic: drill-down${op.editable ? ' · doble clic en una celda proyectada: editar' : ''}</span></div>
      <div class="tabla-env" style="max-height:${op.alto || 640}px"><table class="t mp-g"><thead><tr><th>${esc(op.titulo || 'Concepto')}</th>${D.columnas.map(c => `<th class="${c.tipo === 'real' ? 'r' : c.tipo === 'mixto' ? 'x' : 'p'}" title="${c.tipo === 'real' ? 'Real' : c.tipo === 'mixto' ? 'Real y proyectado' : 'Proyectado'}">${rotulo(c.p)}</th>`).join('')}</tr></thead><tbody>${
      D.filas.filter(visible).map(f => {
        const tieneH = (hijos[f.id] || []).length, ab = abiertos.has(f.id);
        return `<tr class="n${f.nivel || 0} ${f.subtotal ? 'sub' : ''} ${f.control ? 'ctrl' : ''}" data-id="${esc(f.id)}"><td>${tieneH ? `<span class="tg" data-t="${esc(f.id)}">${ab ? '▾' : '▸'}</span>` : '<span class="tg"></span>'}${esc(f.nombre)}</td>${
          f.v.map((v, j) => { const c = D.columnas[j], k = cls(c, f, j), ed = op.editable && op.editable(f, c, j);
            return `<td class="c ${k} ${ed ? 'ed' : ''}" data-j="${j}" title="${esc(op.tip ? op.tip(f, c, j) : '')}">${fmtC(v)}</td>`; }).join('')}</tr>`;
      }).join('')}</tbody></table></div>`;
    $$('.tg[data-t]', el).forEach(t => t.onclick = e => { e.stopPropagation(); const id = t.dataset.t; abiertos.has(id) ? abiertos.delete(id) : abiertos.add(id); grilla(el, D, op); });
    $$('td.c', el).forEach(td => {
      const f = D.filas.find(x => x.id === td.parentNode.dataset.id), j = +td.dataset.j, c = D.columnas[j];
      td.onclick = () => op.drill && op.drill(f, c, j);
      if (op.editable && op.editable(f, c, j)) td.ondblclick = e => {
        e.stopPropagation();
        const v0 = f.v[j];
        td.innerHTML = `<input type="text" value="${nf(v0 / div, dec)}">`;
        const inp = $('input', td); inp.focus(); inp.select();
        const fin = async ok => {
          if (!ok) { grilla(el, D, op); return; }
          const x = parseFloat(inp.value.replace(/\./g, '').replace(',', '.'));
          if (!isFinite(x)) { grilla(el, D, op); return; }
          td.innerHTML = '…';
          try { await op.alEditar(f, c, j, x * div); } catch (er) { alert(er.message); grilla(el, D, op); }
        };
        inp.onkeydown = ev => { if (ev.key === 'Enter') fin(true); if (ev.key === 'Escape') fin(false); };
        inp.onclick = ev => ev.stopPropagation();
        inp.onblur = () => fin(false);
      };
    });
  }

  /* línea con banda p10–p90 (ECharts directo, con el marco editorial del Tablero) */
  function lineaBanda(sel, x, series, banda, o = {}) {
    const G = window.G, c = G.montar(sel); if (!c) return;
    const lo = banda ? banda.lo : null, hi = banda ? banda.hi : null;
    const ser = [];
    if (banda) {
      ser.push({ type: 'line', name: '_lo', data: lo, stack: 'b', symbol: 'none', lineStyle: { opacity: 0 }, silent: true, z: 1 });
      ser.push({ type: 'line', name: banda.n, data: hi.map((v, i) => v == null || lo[i] == null ? null : v - lo[i]), stack: 'b', symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: AZUL, opacity: .12 }, silent: true, z: 1 });
    }
    series.forEach(s => ser.push({ type: 'line', name: s.n, data: s.d, symbol: 'circle', symbolSize: 4, showSymbol: false, lineStyle: { width: s.ancho || 2.2, color: s.color, type: s.punteada ? 'dashed' : 'solid' }, itemStyle: { color: s.color }, z: 3 }));
    if (o.marca) ser.push({ type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: GRIS, type: 'dotted' }, label: { color: GRIS, fontSize: 10, formatter: o.marcaTxt || '' }, data: [{ xAxis: o.marca }] } });
    if (o.cero) ser.push({ type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: '#121212', width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } });
    const f = o.f || (v => v == null ? '–' : G.F.m(v / 1e6));   // los datos vienen en USD; el eje y el globo, en millones
    c.setOption({
      animationDuration: 300, grid: { left: 8, right: 62, top: 22, bottom: 26, containLabel: true },
      xAxis: { type: 'category', data: x.map(rotulo), boundaryGap: false, axisLine: { lineStyle: { color: '#121212' } }, axisTick: { show: false }, axisLabel: { color: '#3D3D3D', fontSize: 11, hideOverlap: true } },
      yAxis: { type: 'value', position: 'right', axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: '#E6E3DD' } }, axisLabel: { color: '#666', fontSize: 11, formatter: f }, splitNumber: 4, scale: !!o.escala },
      tooltip: { trigger: 'axis', confine: true, backgroundColor: '#fff', borderColor: '#121212', borderWidth: 1, textStyle: { color: '#121212', fontSize: 12 }, extraCssText: 'max-width:360px;white-space:normal;border-radius:0',
        formatter: ps => { const i = ps[0].dataIndex; return o.tip ? o.tip(i) : G.tTip(rotulo(x[i]), series.map(s => [s.n, f(s.d[i])]).concat(banda && lo[i] != null ? [[banda.n, f(lo[i]) + ' a ' + f(hi[i])]] : [])); } },
      series: ser
    });
    if (o.alClic) c.getZr().on('click', ev => { const p = c.convertFromPixel({ seriesIndex: ser.length - 1 }, [ev.offsetX, ev.offsetY]); if (p) { const i = Math.round(p[0]); if (i >= 0 && i < x.length) o.alClic(i); } });
    G.marco(sel, { items: series.map(s => ({ n: s.n, c: s.color, k: s.punteada ? 'lin dash' : 'lin' })).concat(banda ? [{ n: banda.n, c: 'rgba(31,78,121,.25)', k: 'area' }] : []), medida: o.medida, unidad: o.unidad || 'M', periodo: o.periodo });
    return c;
  }

  /* ------------------------------------------------------------ drill-down común */
  function rangoMeses(c) { const ms = c.meses || [c.p]; return [ms[0], ms[ms.length - 1]]; }
  const mesesReales = (c, hasta) => (c.meses || [c.p]).filter(m => m <= hasta);

  function drillVenta(f, c, j, D) {
    const { D: DR, F } = ctxG;
    const E = MO.est;
    DR.abrir(`${f.nombre} · ${rotulo(c.p)}`, async el => {
      const reales = mesesReales(c, E.hasta);
      const hijos = D.filas.filter(x => x.padre === f.id);
      const comp = hijos.length ? `<h3 style="font:700 14px var(--sans);margin:14px 0 4px">Composición</h3><div class="tabla-env" style="max-height:300px"><table class="t"><thead><tr><th>${D.dim === 'plaza' ? 'Rubro' : D.dim === 'rubro' ? 'Plaza' : 'Detalle'}</th><th>USD</th><th>% del total</th><th>Base</th></tr></thead><tbody>${hijos.slice().sort((a, b) => Math.abs(b.v[j]) - Math.abs(a.v[j])).map(h => `<tr><td>${esc(h.nombre)}</td><td>${fm(h.v[j])}</td><td>${f.v[j] ? fp(h.v[j] / f.v[j]) : '–'}</td><td>${fm(h.base[j])}</td></tr>`).join('')}</tbody></table></div>` : '';
      const banda = f.banda && f.banda[j] ? `<p>Banda del pronóstico: p10 ${fm(f.banda[j][0])}, p90 ${fm(f.banda[j][1])} (Fase 4: 8 de cada 10 meses caen dentro).</p>` : '';
      const toca = MO.cambios.filter(x => x.tipo === 'venta' && (x.nodo === 'Total' || x.nodo === f.nodo || (f.nodo && f.nodo.includes(' | ') && (x.nodo === 'Rubro: ' + f.nodo.split(' | ')[1] || x.nodo === 'Plaza: ' + f.nodo.split(' | ')[0]))));
      el.innerHTML = `<p class="lead" style="font-size:15px">${c.tipo === 'real' ? 'Real' : c.tipo === 'mixto' ? 'Real y proyectado' : 'Proyectado'}: <b>${fm(f.v[j])}</b>${c.tipo !== 'real' ? ` · base ${fm(f.base[j])}${f.edit[j] ? ' · <span style="color:' + VERDE + '">editado ' + fs(f.v[j] - f.base[j]) + '</span>' : ''}` : ''}</p>
        ${c.tipo !== 'real' ? `<p class="nota">Proyección de la Fase 4: modelo global LightGBM sobre las 44 celdas plaza × rubro, reconciliado con MinT para que cada total sea la suma de sus partes. ${toca.length ? 'Cambios del escenario que la mueven: ' + toca.map(x => esc(describir(x))).join(' · ') + '.' : ''}</p>${banda}` : ''}
        ${comp}${reales.length ? `<h3 style="font:700 14px var(--sans);margin:16px 0 4px">Operaciones reales de ${reales.length > 1 ? rotulo(reales[0]) + ' a ' + rotulo(reales[reales.length - 1]) : rotulo(reales[0])}</h3><div id="mp-ops"><p class="cargando">Leyendo facturas y liquidaciones…</p></div>` : ''}`;
      if (reales.length && f.nodo) {
        const O = await pedir('ops_venta', { nodo: f.nodo, desde: reales[0], hasta: reales[reales.length - 1] });
        const top = O.por_contraparte;
        $('#mp-ops', el).innerHTML = `<p class="nota">${nf(O.n)} comprobantes · total ${fm(O.total_usd)}. ${esc(O.nota)} Tocá un comprobante para ver sus renglones y su asiento.</p>
          ${ctxG.graf('mp-ops-g', 'Por cliente o contraparte', 'USD del período', '', 'bajo')}
          <div class="tabla-env" style="max-height:380px"><table class="t"><thead><tr><th>Fecha</th><th>Comprobante</th><th>Contraparte</th><th>Celda</th><th>USD</th></tr></thead><tbody>${O.filas.map(r => `<tr class="clic" data-id="${r.id_trans}"><td>${r.fecha}</td><td class="izq">${esc(r.comprobante)}</td><td class="izq">${esc(r.contraparte.slice(0, 34))}</td><td class="izq">${esc(r.celda)}</td><td>${F.usd(r.usd)}</td></tr>`).join('')}</tbody></table></div>`;
        window.G.barras('#mp-ops-g', { cats: top.map(x => x.n.slice(0, 32)), series: [{ n: 'USD', d: top.map(x => x.usd / 1e6), tips: top.map(x => window.G.tTip(x.n, [['USD', fm(x.usd)], ['Comprobantes', x.k]])) }] }, { horizontal: true, etiq: 180, unidad: 'M' });
        $('#mp-ops-g', el).style.height = Math.max(200, top.length * 22 + 40) + 'px'; echarts.getInstanceByDom($('#mp-ops-g', el)).resize();
        $$('tr[data-id]', el).forEach(tr => tr.onclick = () => DR.sumar('Comprobante', ctxG.nivelComprobante(tr.dataset.id, 'factura')));
      }
    });
  }

  const EXPLICA_ER = {
    'Ventas netas de bienes y servicios': 'Venta de operaciones proyectada (Fase 4) × parte que va a ventas netas (granos 99,7 %, insumos 62 %; el resto de insumos es comisión de cuenta y orden).',
    'Costo de bienes vendidos y servicios prestados': 'Ventas × costo sobre ventas medido en los últimos 12 meses (incluye el costo de granos 5.1.02.02); el margen bruto del escenario lo mueve.',
    'Comisiones por operaciones de cuenta y orden': 'Venta de insumos × 28,9 % (comisión de cuenta y orden medida en 12 meses).',
    'Otros resultados por ventas de bienes y servicios': 'Venta de operaciones × su proporción de los últimos 12 meses (recuperos y otros resultados por ventas; relaciones de la Fase 5).',
    'Gastos de comercialización': 'Estructura: parte fija (mismo mes del año anterior) + parte variable con la venta (β = 0,50). El escenario la multiplica.',
    'Gastos de administración': 'Estructura: parte fija + variable (β = 0,50), igual que comercialización.',
    'Gastos de logística': 'Mismo mes del año anterior × (1 + β × crecimiento de la venta), como el resto de la estructura.',
    'Resultados financieros y por tenencia (incluido el RECPAM)': 'Interés de la deuda bancaria (kd 6,53 % anual sobre la deuda promedio) + recargos cobrados a clientes. Sin devaluación en la base: tenencia y remedición en cero.',
    'Impuesto a las ganancias': 'Resultado antes de impuestos × tasa efectiva medida.',
    'Otros ingresos y egresos': 'Promedio de los últimos 12 meses.', 'Resultado por participaciones en subsidiarias, asociadas y negocios conjuntos': 'Promedio de los últimos 12 meses.'
  };
  const EXPLICA_ESP = {
    'Cuentas por cobrar a clientes en moneda': 'Días de cobro del mes × venta de 12 meses ÷ 365. Los días: mediana del mismo mes en 3 años, con empalme de 3 meses desde el real.',
    'Bienes de cambio': 'Días de inventario del mes × costo de 12 meses ÷ 365.',
    'Proveedores de bienes y servicios': 'Días de proveedores del mes × compras de 12 meses ÷ 365 (compras proyectadas con la venta, Fase 4).',
    'Préstamos y otros pasivos financieros': 'Lo que hace falta para sostener la caja mínima: el motor toma o cancela deuda (circularidad que converge en 5 iteraciones).',
    'Caja y bancos': 'Disponible en la caja mínima de tesorería (2,95 M) + cartera de cheques, certificados y remesas (mismo mes del año anterior × crecimiento de la venta).',
    'Bienes de uso': 'Saldo anterior + inversión − amortización (1,5 % mensual sobre el saldo).'
  };
  function drillEstado(f, c, j, tipo) {
    const { D: DR, F } = ctxG, E = MO.est;
    DR.abrir(`${f.nombre} · ${rotulo(c.p)}`, async el => {
      const reales = mesesReales(c, E.hasta);
      const proy = c.tipo !== 'real' && !f.solo_real;
      const exp = tipo === 'ER' ? EXPLICA_ER[f.linea] : EXPLICA_ESP[f.rubro];
      el.innerHTML = `<p class="lead" style="font-size:15px">${c.tipo === 'real' ? 'Real' : c.tipo === 'mixto' ? 'Real y proyectado' : 'Proyectado'}: <b>${fm(f.v[j])}</b>${proy && f.base ? ` · base ${fm(f.base[j])}${f.edit[j] ? ' · <span style="color:' + VERDE + '">editado ' + fs(f.v[j] - f.base[j]) + '</span>' : ''}` : ''}</p>
        ${proy && exp ? `<p class="nota"><b>Cómo lo proyecta el motor.</b> ${esc(exp)}</p>` : ''}
        ${reales.length && (f.linea || f.rubro) && !f.subtotal ? `<h3 style="font:700 14px var(--sans);margin:14px 0 4px">${tipo === 'ER' ? 'Cuentas que lo forman (real, ' + rotulo(reales[0]) + (reales.length > 1 ? ' a ' + rotulo(reales[reales.length - 1]) : '') + ')' : 'Cuentas al cierre de ' + rotulo(reales[reales.length - 1])}</h3><div id="mp-ctas"><p class="cargando">Leyendo el mayor…</p></div>` : (f.subtotal ? '<p class="nota">Subtotal: abrí los renglones que lo forman.</p>' : '')}`;
      if (reales.length && (f.linea || f.rubro) && !f.subtotal) {
        const par = tipo === 'ER' ? { estado: 'ER', linea: f.linea, desde: reales[0], hasta: reales[reales.length - 1] }
          : { estado: 'ESP', rubro: f.rubro, subrubro: f.subrubro || '', signo: f.signo || 1, desde: reales[reales.length - 1], hasta: reales[reales.length - 1] };
        const R = await pedir('cuentas', par);
        const d0 = tipo === 'ER' ? reales[0] : reales[reales.length - 1], d1 = reales[reales.length - 1];
        $('#mp-ctas', el).innerHTML = `<p class="nota">${R.n} cuentas · total ${fm(R.total_usd)}. ${esc(R.nota)} Tocá una cuenta para ver sus asientos ${tipo === 'ER' ? 'del período' : 'del mes'} con contraparte y comprobante.</p>
          <div class="tabla-env" style="max-height:440px"><table class="t"><thead><tr><th>Cuenta</th><th>Descripción</th><th>Subrubro</th><th>USD</th></tr></thead><tbody>${R.filas.map(r => `<tr class="clic" data-c="${esc(r.codigo)}" data-d="${esc(r.descripcion)}"><td>${esc(r.codigo)}</td><td class="izq">${esc(r.descripcion)}</td><td class="izq">${esc(r.subrubro)}</td><td>${F.usd(r.usd)}</td></tr>`).join('')}</tbody></table></div>`;
        $$('tr[data-c]', el).forEach(tr => tr.onclick = () => DR.sumar(tr.dataset.d, ctxG.nivelAsientos(tr.dataset.c, d0, d1, tr.dataset.c + ' · ' + tr.dataset.d)));
      }
    });
  }

  /* ------------------------------------------------------------ 1. presupuesto: venta editable */
  async function vistaVenta(app, ctx) {
    ctxG = ctx; estilos();
    app.innerHTML = ctx.encab('Qué prevemos · Motor de proyección', 'El presupuesto de venta, celda por celda, con su efecto en el valor',
      'Cada celda es real (Clarion) o proyectada (los modelos). Doble clic en una proyectada para cambiarla: el cambio se reparte hacia abajo con la regla que elijas, se propaga por cobros, inventario, proveedores, deuda e intereses, y el panel de indicadores se actualiza en el momento. La base de los modelos nunca se pisa.') +
      `<div id="mp-barra"><p class="cargando">Cargando el motor (la primera vez tarda unos segundos)…</p></div><div id="mp-vivo"></div>
      <div class="mp-ctrl"><span><span class="mp-l">Filas</span><span class="seg" id="mp-dim"><button data-v="rubro" class="act">Rubro → plaza</button><button data-v="plaza">Plaza → rubro</button><button data-v="familia">Familia</button><button data-v="cliente">Cliente</button></span></span>
        <span><span class="mp-l">Columnas</span><span class="seg" id="mp-agr"><button data-v="mes" class="act">Mes</button><button data-v="trimestre">Trimestre</button><button data-v="ejercicio">Ejercicio</button></span></span>
        <span><span class="mp-l">Reparto de un total</span><span class="seg" id="mp-rep"><button data-v="proyectado" class="act" title="Según la proyección base de cada celda">Según la proyección</button><button data-v="igual" title="Partes iguales entre las celdas y meses">Partes iguales</button><button data-v="historia" title="Según los mismos meses del año anterior (real)">Según el año anterior</button></span></span></div>
      <div id="mp-g"></div><p class="nota" id="mp-nota"></p>
      <div class="rejilla r2" style="margin-top:18px">${ctx.graf('mp-lin', 'Venta mensual: real, base y escenario', 'Con la banda p10–p90 del pronóstico. Tocá un mes para abrirlo.', 'Fuente: Clarion (real) y pronóstico reconciliado de la Fase 4.', 'alto')}
        ${ctx.graf('mp-eva', 'EVA de 12 meses móviles: base y escenario', 'Medición oficial, mes a mes; el último punto de junio es el EVA del EJ27.', 'Fuente: indicadores de la Fase 6 sobre los tres estados proyectados.', 'alto')}</div>
      <p class="nota" style="margin-top:14px">${esc('Pronóstico de venta: LightGBM con reconciliación MinT; cobros: curvas por cliente y modelo de mora con LightGBM (Fase 4).')}</p>`;
    let dim = 'rubro', agr = 'mes', D = null;
    const abiertos = new Set(['T']);
    const E = await estado();
    const pBarra = barra($('#mp-barra'));
    MO.reparto = MO.reparto || 'proyectado';
    $$('#mp-rep button').forEach(b => b.classList.toggle('act', b.dataset.v === MO.reparto));
    const onSeg = (id, fn) => $$('#' + id + ' button').forEach(b => b.onclick = () => { $$('#' + id + ' button').forEach(x => x.classList.toggle('act', x === b)); fn(b.dataset.v); });
    onSeg('mp-dim', v => { dim = v; abiertos.clear(); abiertos.add('T'); cargar(); });
    onSeg('mp-agr', v => { agr = v; cargar(); });
    onSeg('mp-rep', v => { MO.reparto = v; });
    const oyente = () => { if (!document.body.contains($('#mp-vivo'))) { MO.oyentes.delete(oyente); return; } panelVivo($('#mp-vivo')); pBarra(); graficos(); cargar(); };
    MO.oyentes.add(oyente);
    async function cargar() {
      const g = $('#mp-g'); if (!g) return; g.style.opacity = .5;
      try { D = await pedir('venta', { cambios: MO.cambios, dim, agr }); } catch (e) { g.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; g.style.opacity = 1; return; }
      g.style.opacity = 1;
      $('#mp-nota').textContent = D.nota;
      grilla(g, D, {
        abiertos, titulo: { rubro: 'Rubro y plaza', plaza: 'Plaza y rubro', familia: 'Rubro y familia', cliente: 'Cliente' }[dim],
        editable: D.editable ? (f, c) => c.tipo === 'proy' && !!f.nodo : null,
        tip: (f, c, j) => `${f.nombre} · ${rotulo(c.p)}: ${fm(f.v[j])}${c.tipo !== 'real' ? ' (base ' + fm(f.base[j]) + ')' : ''}${f.banda && f.banda[j] ? ' · p10 ' + fm(f.banda[j][0]) + ' a p90 ' + fm(f.banda[j][1]) : ''}`,
        drill: (f, c, j) => drillVenta(f, c, j, D),
        alEditar: async (f, c, j, valor) => { await sumar({ tipo: 'venta', nodo: f.nodo, periodo: c.p, modo: 'valor', valor, reparto: MO.reparto }); }
      });
    }
    function graficos() {
      const S = MO.prop && MO.prop.series; if (!S || !$('#mp-lin')) return;
      const i0 = S.meses.indexOf('2024-07') >= 0 ? S.meses.indexOf('2024-07') : 0;
      const x = S.meses.slice(i0), cut = a => a.slice(i0);
      const real = cut(S.venta_base).map((v, i) => x[i] <= S.hasta ? v : null);
      const base = cut(S.venta_base).map((v, i) => x[i] >= S.hasta ? v : null);
      const esc_ = cut(S.venta).map((v, i) => x[i] >= S.hasta ? v : null);
      const ser = [{ n: 'Real', d: real, color: '#121212' }, { n: 'Base de los modelos', d: base, color: AZUL, punteada: true }];
      if (MO.cambios.length) ser.push({ n: 'Escenario', d: esc_, color: VERDE });
      lineaBanda('#mp-lin', x, ser, { n: 'Banda p10–p90', lo: cut(S.p10), hi: cut(S.p90) }, { marca: S.hasta, marcaTxt: 'último real', medida: 'Venta de operaciones', periodo: rotulo(x[0]) + ' a ' + rotulo(x[x.length - 1]),
        alClic: i => { const f = D && D.filas[0]; if (!f) return; const j = D.columnas.findIndex(c => (c.meses || []).includes(x[i])); if (j >= 0) drillVenta(f, D.columnas[j], j, D); } });
      const se = [{ n: 'EVA 12 m · base', d: cut(S.eva_base), color: AZUL, punteada: !!MO.cambios.length }];
      if (MO.cambios.length) se.push({ n: 'EVA 12 m · escenario', d: cut(S.eva), color: VERDE });
      lineaBanda('#mp-eva', x, se, null, { marca: S.hasta, marcaTxt: 'último real', cero: true, medida: 'EVA de 12 meses', periodo: rotulo(x[0]) + ' a ' + rotulo(x[x.length - 1]),
        tip: i => window.G.tTip(rotulo(x[i]), [['EVA 12 m base', fm(cut(S.eva_base)[i])]].concat(MO.cambios.length ? [['EVA 12 m escenario', fm(cut(S.eva)[i])]] : []).concat([['ROIC', fp(cut(S.roic)[i])], ['WACC', fp(cut(S.wacc)[i], 2)]]), 'EVA = (ROIC − WACC) × capital promedio; 12 meses móviles.') });
    }
    if (!MO.prop) await recalcular(); else oyente();
  }

  /* ------------------------------------------------------------ 2. caja */
  async function vistaCaja(app, ctx) {
    ctxG = ctx; estilos();
    app.innerHTML = ctx.encab('Qué prevemos · Motor de proyección', 'La caja proyectada, del día al ejercicio',
      'El flujo de cada concepto sale del resultado y de las variaciones del balance (método directo, con las mismas fórmulas en lo real y en lo proyectado). Debajo, el saldo de cada banco y cuenta día por día. Las celdas de caja no se editan: se mueven con los impulsores (venta, días, margen, estructura) del escenario.') +
      `<div id="mp-barra"></div><div id="mp-vivo"></div>
      <div class="mp-ctrl"><span><span class="mp-l">Columnas</span><span class="seg" id="mp-agr"><button data-v="dia">Día</button><button data-v="semana">Semana</button><button data-v="mes" class="act">Mes</button><button data-v="trimestre">Trimestre</button><button data-v="ejercicio">Ejercicio</button></span></span>
      <span id="mp-rango" style="display:none"><span class="mp-l">Desde</span><input type="date" id="mp-d0"> <span class="mp-l">hasta</span><input type="date" id="mp-d1"> <button class="mp-btn sec" id="mp-ir">Ver</button></span></div>
      <div id="mp-flujo"></div><p class="nota" id="mp-nota1"></p>
      <h2 style="font:400 22px var(--serif);margin:22px 0 2px">Saldo por banco y cuenta</h2><div id="mp-bancos"></div><p class="nota" id="mp-nota2"></p>
      <div class="rejilla r2" style="margin-top:18px">${ctx.graf('mp-cas', 'Del resultado a la variación de caja del EJ27', 'Puente económico–financiero: qué parte del resultado se queda en capital de trabajo o en deuda. Tocá un paso para ver base y escenario.', 'Fuente: puente de la Fase 5 (real de julio a octubre y proyectado).', 'alto')}
        ${ctx.graf('mp-dd', 'Disponible y deuda bancaria al cierre de cada mes', 'Base y escenario. La deuda es lo que el motor toma para sostener la caja mínima.', 'Fuente: balance proyectado de la Fase 5.', 'alto')}</div>`;
    const E = await estado();
    let agr = 'mes';
    const ab1 = new Set(['S:Operativo']), ab2 = new Set(['B:DISP']);
    const pBarra = barra($('#mp-barra'));
    const oyente = () => { if (!document.body.contains($('#mp-vivo'))) { MO.oyentes.delete(oyente); return; } panelVivo($('#mp-vivo')); pBarra(); graficos(); cargar(); };
    MO.oyentes.add(oyente);
    $$('#mp-agr button').forEach(b => b.onclick = () => { $$('#mp-agr button').forEach(x => x.classList.toggle('act', x === b)); agr = b.dataset.v; const diario = agr === 'dia' || agr === 'semana'; $('#mp-rango').style.display = diario ? '' : 'none';
      if (diario && !$('#mp-d0').value) {   // por defecto: el último mes real y los dos siguientes (proyectados)
        const [a, m] = E.hasta.split('-').map(Number), fin = new Date(a, m + 2, 0);
        $('#mp-d0').value = E.hasta + '-01'; $('#mp-d1').value = fin.getFullYear() + '-' + String(fin.getMonth() + 1).padStart(2, '0') + '-' + String(fin.getDate()).padStart(2, '0');
      }
      cargar(); });
    $('#mp-ir').onclick = () => cargar();
    async function cargar() {
      const par = { cambios: MO.cambios, agr };
      if (agr === 'dia' || agr === 'semana') { if ($('#mp-d0').value) par.d0 = $('#mp-d0').value; if ($('#mp-d1').value) par.d1 = $('#mp-d1').value; }
      $('#mp-flujo').style.opacity = .5;
      let R; try { R = await pedir('caja', par); } catch (e) { $('#mp-flujo').innerHTML = `<div class="aviso">${esc(e.message)}</div>`; return; }
      $('#mp-flujo').style.opacity = 1;
      if (R.filas) {
        grilla($('#mp-flujo'), R, { abiertos: ab1, titulo: 'Concepto', tip: (f, c, j) => `${f.nombre} · ${rotulo(c.p)}: ${fm(f.v[j])}${c.tipo !== 'real' ? ' (base ' + fm(f.base[j]) + ')' : ''}`,
          drill: (f, c, j) => drillCaja(f, c, j) });
        $('#mp-nota1').textContent = R.nota;
      } else {
        $('#mp-flujo').innerHTML = `<p class="nota">El flujo por concepto es mensual (el motor proyecta el resultado y el balance mes a mes). En día y semana se ve el saldo de cada banco, que sí es diario.</p>`;
        $('#mp-nota1').textContent = '';
      }
      const B = R.bancos;
      grilla($('#mp-bancos'), Object.assign({}, B, { columnas: B.columnas.map(c => Object.assign({ meses: [] }, c)), filas: B.filas.map(f => Object.assign({ edit: [], base: f.v }, f)) }),
        { abiertos: ab2, titulo: 'Banco y cuenta', alto: 560, tip: (f, c, j) => `${f.nombre} · ${rotulo(c.p)}: ${fm(f.v[j])} (saldo al último día hábil)`,
          drill: (f, c) => {
            if (!f.cuenta) return;
            const ym = /^\d{4}-\d{2}/.test(c.p) ? c.p.slice(0, 7) : null;
            if (c.tipo !== 'real' || !ym) { ctxG.D.abrir(f.nombre, async el => { el.innerHTML = `<p class="nota">Saldo proyectado: forma diaria de la caja multiescala (cobros por negocio, proveedores, sueldos, impuestos con sus vencimientos, deuda con su cronograma), total del motor y reparto por banco según la parte de cada cuenta en ese tipo de movimiento en los últimos 12 meses. Si una cuenta queda negativa, se cubre con un pase desde la de más saldo.</p>`; }); return; }
            ctxG.D.abrir(f.nombre, ctxG.nivelAsientos(f.cuenta, ym, ym, f.nombre));
          } });
      $('#mp-nota2').textContent = B.nota;
    }
    function drillCaja(f, c, j) {
      const TXT = {
        'Cobros a clientes (neto de cartera)': 'Ventas + comisiones de cuenta y orden + otros resultados por ventas − aumento de cuentas por cobrar − aumento de la cartera de cheques, certificados y remesas.',
        'Pagos a proveedores': 'Costo de ventas − aumento de bienes de cambio + aumento de proveedores.',
        'Impuestos y otras partidas operativas': 'Impuesto a las ganancias + variación de créditos impositivos, deudas fiscales, laborales y otras.',
        'Estructura': 'Gastos de comercialización, administración y logística sin amortizaciones + otros ingresos y egresos + participaciones + movimientos de patrimonio.',
        'Intereses y recargos': 'Resultados financieros: intereses de la deuda bancaria menos recargos cobrados a clientes.',
        'Inversiones': 'Bienes de uso (neto de amortización) + inversiones financieras.', 'Capital de la deuda': 'Toma o cancelación de préstamos para sostener la caja mínima.',
        'Variación del disponible': 'Suma de los conceptos.', 'Disponible al cierre': 'Caja y bancos del balance − cartera de cheques, certificados y remesas.', 'Deuda bancaria al cierre': 'Préstamos y otros pasivos financieros del balance.'
      };
      ctxG.D.abrir(`${f.nombre} · ${rotulo(c.p)}`, async el => {
        el.innerHTML = `<p class="lead" style="font-size:15px">${c.tipo === 'real' ? 'Real' : c.tipo === 'mixto' ? 'Real y proyectado' : 'Proyectado'}: <b>${fm(f.v[j])}</b>${c.tipo !== 'real' ? ' · base ' + fm(f.base[j]) : ''}</p>
          <p><b>Fórmula.</b> ${esc(TXT[f.nombre] || (f.subtotal ? 'Suma de los conceptos de la sección.' : ''))}</p>
          <p class="nota">Cada término sale de los estados: abrí el renglón en <a href="#/motor-estados">Estados proyectados</a> para llegar a las cuentas y los asientos, o el saldo de cada banco abajo para ver los movimientos de caja.</p>`;
      });
    }
    function graficos() {
      const P = MO.prop; if (!P || !$('#mp-cas')) return;
      const filas = P.puente.filas.filter(r => r.n !== 'Variación de caja');
      const fin = P.puente.filas.find(r => r.n === 'Variación de caja');
      const pasos = filas.map((r, i) => ({ n: r.n.replace(' (no mueven caja)', '').replace(' (financiamiento espontáneo)', '').replace('Movimientos de patrimonio y diferencia de conversión', 'Patrimonio y conversión').replace('Bienes de uso e intangibles (neto de amortización)', 'Bienes de uso').replace('Inversiones financieras y participaciones', 'Inversiones fin.').replace('Otros créditos y deudas operativas', 'Otros operativos'),
        v: (r.v || 0) / 1e6, total: i === 0, tip: window.G.tTip(r.n, [['Escenario', fm(r.v)], ['Base', fm(r.base)], ['Diferencia', fs((r.v || 0) - (r.base || 0))]], i === 0 ? 'Resultado del EJ27 (real + proyectado).' : 'Signo: + libera caja, − la consume.') }))
        .concat(fin ? [{ n: 'Variación de caja', v: (fin.v || 0) / 1e6, total: true, tip: window.G.tTip('Variación de caja', [['Escenario', fm(fin.v)], ['Base', fm(fin.base)]]) }] : []);
      window.G.cascada('#mp-cas', pasos, { unidad: 'M', rot: 35 });
      window.G.marco('#mp-cas', { medida: 'Puente del resultado a la caja', unidad: 'M', periodo: P.puente.periodo });
      const S = P.series, i0 = S.meses.indexOf('2025-07'), x = S.meses.slice(i0), cut = a => a.slice(i0);
      const ser = [{ n: 'Caja y bancos · base', d: cut(S.caja_base), color: AZUL, punteada: !!MO.cambios.length }, { n: 'Deuda bancaria · base', d: cut(S.deuda_base), color: '#9A607F', punteada: !!MO.cambios.length }];
      if (MO.cambios.length) ser.push({ n: 'Caja y bancos · escenario', d: cut(S.caja), color: VERDE }, { n: 'Deuda · escenario', d: cut(S.deuda), color: '#C8102E' });
      lineaBanda('#mp-dd', x, ser, null, { marca: S.hasta, marcaTxt: 'último real', medida: 'Saldos al cierre del mes', periodo: rotulo(x[0]) + ' a ' + rotulo(x[x.length - 1]) });
    }
    if (!MO.prop) await recalcular(); else oyente();
  }

  /* ------------------------------------------------------------ 3. estados */
  async function vistaEstados(app, ctx) {
    ctxG = ctx; estilos();
    app.innerHTML = ctx.encab('Qué prevemos · Motor de proyección', 'Los tres estados proyectados, renglón por renglón',
      'Estado de resultados y situación patrimonial con la misma lógica de la grilla: real hasta el último mes cerrado, proyectado después. Se abre hasta la cuenta y el asiento. En los meses proyectados se editan la venta, el costo, la estructura y los saldos de clientes, inventario y proveedores: cada valor se traduce en el impulsor que lo mueve.') +
      `<div id="mp-barra"></div><div id="mp-vivo"></div>
      <div class="mp-ctrl"><span><span class="mp-l">Columnas</span><span class="seg" id="mp-agr"><button data-v="mes" class="act">Mes</button><button data-v="trimestre">Trimestre</button><button data-v="ejercicio">Ejercicio</button></span></span></div>
      <h2 style="font:400 22px var(--serif);margin:12px 0 2px">Estado de resultados</h2><div id="mp-er"></div>
      <h2 style="font:400 22px var(--serif);margin:22px 0 2px">Estado de situación patrimonial</h2><div id="mp-esp"></div><p class="nota" id="mp-nota"></p>`;
    await estado();
    let agr = 'mes';
    const ab = new Set(), abE = new Set(['S:AC', 'S:PC']);
    const pBarra = barra($('#mp-barra'));
    const oyente = () => { if (!document.body.contains($('#mp-vivo'))) { MO.oyentes.delete(oyente); return; } panelVivo($('#mp-vivo')); pBarra(); cargar(); };
    MO.oyentes.add(oyente);
    $$('#mp-agr button').forEach(b => b.onclick = () => { $$('#mp-agr button').forEach(x => x.classList.toggle('act', x === b)); agr = b.dataset.v; cargar(); });
    async function editar(f, c, valor, esESP) {
      const linea = esESP ? f.rubro : f.linea;
      const v = esESP ? valor * (f.signo || 1) : valor;
      const r = await pedir('convertir', { cambios: MO.cambios, linea, periodo: c.p, valor: v }, true);
      if (!confirm(`Para llevar «${linea}» de ${fm(r.actual)} a ${fm(v)} en ${rotulo(c.p)} el motor aplica: ${r.texto}. ¿Lo sumo al escenario?`)) { cargar(); return; }
      await sumar(r.cambio);
    }
    async function cargar() {
      $('#mp-er').style.opacity = .5;
      let R; try { R = await pedir('estados', { cambios: MO.cambios, agr }); } catch (e) { $('#mp-er').innerHTML = `<div class="aviso">${esc(e.message)}</div>`; return; }
      $('#mp-er').style.opacity = 1;
      const tip = (f, c, j) => `${f.nombre} · ${rotulo(c.p)}: ${fm(f.v[j])}${c.tipo !== 'real' && f.base && f.base[j] != null ? ' (base ' + fm(f.base[j]) + ')' : ''}${f.solo_real && c.tipo !== 'real' ? ' · el motor proyecta por rubro' : ''}`;
      grilla($('#mp-er'), { columnas: R.columnas, filas: R.er }, { abiertos: ab, titulo: 'Renglón', tip, editable: (f, c) => f.editable && c.tipo === 'proy', drill: (f, c, j) => drillEstado(f, c, j, 'ER'), alEditar: (f, c, j, v) => editar(f, c, v, false) });
      grilla($('#mp-esp'), { columnas: R.columnas, filas: R.esp }, { abiertos: abE, titulo: 'Sección, rubro y subrubro', tip,
        editable: (f, c) => f.editable && c.tipo === 'proy' && /^\d{4}-\d{2}$/.test(c.p), drill: (f, c, j) => f.control ? null : drillEstado(f, c, j, 'ESP'), alEditar: (f, c, j, v) => editar(f, c, v, true) });
      $('#mp-nota').textContent = R.nota + ' Los saldos del balance se editan sólo en columnas mensuales.';
    }
    if (!MO.prop) await recalcular(); else oyente();
  }

  /* ------------------------------------------------------------ 4. escenarios y palancas */
  async function vistaEscenarios(app, ctx) {
    ctxG = ctx; estilos();
    app.innerHTML = ctx.encab('Qué prevemos · Motor de proyección', 'Qué palanca mueve el valor y cuánto',
      'Cada palanca se mueve dentro del rango que DESAB ya logró en los últimos cinco ejercicios (sin rentas de la macro). Fuera de ese rango se calcula igual, con aviso. El panel muestra qué insumo se toca, qué recorre y cómo termina en el EVA.') +
      `<div id="mp-barra"></div><div id="mp-vivo"></div>
      <h2 style="font:400 22px var(--serif);margin:14px 0 2px">Palancas</h2>
      <p class="nota">Todo el horizonte proyectado (noviembre de 2026 a octubre de 2027). Mové una palanca y soltala: se suma al escenario. Para cambiar una plaza, un rubro o un mes puntual usá la grilla del presupuesto.</p>
      <div class="mp-pal" id="mp-pal"></div>
      <div class="rejilla r2" style="margin-top:18px">${ctx.graf('mp-tor', 'Tornado: EVA del EJ27 con cada palanca en sus extremos históricos', 'Diferencia contra la base; el resto queda como está. Tocá una barra para llevar esa palanca a ese extremo.', 'Fuente: escenarios de la Fase 7 sobre el motor recalibrado.', 'alto')}
        ${ctx.graf('mp-map', 'Mapa de valor: margen NOPAT × rotación', 'Cada punto es un ejercicio. Por encima de la curva del WACC se crea valor.', 'Fuente: indicadores de la Fase 6 (real EJ16–EJ26), presupuesto v5, base y escenario.', 'alto')}</div>
      <div class="rejilla r2" style="margin-top:18px">${ctx.graf('mp-pvm', 'Margen bruto real: de julio a octubre de 2025 a julio a octubre de 2026', 'Precio, cantidad y mezcla, artículo por artículo (sin granos).', 'Fuente: facturas de Clarion (v_ventas) con su costo.', 'alto')}
        ${ctx.graf('mp-pvp', 'Margen bruto de noviembre a junio: presupuesto v5 contra proyectado', 'Volumen, mezcla de plazas y tasa de margen.', 'Fuente: motor del presupuesto (v5) y motor de proyección.', 'alto')}</div>
      <h2 style="font:400 22px var(--serif);margin:22px 0 2px">Escenarios grabados</h2><div id="mp-esc"></div>`;
    const E = await estado();
    const pBarra = barra($('#mp-barra'), () => { pal(); });
    const oyente = () => { if (!document.body.contains($('#mp-vivo'))) { MO.oyentes.delete(oyente); return; } panelVivo($('#mp-vivo')); pBarra(); mapa(); };
    MO.oyentes.add(oyente);
    const R = E.rangos;
    const promDias = imp => { const b = E.dias_base[imp], pm = R[imp].por_mes; const ms = E.meses_proyectados.map(m => +m.slice(5, 7)); const avg = a => a.reduce((x, y) => x + y, 0) / a.length;
      return { base: avg(ms.map(k => b[k])), lo: avg(ms.map(k => pm[k].min)) - avg(ms.map(k => b[k])), hi: avg(ms.map(k => pm[k].max)) - avg(ms.map(k => b[k])) }; };
    const PAL = [
      { id: 'venta', n: 'Volumen de venta', u: '%', lo: R.venta.min, hi: R.venta.max, paso: 0.005, f: v => (v >= 0 ? '+' : '−') + nf(Math.abs(v) * 100, 1) + ' %', c: v => ({ tipo: 'venta', nodo: 'Total', periodo: 'todo', modo: 'pct', valor: v, reparto: 'proyectado' }), fuente: R.venta.fuente },
      { id: 'margen_bruto', n: 'Margen bruto', lo: R.margen_bruto.min, hi: R.margen_bruto.max, paso: 0.05, f: v => (v >= 0 ? '+' : '−') + nf(Math.abs(v), 2) + ' pp', c: v => ({ tipo: 'impulsor', impulsor: 'margen_bruto', periodo: 'todo', modo: 'delta', valor: v }), fuente: R.margen_bruto.fuente },
      { id: 'estructura', n: 'Gastos de estructura', lo: Math.min(-0.15, R.estructura.min), hi: R.estructura.max, paso: 0.005, f: v => (v >= 0 ? '+' : '−') + nf(Math.abs(v) * 100, 1) + ' %', c: v => ({ tipo: 'impulsor', impulsor: 'estructura', periodo: 'todo', modo: 'pct', valor: v }), fuente: R.estructura.fuente, histLo: R.estructura.min, rotulo: 'histórico ' + (R.estructura.min >= 0 ? '+' : '−') + nf(Math.abs(R.estructura.min) * 100, 1) + ' a +' + nf(R.estructura.max * 100, 1) + ' %; la v5 propone −15 %' },
      ...['dias_cobro', 'dias_inventario', 'dias_proveedores'].map(imp => { const d = promDias(imp); return { id: imp, n: NOMBRE_IMP[imp] + ` (base ${nf(d.base, 0)})`, lo: Math.floor(d.lo), hi: Math.ceil(d.hi), paso: 1, f: v => (v >= 0 ? '+' : '−') + nf(Math.abs(v), 0) + ' días', c: v => ({ tipo: 'impulsor', impulsor: imp, periodo: 'todo', modo: 'delta', valor: v }), fuente: R[imp].fuente }; }),
      { id: 'kd', n: 'Tasa de la deuda bancaria', lo: R.kd.min, hi: R.kd.max, paso: 0.0005, base: E.relaciones.kd, f: v => fp(v, 2), c: v => ({ tipo: 'impulsor', impulsor: 'kd', periodo: 'todo', modo: 'valor', valor: v }), fuente: R.kd.fuente },
      { id: 'capex', n: 'Inversión en bienes de uso', lo: -1, hi: 1, paso: 0.05, f: v => (v >= 0 ? '+' : '−') + nf(Math.abs(v) * 100, 0) + ' %', c: v => ({ tipo: 'impulsor', impulsor: 'capex', periodo: 'todo', modo: 'pct', valor: v }), fuente: R.capex.fuente }
    ];
    const actual = p => { const c = MO.cambios.find(x => p.id === 'venta' ? x.tipo === 'venta' && x.nodo === 'Total' && x.periodo === 'todo' && x.modo === 'pct' : x.impulsor === p.id && x.periodo === 'todo'); return c ? c.valor : (p.base != null ? p.base : 0); };
    function pal() {
      $('#mp-pal').innerHTML = PAL.map(p => {
        const v = actual(p), fuera = v < (p.histLo != null ? p.histLo : p.lo) - 1e-9 || v > p.hi + 1e-9;
        return `<div class="pz" title="${esc('Rango histórico: ' + p.fuente)}"><div class="t"><span>${esc(p.n)}</span><b class="${fuera ? 'fuera' : ''}" id="mp-v-${p.id}">${p.f(v)}</b></div>
          <input type="range" data-id="${p.id}" min="${p.lo}" max="${p.hi}" step="${p.paso}" value="${v}"><div class="r"><span>${p.f(p.lo)}</span><span>${esc(p.rotulo || 'rango histórico')}</span><span>${p.f(p.hi)}</span></div></div>`;
      }).join('');
      $$('#mp-pal input').forEach(inp => {
        const p = PAL.find(x => x.id === inp.dataset.id);
        inp.oninput = () => { $('#mp-v-' + p.id).textContent = p.f(+inp.value); };
        inp.onchange = async () => {
          const v = +inp.value;
          const resto = MO.cambios.filter(x => !(p.id === 'venta' ? x.tipo === 'venta' && x.nodo === 'Total' && x.periodo === 'todo' && x.modo === 'pct' : x.impulsor === p.id && x.periodo === 'todo'));
          const neutro = p.base != null ? Math.abs(v - p.base) < 1e-9 : Math.abs(v) < 1e-9;
          await fijar(neutro ? resto : resto.concat([p.c(v)]));
        };
      });
    }
    function tornado() {
      const T = E.tornado; if (!T.length) return;
      const cats = T.map(t => t.nombre);
      const tipo = t => (t.impulsor === 'margen_bruto' ? ' pp' : /dias/.test(t.impulsor) ? ' días' : '');
      const fx = (t, x) => t.impulsor === 'kd' ? fp(x, 2) : t.impulsor === 'venta' || t.impulsor === 'estructura' ? (x >= 0 ? '+' : '−') + nf(Math.abs(x) * 100, 1) + ' %' : (x >= 0 ? '+' : '−') + nf(Math.abs(x), t.impulsor === 'margen_bruto' ? 2 : 0) + tipo(t);
      window.G.barras('#mp-tor', { cats, series: [
        { n: 'Extremo bajo', apilado: true, d: T.map(t => t.eva_bajo / 1e6), colores: T.map(t => t.eva_bajo >= 0 ? VERDE : '#C8102E'), tips: T.map(t => window.G.tTip(t.nombre + ' · extremo bajo', [['Palanca', fx(t, t.x_bajo)], ['EVA contra la base', fs(t.eva_bajo)], ['ROIC', fpp(t.roic_bajo)], ['Resultado neto', fs(t.rn_bajo)], ['Sensibilidad', fs(t.eva_por_unidad) + ' ' + t.unidad_sensibilidad]], 'Rango: ' + t.rango)) },
        { n: 'Extremo alto', apilado: true, d: T.map(t => t.eva_alto / 1e6), colores: T.map(t => t.eva_alto >= 0 ? VERDE : '#C8102E'), tips: T.map(t => window.G.tTip(t.nombre + ' · extremo alto', [['Palanca', fx(t, t.x_alto)], ['EVA contra la base', fs(t.eva_alto)], ['ROIC', fpp(t.roic_alto)], ['Resultado neto', fs(t.rn_alto)], ['Sensibilidad', fs(t.eva_por_unidad) + ' ' + t.unidad_sensibilidad]], 'Rango: ' + t.rango)) }] },
        { horizontal: true, etiq: 200, unidad: 'M', alClic: async (i, s) => { const t = T[i]; const p = PAL.find(x => x.id === t.impulsor); if (!p) return; const v = s === 0 ? t.x_bajo : t.x_alto; const resto = MO.cambios.filter(x => !(p.id === 'venta' ? x.tipo === 'venta' && x.nodo === 'Total' && x.periodo === 'todo' : x.impulsor === p.id && x.periodo === 'todo')); await fijar(resto.concat([p.c(v)])); pal(); } });
      window.G.marco('#mp-tor', { items: [{ n: 'Sube el EVA', c: VERDE }, { n: 'Baja el EVA', c: '#C8102E' }], medida: 'EVA del EJ27 contra la base (' + fm(MO.prop ? MO.prop.indicadores_base.eva : null) + ')', unidad: 'M', periodo: 'EJ27' });
    }
    async function mapa() {
      if (!$('#mp-map')) return;
      const Mp = await pedir('mapa', { cambios: MO.cambios });
      const col = { real: '#9DA5AB', presupuesto: '#121212', proyectado: AZUL, escenario: VERDE };
      const pts = Mp.puntos.map(p => ({ x: p.rotacion, y: p.margen, n: p.n, r: p.tipo === 'real' ? 9 : 13, color: col[p.tipo], tip: window.G.tTip(p.n, [['Margen NOPAT', fp(p.margen, 2)], ['Rotación', nf(p.rotacion, 2) + ' x'], ['ROIC', fp(p.roic)], ['WACC', fp(p.wacc, 2)], ['EVA', fm(p.eva)], ['Ventas', fm(p.ventas)], ['Capital K', fm(p.K)]], 'ROIC = margen × rotación.') }));
      const c = window.G.dispersion('#mp-map', { puntos: pts }, { ux: 'x', uy: 'p', xt: 'rotación (ventas ÷ capital)', yt: 'margen NOPAT', etiquetas: true, rotular: pts.length, medida: 'Margen NOPAT contra rotación', periodo: 'EJ16 a EJ27',
        leyenda: [{ n: 'Real', c: col.real }, { n: 'Presupuesto v5', c: col.presupuesto }, { n: 'Base EJ27', c: col.proyectado }, { n: 'Escenario', c: col.escenario }, { n: 'ROIC = WACC', c: '#E3120B', k: 'lin' }] });
      if (c) {   // curva del WACC: margen = WACC ÷ rotación
        const op = c.getOption(), x0 = op.xAxis[0].min, x1 = op.xAxis[0].max, w = Mp.wacc, d = [];
        for (let k = 0; k <= 40; k++) { const x = x0 + (x1 - x0) * k / 40; d.push([x, w / x]); }
        c.setOption({ series: op.series.concat([{ type: 'line', data: d, symbol: 'none', silent: true, lineStyle: { color: '#E3120B', type: 'dashed', width: 1 }, z: 2 }]) });
      }
    }
    function pvm() {
      const pr = E.pvm_real && E.pvm_real.efectos;
      if (pr) window.G.cascada('#mp-pvm', [
        { n: 'Jul–oct 25', v: pr.margen_base / 1e6, total: true }, { n: 'Volumen', v: pr.margen_volumen / 1e6, tip: window.G.tTip('Volumen', [['Efecto', fs(pr.margen_volumen)], ['Índice de cantidad', nf(pr.indice_cantidad, 3)]], 'Margen base × (índice de cantidad − 1).') },
        { n: 'Mezcla', v: pr.margen_mezcla / 1e6, tip: window.G.tTip('Mezcla', [['Efecto', fs(pr.margen_mezcla)]], 'Σ q₁ · margen unitario₀ − margen base × índice de cantidad.') },
        { n: 'Precio', v: pr.margen_precio / 1e6, tip: window.G.tTip('Precio', [['Efecto', fs(pr.margen_precio)]], 'Σ (p₁ − p₀) · q₁.') },
        { n: 'Costo unitario', v: pr.margen_costo / 1e6, tip: window.G.tTip('Costo unitario', [['Efecto', fs(pr.margen_costo)]], '− Σ (c₁ − c₀) · q₁.') },
        { n: 'Altas y bajas', v: pr.margen_altas_bajas / 1e6, tip: window.G.tTip('Altas y bajas de artículos', [['Efecto', fs(pr.margen_altas_bajas)]], 'Artículos vendidos en un solo período.') },
        { n: 'Jul–oct 26', v: pr.margen / 1e6, total: true }], { unidad: 'M' });
      const pp = E.pvm_presupuesto && E.pvm_presupuesto['proyectado contra presupuesto (resto del ejercicio)'];
      if (pp) window.G.cascada('#mp-pvp', [
        { n: 'Presupuesto v5', v: pp.margen_presupuesto / 1e6, total: true },
        { n: 'Volumen', v: pp.margen_volumen / 1e6, tip: window.G.tTip('Volumen', [['Efecto', fs(pp.margen_volumen)], ['Ventas', fm(pp.ventas_presupuesto) + ' → ' + fm(pp.ventas_actual)]], 'Δ ventas × margen % del presupuesto (' + fp(pp.margen_pct_presupuesto) + ').') },
        { n: 'Mezcla de plazas', v: pp.margen_mezcla_plazas / 1e6, tip: window.G.tTip('Mezcla de plazas', [['Efecto', fs(pp.margen_mezcla_plazas)]], 'Σ V₁ · margen %₀ de cada plaza − V₁ · margen %₀ total.') },
        { n: 'Tasa de margen', v: pp.margen_tasa / 1e6, tip: window.G.tTip('Tasa de margen', [['Efecto', fs(pp.margen_tasa)]], 'El resto: las palancas de margen del plan (kardex, bonificaciones) que la base no tiene.') },
        { n: 'Proyectado', v: pp.margen_actual / 1e6, total: true }], { unidad: 'M' });
    }
    async function comparacion() {
      const L = (await pedir('listar', {})).escenarios; MO.est.escenarios = L;
      if (!L.length) { $('#mp-esc').innerHTML = '<p class="nota">Todavía no hay escenarios grabados. Armá uno con la grilla o las palancas y tocá «Guardar escenario».</p>'; return; }
      const C = await pedir('comparar', { ids: L.map(e => e.id) });
      const filas = [['eva', 'EVA EJ27', fm], ['roic', 'ROIC', v => fp(v)], ['wacc', 'WACC', v => fp(v, 2)], ['nopat', 'NOPAT', fm], ['K', 'Capital K', fm], ['ventas', 'Ventas', fm], ['ebit', 'EBIT', fm], ['margen', 'Margen NOPAT', v => fp(v, 2)], ['rotacion', 'Rotación', v => nf(v, 2)], ['ccc', 'Ciclo de caja (días)', v => nf(v, 0)], ['z2', 'Z″', v => nf(v, 2)]];
      $('#mp-esc').innerHTML = `<div class="tabla-env"><table class="t"><thead><tr><th>Indicador EJ27</th>${C.columnas.map(c => `<th>${esc(c.nombre)}</th>`).join('')}</tr></thead><tbody>${filas.map(([k, t, f]) => `<tr><td title="${esc(C.formulas[k] || '')}">${t}</td>${C.columnas.map(c => `<td>${f(c.ind[k])}</td>`).join('')}</tr>`).join('')}
        <tr><td>Cambios</td>${C.columnas.map(c => { const e = L.find(z => z.id === c.id); return `<td class="izq" style="font-size:11.5px;min-width:200px">${e ? e.cambios.map(x => esc(describir(x))).join('<br>') : 'sin cambios'}</td>`; }).join('')}</tr>
        <tr><td></td>${C.columnas.map(c => c.id ? `<td><button class="mp-btn sec" data-abrir="${c.id}">Abrir</button> <button class="mp-btn sec" data-borrar="${c.id}" title="Borrar el escenario grabado (la base no se toca)">Borrar</button></td>` : '<td></td>').join('')}</tr></tbody></table></div>
        <p class="nota">Cada escenario se vuelve a propagar sobre la base vigente: si los modelos se reentrenaron o entró un mes real nuevo, sus cifras se actualizan. Autor y fecha: ${L.map(e => esc(e.nombre) + ' (' + esc(e.autor || 's/d') + ', ' + esc((e.creado || '').slice(0, 10)) + ', datos hasta ' + esc(e.datos_hasta) + ')').join('; ')}.</p>`;
      $$('[data-abrir]', $('#mp-esc')).forEach(b => b.onclick = async () => { const e = L.find(z => z.id === +b.dataset.abrir); await fijar(e.cambios); pal(); });
      $$('[data-borrar]', $('#mp-esc')).forEach(b => b.onclick = async () => { const e = L.find(z => z.id === +b.dataset.borrar); if (!confirm(`¿Borrar el escenario «${e.nombre}»? No se puede deshacer; la base no se toca.`)) return; await pedir('borrar', { id: e.id }, true); comparacion(); pBarra(); });
    }
    if (!MO.prop) await recalcular();
    oyente(); pal(); tornado(); pvm(); comparacion();
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(
    ['motor-venta', 'Presupuesto de venta editable', vistaVenta], ['motor-caja', 'Caja proyectada', vistaCaja],
    ['motor-estados', 'Estados proyectados', vistaEstados], ['motor-escenarios', 'Palancas y escenarios', vistaEscenarios]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Motor de proyección', [['motor-venta', 'Presupuesto de venta editable'], ['motor-estados', 'Estados proyectados'], ['motor-caja', 'Caja proyectada'], ['motor-escenarios', 'Palancas y escenarios']]]);
})();
