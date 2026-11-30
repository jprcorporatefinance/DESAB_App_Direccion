/* Tablero de la Dirección · Presupuesto vivo y Cash flow vivo (26/11/2026).
   · #/vivo-presupuesto  impulsores editables sobre una versión guardada, recálculo de resultado, EVA y caja con el motor del presupuesto,
                         versiones con quién, cuándo y qué cambió, y real contra presupuesto con la reestimación congelada cada semana.
   · #/vivo-caja         caja diaria (Clarion + proyección, se actualiza todos los días hábiles) con escenarios base, pesimista, optimista
                         y propio; tornado y araña de cada variable sobre el EVA, el saldo mínimo, el descubierto y la deuda.
   Datos: /api/pentagono/vivo/* (pentagono/presupuesto_vivo.py). Gráficos con window.G (graf.js). Registro: RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const VERDE = '#2B8A3E', ROJO = '#C8102E', AZUL = '#1F4E79', AZUL2 = '#7FA7CF', GRIS = '#8C8C8C', TINTA = '#121212', VERDE2 = '#6B8E23';
  const API = '/api/pentagono/vivo/';
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const M = v => v == null || !isFinite(v) ? null : v / 1e6;
  const fm = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, Math.abs(v) >= 1e8 ? 0 : Math.abs(v) >= 1e7 ? 1 : 2) + ' M';
  const fs = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, 2) + ' M';
  const mes = ym => { if (!ym) return ''; const n = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']; return n[+ym.slice(5, 7) - 1] + ' ' + ym.slice(2, 4); };
  const fecha = s => { if (!s) return '–'; const d = s.slice(0, 10).split('-'); return d[2] + '/' + d[1] + '/' + d[0] + (s.length > 10 ? ' ' + s.slice(11, 16) : ''); };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const UNI = { '%': 'en % del nivel', pp: 'en puntos', d: 'en días' };
  const fImp = (u, x) => x == null || !isFinite(x) ? '–' : u === '%' ? (x > 0 ? '+' : '') + nf(x * 100, 1) + ' %' : u === 'pp' ? (x > 0 ? '+' : '') + nf(x * 100, 2) + ' pp' : (x > 0 ? '+' : '') + nf(x, 0) + ' d';
  const fNivel = (id, u, v) => id.startsWith('ventas_') || id === 'estructura' ? fm(v) + '/año' : id === 'dolar' ? 'índice 1' : u === 'pp' ? nf(v * 100, 2) + ' %' : nf(v, 1) + ' días';
  // el editor trabaja en unidades humanas: % y pp como número (5 = 5 %), días como días
  const aHum = (u, x) => u === 'd' ? x : x * 100;
  const deHum = (u, x) => u === 'd' ? x : x / 100;

  function estilos() {
    if ($('#pv-estilos')) return;
    const s = document.createElement('style'); s.id = 'pv-estilos';
    s.textContent = `
.pv-sello{display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center;font-size:12px;color:var(--tinta2);border-top:1px solid var(--grilla);border-bottom:1px solid var(--grilla);padding:7px 0;margin:6px 0 14px}
.pv-sello b{color:var(--tinta)} .pv-sello .pv-pt{width:7px;height:7px;border-radius:50%;display:inline-block;margin-right:5px;vertical-align:middle}
.pv-ctrl{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;font-size:12.5px;margin:8px 0}
.pv-ctrl select,.pv-ctrl input[type=text]{font:500 13px var(--sans);padding:5px 6px;border:1px solid var(--tinta);background:#fff;max-width:100%}
.pv-btn{font:600 12px var(--sans);padding:6px 12px;border:1px solid var(--tinta);background:var(--tinta);color:#fff;cursor:pointer}
.pv-btn.sec{background:#fff;color:var(--tinta)} .pv-btn:disabled{opacity:.45;cursor:default}
.pv-l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600}
.pv-imp{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:0 28px;margin:6px 0 4px}
.pv-g{grid-column:1/-1;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta);border-bottom:1px solid var(--tinta);padding:12px 0 4px}
.pv-f{display:grid;grid-template-columns:1fr 92px;gap:2px 10px;align-items:center;padding:7px 0;border-bottom:1px solid var(--grilla)}
.pv-f .n{font-size:13px;font-weight:600;color:var(--tinta)} .pv-f .s{grid-column:1/-1;font-size:11.5px;color:var(--gris);line-height:1.35}
.pv-f input{width:92px;font:600 13px var(--sans);text-align:right;padding:4px 6px;border:1px solid var(--regla,#ccc)}
.pv-f input.mov{border-color:var(--roja,#E3120B);background:#FFF7F5}
.pv-f .solo{font-size:10px;color:var(--roja,#E3120B);font-weight:700;letter-spacing:.04em}
.pv-guardar{display:grid;grid-template-columns:1fr 2fr auto;gap:8px;align-items:end;margin:14px 0;padding:12px 0;border-top:2px solid var(--tinta)}
@media(max-width:800px){.pv-guardar{grid-template-columns:1fr}}
.pv-msg{font-size:12.5px;margin:6px 0} .pv-msg.err{color:${ROJO}} .pv-msg.ok{color:${VERDE}}
.pv-esc{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
.pv-esc th{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.05em;text-align:right;padding:8px;border-bottom:1px solid var(--tinta)}
.pv-esc th:first-child,.pv-esc td:first-child{text-align:left}
.pv-esc td{padding:7px 8px;border-bottom:1px solid var(--grilla);text-align:right;font-variant-numeric:tabular-nums}
.pv-esc td input{width:78px;font:500 12.5px var(--sans);text-align:right;padding:3px 5px;border:1px solid var(--regla,#ccc)}
.pv-esc .neg{color:${ROJO}} .pv-esc .pos{color:${VERDE}}
.pv-nota{font-size:12px;color:var(--gris);line-height:1.5;max-width:1050px;margin:6px 0}
.pv-tabla{overflow:auto;max-height:440px;border-top:2px solid var(--tinta);border-bottom:1px solid var(--tinta);margin:8px 0}
`;
    document.head.appendChild(s);
  }

  async function pedir(url, opt) {
    const r = await fetch(url, Object.assign({ credentials: 'same-origin' }, opt || {}));
    let j = null; try { j = await r.json(); } catch (e) { }
    if (!r.ok || !j || j.ok === false) throw new Error((j && j.error) || ('HTTP ' + r.status));
    return j;
  }
  const post = (url, b) => pedir(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b || {}) });

  /* ------------------------------------------------------------ sello de actualización (en cada pantalla) */
  function sello(A, que, extra) {
    const x = A[que] || {}, u = x.ultima, ok = x.ultima_ok;
    const col = !u ? GRIS : u.estado === 'ok' ? VERDE : u.estado === 'parcial' ? '#E0A100' : u.estado === 'corriendo' ? AZUL : ROJO;
    let txt;
    if (que === 'caja') {
      const me = x.multiescala || {};
      txt = `<span><span class="pv-pt" style="background:${col}"></span><b>Caja diaria</b>: real de Clarion hasta <b>${fecha(me.ultimo_real)}</b>, foto de Tesorería ${fecha(me.foto)}, armada el ${fecha(me.generado)}</span>`;
    } else {
      const f = x.foto_real || {}, re = x.reestimacion;
      txt = `<span><span class="pv-pt" style="background:${col}"></span><b>Real contra presupuesto</b>: foto del ERP hasta ${mes(f.hasta)} (cerrado ${mes(f.cerrado)})${f.leida ? ', leída el ' + fecha(f.leida) : ''}; reestimación ${re ? 'congelada la semana <b>' + re.semana + '</b> (' + fecha(re.creado) + ')' : 'todavía sin congelar'}</span>`;
    }
    const prog = (A.programacion || {})[que];
    const ult = u ? `<span>Último ciclo: ${fecha(u.inicio)} · ${u.usuario} · <b style="color:${col}">${u.estado}</b>${u.detalle && (u.detalle.error || u.detalle.real_error) ? ' — ' + esc((u.detalle.error || u.detalle.real_error).slice(0, 160)) : ''}</span>` : '<span>Ciclo automático todavía sin corridas.</span>';
    const st = (A.estado || {})[que] || {};
    return `<div class="pv-sello">${txt}${ult}<span>Se actualiza ${prog || ''}${(A.programacion || {}).activo ? '' : ' (programador apagado en esta instancia)'}</span>
      ${st.corriendo ? `<span style="color:${AZUL}">Actualizando: ${esc(st.paso || '')}…</span>` : `<button class="pv-btn sec" data-act="${que}">Actualizar ahora</button>`}${extra || ''}</div>`;
  }
  function ligarSello(root, recargar) {
    $$('[data-act]', root).forEach(b => b.onclick = async () => {
      b.disabled = true; b.textContent = 'Lanzado…';
      try { await post(API + 'actualizar', { que: b.dataset.act }); setTimeout(recargar, 4000); }
      catch (e) { b.textContent = 'No se pudo: ' + e.message; }
    });
  }

  /* ============================================================ PRESUPUESTO VIVO */
  async function vPresupuesto(app, ctx) {
    estilos();
    const { encab, kpi, graf } = ctx;
    app.innerHTML = encab('Qué prevemos · Presupuesto', 'Presupuesto vivo',
      'Lo que se prevé, editable: cada impulsor (venta y margen por unidad, días de cobro, stock y proveedores, estructura, dólar y tasa) mueve el motor del presupuesto completo — de la venta a los tres estados, la caja con su mínimo, la deuda que la sostiene y el EVA con la medición oficial. Cada cambio guardado es una versión nueva, con quién, cuándo y qué cambió. Lo real se compara contra la versión cada semana.') +
      '<div id="pv-sello"></div><div id="pv-cuerpo"><p class="cargando">Leyendo el presupuesto…</p></div>';
    let E, imp = {}, ver = null, sim = null, timer = null;
    const cuerpo = $('#pv-cuerpo');
    try { E = await pedir(API + 'estado'); } catch (e) { cuerpo.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message)}</div>`; return; }
    ver = E.vigente.id;
    const recargarSello = async () => { try { const A = await pedir(API + 'actualizaciones'); $('#pv-sello').innerHTML = sello(A, 'presupuesto'); ligarSello($('#pv-sello'), recargarSello); } catch (e) { } };
    $('#pv-sello').innerHTML = sello(E.actualizaciones, 'presupuesto'); ligarSello($('#pv-sello'), recargarSello);
    const grupos = [...new Set(E.impulsores.map(i => i.grupo))];
    cuerpo.innerHTML = `
      <div class="pv-ctrl"><span class="pv-l">Versión</span>
        <select id="pv-ver">${E.versiones.filter(v => v.ej === 2027).map(v => `<option value="${v.id}" ${v.id === ver ? 'selected' : ''}>v${v.id} · ${esc(v.nombre.slice(0, 110))}</option>`).join('')}</select>
        <button class="pv-btn sec" id="pv-vig">Usar como vigente</button><span id="pv-vig-msg" class="pv-msg"></span></div>
      <p class="pv-nota" id="pv-meta"></p>
      <div class="kpis k6" id="pv-kpis"></div>
      <div class="seccion"><div class="graf"><h3>Impulsores</h3><p class="sub">Se suman a la versión elegida (0 = la versión tal cual) y rigen desde <b id="pv-desde"></b>, el primer mes completo por delante. Al escribir, se recalcula todo.</p>
        <div class="pv-imp" id="pv-imp"></div>
        <div class="pv-ctrl"><button class="pv-btn sec" id="pv-cero">Volver todo a cero</button><span class="pv-nota">El WACC sale de la medición oficial: sólo se usa en escenarios y sensibilidad, no se guarda en la versión.</span></div>
        <div class="pv-guardar"><label><span class="pv-l">Nombre de la versión</span><br><input type="text" id="pv-nom" style="width:100%" placeholder="Ej.: v5 + cobro −5 días desde diciembre"></label>
          <label><span class="pv-l">Qué cambió y por qué</span><br><input type="text" id="pv-nota" style="width:100%" placeholder="Motivo, fuente o decisión"></label>
          <button class="pv-btn" id="pv-guardar">Guardar como versión nueva</button></div><div id="pv-gmsg" class="pv-msg"></div></div></div>
      <div class="rejilla r2">${graf('pv-g-cas', 'De la versión al presupuesto con los cambios: EVA', 'Aporte de cada impulsor moviéndolo solo; el resto es la interacción entre ellos.', 'Fuente: motor del presupuesto (motor.py) sobre la versión elegida; medición oficial de EVA (WACC de las fuentes con costo EJ26).')}
        ${graf('pv-g-eva', 'EVA mensual', 'Versión (contorno) contra la versión con los cambios.', 'Fuente: motor del presupuesto; EJ27 (jul-26 a jun-27).')}</div>
      <div class="rejilla r2" style="margin-top:14px">${graf('pv-g-deuda', 'Deuda bancaria que sostiene la caja mínima', 'Fin de cada mes. La línea punteada es la línea comprometida con los bancos.', 'Fuente: motor del presupuesto (caja mínima y línea de config.py, las mismas de Tesorería).')}
        ${graf('pv-g-dia', 'Saldo diario de caja y bancos', 'Caja multiescala (real de Clarion + proyección) y la misma con los cambios.', 'Fuente: tesoreria/caja_multiescala + diferencia de fondos netos del motor, repartida por día.')}</div>
      <div class="seccion" style="margin-top:26px"><div class="graf"><h3>Estado de resultados del EJ27</h3><p class="sub">Versión, con los cambios y diferencia (M USD).</p><div class="pv-tabla" id="pv-er"></div></div></div>
      <div class="seccion"><div class="graf"><h3>Versiones guardadas y cambios</h3><p class="sub">Quién, cuándo, desde qué versión y qué cambió; debajo, lo que se tocó en las otras pantallas del presupuesto.</p><div id="pv-hist"></div></div></div>
      <div class="seccion"><div class="graf"><h3>Real contra presupuesto y reestimación del año</h3><p class="sub" id="pv-ctl-sub">Foto congelada cada lunes.</p><div id="pv-ctl"><p class="cargando">Leyendo lo real…</p></div></div></div>`;
    $('#pv-ver').onchange = () => { ver = +$('#pv-ver').value; imp = {}; pintarImp(); simular(); control(); };
    $('#pv-vig').onclick = async () => { try { const r = await post(API + 'vigente', { version: ver }); $('#pv-vig-msg').className = 'pv-msg ok'; $('#pv-vig-msg').textContent = 'Vigente: v' + r.id; } catch (e) { $('#pv-vig-msg').className = 'pv-msg err'; $('#pv-vig-msg').textContent = e.message; } };
    $('#pv-cero').onclick = () => { imp = {}; pintarImp(); simular(); };

    function pintarImp() {
      const niv = sim ? sim.niveles : Object.fromEntries(E.impulsores.map(i => [i.id, i.nivel]));
      $('#pv-imp').innerHTML = grupos.map(g => `<div class="pv-g">${g}</div>` + E.impulsores.filter(i => i.grupo === g).map(i => {
        const x = imp[i.id] || 0, n0 = niv[i.id];
        const n1 = i.unidad === '%' ? n0 * (1 + x) : n0 + x;
        return `<div class="pv-f"><span class="n">${i.nombre} ${i.solo_escenarios ? '<span class="solo">SÓLO ESCENARIOS</span>' : ''}</span>
          <input type="number" step="${i.unidad === 'd' ? 1 : i.unidad === 'pp' ? 0.1 : 1}" data-id="${i.id}" data-u="${i.unidad}" value="${x ? +aHum(i.unidad, x).toFixed(3) : 0}" class="${x ? 'mov' : ''}" title="${UNI[i.unidad]}">
          <span class="s">${UNI[i.unidad]} · nivel ${fNivel(i.id, i.unidad, n0)}${x ? ' → <b>' + fNivel(i.id, i.unidad, n1) + '</b>' : ''} · rango ${fImp(i.unidad, i.pesimista)} / ${fImp(i.unidad, i.optimista)}</span></div>`;
      }).join('')).join('');
      $$('#pv-imp input').forEach(inp => inp.oninput = () => {
        const v = parseFloat(String(inp.value).replace(',', '.'));
        if (isFinite(v) && v !== 0) imp[inp.dataset.id] = deHum(inp.dataset.u, v); else delete imp[inp.dataset.id];
        inp.classList.toggle('mov', !!imp[inp.dataset.id]);
        clearTimeout(timer); timer = setTimeout(simular, 450);
      });
    }

    async function simular() {
      try { sim = await post(API + 'simular', { version: ver, impulsores: imp }); } catch (e) { $('#pv-kpis').innerHTML = `<div class="aviso">No se pudo calcular: ${esc(e.message)}</div>`; return; }
      $('#pv-desde').textContent = sim.desde ? mes(sim.desde) : '—';
      const v = sim.version;
      $('#pv-meta').innerHTML = `<b>v${v.id}</b> · ${esc(v.nombre)} · autor ${esc(v.autor)} · creada ${fecha(v.creado)}, modificada ${fecha(v.modificado)} · real de la versión hasta ${mes(sim.real_hasta)} · EJ27 (jul-26 a jun-27), USD.`;
      const a = sim.antes.resumen, d = sim.despues.resumen, hay = Object.keys(sim.impulsores).length > 0;
      const k = (t, x0, x1, bueno, sub) => kpi(t, fm(x1), hay ? `versión ${fm(x0)} · <b style="color:${(x1 - x0) * bueno >= 0 ? VERDE : ROJO}">${fs(x1 - x0)}</b>` : (sub || 'versión'), '', '', '');
      const dd = sim.diaria || {};
      $('#pv-kpis').innerHTML = k('Ventas EJ27', a.ventas, d.ventas, 1) + k('EBIT EJ27', a.ebit, d.ebit, 1) + k('Resultado neto', a.resultado_neto, d.resultado_neto, 1) +
        k('EVA EJ27', a.eva, d.eva, 1, 'medición oficial') + k('Deuda bancaria máxima', a.deuda_max, d.deuda_max, -1, mes(d.mes_deuda_max) + (d.exceso_linea_max > 1 ? ' · pasa la línea' : '')) +
        k('Saldo diario mínimo', (dd.antes || {}).saldo_min, (dd.despues || {}).saldo_min, 1, dd.despues ? fecha(dd.despues.fecha_min) : (sim.diaria_error || ''));
      pintarImp();
      graficos();
    }

    function graficos() {
      const G = window.G, me = sim.meses, a = sim.antes, d = sim.despues;
      const pasos = [{ n: 'Versión', v: M(a.resumen.eva), total: true, color: G.C.real }].concat((sim.atribucion || []).map(x => ({ n: x.nombre.replace(/ \(.*\)/, ''), v: M(x.eva),
        tip: G.tTip(x.nombre, [['Impulsor', x.valor == null ? '—' : fImp(x.unidad, x.valor)], ['EVA', fs(x.eva)], ['Fondos a junio', fs(x.fondos_fin)]]) })))
        .concat([{ n: 'Con cambios', v: M(d.resumen.eva), total: true, color: d.resumen.eva >= 0 ? G.C.sube : G.C.baja }]);
      G.cascada('#pv-g-cas', pasos, { unidad: 'M' });
      G.marco('#pv-g-cas', { medida: 'EVA EJ27', unidad: 'M', periodo: 'jul-26 a jun-27' });
      G.barras('#pv-g-eva', { cats: me.map(mes), series: [{ n: 'Versión', d: a.serie.eva.map(M), tipo: 'ppto' }, { n: 'Con cambios', d: d.serie.eva.map(M), tipo: 'real' }] }, { unidad: 'M' });
      G.marco('#pv-g-eva', { items: [{ n: 'Versión', c: '#fff', k: 'cont' }, { n: 'Con cambios', c: G.C.real }], unidad: 'M', periodo: 'EJ27' });
      G.lineas('#pv-g-deuda', { x: me.map(mes), series: [{ n: 'Versión', d: a.serie.deuda.map(M), color: GRIS, ancho: 1.8, sinEtiqueta: true }, { n: 'Con cambios', d: d.serie.deuda.map(M), color: AZUL },
        { n: 'Línea comprometida', d: me.map(() => M(sim.linea)), color: ROJO, punteada: true, ancho: 1.2, sinEtiqueta: true }] }, { unidad: 'M' });
      G.marco('#pv-g-deuda', { unidad: 'M', periodo: 'EJ27, fin de mes' });
      const dd = sim.diaria;
      if (dd) {
        const ur = dd.ultimo_real;
        G.lineas('#pv-g-dia', { x: dd.dias, series: [{ n: 'Caja diaria', d: dd.saldo_antes.map(M), color: GRIS, ancho: 1.6 }, { n: 'Con cambios', d: dd.saldo_despues.map((v, i) => dd.dias[i] > ur ? M(v) : null), color: AZUL },
          { n: 'Caja mínima', d: dd.dias.map(() => M(dd.caja_minima)), color: ROJO, punteada: true, ancho: 1.1 }] }, { unidad: 'M', cero: true, marcas: ur ? [{ x: ur, n: 'último real ' + fecha(ur).slice(0, 5) }] : [] });
        G.marco('#pv-g-dia', { unidad: 'M', periodo: 'EJ27 día por día' });
      } else $('#pv-g-dia').innerHTML = `<div class="aviso">Caja diaria no disponible: ${esc(sim.diaria_error || '')}</div>`;
      const L = Object.keys(a.serie.er || {});
      $('#pv-er').innerHTML = `<table class="t"><thead><tr><th>Línea</th><th>Versión</th><th>Con cambios</th><th>Diferencia</th>${me.map(m => `<th>${mes(m)}</th>`).join('')}</tr></thead><tbody>` +
        L.map(l => { const x0 = a.serie.er[l].reduce((s, v) => s + v, 0), x1 = d.serie.er[l].reduce((s, v) => s + v, 0);
          return `<tr><td>${l}</td><td>${fm(x0)}</td><td><b>${fm(x1)}</b></td><td style="color:${x1 - x0 >= 0 ? VERDE : ROJO}">${Math.abs(x1 - x0) < 500 ? '–' : fs(x1 - x0)}</td>${d.serie.er[l].map(v => `<td>${nf(v / 1e6, 2)}</td>`).join('')}</tr>`; }).join('') +
        `<tr><td><b>EVA</b></td><td>${fm(a.resumen.eva)}</td><td><b>${fm(d.resumen.eva)}</b></td><td style="color:${d.resumen.eva - a.resumen.eva >= 0 ? VERDE : ROJO}">${fs(d.resumen.eva - a.resumen.eva)}</td>${d.serie.eva.map(v => `<td>${nf(v / 1e6, 2)}</td>`).join('')}</tr>` +
        `<tr><td>Fondos netos (caja − deuda)</td><td>${fm(a.resumen.fondos_fin)}</td><td><b>${fm(d.resumen.fondos_fin)}</b></td><td>${fs(d.resumen.fondos_fin - a.resumen.fondos_fin)}</td>${d.serie.fondos.map(v => `<td>${nf(v / 1e6, 2)}</td>`).join('')}</tr></tbody></table>`;
    }

    $('#pv-guardar').onclick = async () => {
      const b = $('#pv-guardar'), msg = $('#pv-gmsg'); b.disabled = true; msg.className = 'pv-msg'; msg.textContent = 'Guardando…';
      try {
        const r = await post(API + 'guardar', { version: ver, impulsores: imp, nombre: $('#pv-nom').value, nota: $('#pv-nota').value });
        msg.className = 'pv-msg ok'; msg.innerHTML = `Guardada la <b>v${r.id}</b> (queda vigente). EVA ${fm(r.antes.eva)} → <b>${fm(r.despues.eva)}</b>. Aparece también en Presupuesto › Versiones de la plataforma.`;
        E = await pedir(API + 'estado'); ver = r.id; imp = {};
        $('#pv-ver').innerHTML = E.versiones.filter(v => v.ej === 2027).map(v => `<option value="${v.id}" ${v.id === ver ? 'selected' : ''}>v${v.id} · ${esc(v.nombre.slice(0, 110))}</option>`).join('');
        $('#pv-nom').value = ''; $('#pv-nota').value = '';
        simular(); historial(); control();
      } catch (e) { msg.className = 'pv-msg err'; msg.textContent = e.message; }
      b.disabled = false;
    };

    async function historial() {
      let H; try { H = await pedir(API + 'cambios'); } catch (e) { $('#pv-hist').innerHTML = `<div class="aviso">${esc(e.message)}</div>`; return; }
      const c = H.cambios || [];
      $('#pv-hist').innerHTML = (c.length ? `<div class="pv-tabla"><table class="t"><thead><tr><th>Cuándo</th><th>Quién</th><th>Desde</th><th>Versión nueva</th><th style="text-align:left">Qué cambió</th><th>EVA antes</th><th>EVA después</th><th>Deuda máx. después</th></tr></thead><tbody>` +
        c.map(x => `<tr><td>${fecha(x.creado)}</td><td>${esc(x.usuario)}</td><td>v${x.version_base}</td><td><b>v${x.version_nueva}</b> ${esc(x.nombre)}</td><td style="text-align:left;white-space:normal;min-width:260px">${(x.diferencias || []).map(d => esc(d.nombre) + ' <b>' + esc(d.texto) + '</b>').join(' · ')}${x.nota ? '<br><span style="color:var(--gris)">' + esc(x.nota) + '</span>' : ''}</td><td>${fm((x.resumen_antes || {}).eva)}</td><td>${fm((x.resumen_despues || {}).eva)}</td><td>${fm((x.resumen_despues || {}).deuda_max)}</td></tr>`).join('') + '</tbody></table></div>'
        : '<p class="pv-nota">Todavía no se guardó ninguna versión desde esta pantalla.</p>') +
        `<details style="margin-top:8px"><summary class="pv-l" style="cursor:pointer">Historial del presupuesto en la plataforma (${(H.historial_presupuesto || []).length})</summary><div class="pv-tabla"><table class="t"><thead><tr><th>Fecha</th><th>Usuario</th><th>Versión</th><th>Acción</th><th style="text-align:left">Detalle</th></tr></thead><tbody>` +
        (H.historial_presupuesto || []).map(x => `<tr><td>${fecha(x.fecha)}</td><td>${esc(x.usuario)}</td><td>${x.version == null ? '–' : 'v' + x.version}</td><td>${esc(x.accion)}</td><td style="text-align:left;white-space:normal">${esc((x.detalle || '').slice(0, 300))}</td></tr>`).join('') + '</tbody></table></div></details>';
    }

    async function control() {
      const el = $('#pv-ctl'); el.innerHTML = '<p class="cargando">Leyendo lo real…</p>';
      let C; try { C = await pedir(API + 'control?version=' + ver); } catch (e) { el.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message)}</div>`; return; }
      const e = C.economico || {}, ce = e.cerrados || [], cr = e.cerrados_real || {}, cp = e.cerrados_ppto || {}, ar = e.anio_reestimado || {}, ap = e.anio_ppto || {};
      const per = ce.length ? mes(ce[0]) + '–' + mes(ce[ce.length - 1]) : 'sin meses cerrados';
      $('#pv-ctl-sub').innerHTML = `Versión v${C.version.id} · meses con real ${per} · foto congelada la semana <b>${C.semana}</b> (${fecha(C.congelada)}, ${esc(C.congelada_por)}). ${esc(C.nota || '')}`;
      const G = window.G;
      const k = (t, re, pr, sub) => kpi(t, fm(re), `presupuesto ${fm(pr)} · <b style="color:${re - pr >= 0 ? VERDE : ROJO}">${fs(re - pr)}</b>${sub ? ' · ' + sub : ''}`);
      const ct = C.contable || {}, cre = (ct.reestimacion || {}).er || {}, crp = (ct.reestimacion || {}).ppto || {};
      el.innerHTML = `<div class="kpis k4">${k('EVA repetible real · ' + per, cr.eva_rep, cp.eva, 'comparable: sin rentas de la macro')}${k('EVA EJ27 reestimado', ar.eva_rep, ap.eva, 'real repetible + presupuesto del resto')}${k('Ventas EJ27 reestimadas', ar.ventas, ap.ventas)}${kpi('EVA real con rentas de la macro', fm(cr.eva), per + ' · tenencia, licuación y remedición incluidas')}</div>
        <div class="rejilla r2" style="margin-top:12px">${graf('pv-c-ven', 'Ventas: real contra presupuesto', 'Meses con real en tinta; presupuesto con contorno.', 'Fuente: ' + esc(e.fuente || 'serie del Pentágono') + '; presupuesto: motor sobre la versión.')}${graf('pv-c-eva', 'EVA mensual: real contra presupuesto', 'Real repetible (tinta) y con rentas de la macro (gris) contra el presupuesto (contorno).', 'Fuente: serie del Pentágono (costo kardex, medición oficial) y motor del presupuesto.')}</div>
        <p class="pv-nota">Referencia, control contable de la plataforma (costo contable del ERP, no comparable con la versión a costo kardex): EBIT reestimado ${fm(cre.EBIT)} contra ${fm(crp.EBIT)} presupuestado; resultado neto ${fm(cre['Resultado neto'])} contra ${fm(crp['Resultado neto'])}.${ct.error ? ' ' + esc(ct.error) : ''}</p>
        <details style="margin-top:10px"><summary class="pv-l" style="cursor:pointer">Reestimaciones semana por semana (${(C.historia_semanas || []).length})</summary><div class="pv-tabla"><table class="t"><thead><tr><th>Semana</th><th>Congelada</th><th>Por</th><th>Versión</th><th>Meses con real</th><th>EVA rep. real</th><th>EVA ppto (mismos meses)</th><th>EVA EJ27 reestimado</th><th>EVA EJ27 ppto</th><th>Ventas EJ27 reest.</th></tr></thead><tbody>` +
        (C.historia_semanas || []).map(h => `<tr><td>${h.semana}</td><td>${fecha(h.creado)}</td><td>${esc(h.usuario)}</td><td>v${h.version}</td><td>${(h.cerrados || []).length}</td><td>${fm(h.eva_rep_real)}</td><td>${fm(h.eva_ppto)}</td><td>${fm(h.eva_rep_reest)}</td><td>${fm(h.eva_anio_ppto)}</td><td>${fm(h.ventas_reest)}</td></tr>`).join('') + '</tbody></table></div></details>';
      const me = C.meses, R = e.real || {}, P = e.ppto || {};
      const real = key => me.map(m => R[m] ? M(R[m][key]) : null), pres = key => me.map(m => P[m] ? M(P[m][key]) : null);
      G.barras('#pv-c-ven', { cats: me.map(mes), series: [{ n: 'Presupuesto', d: pres('ventas'), tipo: 'ppto' }, { n: 'Real', d: real('ventas'), tipo: 'real' }] }, { unidad: 'M' });
      G.marco('#pv-c-ven', { items: [{ n: 'Real', c: G.C.real }, { n: 'Presupuesto', c: '#fff', k: 'cont' }], unidad: 'M', periodo: 'EJ27' });
      G.barras('#pv-c-eva', { cats: me.map(mes), series: [{ n: 'Presupuesto', d: pres('eva'), tipo: 'ppto' }, { n: 'Real repetible', d: real('eva_rep'), tipo: 'real' }],
        }, { unidad: 'M', lineas: [{ n: 'Real con rentas', d: real('eva'), color: GRIS, punteada: true }] });
      G.marco('#pv-c-eva', { items: [{ n: 'Real repetible', c: G.C.real }, { n: 'Presupuesto', c: '#fff', k: 'cont' }, { n: 'Real con rentas de la macro', c: GRIS }], unidad: 'M', periodo: 'EJ27' });
    }

    pintarImp(); simular(); historial(); control();
  }

  /* ============================================================ CASH FLOW VIVO */
  async function vCaja(app, ctx) {
    estilos();
    const { encab, kpi, graf } = ctx;
    app.innerHTML = encab('Qué prevemos · Caja', 'Cash flow vivo: escenarios y sensibilidad',
      'La caja día por día con lo real de Clarion hasta ayer y la proyección hasta junio, actualizada todos los días hábiles. Encima, cuatro escenarios — base, pesimista, optimista y el propio de la Dirección — y cuánto mueve cada variable el saldo mínimo, el descubierto, la deuda y el EVA.') +
      '<div id="pc-sello"></div><div id="pc-cuerpo"><p class="cargando">Calculando escenarios…</p></div>';
    const cuerpo = $('#pc-cuerpo');
    let A, ES, SE, E0, metrica = 'saldo_min';
    const recargar = () => vCaja(app, ctx);
    try { [A, ES, E0] = await Promise.all([pedir(API + 'actualizaciones'), pedir(API + 'escenarios'), pedir(API + 'estado')]); }
    catch (e) { cuerpo.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message)}</div>`; return; }
    $('#pc-sello').innerHTML = sello(A, 'caja'); ligarSello($('#pc-sello'), recargar);
    const G = window.G, imps = E0.impulsores, esc4 = ES.escenarios, by = Object.fromEntries(esc4.map(e => [e.id, e]));
    const COL = { base: TINTA, pesimista: ROJO, optimista: VERDE, propio: AZUL };
    const dia = ES.diaria;
    cuerpo.innerHTML = `
      <p class="pv-nota">Sobre la versión vigente <b>v${ES.version.id}</b> · ${esc(ES.version.nombre)}. Los cambios rigen desde <b>${mes(ES.desde)}</b>. USD. <a href="#/vivo-flujo"><b>Flujo de bancos día por día →</b></a> (histórico, no se dio, firme, estimado, deuda y posición) · <a href="#/caja-unidades"><b>Caja por unidad: ¿financiar 9,1 M? →</b></a></p>
      <div class="kpis k4" id="pc-kpis"></div>
      <div class="graf" style="margin-top:10px"><h3>Saldo diario de caja y bancos por escenario</h3><p class="sub">Caja multiescala (real hasta ${fecha((dia || {}).ultimo_real)}) más la diferencia de fondos netos de cada escenario. Bajo cero es descubierto; bajo la línea roja, falta para la caja mínima.</p><div class="lienzo alto" id="pc-g-dia"></div><div class="fuente">Fuente: tesoreria/caja_multiescala (Clarion + proyección causal) y motor del presupuesto por escenario. La proyección base no supone renovar deuda.</div></div>
      <div class="seccion" style="margin-top:20px"><div class="graf"><h3>Los cuatro escenarios</h3><p class="sub">Cada escenario mueve todas sus variables a la vez. EJ27 (jul-26 a jun-27).</p><div class="pv-tabla" id="pc-tab"></div></div></div>
      <div class="rejilla r2">${graf('pc-g-eva', 'EVA por escenario', 'EJ27, medición oficial.', 'Fuente: motor del presupuesto.')}${graf('pc-g-deu', 'Deuda bancaria por escenario', 'Fin de cada mes; línea comprometida punteada.', 'Fuente: motor del presupuesto.')}</div>
      <div class="seccion" style="margin-top:26px"><div class="graf"><h3>Definir los escenarios</h3><p class="sub">Valor de cada variable en cada escenario (en % del nivel, puntos o días). El pesimista y el optimista también son el rango del tornado.</p><div class="pv-tabla" id="pc-def" style="max-height:none"></div><div id="pc-dmsg" class="pv-msg"></div></div></div>
      <div class="seccion"><div class="graf"><h3>Sensibilidad de cada variable</h3>
        <div class="pv-ctrl"><span class="pv-l">Medir en</span><span class="seg" id="pc-met">${[['saldo_min', 'Saldo mínimo diario'], ['descubierto_max', 'Descubierto máximo'], ['deuda_max', 'Deuda máxima'], ['eva', 'EVA']].map(([v, t]) => `<button data-v="${v}" class="${v === metrica ? 'act' : ''}">${t}</button>`).join('')}</span></div>
        <div id="pc-sen"><p class="cargando">Corriendo el motor por variable (unos segundos)…</p></div></div></div>`;
    const s = id => by[id] || {};
    const kd = (e) => e.diaria || {};
    $('#pc-kpis').innerHTML = ['base', 'pesimista', 'optimista', 'propio'].map(id => { const e = s(id), d = kd(e);
      return kpi(e.nombre || id, fm(d.saldo_min), `saldo mínimo ${fecha(d.fecha_min)} · descubierto ${d.descubierto_max > 0 ? fm(d.descubierto_max) + ' (' + d.dias_descubierto + ' días)' : 'no'} · EVA ${fm(e.resumen.eva)}`); }).join('');
    if (dia) {
      const ur = dia.ultimo_real;
      G.lineas('#pc-g-dia', { x: dia.dias, series: esc4.map(e => ({ n: e.nombre, d: (e.saldo_dia || []).map((v, i) => e.id === 'base' || dia.dias[i] > ur ? M(v) : null), color: COL[e.id], ancho: e.id === 'base' ? 2.4 : 1.7, punteada: e.id === 'propio' }))
        .concat([{ n: 'Caja mínima', d: dia.dias.map(() => M(dia.caja_minima)), color: ROJO, punteada: true, ancho: 1, sinEtiqueta: true }]) }, { unidad: 'M', cero: true, marcas: ur ? [{ x: ur, n: 'último real' }] : [] });
      G.marco('#pc-g-dia', { unidad: 'M', periodo: 'EJ27 día por día', items: esc4.map(e => ({ n: e.nombre, c: COL[e.id] })) });
    } else $('#pc-g-dia').innerHTML = `<div class="aviso">Caja diaria no disponible: ${esc(ES.diaria_error || '')}</div>`;
    const filas = [['Ventas', e => fm(e.resumen.ventas)], ['EBIT', e => fm(e.resumen.ebit)], ['Resultado neto', e => fm(e.resumen.resultado_neto)], ['EVA', e => fm(e.resumen.eva)],
      ['Deuda bancaria máxima', e => fm(e.resumen.deuda_max) + ' · ' + mes(e.resumen.mes_deuda_max)], ['Sobre la línea comprometida', e => e.resumen.exceso_linea_max > 1 ? fm(e.resumen.exceso_linea_max) + ' (' + e.resumen.meses_sobre_linea.map(mes).join(', ') + ')' : 'no'],
      ['Fondos netos a junio', e => fm(e.resumen.fondos_fin)], ['Saldo diario mínimo', e => fm(kd(e).saldo_min) + ' · ' + fecha(kd(e).fecha_min)], ['Descubierto máximo', e => kd(e).descubierto_max > 0 ? fm(kd(e).descubierto_max) : 'no'],
      ['Días en descubierto', e => kd(e).dias_descubierto], ['Días bajo la caja mínima', e => kd(e).dias_bajo_minimo], ['Faltante máximo para la caja mínima', e => fm(kd(e).faltante_minimo_max)], ['Saldo al 30/06', e => fm(kd(e).saldo_fin)],
      ['Definido por', e => e.id === 'base' ? 'la versión' : (e.usuario ? esc(e.usuario) + ' · ' + fecha(e.modificado) : 'valores de fábrica')]];
    $('#pc-tab').innerHTML = `<table class="pv-esc"><thead><tr><th></th>${esc4.map(e => `<th style="color:${COL[e.id]}">${esc(e.nombre)}</th>`).join('')}</tr></thead><tbody>` +
      filas.map(([n, f]) => `<tr><td>${n}</td>${esc4.map(e => `<td>${f(e)}</td>`).join('')}</tr>`).join('') + '</tbody></table>';
    G.barras('#pc-g-eva', { cats: esc4.map(e => e.nombre), series: [{ n: 'EVA', d: esc4.map(e => M(e.resumen.eva)), colores: esc4.map(e => COL[e.id]) }] }, { unidad: 'M' });
    G.marco('#pc-g-eva', { unidad: 'M', periodo: 'EJ27' });
    G.lineas('#pc-g-deu', { x: ES.meses.map(mes), series: esc4.map(e => ({ n: e.nombre, d: e.deuda_mes.map(M), color: COL[e.id], punteada: e.id === 'propio' })).concat([{ n: 'Línea', d: ES.meses.map(() => M(ES.linea)), color: GRIS, punteada: true, ancho: 1, sinEtiqueta: true }]) }, { unidad: 'M' });
    G.marco('#pc-g-deu', { unidad: 'M', periodo: 'EJ27, fin de mes' });
    const editables = ['pesimista', 'optimista', 'propio'];
    $('#pc-def').innerHTML = `<table class="pv-esc"><thead><tr><th>Variable</th><th>Unidad</th>${editables.map(id => `<th style="color:${COL[id]}">${esc(s(id).nombre)}</th>`).join('')}<th style="text-align:left">De dónde sale el rango</th></tr></thead><tbody>` +
      imps.map(i => `<tr><td>${esc(i.nombre)}</td><td>${UNI[i.unidad].replace('en ', '')}</td>${editables.map(id => { const x = (s(id).impulsores || {})[i.id] || 0; return `<td><input type="number" step="any" data-e="${id}" data-id="${i.id}" data-u="${i.unidad}" value="${+aHum(i.unidad, x).toFixed(3)}"></td>`; }).join('')}<td style="text-align:left;white-space:normal;font-size:11.5px;color:var(--gris)">${esc(i.fuente)}</td></tr>`).join('') +
      `<tr><td></td><td></td>${editables.map(id => `<td><button class="pv-btn sec" data-guardar="${id}">Guardar</button></td>`).join('')}<td></td></tr></tbody></table>`;
    $$('[data-guardar]', $('#pc-def')).forEach(b => b.onclick = async () => {
      const id = b.dataset.guardar, imp = {};
      $$(`input[data-e="${id}"]`, $('#pc-def')).forEach(inp => { const v = parseFloat(String(inp.value).replace(',', '.')); if (isFinite(v) && v !== 0) imp[inp.dataset.id] = deHum(inp.dataset.u, v); });
      const msg = $('#pc-dmsg'); msg.className = 'pv-msg'; msg.textContent = 'Guardando…';
      try { await post(API + 'escenarios', { id, impulsores: imp }); msg.className = 'pv-msg ok'; msg.textContent = 'Escenario ' + id + ' guardado. Recalculando…'; setTimeout(recargar, 300); }
      catch (e) { msg.className = 'pv-msg err'; msg.textContent = e.message; }
    });

    try { SE = await pedir(API + 'sensibilidad'); } catch (e) { $('#pc-sen').innerHTML = `<div class="aviso">No se pudo calcular la sensibilidad: ${esc(e.message)}</div>`; return; }
    const NOMM = { saldo_min: 'Saldo mínimo diario', descubierto_max: 'Descubierto máximo', deuda_max: 'Deuda bancaria máxima', eva: 'EVA EJ27' };
    const BUENO = { saldo_min: 1, descubierto_max: -1, deuda_max: -1, eva: 1 };
    function pintarSen() {
      const b0 = SE.base[metrica];
      const t = SE.tornado.slice().sort((x, y) => Math.abs(y.en_optimista[metrica] - y.en_pesimista[metrica]) - Math.abs(x.en_optimista[metrica] - x.en_pesimista[metrica]));
      $('#pc-sen').innerHTML = `<p class="pv-nota">Base: <b>${NOMM[metrica]} ${fm(b0)}</b>. Tornado: cada variable sola, de su valor pesimista a su optimista (el resto como en la versión). Araña: cada variable de −20 % a +20 % de su nivel. ${esc(SE.metodo)}</p>
        <div class="rejilla r2">${graf('pc-g-tor', 'Tornado: ' + NOMM[metrica], 'Cambio contra la base, en M USD. Rojo: valor pesimista; verde: optimista.', 'Fuente: motor del presupuesto, una corrida por variable y extremo.', 'alto')}
        ${graf('pc-g-ara', 'Araña: ' + NOMM[metrica], 'Nivel de la métrica cuando cada variable se mueve un % de su nivel. Las seis que más mueven.', 'Fuente: motor del presupuesto, siete puntos por variable.', 'alto')}</div>
        <div class="pv-tabla"><table class="t"><thead><tr><th>Variable</th><th>Nivel</th><th>Pesimista</th><th>Optimista</th><th>EVA pes.</th><th>EVA opt.</th><th>Saldo mín. pes.</th><th>Saldo mín. opt.</th><th>Descubierto pes.</th><th>Descubierto opt.</th><th>Deuda máx. pes.</th><th>Deuda máx. opt.</th></tr></thead><tbody>` +
        t.map(x => { const n = (SE.niveles || {})[x.id], a = x.en_pesimista, o = x.en_optimista; return `<tr><td>${esc(x.nombre)}</td><td>${fNivel(x.id, x.unidad, n)}</td><td>${fImp(x.unidad, x.pesimista)}</td><td>${fImp(x.unidad, x.optimista)}</td><td>${fm(a.eva)}</td><td>${fm(o.eva)}</td><td>${fm(a.saldo_min)}</td><td>${fm(o.saldo_min)}</td><td>${fm(a.descubierto_max)}</td><td>${fm(o.descubierto_max)}</td><td>${fm(a.deuda_max)}</td><td>${fm(o.deuda_max)}</td></tr>`; }).join('') + '</tbody></table></div>';
      G.barras('#pc-g-tor', { cats: t.map(x => x.nombre), series: [
        { n: 'Pesimista', d: t.map(x => M(x.en_pesimista[metrica] - b0)), color: ROJO, apilado: true, tips: t.map(x => G.tTip(x.nombre + ' · pesimista ' + fImp(x.unidad, x.pesimista), [[NOMM[metrica], fm(x.en_pesimista[metrica])], ['contra la base', fs(x.en_pesimista[metrica] - b0)]])) },
        { n: 'Optimista', d: t.map(x => M(x.en_optimista[metrica] - b0)), color: VERDE, apilado: true, tips: t.map(x => G.tTip(x.nombre + ' · optimista ' + fImp(x.unidad, x.optimista), [[NOMM[metrica], fm(x.en_optimista[metrica])], ['contra la base', fs(x.en_optimista[metrica] - b0)]])) }] },
        { unidad: 'M', horizontal: true, etiq: 210, etiquetas: false });
      G.marco('#pc-g-tor', { unidad: 'M', medida: 'cambio contra la base', periodo: 'EJ27', items: [{ n: 'Pesimista', c: ROJO }, { n: 'Optimista', c: VERDE }] });
      const ara = SE.arana.slice().sort((x, y) => { const r = a => Math.max(...a.puntos.map(p => p[metrica])) - Math.min(...a.puntos.map(p => p[metrica])); return r(y) - r(x); }).slice(0, 6);
      G.lineas('#pc-g-ara', { x: SE.pasos.map(p => (p > 0 ? '+' : p < 0 ? '−' : '') + nf(Math.abs(p) * 100, 0) + ' %'), series: ara.map((a, i) => ({ n: a.nombre.replace(/ \(.*\)/, ''), d: a.puntos.map(p => M(p[metrica])), color: G.C.s[i % 8] })) }, { unidad: 'M', etiquetas: false });
      G.marco('#pc-g-ara', { unidad: 'M', medida: NOMM[metrica], periodo: 'EJ27', items: ara.map((a, i) => ({ n: a.nombre.replace(/ \(.*\)/, ''), c: G.C.s[i % 8] })) });
    }
    $$('#pc-met button').forEach(b => b.onclick = () => { $$('#pc-met button').forEach(x => x.classList.toggle('act', x === b)); metrica = b.dataset.v; pintarSen(); });
    pintarSen();
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['vivo-presupuesto', 'Presupuesto vivo: editar y versiones', (app, ctx) => vPresupuesto(app, ctx)]);
  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['vivo-caja', 'Cash flow vivo: escenarios y sensibilidad', (app, ctx) => vCaja(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Presupuesto', [['vivo-presupuesto', 'Presupuesto vivo: editar y versiones']]]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Caja', [['vivo-caja', 'Cash flow vivo: escenarios y sensibilidad']]]);
})();
