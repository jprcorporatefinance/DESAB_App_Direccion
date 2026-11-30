/* Tablero de la Dirección · Plan óptimo contra real, día por día (#/seguimiento), 29/11/2026.
   La meta principal (presupuesto EJ27 optimizado, recalculado con la vara vigente) línea por línea, llevada a cualquier día con la
   estacionalidad medida; lo real del mayor hasta ese día; la proyección del cierre del mes; semáforos, brecha en EVA, la medida y su
   responsable; la decisión de ratificar o ajustar; la historia de la proyección dentro del mes. Drill: línea → entidad → cuenta → asientos.
   Datos: /api/pentagono/seguimiento (pentagono/seguimiento.py). Gráficos con G.* (botón del CFO). Registro: RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const fm = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + (Math.abs(v) < 5000 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, 2) + ' M');
  const fs = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + (Math.abs(v) < 5000 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, 2) + ' M');
  const fp = v => v == null || !isFinite(v) ? '–' : nf(v * 100, 0) + ' %';
  const fecha = s => { if (!s) return '–'; const d = s.slice(0, 10).split('-'); return d[2] + '/' + d[1] + '/' + d[0]; };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const M = v => v == null || !isFinite(v) ? null : v / 1e6;
  const SEM = { verde: '#2B8A3E', ambar: '#E0A100', rojo: '#C8102E' };
  const pt = s => `<span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${SEM[s] || '#8C8C8C'}" title="${s}"></span>`;

  function estilos() {
    if ($('#sg-estilos')) return;
    const s = document.createElement('style'); s.id = 'sg-estilos';
    s.textContent = `.sg-ctrl{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;font-size:12.5px;margin:8px 0}
.sg-ctrl input[type=date]{font:500 13px var(--sans);padding:4px 6px;border:1px solid var(--tinta)}
.sg-l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600}
.sg-sello{font-size:12px;color:var(--tinta2);border-top:1px solid var(--grilla);border-bottom:1px solid var(--grilla);padding:7px 0;margin:6px 0 12px;line-height:1.55}
.sg-dec{border-left:4px solid var(--roja,#E3120B);padding:10px 16px;background:#FBFAF7;font-size:15px;line-height:1.55;margin:10px 0}
.sg-t tr.clic{cursor:pointer} .sg-t td.izq{text-align:left;white-space:normal} .sg-t td:first-child{min-width:240px} .sg-t td:last-child{min-width:260px}`;
    document.head.appendChild(s);
  }

  async function vista(app, ctx) {
    estilos();
    const { encab, kpi, graf, D, nivelAsientos, api } = ctx;
    const ayer = new Date(Date.now() - 864e5).toISOString().slice(0, 10);
    let f0 = ayer;
    app.innerHTML = encab('Control y cierre · Plan contra real', 'El plan óptimo contra lo real, día por día',
      'La meta del ejercicio línea por línea, llevada a cualquier día del mes con la estacionalidad medida, contra lo que dice el mayor hasta ese día. Con la proyección del cierre del mes, el semáforo de cada línea, la brecha en EVA, la medida que la mueve y su responsable: para saber el día 10 si el mes va a cerrar debajo de la meta, y ratificar el rumbo o ajustar a tiempo.') +
      `<div class="sg-ctrl"><span class="sg-l">Posición al</span><input type="date" id="sg-f" value="${f0}" max="${ayer}"><button class="pv-btn sec" id="sg-ir">Ver</button><button class="pv-btn sec" id="sg-foto" title="Guarda la posición de este día en la historia">Guardar la foto de este día</button>
        <a href="#/m/metas" style="font-size:12.5px">Pantalla anterior de metas (por mes cerrado) →</a></div><div id="sg-c"><p class="cargando">Leyendo el mayor del mes…</p></div>`;
    $('#sg-ir').onclick = () => { f0 = $('#sg-f').value || ayer; cargar(); };
    $('#sg-foto').onclick = () => { cargar(true); };

    async function cargar(guardar) {
      const c = $('#sg-c'); c.style.opacity = .5;
      let P; try { P = await api('/api/pentagono/seguimiento?fecha=' + f0 + (guardar ? '&guardar=1' : '')); } catch (e) { c.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message)}</div>`; c.style.opacity = 1; return; }
      c.style.opacity = 1;
      pintar(c, P);
    }

    function pintar(c, P) {
      const T = P.totales, L = P.lineas;
      const dec = P.decision;
      c.innerHTML = `<div class="sg-sello">Meta: <b>${esc(P.meta.nombre)}</b> (versión ${P.version.id}), recalculada con la vara vigente: WACC ${nf(P.vara.wacc * 100, 2)} % (fuentes con costo ${nf(P.vara.wacc_cc * 100, 2)} %). Mes ${esc(P.mes)}: transcurrido el ${fp(P.curva.frac_habiles)} de los días hábiles; la meta se lleva al día con la curva de ${esc(P.curva.fuente)}${P.curva.lineal.length ? ' (sin historia, lineal: ' + esc(P.curva.lineal.join(', ')) + ')' : ''}. Real: mayor y facturas de Clarion hasta el ${fecha(P.fecha)}.</div>
        <div class="sg-dec"><b>${dec.ajustar ? 'Ajustar' : 'Ratificar el rumbo'}.</b> ${esc(dec.texto.replace(/^Ajustar: /, ''))}<br><span style="font-size:12.5px;color:var(--gris)">${esc(dec.regla)} EVA del ejercicio: meta ${fm(T.eva_meta_ejercicio)}; con la brecha de este mes ${fm(T.eva_ejercicio_con_este_mes)}; si la brecha se repitiera los ${T.meses_que_faltan} meses que faltan, ${fm(T.eva_ejercicio_si_se_repite)} (extrapolación, no pronóstico).</span></div>
        <div class="kpis k6">
          ${kpi('Venta a la fecha', fm(T.ventas_real_a_fecha), `meta a la fecha ${fm(T.ventas_meta_a_fecha)} · ${fp(T.ventas_real_a_fecha / T.ventas_meta_a_fecha)}`, T.ventas_real_a_fecha >= T.ventas_meta_a_fecha * .97 ? 'ok' : 'no')}
          ${kpi('Venta al cierre del mes', fm(T.ventas_proy_cierre), `al ritmo de hoy · meta ${fm(T.ventas_meta_mes)}`, T.ventas_proy_cierre >= T.ventas_meta_mes * .97 ? 'ok' : 'no')}
          ${kpi('EBIT a la fecha', fm(T.ebit_real_a_fecha), `meta a la fecha ${fm(T.ebit_meta_a_fecha)}`, T.ebit_real_a_fecha >= T.ebit_meta_a_fecha ? 'ok' : 'no')}
          ${kpi('EBIT al cierre del mes', fm(T.ebit_proy_cierre), `al ritmo de hoy · si el resto sale como el plan ${fm(T.ebit_proy_plan)} · meta ${fm(T.ebit_meta_mes)}`, T.ebit_proy_cierre >= T.ebit_meta_mes ? 'ok' : 'no')}
          ${kpi('EVA del mes proyectado', fm(T.eva_proy_cierre), `meta ${fm(T.eva_meta_mes)} · brecha ${fs(T.eva_brecha_mes)}`, T.eva_brecha_mes >= -0.05e6 ? 'ok' : 'no')}
          ${kpi('EVA del ejercicio', fm(T.eva_ejercicio_con_este_mes), `meta ${fm(T.eva_meta_ejercicio)} · con la brecha de este mes`)}
        </div>
        <div class="rejilla r2" style="margin-top:12px">${graf('sg-cas', 'De la meta del EBIT del mes al cierre proyectado', 'Brecha de cada línea al cierre (al ritmo de hoy). Tocá una barra para abrir la línea.', 'Fuente: meta (motor del presupuesto) y mayor de Clarion.', 'alto')}
          ${graf('sg-ac', 'Meta acumulada contra real dentro del mes', 'La meta sigue la estacionalidad diaria medida; lo real, el mayor día por día.', 'Fuente: mayor y facturas de Clarion; curva de los dos años anteriores.', 'alto')}</div>
        <div class="fb-ctrl"><span class="sg-l">Serie</span><span class="seg" id="sg-ac-s">${[['ventas_insumos', 'Venta de insumos'], ['ventas_comb', 'Combustibles'], ['ventas_granos', 'Granos'], ['gastos', 'Estructura']].map(([v, t], i) => `<button data-v="${v}" class="${i === 0 ? 'act' : ''}">${t}</button>`).join('')}</span></div>
        <div class="rejilla r2" style="margin-top:12px">${graf('sg-bar', 'Cada línea: meta a la fecha contra real', 'Presupuesto con contorno; real lleno.', 'Fuente: meta y mayor de Clarion.', 'alto')}
          ${graf('sg-his', 'Cómo fue cambiando la proyección del cierre del mes', 'EBIT y EVA proyectados al cierre, con la foto de cada día.', 'Fuente: fotos diarias del seguimiento (los días anteriores al 29/11 reconstruidos con el mayor de hoy).', 'alto')}</div>
        <div class="seccion" style="margin-top:20px"><div class="graf"><h3>Línea por línea</h3><p class="sub">Semáforo a la fecha y al cierre (verde dentro de ±3 %, ámbar hasta −8 %, rojo más). La brecha en EVA = brecha de EBIT al cierre × (1 − t). Tocá una línea para ver entidades, cuentas y asientos.</p>
          <div class="tabla-env"><table class="t sg-t"><thead><tr><th>Línea</th><th>Meta del mes</th><th>Meta a la fecha</th><th>Real a la fecha</th><th>Cumplimiento</th><th>Cierre al ritmo</th><th>Cierre si sigue el plan</th><th>Brecha al cierre</th><th>Brecha en EVA</th><th>Fecha</th><th>Cierre</th><th style="text-align:left">Medida y responsable</th></tr></thead><tbody>` +
          ['Venta', 'Margen', 'Estructura', 'Informativo'].map(b => `<tr class="grupo"><td colspan="12"><b>${b}</b></td></tr>` + L.filter(f => f.bloque === b).map(f => `<tr class="clic" data-id="${f.id}"><td class="izq">${esc(f.nombre)}${f.nota ? `<br><span style="font-size:11px;color:var(--gris)">${esc(f.nota)}</span>` : ''}</td><td>${fm(f.meta_mes)}</td><td>${fm(f.meta_a_fecha)}</td><td><b>${fm(f.real_a_fecha)}</b></td><td>${f.cumplimiento == null ? '–' : fp(f.cumplimiento)}</td><td>${fm(f.proy_ritmo)}</td><td>${fm(f.proy_plan)}</td><td style="color:${f.brecha_cierre < 0 ? '#C8102E' : '#2B8A3E'}">${fs(f.brecha_cierre)}</td><td>${f.eva_brecha_cierre == null ? '–' : fs(f.eva_brecha_cierre)}</td><td>${pt(f.sem_fecha)}</td><td>${pt(f.sem_cierre)}</td><td class="izq" style="font-size:11.5px">${esc(f.medida)}<br><span style="color:var(--gris)">${esc(f.responsable)}</span></td></tr>`).join('')).join('') +
          `<tr style="border-top:2px solid #121212;font-weight:700"><td class="izq">EBIT</td><td>${fm(T.ebit_meta_mes)}</td><td>${fm(T.ebit_meta_a_fecha)}</td><td>${fm(T.ebit_real_a_fecha)}</td><td></td><td>${fm(T.ebit_proy_cierre)}</td><td>${fm(T.ebit_proy_plan)}</td><td>${fs(T.ebit_proy_cierre - T.ebit_meta_mes)}</td><td>${fs(T.eva_brecha_mes)}</td><td></td><td></td><td class="izq" style="font-size:11.5px;font-weight:400">incluye amortizaciones y lo no asignado (meta ${fm(T.resto_meta_mes)}), que siguen el plan</td></tr></tbody></table></div></div></div>
        <details class="graf"><summary style="cursor:pointer;font:700 14px var(--sans)">Método</summary><p style="font-size:12.5px;line-height:1.55;white-space:pre-wrap">${esc(P.metodo)}</p></details>`;
      const G = window.G;
      // cascada
      const le = L.filter(f => !['Venta', 'Informativo'].includes(f.bloque));
      const pasos = [{ n: 'Meta EBIT', v: M(T.ebit_meta_mes), total: true }].concat(le.map(f => ({ n: f.nombre.replace('Estructura de ', 'Estr. ').replace('Margen bruto de ', 'Margen '), v: M(f.brecha_cierre), id: f.id,
        tip: G.tTip(f.nombre, [['Meta del mes', fm(f.meta_mes)], ['Cierre al ritmo de hoy', fm(f.proy_ritmo)], ['Brecha', fs(f.brecha_cierre)], ['Brecha en EVA', fs(f.eva_brecha_cierre)], ['Real a la fecha', fm(f.real_a_fecha)]], f.medida + ' · ' + f.responsable) })))
        .concat([{ n: 'Resto', v: M(T.ebit_proy_cierre - T.ebit_meta_mes - le.reduce((a, f) => a + f.brecha_cierre, 0)) }, { n: 'Cierre proyectado', v: M(T.ebit_proy_cierre), total: true }]);
      const cc = G.cascada('#sg-cas', pasos, { unidad: 'M', rot: 35 });
      G.marco('#sg-cas', { medida: 'EBIT del mes', unidad: 'M', periodo: P.mes });
      const chC = echarts.getInstanceByDom($('#sg-cas')); if (chC) chC.on('click', p => { const x = pasos[p.dataIndex]; if (x && x.id) abrir(L.find(f => f.id === x.id)); });
      // acumulado
      const pintaAc = g => { const A = P.acumulado, s = A.series[g]; if (!s) return;
        G.lineas('#sg-ac', { x: A.dias, series: [{ n: 'Meta acumulada', d: s.meta_acum.map(M), color: '#8C8C8C', punteada: true }, { n: 'Real acumulado', d: s.real_acum.map(M), color: '#1F4E79' }] }, { unidad: 'M', marcas: [{ x: P.fecha, n: 'posición' }] });
        G.marco('#sg-ac', { medida: s.nombre, unidad: 'M', periodo: A.mes + ' · meta del mes ' + fm(s.meta_mes) }); };
      pintaAc('ventas_insumos');
      $$('#sg-ac-s button').forEach(b => b.onclick = () => { $$('#sg-ac-s button').forEach(x => x.classList.toggle('act', x === b)); pintaAc(b.dataset.v); });
      // barras por línea
      const lb = L.filter(f => f.bloque !== 'Informativo');
      G.barras('#sg-bar', { cats: lb.map(f => f.nombre.replace('Venta de insumos · ', 'Venta ').replace('Margen bruto de ', 'Margen ').replace('Estructura de ', 'Estr. ')), series: [
        { n: 'Meta a la fecha', d: lb.map(f => M(f.meta_a_fecha)), tipo: 'ppto' }, { n: 'Real a la fecha', d: lb.map(f => M(f.real_a_fecha)), tipo: 'real', colores: lb.map(f => SEM[f.sem_fecha]) }] }, { unidad: 'M', horizontal: true, etiq: 170 });
      G.marco('#sg-bar', { unidad: 'M', periodo: 'al ' + fecha(P.fecha), items: [{ n: 'Meta a la fecha', c: '#fff', k: 'cont' }, { n: 'Real (color del semáforo)', c: '#1F4E79' }] });
      const chB = echarts.getInstanceByDom($('#sg-bar')); if (chB) chB.on('click', p => abrir(lb[p.dataIndex]));
      // historia
      const H = P.historia || [];
      if (H.length) {
        G.lineas('#sg-his', { x: H.map(h => h.fecha), series: [{ n: 'EBIT al cierre (proyectado)', d: H.map(h => M(h.totales.ebit_proy_cierre)), color: '#1F4E79' }, { n: 'EVA al cierre (proyectado)', d: H.map(h => M(h.totales.eva_proy_cierre)), color: '#2B8A3E' },
          { n: 'Meta EBIT', d: H.map(h => M(h.totales.ebit_meta_mes)), color: '#8C8C8C', punteada: true }, { n: 'Meta EVA', d: H.map(h => M(h.totales.eva_meta_mes)), color: '#9CC9A6', punteada: true }] }, { unidad: 'M', cero: true });
        G.marco('#sg-his', { unidad: 'M', periodo: P.mes + ' · ' + H.length + ' fotos' });
      } else $('#sg-his').innerHTML = '<p class="nota">Todavía no hay fotos de este mes.</p>';
      $$('.sg-t tr.clic').forEach(tr => tr.onclick = () => abrir(L.find(f => f.id === tr.dataset.id)));

      function abrir(f) {
        if (!f) return;
        const d0 = P.mes + '-01';
        D.abrir(f.nombre, async el => {
          const ents = Object.keys(Object.assign({}, f.por_entidad, f.meta_por_entidad)).map(e => ({ e, r: f.por_entidad[e] || 0, m: f.meta_por_entidad[e] || 0 })).sort((a, b) => Math.abs(b.r) - Math.abs(a.r));
          el.innerHTML = `<p class="nota">${esc(P.mes)} hasta el ${fecha(P.fecha)} · meta del mes por entidad (la meta del mes completo, no prorrateada) contra real a la fecha. ${esc(f.medida)} · ${esc(f.responsable)}${f.nota ? ' · ' + esc(f.nota) : ''}</p>
            <div class="tabla-env"><table class="t"><thead><tr><th style="text-align:left">Entidad</th><th>Meta del mes</th><th>Real a la fecha</th></tr></thead><tbody>${ents.map(x => `<tr><td style="text-align:left">${esc(x.e)}</td><td>${fm(x.m)}</td><td>${fm(x.r)}</td></tr>`).join('')}</tbody></table></div>
            <h3 style="font:700 14px var(--sans);margin:12px 0 4px">Cuentas (tocá una para ver los asientos del mes)</h3>
            ${(f.cuentas || []).length ? `<div class="tabla-env"><table class="t"><thead><tr><th>Cuenta</th><th style="text-align:left">Detalle</th><th>Real a la fecha</th></tr></thead><tbody>${f.cuentas.map(x => `<tr class="clic" data-cta="${esc(x.cuenta)}"><td>${esc(x.cuenta)}</td><td style="text-align:left">${esc(x.detalle)}</td><td>${fm(x.usd)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="nota">La venta y el costo de insumos salen de las facturas (no de cuentas): abrilas desde Clientes o el explorador.</p>'}`;
          $$('tr[data-cta]', el).forEach(tr => tr.onclick = () => D.abrir(f.nombre + ' · ' + tr.dataset.cta, nivelAsientos(tr.dataset.cta, P.mes, P.mes, tr.dataset.cta)));
        });
      }
    }
    cargar();
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['seguimiento', 'Plan óptimo contra real, día por día', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-control', 'Plan contra real', [['seguimiento', 'Plan óptimo contra real, día por día']]]);
})();
