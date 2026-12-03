/* Tablero de la Dirección · Mapa de la región.
   Plazas (EVA por plaza de rentabilidad.plazas_meses, la fuente única), participación de mercado por departamento (mercado/),
   clientes y proveedores por localidad (código postal del ERP, ubicado con georef) y zonas de los vendedores, en un solo mapa.
   Uso: window.MAPA.vista(app, { S, api, cache, D }). MapLibre GL 4.7.1 sobre OpenFreeMap (o CARTO); sin internet, SVG propio. */
(function () {
  const ML = 'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl';
  const BASE_VECTOR = 'https://tiles.openfreemap.org/styles/positron';
  const BASE_RASTER = {
    version: 8, sources: { carto: { type: 'raster', tileSize: 256, attribution: '© OpenStreetMap · © CARTO',
      tiles: ['a', 'b', 'c'].map(s => `https://${s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png`) } },
    layers: [{ id: 'carto', type: 'raster', source: 'carto' }]
  };
  const GRUPOS = ['Ventas', 'Costo de ventas', 'Bonificaciones de proveedores', 'Recuperos y servicios', 'Otros ingresos operativos',
    'Sueldos y cargas', 'Gastos fijos', 'Gastos semifijos y no recurrentes', 'Gastos variables', 'Amortizaciones'];
  // colores de datos: azul crea, rojo de dato destruye (pedido del Directorio), verde sólo para lo seleccionado; sin celeste ni dorado
  const COL = { crea: '#1D5A99', destruye: '#B8282E', cliCrea: '#4F87C3', cliDestr: '#D46A6E', prov: '#3A3A3A', zona: '#333333', especial: '#1F7A5A',
    seq: ['#EEF3F9', '#C9DAEE', '#94B6DD', '#4F87C3', '#1D5A99'], borde: '#B9B4AC' };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const leer = k => { try { return JSON.parse(localStorage.getItem('mp-' + k)); } catch (e) { return null; } };
  const guardar = (k, v) => { try { localStorage.setItem('mp-' + k, JSON.stringify(v)); } catch (e) { } };
  const NUM = ['', 'Una', 'Dos', 'Tres', 'Cuatro', 'Cinco'];

  /* ------------------------------------------------------------------ estilos propios (prefijo mp-) */
  function estilos() {
    if ($('#mp-estilos')) return;
    const s = document.createElement('style'); s.id = 'mp-estilos';
    s.textContent = `
.mp-ctrl{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;margin:14px 0 16px;font-size:12.5px;color:var(--tinta2)}
.mp-g{display:inline-flex;align-items:center;gap:8px;white-space:nowrap}
.mp-capas{display:flex;flex-wrap:wrap;gap:6px}
.mp-capa{display:inline-flex;align-items:center;gap:7px;border:1px solid var(--regla);background:var(--papel);padding:5px 10px;font-size:12.5px;cursor:pointer;color:var(--gris)}
.mp-capa i{width:11px;height:11px;border-radius:50%;border:1.5px solid currentColor;display:inline-block}
.mp-capa.on{border-color:var(--tinta);color:var(--tinta);font-weight:600}
.mp-capa.on i{background:currentColor}
.mp-cuerpo{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:28px;align-items:start}
@media (max-width:1060px){.mp-cuerpo{grid-template-columns:minmax(0,1fr)}}
.mp-lienzo{position:relative;height:640px;border-top:1px solid var(--grilla);border-bottom:1px solid var(--grilla);background:#F7F7F5;overflow:hidden}
@media (max-width:700px){.mp-lienzo{height:460px}}
.mp-lienzo .maplibregl-ctrl-attrib{font-size:10px}
.mp-tip{position:fixed;z-index:60;pointer-events:none;background:var(--papel);border:1px solid var(--tinta);padding:8px 10px;font-size:12px;line-height:1.45;max-width:320px;color:var(--tinta);display:none}
.mp-tip b{font-family:var(--serif);font-size:14.5px}
.mp-tip .op{color:var(--gris);font-size:11px;margin-top:4px;border-top:1px solid var(--grilla);padding-top:4px;font-variant-numeric:tabular-nums}
.mp-tip table{border-collapse:collapse;margin-top:2px} .mp-tip td{padding:0 0 0 10px;text-align:right;font-variant-numeric:tabular-nums} .mp-tip td:first-child{padding:0;text-align:left;color:var(--gris)}
.mp-pz{position:relative;cursor:pointer}
.mp-pz .o{border-radius:50%;border:1.5px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.25);transform:translate(-50%,-50%);position:absolute;left:0;top:0}
.mp-pz .o.sel{box-shadow:0 0 0 1.5px #fff}
.mp-pz .o.sel::after{content:"";position:absolute;inset:-8px;border:3px solid #0D0D0D;border-radius:0;box-shadow:0 0 0 2px #fff}
.mp-cz{margin-top:34px;border-top:2px solid var(--tinta);padding-top:10px}
.mp-cz .kick{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.09em;color:var(--tinta2);display:flex;align-items:center;gap:8px}
.mp-cz .kick i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.mp-cz h2{font:400 30px/1.15 var(--serif);margin:6px 0 6px;max-width:1050px}
.mp-cz .baj{font:italic 18px/1.45 var(--serif);color:var(--tinta2);margin:0 0 12px;max-width:980px}
.mp-cz .bloque{border-top:1px solid var(--tinta);position:relative;padding-top:10px;margin:22px 0 6px}
.mp-cz .bloque:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.mp-cz .bloque h3{font:700 15px var(--sans);margin:2px 0 2px}.mp-cz .bloque .sub{font-size:12.5px;color:var(--gris);margin:0 0 6px}
.mp-cz .gz{width:100%;height:340px}.mp-cz .fte{font-size:11.5px;color:var(--gris);margin-top:4px;line-height:1.45}
.mp-cz .lect{font:15px/1.55 var(--serif);max-width:960px;margin:8px 0}.mp-cz .lect b{font-family:var(--sans);font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-right:6px}
.mp-cz .dos{display:grid;grid-template-columns:1fr 1fr;gap:28px}.mp-cz .tres{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}
@media (max-width:980px){.mp-cz .dos,.mp-cz .tres{grid-template-columns:1fr}}
.mp-cz table.t td.izq{text-align:left}.mp-cz .ok{color:${COL.crea};font-weight:700}.mp-cz .no{color:${COL.destruye};font-weight:700}
.mp-cz .rep{font-size:11px;color:var(--gris);font-style:italic}
.mp-cz .mix{display:inline-flex;width:120px;height:10px;vertical-align:middle;border:1px solid #fff}.mp-cz .mix i{display:block;height:100%}
.mp-pz .t{position:absolute;top:-8px;white-space:nowrap;font:600 11.5px/1 var(--sans);color:var(--tinta);text-shadow:0 0 3px #fff,0 0 3px #fff,0 0 3px #fff}
.mp-zl{cursor:pointer;font:600 10.5px/1.2 var(--sans);color:var(--tinta2);background:rgba(255,255,255,.85);padding:1px 4px;border:1px solid var(--grilla);white-space:nowrap}
.mp-ley{display:flex;flex-wrap:wrap;gap:8px 20px;font-size:12px;color:var(--tinta2);margin:10px 0 4px}
.mp-ley span{display:inline-flex;align-items:center;gap:6px}
.mp-ley i{display:inline-block}
.mp-ley .esc{display:inline-flex} .mp-ley .esc i{width:22px;height:10px}
.mp-panel{border-top:1px solid var(--tinta);position:relative;padding-top:12px}
.mp-panel:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.mp-panel h3{font-family:var(--serif);font-size:26px;line-height:1.1;margin:2px 0 2px;font-weight:700}
.mp-panel .s{font-size:12px;color:var(--gris);margin:0 0 10px}
.mp-dl{display:grid;grid-template-columns:1fr auto;gap:0;margin:6px 0 12px;border-top:1px solid var(--grilla)}
.mp-dl>div{display:contents}
.mp-dl dt,.mp-dl dd{margin:0;padding:6px 0;border-bottom:1px solid var(--grilla);font-size:12.5px}
.mp-dl dt{color:var(--tinta2)} .mp-dl dt small{display:block;color:var(--gris);font-size:10.5px;line-height:1.3}
.mp-dl dd{text-align:right;font-variant-numeric:tabular-nums;font-weight:600;padding-left:12px}
.mp-dl dd.grande{font-family:var(--serif);font-size:22px}
.mp-panel h4{font-size:11px;text-transform:uppercase;letter-spacing:.06em;margin:16px 0 4px;color:var(--tinta)}
.mp-panel table.t{font-size:12px} .mp-panel table.t td{padding:5px 6px} .mp-panel table.t th{padding:6px;font-size:10px}
.mp-panel .tabla-env{max-height:300px}
.mp-roic{margin:4px 0 2px}
.mp-acc{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 4px}
.mp-vacio{font-family:var(--serif);font-style:italic;color:var(--gris);font-size:17px;line-height:1.45;padding:10px 0}
.mp-fuente{font-size:11px;color:var(--gris);margin-top:8px;padding-top:6px;border-top:1px solid var(--grilla);line-height:1.5}
.mp-aviso{font-size:12px;color:var(--tinta2);border-left:3px solid var(--regla);padding:2px 0 2px 10px;margin:8px 0}
.mp-pos{color:${COL.crea};font-weight:600} .mp-neg{color:${COL.destruye};font-weight:600}
.mp-svg path.d{stroke:${COL.borde};stroke-width:.4;vector-effect:non-scaling-stroke}
.mp-svg circle{cursor:pointer}
@media (max-width:700px){.mp-panel h3{font-size:22px}.mp-dl dd.grande{font-size:19px}}
`;
    document.head.append(s);
  }

  /* ------------------------------------------------------------------ carga de MapLibre (una vez) */
  let cargaML = null;
  function maplibre() {
    if (window.maplibregl) return Promise.resolve(window.maplibregl);
    if (cargaML) return cargaML;
    cargaML = new Promise((ok, mal) => {
      if (!$('link[data-mp]')) { const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = ML + '.css'; l.dataset.mp = 1; document.head.append(l); }
      const s = document.createElement('script'); s.src = ML + '.js'; s.async = true;
      const t = setTimeout(() => mal(new Error('MapLibre no respondió')), 9000);
      s.onload = () => { clearTimeout(t); window.maplibregl ? ok(window.maplibregl) : mal(new Error('MapLibre no cargó')); };
      s.onerror = () => { clearTimeout(t); mal(new Error('Sin acceso a unpkg.com')); };
      document.head.append(s);
    }).catch(e => { cargaML = null; throw e; });
    return cargaML;
  }
  async function estiloBase() {
    try {
      const c = new AbortController(), t = setTimeout(() => c.abort(), 5000);
      const r = await fetch(BASE_VECTOR, { signal: c.signal }); clearTimeout(t);
      if (r.ok) return { estilo: BASE_VECTOR, nombre: '© OpenFreeMap · © OpenStreetMap' };
    } catch (e) { }
    return { estilo: BASE_RASTER, nombre: '© CARTO · © OpenStreetMap' };
  }
  const webgl = () => { try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch (e) { return false; } };

  /* ------------------------------------------------------------------ la vista */
  async function vista(app, ctx) {
    const { S, api, cache, D } = ctx;
    const F = window.G.F;
    // si el usuario se va del mapa mientras carga, no se escribe sobre la pantalla nueva
    const vivo = () => location.hash.replace(/^#\/?/, '').split('?')[0] === 'mapa-plazas';
    const sg = v => v == null || !isFinite(v) ? '' : v >= 0 ? 'mp-pos' : 'mp-neg';
    estilos();
    const st = Object.assign({ periodo: 'ltm', capas: { plazas: true, part: true, clientes: true, prov: false, zonas: false }, encuadre: 'region' }, leer('estado') || {});
    st.capas = Object.assign({ plazas: true, part: true, clientes: true, prov: false, zonas: false }, st.capas || {});
    app.innerHTML = '<div class="cargando">Ubicando plazas, clientes y proveedores…</div>';
    const per = st.periodo === 'ej' ? `ejercicio ${'EJ' + String(+S.mes.slice(0, 4) + (+S.mes.slice(5, 7) >= 7 ? 1 : 0)).slice(2)} a ${F.mes(S.mes)}` : `12 meses a ${F.mes(S.mes)}`;
    let R, M, GJ;
    try {
      [R, M, GJ] = await Promise.all([
        cache(`mapa-reg-${S.mes}-${st.periodo}`, () => api(`/api/mercado/region?mes=${S.mes}&periodo=${st.periodo}`)),
        cache('mapa-merc', () => api('/api/mercado/mapa?periodo=12m')).catch(() => null),
        cache('mapa-geo', () => api('/api/mercado/geo')).catch(() => null)]);
      // EVA de la empresa en la misma ventana (fuente canónica del Pentágono): concilia el neto de las unidades
      if (st.periodo === 'ltm') R.empresa = await cache(`mapa-cif-${S.mes}`, () => api(`/api/pentagono/cifras?mes=${S.mes}`)).then(c => c && c.mes).catch(() => null);
    } catch (e) { if (vivo()) app.innerHTML = `<div class="aviso">No se pudo leer el mapa: ${esc(e.message || e)}</div>`; return; }
    if (!vivo()) return;
    let COM = null;
    cache('mapa-com', () => api('/api/comercial/plazas')).then(c => { COM = c; if (selActual) pintarPanel(selActual); }).catch(() => { });

    /* ---------- cifras de la tesis (calculadas, no escritas a mano) */
    const U = R.plazas.slice();
    const k_ = R.n_meses / 12, w = R.wacc;
    const evaTot = U.reduce((a, p) => a + (p.eva || 0), 0);
    const neg = U.filter(p => p.eva < 0).sort((a, b) => a.eva - b.eva), pos = U.filter(p => p.eva > 0).sort((a, b) => b.eva - a.eva);
    const totNeg = neg.reduce((a, p) => a + p.eva, 0), totPos = pos.reduce((a, p) => a + p.eva, 0);
    const lista = xs => xs.length < 2 ? (xs[0] || '') : xs.slice(0, -1).join(', ') + ' y ' + xs[xs.length - 1];
    let titulo, bajada;
    if (neg.length) {
      const k = Math.min(3, neg.length), top = neg.slice(0, k), sh = top.reduce((a, p) => a + p.eva, 0) / totNeg;
      const todas = top.every(p => p.tipo === 'plaza');
      titulo = k === 1 ? `${top[0].entidad} explica ${sh > .995 ? 'todo' : 'el ' + F.p(sh).replace(',0 ', ' ')} del EVA negativo de la red`
        : `${NUM[k]} ${todas ? 'plazas' : 'unidades'} explican el ${Math.round(sh * 100)} % del EVA negativo de DESAB`;
      bajada = `${lista(top.map(p => p.entidad))} restan USD ${F.m(-top.reduce((a, p) => a + p.eva, 0) / 1e6)} de EVA en ${per}, de USD ${F.m(-totNeg / 1e6)} de EVA negativo en ${neg.length} unidades. `
        + `Las ${pos.length} que crean valor suman USD ${F.m(totPos / 1e6)}; el neto de las unidades es USD ${F.m(evaTot / 1e6)} con un WACC de ${F.p(w)}.`
        + (R.empresa && R.empresa.eva != null ? ` La empresa da USD ${F.m(R.empresa.eva)}: la diferencia, USD ${F.m(R.empresa.eva - evaTot / 1e6)}, son las rentas de la macro y lo que no se asigna a plazas (ver Spread y EVA).` : '');
    } else {
      titulo = `Las ${pos.length} unidades crean valor en ${per}`;
      bajada = `Suman USD ${F.m(totPos / 1e6)} de EVA con un WACC de ${F.p(w)}.`;
    }
    const conGeo = U.filter(p => p.lat != null), sinGeo = U.filter(p => p.lat == null);
    const vUb = R.localidades.reduce((a, l) => a + l.venta, 0), vTot = vUb + (R.sin_ubicar_clientes.venta || 0);
    const cUb = R.proveedores.reduce((a, l) => a + l.usd, 0), cTot = cUb + (R.sin_ubicar_proveedores.usd || 0);
    const evaGeo = conGeo.reduce((a, p) => a + (p.eva || 0), 0);
    const kpi = (l, v, s, tip) => `<div class="kpi" ${tip ? `title="${esc(tip)}"` : ''}><div class="kl">${l}</div><div class="kv">${v}</div><div class="ks">${s || ''}</div></div>`;
    const seg = (id, ops, act) => `<span class="seg" id="${id}">${ops.map(([v, t]) => `<button data-v="${v}" class="${v === act ? 'act' : ''}">${t}</button>`).join('')}</span>`;
    const CAPAS = [['plazas', 'Plazas · EVA', COL.crea], ['part', 'Participación de mercado', COL.seq[3]], ['clientes', 'Clientes por localidad', COL.cliCrea],
      ['prov', 'Proveedores', COL.prov], ['zonas', 'Zonas de vendedores', COL.zona]];

    app.innerHTML = `<div class="sobre">Mapa de la región · ${esc(per)}</div><h1 class="tit">${esc(titulo)}</h1><p class="bajada">${esc(bajada)}</p>
      <div class="kpis k4">
        ${kpi('EVA de las plazas del mapa', 'USD ' + F.m(evaGeo / 1e6), `${conGeo.filter(p => p.eva > 0).length} con EVA positivo · ${conGeo.filter(p => p.eva < 0).length} con EVA negativo`, 'Σ EVA de las plazas con localidad propia; Combustibles, Granos y las plazas sin localidad van en la tabla')}
        ${kpi('Venta ubicada en el mapa', F.p(vTot ? vUb / vTot : null), `${F.n(R.localidades.length)} localidades · ${F.n(R.localidades.reduce((a, l) => a + l.clientes, 0))} clientes`, 'venta de clientes con código postal ubicado ÷ venta facturada del período')}
        ${kpi('Participación de las zonas', M && M.totales ? F.p(M.totales.participacion) : '–', M ? 'venta de insumos ÷ mercado estimado' : 'sin datos de mercado', M ? 'Σ venta de insumos de las plazas ÷ Σ mercado de sus zonas (área MAGyP × gasto por ha)' : '')}
        ${kpi('Compras ubicadas', 'USD ' + F.m(cUb / 1e6), `${R.proveedores.length} localidades · ${F.p(cTot ? cUb / cTot : null)} de las compras`, 'compras de mercadería (facturas, liquidaciones − notas de crédito) del período')}
      </div>
      <div class="mp-ctrl"><span class="mp-g">Período ${seg('mp-per', [['ltm', '12 meses'], ['ej', 'Ejercicio en curso']], st.periodo)}</span>
        <span class="mp-g">Encuadre ${seg('mp-enc', [['region', 'La región'], ['pais', 'Con Buenos Aires']], st.encuadre)}</span>
        <span class="mp-capas">${CAPAS.map(([k, t, c]) => `<button class="mp-capa ${st.capas[k] ? 'on' : ''}" data-k="${k}" style="${st.capas[k] ? `color:${c}` : ''}"><i></i><span style="color:var(--tinta)">${t}</span></button>`).join('')}</span></div>
      <div class="mp-cuerpo">
        <div class="graf"><h3>EVA de cada plaza de la red</h3><p class="sub">Plazas: tamaño = venta, color = EVA (más intenso, EVA más alto en valor absoluto); USD, ${esc(per)}. Tocá una plaza, una localidad o un departamento.</p>
          <div class="mp-lienzo" id="mp-mapa"></div><div class="mp-ley" id="mp-ley"></div>
          <div class="mp-fuente" id="mp-fuente"></div></div>
        <aside class="mp-panel" id="mp-panel"><div class="mp-vacio">Tocá una plaza del mapa o de la tabla para ver su venta, su margen, su capital, el ROIC contra el WACC, el EVA, los clientes que más compran, los vendedores y su estructura hasta el comprobante.</div></aside>
      </div>
      <div class="mp-cz" id="mp-causas"></div>
      <div class="regla-roja"></div><h2 class="tit2">Todas las unidades, de mayor a menor EVA</h2>
      <p class="lead">EVA = NOPAT − WACC × capital × ${F.n(R.n_meses)}/12. Las unidades sin localidad propia (negocios y plazas virtuales) no están en el mapa pero sí en la suma; Σ EVA = USD ${F.m(evaTot / 1e6)}.</p>
      <div class="tabla-env" id="mp-tabla"></div>
      <p class="nota">${esc(R.metodo || '')}</p>`;

    const tip = document.body.appendChild(Object.assign(document.createElement('div'), { className: 'mp-tip' }));
    const verTip = (html, ev) => { tip.innerHTML = html; tip.style.display = 'block'; mover(ev); };
    const mover = ev => { if (!ev) return; const x = ev.clientX, y = ev.clientY, wv = innerWidth; tip.style.left = Math.min(x + 14, wv - tip.offsetWidth - 8) + 'px'; tip.style.top = (y + 16 + tip.offsetHeight > innerHeight ? y - tip.offsetHeight - 10 : y + 16) + 'px'; };
    const ocultar = () => { tip.style.display = 'none'; };
    const limpiar = new MutationObserver(() => { if (!document.body.contains(app) || !app.querySelector('#mp-mapa')) { tip.remove(); limpiar.disconnect(); } });
    limpiar.observe(app, { childList: true });

    // controles
    const onSeg = (id, fn) => $$('#' + id + ' button', app).forEach(b => b.onclick = () => { $$('#' + id + ' button', app).forEach(x => x.classList.toggle('act', x === b)); fn(b.dataset.v); });
    onSeg('mp-per', v => { st.periodo = v; guardar('estado', st); vista(app, ctx); });
    onSeg('mp-enc', v => { st.encuadre = v; guardar('estado', st); encuadrar(); });
    $$('.mp-capa', app).forEach(b => b.onclick = () => {
      const k = b.dataset.k; st.capas[k] = !st.capas[k]; guardar('estado', st);
      b.classList.toggle('on', st.capas[k]); b.style.color = st.capas[k] ? CAPAS.find(c => c[0] === k)[2] : '';
      if (k === 'prov' && st.capas.prov && st.encuadre === 'region') { st.encuadre = 'pais'; $$('#mp-enc button', app).forEach(x => x.classList.toggle('act', x.dataset.v === 'pais')); encuadrar(); }
      aplicarCapas(); leyenda();
    });

    /* ---------- datos derivados para las capas */
    const maxV = Math.max(...conGeo.map(p => p.ventas || 0), 1);
    const angosto = () => (($('#mp-mapa', app) || {}).clientWidth || 800) < 600;
    const escPx = () => angosto() ? 0.55 : 1;                                          // en el teléfono los círculos se achican
    const radioPz = p => (9 + 25 * Math.sqrt(Math.max(p.ventas || 0, 0) / maxV)) * escPx();      // radio en px
    const maxAbsEva = Math.max(...conGeo.map(p => Math.abs(p.eva || 0)), 1);
    const mezcla = (a, b, t) => { const h = x => [1, 3, 5].map(i => parseInt(x.slice(i, i + 2), 16)); const A = h(a), B = h(b); return '#' + A.map((v, i) => Math.round(v + (B[i] - v) * t).toString(16).padStart(2, '0')).join(''); };
    const NEUTRO = '#E4DED6';
    const colEva = v => v == null ? '#9A9A9A' : mezcla(NEUTRO, v >= 0 ? COL.crea : COL.destruye, 0.22 + 0.78 * Math.sqrt(Math.min(1, Math.abs(v) / maxAbsEva)));
    const maxL = Math.max(...R.localidades.map(l => l.venta), 1), maxP = Math.max(...R.proveedores.map(l => l.usd), 1);
    const rL = l => (2.5 + 15 * Math.sqrt(Math.max(l.venta, 0) / maxL)) * escPx(), rP = l => (3 + 20 * Math.sqrt(Math.max(l.usd, 0) / maxP)) * escPx();
    const deptos = (M && M.deptos) || {};
    const partVals = Object.values(deptos).map(d => d.participacion).filter(v => v != null && v > 0).sort((a, b) => a - b);
    const cortes = partVals.length ? [1, 2, 3, 4].map(k => partVals[Math.floor(k * partVals.length / 5)]) : [];
    const colPart = v => { if (v == null || !(v > 0)) return null; let k = 0; while (k < cortes.length && v > cortes[k]) k++; return COL.seq[k]; };
    const radioKm = (M && M.supuestos && M.supuestos.radio_km) || 40;
    const PZ = Object.fromEntries(U.map(p => [p.entidad, p]));
    const opEva = p => `EVA = NOPAT − WACC × K × ${F.n(R.n_meses)}/12 = ${F.usd(p.nopat)} − ${F.p(w)} × ${F.usd(p.capital)} × ${F.x(k_)} = ${F.usd(p.eva)}`;
    const tipPlaza = p => `<b>${esc(p.entidad)}</b><table><tr><td>Venta</td><td>USD ${F.usd(p.ventas)}</td></tr><tr><td>EBIT</td><td>USD ${F.usd(p.ebit)}</td></tr><tr><td>Capital</td><td>USD ${F.usd(p.capital)}</td></tr><tr><td>ROIC · WACC</td><td>${F.p(p.roic)} · ${F.p(w)}</td></tr><tr><td>EVA</td><td class="${sg(p.eva)}">USD ${F.usd(p.eva)}</td></tr></table><div class="op">${opEva(p)}</div>`;
    const opLoc = `EVA ≈ venta ÷ venta de la plaza × EVA de la plaza + (MB − venta × MB % de la plaza)`;
    const tipLoc = l => `<b>${esc(l.n)}</b> <span style="color:var(--gris)">${esc(l.prov || '')}</span><table><tr><td>Clientes</td><td>${F.n(l.clientes)}</td></tr><tr><td>Venta</td><td>USD ${F.usd(l.venta)}</td></tr><tr><td>Margen bruto</td><td>USD ${F.usd(l.mb)} (${F.p(l.venta ? l.mb / l.venta : null)})</td></tr><tr><td>EVA aproximado</td><td class="${sg(l.eva)}">USD ${F.usd(l.eva)}</td></tr><tr><td>Plaza principal</td><td>${esc(l.plaza || '–')}</td></tr></table><div class="op">${opLoc}</div>`;
    const tipProv = l => `<b>${esc(l.n)}</b> <span style="color:var(--gris)">${esc(l.prov || '')}</span><table><tr><td>Compras</td><td>USD ${F.usd(l.usd)}</td></tr><tr><td>Proveedores</td><td>${F.n(l.proveedores)}</td></tr>${(l.top || []).slice(0, 4).map(t => `<tr><td>${esc(t.n.slice(0, 30))}</td><td>${F.usd(t.usd)}</td></tr>`).join('')}</table><div class="op">Compras = facturas + liquidaciones − notas de crédito de mercadería, ${esc(per)}</div>`;
    const tipDepto = (pr, d) => !d ? `<b>${esc(pr.nombre)}</b><br><span style="color:var(--gris)">Sin estimación del MAGyP</span>` :
      `<b>${esc(pr.nombre)}</b> <span style="color:var(--gris)">${esc(pr.provincia || '')}</span><table><tr><td>Mercado de insumos</td><td>USD ${F.usd(d.mercado)}</td></tr><tr><td>Venta DESAB asignada</td><td>USD ${F.usd(d.venta_insumos)}</td></tr><tr><td>Participación</td><td>${F.p(d.participacion)}</td></tr><tr><td>Plazas</td><td>${esc((d.plazas || []).map(x => x.plaza).join(', ') || '–')}</td></tr></table>` +
      (d.participacion != null ? `<div class="op">Participación = venta de insumos ÷ (mercado × fracción en zona) = ${F.usd(d.venta_insumos)} ÷ ${F.usd(d.mercado * (d.plazas || []).reduce((a, x) => a + x.fraccion, 0))} = ${F.p(d.participacion)}</div>` : '');
    const circulo = (lon, lat, km, n = 72) => { const out = []; for (let i = 0; i <= n; i++) { const a = 2 * Math.PI * i / n; out.push([lon + km / (111.32 * Math.cos(lat * Math.PI / 180)) * Math.cos(a), lat + km / 110.57 * Math.sin(a)]); } return out; };
    const ven = p => (p.vendedores || []).length;

    /* ---------- leyenda y fuente */
    function leyenda() {
      const c = st.capas, it = [];
      if (c.plazas) { const pasos = [-1, -.5, -.15, .15, .5, 1].map(f => f * maxAbsEva);
        it.push(`<span>EVA de la plaza <span class="esc">${pasos.map(v => `<i style="background:${colEva(v)}" title="USD ${F.usd(v)}"></i>`).join('')}</span> EVA −USD ${F.usd(maxAbsEva)} … +USD ${F.usd(maxAbsEva)} · tamaño = venta</span>`); }
      if (c.part && cortes.length) it.push(`<span>Participación por departamento <span class="esc">${COL.seq.map((x, k) => `<i style="background:${x}" title="${k === 0 ? 'hasta ' + F.p(cortes[0]) : k === 4 ? 'más de ' + F.p(cortes[3]) : F.p(cortes[k - 1]) + ' a ' + F.p(cortes[k])}"></i>`).join('')}</span> ${F.p(partVals[0])} a ${F.p(partVals[partVals.length - 1])}</span>`);
      if (c.clientes) it.push(`<span><i style="width:10px;height:10px;border-radius:50%;background:${COL.cliCrea};opacity:.75"></i><i style="width:10px;height:10px;border-radius:50%;background:${COL.cliDestr};opacity:.75"></i>Clientes por localidad: EVA aproximado + o − (tamaño = venta)</span>`);
      if (c.prov) it.push(`<span><i style="width:11px;height:11px;border-radius:50%;border:1.5px solid ${COL.prov}"></i>Proveedores por localidad (tamaño = compras)</span>`);
      if (c.zonas) it.push(`<span><i style="width:18px;border-top:1.5px dashed ${COL.zona}"></i>Zona de ${F.n(radioKm)} km de cada plaza, con sus vendedores</span>`);
      it.push(`<span><i style="width:13px;height:13px;border:3px solid #0D0D0D"></i>Seleccionada</span>`);
      $('#mp-ley', app).innerHTML = it.join('');
    }
    const fuenteTxt = base => `Fuente: Clarion (facturas, compras y código postal de clientes y proveedores), Rentabilidad por plaza (EVA = (EBIT + financiación de proveedores) × (1 − ${F.p(R.tasa)}) − WACC ${F.p(w)} × capital), `
      + `${M ? `mercado por departamento ${esc(M.periodo_txt || '')} (área sembrada MAGyP ${esc(M.campania || '')} × gasto por ha; departamentos IGN), ` : ''}localidades ubicadas con georef (datos.gob.ar). `
      + `Sin ubicar: ${F.n(R.sin_ubicar_clientes.clientes)} clientes (USD ${F.usd(R.sin_ubicar_clientes.venta)}) y compras por USD ${F.usd(R.sin_ubicar_proveedores.usd)}. Mapa base ${base}.`;

    /* ---------- tabla de todas las unidades */
    (function tabla() {
      const xs = U.slice().sort((a, b) => b.eva - a.eva);
      const fila = p => `<tr class="clic" data-e="${esc(p.entidad)}"><td>${esc(p.entidad)}${p.lat == null ? ' <span class="chico">fuera del mapa</span>' : ''}</td><td>${F.usd(p.ventas)}</td><td>${F.usd(p.mb)}</td><td>${F.usd(p.ebit)}</td><td>${F.usd(p.capital)}</td><td>${F.p(p.roic)}</td><td class="${sg(p.eva)}">${F.usd(p.eva)}</td><td>${F.n(p.clientes)}</td></tr>`;
      const s = k => xs.reduce((a, p) => a + (p[k] || 0), 0);
      $('#mp-tabla', app).innerHTML = `<table class="t"><thead><tr><th>Unidad</th><th>Venta</th><th>Margen bruto</th><th>EBIT</th><th>Capital</th><th>ROIC</th><th>EVA</th><th>Clientes</th></tr></thead><tbody>${xs.map(fila).join('')}
        <tr class="tot"><td>Total de las unidades</td><td>${F.usd(s('ventas'))}</td><td>${F.usd(s('mb'))}</td><td>${F.usd(s('ebit'))}</td><td>${F.usd(s('capital'))}</td><td>${F.p(s('capital') ? s('nopat') / k_ / s('capital') : null)}</td><td class="${sg(evaTot)}">${F.usd(evaTot)}</td><td></td></tr></tbody></table>`;
      $$('#mp-tabla tr.clic', app).forEach(r => r.onclick = () => { seleccionar(r.dataset.e); $('#mp-panel', app).scrollIntoView({ behavior: 'smooth', block: 'start' }); });
    })();

    /* ---------- panel de detalle */
    let selActual = null;
    function pintarPanel(e) {
      const p = PZ[e]; if (!p) return;
      const el = $('#mp-panel', app); if (!el) return;
      const c = COM && (COM.plazas || []).find(x => x.plaza === e);
      const mbp = p.ventas ? p.mb / p.ventas : null;
      const cap = Math.max(p.roic || 0, w, 0.0001) * 1.15;
      const barra = (v, col) => `<rect x="0" y="0" height="9" width="${Math.max(0, (v || 0) / cap * 100)}%" fill="${col}"></rect>`;
      el.innerHTML = `<div class="sobre" style="margin-bottom:2px">${p.tipo === 'plaza' ? 'Plaza' : 'Negocio'}${p.lat == null ? ' · sin localidad propia' : ''}</div><h3>${esc(e)}</h3>
        <p class="s">${esc(per)} · sucursales del ERP ${esc((p.sucursales || []).join(', ') || '–')} · ${F.n(p.clientes)} clientes</p>
        <dl class="mp-dl">
          <div><dt>Venta</dt><dd>USD ${F.usd(p.ventas)}</dd></div>
          <div><dt>Margen bruto<small>${F.p(mbp)} de la venta</small></dt><dd>USD ${F.usd(p.mb)}</dd></div>
          <div><dt>EBIT<small>margen + bonificaciones + gastos propios − estructura central repartida</small></dt><dd>USD ${F.usd(p.ebit)}</dd></div>
          <div><dt>NOPAT<small>(EBIT + financiación de proveedores ${F.usd(p.intereses)}) × (1 − ${F.p(R.tasa)})</small></dt><dd>USD ${F.usd(p.nopat)}</dd></div>
          <div><dt>Capital invertido<small>deudores propios + stock por costo + bienes de uso y caja por venta</small></dt><dd>USD ${F.usd(p.capital)}</dd></div>
          <div><dt>ROIC contra WACC<small>NOPAT ÷ capital, anualizado</small>
            <svg class="mp-roic" width="100%" height="24" aria-hidden="true"><g>${barra(p.roic, p.roic >= w ? COL.crea : COL.destruye)}</g><g transform="translate(0,13)">${barra(w, '#9DA5AB')}</g></svg></dt><dd>${F.p(p.roic)}<br><span style="color:var(--gris);font-weight:400">${F.p(w)}</span></dd></div>
          <div><dt>EVA<small>${esc(opEva(p))}</small></dt><dd class="grande ${sg(p.eva)}">${F.usd(p.eva)}</dd></div>
        </dl>
        ${c ? `<p class="nota" style="margin:0">Venta 12 meses ${F.vp(c.crec_12m)} contra el año anterior · retención de tradicionales ${F.p(c.retencion_tradicionales)} · ${F.n(c.clientes_en_riesgo)} clientes en riesgo${c.ej ? ` · ${esc(c.ej.etq || '')}: ${F.n(c.ej.nuevos)} nuevos y ${F.n(c.ej.perdidos)} perdidos` : ''}.</p>` : ''}
        <h4>Clientes que más compran</h4>
        ${(p.top_clientes || []).length ? `<div class="tabla-env"><table class="t"><thead><tr><th>Cliente</th><th>Venta</th><th>MB %</th><th>EVA ≈</th></tr></thead><tbody>${p.top_clientes.map(x => `<tr title="${esc(opLoc.replace('venta', 'venta del cliente'))}"><td class="izq">${esc(String(x.n).slice(0, 30))}</td><td>${F.usd(x.venta)}</td><td>${F.p(x.venta ? x.mb / x.venta : null)}</td><td class="${sg(x.eva)}">${F.usd(x.eva)}</td></tr>`).join('')}</tbody></table></div>
        <p class="nota">${F.n(p.crean)} clientes con EVA positivo y ${F.n(p.destruyen)} con EVA negativo (EVA aproximado: ${esc(opLoc)}).</p>` : '<p class="nota">Sin clientes facturados en el período.</p>'}
        <h4>Vendedores</h4>
        ${(p.vendedores || []).length ? `<div class="tabla-env"><table class="t"><thead><tr><th>Vendedor</th><th>Venta</th><th>MB %</th><th>Clientes</th></tr></thead><tbody>${p.vendedores.map(x => `<tr><td class="izq">${esc(String(x.n).slice(0, 26))}</td><td>${F.usd(x.venta)}</td><td>${F.p(x.venta ? x.mb / x.venta : null)}</td><td>${F.n(x.clientes)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="nota">Sin vendedores con facturas en el período.</p>'}
        <div class="mp-acc"><button class="btn" id="mp-d1">Centros de costo y cuentas, hasta el comprobante</button></div>`;
      $('#mp-d1', el).onclick = () => D.abrir(e + ' · ' + per, nivelPlaza(e));
    }
    function panelLoc(l, prov) {
      const el = $('#mp-panel', app);
      el.innerHTML = `<div class="sobre" style="margin-bottom:2px">${prov ? 'Proveedores' : 'Clientes'} · localidad</div><h3>${esc(l.n)}</h3><p class="s">${esc([l.depto, l.prov].filter(Boolean).join(' · '))} · ${esc(per)}</p>` + (prov ?
        `<dl class="mp-dl"><div><dt>Compras</dt><dd class="grande">USD ${F.usd(l.usd)}</dd></div><div><dt>Proveedores</dt><dd>${F.n(l.proveedores)}</dd></div><div><dt>Parte de las compras ubicadas</dt><dd>${F.p(cUb ? l.usd / cUb : null)}</dd></div></dl>
         <h4>Proveedores</h4><div class="tabla-env"><table class="t"><thead><tr><th>Proveedor</th><th>USD</th></tr></thead><tbody>${(l.top || []).map(t => `<tr><td class="izq">${esc(t.n)}</td><td>${F.usd(t.usd)}</td></tr>`).join('')}</tbody></table></div>` :
        `<dl class="mp-dl"><div><dt>Clientes</dt><dd>${F.n(l.clientes)}</dd></div><div><dt>Venta</dt><dd>USD ${F.usd(l.venta)}</dd></div><div><dt>Margen bruto<small>${F.p(l.venta ? l.mb / l.venta : null)} de la venta</small></dt><dd>USD ${F.usd(l.mb)}</dd></div>
          <div><dt>EVA aproximado<small>${esc(opLoc)}</small></dt><dd class="grande ${sg(l.eva)}">${F.usd(l.eva)}</dd></div><div><dt>Plaza que más le vende</dt><dd>${esc(l.plaza || '–')}</dd></div></dl>
         ${l.plaza && PZ[l.plaza] ? `<div class="mp-acc"><button class="btn" id="mp-ir">Ver la plaza ${esc(l.plaza)}</button></div>` : ''}`);
      const b = $('#mp-ir', el); if (b) b.onclick = () => seleccionar(l.plaza);
    }
    function panelDepto(pr, d) {
      const el = $('#mp-panel', app);
      el.innerHTML = `<div class="sobre" style="margin-bottom:2px">Mercado · departamento</div><h3>${esc(pr.nombre)}</h3><p class="s">${esc(pr.provincia || '')}${d && d.region ? ' · región ' + esc(d.region) : ''}</p>` + (!d ? '<p class="mp-vacio">Sin estimación del MAGyP para este departamento.</p>' :
        `<dl class="mp-dl"><div><dt>Mercado de insumos<small>área sembrada × gasto por ha</small></dt><dd>USD ${F.usd(d.mercado)}</dd></div><div><dt>Venta DESAB asignada</dt><dd>USD ${F.usd(d.venta_insumos)}</dd></div>
          <div><dt>Participación</dt><dd class="grande">${F.p(d.participacion)}</dd></div></dl>
         <h4>Plazas que lo atienden</h4><p class="nota">${(d.plazas || []).map(x => `${esc(x.plaza)} (${F.p(x.fraccion)} del departamento)`).join(', ') || 'ninguna'}</p>
         <h4>Mercado por rubro</h4><div class="tabla-env"><table class="t"><tbody>${Object.entries(d.mercado_rubros || {}).map(([k, v]) => `<tr><td>${esc(k)}</td><td>USD ${F.usd(v)}</td></tr>`).join('')}</tbody></table></div>`);
    }

    /* ---------- drill propio sobre el explorador de la plataforma (/api/drill) */
    const [desde, hasta] = R.meses;
    function nivelPlaza(e) {
      return async c => {
        const rs = await Promise.all(GRUPOS.map(g => api(`/api/drill/nivel?${new URLSearchParams({ grupos: g, fuente: 'real', desde, hasta, entidad: e })}`).then(d => ({ g, d })).catch(() => null)));
        const xs = rs.filter(x => x && x.d && Math.abs(x.d.total || 0) >= 1);
        const vta = (xs.find(x => x.g === 'Ventas') || {}).d;
        const V = vta ? vta.total : null, res = xs.reduce((a, x) => a + x.d.total, 0);
        c.innerHTML = `<h3>${esc(e)}: de la venta al resultado del centro de costo</h3><p class="nota">${F.mes(desde)} a ${F.mes(hasta)} · lo real asentado en el centro de costo de la plaza (sin la estructura central repartida). Tocá un rubro para ver sus cuentas.</p>
          <div class="tabla-env"><table class="t"><thead><tr><th>Rubro de control</th><th>USD</th><th>% de la venta</th></tr></thead><tbody>${xs.map((x, i) => `<tr class="clic" data-i="${i}"><td>${esc(x.g)}</td><td class="${sg(x.d.total)}">${F.usd(x.d.total)}</td><td>${F.p(V ? x.d.total / V : null)}</td></tr>`).join('')}
          <tr class="tot"><td>Resultado propio del centro de costo</td><td class="${sg(res)}">${F.usd(res)}</td><td>${F.p(V ? res / V : null)}</td></tr></tbody></table></div>`;
        $$('tr.clic', c).forEach(r => r.onclick = () => { const x = xs[+r.dataset.i]; D.sumar(x.g, nivelCuentas(e, x.g, x.d)); });
      };
    }
    function nivelCuentas(e, g, d) {
      return async c => {
        const it = (d.items || []).slice().sort((a, b) => Math.abs(b.v) - Math.abs(a.v));
        c.innerHTML = `<h3>${esc(g)} · ${esc(e)}</h3><p class="nota">Total USD ${F.usd(d.total)} · ${it.length} cuentas o rubros. Tocá uno para ver las operaciones.</p>
          <div class="tabla-env"><table class="t"><thead><tr><th>Cuenta o rubro</th><th>USD</th><th>% de la venta de la plaza</th></tr></thead><tbody>${it.map((x, i) => `<tr class="clic" data-i="${i}"><td class="izq">${esc(x.n)}</td><td class="${sg(x.v)}">${F.usd(x.v)}</td><td>${F.p(x.pct_entidad)}</td></tr>`).join('')}</tbody></table></div>`;
        $$('tr.clic', c).forEach(r => r.onclick = () => { const x = it[+r.dataset.i]; D.sumar(String(x.n).slice(0, 40), nivelOps(e, x.cuenta, x.rubro, x.n)); });
      };
    }
    function nivelOps(e, cuenta, rubro, tit) {
      return async c => {
        const q = new URLSearchParams({ entidad: e, desde, hasta, fuente: 'real' }); if (cuenta) q.set('cuenta', cuenta); if (rubro) q.set('rubro', rubro);
        const d = await api('/api/drill/operaciones?' + q), ff = d.filas || [], fact = d.tipo === 'facturas';
        c.innerHTML = `<h3>${esc(tit)}</h3><p class="nota">${F.n(ff.length)} operaciones · ${esc(e)}. Tocá una para ver el comprobante.</p><div class="tabla-env"><table class="t"><thead><tr>${fact ? '<th>Fecha</th><th>Comprobante</th><th>Cliente</th><th>USD</th><th>Margen</th>' : '<th>Fecha</th><th>Asiento</th><th>Concepto</th><th>Contraparte</th><th>USD</th>'}</tr></thead><tbody>${ff.slice(0, 600).map(f => fact ?
          `<tr class="clic" data-t="factura" data-id="${esc(f.idtr)}"><td>${esc(f.fecha || '')}</td><td class="izq">${esc(f.comprobante || '')}</td><td class="izq">${esc((f.cliente || '').slice(0, 30))}</td><td>${F.usd(f.usd)}</td><td class="${sg(f.margen)}">${F.usd(f.margen)}</td></tr>` :
          `<tr class="clic" data-t="asiento" data-id="${esc(f.idasiento)}"><td>${esc(f.fecha || '')}</td><td>${esc(f.nro || '')}</td><td class="izq">${esc((f.concepto || '').slice(0, 40))}</td><td class="izq">${esc((f.contraparte || '').slice(0, 28))}</td><td class="${sg(f.usd)}">${F.usd(f.usd)}</td></tr>`).join('')}</tbody></table></div>`;
        $$('tr.clic', c).forEach(r => r.onclick = () => D.sumar(r.dataset.t === 'factura' ? 'Factura' : 'Asiento', nivelCbte(r.dataset.id, r.dataset.t)));
      };
    }
    function nivelCbte(id, tipo) {
      return async c => {
        const d = await api(`/api/drill/operacion?tipo=${tipo}&id=${encodeURIComponent(id)}`), cab = d.cabecera || {};
        const dl = o => `<dl>${Object.entries(o).filter(([k, v]) => v != null && v !== '' && typeof v !== 'object').map(([k, v]) => `<dt>${esc(k)}</dt><dd>${typeof v === 'number' ? F.n(v) : esc(v)}</dd>`).join('')}</dl>`;
        const tb = rr => !rr || !rr.length ? '' : `<div class="tabla-env"><table class="t"><thead><tr>${Object.keys(rr[0]).map(k => `<th>${esc(k)}</th>`).join('')}</tr></thead><tbody>${rr.map(r => `<tr>${Object.values(r).map(v => `<td class="${typeof v === 'number' ? 'n' : 'izq'}">${typeof v === 'number' ? F.n(v) : esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
        c.innerHTML = `<div class="ficha"><h3>${tipo === 'asiento' ? 'Asiento ' + esc(cab.nro || id) : 'Comprobante ' + esc(cab.comprobante || id)}</h3>${dl(cab)}<h4>Renglones</h4>${tb(d.renglones)}</div>`;
      };
    }


    /* ---------- por qué la plaza crea o destruye valor: puente exacto contra las plazas que crean, capital, sectores, vendedores y reglas */
    const cmp = U.filter(p => p.tipo === 'plaza' && p.lat != null && (p.ventas || 0) > 1e6);
    const T_ = R.tasa, cargoK = w * k_, anual = 12 / R.n_meses;
    const PIEZ = [['mb', 'Margen bruto', 'pyg', 'precio y mezcla: el costo de la mercadería es el mismo para todas las plazas'], ['bonif', 'Bonificaciones y recuperos', 'pyg', 'rebates de proveedores y servicios cobrados'],
      ['gastos', 'Gastos propios', 'pyg', 'personal, logística, local y fletes de la plaza'], ['central', 'Estructura central repartida', 'pyg', 'reparto de la administración central'],
      ['intereses', 'Financiación de proveedores', 'pyg', 'el plazo que dan los proveedores, valuado a su tasa'],
      ['deudores', 'Deudores', 'cap', 'lo que los clientes deben: medido cliente por cliente'], ['stock', 'Stock', 'cap', 'mercadería en depósito'],
      ['bienes_uso', 'Bienes de uso', 'cap', 'instalaciones, rodados y equipos'], ['caja_op', 'Caja operativa', 'cap', 'caja para operar']];
    const agg = xs => { const o = { ventas: 0 }; xs.forEach(p => { o.ventas += p.ventas || 0; PIEZ.forEach(([k]) => o[k] = (o[k] || 0) + (p[k] || 0)); o.eva = (o.eva || 0) + (p.eva || 0); o.proveedores = (o.proveedores || 0) + (p.proveedores || 0); }); return o; };
    const cv = k => { const r = cmp.map(p => (p[k] || 0) / p.ventas), m = r.reduce((a, x) => a + x, 0) / r.length; return m ? Math.sqrt(r.reduce((a, x) => a + (x - m) ** 2, 0) / r.length) / Math.abs(m) : 0; };
    const REPARTIDO = Object.fromEntries(PIEZ.map(([k]) => [k, cv(k) < 0.03]));
    const dV = (x, v) => v ? x / (v * anual) * 365 : 0;   // saldo ÷ venta anual × 365 = días de venta
    let charts = [];
    const nuevo = (id, opt) => { const el = $('#' + id, app); if (!el || !window.echarts) return null; const c = echarts.init(el, null, { renderer: 'svg' }); c.setOption(Object.assign({ animation: false, textStyle: { fontFamily: 'IBM Plex Sans Condensed, Arial Narrow, sans-serif' } }, opt)); charts.push(c); return c; };
    const tipE = { backgroundColor: '#fff', borderColor: '#0D0D0D', borderWidth: 1, extraCssText: 'border-radius:0;max-width:380px;white-space:normal', textStyle: { color: '#0D0D0D', fontSize: 12 } };
    let VEND = null;
    async function pintarCausas(e) {
      const box = $('#mp-causas', app); if (!box) return;
      charts.forEach(c => { try { c.dispose(); } catch (x) { } }); charts = [];
      const p = PZ[e];
      if (!p || !cmp.includes(p)) { box.innerHTML = `<div class="kick"><i></i>Por qué</div><p class="baj">${esc(e)} no es una plaza comparable (negocio o plaza sin localidad propia): su porqué está en Rentabilidad y en la ficha del territorio.</p>`; return; }
      const crean = cmp.filter(x => x.eva > 0), destr = cmp.filter(x => x.eva < 0);
      const ref = agg(crean.filter(x => x !== p)), V = p.ventas;
      // puente exacto: EVA = V·[(Σ r_pyg)(1−t) − WACC·k·(Σ r_cap)]; lineal en los ratios ⇒ la suma de los aportes cierra al centavo
      const base = V * (PIEZ.reduce((a, [k, , t]) => a + (t === 'pyg' ? (1 - T_) : -cargoK) * (ref[k] || 0) / ref.ventas, 0));
      const ap = PIEZ.map(([k, n, t, d]) => { const r = (p[k] || 0) / V, rr = (ref[k] || 0) / ref.ventas; const f = t === 'pyg' ? (1 - T_) : -cargoK;
        return { k, n, t, d, r, rr, usd: V * f * (r - rr), rep: REPARTIDO[k] }; });
      const cierre = base + ap.reduce((a, x) => a + x.usd, 0) - p.eva;
      const malos = ap.filter(x => x.usd < 0 && !x.rep).sort((a, b) => a.usd - b.usd), buenos = ap.filter(x => x.usd > 0 && !x.rep).sort((a, b) => b.usd - a.usd);
      const frase = x => x.t === 'cap' ? `${x.n.toLowerCase()} de ${F.n(dV(p[x.k], V))} días de venta contra ${F.n(dV(ref[x.k], ref.ventas))}` : `${x.n.toLowerCase()} de ${F.p(Math.abs(x.r))} de la venta contra ${F.p(Math.abs(x.rr))}`;
      const crea = p.eva >= 0;
      const tit = crea ? `${e}: EVA de USD ${F.usd(p.eva)}; lo explica ${buenos.length ? frase(buenos[0]) : 'que sus ratios están en línea con las de EVA positivo'}`
        : `${e}: EVA de −USD ${F.usd(-p.eva)}; la diferencia principal es ${malos.length ? frase(malos[0]) : 'el volumen'}`;
      const baj = `Con los ratios de las ${crean.length} plazas que crean valor${crean.includes(p) ? ' (sin contarla a ella)' : ''}, su venta de USD ${F.usd(V)} daría un EVA de USD ${F.usd(base)}. ` +
        (malos.length ? `Le restan sobre todo ${malos.slice(0, 2).map(x => `${x.n.toLowerCase()} (USD ${F.usd(x.usd)})`).join(' y ')}` : 'Nada le resta frente a ellas') +
        (buenos.length ? `; le suman ${buenos.slice(0, 2).map(x => `${x.n.toLowerCase()} (USD +${F.usd(x.usd)})`).join(' y ')}.` : '.');
      box.innerHTML = `<div class="kick"><i></i>Por qué · ${esc(e)} · ${esc(per)}</div><h2>${esc(tit)}</h2><p class="baj">${esc(baj)}</p>
        <div class="bloque"><h3>De dónde sale la diferencia de EVA contra las plazas que crean valor</h3>
          <p class="sub">USD, ${esc(per)} · puente exacto: cada barra es la venta de la plaza × (su ratio − el de las que crean) × (1 − ${F.p(T_)}) o × WACC; cierra al dólar (diferencia ${F.usd(cierre)}).</p>
          <div class="gz" id="mpc-puente" style="height:380px"></div>
          <p class="fte">Plazas que crean valor: ${esc(crean.map(x => x.entidad).join(', '))}. ${Object.entries(REPARTIDO).filter(([, v]) => v).length ? `Aviso de las reglas: ${PIEZ.filter(([k]) => REPARTIDO[k]).map(([, n]) => n.toLowerCase()).join(', ')} ${PIEZ.filter(([k]) => REPARTIDO[k]).length > 1 ? 'son iguales' : 'es igual'} en todas las plazas (se reparten por venta o por costo, no se miden): no pueden ser causa propia de ninguna plaza.` : ''}</p></div>
        <div class="dos">
          <div class="bloque"><h3>Cuánto capital usa y de qué está hecho</h3><p class="sub">días de venta, ${esc(per)} · a la izquierda lo que financian los proveedores</p><div class="gz" id="mpc-cap" style="height:260px"></div>
            <p class="fte">Días = saldo ÷ venta anual × 365. Deudores: medidos cliente por cliente. ${REPARTIDO.stock ? 'Stock, bienes de uso y proveedores: repartidos por costo o por venta (iguales en todas las plazas).' : ''}</p></div>
          <div class="bloque"><h3>Qué vende: la mezcla por sector</h3><p class="sub">% de la venta, ${esc(per)} · la plaza contra su región</p><div class="gz" id="mpc-mix" style="height:260px"></div><p class="fte" id="mpc-mixf">Leyendo la ficha del territorio…</p></div>
        </div>
        <div class="bloque"><h3>Margen, gastos propios y cobro de cada plaza</h3><p class="sub">cada punto es una plaza (color = EVA); la seleccionada, con marco negro; línea punteada = las que crean valor</p>
          <div class="tres"><div><div class="gz" id="mpc-d1" style="height:230px"></div></div><div><div class="gz" id="mpc-d2" style="height:230px"></div></div><div><div class="gz" id="mpc-d3" style="height:230px"></div></div></div>
          <p class="lect" id="mpc-unif"></p></div>
        <div class="bloque"><h3>Los vendedores de ${esc(e)}: venta, clientes y el EVA que generan en la plaza</h3><p class="sub">USD, 12 meses · EVA de la cartera repartido por la venta del vendedor en esta plaza</p>
          <div class="gz" id="mpc-ven" style="height:280px"></div><div class="tabla-env" id="mpc-vtab"></div>
          <p class="fte">Fuente: Comercial (cartera de cada vendedor). EVA de la cartera = (MB + bonificaciones − estructura) × (1 − t) − WACC × (deudores por plazo pactado + resto del capital por venta). Índice de eficiencia: promedio de percentiles en 8 indicadores (0 a 100). Mezcla: Fitosanitarios, Fertilizantes, Semillas y Varios.</p></div>
        <div class="bloque"><h3>Las reglas: qué se cumple y qué no, con su dueño y su acción</h3><p class="sub">motor de reglas del territorio (T1 a T10), evaluadas con los números de la plaza</p><div class="tabla-env" id="mpc-reg"><div class="cargando">Evaluando las reglas…</div></div></div>`;

      // puente
      const pasos = [{ n: 'EVA con los ratios de las que crean', v: base, total: true, op: `venta ${F.usd(V)} × EVA por dólar de las plazas que crean` }]
        .concat(ap.filter(x => Math.abs(x.usd) >= 1).sort((a, b) => a.usd - b.usd).map(x => ({ n: x.n + (x.rep ? ' (repartido)' : ''), v: x.usd, rep: x.rep,
          op: `${F.usd(V)} × (${x.t === 'cap' ? F.n(dV(p[x.k], V)) + ' − ' + F.n(dV(ref[x.k], ref.ventas)) + ' días ÷ 365' : F.p(x.r) + ' − ' + F.p(x.rr)}) × ${x.t === 'cap' ? '−WACC ' + F.p(w) : '(1 − ' + F.p(T_) + ')'} · ${x.d}` })))
        .concat([{ n: `EVA de ${e}`, v: p.eva, total: true, op: opEva(p) }]);
      // cascada con barras flotantes (de un acumulado al siguiente): funciona con valores negativos
      let acc = 0; const tramos = pasos.map((x, i) => { let lo, hi, c;
        if (x.total) { lo = Math.min(0, x.v); hi = Math.max(0, x.v); c = x.v >= 0 ? COL.crea : COL.destruye; acc = x.v; }
        else { lo = Math.min(acc, acc + x.v); hi = Math.max(acc, acc + x.v); c = x.rep ? '#B9B4AC' : x.v >= 0 ? '#4F87C3' : '#D46A6E'; acc += x.v; }
        return [i, lo, hi, c]; });
      const vmin = Math.min(0, ...tramos.map(t => t[1])), vmax = Math.max(0, ...tramos.map(t => t[2])), pad = (vmax - vmin) * 0.12;
      nuevo('mpc-puente', { etq: { lectura: window.ETQ ? ETQ.cascada(pasos, v => 'USD ' + F.usd(v)) : '' }, grid: { left: 70, right: 20, top: 24, bottom: 92 }, tooltip: { ...tipE, trigger: 'item', formatter: q => { const x = pasos[q.dataIndex]; return `<b>${esc(x.n)}</b><br>USD ${F.usd(x.v)}<div style="margin-top:4px;color:#444">${esc(x.op)}</div>`; } },
        xAxis: { type: 'category', data: pasos.map(x => x.n), axisTick: { show: false }, axisLine: { lineStyle: { color: '#0D0D0D' } }, axisLabel: { interval: 0, fontSize: 10.5, color: '#333', width: 90, overflow: 'break' } },
        yAxis: { type: 'value', min: vmin - pad, max: vmax + pad, axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: '#E6E3DD' } }, axisLabel: { fontSize: 10.5, formatter: v => F.usd(v) } },
        series: [{ type: 'custom', data: tramos, encode: { x: 0, y: [1, 2] }, renderItem: (pa, api) => {
          const i = api.value(0), a = api.coord([i, api.value(1)]), b = api.coord([i, api.value(2)]), w = Math.min(46, api.size([1, 0])[0] * 0.62), x = pasos[i];
          const neg = x.v < 0, ty = neg ? a[1] + 5 : b[1] - 5;
          return { type: 'group', children: [
            { type: 'rect', shape: { x: a[0] - w / 2, y: b[1], width: w, height: Math.max(1, a[1] - b[1]) }, style: { fill: tramos[i][3] } },
            { type: 'text', style: { x: a[0], y: ty, text: (x.v > 0 && !x.total ? '+' : '') + F.usd(x.v), textAlign: 'center', textVerticalAlign: neg ? 'top' : 'bottom', fill: '#0D0D0D', font: '600 11px IBM Plex Sans Condensed, sans-serif' } }] }; } },
          { type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: '#0D0D0D', width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } }] });

      // capital
      const gr = [[e, agg([p])], ['Con EVA positivo', agg(crean)], ['Con EVA negativo', agg(destr)]];
      const CAPS = [['deudores', 'Deudores', COL.crea], ['stock', 'Stock', '#4F87C3'], ['bienes_uso', 'Bienes de uso', '#94B6DD'], ['caja_op', 'Caja', '#C9DAEE']];
      nuevo('mpc-cap', { grid: { left: 110, right: 30, top: 30, bottom: 26 }, legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 10, textStyle: { fontSize: 11 } },
        tooltip: { ...tipE, trigger: 'item', formatter: q => `<b>${esc(q.seriesName)} · ${esc(gr[q.dataIndex][0])}</b><br>${F.n(Math.abs(q.value))} días de venta` },
        xAxis: { type: 'value', axisLabel: { fontSize: 10.5, formatter: v => F.n(v) + ' d' }, splitLine: { lineStyle: { color: '#E6E3DD' } } },
        yAxis: { type: 'category', inverse: true, data: gr.map(g => g[0]), axisTick: { show: false }, axisLabel: { fontSize: 11.5, fontWeight: 600, color: '#0D0D0D' } },
        series: CAPS.map(([k, n, c]) => ({ name: n, type: 'bar', stack: 'k', barMaxWidth: 26, itemStyle: { color: c }, data: gr.map(g => +dV(g[1][k], g[1].ventas).toFixed(1)) }))
          .concat([{ name: 'Proveedores (financian)', type: 'bar', stack: 'k', barMaxWidth: 26, itemStyle: { color: '#B9B4AC' }, data: gr.map(g => -dV(g[1].proveedores, g[1].ventas)) }]) });

      // margen, gastos y cobro de todas las plazas
      const dot = (id, tit, f, fmt, refv) => nuevo(id, { title: { text: tit, left: 0, top: 0, textStyle: { fontSize: 12.5, fontWeight: 700 } }, grid: { left: 52, right: 52, top: 40, bottom: 30 },
        tooltip: { ...tipE, trigger: 'item', formatter: q => `<b>${esc(cmp[q.dataIndex].entidad)}</b><br>${esc(tit)}: ${fmt(q.value[0])}<br>EVA USD ${F.usd(cmp[q.dataIndex].eva)}` },
        xAxis: { type: 'value', scale: true, axisLabel: { fontSize: 10.5, formatter: fmt }, splitLine: { lineStyle: { color: '#E6E3DD' } } }, yAxis: { type: 'value', show: false, min: -1, max: 1 },
        series: [{ type: 'scatter', data: cmp.map((x, i) => ({ value: [f(x), ((i % 5) - 2) * 0.28], symbolSize: x === p ? 18 : 11, itemStyle: { color: colEva(x.eva), borderColor: x === p ? '#0D0D0D' : '#fff', borderWidth: x === p ? 3 : 1 } })),
          label: { show: true, formatter: q => cmp[q.dataIndex] === p ? e : '', position: 'top', fontSize: 11, fontWeight: 700, color: '#0D0D0D' },
          markLine: { silent: true, symbol: 'none', lineStyle: { color: '#0D0D0D', type: 'dashed' }, label: { show: true, formatter: 'las que crean', fontSize: 10 }, data: [{ xAxis: refv }] } }] });
      const rc = agg(crean);
      dot('mpc-d1', 'Margen bruto % de la venta', x => x.mb / x.ventas * 100, v => F.n(v) + ' %', rc.mb / rc.ventas * 100);
      dot('mpc-d2', 'Gastos propios % de la venta', x => -x.gastos / x.ventas * 100, v => F.n(v) + ' %', -rc.gastos / rc.ventas * 100);
      dot('mpc-d3', 'Días de cobro', x => dV(x.deudores, x.ventas), v => F.n(v) + ' d', dV(rc.deudores, rc.ventas));
      const mbs = cmp.map(x => x.mb / x.ventas), gs = cmp.map(x => -x.gastos / x.ventas);
      const rango = a => `${F.p(Math.min(...a))} a ${F.p(Math.max(...a))}`;
      $('#mpc-unif', app).innerHTML = `<b>Lectura</b>El costo de cada producto es el mismo en todas las plazas (lo fija la compañía); por eso el margen bruto sólo puede variar por precio y por mezcla: va de ${rango(mbs)} entre plazas. Los gastos propios —donde está la logística— van de ${rango(gs)}. ${esc(e)}: margen ${F.p(p.mb / V)}, gastos propios ${F.p(-p.gastos / V)}, cobro a ${F.n(dV(p.deudores, V))} días contra ${F.n(dV(rc.deudores, rc.ventas))} de las que crean.`;

      // mezcla por sector y reglas, de la ficha del territorio (misma ventana)
      const fq = new URLSearchParams({ nivel: 'plaza', id: e, periodo: st.periodo === 'ej' ? 'ej' : 'ltm', mes: S.mes });
      cache('mpc-ficha-' + fq, () => api('/api/pentagono/territorio/ficha?' + fq)).then(fi => {
        if (selActual !== e || !$('#mpc-mix', app)) return;
        const SEC = [['v_fito', 'Fitosanitarios', COL.crea], ['v_fert', 'Fertilizantes', '#4F87C3'], ['v_sem', 'Semillas', '#94B6DD'], ['v_chico', 'Pedidos chicos', '#C9DAEE'], ['v_otros', 'Otros', '#B9B4AC']];
        const filas = [[e, fi.entidad], [fi.puente && fi.puente.referencia || 'Su región', fi.referencia]].filter(f => f[1]);
        const tot = o => SEC.reduce((a, [k]) => a + (o[k] || 0), 0);
        nuevo('mpc-mix', { grid: { left: 110, right: 30, top: 30, bottom: 26 }, legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 10, textStyle: { fontSize: 11 } },
          tooltip: { ...tipE, trigger: 'item', formatter: q => `<b>${esc(q.seriesName)} · ${esc(filas[q.dataIndex][0])}</b><br>${F.n(q.value)} % de la venta · USD ${F.usd(filas[q.dataIndex][1][SEC[q.seriesIndex][0]])}` },
          xAxis: { type: 'value', max: 100, axisLabel: { fontSize: 10.5, formatter: v => v + ' %' }, splitLine: { lineStyle: { color: '#E6E3DD' } } },
          yAxis: { type: 'category', inverse: true, data: filas.map(f => f[0]), axisTick: { show: false }, axisLabel: { fontSize: 11.5, fontWeight: 600, color: '#0D0D0D' } },
          series: SEC.map(([k, n, c]) => ({ name: n, type: 'bar', stack: 'm', barMaxWidth: 26, itemStyle: { color: c }, data: filas.map(f => +((f[1][k] || 0) / (tot(f[1]) || 1) * 100).toFixed(1)) })) });
        $('#mpc-mixf', app).textContent = `Fuente: ficha del territorio (${fi.etiqueta || ''}), venta por rubro de los artículos. El margen por sector dentro de la plaza no está separado en la fuente: la mezcla explica el margen bruto sólo si los sectores tienen márgenes distintos.`;
        const rg = fi.reglas || [], fall = rg.filter(r => !r.cumple);
        const fmtR = (v, u) => v == null ? '–' : u === 'p' ? F.p(v) : u === 'd' ? F.n(v) + ' d' : u === 'usd' ? 'USD ' + F.usd(v) : F.n(v);
        $('#mpc-reg', app).innerHTML = `<p class="lect"><b>Resultado</b>${fall.length} de ${rg.length} reglas no se cumplen en ${esc(e)}. Cada una se evalúa con la cuenta escrita; el motor no opina.</p>
          <table class="t"><thead><tr><th></th><th>Regla</th><th>Hoy</th><th>Umbral</th><th>Efecto en el EVA</th><th>Dueño</th><th>Qué hacer</th></tr></thead><tbody>${rg.map(r => `<tr><td class="${r.cumple ? 'ok' : 'no'}">${r.cumple ? '✓' : '✗'} ${esc(r.id)}</td><td class="izq">${esc(r.nombre)}<br><span class="rep">${esc(r.base || '')}</span></td><td>${fmtR(r.valor, r.u)}</td><td>${esc(r.op || '')} ${fmtR(r.umbral, r.u)}</td><td class="${sg(r.impacto)}">${r.impacto == null ? '–' : F.usd(r.impacto)}</td><td class="izq">${esc(r.duenio || '')}</td><td class="izq">${esc(r.accion || '')}</td></tr>`).join('')}</tbody></table>`;
      }).catch(er => { const m = $('#mpc-mixf', app); if (m) m.textContent = 'No se pudo leer la ficha del territorio: ' + (er.message || er); const r = $('#mpc-reg', app); if (r) r.innerHTML = ''; });

      // vendedores (cartera de Comercial)
      try { VEND = VEND || await cache('mpc-vend', () => api('/api/comercial/resumen')); } catch (er) { VEND = null; }
      if (selActual !== e || !$('#mpc-ven', app)) return;
      const vs = ((VEND && VEND.vendedores) || []).filter(v => v.plazas && v.plazas[e] > 0).map(v => { const tot = v.ltm.venta || 1, sh = v.plazas[e] / tot;
        return { id: v.id, n: v.nombre, venta: v.plazas[e], sh, eva: (v.ltm.eva || 0) * sh, eva_tot: v.ltm.eva, mb: v.ltm.mb_pct, plazo: v.ltm.plazo, cli: v.ltm.activos, ind: v.indice, rub: v.rubros || {} }; })
        .sort((a, b) => a.eva - b.eva);
      if (!vs.length) { $('#mpc-vtab', app).innerHTML = '<p class="nota">Sin carteras de vendedores en esta plaza.</p>'; return; }
      nuevo('mpc-ven', { grid: { left: 150, right: 70, top: 8, bottom: 26 }, tooltip: { ...tipE, trigger: 'item', formatter: q => { const v = vs[q.dataIndex]; return `<b>${esc(v.n)}</b><br>Venta en ${esc(e)}: USD ${F.usd(v.venta)} (${F.p(v.sh)} de su cartera)<br>EVA en la plaza: USD ${F.usd(v.eva)}<div style="margin-top:4px;color:#444">EVA de la cartera ${F.usd(v.eva_tot)} × ${F.p(v.sh)} · MB ${F.p(v.mb)} · plazo ${F.n(v.plazo)} d</div>`; } },
        xAxis: { type: 'value', axisLabel: { fontSize: 10.5, formatter: v => F.usd(v) }, splitLine: { lineStyle: { color: '#E6E3DD' } } },
        yAxis: { type: 'category', data: vs.map(v => String(v.n).slice(0, 24)), axisTick: { show: false }, axisLabel: { fontSize: 11, color: '#0D0D0D' } },
        series: [{ type: 'bar', barMaxWidth: 18, data: vs.map(v => ({ value: v.eva, itemStyle: { color: colEva(v.eva * 3) } })), label: { show: true, position: 'right', fontSize: 10.5, formatter: q => F.usd(q.value) },
          markLine: { silent: true, symbol: 'none', lineStyle: { color: '#0D0D0D' }, label: { show: false }, data: [{ xAxis: 0 }] } }] });
      const RUB = [['Fitosanitarios', COL.crea], ['Fertilizantes', '#4F87C3'], ['Semillas', '#94B6DD'], ['Varios', '#B9B4AC']];
      const mix = r => { const t = RUB.reduce((a, [k]) => a + (r[k] || 0), 0) || 1; return `<span class="mix" title="${RUB.map(([k]) => `${k} ${F.p((r[k] || 0) / t)}`).join(' · ')}">${RUB.map(([k, col]) => `<i style="width:${(r[k] || 0) / t * 100}%;background:${col}"></i>`).join('')}</span>`; };
      $('#mpc-vtab', app).innerHTML = `<table class="t"><thead><tr><th>Vendedor</th><th>Venta en la plaza</th><th>% de su cartera</th><th>Clientes</th><th>MB %</th><th>Plazo</th><th>EVA en la plaza</th><th>Índice</th><th>Mezcla</th></tr></thead><tbody>${vs.slice().sort((a, b) => b.venta - a.venta).map(v => `<tr><td class="izq">${esc(v.n)}</td><td>${F.usd(v.venta)}</td><td>${F.p(v.sh)}</td><td>${F.n(v.cli)}</td><td>${F.p(v.mb)}</td><td>${F.n(v.plazo)} d</td><td class="${sg(v.eva)}">${F.usd(v.eva)}</td><td>${v.ind == null ? '–' : F.n(v.ind)}</td><td>${mix(v.rub)}</td></tr>`).join('')}
        <tr class="tot"><td>Suma</td><td>${F.usd(vs.reduce((a, v) => a + v.venta, 0))}</td><td></td><td></td><td></td><td></td><td class="${sg(vs.reduce((a, v) => a + v.eva, 0))}">${F.usd(vs.reduce((a, v) => a + v.eva, 0))}</td><td></td><td></td></tr></tbody></table>`;
    }

    /* ---------- el mapa: MapLibre si se puede, SVG si no */
    let mapa = null, marcadores = {}, rotulos = [], zonasMk = [], encuadrar = () => { }, aplicarCapas = () => { }, seleccionarMapa = () => { };
    function seleccionar(e) {
      selActual = e; pintarPanel(e); seleccionarMapa(e); pintarCausas(e).catch(er => { const c = $('#mp-causas', app); if (c) c.innerHTML = `<div class="aviso">No se pudo armar el porqué: ${esc(er.message || er)}</div>`; });
    }
    const lienzo = $('#mp-mapa', app);
    const bboxRegion = () => { const xs = conGeo.map(p => p.lon), ys = conGeo.map(p => p.lat); return [[Math.min(...xs) - .5, Math.min(...ys) - .45], [Math.max(...xs) + .5, Math.max(...ys) + .45]]; };
    const bboxPais = () => { const b = bboxRegion(); return [[b[0][0], Math.min(b[0][1], -35.2)], [Math.max(b[1][0], -57.9), b[1][1]]]; };
    leyenda();
    try {
      if (!webgl()) throw new Error('El navegador no tiene WebGL');
      const [ml, base] = await Promise.all([maplibre(), estiloBase()]);
      if (!vivo()) return;
      $('#mp-fuente', app).innerHTML = fuenteTxt(base.nombre);
      await new Promise((ok, mal) => {
        mapa = new ml.Map({ container: lienzo, style: base.estilo, bounds: st.encuadre === 'pais' ? bboxPais() : bboxRegion(), fitBoundsOptions: { padding: 24 },
          attributionControl: { compact: true }, cooperativeGestures: true,
          locale: { 'CooperativeGesturesHandler.WindowsHelpText': 'Usá Ctrl + rueda para acercar o alejar el mapa', 'CooperativeGesturesHandler.MacHelpText': 'Usá ⌘ + rueda para acercar o alejar el mapa',
            'CooperativeGesturesHandler.MobileHelpText': 'Usá dos dedos para mover el mapa', 'NavigationControl.ZoomIn': 'Acercar', 'NavigationControl.ZoomOut': 'Alejar' }, dragRotate: false, pitchWithRotate: false, maxZoom: 12, minZoom: 4 });
        mapa.touchZoomRotate.disableRotation();
        mapa.addControl(new ml.NavigationControl({ showCompass: false }), 'top-right');
        const t = setTimeout(() => mal(new Error('El mapa base no respondió')), 12000);
        mapa.on('load', () => { clearTimeout(t); ok(); });
        mapa.on('error', ev => { if (!mapa.loaded() && ev && ev.error && /style|Failed to fetch/i.test(String(ev.error.message))) { clearTimeout(t); mal(ev.error); } });
      });
      montarCapasGL(window.maplibregl);
    } catch (e) {
      if (mapa) { try { mapa.remove(); } catch (x) { } mapa = null; }
      if (!vivo() || !$('#mp-fuente', app)) return;
      lienzo.innerHTML = '';
      $('#mp-fuente', app).innerHTML = fuenteTxt('propio (departamentos del IGN; sin conexión al mapa base: ' + esc(e.message || e) + ')');
      montarSVG();
    }

    function montarCapasGL(ml) {
      const fc = f => ({ type: 'FeatureCollection', features: f });
      const pt = (lon, lat, props) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: [lon, lat] }, properties: props });
      // primera capa de símbolos del estilo base: las nuestras van debajo de los rótulos de las ciudades
      const sobrePlaza = ev => !!(ev.originalEvent && ev.originalEvent.target && ev.originalEvent.target.closest && ev.originalEvent.target.closest('.mp-pz'));
      const capaRotulos = (mapa.getStyle().layers || []).find(l => l.type === 'symbol');
      const antes = capaRotulos ? capaRotulos.id : undefined;
      if (GJ && GJ.features) {
        const gj = { type: 'FeatureCollection', features: GJ.features.map((f, i) => { const d = deptos[f.properties.id]; const c = d ? colPart(d.participacion) : null; return { ...f, id: i, properties: { ...f.properties, i, col: c || '#ffffff', op: c ? 0.72 : 0 } }; }) };
        mapa.addSource('mp-dep', { type: 'geojson', data: gj });
        mapa.addLayer({ id: 'mp-dep-f', type: 'fill', source: 'mp-dep', paint: { 'fill-color': ['get', 'col'], 'fill-opacity': ['get', 'op'] } }, antes);
        mapa.addLayer({ id: 'mp-dep-l', type: 'line', source: 'mp-dep', paint: { 'line-color': COL.borde, 'line-width': ['interpolate', ['linear'], ['zoom'], 5, .2, 9, .8] } }, antes);
        mapa.on('mousemove', 'mp-dep-f', ev => { if (!st.capas.part || hayPunto(ev) || sobrePlaza(ev)) return; const f = ev.features[0]; verTip(tipDepto(f.properties, deptos[f.properties.id]), ev.originalEvent); });
        mapa.on('mouseleave', 'mp-dep-f', ocultar);
        mapa.on('click', 'mp-dep-f', ev => { if (!st.capas.part || hayPunto(ev) || sobrePlaza(ev)) return; const f = ev.features[0]; panelDepto(f.properties, deptos[f.properties.id]); });
      }
      // zonas de los vendedores: círculo del radio de la zona alrededor de cada plaza
      mapa.addSource('mp-zon', { type: 'geojson', data: fc(conGeo.map(p => ({ type: 'Feature', geometry: { type: 'LineString', coordinates: circulo(p.lon, p.lat, radioKm) }, properties: { e: p.entidad } }))) });
      mapa.addLayer({ id: 'mp-zon', type: 'line', source: 'mp-zon', paint: { 'line-color': COL.zona, 'line-width': 1.1, 'line-dasharray': [3, 3], 'line-opacity': .7 } }, antes);
      // proveedores (anillos) y clientes (burbujas)
      mapa.addSource('mp-prv', { type: 'geojson', data: fc(R.proveedores.map((l, i) => pt(l.lon, l.lat, { i, r: rP(l) }))) });
      mapa.addLayer({ id: 'mp-prv', type: 'circle', source: 'mp-prv', paint: { 'circle-radius': ['get', 'r'], 'circle-color': '#ffffff', 'circle-opacity': .25, 'circle-stroke-color': COL.prov, 'circle-stroke-width': 1.4 } });
      mapa.addSource('mp-cli', { type: 'geojson', data: fc(R.localidades.map((l, i) => pt(l.lon, l.lat, { i, r: rL(l), c: (l.eva || 0) >= 0 ? COL.cliCrea : COL.cliDestr }))) });
      mapa.addLayer({ id: 'mp-cli', type: 'circle', source: 'mp-cli', paint: { 'circle-radius': ['get', 'r'], 'circle-color': ['get', 'c'], 'circle-opacity': .62, 'circle-stroke-color': '#ffffff', 'circle-stroke-width': .6 } });
      [['mp-cli', i => tipLoc(R.localidades[i]), i => panelLoc(R.localidades[i], false)], ['mp-prv', i => tipProv(R.proveedores[i]), i => panelLoc(R.proveedores[i], true)]].forEach(([id, t, c]) => {
        mapa.on('mousemove', id, ev => { if (sobrePlaza(ev)) return; mapa.getCanvas().style.cursor = 'pointer'; verTip(t(ev.features[0].properties.i), ev.originalEvent); });
        mapa.on('mouseleave', id, () => { mapa.getCanvas().style.cursor = ''; ocultar(); });
        mapa.on('click', id, ev => { if (!sobrePlaza(ev)) c(ev.features[0].properties.i); });
      });
      function hayPunto(ev) { const ids = ['mp-cli', 'mp-prv'].filter(id => mapa.getLayer(id) && mapa.getLayoutProperty(id, 'visibility') !== 'none'); return ids.length && mapa.queryRenderedFeatures(ev.point, { layers: ids }).length > 0; }
      // plazas: marcadores HTML (círculo + nombre), por encima de todo
      conGeo.slice().sort((a, b) => b.ventas - a.ventas).forEach(p => {
        const r = radioPz(p), el = document.createElement('div');
        el.className = 'mp-pz';
        el.innerHTML = `<div class="o" style="width:${2 * r}px;height:${2 * r}px;background:${colEva(p.eva)}"></div>`;
        el.onmouseenter = ev => verTip(tipPlaza(p), ev); el.onmousemove = mover; el.onmouseleave = ocultar;
        el.onclick = ev => { ev.stopPropagation(); seleccionar(p.entidad); };
        marcadores[p.entidad] = new ml.Marker({ element: el, anchor: 'center' }).setLngLat([p.lon, p.lat]).addTo(mapa);
      });
      // rótulos de las plazas en marcadores propios, agregados después: ningún círculo los tapa
      conGeo.forEach(p => { const el = document.createElement('div'); el.className = 'mp-pz'; el.style.pointerEvents = 'none';
        el.innerHTML = `<span class="t" style="left:${radioPz(p) + 4}px">${esc(p.entidad)}</span>`;
        rotulos.push(new ml.Marker({ element: el, anchor: 'center' }).setLngLat([p.lon, p.lat]).addTo(mapa)); });
      zonasMk = conGeo.map(p => { const el = document.createElement('div'); el.className = 'mp-zl'; el.textContent = `${ven(p)} vendedores`;
        el.onmouseenter = ev => verTip(`<b>Zona de ${esc(p.entidad)}</b><table>${(p.vendedores || []).map(v => `<tr><td>${esc(String(v.n).slice(0, 26))}</td><td>USD ${F.usd(v.venta)}</td><td>${F.n(v.clientes)} cl.</td></tr>`).join('')}</table><div class="op">Venta de cada vendedor en la plaza, ${esc(per)}; zona = ${F.n(radioKm)} km alrededor de la plaza</div>`, ev);
        el.onmousemove = mover; el.onmouseleave = ocultar; el.onclick = () => seleccionar(p.entidad);
        return new ml.Marker({ element: el, anchor: 'bottom' }).setLngLat([p.lon, p.lat + radioKm / 110.57]); });
      aplicarCapas = () => {
        const vis = (id, on) => mapa.getLayer(id) && mapa.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none');
        vis('mp-dep-f', st.capas.part); vis('mp-cli', st.capas.clientes); vis('mp-prv', st.capas.prov); vis('mp-zon', st.capas.zonas);
        Object.values(marcadores).concat(rotulos).forEach(m => m.getElement().style.display = st.capas.plazas ? '' : 'none');
        zonasMk.forEach(m => st.capas.zonas && !angosto() ? m.addTo(mapa) : m.remove());
      };
      encuadrar = () => mapa.fitBounds(st.encuadre === 'pais' ? bboxPais() : bboxRegion(), { padding: 24, duration: 600 });
      seleccionarMapa = e => {
        Object.entries(marcadores).forEach(([k, m]) => m.getElement().querySelector('.o').classList.toggle('sel', k === e));
        const p = PZ[e]; if (p && p.lat != null && st.encuadre === 'region') mapa.easeTo({ center: [p.lon, p.lat], duration: 500 });
      };
      aplicarCapas();
      new ResizeObserver(() => mapa && mapa.resize()).observe(lienzo);
    }

    /* ---------- respaldo sin internet: SVG con los departamentos del IGN */
    function montarSVG() {
      const W = 1000, b = st.encuadre === 'pais' ? bboxPais() : bboxRegion();
      const lat0 = (b[0][1] + b[1][1]) / 2, kx = Math.cos(lat0 * Math.PI / 180);
      const sx = W / ((b[1][0] - b[0][0]) * kx), H = Math.round((b[1][1] - b[0][1]) * sx);
      const q = W / (lienzo.clientWidth || W);                    // px de pantalla → unidades del viewBox
      const X = lon => ((lon - b[0][0]) * kx * sx).toFixed(1), Y = lat => ((b[1][1] - lat) * sx).toFixed(1);
      const anillo = r => 'M' + r.map(([x, y]) => X(x) + ',' + Y(y)).join('L') + 'Z';
      const deps = (GJ && GJ.features || []).map(f => {
        const g = f.geometry, polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
        const d = deptos[f.properties.id], c = d ? colPart(d.participacion) : null;
        return `<path class="d" data-id="${esc(f.properties.id)}" d="${polys.map(p => p.map(anillo).join('')).join('')}" fill="${st.capas.part && c ? c : '#FBFBFA'}"></path>`;
      }).join('');
      const zon = st.capas.zonas ? conGeo.map(p => `<path d="${anillo(circulo(p.lon, p.lat, radioKm))}" fill="none" stroke="${COL.zona}" stroke-dasharray="4 4" stroke-width="1"></path><text x="${X(p.lon)}" y="${(+Y(p.lat + radioKm / 110.57) - 3)}" font-size="${11 * q}" text-anchor="middle" fill="#333">${ven(p)} vendedores</text>`).join('') : '';
      const prv = st.capas.prov ? R.proveedores.map((l, i) => `<circle data-p="${i}" cx="${X(l.lon)}" cy="${Y(l.lat)}" r="${rP(l) * q}" fill="rgba(255,255,255,.3)" stroke="${COL.prov}" stroke-width="1.3"></circle>`).join('') : '';
      const cli = st.capas.clientes ? R.localidades.map((l, i) => `<circle data-l="${i}" cx="${X(l.lon)}" cy="${Y(l.lat)}" r="${rL(l) * q}" fill="${(l.eva || 0) >= 0 ? COL.cliCrea : COL.cliDestr}" fill-opacity=".62" stroke="#fff" stroke-width=".6"></circle>`).join('') : '';
      const pz = st.capas.plazas ? conGeo.map(p => `<g data-e="${esc(p.entidad)}"><circle cx="${X(p.lon)}" cy="${Y(p.lat)}" r="${radioPz(p) * q}" fill="${colEva(p.eva)}" stroke="#fff" stroke-width="1.5"></circle>${selActual === p.entidad ? `<rect x="${+X(p.lon) - (radioPz(p) + 8) * q}" y="${+Y(p.lat) - (radioPz(p) + 8) * q}" width="${2 * (radioPz(p) + 8) * q}" height="${2 * (radioPz(p) + 8) * q}" fill="none" stroke="#0D0D0D" stroke-width="${3 * q}"></rect>` : ''}<text x="${+X(p.lon) + (radioPz(p) + 4) * q}" y="${+Y(p.lat) - 6 * q}" font-size="${12 * q}" font-weight="600" fill="#0D0D0D" paint-order="stroke" stroke="#fff" stroke-width="${3 * q}">${esc(p.entidad)}</text></g>`).join('') : '';
      lienzo.innerHTML = `<svg class="mp-svg" viewBox="0 0 ${W} ${H}" width="100%" height="100%" preserveAspectRatio="xMidYMid meet">${deps}${zon}${prv}${cli}${pz}</svg>`;
      const sv = $('svg', lienzo);
      sv.addEventListener('mousemove', ev => {
        const t = ev.target, g = t.closest('g[data-e]');
        if (g) return verTip(tipPlaza(PZ[g.dataset.e]), ev);
        if (t.dataset.l != null) return verTip(tipLoc(R.localidades[+t.dataset.l]), ev);
        if (t.dataset.p != null) return verTip(tipProv(R.proveedores[+t.dataset.p]), ev);
        if (t.dataset.id && st.capas.part) { const f = GJ.features.find(f => f.properties.id === t.dataset.id); return verTip(tipDepto(f.properties, deptos[t.dataset.id]), ev); }
        ocultar();
      });
      sv.addEventListener('mouseleave', ocultar);
      sv.addEventListener('click', ev => {
        const t = ev.target, g = t.closest('g[data-e]');
        if (g) return seleccionar(g.dataset.e);
        if (t.dataset.l != null) return panelLoc(R.localidades[+t.dataset.l], false);
        if (t.dataset.p != null) return panelLoc(R.proveedores[+t.dataset.p], true);
        if (t.dataset.id) { const f = GJ.features.find(f => f.properties.id === t.dataset.id); panelDepto(f.properties, deptos[t.dataset.id]); }
      });
      aplicarCapas = montarSVG; encuadrar = montarSVG; seleccionarMapa = montarSVG;
    }
    // arranca con la plaza que más destruye seleccionada: es la que abre la conversación
    { const pr = neg.find(x => x.lat != null && cmp.includes(x)); if (pr) seleccionar(pr.entidad); }
  }

  window.MAPA = { vista };
})();
