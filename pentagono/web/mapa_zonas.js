/* Tablero de la Dirección · Mapa por zonas.
   Coropleta en SVG propio (sin mapa base externo): todas las provincias del IGN y los departamentos de la región, coloreados por la
   magnitud de la variable elegida (venta, margen, margen %, EVA, clientes, venta por cliente, ROIC) en tres niveles: zonas comerciales
   (plazas, con las cifras canónicas de rentabilidad.plazas_meses), departamentos y provincias; para cualquier ejercicio o 12 meses.
   Tooltip con la operación; clic = ficha completa de la zona, con drill hasta el comprobante.
   Datos: /api/mercado/zonas · /api/mercado/provincias · /api/mercado/geo (mercado/zonas_mapa.py). Registro: window.RUTAS_EXTRA. */
(function () {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const leer = k => { try { return JSON.parse(localStorage.getItem('mz-' + k)); } catch (e) { return null; } };
  const guardar = (k, v) => { try { localStorage.setItem('mz-' + k, JSON.stringify(v)); } catch (e) { } };
  // paleta del diseño editorial: azules por magnitud, rojo de dato para lo que destruye valor, verde sólo para lo seleccionado
  const AZ = ['#EAF0F8', '#C9DAEE', '#9DBCE0', '#6C98CC', '#3F72B0', '#1D5A99', '#123E6E'];
  const RO = ['#F6E0E0', '#E8AAAC', '#D46A6E', '#B8282E', '#7E1A1F'];
  const SIN = '#F4F4F1', SEL = '#1F7A5A';
  const LON0 = -74, LAT0 = -21.5, S = 100, KX = Math.cos(35 * Math.PI / 180);
  const X = lon => (lon - LON0) * KX * S, Y = lat => (LAT0 - lat) * S;

  const VARS = {
    venta: { t: 'Venta', u: 'usd', op: () => 'Σ facturas del período en USD' },
    mb: { t: 'Margen bruto', u: 'usd', op: () => 'venta − costo de lo vendido (costo del ERP)' },
    mb_pct: { t: 'Margen %', u: 'p', ratio: true, op: () => 'margen bruto ÷ venta' },
    eva: { t: 'EVA', u: 'usd', div: true, op: n => n === 'zonas' ? 'NOPAT − WACC × capital × meses ÷ 12 (fuente única: rentabilidad por plaza)' : 'Σ EVA de sus clientes = Σ [venta ÷ venta de la plaza × EVA de la plaza + (MB − venta × MB % de la plaza)]' },
    clientes: { t: 'Clientes', u: 'n', op: () => 'clientes con al menos una factura en el período' },
    venta_cliente: { t: 'Venta por cliente', u: 'usd', ratio: true, op: () => 'venta ÷ clientes' },
    roic: { t: 'ROIC', u: 'p', ratio: true, div0: 'wacc', solo: 'zonas', op: () => 'NOPAT ÷ capital invertido, anualizado' }
  };
  const NIVELES = [['zonas', 'Zonas comerciales'], ['deptos', 'Departamentos'], ['provincias', 'Provincias']];
  const NOM_NIVEL = { zonas: 'zona', deptos: 'departamento', provincias: 'provincia' };

  function estilos() {
    if ($('#mz-estilos')) return;
    const s = document.createElement('style'); s.id = 'mz-estilos';
    s.textContent = `
.mz-ctrl{display:grid;grid-template-columns:auto 1fr;gap:10px 16px;align-items:center;margin:16px 0 18px;font-size:12.5px;color:var(--tinta2)}
.mz-ctrl .l{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris);font-weight:600}
.mz-chips{display:flex;flex-wrap:wrap;gap:6px}
.mz-chip{border:1px solid var(--regla,#D9D9D9);background:var(--papel);padding:5px 11px;font:500 12.5px/1.2 var(--sans);color:var(--tinta2);cursor:pointer;transition:all .15s}
.mz-chip:hover{border-color:var(--tinta);color:var(--tinta)}
.mz-chip.on{background:var(--tinta);border-color:var(--tinta);color:#fff;font-weight:600}
.mz-chip[disabled]{opacity:.35;cursor:not-allowed}
.mz-cuerpo{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:28px;align-items:start}
@media (max-width:1100px){.mz-cuerpo{grid-template-columns:minmax(0,1fr)}}
.mz-lienzo{position:relative;height:680px;border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla,#E5E5E5);background:linear-gradient(180deg,#FBFBFA,#F3F4F6);overflow:hidden;cursor:grab;user-select:none;touch-action:none}
.mz-lienzo.arr{cursor:grabbing}
@media (max-width:700px){.mz-lienzo{height:500px}}
.mz-lienzo svg{display:block;width:100%;height:100%}
.mz-lienzo path.f{transition:fill .5s ease, opacity .3s;cursor:pointer}
.mz-lienzo path.f:hover,.mz-lienzo path.f.hov{stroke:#0D0D0D;stroke-width:1.6}
.mz-lienzo path.f.sel{stroke:${SEL};stroke-width:3}
.mz-lienzo .prov-l{fill:none;stroke:#6E6A64;stroke-width:1.1;pointer-events:none}
.mz-lienzo .dep-l{stroke:#FFFFFF;stroke-width:.6}
.mz-lienzo text{pointer-events:none;font-family:var(--sans)}
.mz-lienzo .rot{font-weight:700;fill:#0D0D0D;paint-order:stroke;stroke:#fff;stroke-width:3.5px;stroke-linejoin:round}
.mz-lienzo .rot2{font-weight:500;fill:#333;paint-order:stroke;stroke:#fff;stroke-width:3px}
.mz-zoom{position:absolute;right:12px;top:12px;display:flex;flex-direction:column;gap:4px;z-index:2}
.mz-zoom button{width:32px;height:32px;border:1px solid var(--tinta);background:#fff;font:600 16px/1 var(--sans);cursor:pointer;color:var(--tinta)}
.mz-zoom button.txt{font-size:10px;width:auto;padding:0 8px;height:26px}
.mz-ayuda{position:absolute;left:12px;bottom:10px;font-size:11px;color:var(--gris);background:rgba(255,255,255,.85);padding:2px 6px}
.mz-ley{display:flex;flex-wrap:wrap;align-items:center;gap:6px 18px;margin:10px 0 4px;font-size:12px;color:var(--tinta2)}
.mz-ley .esc{display:inline-flex;align-items:stretch}
.mz-ley .esc span{display:inline-flex;flex-direction:column;align-items:center;font-size:10.5px;color:var(--gris);min-width:54px}
.mz-ley .esc i{display:block;width:100%;height:12px;margin-bottom:3px}
.mz-tip{position:fixed;z-index:70;pointer-events:none;background:#fff;border:1px solid var(--tinta);border-top:4px solid var(--tinta);padding:9px 12px 8px;font-size:12px;line-height:1.45;max-width:340px;color:var(--tinta);display:none;box-shadow:0 6px 18px rgba(0,0,0,.12)}
.mz-tip .k{font-size:10px;text-transform:uppercase;letter-spacing:.08em;color:var(--gris)}
.mz-tip b.n{display:block;font-family:var(--serif);font-size:17px;line-height:1.15;margin:1px 0 4px}
.mz-tip .v{font-family:var(--serif);font-size:24px;font-weight:700;line-height:1.1}
.mz-tip .rk{color:var(--gris);font-size:11px;margin-bottom:5px}
.mz-tip table{border-collapse:collapse;width:100%;margin-top:3px}.mz-tip td{padding:1px 0;font-variant-numeric:tabular-nums}.mz-tip td+td{text-align:right;padding-left:12px;font-weight:600}
.mz-tip .op{color:var(--gris);font-size:10.5px;margin-top:6px;border-top:1px solid #E5E5E5;padding-top:4px}
.mz-panel{border-top:1px solid var(--tinta);position:relative;padding-top:12px;min-height:200px}
.mz-panel:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.mz-panel h3{font-family:var(--serif);font-size:28px;line-height:1.08;margin:2px 0 3px;font-weight:700}
.mz-panel .s{font-size:12px;color:var(--gris);margin:0 0 10px}
.mz-panel h4{font-size:10.5px;text-transform:uppercase;letter-spacing:.08em;margin:18px 0 6px;color:var(--tinta);border-bottom:1px solid var(--tinta);padding-bottom:3px}
.mz-rank{list-style:none;margin:6px 0 0;padding:0 4px 0 0;max-height:640px;overflow:auto}
.mz-rank li{display:grid;grid-template-columns:22px minmax(0,1fr) 92px;align-items:center;gap:8px;padding:5px 2px;border-bottom:1px solid #EEE;cursor:pointer;font-size:12.5px;transition:background .15s}
.mz-rank li:hover,.mz-rank li.hov{background:#F4F5F7}
.mz-rank li .i{color:var(--gris);font-size:11px;text-align:right}
.mz-rank li .nm{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mz-rank li .nm small{color:var(--gris);font-size:10.5px;margin-left:4px}
.mz-rank li .br{height:6px;margin-top:3px;background:#EEE;position:relative}
.mz-rank li .br i{position:absolute;top:0;height:6px}
.mz-rank li .vl{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.mz-dl{display:grid;grid-template-columns:1fr auto;margin:4px 0 6px;border-top:1px solid #E5E5E5}
.mz-dl>div{display:contents}
.mz-dl dt,.mz-dl dd{margin:0;padding:6px 0;border-bottom:1px solid #E5E5E5;font-size:12.5px}
.mz-dl dt small{display:block;color:var(--gris);font-size:10.5px;line-height:1.3}
.mz-dl dd{text-align:right;font-variant-numeric:tabular-nums;font-weight:600;padding-left:12px}
.mz-dl dd.g{font-family:var(--serif);font-size:24px}
.mz-pos{color:#1D5A99}.mz-neg{color:#B8282E}
.mz-panel table.t{font-size:12px;width:100%}.mz-panel table.t td{padding:4px 5px}.mz-panel table.t th{padding:5px;font-size:10px}
.mz-panel .tabla-env{max-height:280px}
.mz-volver{border:0;background:none;color:var(--gris);font-size:12px;cursor:pointer;padding:0;margin-bottom:4px}
.mz-volver:hover{color:var(--tinta)}
.mz-acc{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 4px}
.mz-tags{display:flex;flex-wrap:wrap;gap:5px;margin:4px 0}
.mz-tags button{border:1px solid #D9D9D9;background:#fff;font-size:11.5px;padding:3px 8px;cursor:pointer}
.mz-tags button:hover{border-color:var(--tinta)}
.mz-nota{font-size:11px;color:var(--gris);margin-top:10px;padding-top:6px;border-top:1px solid #E5E5E5;line-height:1.5}
.mz-cargando{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;background:rgba(255,255,255,.55);font-family:var(--serif);font-style:italic;color:var(--gris);font-size:18px;opacity:0;pointer-events:none;transition:opacity .2s}
.mz-cargando.on{opacity:1}
`;
    document.head.append(s);
  }

  /* ------------------------------------------------------------------ geometría → SVG */
  const anillo = r => 'M' + r.map(([x, y]) => X(x).toFixed(1) + ',' + Y(y).toFixed(1)).join('L') + 'Z';
  function caja(polys) {
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, mayor = null, am = -1;
    polys.forEach(p => { const r = p[0]; let a0 = 1e9, b0 = 1e9, a1 = -1e9, b1 = -1e9;
      r.forEach(([x, y]) => { const px = X(x), py = Y(y); a0 = Math.min(a0, px); a1 = Math.max(a1, px); b0 = Math.min(b0, py); b1 = Math.max(b1, py); });
      x0 = Math.min(x0, a0); x1 = Math.max(x1, a1); y0 = Math.min(y0, b0); y1 = Math.max(y1, b1);
      const ar = (a1 - a0) * (b1 - b0); if (ar > am) { am = ar; mayor = r; } });
    // centro del polígono mayor (promedio de vértices: suficiente para el rótulo)
    const cx = mayor.reduce((a, p) => a + X(p[0]), 0) / mayor.length, cy = mayor.reduce((a, p) => a + Y(p[1]), 0) / mayor.length;
    return { x0, y0, x1, y1, cx, cy };
  }
  const polysDe = g => g.type === 'Polygon' ? [g.coordinates] : g.coordinates;

  /* ------------------------------------------------------------------ escala de color */
  function cuantiles(xs, k) {
    const v = xs.slice().sort((a, b) => a - b); if (!v.length) return [];
    const out = []; for (let i = 1; i < k; i++) out.push(v[Math.min(v.length - 1, Math.floor(i * v.length / k))]);
    return [...new Set(out)];
  }
  function escala(vals, divergente, centro = 0) {
    const pos = vals.filter(v => v > centro), neg = vals.filter(v => v < centro);
    if (!divergente) {
      const c = cuantiles(vals, Math.min(7, Math.max(2, vals.length)));
      const cls = c.length + 1, pal = AZ.slice(AZ.length - cls);
      const f = v => { let i = 0; while (i < c.length && v > c[i]) i++; return pal[i]; };
      const tramos = pal.map((col, i) => ({ col, a: i ? c[i - 1] : Math.min(...vals), b: i < c.length ? c[i] : Math.max(...vals) }));
      return { f, tramos };
    }
    const cp = cuantiles(pos, Math.min(5, Math.max(1, pos.length))), cn = cuantiles(neg.map(v => -v), Math.min(4, Math.max(1, neg.length)));
    const palP = AZ.slice(AZ.length - (cp.length + 1)), palN = RO.slice(RO.length - (cn.length + 1));
    const f = v => { if (v >= centro) { let i = 0; while (i < cp.length && v > cp[i]) i++; return palP[i]; } let i = 0; while (i < cn.length && -v > cn[i]) i++; return palN[i]; };
    const tn = neg.length ? palN.map((col, i) => ({ col, a: -(i < cn.length ? cn[i] : Math.max(...neg.map(v => -v))), b: -(i ? cn[i - 1] : Math.min(...neg.map(v => -v))) })).reverse() : [];
    const tp = pos.length ? palP.map((col, i) => ({ col, a: i ? cp[i - 1] : Math.min(...pos), b: i < cp.length ? cp[i] : Math.max(...pos) })) : [];
    return { f, tramos: [...tn, ...tp], div: true };
  }

  /* ------------------------------------------------------------------ la vista */
  async function vista(app, ctx) {
    const { api, cache, D } = ctx;
    const F = window.G.F;
    estilos();
    const vivo = () => location.hash.replace(/^#\/?/, '').split('?')[0] === 'mapa';
    const st = Object.assign({ var: 'eva', nivel: 'zonas', periodo: 'ej', ej: null, enc: 'region' }, leer('estado') || {});
    app.innerHTML = '<div class="cargando">Dibujando las provincias y las zonas…</div>';
    let GP, GD, DAT;
    try {
      [GP, GD] = await Promise.all([cache('mz-prov', () => api('/api/mercado/provincias')), cache('mapa-geo', () => api('/api/mercado/geo'))]);
      DAT = await traer();
    } catch (e) { if (vivo()) app.innerHTML = `<div class="aviso">No se pudo armar el mapa por zonas: ${esc(e.message || e)}</div>`; return; }
    if (!vivo()) return;
    async function traer() {
      const q = st.periodo === 'ltm' ? 'periodo=ltm' : `periodo=ej${st.ej ? '&ej=' + st.ej : ''}`;
      const d = await cache('mz-dat-' + q, () => api('/api/mercado/zonas?' + q));
      if (!st.ej) st.ej = d.ej || d.ejercicios.filter(e => e < Math.max(...d.ejercicios)).slice(-1)[0];
      return d;
    }
    const fmt = (k, v) => { const u = VARS[k].u; return v == null || !isFinite(v) ? '–' : u === 'p' ? F.p(v) : u === 'n' ? F.n(v) : 'USD ' + F.usd(v); };
    const sg = v => v == null || !isFinite(v) ? '' : v >= 0 ? 'mz-pos' : 'mz-neg';

    /* ---------- geometría (una vez): provincias + departamentos */
    const PROV = GP.features.map(f => ({ id: f.properties.clave, n: f.properties.nombre, d: polysDe(f.geometry).map(p => p.map(anillo).join('')).join(''), b: caja(polysDe(f.geometry)) }));
    const DEP = (GD.features || []).map(f => ({ id: f.properties.id, n: f.properties.nombre, p: f.properties.provincia, d: polysDe(f.geometry).map(p => p.map(anillo).join('')).join(''), b: caja(polysDe(f.geometry)) }));
    const bb = xs => xs.reduce((a, x) => ({ x0: Math.min(a.x0, x.b.x0), y0: Math.min(a.y0, x.b.y0), x1: Math.max(a.x1, x.b.x1), y1: Math.max(a.y1, x.b.y1) }), { x0: 1e9, y0: 1e9, x1: -1e9, y1: -1e9 });
    const PAIS = bb(PROV), REGION = bb(DEP.length ? DEP : PROV);

    app.innerHTML = `<div class="sobre" id="mz-sobre"></div><h1 class="tit" id="mz-tit"></h1><p class="bajada" id="mz-baj"></p>
      <div class="kpis k4" id="mz-kpis"></div>
      <div class="mz-ctrl">
        <span class="l">Variable</span><div class="mz-chips" id="mz-var">${Object.entries(VARS).map(([k, v]) => `<button class="mz-chip" data-v="${k}">${v.t}</button>`).join('')}</div>
        <span class="l">Nivel</span><div class="mz-chips" id="mz-niv">${NIVELES.map(([k, t]) => `<button class="mz-chip" data-v="${k}">${t}</button>`).join('')}</div>
        <span class="l">Período</span><div class="mz-chips" id="mz-per"></div>
      </div>
      <div class="mz-cuerpo">
        <div class="graf"><h3 id="mz-h3"></h3><p class="sub" id="mz-sub"></p>
          <div class="mz-lienzo" id="mz-lienzo">
            <svg id="mz-svg" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Mapa por zonas">
              <g id="mz-gp"></g><g id="mz-gd"></g><g id="mz-gpl"></g><g id="mz-grot"></g></svg>
            <div class="mz-zoom"><button id="mz-mas" title="Acercar">+</button><button id="mz-menos" title="Alejar">−</button>
              <button class="txt" id="mz-reg" title="Encuadrar la región">Región</button><button class="txt" id="mz-pais" title="Ver todo el país">País</button></div>
            <div class="mz-ayuda">Arrastrá para mover · Ctrl + rueda o doble clic para acercar · tocá una zona para abrir su ficha</div>
            <div class="mz-cargando" id="mz-carg">Recalculando…</div></div>
          <div class="mz-ley" id="mz-ley"></div></div>
        <aside class="mz-panel" id="mz-panel"></aside>
      </div>
      <div class="regla-roja"></div><h2 class="tit2" id="mz-t2"></h2><p class="lead" id="mz-lead"></p>
      <div class="tabla-env" id="mz-tabla"></div>
      <p class="mz-nota" id="mz-nota"></p>`;

    const svg = $('#mz-svg', app), gP = $('#mz-gp', app), gD = $('#mz-gd', app), gPL = $('#mz-gpl', app), gR = $('#mz-grot', app);
    gP.innerHTML = PROV.map(p => `<path class="f" data-n="provincias" data-id="${esc(p.id)}" d="${p.d}" style="fill:#F7F7F5"></path>`).join('');
    gD.innerHTML = DEP.map(p => `<path class="f dep-l" data-n="deptos" data-id="${esc(p.id)}" d="${p.d}" style="fill:#FFFFFF"></path>`).join('');
    gPL.innerHTML = PROV.map(p => `<path class="prov-l" d="${p.d}"></path>`).join('');
    $$('path', svg).forEach(p => p.setAttribute('vector-effect', 'non-scaling-stroke'));

    /* ---------- encuadre, zoom y arrastre (viewBox animado) */
    const lienzo = $('#mz-lienzo', app);
    let vb = null;
    const aplicarVB = () => { svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`); rotulos(); };
    const ajustar = (b, pad = .06) => { const W = lienzo.clientWidth || 900, H = lienzo.clientHeight || 680, w = (b.x1 - b.x0) * (1 + 2 * pad), h = (b.y1 - b.y0) * (1 + 2 * pad);
      const k = Math.max(w / W, h / H); return { x: (b.x0 + b.x1) / 2 - W * k / 2, y: (b.y0 + b.y1) / 2 - H * k / 2, w: W * k, h: H * k }; };
    function animar(dest, ms = 550) {
      if (!vb) { vb = dest; return aplicarVB(); }
      const o = { ...vb }, t0 = performance.now(), ease = t => 1 - Math.pow(1 - t, 3);
      const paso = t => { const k = Math.min(1, (t - t0) / ms), e = ease(k); vb = { x: o.x + (dest.x - o.x) * e, y: o.y + (dest.y - o.y) * e, w: o.w + (dest.w - o.w) * e, h: o.h + (dest.h - o.h) * e }; aplicarVB(); if (k < 1) requestAnimationFrame(paso); };
      requestAnimationFrame(paso);
    }
    const zoom = (f, cx, cy) => { const nx = cx == null ? vb.x + vb.w / 2 : cx, ny = cy == null ? vb.y + vb.h / 2 : cy;
      const w = Math.max(60, Math.min(PAIS.x1 - PAIS.x0 + 2000, vb.w * f)), h = vb.h * w / vb.w; animar({ x: nx - (nx - vb.x) * w / vb.w, y: ny - (ny - vb.y) * h / vb.h, w, h }, 280); };
    const pt = ev => { const r = svg.getBoundingClientRect(); return { x: vb.x + (ev.clientX - r.left) / r.width * vb.w, y: vb.y + (ev.clientY - r.top) / r.height * vb.h }; };
    $('#mz-mas', app).onclick = () => zoom(.6); $('#mz-menos', app).onclick = () => zoom(1 / .6);
    $('#mz-reg', app).onclick = () => { st.enc = 'region'; guardar('estado', st); animar(ajustar(REGION)); };
    $('#mz-pais', app).onclick = () => { st.enc = 'pais'; guardar('estado', st); animar(ajustar(PAIS, .03)); };
    lienzo.addEventListener('wheel', ev => { if (!(ev.ctrlKey || ev.metaKey)) return; ev.preventDefault(); const p = pt(ev); zoom(ev.deltaY > 0 ? 1.25 : .8, p.x, p.y); }, { passive: false });
    lienzo.addEventListener('dblclick', ev => { const p = pt(ev); zoom(.55, p.x, p.y); });
    let arr = null, movio = false;
    lienzo.addEventListener('pointerdown', ev => { if (ev.target.closest('.mz-zoom')) return; arr = { x: ev.clientX, y: ev.clientY, vb: { ...vb } }; movio = false; });
    window.addEventListener('pointermove', ev => { if (!arr) return; const dx = ev.clientX - arr.x, dy = ev.clientY - arr.y; if (Math.abs(dx) + Math.abs(dy) > 4) { movio = true; lienzo.classList.add('arr'); ocultar(); }
      if (movio) { const r = svg.getBoundingClientRect(), k = vb.w / r.width; vb = { ...arr.vb, x: arr.vb.x - dx * k, y: arr.vb.y - dy * k }; aplicarVB(); } });
    window.addEventListener('pointerup', () => { arr = null; lienzo.classList.remove('arr'); });
    new ResizeObserver(() => { if (vb) { const d = ajustar({ x0: vb.x, y0: vb.y, x1: vb.x + vb.w, y1: vb.y + vb.h }, 0); vb = d; aplicarVB(); } }).observe(lienzo);

    /* ---------- tooltip */
    const tip = document.body.appendChild(Object.assign(document.createElement('div'), { className: 'mz-tip' }));
    const mover = ev => { const x = ev.clientX, y = ev.clientY; tip.style.left = Math.min(x + 16, innerWidth - tip.offsetWidth - 8) + 'px'; tip.style.top = (y + 18 + tip.offsetHeight > innerHeight ? y - tip.offsetHeight - 12 : y + 18) + 'px'; };
    const ocultar = () => { tip.style.display = 'none'; $$('.hov', app).forEach(x => x.classList.remove('hov')); };
    const obs = new MutationObserver(() => { if (!document.body.contains(app) || !$('#mz-svg', app)) { tip.remove(); obs.disconnect(); } });
    obs.observe(app, { childList: true });

    /* ---------- entidades del nivel elegido */
    let ENT = [], porId = {}, ESC = null, sel = null;
    const geoZona = k => (DAT.zonas[k] && DAT.zonas[k].deptos) || [];
    function entidades() {
      const n = st.nivel, out = [];
      if (n === 'zonas') Object.entries(DAT.zonas).forEach(([k, z]) => out.push({ k, n: k, sub: z.tipo === 'plaza' ? 'plaza' : 'negocio', z, geo: geoZona(k).length > 0 }));
      if (n === 'deptos') Object.entries(DAT.deptos).forEach(([k, z]) => out.push({ k, n: z.nombre || k, sub: z.provincia, z, geo: DEP.some(d => d.id === k) }));
      if (n === 'provincias') Object.entries(DAT.provincias).forEach(([k, z]) => out.push({ k, n: z.nombre || k, sub: `${F.n(z.deptos)} departamentos con clientes`, z, geo: PROV.some(p => p.id === k) }));
      out.forEach(e => { e.v = e.z[st.var]; });
      return out;
    }
    const total = () => ENT.reduce((a, e) => a + (e.z[st.var] || 0), 0);

    function pintar() {
      ENT = entidades(); porId = Object.fromEntries(ENT.map(e => [e.k, e]));
      const def = VARS[st.var];
      const vals = ENT.filter(e => e.geo && e.v != null && isFinite(e.v)).map(e => e.v);
      const centro = def.div0 === 'wacc' ? DAT.wacc : 0;
      ESC = vals.length ? escala(vals, !!def.div || def.div0 === 'wacc' || Math.min(...vals) < 0, centro) : null;
      const col = v => v == null || !isFinite(v) || !ESC ? SIN : ESC.f(v);
      const n = st.nivel;
      // provincias: color en su nivel; en los otros, fondo neutro
      $$('path.f[data-n="provincias"]', gP).forEach(p => { const e = n === 'provincias' ? porId[p.dataset.id] : null;
        p.style.fill = n === 'provincias' ? col(e && e.v) : '#F7F7F5'; p.style.pointerEvents = n === 'provincias' ? '' : 'none'; p.classList.toggle('sel', n === 'provincias' && sel === p.dataset.id); });
      // departamentos: en «zonas» toman el color de su zona; en «deptos», el propio; en «provincias» se esconden
      const zonaDe = {}; Object.entries(DAT.zonas).forEach(([k, z]) => (z.deptos || []).forEach(d => { zonaDe[d] = k; }));
      $$('path.f[data-n="deptos"]', gD).forEach(p => {
        const id = p.dataset.id;
        if (n === 'provincias') { p.style.opacity = 0; p.style.pointerEvents = 'none'; return; }
        p.style.opacity = 1; p.style.pointerEvents = '';
        if (n === 'zonas') { const k = zonaDe[id], e = k && porId[k]; p.style.fill = e ? col(e.v) : '#FFFFFF'; p.dataset.z = k || ''; p.classList.toggle('sel', !!k && sel === k); p.style.pointerEvents = k ? '' : 'none'; }
        else { const e = porId[id]; p.style.fill = e ? col(e.v) : '#FFFFFF'; p.dataset.z = ''; p.classList.toggle('sel', sel === id); p.style.pointerEvents = e ? '' : 'none'; }
      });
      leyenda(); encabezado(); ranking(); tabla(); rotulos();
      if (sel && porId[sel]) ficha(sel); else { sel = null; panelRanking(); }
    }

    /* ---------- rótulos (escala con el zoom) */
    function rotulos() {
      if (!vb || !ENT.length) return;
      const k = vb.w / (lienzo.clientWidth || 900), fs = 12 * k, fs2 = 10.5 * k, n = st.nivel;
      let h = '';
      if (n === 'zonas') Object.entries(DAT.zonas).forEach(([z, d]) => { if (d.lat == null || !geoZona(z).length) return; const x = X(d.lon), y = Y(d.lat), e = porId[z];
        h += `<circle cx="${x}" cy="${y}" r="${3.2 * k}" fill="#0D0D0D" stroke="#fff" stroke-width="${1.2 * k}"></circle><text class="rot" x="${x + 6 * k}" y="${y - 3 * k}" font-size="${fs}" style="stroke-width:${3.5 * k}">${esc(z)}</text>`
          + `<text class="rot2" x="${x + 6 * k}" y="${y + fs2 + 1 * k}" font-size="${fs2}" style="stroke-width:${3 * k}">${esc(fmt(st.var, e && e.v))}</text>`; });
      if (n === 'provincias') PROV.forEach(p => { const e = porId[p.id]; if (!e || e.v == null) return; const w = (p.b.x1 - p.b.x0) / k; if (w < 40) return;
        h += `<text class="rot" text-anchor="middle" x="${p.b.cx}" y="${p.b.cy}" font-size="${fs}" style="stroke-width:${3.5 * k}">${esc(p.n.replace(/, Antártida.*$/, '').replace('Ciudad Autónoma de Buenos Aires', 'CABA'))}</text>`
          + `<text class="rot2" text-anchor="middle" x="${p.b.cx}" y="${p.b.cy + fs2 + 2 * k}" font-size="${fs2}" style="stroke-width:${3 * k}">${esc(fmt(st.var, e.v))}</text>`; });
      if (n === 'deptos') DEP.forEach(p => { const e = porId[p.id]; if (!e) return; const w = (p.b.x1 - p.b.x0) / k; if (w < 70) return;
        h += `<text class="rot2" text-anchor="middle" x="${p.b.cx}" y="${p.b.cy}" font-size="${fs2}" style="stroke-width:${3 * k}">${esc(p.n)}</text>`; });
      gR.innerHTML = h;
    }

    /* ---------- leyenda, encabezado, KPIs */
    function leyenda() {
      const def = VARS[st.var], el = $('#mz-ley', app);
      if (!ESC) { el.innerHTML = '<span>Sin datos para esta variable en este nivel.</span>'; return; }
      const f = v => { const u = def.u; return u === 'p' ? F.p(v) : u === 'n' ? F.n(v) : F.usd(v); };
      el.innerHTML = `<span><b>${esc(def.t)}</b> por ${NOM_NIVEL[st.nivel]} · ${esc(DAT.etiqueta)}</span><span class="esc">${ESC.tramos.map(t => `<span title="${esc(f(t.a) + ' a ' + f(t.b))}"><i style="background:${t.col}"></i>${esc(f(t.b))}</span>`).join('')}</span>`
        + (ESC.div ? `<span><i style="display:inline-block;width:12px;height:12px;background:${RO[3]};vertical-align:-2px"></i> ${st.var === 'roic' ? 'debajo del WACC' : 'destruye / negativo'} · <i style="display:inline-block;width:12px;height:12px;background:${AZ[5]};vertical-align:-2px"></i> ${st.var === 'roic' ? 'arriba del WACC' : 'crea / positivo'}</span>` : '')
        + `<span><i style="display:inline-block;width:12px;height:12px;background:#fff;border:1px solid #ccc;vertical-align:-2px"></i> sin clientes</span><span><i style="display:inline-block;width:12px;height:12px;border:2px solid ${SEL};vertical-align:-3px"></i> seleccionada</span>`;
    }
    function encabezado() {
      const def = VARS[st.var], n = st.nivel, xs = ENT.filter(e => e.v != null && isFinite(e.v)).sort((a, b) => b.v - a.v), T = total();
      $('#mz-sobre', app).textContent = `Mapa por zonas · ${def.t} · ${DAT.etiqueta}`;
      let tit = '', baj = '';
      if (xs.length) {
        const a = xs[0], z = xs[xs.length - 1];
        if (st.var === 'eva') {
          const pos = xs.filter(e => e.v > 0), neg = xs.filter(e => e.v < 0);
          tit = neg.length && pos.length ? `${a.n} es la ${NOM_NIVEL[n]} que más valor crea; ${z.n}, la que más destruye` : pos.length ? `Todas las ${n === 'zonas' ? 'zonas' : NOM_NIVEL[n] + 's'} crean valor; ${a.n} encabeza` : `${z.n} es la ${NOM_NIVEL[n]} que más valor destruye`;
          baj = `${pos.length} crean USD ${F.usd(pos.reduce((s, e) => s + e.v, 0))} y ${neg.length} destruyen USD ${F.usd(-neg.reduce((s, e) => s + e.v, 0))}; el neto es USD ${F.usd(T)} en ${DAT.etiqueta}, con un WACC de ${F.p(DAT.wacc)}.`
            + (n === 'zonas' ? ' Es el EVA real de cada plaza (fuente única): la diferencia con la empresa son las rentas de la macro sin asignar.' : ' Departamentos y provincias suman el EVA aproximado de sus clientes, que cierra con el de cada plaza.');
        } else if (def.ratio) {
          tit = `${a.n} tiene ${st.var === 'roic' ? 'el ROIC' : st.var === 'mb_pct' ? 'el margen' : 'la venta por cliente'} más alto: ${fmt(st.var, a.v)}`;
          baj = `${z.n} tiene el más bajo (${fmt(st.var, z.v)}). ${st.var === 'roic' ? `El WACC es ${F.p(DAT.wacc)}: ${xs.filter(e => e.v > DAT.wacc).length} de ${xs.length} zonas lo superan.` : ''}`;
        } else {
          const sh = T ? a.v / T : null, top3 = xs.slice(0, 3), sh3 = T ? top3.reduce((s, e) => s + e.v, 0) / T : null;
          tit = `${a.n} concentra el ${F.p(sh).replace(',0 ', ' ')} ${st.var === 'clientes' ? 'de los clientes' : 'de la ' + def.t.toLowerCase()}`;
          baj = `${top3.map(e => e.n).join(', ')} suman el ${F.p(sh3)} de ${fmt(st.var, T)} en ${DAT.etiqueta}. ${xs.length} ${n === 'zonas' ? 'zonas' : NOM_NIVEL[n] + 's'} con datos.`;
        }
      }
      $('#mz-tit', app).textContent = tit; $('#mz-baj', app).textContent = baj;
      $('#mz-h3', app).textContent = `${def.t} por ${NOM_NIVEL[n]}: más oscuro, más ${def.div ? 'valor (azul) o más destrucción (rojo)' : 'magnitud'}`;
      $('#mz-sub', app).textContent = `${DAT.etiqueta} (${F.mes(DAT.meses[0])} a ${F.mes(DAT.meses[1])}) · ${def.op(n)}`;
      const t = DAT.total, kpi = (l, v, s) => `<div class="kpi"><div class="kl">${l}</div><div class="kv">${v}</div><div class="ks">${s || ''}</div></div>`;
      const evaZ = Object.values(DAT.zonas).reduce((s, z) => s + (z.eva || 0), 0), vZ = Object.values(DAT.zonas).reduce((s, z) => s + (z.venta || 0), 0);
      $('#mz-kpis', app).innerHTML = kpi('Venta de las zonas', 'USD ' + F.usd(vZ), `${Object.keys(DAT.zonas).length} zonas y negocios`)
        + kpi('EVA de las zonas', `<span class="${sg(evaZ)}">USD ${F.usd(evaZ)}</span>`, `WACC ${F.p(DAT.wacc)}`)
        + kpi('Clientes facturados', F.n(t.clientes), `${F.n(Object.keys(DAT.deptos).length)} departamentos · ${F.n(Object.keys(DAT.provincias).length)} provincias`)
        + kpi('Venta ubicada en el mapa', F.p(t.venta ? 1 - t.sin_ubicar.venta / t.venta : null), `sin ubicar: ${F.n(t.sin_ubicar.clientes)} clientes · USD ${F.usd(t.sin_ubicar.venta)}`);
      $('#mz-t2', app).textContent = `Todas las ${n === 'zonas' ? 'zonas comerciales' : NOM_NIVEL[n] + 's'}, de mayor a menor ${def.t.toLowerCase()}`;
      $('#mz-lead', app).textContent = n === 'zonas' ? 'Zona = plaza. Venta, margen, capital, ROIC y EVA son los de Rentabilidad por plaza; los negocios sin territorio (granos, combustibles, especiales) no se pintan pero están en la suma.'
        : `Venta y margen de las facturas de cada cliente, ubicado por la localidad de su código postal; la zona de un departamento es la plaza que más le vende. `
          + `No incluye Granos (USD ${F.usd((DAT.zonas.Granos || {}).venta)} en ${DAT.etiqueta}), que se liquida y no se factura por cliente, ni a los clientes sin código postal ubicado (USD ${F.usd(DAT.total.sin_ubicar.venta)}).`;
      $('#mz-nota', app).textContent = `Fuente: Clarion (facturas y código postal de los clientes), Rentabilidad por plaza (${DAT.metodo}). Geometría: IGN (provincias y departamentos). Período ${F.mes(DAT.meses[0])} a ${F.mes(DAT.meses[1])}.`;
    }

    /* ---------- ranking (panel por defecto) */
    function rankHTML() {
      const xs = ENT.filter(e => e.v != null && isFinite(e.v)).sort((a, b) => b.v - a.v), m = Math.max(...xs.map(e => Math.abs(e.v)), 1e-9), def = VARS[st.var];
      const neg = xs.some(e => e.v < 0);
      return `<ol class="mz-rank">${xs.map((e, i) => { const w = Math.abs(e.v) / m * (neg ? 50 : 100), c = ESC && e.geo ? ESC.f(e.v) : (e.v < 0 ? RO[2] : AZ[3]);
        const pos = neg ? (e.v >= 0 ? `left:50%;width:${w}%` : `left:${50 - w}%;width:${w}%`) : `left:0;width:${w}%`;
        return `<li data-k="${esc(e.k)}"><span class="i">${i + 1}</span><span class="nm">${esc(e.n)}${e.geo ? '' : '<small>sin territorio</small>'}<div class="br"><i style="${pos};background:${c}"></i></div></span><span class="vl ${def.div ? sg(e.v) : ''}">${esc(fmt(st.var, e.v))}</span></li>`; }).join('')}</ol>`;
    }
    function ranking() { }
    function panelRanking() {
      const def = VARS[st.var], el = $('#mz-panel', app);
      el.innerHTML = `<div class="sobre" style="margin-bottom:2px">Ranking · ${esc(DAT.etiqueta)}</div><h3>${esc(def.t)} por ${NOM_NIVEL[st.nivel]}</h3><p class="s">${esc(def.op(st.nivel))}. Tocá una fila o el mapa para abrir la ficha.</p>${rankHTML()}`;
      enlazarRank(el);
    }
    function enlazarRank(el) {
      $$('.mz-rank li', el).forEach(li => { li.onclick = () => seleccionar(li.dataset.k, true); li.onmouseenter = () => resaltar(li.dataset.k, true); li.onmouseleave = () => resaltar(li.dataset.k, false); });
    }
    function caminos(k) { return st.nivel === 'zonas' ? $$(`path.f[data-n="deptos"][data-z="${CSS.escape(k)}"]`, gD) : $$(`path.f[data-n="${st.nivel}"][data-id="${CSS.escape(k)}"]`, svg); }
    function resaltar(k, on) { caminos(k).forEach(p => p.classList.toggle('hov', on)); }

    /* ---------- tabla */
    function tabla() {
      const xs = ENT.slice().sort((a, b) => (b.v == null ? -1e18 : b.v) - (a.v == null ? -1e18 : a.v)), z = st.nivel === 'zonas';
      const tot = k => ENT.reduce((a, e) => a + (e.z[k] || 0), 0);
      $('#mz-tabla', app).innerHTML = `<table class="t"><thead><tr><th>${esc(NIVELES.find(x => x[0] === st.nivel)[1].replace(/s$/, '').replace('Zonas comerciale', 'Zona comercial'))}</th><th>Venta</th><th>Margen bruto</th><th>Margen %</th>${z ? '<th>ROIC</th>' : ''}<th>EVA</th><th>Clientes</th><th>Venta por cliente</th></tr></thead><tbody>
        ${xs.map(e => `<tr class="clic" data-k="${esc(e.k)}"><td class="izq">${esc(e.n)}${e.sub && !z ? ` <span class="chico">${esc(e.sub)}</span>` : ''}${e.geo ? '' : ' <span class="chico">sin territorio</span>'}</td><td>${F.usd(e.z.venta)}</td><td>${F.usd(e.z.mb)}</td><td>${F.p(e.z.mb_pct)}</td>${z ? `<td>${F.p(e.z.roic)}</td>` : ''}<td class="${sg(e.z.eva)}">${F.usd(e.z.eva)}</td><td>${F.n(e.z.clientes)}</td><td>${F.usd(e.z.venta_cliente)}</td></tr>`).join('')}
        <tr class="tot"><td>Total</td><td>${F.usd(tot('venta'))}</td><td>${F.usd(tot('mb'))}</td><td>${F.p(tot('venta') ? tot('mb') / tot('venta') : null)}</td>${z ? '<td></td>' : ''}<td class="${sg(tot('eva'))}">${F.usd(tot('eva'))}</td><td>${z ? '' : F.n(tot('clientes'))}</td><td></td></tr></tbody></table>`;
      $$('#mz-tabla tr.clic', app).forEach(r => r.onclick = () => { seleccionar(r.dataset.k, true); $('#mz-panel', app).scrollIntoView({ behavior: 'smooth', block: 'start' }); });
    }

    /* ---------- ficha de la zona (clic) */
    function sparkline(m) {
      if (!m || !m.length) return '';
      const W = 340, H = 64, mx = Math.max(...m.map(x => x[1]), 1), bw = W / m.length;
      return `<svg width="100%" viewBox="0 0 ${W} ${H + 14}" aria-hidden="true">${m.map(([ym, v], i) => { const h = Math.max(0, v) / mx * H; return `<rect x="${i * bw + 1}" y="${H - h}" width="${bw - 2}" height="${h}" fill="${AZ[4]}"><title>${F.mes(ym)}: USD ${F.usd(v)}</title></rect>`; }).join('')}
        <text x="0" y="${H + 12}" font-size="10" fill="#666">${F.mes(m[0][0])}</text><text x="${W}" y="${H + 12}" font-size="10" fill="#666" text-anchor="end">${F.mes(m[m.length - 1][0])}</text></svg>`;
    }
    function ficha(k) {
      const e = porId[k]; if (!e) return; const z = e.z, n = st.nivel, el = $('#mz-panel', app), T = total();
      const xs = ENT.filter(x => x.v != null && isFinite(x.v)).sort((a, b) => b.v - a.v), rk = xs.findIndex(x => x.k === k) + 1;
      const cap = Math.max(z.roic || 0, DAT.wacc, .0001) * 1.15, barra = (v, c) => `<rect x="0" y="0" height="9" width="${Math.max(0, (v || 0) / cap * 100)}%" fill="${c}"></rect>`;
      const opEva = n === 'zonas' && z.nopat != null ? `NOPAT ${F.usd(z.nopat)} − WACC ${F.p(DAT.wacc)} × capital ${F.usd(z.capital)} × ${F.n(DAT.n_meses)}/12` : VARS.eva.op(n);
      el.innerHTML = `<button class="mz-volver" id="mz-volver">← Ranking de ${NOM_NIVEL[n]}s</button>
        <div class="sobre" style="margin-bottom:2px">${n === 'zonas' ? (z.tipo === 'plaza' ? 'Zona comercial' : 'Negocio') : n === 'deptos' ? 'Departamento' : 'Provincia'} · ${esc(DAT.etiqueta)}</div>
        <h3>${esc(e.n)}</h3><p class="s">${esc(n === 'deptos' ? `${z.provincia || ''} · zona ${z.zona || '–'}` : e.sub || '')} · ${rk ? `${rk}.º de ${xs.length} en ${VARS[st.var].t.toLowerCase()}` : ''}${!e.geo ? ' · sin territorio en el mapa' : ''}</p>
        <dl class="mz-dl">
          <div><dt>Venta<small>${F.p(T && st.var === 'venta' ? z.venta / T : null) !== '–' ? F.p(z.venta / ENT.reduce((a, x) => a + (x.z.venta || 0), 0)) + ' del total del nivel' : ''}</small></dt><dd class="g">USD ${F.usd(z.venta)}</dd></div>
          <div><dt>Margen bruto<small>${F.p(z.mb_pct)} de la venta</small></dt><dd>USD ${F.usd(z.mb)}</dd></div>
          ${n === 'zonas' && z.ebit != null ? `<div><dt>EBIT<small>margen + bonificaciones − gastos propios − estructura central repartida</small></dt><dd>USD ${F.usd(z.ebit)}</dd></div>
          <div><dt>Capital invertido<small>deudores propios + stock + bienes de uso y caja por venta</small></dt><dd>USD ${F.usd(z.capital)}</dd></div>
          <div><dt>ROIC contra WACC<small>NOPAT ÷ capital, anualizado</small><svg width="100%" height="24" aria-hidden="true"><g>${barra(z.roic, z.roic >= DAT.wacc ? AZ[5] : RO[3])}</g><g transform="translate(0,13)">${barra(DAT.wacc, '#9DA5AB')}</g></svg></dt><dd>${F.p(z.roic)}<br><span style="color:var(--gris);font-weight:400">${F.p(DAT.wacc)}</span></dd></div>` : ''}
          <div><dt>EVA<small>${esc(opEva)}</small></dt><dd class="g ${sg(z.eva)}">USD ${F.usd(z.eva)}</dd></div>
          <div><dt>Clientes<small>${F.n(z.crean)} crean valor · ${F.n(z.destruyen)} lo destruyen</small></dt><dd>${F.n(z.clientes)}</dd></div>
          <div><dt>Venta por cliente</dt><dd>USD ${F.usd(z.venta_cliente)}</dd></div>
        </dl>
        <h4>Venta mes a mes</h4>${sparkline(z.mensual)}
        ${n === 'zonas' && (z.deptos || []).length ? `<h4>Departamentos de la zona (${z.deptos.length})</h4><div class="mz-tags">${z.deptos.map(d => `<button data-d="${esc(d)}">${esc((DAT.deptos[d] || {}).nombre || d)} · ${F.usd((DAT.deptos[d] || {}).venta)}</button>`).join('')}</div>` : ''}
        ${n !== 'zonas' && (z.plazas || []).length ? `<h4>Plazas que le venden</h4><div class="mz-tags">${z.plazas.map(p => `<button data-z="${esc(p.n)}">${esc(p.n)} · ${F.usd(p.venta)} (${F.p(z.venta ? p.venta / z.venta : null)})</button>`).join('')}</div>` : ''}
        <h4>Clientes que más compran</h4>${(z.top_clientes || []).length ? `<div class="tabla-env"><table class="t"><thead><tr><th>Cliente</th><th>Venta</th><th>MB %</th><th>EVA ≈</th></tr></thead><tbody>${z.top_clientes.map(c => `<tr><td class="izq">${esc(String(c.n).slice(0, 30))}</td><td>${F.usd(c.venta)}</td><td>${F.p(c.venta ? c.mb / c.venta : null)}</td><td class="${sg(c.eva)}">${F.usd(c.eva)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="nota">Sin clientes ubicados en el período.</p>'}
        <h4>Vendedores</h4>${(z.vendedores || []).length ? `<div class="tabla-env"><table class="t"><thead><tr><th>Vendedor</th><th>Venta</th><th>MB %</th><th>Clientes</th></tr></thead><tbody>${z.vendedores.map(v => `<tr><td class="izq">${esc(String(v.n).slice(0, 26))}</td><td>${F.usd(v.venta)}</td><td>${F.p(v.venta ? v.mb / v.venta : null)}</td><td>${F.n(v.clientes)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="nota">Sin vendedores con facturas en el período.</p>'}
        ${n === 'zonas' ? `<div class="mz-acc"><button class="btn" id="mz-drill">Rubros y cuentas de la zona, hasta el comprobante</button></div>` : ''}`;
      $('#mz-volver', el).onclick = () => seleccionar(null);
      $$('[data-d]', el).forEach(b => b.onclick = () => { st.nivel = 'deptos'; guardar('estado', st); marcarChips(); sel = b.dataset.d; pintar(); centrar(sel); });
      $$('[data-z]', el).forEach(b => b.onclick = () => { if (!DAT.zonas[b.dataset.z]) return; st.nivel = 'zonas'; guardar('estado', st); marcarChips(); sel = b.dataset.z; pintar(); centrar(sel); });
      const dr = $('#mz-drill', el); if (dr) dr.onclick = () => D.abrir(e.n + ' · ' + DAT.etiqueta, nivelPlaza(e.n));
    }
    function centrar(k) {
      const ps = caminos(k); if (!ps.length) return;
      const b = ps.map(p => p.getBBox()).reduce((a, r) => ({ x0: Math.min(a.x0, r.x), y0: Math.min(a.y0, r.y), x1: Math.max(a.x1, r.x + r.width), y1: Math.max(a.y1, r.y + r.height) }), { x0: 1e9, y0: 1e9, x1: -1e9, y1: -1e9 });
      const d = ajustar(b, .9); if (d.w < vb.w) animar(d); else animar({ ...vb, x: (b.x0 + b.x1) / 2 - vb.w / 2, y: (b.y0 + b.y1) / 2 - vb.h / 2 });
    }
    function seleccionar(k, mover_) {
      sel = k;
      $$('path.f.sel', svg).forEach(p => p.classList.remove('sel'));
      if (!k) { panelRanking(); return; }
      caminos(k).forEach(p => p.classList.add('sel'));
      ficha(k); if (mover_) centrar(k);
    }

    /* ---------- hover y clic en el mapa */
    function entDePath(p) { const n = p.dataset.n; if (st.nivel === 'zonas' && n === 'deptos') return p.dataset.z || null; return n === st.nivel ? p.dataset.id : null; }
    svg.addEventListener('mousemove', ev => {
      const p = ev.target.closest('path.f'); if (!p || arr && movio) return ocultar();
      const k = entDePath(p), e = k && porId[k]; if (!e) return ocultar();
      $$('.hov', app).forEach(x => x.classList.remove('hov')); caminos(k).forEach(x => x.classList.add('hov'));
      const li = $(`.mz-rank li[data-k="${CSS.escape(k)}"]`, app); if (li) li.classList.add('hov');
      const xs = ENT.filter(x => x.v != null && isFinite(x.v)).sort((a, b) => b.v - a.v), rk = xs.findIndex(x => x.k === k) + 1, T = total(), def = VARS[st.var];
      const dep = st.nivel === 'zonas' ? DAT.deptos[p.dataset.id] : null;
      tip.innerHTML = `<div class="k">${st.nivel === 'zonas' ? 'Zona comercial' : st.nivel === 'deptos' ? 'Departamento · ' + esc(e.sub || '') : 'Provincia'}</div><b class="n">${esc(e.n)}</b>
        <div class="v ${def.div ? sg(e.v) : ''}">${esc(fmt(st.var, e.v))}</div><div class="rk">${def.t} · ${rk}.º de ${xs.length}${!def.ratio && !def.div && T > 0 ? ` · ${F.p(e.v / T)} del total` : ''}</div>
        <table><tr><td>Venta</td><td>USD ${F.usd(e.z.venta)}</td></tr><tr><td>Margen bruto</td><td>USD ${F.usd(e.z.mb)} · ${F.p(e.z.mb_pct)}</td></tr><tr><td>EVA</td><td class="${sg(e.z.eva)}">USD ${F.usd(e.z.eva)}</td></tr><tr><td>Clientes</td><td>${F.n(e.z.clientes)}</td></tr>${st.nivel === 'zonas' && e.z.roic != null ? `<tr><td>ROIC · WACC</td><td>${F.p(e.z.roic)} · ${F.p(DAT.wacc)}</td></tr>` : ''}
        ${dep ? `<tr><td colspan="2" style="padding-top:5px;color:var(--gris);font-weight:400;text-align:left">Departamento ${esc(dep.nombre)}: venta USD ${F.usd(dep.venta)}</td></tr>` : ''}</table>
        <div class="op">${esc(def.t)} = ${esc(def.op(st.nivel))}. Tocá para abrir la ficha.</div>`;
      tip.style.display = 'block'; mover(ev);
    });
    svg.addEventListener('mouseleave', ocultar);
    svg.addEventListener('click', ev => { if (movio) return; const p = ev.target.closest('path.f'); const k = p && entDePath(p); if (k && porId[k]) seleccionar(k, false); });

    /* ---------- controles */
    function marcarChips() {
      $$('#mz-var .mz-chip', app).forEach(b => { b.classList.toggle('on', b.dataset.v === st.var); b.disabled = VARS[b.dataset.v].solo && VARS[b.dataset.v].solo !== st.nivel; });
      $$('#mz-niv .mz-chip', app).forEach(b => b.classList.toggle('on', b.dataset.v === st.nivel));
      const ej = DAT.ejercicios.slice(-6);
      $('#mz-per', app).innerHTML = ej.map(e => `<button class="mz-chip ${st.periodo === 'ej' && +st.ej === e ? 'on' : ''}" data-ej="${e}">EJ${String(e).slice(2)}${e === Math.max(...DAT.ejercicios) ? ' en curso' : ''}</button>`).join('')
        + `<button class="mz-chip ${st.periodo === 'ltm' ? 'on' : ''}" data-ej="ltm">12 meses</button>`
        + `<select id="mz-otros" aria-label="Otro ejercicio" style="margin-left:6px"><option value="">Otros ejercicios…</option>${DAT.ejercicios.slice(0, -6).reverse().map(e => `<option value="${e}" ${st.periodo === 'ej' && +st.ej === e ? 'selected' : ''}>EJ${String(e).slice(2)}</option>`).join('')}</select>`;
      $$('#mz-per [data-ej]', app).forEach(b => b.onclick = () => cambiarPeriodo(b.dataset.ej));
      $('#mz-otros', app).onchange = ev => ev.target.value && cambiarPeriodo(ev.target.value);
    }
    async function cambiarPeriodo(v) {
      if (v === 'ltm') st.periodo = 'ltm'; else { st.periodo = 'ej'; st.ej = +v; }
      guardar('estado', st); $('#mz-carg', app).classList.add('on');
      try { DAT = await traer(); } catch (e) { $('#mz-carg', app).textContent = 'No se pudo leer: ' + (e.message || e); return; }
      if (!vivo()) return;
      $('#mz-carg', app).classList.remove('on'); marcarChips(); pintar();
    }
    $$('#mz-var .mz-chip', app).forEach(b => b.onclick = () => { if (b.disabled) return; st.var = b.dataset.v; guardar('estado', st); marcarChips(); pintar(); });
    $$('#mz-niv .mz-chip', app).forEach(b => b.onclick = () => {
      st.nivel = b.dataset.v; if (VARS[st.var].solo && VARS[st.var].solo !== st.nivel) st.var = 'eva';
      sel = null; guardar('estado', st); marcarChips(); pintar();
      if (st.nivel === 'provincias' && st.enc !== 'pais') animar(ajustar(PAIS, .03)); else if (st.nivel !== 'provincias' && st.enc !== 'pais') animar(ajustar(REGION));
    });

    /* ---------- drill de la zona: rubros → cuentas → operaciones → comprobante (explorador de la plataforma) */
    const GRUPOS = ['Ventas', 'Costo de ventas', 'Bonificaciones de proveedores', 'Recuperos y servicios', 'Otros ingresos operativos',
      'Sueldos y cargas', 'Gastos fijos', 'Gastos semifijos y no recurrentes', 'Gastos variables', 'Amortizaciones'];
    function nivelPlaza(e) {
      const [desde, hasta] = DAT.meses;
      return async c => {
        const rs = await Promise.all(GRUPOS.map(g => api(`/api/drill/nivel?${new URLSearchParams({ grupos: g, fuente: 'real', desde, hasta, entidad: e })}`).then(d => ({ g, d })).catch(() => null)));
        const xs = rs.filter(x => x && x.d && Math.abs(x.d.total || 0) >= 1), V = ((xs.find(x => x.g === 'Ventas') || {}).d || {}).total, res = xs.reduce((a, x) => a + x.d.total, 0);
        c.innerHTML = `<h3>${esc(e)}: de la venta al resultado del centro de costo</h3><p class="nota">${F.mes(desde)} a ${F.mes(hasta)} · lo real asentado en el centro de costo de la zona (sin la estructura central repartida). Tocá un rubro para ver sus cuentas.</p>
          <div class="tabla-env"><table class="t"><thead><tr><th>Rubro</th><th>USD</th><th>% de la venta</th></tr></thead><tbody>${xs.map((x, i) => `<tr class="clic" data-i="${i}"><td class="izq">${esc(x.g)}</td><td class="${sg(x.d.total)}">${F.usd(x.d.total)}</td><td>${F.p(V ? x.d.total / V : null)}</td></tr>`).join('')}
          <tr class="tot"><td>Resultado propio del centro de costo</td><td class="${sg(res)}">${F.usd(res)}</td><td>${F.p(V ? res / V : null)}</td></tr></tbody></table></div>`;
        $$('tr.clic', c).forEach(r => r.onclick = () => { const x = xs[+r.dataset.i]; D.sumar(x.g, nivelCuentas(e, x.g, x.d, desde, hasta)); });
      };
    }
    function nivelCuentas(e, g, d, desde, hasta) {
      return async c => {
        const it = (d.items || []).slice().sort((a, b) => Math.abs(b.v) - Math.abs(a.v));
        c.innerHTML = `<h3>${esc(g)} · ${esc(e)}</h3><p class="nota">Total USD ${F.usd(d.total)}. Tocá una cuenta para ver las operaciones.</p><div class="tabla-env"><table class="t"><thead><tr><th>Cuenta o rubro</th><th>USD</th></tr></thead><tbody>${it.map((x, i) => `<tr class="clic" data-i="${i}"><td class="izq">${esc(x.n)}</td><td class="${sg(x.v)}">${F.usd(x.v)}</td></tr>`).join('')}</tbody></table></div>`;
        $$('tr.clic', c).forEach(r => r.onclick = () => { const x = it[+r.dataset.i]; D.sumar(String(x.n).slice(0, 40), nivelOps(e, x.cuenta, x.rubro, x.n, desde, hasta)); });
      };
    }
    function nivelOps(e, cuenta, rubro, tit, desde, hasta) {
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

    /* ---------- arranque */
    marcarChips();
    vb = null; animar(st.enc === 'pais' || st.nivel === 'provincias' ? ajustar(PAIS, .03) : ajustar(REGION));
    pintar();
  }

  window.MAPA_ZONAS = { vista };
  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['mapa', 'Mapa por zonas', (app, ctx) => vista(app, ctx)]);
})();
