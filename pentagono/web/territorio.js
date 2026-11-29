/* Tablero de la Dirección · Valor por región y localidad (#/territorio), 29/11/2026.
   Mapa agrupado por las regiones del ERP; clic en una región = se abre en sus localidades (círculos: tamaño = venta, color = EVA);
   clic en una localidad, plaza o cliente = su ficha: veredicto neurosimbólico, árbol de valor (EVA → NOPAT y capital → clientes,
   stock, bienes de uso, caja; proveedores como fuente), estado de resultados por cada 100 de venta contra la referencia, puente exacto,
   composición del capital (clientes, proveedores, bienes de uso), características de los clientes, curva ballena, reglas y modelo.
   Datos: /api/pentagono/territorio y /territorio/ficha (pentagono/territorio.py). Gráficos G.* (graf.js). Registro: RUTAS_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d }).replace('-', '−');
  const fu = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + (Math.abs(v) >= 1e6 ? nf(Math.abs(v) / 1e6, 2) + ' M' : Math.abs(v) >= 1e3 ? nf(Math.abs(v) / 1e3, 0) + ' mil' : nf(Math.abs(v)));
  const fs = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : '') + fu(v);
  const fp = (v, d = 1) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %';
  const fpp = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : '') + nf(v * 100, 1) + ' pp';
  const sg = v => v == null || !isFinite(v) ? '' : v >= 0 ? 'pos' : 'neg';
  const FMT = { p: v => fp(v, 0), d: v => v == null ? '–' : nf(v) + ' d', usd: v => 'USD ' + fu(v), km: v => v == null ? '–' : nf(v) + ' km', a: v => v == null ? '–' : nf(v, 1) + ' años', x: v => nf(v, 1) };
  const AZ = ['#DCE7F3', '#B5CDE6', '#7FA7CC', '#3F72B0', '#1D5A99', '#123E6E'], RO = ['#F4DADB', '#E8AAAC', '#D46A6E', '#B8282E', '#7E1A1F'];
  const SEL = '#1F7A5A', LON0 = -74, LAT0 = -21.5, S = 100, KX = Math.cos(35 * Math.PI / 180);
  const X = lon => (lon - LON0) * KX * S, Y = lat => (LAT0 - lat) * S;
  const anillo = r => 'M' + r.map(([x, y]) => X(x).toFixed(1) + ',' + Y(y).toFixed(1)).join('L') + 'Z';
  const polysDe = g => g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
  const caja = ps => { let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; ps.forEach(p => p[0].forEach(([x, y]) => { x0 = Math.min(x0, X(x)); x1 = Math.max(x1, X(x)); y0 = Math.min(y0, Y(y)); y1 = Math.max(y1, Y(y)); })); return { x0, y0, x1, y1 }; };
  const bb = xs => xs.reduce((a, b) => ({ x0: Math.min(a.x0, b.x0), y0: Math.min(a.y0, b.y0), x1: Math.max(a.x1, b.x1), y1: Math.max(a.y1, b.y1) }), { x0: 1e9, y0: 1e9, x1: -1e9, y1: -1e9 });
  const colEVA = (v, m) => { if (v == null) return '#F4F4F1'; const k = Math.min(1, Math.abs(v) / (m || 1)); return v >= 0 ? AZ[Math.min(AZ.length - 1, Math.floor(k * AZ.length))] : RO[Math.min(RO.length - 1, Math.floor(k * RO.length))]; };
  const NIV = { empresa: 'Empresa', region: 'Región', plaza: 'Plaza', localidad: 'Localidad', cliente: 'Cliente' };

  function estilos() {
    if ($('#te-estilos')) return;
    const s = document.createElement('style'); s.id = 'te-estilos';
    s.textContent = `
.te-ctrl{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;margin:14px 0 12px;font-size:12.5px}
.te-l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600}
.te-chip{border:1px solid var(--regla);background:#fff;padding:4px 10px;font:500 12px/1.2 var(--sans);color:var(--tinta2);cursor:pointer}
.te-chip.on{background:var(--tinta);border-color:var(--tinta);color:#fff;font-weight:600}
.te-migas{font-size:13px;margin:6px 0 14px;color:var(--gris)} .te-migas a{cursor:pointer;color:var(--c1)} .te-migas b{color:var(--tinta)}
.te-cuerpo{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:30px;align-items:start}
@media (max-width:1100px){.te-cuerpo{grid-template-columns:minmax(0,1fr)}}
.te-lienzo{position:relative;height:620px;border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);background:linear-gradient(180deg,#FBFBFA,#F3F4F6);overflow:hidden}
@media (max-width:700px){.te-lienzo{height:440px}}
.te-lienzo svg{display:block;width:100%;height:100%}
.te-lienzo path.d{stroke:#fff;stroke-width:.6;transition:fill .45s,opacity .45s;cursor:pointer}
.te-lienzo path.d:hover{stroke:#0D0D0D;stroke-width:1.4}
.te-lienzo path.p{fill:none;stroke:#7A756E;stroke-width:1;pointer-events:none}
.te-lienzo circle.l{stroke:#fff;stroke-width:1.2;cursor:pointer;transition:r .4s}
.te-lienzo circle.l:hover,.te-lienzo circle.l.sel{stroke:#0D0D0D;stroke-width:2.2}
.te-lienzo rect.pz{fill:#0D0D0D;stroke:#fff;stroke-width:1.5;cursor:pointer}
.te-lienzo text{pointer-events:none;font-family:var(--sans);paint-order:stroke;stroke:#fff;stroke-width:3.4px;stroke-linejoin:round}
.te-lienzo .r1{font-weight:700;font-family:var(--serif);fill:#0D0D0D} .te-lienzo .r2{font-weight:600;fill:#333}
.te-zoom{position:absolute;right:10px;top:10px;display:flex;flex-direction:column;gap:4px}
.te-zoom button{border:1px solid var(--tinta);background:#fff;font:600 11px var(--sans);padding:5px 9px;cursor:pointer}
.te-regs{position:absolute;left:10px;top:10px;background:rgba(255,255,255,.94);border-top:2px solid var(--tinta);padding:4px 10px 6px;font-size:12px;width:250px}
.te-reg{display:grid;grid-template-columns:14px auto 1fr;gap:2px 8px;align-items:baseline;padding:5px 0;border-bottom:1px solid var(--grilla);cursor:pointer}
.te-reg:hover b{color:var(--c1)} .te-reg i{width:11px;height:11px;display:inline-block} .te-reg span{text-align:right;font-weight:700;font-variant-numeric:tabular-nums}
.te-reg em{grid-column:2/4;font-style:normal;color:var(--gris);font-size:11px}
.te-ayuda{position:absolute;left:10px;bottom:8px;font-size:11px;color:var(--gris);background:rgba(255,255,255,.88);padding:2px 6px}
.te-tip{position:fixed;z-index:60;background:#fff;border:1px solid var(--tinta);padding:8px 11px;font-size:12px;line-height:1.5;pointer-events:none;display:none;max-width:300px;box-shadow:0 4px 14px rgba(0,0,0,.08)}
.te-tip b{font-family:var(--serif);font-size:14px}
.te-ley{display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center;font-size:11.5px;color:var(--tinta2);margin:8px 0}
.te-ley i{display:inline-block;width:12px;height:12px;vertical-align:-2px;margin-right:4px}
.te-ver{border-top:1px solid var(--tinta);padding-top:12px;position:relative}
.te-ver:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.te-ver h2{font-family:var(--serif);font-size:27px;line-height:1.15;margin:4px 0 6px;font-weight:700;letter-spacing:-.01em}
.te-ver .baj{font-family:var(--serif);font-style:italic;font-size:16.5px;color:var(--tinta2);margin:0 0 14px;line-height:1.45}
.te-ver h4{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.09em;color:var(--gris);margin:16px 0 6px}
.te-ver ul{list-style:none;padding:0;margin:0} .te-ver li{padding:5px 0 5px 22px;position:relative;border-bottom:1px solid var(--grilla);font-size:13.5px;line-height:1.45}
.te-ver li:before{position:absolute;left:2px;top:4px;font-weight:700;font-size:14px}
.te-ver li.m:before{content:"−";color:var(--baja)} .te-ver li.p:before{content:"+";color:var(--sube)} .te-ver li.r:before{content:"✕";color:var(--baja);font-size:12px} .te-ver li.a:before{content:"→";color:var(--c1)}
.te-ver .cap{font-size:11px;color:var(--gris);margin-top:3px}
.te-sec{margin-top:40px}
.te-sec>h2{font-family:var(--serif);font-size:24px;margin:0 0 4px;font-weight:700}
.te-sec>.lead{margin-bottom:14px}
.te-g2{display:grid;grid-template-columns:1fr 1fr;gap:30px} @media (max-width:1000px){.te-g2{grid-template-columns:1fr}}
.te-arbol{display:flex;flex-direction:column;gap:0;font-size:13px}
.te-nodo{display:grid;grid-template-columns:minmax(150px,1.3fr) 110px 120px 1fr;gap:10px;align-items:baseline;padding:6px 0;border-bottom:1px solid var(--grilla)}
.te-nodo .n{font-weight:600} .te-nodo .v{text-align:right;font-variant-numeric:tabular-nums;font-weight:700} .te-nodo .r{text-align:right;color:var(--gris);font-size:12px;font-variant-numeric:tabular-nums}
.te-nodo .x{font-size:12px;color:var(--tinta2)}
.te-nodo.h1 .n{font-family:var(--serif);font-size:17px} .te-nodo.h1 .v{font-family:var(--serif);font-size:18px}
.te-nodo.h2 .n{padding-left:18px} .te-nodo.h3 .n{padding-left:36px;font-weight:500} .te-nodo.h4 .n{padding-left:54px;font-weight:400;color:var(--tinta2)}
.te-nodo.clic{cursor:pointer} .te-nodo.clic:hover{background:var(--tinte)}
.te-er{width:100%;border-collapse:collapse;font-size:13.5px}
.te-er td{padding:6px 8px;border-bottom:1px solid var(--grilla);text-align:right;font-variant-numeric:tabular-nums}
.te-er td:first-child{text-align:left}
.te-er tr.t td{font-weight:700;border-top:1px solid var(--tinta)} .te-er tr.t td:first-child{font-family:var(--serif);font-size:15px}
.te-er tr.fin td{border-top:1.5px solid var(--tinta);border-bottom:3px double var(--tinta);background:var(--tinte)}
.te-er th{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;text-align:right;padding:6px 8px;border-bottom:1px solid var(--tinta)} .te-er th:first-child{text-align:left}
.te-barra{display:inline-block;height:9px;vertical-align:middle}
.te-dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:0}
.te-dot.bien{background:var(--sube)} .te-dot.mal{background:var(--baja)} .te-dot.igual{background:#B5B5B5} .te-dot.nd{background:transparent;border:1px solid #CCC}
.te-mini{font-size:11.5px;color:var(--gris);line-height:1.5}
.te-ok{color:var(--sube);font-weight:700} .te-no{color:var(--baja);font-weight:700}
.te-regla td.izq{white-space:normal;max-width:380px}
.te-cita{font-size:11px;color:var(--gris);font-style:italic}
.te-arbolm{font-size:13px} .te-arbolm .h{display:flex;gap:10px;align-items:baseline;padding:7px 0;border-bottom:1px solid var(--grilla)}
.te-arbolm .si{flex:1} .te-arbolm .ent{font-weight:700;min-width:90px;text-align:right}
`;
    document.head.append(s);
  }

  async function vista(app, ctx) {
    const { api, cache } = ctx, G = window.G;
    estilos();
    const vivo = () => location.hash.replace(/^#\/?/, '').split('?')[0] === 'territorio';
    let st = { periodo: 'ej', ej: null, nivel: 'empresa', id: '', region: null };
    try { Object.assign(st, JSON.parse(localStorage.getItem('te-estado') || '{}')); } catch (e) { }
    const guardar = () => { try { localStorage.setItem('te-estado', JSON.stringify(st)); } catch (e) { } };
    app.innerHTML = '<div class="cargando">Agrupando el mapa por región…</div>';
    let GP, GD, M;
    const q = () => st.periodo === 'ltm' ? 'periodo=ltm' : 'periodo=ej' + (st.ej ? '&ej=' + st.ej : '');
    try {
      [GP, GD] = await Promise.all([cache('mz-prov', () => api('/api/mercado/provincias')), cache('mapa-geo', () => api('/api/mercado/geo'))]);
      M = await cache('te-' + q(), () => api('/api/pentagono/territorio?' + q()));
    } catch (e) { if (vivo()) app.innerHTML = `<div class="aviso">No se pudo armar la vista: ${esc(e.message || e)}</div>`; return; }
    if (!vivo()) return;
    if (!st.ej) st.ej = M.ej;

    const PROV = GP.features.map(f => ({ d: polysDe(f.geometry).map(p => p.map(anillo).join('')).join('') }));
    const DEP = (GD.features || []).map(f => ({ id: f.properties.id, n: f.properties.nombre, d: polysDe(f.geometry).map(p => p.map(anillo).join('')).join(''), b: caja(polysDe(f.geometry)) }));

    app.innerHTML = `<div class="sobre">2 · Por qué pasó › Región, plazas y centros</div>
      <h1 class="tit">Dónde se crea y dónde se destruye valor</h1><p class="bajada" id="te-baj"></p>
      <div class="kpis k4" id="te-kpis"></div>
      <div class="te-ctrl"><span class="te-l">Período</span><span id="te-per"></span></div>
      <div class="te-migas" id="te-migas"></div>
      <div class="te-cuerpo">
        <div class="graf"><h3 id="te-h3"></h3><p class="sub" id="te-sub"></p>
          <div class="te-lienzo" id="te-lienzo"><svg id="te-svg" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMidYMid meet"><g id="te-gp"></g><g id="te-gd"></g><g id="te-gpl"></g><g id="te-gl"></g><g id="te-gt"></g></svg>
            <div class="te-zoom"><button id="te-volver">← Todas las regiones</button></div><div class="te-regs" id="te-regs"></div>
            <div class="te-ayuda" id="te-ayuda"></div></div>
          <div class="te-ley" id="te-ley"></div></div>
        <div class="te-ver" id="te-ver"><div class="cargando" style="padding:40px 0;font-size:16px">Leyendo la ficha…</div></div>
      </div>
      <div id="te-ficha"></div>`;
    const tip = document.body.appendChild(Object.assign(document.createElement('div'), { className: 'te-tip' }));
    const obs = new MutationObserver(() => { if (!document.body.contains(app) || !$('#te-svg', app)) { tip.remove(); obs.disconnect(); } }); obs.observe(app, { childList: true });
    const mover = ev => { tip.style.left = Math.min(ev.clientX + 16, innerWidth - tip.offsetWidth - 8) + 'px'; tip.style.top = (ev.clientY + 18 + tip.offsetHeight > innerHeight ? ev.clientY - tip.offsetHeight - 12 : ev.clientY + 18) + 'px'; };
    const verTip = (ev, h) => { tip.innerHTML = h; tip.style.display = 'block'; mover(ev); };
    const ocultar = () => { tip.style.display = 'none'; };

    /* ---------- encabezado */
    function encabezado() {
      const I = M.insumos, E = M.empresa, cen = M.regiones.find(r => r.id === 'C');
      $('#te-baj', app).innerHTML = `Las cuatro regiones comerciales del ERP ${I.eva >= 0 ? 'crean' : 'destruyen'} USD ${fu(Math.abs(I.eva))} en ${esc(M.etiqueta)}; ` +
        (cen ? `Granos, Combustibles y Negocios especiales ${cen.eva >= 0 ? 'suman' : 'restan'} ${fu(Math.abs(cen.eva))}. ` : '') +
        (M.modelo && M.modelo.coef ? `Entre localidades, lo que más explica el EVA es ${esc(M.modelo.coef[0].n.toLowerCase())} (${M.modelo.coef[0].beta < 0 ? 'cuanto más, peor' : 'cuanto más, mejor'}); el modelo explica el ${nf(M.modelo.r2 * 100)} % de las diferencias.` : '');
      $('#te-kpis', app).innerHTML = [
        ctx.kpi('EVA de las cuatro regiones', `<span class="${sg(I.eva)}">${fs(I.eva)}</span>`, `empresa (plazas y negocios) ${fs(E.eva)}`, I.eva >= 0 ? 'ok' : 'no', null, 'Σ EVA de las plazas de cada región (fuente única: rentabilidad por plaza)'),
        ctx.kpi('ROIC contra WACC', fp(I.roic), `WACC ${fp(M.wacc, 2)} · spread ${fpp(I.spread)}`, I.spread >= 0 ? 'ok' : 'no', null, 'NOPAT ÷ capital, anualizado'),
        ctx.kpi('Capital de las regiones', 'USD ' + fu(I.capital), `${fp(I.deudores / I.capital, 0)} en clientes · ${fp(I.stock / I.capital, 0)} en stock`, null, null, 'clientes + stock + bienes de uso + caja operativa'),
        ctx.kpi('Días de cobro', nf(I.dias_cobro) + ' días', `${nf(I.clientes)} clientes · ${fp(I.destruyen_venta, 0)} de la venta en clientes que destruyen`, I.dias_cobro > 120 ? 'no' : 'ok', null, 'deudores ÷ venta anual × 365')].join('');
      const ejs = (M.ejercicios || []).slice(-6);
      $('#te-per', app).innerHTML = ejs.map(e => `<button class="te-chip ${st.periodo === 'ej' && st.ej === e ? 'on' : ''}" data-ej="${e}">EJ${String(e).slice(2)}</button>`).join(' ') +
        ` <button class="te-chip ${st.periodo === 'ltm' ? 'on' : ''}" data-ltm="1">12 meses</button>`;
      $$('#te-per button', app).forEach(b => b.onclick = async () => {
        if (b.dataset.ltm) { st.periodo = 'ltm'; } else { st.periodo = 'ej'; st.ej = +b.dataset.ej; }
        guardar(); app.innerHTML = '<div class="cargando">Recalculando el período…</div>'; vista(app, ctx);
      });
    }

    /* ---------- mapa */
    const svg = $('#te-svg', app), lienzo = $('#te-lienzo', app);
    $('#te-gp', app).innerHTML = PROV.map(p => `<path d="${p.d}" style="fill:#F7F7F5;stroke:none"></path>`).join('');
    $('#te-gd', app).innerHTML = DEP.map(p => `<path class="d" data-id="${esc(p.id)}" d="${p.d}" style="fill:#FFFFFF"></path>`).join('');
    $('#te-gpl', app).innerHTML = PROV.map(p => `<path class="p" d="${p.d}"></path>`).join('');
    $$('path', svg).forEach(p => p.setAttribute('vector-effect', 'non-scaling-stroke'));
    // región de cada departamento: la que más vende ahí
    const regDep = {}, ventaDep = {};
    M.localidades.forEach(l => { if (!l.depto || l.region === 'C') return; const k = l.depto; ventaDep[k] = ventaDep[k] || {}; ventaDep[k][l.region] = (ventaDep[k][l.region] || 0) + (l.ventas || 0); });
    Object.entries(ventaDep).forEach(([k, v]) => { regDep[k] = Object.entries(v).sort((a, b) => b[1] - a[1])[0][0]; });
    const REG = Object.fromEntries(M.regiones.map(r => [r.id, r]));
    const bbReg = id => bb(DEP.filter(d => regDep[d.id] === id).map(d => d.b));
    const ALL = bb(DEP.filter(d => regDep[d.id]).map(d => d.b));
    let vb = null;
    const ajustar = (b, pad = .07) => { const W = lienzo.clientWidth || 800, H = lienzo.clientHeight || 620, w = (b.x1 - b.x0) * (1 + 2 * pad), h = (b.y1 - b.y0) * (1 + 2 * pad), k = Math.max(w / W, h / H);
      return { x: (b.x0 + b.x1) / 2 - W * k / 2, y: (b.y0 + b.y1) / 2 - H * k / 2, w: W * k, h: H * k }; };
    const aplicar = () => { svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`); escalarMarcas(); };
    function animar(d, ms = 600) {
      if (!vb) { vb = d; return aplicar(); }
      const o = { ...vb }, t0 = performance.now(), e = t => 1 - Math.pow(1 - t, 3);
      const paso = t => { const k = Math.min(1, (t - t0) / ms), z = e(k); vb = { x: o.x + (d.x - o.x) * z, y: o.y + (d.y - o.y) * z, w: o.w + (d.w - o.w) * z, h: o.h + (d.h - o.h) * z }; aplicar(); if (k < 1) requestAnimationFrame(paso); };
      requestAnimationFrame(paso);
    }
    const px = () => vb ? vb.w / (lienzo.clientWidth || 800) : 1;
    function escalarMarcas() {
      const k = px();
      $$('circle.l', svg).forEach(c => c.setAttribute('r', (+c.dataset.r) * k));
      $$('rect.pz', svg).forEach(r => { const s = 9 * k; r.setAttribute('x', +r.dataset.x - s / 2); r.setAttribute('y', +r.dataset.y - s / 2); r.setAttribute('width', s); r.setAttribute('height', s); });
      $$('text', svg).forEach(t => { t.setAttribute('font-size', (+t.dataset.fs) * k); t.setAttribute('stroke-width', 3.4 * k); if (t.dataset.dy) t.setAttribute('y', +t.dataset.y0 + (+t.dataset.dy) * k); if (t.dataset.dx) t.setAttribute('x', +t.dataset.x0 + (+t.dataset.dx) * k); });
    }

    function pintarMapa() {
      const r = st.region, gl = $('#te-gl', svg), gt = $('#te-gt', svg);
      const mx = Math.max(...M.regiones.filter(z => z.id !== 'C').map(z => Math.abs(z.eva))) || 1;
      $$('path.d', svg).forEach(p => {
        const rd = regDep[p.dataset.id];
        if (!r) { p.style.fill = rd ? colEVA(REG[rd].eva, mx) : '#FFFFFF'; p.style.opacity = 1; }
        else { p.style.fill = rd === r ? '#EEF1F4' : rd ? '#F7F7F5' : '#FFFFFF'; p.style.opacity = rd === r ? 1 : .55; }
      });
      gl.innerHTML = ''; gt.innerHTML = '';
      if (!r) {
        $('#te-h3', app).textContent = 'EVA por región comercial';
        $('#te-sub', app).textContent = `${M.etiqueta} · cada departamento toma el color de la región que más le vende · tocá una región para abrirla en sus localidades`;
        $('#te-volver', app).style.display = 'none';
        $('#te-ayuda', app).textContent = 'Tocá una región · el color es su EVA (azul crea, rojo destruye)';
        M.regiones.filter(z => z.id !== 'C').forEach(z => {
          // centro de gravedad de la venta de la región (las regiones se entrelazan: el centro de la caja las pisa)
          const ls = M.localidades.filter(l => l.region === z.id && l.lat != null && l.ventas > 0); if (!ls.length) return;
          const sv = ls.reduce((a, l) => a + l.ventas, 0);
          const cx = ls.reduce((a, l) => a + X(l.lon) * l.ventas, 0) / sv, cy = ls.reduce((a, l) => a + Y(l.lat) * l.ventas, 0) / sv;
          gt.insertAdjacentHTML('beforeend', `<circle cx="${cx}" cy="${cy}" r="4" data-r="4" class="l" style="fill:#0D0D0D;pointer-events:none"></circle>`);
          gt.insertAdjacentHTML('beforeend', `<text class="r1" x="${cx}" y="${cy}" data-x0="${cx}" data-y0="${cy}" data-dx="7" data-dy="5" data-fs="16">${esc(z.nombre.split(' ').slice(-1)[0])}</text>`);
        });
        $('#te-regs', app).innerHTML = M.regiones.map(z => `<div class="te-reg" data-r="${esc(z.id)}"><i style="background:${z.id === 'C' ? '#9A9A9A' : colEVA(z.eva, mx)}"></i><b>${esc(z.nombre)}</b><span class="${sg(z.eva)}">${fs(z.eva)}</span><em>${esc(z.plazas.join(' · '))}</em></div>`).join('');
        $('#te-regs', app).style.display = '';
        $$('.te-reg', app).forEach(d => d.onclick = () => abrir('region', d.dataset.r));
        animar(ajustar(ALL));
        $('#te-ley', app).innerHTML = `<span><i style="background:${RO[3]}"></i>destruye valor</span><span><i style="background:${AZ[3]}"></i>crea valor</span><span>intensidad = tamaño del EVA</span><span><i style="background:#fff;border:1px solid #ccc"></i>sin clientes</span>`;
      } else {
        const z = REG[r];
        $('#te-h3', app).textContent = `${z.nombre}: sus localidades`;
        $('#te-sub', app).textContent = `${M.etiqueta} · círculo = localidad (área = venta, color = EVA) · cuadrado negro = plaza · tocá para abrir la ficha`;
        $('#te-volver', app).style.display = '';
        $('#te-regs', app).style.display = 'none';
        $('#te-ayuda', app).textContent = 'Tocá una localidad o una plaza';
        const ls = M.localidades.filter(l => l.region === r && l.lat != null).sort((a, b) => b.ventas - a.ventas);
        const pct = (xs, q) => { const v = xs.slice().sort((a, b) => a - b); return v.length ? v[Math.min(v.length - 1, Math.floor(q * v.length))] : 1; };
        const mv = pct(ls.map(l => Math.max(l.ventas || 0, 0)), .95) || 1, me = pct(ls.map(l => Math.abs(l.eva || 0)), .9) || 1;
        gl.innerHTML = ls.map(l => { const rr = 3.5 + 18 * Math.min(1.35, Math.sqrt(Math.max(l.ventas, 0) / mv));
          return `<circle class="l ${st.nivel === 'localidad' && st.id === l.id ? 'sel' : ''}" data-id="${esc(l.id)}" cx="${X(l.lon)}" cy="${Y(l.lat)}" data-r="${rr}" r="${rr}" style="fill:${colEVA(l.eva, me)};opacity:.95"></circle>`; }).join('') +
          z.plazas.map(p => M.plazas[p]).filter(p => p && p.lat != null).map(p => `<rect class="pz" data-p="${esc(p.nombre)}" data-x="${X(p.lon)}" data-y="${Y(p.lat)}"></rect>`).join('');
        gt.innerHTML = ls.slice(0, 9).map(l => `<text class="r2" x="${X(l.lon)}" y="${Y(l.lat)}" data-x0="${X(l.lon)}" data-y0="${Y(l.lat)}" data-dx="0" data-dy="-12" data-fs="11" text-anchor="middle">${esc(l.nombre)}</text>`).join('') +
          z.plazas.map(p => M.plazas[p]).filter(p => p && p.lat != null).map(p => `<text class="r1" x="${X(p.lon)}" y="${Y(p.lat)}" data-x0="${X(p.lon)}" data-y0="${Y(p.lat)}" data-dx="9" data-dy="4" data-fs="13">${esc(p.nombre)}</text>`).join('');
        // encuadre: las localidades que suman el 90 % de la venta de la región (una localidad lejana no estira el mapa)
        const tv = ls.reduce((a, l) => a + Math.max(l.ventas, 0), 0); let acc = 0; const nucleo = ls.filter(l => { const dentro = acc < .9 * tv; acc += Math.max(l.ventas, 0); return dentro; });
        const b = bb(nucleo.map(l => ({ x0: X(l.lon) - 25, x1: X(l.lon) + 25, y0: Y(l.lat) - 25, y1: Y(l.lat) + 25 })));
        animar(ajustar(b, .06));
        $$('circle.l', gl).forEach(c => { const l = M.localidades.find(x => x.id === c.dataset.id);
          c.onmousemove = ev => verTip(ev, `<b>${esc(l.nombre)}</b><br>${esc(l.provincia || '')} · plaza ${esc(l.plaza || '–')}<br>Venta USD ${fu(l.ventas)} · ${nf(l.clientes)} clientes<br>EVA <span class="${sg(l.eva)}">${fs(l.eva)}</span> · ROIC ${fp(l.roic)}<br>Cobro ${nf(l.dias_cobro)} días · margen de factura ${fp(l.mb_factura)}`);
          c.onmouseleave = ocultar; c.onclick = () => { ocultar(); abrir('localidad', l.id); }; });
        $$('rect.pz', gl).forEach(x => { const p = M.plazas[x.dataset.p];
          x.onmousemove = ev => verTip(ev, `<b>Plaza ${esc(p.nombre)}</b><br>Venta USD ${fu(p.ventas)}<br>EVA <span class="${sg(p.eva)}">${fs(p.eva)}</span> · ROIC ${fp(p.roic)}`);
          x.onmouseleave = ocultar; x.onclick = () => { ocultar(); abrir('plaza', p.nombre); }; });
        $('#te-ley', app).innerHTML = `<span><i style="background:${RO[3]};border-radius:50%"></i>localidad que destruye</span><span><i style="background:${AZ[3]};border-radius:50%"></i>localidad que crea</span><span><i style="background:#0D0D0D"></i>plaza</span><span>área del círculo = venta</span>`;
      }
      setTimeout(escalarMarcas, 30);
    }
    $$('path.d', svg).forEach(p => {
      p.onmousemove = ev => { const rd = regDep[p.dataset.id]; if (!rd) return ocultar(); const z = REG[rd];
        verTip(ev, `<b>${esc(z.nombre)}</b><br>${esc(DEP.find(d => d.id === p.dataset.id).n)}<br>EVA <span class="${sg(z.eva)}">${fs(z.eva)}</span> · ROIC ${fp(z.roic)}<br>Plazas: ${esc(z.plazas.join(', '))}`); };
      p.onmouseleave = ocultar;
      p.onclick = () => { const rd = regDep[p.dataset.id]; if (rd && (!st.region || rd !== st.region)) { ocultar(); abrir('region', rd); } };
    });
    $('#te-volver', app).onclick = () => abrir('empresa', '');
    new ResizeObserver(() => { if (vb) escalarMarcas(); }).observe(lienzo);

    /* ---------- migas y navegación */
    let F = null;
    function migas() {
      const p = [`<a data-n="empresa" data-i="">DESAB</a>`];
      if (st.region) p.push(`<a data-n="region" data-i="${esc(st.region)}">${esc((REG[st.region] || {}).nombre)}</a>`);
      if (['plaza', 'localidad', 'cliente'].includes(st.nivel) && F) p.push(`<b>${esc(NIV[st.nivel])}: ${esc(F.entidad.nombre)}</b>`);
      $('#te-migas', app).innerHTML = p.join(' › ');
      $$('#te-migas a', app).forEach(a => a.onclick = () => abrir(a.dataset.n, a.dataset.i));
    }
    async function abrir(nivel, id) {
      st.nivel = nivel; st.id = id;
      if (nivel === 'empresa') st.region = null;
      if (nivel === 'region') st.region = id;
      if (nivel === 'plaza') st.region = (M.plazas[id] || {}).region || st.region;
      if (nivel === 'localidad') st.region = id.split('|')[0];
      guardar(); pintarMapa();
      $('#te-ver', app).innerHTML = '<div class="cargando" style="padding:40px 0;font-size:16px">Leyendo la ficha…</div>';
      try { F = await cache(`te-f-${q()}-${nivel}-${id}`, () => api(`/api/pentagono/territorio/ficha?${q()}&nivel=${nivel}&id=${encodeURIComponent(id)}`)); }
      catch (e) { $('#te-ver', app).innerHTML = `<div class="aviso">${esc(e.message || e)}</div>`; return; }
      if (!vivo()) return;
      migas(); veredicto(); ficha();
    }

    /* ---------- veredicto (capa de explicación) */
    function veredicto() {
      const c = F.conclusion, e = F.entidad;
      $('#te-ver', app).innerHTML = `<div class="te-l">${esc(NIV[F.nivel])} · veredicto</div><h2>${esc(c.titulo)}</h2><p class="baj">${esc(c.bajada)}</p>
        ${c.porque.length ? `<h4>${F.nivel === 'empresa' ? 'Dónde, región por región' : 'Por qué, contra ' + esc(F.puente.referencia || '')}</h4><ul>${c.porque.map(p => `<li class="${p.signo === '-' ? 'm' : 'p'}">${esc(p.texto)}</li>`).join('')}</ul>` : ''}
        ${c.modelo && c.modelo.length ? `<h4>Lo que dice el modelo de localidades</h4><ul>${c.modelo.map(p => `<li class="${p.signo === '-' ? 'm' : 'p'}">${esc(p.texto)}</li>`).join('')}</ul>` : ''}
        ${c.reglas_falladas.length ? `<h4>Reglas que no se cumplen y qué hacer</h4><ul>${c.reglas_falladas.map(r => `<li class="r"><b>${esc(r.id)} · ${esc(r.nombre)}.</b> ${esc(r.accion || '')}</li>`).join('')}</ul>` : '<h4>Reglas</h4><p class="te-mini">Cumple todas las reglas del territorio.</p>'}
        <p class="cap">Capa simbólica: reglas con umbral, dueño y cita. Capa estadística: regresión y árbol sobre ${nf(M.modelo.n)} localidades (R² ${nf((M.modelo.r2 || 0) * 100)} %). Explicación: puente exacto contra la referencia, sin residuo.</p>`;
    }

    /* ---------- ficha completa */
    function ficha() {
      const e = F.entidad, r = F.referencia, V = e.ventas || 0, el = $('#te-ficha', app);
      const pv = (a, b) => a == null || !b ? null : a / b;
      // árbol de valor
      const nodo = (cls, n, v, ref, x, ir) => `<div class="te-nodo ${cls} ${ir ? 'clic' : ''}" ${ir ? `data-ir="${ir}"` : ''}><span class="n">${n}</span><span class="v ${typeof v === 'number' && cls !== 'h1x' ? '' : ''}">${v}</span><span class="r">${ref}</span><span class="x">${x || ''}</span></div>`;
      const usd = (a, cl) => `<span class="${cl ? sg(a) : ''}">USD ${fu(a)}</span>`;
      const vsr = (a, b, inv) => { if (a == null || b == null) return ''; const d = a - b; return `<span class="${(inv ? -d : d) >= 0 ? 'pos' : 'neg'}">${fpp(d)}</span> vs. ref.`; };
      const arbol = [
        nodo('h1', 'EVA', usd(e.eva, 1), `ref. ${fp(pv(r.eva, r.ventas))} de la venta`, `= NOPAT − WACC × capital + subsidio · ${fp(pv(e.eva, V))} de la venta`),
        nodo('h2', 'ROIC', fp(e.roic), `WACC ${fp(F.wacc, 2)}`, `spread <span class="${sg(e.spread)}">${fpp(e.spread)}</span> · ref. ROIC ${fp(r.roic)}`),
        nodo('h2', 'NOPAT', usd(e.nopat), fp(pv(e.nopat, V)) + ' de la venta', vsr(pv(e.nopat, V), pv(r.nopat, r.ventas)) + ' · (EBIT + financiación de proveedores) × (1 − 35 %)', 'te-s-er'),
        nodo('h3', 'Margen bruto', usd(e.mb), fp(pv(e.mb, V)), vsr(pv(e.mb, V), pv(r.mb, r.ventas)), 'te-s-er'),
        nodo('h3', 'Bonificaciones y recuperos', usd(e.bonif), fp(pv(e.bonif, V)), vsr(pv(e.bonif, V), pv(r.bonif, r.ventas)), 'te-s-er'),
        nodo('h3', 'Gastos directos + estructura central', usd(e.gastos + e.central), fp(pv(e.gastos + e.central, V)), vsr(pv(e.gastos + e.central, V), pv(r.gastos + r.central, r.ventas)), 'te-s-er'),
        nodo('h3', 'Financiación de proveedores', usd(e.fin), fp(pv(e.fin, V)), vsr(pv(e.fin, V), pv(r.fin, r.ventas)), 'te-s-er'),
        nodo('h2', 'Capital empleado', usd(e.capital), `rotación ${nf(e.rotacion, 2)} veces`, `ref. ${nf(r.rotacion, 2)} · cargo WACC × capital = USD ${fu(e.cargo)}`, 'te-s-cap'),
        nodo('h3', 'Clientes (deudores)', usd(e.deudores), nf(e.dias_cobro) + ' días', `ref. ${nf(r.dias_cobro)} días · ${fp(pv(e.deudores, e.capital), 0)} del capital`, 'te-s-cli'),
        nodo('h3', 'Stock', usd(e.stock), nf(e.dias_stock) + ' días', `ref. ${nf(r.dias_stock)} días · ${fp(pv(e.stock, e.capital), 0)} del capital`, 'te-s-cap'),
        nodo('h3', 'Bienes de uso', usd(e.bienes_uso), fp(pv(e.bienes_uso, e.capital), 0) + ' del capital', 'repartidos por venta (ver bienes de uso por ubicación)', 'te-s-bu'),
        nodo('h3', 'Caja operativa', usd(e.caja_op), fp(pv(e.caja_op, e.capital), 0) + ' del capital', 'por venta'),
        nodo('h3', 'Proveedores (fuente, no se restan)', `<span class="te-mini">USD ${fu(e.proveedores)}</span>`, fp(e.prov_capital, 0) + ' del capital', `con costo USD ${fu(e.proveedores_con_costo)}; su financiación entra al NOPAT y su costo al WACC`, 'te-s-prov')
      ].join('');

      // estado de resultados
      const erRows = F.er.map(x => { const fin = x.c === 'eva', tot = x.total;
        const bar = x.dif == null ? '' : `<span class="te-barra" style="width:${Math.min(60, Math.abs(x.dif) * 1500)}px;background:${x.dif >= 0 ? 'var(--sube)' : 'var(--baja)'}"></span>`;
        return `<tr class="${tot ? 't' : ''} ${fin ? 'fin' : ''}"><td>${esc(x.n)}</td><td class="${tot ? sg(x.usd) : ''}">${fu(x.usd)}</td><td>${x.pv == null ? '–' : nf(x.pv * 100, 1)}</td><td style="color:var(--gris)">${x.pv_ref == null ? '–' : nf(x.pv_ref * 100, 1)}</td><td class="${sg(x.dif)}">${x.dif == null || x.c === 'ventas' ? '' : fpp(x.dif)}</td><td style="text-align:left">${x.c === 'ventas' ? '' : bar}</td></tr>`; }).join('');

      // características
      const car = F.caracteristicas.map(c => `<tr><td><span class="te-dot ${c.estado || 'nd'}"></span>${esc(c.n)}</td><td>${(FMT[c.u] || FMT.x)(c.valor)}</td><td style="color:var(--gris)">${(FMT[c.u] || FMT.x)(c.ref)}</td><td class="te-mini" style="text-align:left">${c.mejor ? (c.mejor === 'bajo' ? 'mejor si es menor' : 'mejor si es mayor') : 'perfil'}</td></tr>`).join('');
      // reglas
      const reg = F.reglas.map(x => `<tr><td class="izq"><b>${esc(x.id)}</b> · ${esc(x.nombre)}<div class="te-cita">${(x.fuentes || []).map(f => `${esc(f.autor)}, ${esc(f.libro)} (DOC ${f.doc}, p. ${f.pagina})`).join(' · ')}</div></td>
          <td>${(FMT[x.u] || FMT.x)(x.valor)}</td><td>${esc(x.op)} ${(FMT[x.u] || FMT.x)(x.umbral)}</td><td class="${x.cumple ? 'te-ok' : 'te-no'}">${x.cumple ? 'cumple' : 'no cumple'}</td>
          <td class="${sg(x.impacto)}">${x.impacto == null ? '' : fs(x.impacto)}</td><td class="izq te-mini">${esc(x.duenio)}</td></tr>`).join('');
      // capital: clientes, proveedores, bienes de uso
      const cap = F.capital, bu = cap.bienes_uso || {};
      const cli = cap.deudores_top.map(c => `<tr class="clic" data-cli="${esc(c.id)}"><td>${esc(c.n)}<div class="te-mini">${esc(c.localidad || '')}</div></td><td>${fu(c.deudores)}</td><td>${c.dias == null ? '–' : nf(c.dias)}</td><td>${fu(c.ventas)}</td><td class="${sg(c.eva)}">${fs(c.eva)}</td></tr>`).join('');
      const pmax = Math.max(...cap.proveedores.map(p => p.peso), .01);
      const prov = cap.proveedores.map(p => `<tr><td>${esc(p.n)}</td><td>${fu(p.costo)}</td><td style="text-align:left"><span class="te-barra" style="width:${p.peso / pmax * 90}px;background:var(--c1)"></span> ${fp(p.peso, 0)}</td><td>${fu(p.proveedores)}</td></tr>`).join('');
      const hijos = F.hijos || [];
      const hij = hijos.map(h => `<tr class="clic" data-niv="${h.nivel}" data-id="${esc(h.id)}"><td>${esc(h.nombre)}<div class="te-mini">${esc(NIV[h.nivel])}</div></td><td>${fu(h.ventas)}</td><td>${h.clientes == null ? '' : nf(h.clientes)}</td><td>${fp(h.margen_nopat)}</td><td>${nf(h.rotacion, 2)}</td><td>${fp(h.roic)}</td><td>${h.dias_cobro == null ? '–' : nf(h.dias_cobro)}</td><td class="${sg(h.eva)}"><b>${fs(h.eva)}</b></td></tr>`).join('');
      const clis = (F.clientes || []).map(c => `<tr class="clic" data-cli="${esc(c.id)}"><td>${esc(c.n)}<div class="te-mini">${esc(c.localidad || '')}</div></td><td>${fu(c.ventas)}</td><td>${fp(c.mb)}</td><td>${c.dias == null ? '–' : nf(c.dias)}</td><td>${fp(c.roic)}</td><td class="${sg(c.eva)}"><b>${fs(c.eva)}</b></td></tr>`).join('');
      const mod = M.modelo || {};
      const conModelo = ['empresa', 'region'].includes(F.nivel) && mod.coef;

      el.innerHTML = `
        <div class="te-sec regla-roja" style="margin-top:46px"></div>
        <h2 class="tit2" style="margin-top:0">Árbol de valor</h2><p class="lead">Del EVA a sus componentes: ROIC contra WACC, NOPAT y capital, y el capital en clientes, stock, bienes de uso y caja, con los proveedores como fuente. A la derecha, la diferencia contra ${esc(F.puente.referencia || 'la referencia')} por cada 100 de venta. Tocá una rama para ir a su detalle.</p>
        <div class="te-arbol">${arbol}</div>
        <div class="te-sec" id="te-s-er"><div class="regla-roja"></div><h2>Estado de resultados</h2>
          <p class="lead">Lo que justifica el NOPAT. Cada renglón en USD y por cada 100 de venta, contra ${esc(F.puente.referencia || 'la referencia')}; la barra muestra cuánto se aparta: verde a favor, rojo en contra.</p>
          <div class="te-g2"><table class="te-er"><thead><tr><th>${esc(e.nombre)}</th><th>USD</th><th>c/100</th><th>Ref.</th><th>Dif.</th><th></th></tr></thead><tbody>${erRows}</tbody></table>
          <div class="graf"><h3>Del margen bruto al EVA</h3><p class="sub">millones de USD, ${esc(F.etiqueta)}: lo verde suma, lo rojo resta</p><div class="lienzo" id="te-casc" style="height:380px"></div></div></div>
          <div class="graf" style="margin-top:26px"><h3>Por qué difiere de ${esc(F.puente.referencia || 'la referencia')}</h3><p class="sub">Puente exacto: EVA propio − EVA que daría con los ratios de la referencia a la misma venta = Σ de estas piezas (sin residuo)</p><div class="lienzo" id="te-puente" style="height:330px"></div></div></div>
        <div class="te-sec" id="te-s-cap"><div class="regla-roja"></div><h2>El capital y quién lo forma</h2>
          <p class="lead">Capital ${esc(e.nombre)}: USD ${fu(e.capital)} (clientes ${fp(pv(e.deudores, e.capital), 0)}, stock ${fp(pv(e.stock, e.capital), 0)}, bienes de uso ${fp(pv(e.bienes_uso, e.capital), 0)}, caja ${fp(pv(e.caja_op, e.capital), 0)}). Los proveedores financian el ${fp(e.prov_capital, 0)}: no se restan, entran al WACC.</p>
          <div class="te-g2">
            <div id="te-s-cli"><div class="graf"><h3>Clientes que más capital usan</h3><p class="sub">Saldo promedio de cuenta corriente del período · tocá para abrir el cliente</p></div>
              <div class="tabla-env" style="max-height:420px"><table class="t"><thead><tr><th>Cliente</th><th>Deuda</th><th>Días</th><th>Venta</th><th>EVA</th></tr></thead><tbody>${cli || '<tr><td colspan="5">Sin clientes</td></tr>'}</tbody></table></div></div>
            <div id="te-s-prov"><div class="graf"><h3>Proveedores de lo vendido</h3><p class="sub">Costo por compañía del artículo; la deuda con proveedores se reparte con ese peso</p></div>
              <div class="tabla-env" style="max-height:420px"><table class="t"><thead><tr><th>Proveedor</th><th>Costo</th><th>Peso</th><th>Le financia</th></tr></thead><tbody>${prov || '<tr><td colspan="4">Sin compras</td></tr>'}</tbody></table></div></div>
          </div>
          <div id="te-s-bu" style="margin-top:26px">${bu.clases ? `<div class="graf"><h3>Bienes de uso: lo que se carga y lo que está</h3><p class="sub">${esc(bu.criterio)}</p></div>
            <div class="kpis k4">${[ctx.kpi('Cargado por venta (EVA oficial)', 'USD ' + fu(bu.asignado), 'parte de los bienes de uso de la empresa'),
              ctx.kpi('Por ubicación (registro)', 'USD ' + fu(bu.por_ubicacion), `${nf(bu.n)} bienes · edad media ${nf(bu.edad, 0)} años`),
              ctx.kpi('Efecto en el EVA si se asignara por ubicación', `<span class="${sg(bu.efecto_eva)}">${fs(bu.efecto_eva)}</span>`, 'WACC × diferencia de capital'),
              ctx.kpi('Ya amortizados', fp(bu.amortizados, 0), 'del valor de origen de sus bienes')].join('')}</div>
            <div class="te-g2"><div><div class="tabla-env" style="max-height:340px"><table class="t"><thead><tr><th>Clase</th><th>Bienes</th><th>Origen</th><th>Residual</th><th>Amort. del ej.</th></tr></thead><tbody>${bu.clases.map(c => `<tr><td>${esc(c.n)}</td><td>${nf(c.bienes)}</td><td>${fu(c.vo)}</td><td>${fu(c.res)}</td><td>${fu(c.amort)}</td></tr>`).join('') || '<tr><td colspan="5">Sin bienes asignados a sus sucursales</td></tr>'}</tbody></table></div></div>
            <div><div class="tabla-env" style="max-height:340px"><table class="t"><thead><tr><th>Mayores bienes</th><th>Año</th><th>Residual</th><th>Sucursal</th></tr></thead><tbody>${(bu.mayores || []).map(m => `<tr><td class="izq" style="min-width:220px">${esc((m.desc || m.bien).slice(0, 70))}<div class="te-mini">${esc(m.clase)}</div></td><td>${esc(m.anio)}</td><td>${fu(m.res)}</td><td class="te-mini">${esc(m.sucursal)}</td></tr>`).join('')}</tbody></table></div></div></div>
            <p class="te-mini">${esc(bu.fuente)}. Bienes centrales (planta de fertilizantes, oficinas, TIC): USD ${fu(bu.central)} de residual que hoy se reparte por venta.</p>` : `<p class="te-mini">Bienes de uso de esta entidad: USD ${fu(e.bienes_uso)}, repartidos por venta (el registro de Contabilidad se abre por plaza y región).</p>`}</div>
        </div>
        <div class="te-sec"><div class="regla-roja"></div><h2>Cómo son sus clientes</h2>
          <p class="lead">Características de la cartera contra ${esc(F.puente.referencia || 'la referencia')}. Punto verde: mejor que la referencia por más de 10 %; rojo: peor.</p>
          <div class="te-g2"><div><div class="tabla-env" style="max-height:560px"><table class="t"><thead><tr><th>Característica</th><th>Valor</th><th>Ref.</th><th></th></tr></thead><tbody>${car}</tbody></table></div></div>
            <div><div class="graf"><h3>Curva ballena de sus clientes</h3><p class="sub">EVA acumulado ordenando de los que más crean a los que más destruyen · ${nf(F.ballena.n)} clientes</p><div class="lienzo" id="te-ballena" style="height:300px"></div></div>
              <p class="te-mini">Los que crean suman USD ${fu(F.ballena.crean)}; los que destruyen restan ${fu(Math.abs(F.ballena.destruyen))}. El pico de la curva (USD ${fu(F.ballena.max)}) es lo que valdría la cartera sin los que destruyen, antes de reasignar costos.</p></div></div></div>
        ${hijos.length ? `<div class="te-sec"><div class="regla-roja"></div><h2>${F.nivel === 'empresa' ? 'Regiones' : F.nivel === 'region' ? 'Plazas y localidades de la región' : 'Localidades de la plaza'}</h2>
          <p class="lead">Margen NOPAT × rotación = ROIC. Arriba a la derecha de la curva del WACC se crea valor. Tocá un punto o una fila para abrirla.</p>
          <div class="te-g2"><div class="graf"><h3>Mapa margen × rotación</h3><p class="sub">tamaño = venta · color = EVA</p><div class="lienzo" id="te-disp" style="height:380px"></div></div>
          <div><div class="tabla-env" style="max-height:440px"><table class="t"><thead><tr><th>Entidad</th><th>Venta</th><th>Clientes</th><th>Margen NOPAT</th><th>Rotación</th><th>ROIC</th><th>Días cobro</th><th>EVA</th></tr></thead><tbody>${hij}</tbody></table></div></div></div></div>` : ''}
        ${clis ? `<div class="te-sec"><div class="regla-roja"></div><h2>Los que más crean y los que más destruyen</h2><p class="lead">Quince arriba y quince abajo. Tocá un cliente para ver su ficha.</p>
          <div class="tabla-env" style="max-height:520px"><table class="t"><thead><tr><th>Cliente</th><th>Venta</th><th>Margen factura</th><th>Días cobro</th><th>ROIC</th><th>EVA</th></tr></thead><tbody>${clis}</tbody></table></div></div>` : ''}
        <div class="te-sec"><div class="regla-roja"></div><h2>Reglas del territorio (capa simbólica)</h2>
          <p class="lead">Cada regla tiene fórmula, umbral, dueño y fuente. El impacto es la pieza del puente que la regla explica, cuando la hay.</p>
          <div class="tabla-env"><table class="t te-regla"><thead><tr><th>Regla</th><th>Valor</th><th>Umbral</th><th>Estado</th><th>Impacto</th><th>Dueño</th></tr></thead><tbody>${reg}</tbody></table></div></div>
        ${conModelo ? `<div class="te-sec"><div class="regla-roja"></div><h2>Qué explica el EVA de una localidad (capa estadística)</h2>
          <p class="lead">${esc(mod.metodo || '')} Explica el ${nf((mod.r2 || 0) * 100)} % de la variación del EVA por cada USD vendido entre ${nf(mod.n)} localidades.</p>
          <div class="te-g2"><div class="graf"><h3>Peso de cada característica</h3><p class="sub">puntos de margen EVA por un desvío de la característica (β estandarizado)</p><div class="lienzo" id="te-coef" style="height:380px"></div></div>
            <div><div class="graf"><h3>Reglas aprendidas (árbol de decisión)</h3><p class="sub">cada hoja: condición → EVA por cada 100 de venta y EVA total de sus localidades</p></div>
              <div class="te-arbolm">${(mod.reglas || []).filter(x => x.si).map(x => `<div class="h"><span class="si">Si ${x.si.map(c => `${esc(c.n.toLowerCase())} ${c.op} ${(FMT[c.u] || FMT.x)(c.valor)}`).join(' y ')}<div class="te-mini">${nf(x.localidades)} localidades · venta USD ${fu(x.ventas)} · p. ej. ${esc(x.ejemplos.slice(0, 3).join(', '))}</div></span><span class="ent ${sg(x.margen_eva)}">${nf(x.margen_eva * 100, 2)} c/100<div class="te-mini ${sg(x.eva)}">${fs(x.eva)}</div></span></div>`).join('')}</div></div></div></div>` : ''}
        ${F.aportes_modelo ? `<div class="te-sec"><div class="regla-roja"></div><h2>Esta localidad según el modelo</h2><p class="lead">Aporte de cada característica al EVA de la localidad contra el promedio de las localidades (β × desvío × venta).</p>
          <div class="graf"><div class="lienzo" id="te-aport" style="height:360px"></div></div></div>` : ''}
        <p class="te-mini" style="margin-top:30px">Regiones: ${esc(M.fuente_regiones)}. ${M.cruces.map(c => `${esc(c.plaza)} tiene sucursales en ${esc(c.region)} (${esc(c.sucursales.join(', '))}, venta USD ${fu(c.venta)}): la plaza queda en la región de la mayoría de su venta.`).join(' ')}
          Conciliación: Σ regiones ${fs(M.conciliacion.regiones)} = Σ plazas ${fs(M.conciliacion.plazas)} = Σ clientes ${fs(M.conciliacion.clientes)} + plazas sin clientes en factura (Granos) ${fs(M.conciliacion.sin_clientes)}.
          ${M.conciliacion.empresa != null ? `EVA de la empresa ${fs(M.conciliacion.empresa)}: la diferencia (${fs(M.conciliacion.sin_asignar)}) son rentas de la macro sin asignar.` : ''}</p>`;

      // gráficos
      const m = v => (v || 0) / 1e6;
      G.cascada('#te-casc', [
        { n: 'Margen bruto', v: m(e.mb), total: true }, { n: 'Bonificaciones', v: m(e.bonif) }, { n: 'Gastos directos', v: m(e.gastos) }, { n: 'Estructura central', v: m(e.central) },
        ...(Math.abs(e.otros || 0) > 1 ? [{ n: 'Otros', v: m(e.otros) }] : []),
        { n: 'Financiación proveedores', v: m(e.fin) }, { n: 'Impuesto', v: m(e.impuesto) }, { n: 'NOPAT', v: m(e.nopat), total: true },
        { n: 'Cargo por el capital', v: -m(e.cargo) }, ...(Math.abs(e.subsidio || 0) > 1 ? [{ n: 'Subsidio', v: m(e.subsidio) }] : []), { n: 'EVA', v: m(e.eva), total: true, color: e.eva >= 0 ? '#1F7A5A' : '#C8102E' }
      ], { unidad: 'M', periodo: F.etiqueta, medida: 'Margen bruto → EVA' });
      const pz = (F.puente.piezas || []).filter(p => Math.abs(p.usd) >= 1).sort((a, b) => a.usd - b.usd);
      if (pz.length) G.barras('#te-puente', { cats: pz.map(p => p.n), series: [{ n: 'Aporte al EVA contra la referencia', d: pz.map(p => p.usd), colores: pz.map(p => p.usd >= 0 ? '#1F7A5A' : '#C8102E'),
        tips: pz.map(p => G.tTip(p.n, [['Aporte', 'USD ' + fs(p.usd)], ['Propio', fp(Math.abs(p.ratio)) + ' de la venta'], ['Referencia', fp(Math.abs(p.ratio_ref)) + ' de la venta']])) }] },
        { horizontal: true, unidad: 'usd', etiq: 190, periodo: `EVA a ratios de la referencia USD ${fu(F.puente.eva_a_ref)} → propio USD ${fu(F.puente.eva)}` });
      else $('#te-puente', app).innerHTML = '<p class="te-mini" style="padding:40px 0">Es la referencia: no hay puente.</p>';
      if (F.ballena.acum && F.ballena.acum.length > 2) G.lineas('#te-ballena', { x: F.ballena.acum.map((_, i) => Math.round((i + 1) * F.ballena.n / F.ballena.acum.length)), series: [{ n: 'EVA acumulado', d: F.ballena.acum.map(v => v / 1e6), color: '#1F4E79', area: true }] }, { unidad: 'M', periodo: 'clientes ordenados por EVA' });
      if (hijos.length) {
        const hm = Math.max(...hijos.map(h => Math.abs(h.ventas || 0)), 1), em = Math.max(...hijos.map(h => Math.abs(h.eva || 0)), 1);
        const pts = hijos.filter(h => h.rotacion != null && h.margen_nopat != null && h.rotacion < 20).map(h => ({ x: h.rotacion, y: h.margen_nopat, n: h.nombre, r: 6 + 26 * Math.sqrt(Math.max(h.ventas, 0) / hm), color: colEVA(h.eva, em * .6), h,
          tip: G.tTip(h.nombre, [['Margen NOPAT', fp(h.margen_nopat)], ['Rotación', nf(h.rotacion, 2) + ' veces'], ['ROIC', fp(h.roic)], ['EVA', 'USD ' + fs(h.eva)]]) }));
        const r0 = e.rotacion || 1;
        G.dispersion('#te-disp', { puntos: pts }, { ux: 'x', uy: 'p', xt: 'Rotación del capital (venta anual ÷ capital)', yt: 'Margen NOPAT', etiquetas: true, rotular: Math.min(pts.length, 10),
          cuadrantes: { x0: r0, y0: F.wacc / r0, textos: ['margen sin rotación', 'crea valor', 'destruye valor', 'rotación sin margen'] }, alClic: p => abrirHijo(p.h.nivel, p.h.id), periodo: F.etiqueta });
      }
      if (conModelo) { const cs = mod.coef.slice().sort((a, b) => a.beta - b.beta);
        G.barras('#te-coef', { cats: cs.map(c => c.n), series: [{ n: 'β estandarizado', d: cs.map(c => c.beta * 100), colores: cs.map(c => c.beta >= 0 ? '#1F7A5A' : '#C8102E'),
          tips: cs.map(c => G.tTip(c.n, [['β', nf(c.beta * 100, 2) + ' c/100 por desvío'], ['Correlación simple', c.corr == null ? '–' : nf(c.corr, 2)], ['Media', (FMT[c.u] || FMT.x)(c.media)], ['Desvío', (FMT[c.u] || FMT.x)(c.desvio)]])) }] },
          { horizontal: true, unidad: 'e', etiq: 190, periodo: `R² ${nf(mod.r2 * 100)} % · ${nf(mod.n)} localidades` }); }
      if (F.aportes_modelo) { const a = F.aportes_modelo.slice().sort((x, y) => x.usd - y.usd);
        G.barras('#te-aport', { cats: a.map(x => x.n), series: [{ n: 'Aporte al EVA', d: a.map(x => x.usd), colores: a.map(x => x.usd >= 0 ? '#1F7A5A' : '#C8102E'),
          tips: a.map(x => G.tTip(x.n, [['Aporte', 'USD ' + fs(x.usd)], ['Valor', (FMT[(F.caracteristicas.find(c => c.c === x.x) || {}).u] || FMT.x)(x.valor)], ['Promedio', (FMT[(F.caracteristicas.find(c => c.c === x.x) || {}).u] || FMT.x)(x.media)]])) }] },
          { horizontal: true, unidad: 'usd', etiq: 190 }); }

      // navegación
      $$('[data-ir]', el).forEach(n => n.onclick = () => { const t = $('#' + n.dataset.ir, app); if (t) t.scrollIntoView({ behavior: 'smooth', block: 'start' }); });
      $$('tr[data-niv]', el).forEach(tr => tr.onclick = () => abrirHijo(tr.dataset.niv, tr.dataset.id));
      $$('tr[data-cli]', el).forEach(tr => tr.onclick = () => abrirHijo('cliente', tr.dataset.cli));
    }
    const abrirHijo = (n, id) => { abrir(n, id); setTimeout(() => $('#te-migas', app).scrollIntoView({ behavior: 'smooth', block: 'start' }), 60); };

    encabezado();
    await abrir(st.nivel || 'empresa', st.id || '');
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['territorio', 'Valor por región y localidad', (app, ctx) => vista(app, ctx)]);
})();
