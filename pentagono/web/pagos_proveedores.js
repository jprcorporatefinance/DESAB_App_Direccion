/* Tablero de la Dirección · ¿Se pagó bien o se pagó mal? (#/pagos-proveedores), 27/11/2026.
   Cada pago a proveedores con su efecto financiero (anticipar, atrasar, plan elegido, descuentos, punitorios, rebates condicionados)
   y el económico de lo que se compró (margen del kardex y rebates). Rinde / neutro / resta, con la frase de por qué.
   Drill: proveedor → plan → pago (orden de pago) → factura y asiento.
   Datos: /api/pentagono/pagos-proveedores (tesoreria/pago_proveedores.py). Gráficos G.* (graf.js). Registro: RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d }).replace('-', '−');
  const fu = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + (Math.abs(v) >= 1e6 ? nf(Math.abs(v) / 1e6, 2) + ' M' : Math.abs(v) >= 1e3 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v)));
  const fs = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : '') + fu(v);
  const fp = (v, d = 1) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %';
  const fd = v => v == null || !isFinite(v) ? '–' : nf(v) + ' d';
  const fecha = s => s ? s.slice(8, 10) + '/' + s.slice(5, 7) + '/' + s.slice(0, 4) : '–';
  const mesTxt = ym => ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'][+ym.slice(5, 7) - 1] + ' ' + ym.slice(2, 4);
  const C = { rinde: '#2B8A3E', neutro: '#8C8C8C', resta: '#C8102E', azul: '#1F4E79', celeste: '#7FA7CC', ambar: '#D9822B', tinta: '#121212' };
  const CL = { rinde: 'Rinde', neutro: 'Neutro', resta: 'Resta' };
  const sgn = v => v > 0 ? 'pos' : v < 0 ? 'neg' : '';
  const LS = k => { try { return localStorage.getItem('pp-' + k); } catch (e) { return null; } };
  const LSg = (k, v) => { try { localStorage.setItem('pp-' + k, v); } catch (e) { } };
  const URL0 = '/api/pentagono/pagos-proveedores';

  function estilos() {
    if ($('#pp-estilos')) return;
    const s = document.createElement('style'); s.id = 'pp-estilos';
    s.textContent = `
.pp-ctrl{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;font-size:12.5px;margin:8px 0}
.pp-l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600}
.pp-sello{font-size:12.5px;color:var(--tinta2);border-top:1px solid var(--grilla);border-bottom:1px solid var(--grilla);padding:7px 0;margin:6px 0 12px;line-height:1.6}
.pp-c{display:inline-block;font:600 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;padding:2px 7px;border:1px solid currentColor}
.pp-c.rinde{color:${C.rinde}} .pp-c.neutro{color:${C.neutro}} .pp-c.resta{color:${C.resta}}
.pp-dos{display:grid;grid-template-columns:1fr 1fr;gap:28px}
.pp-tres{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}
@media(max-width:1000px){.pp-dos,.pp-tres{grid-template-columns:1fr}}
.pp-caja{border-top:2px solid var(--tinta);padding-top:10px}
.pp-caja h3{font:700 15px var(--sans);margin:0 0 6px}
.pp-caja p{font-size:13px;line-height:1.55;margin:4px 0}
.pp-reco{border-left:4px solid var(--roja,#E3120B);padding:10px 16px;background:#FBFAF7;font-size:14.5px;line-height:1.6;margin:10px 0}
.pp-reco b{font-weight:700}
.pp-caso{border-bottom:1px solid var(--grilla);padding:8px 0;font-size:12.5px;line-height:1.5;cursor:pointer}
.pp-caso:hover{background:var(--tinte,#F6F4EF)}
.pp-caso .t{display:flex;justify-content:space-between;gap:10px;font-weight:600}
.pp-caso .p{color:var(--tinta2)}
table.t td.pq{white-space:normal;text-align:left;min-width:260px;max-width:460px;font-size:12px;color:var(--tinta2)}
.pp-sup input{width:84px;font:500 12.5px var(--mono,monospace);padding:3px 5px;border:1px solid var(--regla);text-align:right}
.pp-sup td{vertical-align:middle}
.pp-btn{font:600 12.5px var(--sans);border:1px solid var(--tinta);background:#fff;padding:5px 12px;cursor:pointer}
.pp-btn:hover{background:var(--tinta);color:#fff}
.pp-econ{font-size:14px;line-height:1.6;max-width:920px}
.pp-mini{font-size:11.5px;color:var(--gris)}
`;
    document.head.appendChild(s);
  }

  async function vista(app, ctx) {
    estilos();
    const { encab, kpi, S, api, D } = ctx;
    const G = window.G;
    let modo = LS('modo') || '12', sim = {}, ver = LS('ver') || '40';
    const per = () => {
      const h = S.mes;
      if (modo === 'hor') return { desde: ctx.desdeHor(), hasta: h, txt: ctx.horTxt() };
      return { desde: ctx.sumaMes(h, -11), hasta: h, txt: '12 meses a ' + G.F.mesL(h) };
    };
    const qs = extra => { const p = per(); const u = new URLSearchParams({ desde: p.desde, hasta: p.hasta });
      Object.entries(sim).forEach(([k, v]) => u.set('s_' + k, v)); Object.entries(extra || {}).forEach(([k, v]) => v != null && u.set(k, v)); return URL0 + '?' + u; };

    app.innerHTML = encab('Por qué pasó · Proveedores y stock', '¿Se pagó bien o se pagó mal?',
      'Los proveedores son la salida de caja más grande. Cada pago, contra su vencimiento y su plan: lo que costó anticipar, lo que rindió atrasar, lo que se ganó o perdió en descuentos, punitorios y rebates condicionados, y si el plan del proveedor era más caro o más barato que los bancos. Al lado, lo que dejó lo comprado cuando se vendió.') +
      `<div class="pp-ctrl"><span class="pp-l">Período</span><span class="seg" id="pp-modo">${[['12', '12 meses al mes elegido'], ['hor', 'Lo que dice «Ver»']].map(([v, t]) => `<button data-v="${v}" class="${v === modo ? 'act' : ''}">${t}</button>`).join('')}</span>
        <button class="pp-btn" id="pp-act" title="Vuelve a leer la réplica de Clarion y el kardex (un minuto)">Actualizar desde el ERP</button><span class="pp-mini" id="pp-act-e"></span></div>
       <div id="pp-cuerpo"><p class="cargando">Midiendo cada pago contra su vencimiento y su plan…</p></div>`;
    $$('#pp-modo button').forEach(b => b.onclick = () => { $$('#pp-modo button').forEach(x => x.classList.toggle('act', x === b)); modo = b.dataset.v; LSg('modo', modo); cargar(); });
    $('#pp-act').onclick = async () => {
      try { await api(URL0 + '/actualizar', { method: 'POST' }); } catch (e) { $('#pp-act-e').textContent = e.message; return; }
      const t = setInterval(async () => {
        let e; try { e = await api(URL0 + '/estado'); } catch (x) { return; }
        const st = e.estado || {};
        $('#pp-act-e').textContent = st.corriendo ? (st.paso || 'leyendo…') : st.error ? 'Error: ' + st.error : 'Listo: datos del ' + fecha(e.generado);
        if (!st.corriendo) { clearInterval(t); if (!st.error) cargar(); }
      }, 2500);
    };

    async function cargar() {
      const cuerpo = $('#pp-cuerpo'); if (!cuerpo) return;
      cuerpo.style.opacity = .55;
      let R; try { R = await api(qs()); } catch (e) { cuerpo.style.opacity = 1; cuerpo.innerHTML = `<div class="aviso">No se pudo medir: ${esc(e.message)}</div>`; return; }
      cuerpo.style.opacity = 1;
      pintar(cuerpo, R);
    }

    function pintar(cuerpo, R) {
      const T = R.total, p = per();
      if (!T) { cuerpo.innerHTML = `<div class="aviso">${esc(R.aviso || 'Sin pagos en el período.')}</div>`; return; }
      const sup = R.supuestos, ta = R.tasas, cl = T.clases, ET = T['en término'], AN = T.anticipado, TA = T.tarde;
      const perTxt = `${mesTxt(R.desde)} a ${mesTxt(R.hasta)}`;
      cuerpo.innerHTML = `
        <div class="pp-sello"><b>${esc(perTxt)}</b> · ${nf(T.n)} aplicaciones de órdenes de pago a facturas · rendimiento de la caja <b>${fp(ta.caja, 1)}</b> · bancos <b>${fp(ta.alternativa, 2)}</b> · rebate de Corteva condicionado al pago en término <b>${fp(ta.rebate_cobranza, 2)}</b> de lo pagado (calibrado) · banda de neutro ±${fp(sup.banda.v, 2)} · datos del ERP del ${fecha(R.generado)}.${Object.keys(sim).length ? ' <b style="color:#C8102E">Con supuestos simulados.</b>' : ''}</div>
        <div class="kpis k6">
          ${kpi('Pagado a proveedores', 'USD ' + fu(T.usd), `${nf(cl.rinde.n + cl.neutro.n + cl.resta.n)} órdenes de pago`)}
          ${kpi('En término', fp(ET.pct, 0), `USD ${fu(ET.usd)} · ±${nf(sup.tolerancia_dias.v)} días del vencimiento`)}
          ${kpi('Anticipado', fp(AN.pct, 0), `USD ${fu(AN.usd)} · ${nf(AN.dias)} días antes en promedio`, AN.pct > 0.3 ? 'av' : '')}
          ${kpi('Tarde', fp(TA.pct, 0), `USD ${fu(TA.usd)} · ${nf(TA.dias)} días de atraso en promedio`, TA.pct > 0.25 ? 'av' : '')}
          ${kpi('Valor de la forma de pagar', 'USD ' + fs(T.valor_decision), `${fp(T.pct_valor, 2)} de lo pagado · momento ${fs(T.momento)} · plan ${fs(T.plan)}`, T.valor_decision < 0 ? 'no' : 'ok')}
          ${kpi('Rebates perdidos por pagar tarde', 'USD ' + fu(-T.rebate_perdido), `Corteva, al ${fp(ta.rebate_cobranza, 2)} de lo pagado tarde`, T.rebate_perdido < -1000 ? 'no' : 'ok')}
        </div>
        <div class="kpis k3" style="margin-top:0">
          ${['rinde', 'neutro', 'resta'].map(c => kpi(`<span class="pp-c ${c}">${CL[c]}</span>`, nf(cl[c].n) + ' pagos', `USD ${fu(cl[c].usd)} pagados · ${fs(cl[c].valor)} de valor`)).join('')}
        </div>
        <div class="pp-dos" style="margin-top:18px">
          <div class="graf"><h3>Lo que dejó la forma de pagar</h3><p class="sub">Contra pagar justo al vencimiento y con la financiación de los bancos. Tocá un escalón para ver qué proveedores lo explican.</p><div class="lienzo alto" id="pp-casc"></div>
            <div class="fuente">Rendimiento de la caja: ${esc(sup.tasa_caja.fuente)}. Tasas de los planes: ${esc(R.fuentes.tasas_plan)}. USD.</div></div>
          <div class="graf"><h3>Mapa de proveedores</h3><p class="sub">Días de pago contra el vencimiento (izquierda: antes; derecha: tarde) y valor que creó o destruyó la forma de pagar; el tamaño es lo pagado. Tocá un círculo para abrirlo.</p><div class="lienzo alto" id="pp-mapa"></div>
            <div class="fuente">Los 60 proveedores con más pagos del período. Verde rinde, gris neutro, rojo resta.</div></div>
        </div>
        <div class="seccion" style="margin-top:6px"><div class="graf"><h3>Cuánto se pagó cada mes y cuándo</h3><p class="sub">Pagado por mes según el vencimiento (anticipado, en término, tarde) y, en la línea, el valor de la forma de pagar de ese mes.</p><div class="lienzo" id="pp-mes"></div>
          <div class="fuente">Fecha de pago = fecha de la orden de pago. USD.</div></div></div>
        <div class="seccion"><div class="pp-caja"><h3>Lo que dejó lo comprado</h3><div class="pp-econ" id="pp-econ"></div></div></div>
        <div class="seccion"><div class="graf"><h3>Por proveedor</h3><p class="sub">Ordenado por lo pagado. Momento = anticipar, atrasar, descuentos, punitorios y rebates; plan = el plan del proveedor contra los bancos. Tocá un renglón para abrir sus planes, sus pagos y cada factura.</p>
          <div class="pp-ctrl"><span class="pp-l">Ver</span><span class="seg" id="pp-ver">${[['40', 'Los 40 mayores'], ['resta', 'Los que más restan'], ['rinde', 'Los que más rinden'], ['todos', 'Todos']].map(([v, t]) => `<button data-v="${v}" class="${v === ver ? 'act' : ''}">${t}</button>`).join('')}</span></div>
          <div class="tabla-env" id="pp-prov" style="max-height:620px"></div></div></div>
        <div class="seccion"><div class="graf"><h3>Por plan de pago</h3><p class="sub">Tasa del plan medida con pares de precio contado contra financiado. Tocá un plan para ver sus proveedores.</p><div class="tabla-env" id="pp-plan"></div></div></div>
        <div class="seccion"><h2 class="sec-t" style="font:700 20px var(--serif);margin:0 0 4px">Quince pagos para auditar</h2><p class="nota">Los cinco de mayor efecto de cada clase (órdenes de pago de al menos USD 5 mil). Tocá uno para ver sus facturas y el asiento.</p><div class="pp-tres" id="pp-casos"></div></div>
        <div class="seccion"><div class="pp-caja"><h3>Regla de decisión</h3><div id="pp-regla"></div></div></div>
        <div class="seccion"><div class="graf"><h3>Por ejercicio</h3><p class="sub">Toda la historia extraída, para comparar.</p><div class="tabla-env" id="pp-ej"></div></div></div>
        <div class="seccion"><div class="graf"><h3>Conciliación con el flujo directo de tesorería</h3><p class="sub">Lo pagado a facturas contra la categoría Proveedores del cash flow directo, por los medios de cada orden de pago.</p><div class="tabla-env" id="pp-conc"></div></div></div>
        <div class="seccion"><div class="graf"><h3>Supuestos y tasas</h3><p class="sub">Lo que no se mide en el ERP está rotulado como supuesto. Cambiá un valor y tocá «Simular» (no guarda) o «Guardar» (queda para todos).</p><div class="tabla-env pp-sup" id="pp-sup"></div></div></div>`;
      cascada(R); mapa(R); meses(R); econ(R); tablaProv(R); tablaPlan(R); casos(R); regla(R); ejercicios(R); conciliacion(R); supuestos(R);
      $$('#pp-ver button').forEach(b => b.onclick = () => { $$('#pp-ver button').forEach(x => x.classList.toggle('act', x === b)); ver = b.dataset.v; LSg('ver', ver); tablaProv(R); });
    }

    // ---------------------------------------------------------------- gráficos
    const PASOS = [['costo_anticipo', 'Pagar antes del vencimiento'], ['pronto_pago', 'Descuentos por pronto pago'], ['precancelacion', 'Precancelación de planes'],
      ['ahorro_atraso', 'Caja por pagar tarde'], ['punitorios', 'Punitorios'], ['rebate_perdido', 'Rebates perdidos'],
      ['plan_pos', 'Planes más baratos que los bancos'], ['plan_neg', 'Planes más caros que los bancos']];
    const EXPLICA = {
      costo_anticipo: 'Importe × rendimiento de la caja × días antes del vencimiento ÷ 365.',
      pronto_pago: 'Notas de crédito del proveedor por pronto pago o contado, repartidas entre sus pagos anticipados del ejercicio.',
      precancelacion: 'Planes precancelables de Corteva (Z35, Z43): tasa del plan por los días precancelados (supuesto).',
      ahorro_atraso: 'Importe × rendimiento de la caja × días de atraso ÷ 365 (tope de días en los supuestos).',
      punitorios: 'Notas de débito del proveedor por intereses o mora, repartidas entre sus pagos tarde del ejercicio.',
      rebate_perdido: 'Corteva: lo pagado tarde × tasa del rebate condicionado (asistencia de cobranza y billetera).',
      plan_pos: 'Importe × (tasa de los bancos − tasa del plan) × días pactados ÷ 365, donde el plan es más barato.',
      plan_neg: 'Importe × (tasa de los bancos − tasa del plan) × días pactados ÷ 365, donde el plan es más caro (Z41, Z05).'
    };
    function cascada(R) {
      const T = R.total;
      const pasos = PASOS.filter(([k]) => Math.abs(T[k]) >= 1).map(([k, n]) => ({ n, v: T[k], k,
        tip: G.tTip(n, [['Aporte', 'USD ' + fs(T[k])], ['% de lo pagado', fp(T[k] / T.usd, 3)]], EXPLICA[k] + ' Tocá para ver los proveedores.') }));
      pasos.push({ n: 'Valor de la forma de pagar', v: T.valor_decision, total: true, tip: G.tTip('Valor de la forma de pagar', [['Total', 'USD ' + fs(T.valor_decision)], ['% de lo pagado', fp(T.pct_valor, 3)]]) });
      G.cascada('#pp-casc', pasos, { unidad: 'usd', medida: 'valor creado o destruido por la forma de pagar', periodo: `${mesTxt(R.desde)} a ${mesTxt(R.hasta)}`,
        drill: p => p.total ? null : { titulo: p.n, nivel: nivelComponente(R, p.k, p.n) } });
    }
    function mapa(R) {
      const P = R.proveedores.slice(0, 60), mx = Math.max(...P.map(x => x.usd)) || 1;
      G.dispersion('#pp-mapa', { puntos: P.map(x => ({ x: x.dias_vs_vto, y: x.valor_decision, r: 6 + 34 * Math.sqrt(x.usd / mx), n: x.proveedor.slice(0, 24), color: C[x.clase], prv: x.prv,
        tip: G.tTip(esc(x.proveedor), [['Pagado', 'USD ' + fu(x.usd)], ['Días contra el vencimiento', (x.dias_vs_vto > 0 ? '+' : '') + nf(x.dias_vs_vto) + ' d'], ['Valor de la forma de pagar', 'USD ' + fs(x.valor_decision)],
          ['Momento', fs(x.momento)], ['Plan', fs(x.plan)], ['Pagado tarde', fp(x.pct_tarde, 0)]], esc(x.por_que) + ' Tocá para abrir.') })) },
        { ux: 'd', uy: 'usd', xt: 'días contra el vencimiento', yt: 'valor de la forma de pagar', etiquetas: true, rotular: 8,
          cuadrantes: { x0: 0, y0: 0, textos: ['Antes y rindió', 'Tarde y rindió', 'Antes y restó', 'Tarde y restó'] }, medida: 'días de pago contra el vencimiento y valor creado', unidad: 'USD',
          periodo: `${mesTxt(R.desde)} a ${mesTxt(R.hasta)}`, alClic: pt => D.abrir(pt.n, nivelProveedor(pt.prv, pt.n)) });
    }
    function meses(R) {
      const M = R.meses;
      G.barras('#pp-mes', { cats: M.map(m => m.mes), series: [
        { n: 'Anticipado', d: M.map(m => m.anticipado), color: C.celeste, apilado: true },
        { n: 'En término', d: M.map(m => m.en_termino), color: C.azul, apilado: true },
        { n: 'Tarde', d: M.map(m => m.tarde), color: C.ambar, apilado: true }] },
        { unidad: 'usd', sinHor: true, etiquetas: false, medida: 'pagado según el vencimiento', periodo: `${mesTxt(R.desde)} a ${mesTxt(R.hasta)}`,
          drill: (i) => ({ titulo: 'Pagos de ' + G.F.mesL(M[i].mes), nivel: nivelMes(M[i].mes) }) });
    }

    // ---------------------------------------------------------------- bloques de texto y tablas
    function econ(R) {
      const T = R.total, cub = T.usd_con_margen / T.usd;
      const m100 = T.usd_con_margen ? T.margen / T.usd_con_margen * 100 : null, r100 = T.usd ? T.rebates / T.usd * 100 : null, v100 = T.usd ? T.valor_decision / T.usd * 100 : null;
      $('#pp-econ').innerHTML = `<p>Por cada <b>USD 100</b> pagados a proveedores, lo comprado dejó <b>USD ${nf(m100, 1)}</b> de margen cuando se vendió y <b>USD ${nf(r100, 1)}</b> de bonificaciones del proveedor; la forma de pagar sumó <b>USD ${nf(v100, 2)}</b>. El efecto económico de la compra pesa unas ${nf(Math.abs((T.margen + T.rebates) / (T.valor_decision || 1)), 0)} veces el efecto financiero de la forma de pagar: <b>pagar bien importa, pero lo que se compra y a cuánto se vende importa más</b>.</p>
        <div class="kpis k4" style="margin-top:8px">
          ${kpi('Margen de lo comprado', 'USD ' + fu(T.margen), `sobre USD ${fu(T.usd_con_margen)} con mercadería del kardex (${fp(cub, 0)} de lo pagado)`)}
          ${kpi('Rebates de lo comprado', 'USD ' + fu(T.rebates), 'bonificaciones del proveedor ÷ sus compras del ejercicio')}
          ${kpi('Costo financiero del plazo', 'USD ' + fu(T.interes_plan), 'interés implícito de los planes (ya está en el costo)')}
          ${kpi('Valor de la compra', 'USD ' + fu(T.valor_compra), 'margen a precio de contado + rebates − costo del plazo (sólo lo que tiene margen medido)')}
        </div>
        <p class="pp-mini">Margen: ${esc(R.fuentes.margen)}; margen sobre costo de los artículos de cada factura en los 12 meses que siguen a la compra. Lo que no es mercadería (servicios, fletes, gasoil de consumo, honorarios) queda sin margen. Rebates: ${esc(R.fuentes.rebates)}.</p>`;
    }

    function filaProv(x) {
      return `<tr class="clic" data-prv="${x.prv}" data-n="${esc(x.proveedor)}"><td class="izq">${esc(x.proveedor)}${x.grupo ? ' <span class="pp-mini">· ' + x.grupo + '</span>' : ''}</td><td>${fu(x.usd)}</td><td>${(x.dias_vs_vto > 0 ? '+' : '') + nf(x.dias_vs_vto)}</td><td>${fp(x.pct_tarde, 0)}</td>
        <td class="${sgn(x.momento)}">${fs(x.momento)}</td><td class="${sgn(x.plan)}">${fs(x.plan)}</td><td class="${sgn(x.valor_decision)}"><b>${fs(x.valor_decision)}</b></td><td><span class="pp-c ${x.clase}">${CL[x.clase]}</span></td>
        <td>${x.margen ? fu(x.margen) : '–'}</td><td>${x.rebates ? fu(x.rebates) : '–'}</td><td class="pq">${esc(x.por_que)}</td></tr>`;
    }
    function tablaProv(R) {
      let P = R.proveedores.slice();
      if (ver === '40') P = P.slice(0, 40);
      else if (ver === 'resta') P = P.sort((a, b) => a.valor_decision - b.valor_decision).slice(0, 25);
      else if (ver === 'rinde') P = P.sort((a, b) => b.valor_decision - a.valor_decision).slice(0, 25);
      $('#pp-prov').innerHTML = `<table class="t"><thead><tr><th>Proveedor</th><th>Pagado</th><th title="Ponderado por monto: + tarde, − antes">Días vs. vto.</th><th>Tarde</th><th>Momento</th><th>Plan</th><th>Valor forma de pagar</th><th>Clase</th><th>Margen de lo comprado</th><th>Rebates</th><th>Por qué</th></tr></thead><tbody>${P.map(filaProv).join('')}</tbody></table>
        <p class="pp-mini">${nf(R.n_proveedores)} proveedores con pagos en el período. USD.</p>`;
      $$('#pp-prov tr.clic').forEach(r => r.onclick = () => D.abrir(r.dataset.n, nivelProveedor(+r.dataset.prv, r.dataset.n)));
    }
    function tablaPlan(R) {
      $('#pp-plan').innerHTML = `<table class="t"><thead><tr><th>Plan</th><th>Grupo</th><th>Pagado</th><th>Días pactados</th><th>Tasa del plan</th><th>Plan contra bancos</th><th>Momento</th><th>Rebates perdidos</th><th>Valor forma de pagar</th><th>Clase</th><th>Fuente de la tasa</th></tr></thead><tbody>` +
        R.planes.map(x => `<tr class="clic" data-c="${x.cond}" data-n="${esc(x.plan_n)}"><td class="izq">${esc(x.plan_n)}</td><td>${x.grupo}</td><td>${fu(x.usd)}</td><td>${nf(x.plazo)}</td><td>${fp(x.tasa_plan, 2)}</td><td class="${sgn(x.plan)}">${fs(x.plan)}</td><td class="${sgn(x.momento)}">${fs(x.momento)}</td><td class="${sgn(x.rebate_perdido)}">${fs(x.rebate_perdido)}</td><td class="${sgn(x.valor_decision)}"><b>${fs(x.valor_decision)}</b></td><td><span class="pp-c ${x.clase}">${CL[x.clase]}</span></td><td class="pq" style="min-width:180px">${esc(x.tasa_fuente || '')}</td></tr>`).join('') + '</tbody></table>';
      $$('#pp-plan tr.clic').forEach(r => r.onclick = () => D.abrir(r.dataset.n, nivelPlanTodos(+r.dataset.c, r.dataset.n)));
    }
    function caso(x) {
      return `<div class="pp-caso" data-op="${x.op}" data-n="${esc(x.proveedor)}"><div class="t"><span>${esc(x.proveedor.slice(0, 34))}</span><span class="${sgn(x.valor_decision)}">${fs(x.valor_decision)}</span></div>
        <div class="pp-mini">OP ${esc(x.nro || x.op)} · ${fecha(x.fecha)} · USD ${fu(x.usd)} · ${(x.dias_vs_vto > 0 ? '+' : '') + nf(x.dias_vs_vto)} días contra el vencimiento · ${esc(x.planes.join(', '))}</div>
        <div class="p">${esc(x.por_que)}</div></div>`;
    }
    function casos(R) {
      $('#pp-casos').innerHTML = ['rinde', 'neutro', 'resta'].map(c => `<div class="pp-caja"><h3><span class="pp-c ${c}">${CL[c]}</span></h3>${(R.casos[c] || []).map(caso).join('') || '<p class="pp-mini">Sin casos.</p>'}</div>`).join('');
      $$('#pp-casos .pp-caso').forEach(e => e.onclick = () => D.abrir('OP ' + e.dataset.n, nivelOP(+e.dataset.op)));
    }
    function regla(R) {
      const g = R.regla, s = R.sensibilidad;
      const ganaTarde = g.ahorro_caja_tarde, pierde = g.rebate_perdido;
      $('#pp-regla').innerHTML = `<div class="pp-reco"><b>Pagar en término a Corteva cuando el rebate condicionado vale más que el rendimiento de la caja por esos días.</b>
        El rebate de cobranza y billetera vale <b>${fp(g.rebate, 2)}</b> de lo pagado; la caja rinde <b>${fp(g.tasa_caja, 1)}</b> al año, es decir ${fp(g.tasa_caja * 30 / 365, 2)} cada 30 días.
        Atrasar a Corteva sólo conviene si el atraso pasa de <b>${nf(g.dias_equilibrio)} días</b>, y ahí ya hay riesgo de relación y de punitorios.
        En el período se le pagaron tarde <b>USD ${fu(g.corteva_tarde)}</b> de ${fu(g.corteva_pagado)} (${nf(g.corteva_dias_tarde)} días de atraso en promedio): la caja rindió <b>USD ${fu(ganaTarde)}</b> y se perdieron <b>USD ${fu(-pierde)}</b> de rebate. Neto: <b class="${sgn(ganaTarde + pierde)}">USD ${fs(ganaTarde + pierde)}</b>.</div>
        <p>Segunda regla, sobre el plan: <b>no financiar con Z41 o Z05 (${fp(g.tasa_z41, 2)}) si los bancos prestan al ${fp(g.tasa_alternativa, 2)}</b>; en el período pasaron por esos planes USD ${fu(g.z41_usd)}, con un costo de <b class="neg">USD ${fu(-g.z41_plan)}</b> contra los bancos. La cuenta corriente de Corteva (0 %) y los planes a tasa cero son la financiación más barata que tiene DESAB: usarlos hasta el vencimiento y pagar en término.</p>
        <p>Tercera regla, sobre el resto: anticipar sin descuento cuesta ${fp(g.tasa_caja * 30 / 365, 2)} cada 30 días; sólo vale si el proveedor reconoce un descuento mayor (pedirlo antes de pagar).</p>
        ${s ? `<p class="pp-mini">Sensibilidad: si la caja rindiera lo que cuestan los bancos (${fp(s.tasa_caja, 2)}), el valor de la forma de pagar sería USD ${fs(s.valor_decision)} (momento ${fs(s.momento)}). La regla de Corteva pasaría a ${nf(g.rebate * 365 / s.tasa_caja)} días.</p>` : ''}`;
    }
    function ejercicios(R) {
      $('#pp-ej').innerHTML = `<table class="t"><thead><tr><th>Ejercicio</th><th>Pagado</th><th>En término</th><th>Anticipado</th><th>Tarde</th><th>Días de atraso</th><th>Momento</th><th>Plan</th><th>Rebates perdidos</th><th>Valor forma de pagar</th><th>Margen de lo comprado</th><th>Rebates</th></tr></thead><tbody>` +
        R.ejercicios.map(e => `<tr><td>${G.F.ej(e.ej)}${e.parcial ? ' <span class="pp-mini">(parcial)</span>' : ''}</td><td>${fu(e.usd)}</td><td>${fp(e.pct_termino, 0)}</td><td>${fp(e.pct_anticipado, 0)}</td><td>${fp(e.pct_tarde, 0)}</td><td>${nf(e.dias_tarde)}</td><td class="${sgn(e.momento)}">${fs(e.momento)}</td><td class="${sgn(e.plan)}">${fs(e.plan)}</td><td class="${sgn(e.rebate_perdido)}">${fs(e.rebate_perdido)}</td><td class="${sgn(e.valor_decision)}"><b>${fs(e.valor_decision)}</b></td><td>${fu(e.margen)}</td><td>${fu(e.rebates)}</td></tr>`).join('') +
        `</tbody></table><p class="pp-mini">EJ25 empieza en julio de 2024 (la extracción arranca ahí). USD.</p>`;
    }
    function conciliacion(R) {
      const c = R.conciliacion || {};
      if (!c.lineas) { $('#pp-conc').innerHTML = `<div class="aviso">${esc(c.aviso || 'Sin conciliación.')}</div>`; return; }
      $('#pp-conc').innerHTML = `<table class="t"><thead><tr><th>Concepto</th><th>USD</th><th style="text-align:left">Qué es</th></tr></thead><tbody>` +
        c.lineas.map(l => `<tr${String(l[0]).startsWith('=') ? ' style="font-weight:700;border-top:1px solid var(--tinta)"' : ''}><td class="izq">${esc(l[0])}</td><td>${fu(l[1])}</td><td class="pq">${esc(l[2])}</td></tr>`).join('') +
        `</tbody></table><p class="pp-mini">Diferencia entre lo pagado a facturas y el flujo directo: USD ${fs(c.diferencia)}, explicada renglón por renglón; lo único sin explicar uno por uno son los pagos sin orden de pago (USD ${fu(c.sin_op)}). El flujo directo tiene datos de ${esc((c.directo || {}).rango ? fecha(c.directo.rango[0]) + ' a ' + fecha(c.directo.rango[1]) : '–')}.</p>`;
    }
    function supuestos(R) {
      const Sx = R.supuestos, cal = (R.meta || {}).calibracion || {};
      const val = (k, x) => x.u === 'p' ? nf((x.v || 0) * 100, 3) : nf(x.v, 0);
      $('#pp-sup').innerHTML = `<table class="t"><thead><tr><th>Supuesto</th><th>Valor</th><th>Unidad</th><th style="text-align:left">De dónde sale</th></tr></thead><tbody>` +
        Object.entries(Sx).map(([k, x]) => `<tr><td class="izq">${esc(x.n)}${x.editado ? ` <span class="pp-mini">(${x.editado})</span>` : ''}</td><td><input data-k="${k}" data-u="${x.u}" value="${val(k, x)}"></td><td>${x.u === 'p' ? '%' : 'días'}</td><td class="pq">${esc(x.fuente)}${k === 'rebate_cobranza' && cal.rebate_condicionado_ej25 != null ? ` (EJ25: USD ${fu(cal.rebate_condicionado_ej25)} ÷ USD ${fu(cal.pagado_en_termino_ej25)})` : ''}</td></tr>`).join('') +
        `</tbody></table><div class="pp-ctrl"><button class="pp-btn" id="pp-sim">Simular</button><button class="pp-btn" id="pp-guardar">Guardar</button><button class="pp-btn" id="pp-limpiar">Volver a lo medido</button><span class="pp-mini" id="pp-sup-e"></span></div>`;
      const leer = () => { const o = {}; $$('#pp-sup input').forEach(i => { const x = Sx[i.dataset.k]; const v = parseFloat(String(i.value).replace(/\./g, '').replace(',', '.'));
        if (!isFinite(v)) return; const vv = i.dataset.u === 'p' ? v / 100 : v; if (Math.abs(vv - (x.v || 0)) > 1e-9) o[i.dataset.k] = vv; }); return o; };
      $('#pp-sim').onclick = () => { sim = Object.assign({}, sim, leer()); cargar(); };
      $('#pp-limpiar').onclick = async () => { sim = {}; try { await api(URL0 + '/supuestos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(Object.fromEntries(Object.keys(Sx).map(k => [k, null]))) }); } catch (e) { } cargar(); };
      $('#pp-guardar').onclick = async () => {
        const o = Object.assign({}, sim, leer());
        try { await api(URL0 + '/supuestos', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(o) }); sim = {}; cargar(); }
        catch (e) { $('#pp-sup-e').textContent = 'No se pudo guardar: ' + e.message; }
      };
    }

    // ---------------------------------------------------------------- drill: componente / mes → proveedor → plan → pago → factura y asiento
    function tablaPagos(c, pagos, titulo) {
      c.insertAdjacentHTML('beforeend', `<h4 style="margin-top:16px">${esc(titulo)}</h4><div class="tabla-env" style="max-height:440px"><table class="t"><thead><tr><th>Fecha</th><th>OP</th><th>Pagado</th><th>Días vs. vto.</th><th>Planes</th><th>Valor</th><th>Clase</th><th>Por qué</th></tr></thead><tbody>${pagos.map(x =>
        `<tr class="clic" data-op="${x.op}"><td>${fecha(x.fecha)}</td><td>${esc(x.nro || x.op)}</td><td>${fu(x.usd)}</td><td>${(x.dias_vs_vto > 0 ? '+' : '') + nf(x.dias_vs_vto)}</td><td class="izq">${esc(x.planes.join(', '))}</td><td class="${sgn(x.valor_decision)}">${fs(x.valor_decision)}</td><td><span class="pp-c ${x.clase}">${CL[x.clase]}</span></td><td class="pq">${esc(x.por_que)}</td></tr>`).join('')}</tbody></table></div>`);
      $$('tr.clic[data-op]', c).forEach(r => r.onclick = () => D.sumar('OP ' + r.cells[1].textContent, nivelOP(+r.dataset.op)));
    }
    function nivelComponente(R, k, n) {
      return async c => {
        const P = R.proveedores.filter(x => Math.abs(x[k] || 0) >= 1).sort((a, b) => Math.abs(b[k]) - Math.abs(a[k])).slice(0, 25);
        c.innerHTML = `<h3>${esc(n)}</h3><p class="nota">${esc(EXPLICA[k] || '')} ${mesTxt(R.desde)} a ${mesTxt(R.hasta)}. Tocá un proveedor.</p><div class="lienzo" id="pp-dc" style="height:${Math.max(180, P.length * 24 + 50)}px"></div>`;
        G.barras('#pp-dc', { cats: P.map(x => x.proveedor.slice(0, 40)), series: [{ n, d: P.map(x => x[k]), colores: P.map(x => x[k] >= 0 ? C.rinde : C.resta),
          tips: P.map(x => G.tTip(esc(x.proveedor), [[n, 'USD ' + fs(x[k])], ['Pagado', 'USD ' + fu(x.usd)]], esc(x.por_que))) }] },
          { horizontal: true, etiq: 240, unidad: 'usd', alClic: j => D.sumar(P[j].proveedor, nivelProveedor(P[j].prv, P[j].proveedor)) });
      };
    }
    function nivelMes(ym) {
      return async c => {
        const R = await api(qs({ desde: ym, hasta: ym }).replace(/desde=[^&]*&hasta=[^&]*/, `desde=${ym}&hasta=${ym}`));
        const T = R.total;
        c.innerHTML = `<h3>Pagos de ${G.F.mesL(ym)}</h3><p class="nota">Pagado USD ${fu(T.usd)} · en término ${fp(T['en término'].pct, 0)}, anticipado ${fp(T.anticipado.pct, 0)}, tarde ${fp(T.tarde.pct, 0)} · valor de la forma de pagar USD ${fs(T.valor_decision)}. Tocá un proveedor.</p>
          <div class="tabla-env" style="max-height:520px"><table class="t"><thead><tr><th>Proveedor</th><th>Pagado</th><th>Días vs. vto.</th><th>Tarde</th><th>Momento</th><th>Plan</th><th>Valor</th><th>Clase</th><th>Margen</th><th>Rebates</th><th>Por qué</th></tr></thead><tbody>${R.proveedores.slice(0, 60).map(filaProv).join('')}</tbody></table></div>`;
        $$('tr.clic', c).forEach(r => r.onclick = () => D.sumar(r.dataset.n, nivelProveedor(+r.dataset.prv, r.dataset.n, ym, ym)));
      };
    }
    function nivelPlanTodos(cond, n) {
      return async c => {
        const R = await api(qs({ plan: cond }));
        if (!R.total) { c.innerHTML = '<div class="aviso">Sin pagos de este plan en el período.</div>'; return; }
        c.innerHTML = `<h3>${esc(n)}</h3><p class="nota">${mesTxt(R.desde)} a ${mesTxt(R.hasta)} · pagado USD ${fu(R.total.usd)} · ${nf(R.total.plazo)} días pactados · tasa ${fp(R.total.tasa_plan, 2)} · valor de la forma de pagar USD ${fs(R.total.valor_decision)}. Tocá un proveedor.</p>
          <div class="tabla-env" style="max-height:520px"><table class="t"><thead><tr><th>Proveedor</th><th>Pagado</th><th>Días vs. vto.</th><th>Tarde</th><th>Momento</th><th>Plan</th><th>Valor</th><th>Clase</th><th>Margen</th><th>Rebates</th><th>Por qué</th></tr></thead><tbody>${R.proveedores.map(filaProv).join('')}</tbody></table></div>`;
        $$('tr.clic', c).forEach(r => r.onclick = () => D.sumar(r.dataset.n, nivelPlan(+r.dataset.prv, cond, r.dataset.n + ' · ' + n)));
      };
    }
    function nivelProveedor(prv, n, d0, h0) {
      return async c => {
        const R = await api(qs({ prov: prv }).replace(/desde=[^&]*&hasta=[^&]*/, d0 ? `desde=${d0}&hasta=${h0}` : '$&'));
        const T = R.total, H = R.historia;
        if (!T) { c.innerHTML = '<div class="aviso">Sin pagos en el período.</div>'; return; }
        c.innerHTML = `<h3>${esc(R.proveedor)}</h3><p class="nota">${mesTxt(R.desde)} a ${mesTxt(R.hasta)} · pagado USD ${fu(T.usd)} en ${nf(R.pagos.length)} órdenes de pago · en término ${fp(T['en término'].pct, 0)}, anticipado ${fp(T.anticipado.pct, 0)} (${nf(T.anticipado.dias)} d), tarde ${fp(T.tarde.pct, 0)} (${nf(T.tarde.dias)} d).</p>
          <div class="pp-reco" style="font-size:13.5px">${esc(R.por_que)}. Valor de la forma de pagar: <b class="${sgn(T.valor_decision)}">USD ${fs(T.valor_decision)}</b> (momento ${fs(T.momento)}, plan ${fs(T.plan)}). Lo comprado dejó USD ${fu(T.margen)} de margen y USD ${fu(T.rebates)} de rebates.</div>
          ${H ? `<p class="pp-mini">Historia de pagos (Tesorería): <b>${esc(H.clase)}</b> — ${esc(H.por_que)}.</p>` : ''}
          <h4>Planes</h4><div class="lienzo" id="pp-dp" style="height:${Math.max(140, R.planes.length * 28 + 50)}px"></div>
          <div class="tabla-env"><table class="t"><thead><tr><th>Plan</th><th>Pagado</th><th>Días pactados</th><th>Tasa</th><th>Días vs. vto.</th><th>Momento</th><th>Plan contra bancos</th><th>Valor</th><th>Clase</th><th>Por qué</th></tr></thead><tbody>${R.planes.map(x =>
            `<tr class="clic" data-c="${x.cond}" data-n="${esc(x.plan_n)}"><td class="izq">${esc(x.plan_n)}</td><td>${fu(x.usd)}</td><td>${nf(x.plazo)}</td><td>${fp(x.tasa_plan, 2)}</td><td>${(x.dias_vs_vto > 0 ? '+' : '') + nf(x.dias_vs_vto)}</td><td class="${sgn(x.momento)}">${fs(x.momento)}</td><td class="${sgn(x.plan)}">${fs(x.plan)}</td><td class="${sgn(x.valor_decision)}"><b>${fs(x.valor_decision)}</b></td><td><span class="pp-c ${x.clase}">${CL[x.clase]}</span></td><td class="pq">${esc(x.por_que)}</td></tr>`).join('')}</tbody></table></div>`;
        const abrirPlan = x => D.sumar(x.plan_n, nivelPlan(prv, x.cond, R.proveedor + ' · ' + x.plan_n, d0, h0));
        G.barras('#pp-dp', { cats: R.planes.map(x => x.plan_n), series: [{ n: 'Valor de la forma de pagar', d: R.planes.map(x => x.valor_decision), colores: R.planes.map(x => C[x.clase]),
          tips: R.planes.map(x => G.tTip(esc(x.plan_n), [['Pagado', 'USD ' + fu(x.usd)], ['Valor', 'USD ' + fs(x.valor_decision)]], esc(x.por_que) + ' Tocá para ver sus pagos.')) }] },
          { horizontal: true, etiq: 200, unidad: 'usd', alClic: j => abrirPlan(R.planes[j]) });
        $$('tr.clic[data-c]', c).forEach((r, j) => r.onclick = () => abrirPlan(R.planes[j]));
        tablaPagos(c, R.pagos.slice(0, 300), `Órdenes de pago (${nf(R.pagos.length)}, de la que más resta a la que más rinde)`);
      };
    }
    function nivelPlan(prv, cond, n, d0, h0) {
      return async c => {
        const R = await api(qs({ prov: prv, plan: cond }).replace(/desde=[^&]*&hasta=[^&]*/, d0 ? `desde=${d0}&hasta=${h0}` : '$&'));
        const x = (R.planes || []).find(z => z.cond === cond) || {};
        c.innerHTML = `<h3>${esc(n)}</h3><p class="nota">Pagado USD ${fu(x.usd)} · ${nf(x.plazo)} días pactados al ${fp(x.tasa_plan, 2)} · ${(x.dias_vs_vto > 0 ? '+' : '') + nf(x.dias_vs_vto)} días contra el vencimiento · valor USD ${fs(x.valor_decision)}. Tocá una orden de pago para ver las facturas que canceló.</p>`;
        tablaPagos(c, R.pagos, `Órdenes de pago (${nf(R.pagos.length)})`);
      };
    }
    function nivelOP(op) {
      return async c => {
        const R = await api(qs({ op }));
        const T = R.total || {}, M = R.medios || {};
        const medios = [['endosos', 'cheques de terceros endosados'], ['bancos', 'bancos'], ['caja', 'caja'], ['cheques_propios', 'cheques propios'], ['retenciones', 'retenciones']]
          .filter(([k]) => Math.abs(M[k] || 0) >= 1).map(([k, t]) => `${t} USD ${fu(-M[k])}`).join(' · ');
        c.innerHTML = `<h3>${esc(R.proveedor || '')} · OP ${esc(R.nro || op)}</h3><p class="nota">${fecha(R.fecha)} · pagado a facturas USD ${fu(T.usd)} · ${esc(medios)}</p>
          <div class="pp-reco" style="font-size:13.5px">${esc(R.por_que)}. Valor: <b class="${sgn(T.valor_decision)}">USD ${fs(T.valor_decision)}</b> (${fp((T.valor_decision || 0) / (T.usd || 1), 2)} de lo pagado).</div>
          ${R.asiento_op ? `<p><button class="pp-btn" id="pp-asop">Ver el asiento de la orden de pago</button></p>` : ''}
          <h4>Facturas que canceló</h4><div class="tabla-env" style="max-height:520px"><table class="t"><thead><tr><th>Factura</th><th>Fecha</th><th>Vence</th><th>Pagado</th><th>Días vs. vto.</th><th>Plan</th><th>Tasa</th><th>Días pactados</th><th>Anticipo / atraso</th><th>Desc. y punit.</th><th>Rebate perdido</th><th>Plan contra bancos</th><th>Valor</th><th>Margen (rubro)</th><th>Rebates</th><th>Asiento</th></tr></thead><tbody>${(R.facturas || []).map(f =>
            `<tr><td class="izq">${esc(f.t)} ${esc(f.nro)}</td><td>${fecha(f.ff)}</td><td>${fecha(f.fv)}${f.fvo && f.fvo !== f.fv ? ` <span class="pp-mini" title="vencimiento original">(${fecha(f.fvo)})</span>` : ''}</td><td>${fu(f.usd)}</td><td>${(-f.d > 0 ? '+' : '') + nf(-f.d)}</td><td class="izq">${esc(f.plan_n)}</td><td title="${esc(f.ftp)}">${fp(f.tp, 2)}</td><td>${nf(f.plazo)}</td>
              <td class="${sgn(f.costo_anticipo + f.ahorro_atraso)}">${fs(f.costo_anticipo + f.ahorro_atraso)}</td><td class="${sgn(f.pronto_pago + f.punitorios + f.precancelacion)}">${fs(f.pronto_pago + f.punitorios + f.precancelacion)}</td><td class="${sgn(f.rebate_perdido)}">${fs(f.rebate_perdido)}</td><td class="${sgn(f.plan)}">${fs(f.plan)}</td>
              <td class="${sgn(f.valor_decision)}"><b>${fs(f.valor_decision)}</b></td><td>${f.margen != null ? fu(f.margen) + ` <span class="pp-mini">(${fp(f.mk, 0)} ${esc((f.rubro || '').toLowerCase())})</span>` : '<span class="pp-mini">sin mercadería</span>'}</td><td>${fu(f.rebates)}</td>
              <td>${f.ida ? `<a href="javascript:void 0" data-ida="${f.ida}">ver</a>` : '–'}</td></tr>`).join('')}</tbody></table></div>
          <p class="pp-mini">Días vs. vto.: + tarde, − antes. Margen: margen sobre costo de los artículos de la factura cuando se vendieron (kardex). Rebates: bonificaciones del proveedor ÷ sus compras del ejercicio. USD.</p>`;
        if ($('#pp-asop', c)) $('#pp-asop', c).onclick = () => D.sumar('Asiento de la OP', ctx.nivelComprobante(R.asiento_op));
        $$('a[data-ida]', c).forEach(a => a.onclick = () => D.sumar('Asiento de la factura', ctx.nivelComprobante(+a.dataset.ida)));
      };
    }

    cargar();
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['pagos-proveedores', '¿Se pagó bien o se pagó mal?', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-porque', 'Proveedores y stock', [['pagos-proveedores', '¿Se pagó bien o se pagó mal?']]]);
})();
