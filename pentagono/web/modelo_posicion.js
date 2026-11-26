/* Tablero de la Dirección · Modelo de posición financiera.
   El ROIC se abre en dos partes y cada una tiene su flujograma:
   · Lo que NO se repite (la macro): variables → seis miradas del dólar → escenarios con su probabilidad → reglas de calce del
     balance → decisión de cobertura → resultado a 90 días y ROIC no repetible. Palancas: escenario (la app dice su probabilidad),
     caja a dólares, cobertura con futuro y «Maximizar la posición» (resultado esperado − λ × pérdida del peor 5 %, λ = 3).
   · Lo que SÍ se repite (el negocio): causas del NOPAT y partes del capital → ROIC repetible → EVA, y la misma cuenta por unidad
     de negocio con qué le falta a cada una. Palancas: bonificaciones de proveedores y días de crédito de insumos.
   Abajo, la cascada del margen al EVA y el detalle de cada paso del pronóstico.
   Datos: /api/tesoreria/modelo-posicion (tesoreria/modelo_posicion.py). Registro: window.RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const VERDE = '#2B8A3E', NEG = '#9B2335', AZUL = '#1F4E79', AZUL2 = '#7FA7CF', GRIS = '#8C8C8C', LINEA = '#BDB8AE';
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const sg = v => v > 0 ? '+' : v < 0 ? '−' : '';
  const fx = {
    p: (v, d = 1) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' %',
    ps: (v, d = 1) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v * 100), d) + ' %',
    pp: (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v * 100), d) + ' pp',
    m: (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, d) + ' M',      // de USD a M
    ms: (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v) / 1e6, d) + ' M',
    M: (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v), d) + ' M',             // ya en M
    Ms: (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v), d) + ' M',
    tc: v => '$ ' + nf(v, 0) };
  const FNOM = { modelo: 'Modelo entrenado', paridad_tasas: 'Paridad de tasas', paridad_inflacion: 'Paridad de inflaciones', momento: 'Momento', futuro_A3: 'Dólar futuro A3', REM: 'REM (consultoras)' };
  const FEXP = { modelo: 'regresión con las 9 variables de la macro', paridad_tasas: 'lo que pagan los pesos contra los dólares', paridad_inflacion: 'inflación de acá contra la de EE. UU.',
    momento: 'la tendencia de los últimos meses', futuro_A3: 'lo que cobra el mercado por fijar el dólar', REM: 'lo que esperan las consultoras (BCRA)' };
  const CORTO = { 'Margen insumos a reposición': 'Margen de insumos', 'Margen granos': 'Margen de granos', 'Servicios y bonificaciones': 'Servicios y bonificaciones',
    'Estructura (TC real de EJ26)': 'Estructura', 'Financiación de proveedores': 'Financiación de proveedores', 'Tenencia de stock': 'Tenencia de stock',
    'Remedición en pesos': 'Remedición en pesos', 'Intereses en pesos': 'Intereses y colocaciones', 'Licuación de estructura': 'Licuación de estructura',
    'Provisión de rebates al cierre': 'Provisión de rebates' };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const tip = (t, filas, nota) => encodeURIComponent(`<b>${esc(t)}</b><table style="margin-top:4px;font-size:12px">${filas.filter(Boolean).map(([a, b]) => `<tr><td style="padding:1px 10px 1px 0;color:#555">${esc(a)}</td><td style="text-align:right;font-weight:600">${esc(b)}</td></tr>`).join('')}</table>${nota ? `<div style="margin-top:6px;color:#444;max-width:330px">${esc(nota)}</div>` : ''}`);
  const LAMBDA = 3;

  function estilos() {
    if ($('#mp-estilos')) return;
    const s = document.createElement('style'); s.id = 'mp-estilos';
    s.textContent = `
.mp-etq{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin:0 0 6px;display:flex;align-items:center;gap:8px}
.mp-etq i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.mp-sec{border-top:2px solid var(--tinta);margin-top:30px;padding-top:8px}
.mp-sec h2{font:400 27px/1.2 var(--serif);margin:2px 0 6px;max-width:1000px}
.mp-sec .baj{font:italic 15px/1.5 var(--serif);color:var(--tinta2);margin:0 0 12px;max-width:1000px}
.mp-cifras{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:16px 0 10px}
.mp-cifra{padding:12px 18px 12px 0}.mp-cifra+.mp-cifra{padding-left:18px;border-left:1px solid var(--grilla)}
.mp-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.mp-cifra .v{font:400 32px/1.15 var(--serif);color:${AZUL};margin:4px 0}.mp-cifra .v .esp{color:${VERDE}}
.mp-cifra .d{font-size:12.5px;color:var(--tinta2)}
@media(max-width:900px){.mp-cifras{grid-template-columns:1fr 1fr}.mp-cifra:nth-child(3){padding-left:0;border-left:0}}
.mp-ver{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;margin:14px 0 4px}
.mp-l{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--gris)}
.mp-seg{display:inline-flex;border:1px solid var(--tinta)}.mp-seg button{border:0;background:var(--papel);padding:6px 14px;font:600 12px var(--sans);cursor:pointer;color:var(--tinta)}
.mp-seg button+button{border-left:1px solid var(--tinta)}.mp-seg button.on{background:var(--tinta);color:#fff}
.mp-seg button[disabled]{cursor:default;color:var(--gris)}.mp-seg button[disabled].on{background:#5A5A5A;color:#fff}
.mp-btn{border:1px solid ${VERDE};background:var(--papel);color:${VERDE};padding:6px 14px;font:700 12px var(--sans);cursor:pointer}
.mp-btn:hover{background:${VERDE};color:#fff}
.mp-pal{display:grid;grid-template-columns:1.35fr 1fr 1fr auto;gap:18px 28px;align-items:end;border-top:1px solid var(--grilla);border-bottom:1px solid var(--grilla);padding:12px 0;margin:6px 0 14px}
.mp-pal.b{grid-template-columns:1fr 1fr auto}
@media(max-width:1000px){.mp-pal,.mp-pal.b{grid-template-columns:1fr}}
.mp-pal .q{font:600 13px var(--sans);margin-bottom:6px}
.mp-pal input[type=range]{width:100%;accent-color:${AZUL}}
.mp-pal .r{font-size:12.5px;color:var(--tinta2);line-height:1.45;margin-top:4px}.mp-pal .r b{color:var(--tinta)}
.mp-chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:6px}
.mp-chip{border:1px solid var(--grilla);background:var(--papel);padding:3px 9px;font:500 11.5px var(--sans);cursor:pointer;color:var(--tinta2)}
.mp-chip.on{border-color:var(--tinta);color:var(--tinta);font-weight:700}
.mp-scroll{overflow-x:auto;padding-bottom:4px}
.fl{position:relative;display:grid;gap:0 40px;padding:4px 0 6px;min-width:1180px}
.fl.a{grid-template-columns:1.2fr 1fr 1.1fr 1.15fr 1.05fr 1fr}
.fl.b{grid-template-columns:1.45fr .95fr 1fr 1.1fr}
.fl-col{display:flex;flex-direction:column;gap:8px;min-width:0;position:relative;z-index:1}
.fl-col.centro{justify-content:space-around}
.fl-h{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--tinta);border-top:1px solid var(--tinta);padding-top:7px;margin-bottom:2px;min-height:52px}
.fl-h .k{font:400 19px/1 var(--serif);color:var(--gris);margin-right:6px;letter-spacing:0}
.fl-h small{display:block;font:italic 400 12.5px/1.35 var(--serif);text-transform:none;letter-spacing:0;color:var(--gris);margin-top:3px}
.fl-sub{font:600 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris);margin-top:6px}
.fl-n{background:var(--papel);border-top:1px solid var(--grilla);padding:6px 0 7px;transition:opacity .15s;cursor:default}
.fl-n .t{font:600 12.5px/1.3 var(--sans);color:var(--tinta)}
.fl-n .v{font:400 25px/1.15 var(--serif);color:${AZUL};font-variant-numeric:tabular-nums;margin:2px 0}
.fl-n .v.neg{color:${NEG}}.fl-n .v.esp{color:${VERDE}}.fl-n .v.tin{color:var(--tinta)}
.fl-n .d{font-size:12px;line-height:1.45;color:var(--tinta2)}
.fl-n .x{font-size:11.5px;line-height:1.4;color:var(--gris);margin-top:2px}
.fl-n.clave{border-top:2px solid var(--tinta)}
.fl-r{display:grid;grid-template-columns:1fr auto 58px;gap:8px;align-items:center;font-size:12px;padding:2.5px 0;color:var(--tinta)}
.fl-r .n2{color:var(--gris);font-size:11px}.fl-r .val{font-variant-numeric:tabular-nums;text-align:right;font-weight:600}
.fl-r .val.neg{color:${NEG}}.fl-r .val.esp{color:${VERDE}}
.fl-bar{height:6px;background:#F0EEE9;position:relative}.fl-bar i{position:absolute;top:0;bottom:0}
.fl-bar.div:after{content:"";position:absolute;left:50%;top:-2px;bottom:-2px;border-left:1px solid #9A968E}
.fl-par{display:grid;grid-template-columns:46px 1fr 62px;gap:6px;align-items:center;font-size:11.5px;color:var(--gris);margin:3px 0}
.fl-par .val{text-align:right;color:var(--tinta);font-weight:600;font-variant-numeric:tabular-nums}
.fl-ok{font:700 12px var(--sans);margin-top:3px}.fl-ok.no{color:${NEG}}.fl-ok.si{color:var(--tinta)}.fl-ok.esp{color:${VERDE}}
.fl svg.fl-lin{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:0;overflow:visible}
.fl svg.fl-lin path{fill:none;transition:opacity .15s,stroke .15s}
.fl svg.fl-lin text{font:600 10.5px var(--sans);fill:${GRIS}}
.fl.foco .fl-n{opacity:.28}.fl.foco .fl-n.on{opacity:1}
.fl.foco svg.fl-lin path,.fl.foco svg.fl-lin text{opacity:.1}.fl.foco svg.fl-lin path.on{opacity:1;stroke:var(--tinta)}
.fl-hist{display:block;width:100%;height:58px;margin:4px 0 2px}
.mp-lee{display:grid;grid-template-columns:1fr 1fr;gap:0 34px;margin:14px 0 4px}
.mp-lee>div{border-top:1px solid var(--tinta);padding-top:8px;font:15px/1.6 var(--serif);color:var(--tinta)}
.mp-lee>div.esp{border-top-color:${VERDE}}
.mp-lee h4{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;margin:0 0 4px;color:var(--tinta2)}
.mp-lee>div.esp h4{color:${VERDE}}
@media(max-width:900px){.mp-lee{grid-template-columns:1fr}}
.mp-leer{border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);padding:10px 0;margin:12px 0;font:15px/1.6 var(--serif);max-width:1000px;color:var(--tinta)}
.mp-t{border-collapse:collapse;font-size:12.5px;width:100%;margin:8px 0}
.mp-t th{font:600 11px var(--sans);text-align:right;padding:7px 10px;border-bottom:1px solid var(--tinta);vertical-align:bottom}
.mp-t th:first-child,.mp-t td:first-child{text-align:left}
.mp-t td{padding:6px 10px;text-align:right;border-bottom:1px solid #ECE8DF;font-variant-numeric:tabular-nums;vertical-align:top}
.mp-t td.neg{color:${NEG}}.mp-t td.esp{color:${VERDE};font-weight:600}.mp-t td.txt{text-align:left;color:var(--tinta2);line-height:1.45}
.mp-t tr.tot td{font-weight:700;border-bottom:1px solid var(--tinta)}.mp-t tr.grupo td{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris);padding-top:12px}
.mp-t td .sub{display:block;font-size:11px;color:var(--gris);font-weight:400}
.mp-t .rb{display:inline-block;width:70px;height:6px;background:#F0EEE9;position:relative;vertical-align:middle;margin-left:6px}
.mp-t .rb i{position:absolute;top:0;bottom:0}.mp-t .rb b{position:absolute;top:-3px;bottom:-3px;border-left:1.5px solid var(--tinta)}
.mp-graf-t{font:700 13px var(--sans);margin:12px 0 2px}
.mp-graf{height:290px}.mp-graf.mp-alta{height:400px}
.mp-dos{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px}.mp-dos>div{min-width:0}@media(max-width:1000px){.mp-dos{grid-template-columns:minmax(0,1fr)}}
.mp-sec,.mp-pal>div{min-width:0}.mp-graf{max-width:100%}
.mp-det{margin:10px 0}.mp-det>summary{cursor:pointer;font:700 13.5px var(--sans);padding:8px 0;border-bottom:1px solid var(--grilla)}
.mp-tip{position:fixed;z-index:50;max-width:360px;background:var(--papel);border:1px solid var(--tinta);box-shadow:0 4px 18px rgba(0,0,0,.14);padding:10px 12px;font:12.5px/1.45 var(--sans);pointer-events:none;display:none}
.mp-tip b{font-family:var(--serif);font-size:14px}
`;
    document.head.appendChild(s);
  }

  // ======================================================================= motor financiero (la macro y la cobertura)
  function motorFin(D) {
    const hg = D.al_horizonte.histograma, tot = hg.n.reduce((a, b) => a + b, 0);
    const pts = [];                                                      // 10 puntos uniformes por tramo del histograma
    hg.n.forEach((n, i) => { const a = hg.bordes[i], b = hg.bordes[i + 1]; for (let j = 0; j < 10; j++) pts.push([a + (b - a) * (j + 0.5) / 10, n / tot / 10]); });
    const pMayor = x => pts.reduce((s, [d, p]) => s + (d >= x ? p : 0), 0);
    const cuantil = q => { let c = 0; for (const [d, p] of pts) { c += p; if (c >= q) return d; } return pts[pts.length - 1][0]; };
    const pr = D.reglas[2].propuesta, pos = D.posicion.pesos, cajaP = pr.caja_a_dolares, Prest = pos - cajaP;
    const fs = D.mercado.futuro_al_horizonte ? D.mercado.futuro_al_horizonte / D.mercado.spot : 1.05;
    const com1 = pr.comision || 0, gar1 = pr.garantia || 0, opt = (D.optimizacion.optimo || {}).esperado_usd || 0, k = 365 / D.dias;
    const dv = d => 1 - 1 / (1 + d);                                     // lo que pierde en dólares un peso cuando el dólar sube d
    function fin(a, h) {
      const hf = h * Prest;
      // resultado en USD a 90 días: pesos que quedan sin cubrir + dólar futuro + caja (en pesos o en dólares invertidos)
      const r = d => -(Prest - hf) * dv(d) + hf * (1 - fs) / (1 + d) - h * com1 - (1 - a) * cajaP * dv(d) + a * opt;
      const rr = pts.map(([d, p]) => [r(d), p]).sort((x, y) => x[0] - y[0]);
      let c = 0, s = 0; for (const [v, p] of rr) { const t = Math.min(p, 0.05 - c); if (t <= 0) break; s += v * t; c += t; }
      const E = pts.reduce((s2, [d, p]) => s2 + r(d) * p, 0), cola = s / 0.05;
      return { a, h, r, E, cola, obj: E + LAMBDA * Math.min(cola, 0), m: a * cajaP, hf, sinCubrir: Prest - hf + (1 - a) * cajaP,
        cubierto: a * cajaP + hf, comision: h * com1, garantia: h * gar1, remAnual: (E - a * opt) * k / 1e6, cajaAnual: a * opt * k / 1e6 };
    }
    function maximizar() {
      let best = null;
      for (let i = 0; i <= 20; i++) for (let j = 0; j <= 20; j++) { const f = fin(i / 20, j / 20); if (!best || f.obj > best.obj + 1e-9) best = f; }
      return best;
    }
    return { pMayor, cuantil, fin, maximizar, pos, cajaP, Prest, fs, k, pts };
  }

  // ======================================================================= motor del negocio (ROIC repetible por unidad)
  function motorNeg(D) {
    const N = D.negocio, t = D.roic.t, w = D.roic.wacc;
    const bon0 = N.bonificaciones / N.ventas_insumos;
    const ORDEN = ['ins', 'comb', 'gra', 'serv'].filter(k => N.unidades[k]);
    const causas = Object.keys(D.roic.hoy.causas_rep), partes = ['deudores', 'inventario', 'bienes_uso', 'caja_op'];
    function calc(bon, dd) {
      const dBon = (bon - bon0) * N.ventas_insumos, U = {};
      ORDEN.forEach(id => {
        const u = N.unidades[id], c = { ...u.causas_rep }, cap = { ...u.capital };
        if (id === 'ins') { c['Servicios y bonificaciones'] += dBon; cap.deudores = Math.max(0, cap.deudores - dd * u.ventas / 365); }
        const antes = causas.reduce((s, x) => s + (c[x] || 0), 0), K = partes.reduce((s, x) => s + (cap[x] || 0), 0), nop = antes * (1 - t);
        U[id] = { id, n: u.n, ventas: u.ventas, c, cap, antes, nopat: nop, K, roic: nop / K, eva: nop - w * K,
          dias: Object.fromEntries(partes.map(x => [x, (cap[x] || 0) / u.ventas * 365])) };
      });
      const T = { c: {}, cap: {}, ventas: 0, antes: 0, nopat: 0, K: 0 };
      causas.forEach(x => T.c[x] = ORDEN.reduce((s, id) => s + (U[id].c[x] || 0), 0));
      partes.forEach(x => T.cap[x] = ORDEN.reduce((s, id) => s + (U[id].cap[x] || 0), 0));
      ORDEN.forEach(id => { T.ventas += U[id].ventas; T.antes += U[id].antes; T.nopat += U[id].nopat; T.K += U[id].K; });
      T.roic = T.nopat / T.K; T.eva = T.nopat - w * T.K; T.margen = T.antes / T.ventas; T.rot = T.ventas / T.K;
      T.dias = Object.fromEntries(partes.map(x => [x, T.cap[x] / T.ventas * 365])); T.diasTot = T.K / T.ventas * 365;
      return { U, T, bon, dd, dBon };
    }
    return { calc, bon0, ORDEN, causas, partes, t, w, meta: N.meta_bonif, insDias: N.unidades.ins ? N.unidades.ins.dias.deudores : 0, CAPN: N.capital_nombres };
  }

  // ======================================================================= flujogramas: cajas en HTML + líneas medidas
  const col = (k, tit, sub, html, cls = '') => `<div class="fl-col ${cls}"><div class="fl-h"><span class="k">${k}</span>${tit}<small>${sub}</small></div>${html}</div>`;
  const nodo = (id, html, cls = '', t = '') => `<div class="fl-n ${cls}" data-id="${id}"${t ? ` data-tip="${t}"` : ''}>${html}</div>`;
  const barra = (v, max, c) => `<span class="fl-bar"><i style="left:0;width:${Math.min(100, Math.abs(v) / max * 100)}%;background:${c}"></i></span>`;
  const barraDiv = (v, max, c) => { const w = Math.min(50, Math.abs(v) / max * 50); return `<span class="fl-bar div"><i style="${v >= 0 ? 'left:50%' : `left:${50 - w}%`};width:${w}%;background:${c}"></i></span>`; };

  function conectar(cont, aristas) {
    let svg = cont.querySelector(':scope > svg.fl-lin');
    if (!svg) { svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('class', 'fl-lin'); cont.prepend(svg); }
    const R0 = cont.getBoundingClientRect(); if (!R0.width) return;
    const caja = id => { const e = cont.querySelector(`[data-id="${id}"]`); if (!e) return null; const r = e.getBoundingClientRect(); return { l: r.left - R0.left, r: r.right - R0.left, t: r.top - R0.top, b: r.bottom - R0.top }; };
    svg.setAttribute('viewBox', `0 0 ${R0.width} ${R0.height}`);
    svg.innerHTML = `<defs><marker id="fl-m-${cont.id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L9,5 L0,9" fill="none" stroke="${GRIS}" stroke-width="1.4"/></marker></defs>` +
      aristas.map(([de, a, o = {}]) => {
        const A = caja(de), B = caja(a); if (!A || !B) return '';
        const x1 = A.r + 3, y1 = o.y1 != null ? A.t + o.y1 : (A.t + A.b) / 2, x2 = B.l - 4, y2 = o.y2 != null ? B.t + o.y2 : (B.t + B.b) / 2, mx = (x1 + x2) / 2;
        return `<path class="${o.cl || ''}" data-de="${de}" data-a="${a}" d="M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}" stroke="${o.c || LINEA}" stroke-width="${o.w || 1}"${o.da ? ` stroke-dasharray="${o.da}"` : ''} marker-end="url(#fl-m-${cont.id})"/>` +
          (o.lab ? `<text x="${mx}" y="${Math.min(y1, y2) + Math.abs(y2 - y1) / 2 - 5}" text-anchor="middle">${esc(o.lab)}</text>` : '');
      }).join('');
  }
  function interaccion(cont) {
    const tp = $('#mp-tip');
    const limpiar = () => { cont.classList.remove('foco'); $$('.on', cont).forEach(x => x.classList.remove('on')); tp.style.display = 'none'; };
    cont.onmouseover = e => {
      const n = e.target.closest('[data-id]'); if (!n || !cont.contains(n)) { limpiar(); return; }
      const id = n.dataset.id; $$('.on', cont).forEach(x => x.classList.remove('on')); cont.classList.add('foco'); n.classList.add('on');
      $$('svg.fl-lin path[data-de]', cont).forEach(p => {
        if (p.dataset.de === id || p.dataset.a === id) { p.classList.add('on'); const o = cont.querySelector(`[data-id="${p.dataset.de === id ? p.dataset.a : p.dataset.de}"]`); if (o) o.classList.add('on'); }
      });
      const t = e.target.closest('[data-tip]');
      if (t && cont.contains(t)) { tp.innerHTML = decodeURIComponent(t.dataset.tip); tp.style.display = 'block'; } else tp.style.display = 'none';
    };
    cont.onmousemove = e => { tp.style.left = Math.min(e.clientX + 14, window.innerWidth - 380) + 'px'; tp.style.top = Math.min(e.clientY + 14, window.innerHeight - 160) + 'px'; };
    cont.onmouseleave = limpiar;
  }

  // ---------------------------------------------------------------- flujograma A: la macro y la cobertura
  function flujoA(D, MF, F, F0, dev, S) {
    const Dv = D.devaluacion, AH = D.al_horizonte, R1 = D.reglas[0], R2 = D.reglas[1], RP = D.reparto, pr = D.reglas[2].propuesta;
    const V = [...D.variables].sort((a, b) => Math.abs(b.aporte || 0) - Math.abs(a.aporte || 0)), maxA = Math.max(...V.map(v => Math.abs(v.aporte || 0)), 0.01);
    const vfmt = v => ['brecha', 'tasa_real', 'inflacion', 'emae_yoy', 'dev_pasada3'].includes(v.id) ? fx.p(v.valor, 1) : v.id === 'embi_k' ? nf(v.valor * 1000) + ' pb' : nf(v.valor, 2);
    const suma = V.reduce((s, v) => s + (v.aporte || 0), 0);
    const c1 = col('1', 'Qué empuja al dólar', 'Nueve variables de la macro, hoy, y cuánto suben o bajan la devaluación que ve el modelo',
      nodo('vars', V.map(v => `<div class="fl-r" data-tip="${tip(v.n, [['Hoy', vfmt(v)], ['Coeficiente', nf(v.coef, 3)], ['Aporte a 3 meses', 'coef × valor = ' + fx.pp(v.aporte, 1)]], (v.aporte || 0) > 0 ? 'Empuja a más devaluación.' : 'Empuja a menos devaluación.')}">
        <span>${esc(v.n)} <span class="n2">${vfmt(v)}</span></span><span class="val">${fx.pp(v.aporte, 1)}</span>${barraDiv(v.aporte || 0, maxA, (v.aporte || 0) > 0 ? AZUL : AZUL2)}</div>`).join('') +
        `<div class="x" style="margin-top:6px">Suman ${fx.pp(suma, 1)} a 3 meses. Azul oscuro: empuja a más devaluación; claro: a menos.</div>`));
    const FU = [...D.fuentes].sort((a, b) => b.peso - a.peso), maxP = Math.max(...FU.map(f => f.peso));
    const c2 = col('2', 'Seis miradas del dólar', 'Cada una pesa según cuánto acertó en 113 meses de prueba',
      FU.map(f => nodo('f_' + f.id, `<div class="fl-r" style="grid-template-columns:1fr auto 52px"><span><b style="font-weight:600">${FNOM[f.id]}</b></span><span class="val">${fx.p(f.dev3, 1)}</span>${barra(f.peso, maxP, f.id === 'modelo' ? AZUL2 : AZUL)}</div>
        <div class="x">${FEXP[f.id]} · pesa ${fx.p(f.peso, 0)}</div>`, '', tip(FNOM[f.id], [['Devaluación a 3 meses', fx.p(f.dev3, 1)], ['Peso (inversa del error)', fx.p(f.peso, 1)], ['Aporta', fx.p(f.dev3, 1) + ' × ' + nf(f.peso, 3) + ' = ' + fx.p(f.dev3 * f.peso, 2)]], FEXP[f.id] + '.'))).join(''));
    // distribución de escenarios, con el escenario elegido
    const hg = AH.histograma, mx = Math.max(...hg.n), nb = hg.n.length, x0 = hg.bordes[0], x1 = hg.bordes[nb], X = v => (v - x0) / (x1 - x0) * 240;
    const hist = `<svg class="fl-hist" viewBox="0 0 240 58" preserveAspectRatio="none">${hg.n.map((n, i) => { const a = X(hg.bordes[i]), b = X(hg.bordes[i + 1]), h = n / mx * 50;
      return `<rect x="${a + 0.4}" y="${54 - h}" width="${Math.max(b - a - 0.8, 0.5)}" height="${h}" fill="${(hg.bordes[i] + hg.bordes[i + 1]) / 2 >= dev ? NEG : AZUL2}" opacity="${(hg.bordes[i] + hg.bordes[i + 1]) / 2 >= dev ? 0.75 : 1}"/>`; }).join('')}
      <line x1="${X(dev)}" x2="${X(dev)}" y1="0" y2="56" stroke="#121212" stroke-width="1.5"/><line x1="0" x2="240" y1="54.5" y2="54.5" stroke="#9A968E" stroke-width="0.6"/></svg>`;
    const pM = MF.pMayor(dev);
    const c3 = col('3', 'Qué puede pasar al ' + D.hasta.split('-').reverse().join('/'), `Cuánto puede subir el dólar en los próximos ${D.dias} días`,
      nodo('pron', `<div class="t">Pronóstico combinado</div><div class="v">${fx.p(Dv.media_3m_combinada, 1)}</div><div class="x">a 3 meses = Σ mirada × peso</div>`, 'clave',
        tip('Pronóstico combinado', FU.map(f => [FNOM[f.id], fx.p(f.dev3, 1) + ' × ' + nf(f.peso, 2)]).concat([['Total', fx.p(Dv.media_3m_combinada, 2)]]))) +
      nodo('salto', `<div class="t">Riesgo de un salto de más de ${fx.p(Dv.umbral_salto, 0)}</div><div class="v neg">${fx.p(Dv.prob_salto_3m, 0)}</div><div class="x">contra ${fx.p(Dv.prob_salto_historica_3m, 0)} en la historia: lo suben la brecha, el riesgo país y el calendario electoral</div>`, '',
        tip('Riesgo de salto', [['Hoy', fx.p(Dv.prob_salto_3m, 1)], ['Promedio histórico', fx.p(Dv.prob_salto_historica_3m, 1)]], 'Probabilidad logística de una devaluación de más de ' + fx.p(Dv.umbral_salto, 0) + ' en 3 meses.')) +
      nodo('dist', `<div class="t">20.000 escenarios</div>${hist}
        <div class="d">Lo más probable: <b>${fx.ps(AH.mediana, 1)}</b>. El promedio da <b>${fx.ps(AH.esperada, 1)}</b> porque lo tira para arriba el riesgo de salto.</div>
        <div class="d" style="margin-top:4px">Escenario elegido: <b>${fx.ps(dev, 0)}</b> (dólar ${fx.tc(D.mercado.spot * (1 + dev))}). <b>${fx.p(pM, 0)}</b> de chance de que suba eso o más.</div>`, '',
        tip('Escenarios a ' + D.dias + ' días', [['Mediana', fx.ps(AH.mediana, 1)], ['Promedio', fx.ps(AH.esperada, 1)], ['1 de cada 4 (p75)', fx.ps(AH.p75, 1)], ['1 de cada 20 (p95)', fx.ps(AH.p95, 1)], ['Elegido', fx.ps(dev, 0) + ' · P(≥) ' + fx.p(pM, 0)]],
          'Errores reales del pronóstico en la historia, con más peso a lo reciente y a los saltos cuando el riesgo está alto. En rojo oscuro, los escenarios iguales o peores que el elegido.')));
    const par = (n, v, max, c) => `<div class="fl-par"><span>${n}</span>${barra(v, max, c)}<span class="val">${fx.m(v)}</span></div>`;
    const regla = (id, tit, cubre, debe, ok, txt, cls) => nodo(id, `<div class="t">${tit}</div>${par('cubre', cubre, Math.max(cubre, debe), AZUL)}${par('debe', debe, Math.max(cubre, debe), GRIS)}<div class="fl-ok ${cls || (ok ? 'si' : 'no')}">${ok ? '✓' : '✗'} ${txt}</div>`, '',
      tip(tit, [['Cubre', 'USD ' + fx.m(cubre)], ['Tiene que cubrir', 'USD ' + fx.m(debe)], ['Holgura', fx.ms(cubre - debe)]]));
    const ok3 = F.cubierto >= 0.95 * MF.pos, pct3 = F.cubierto / MF.pos;
    const c4 = col('4', 'El balance: tres reglas de calce', 'Lo que se debe en dólares, respaldado por algo que vale dólares',
      regla('r1', 'R1 · Lo que nos deben en USD ≥ lo que debemos a proveedores en USD', R1.activo.usd, Math.abs(R1.pasivo.usd), R1.cumple, R1.cumple ? `cumple · sobran ${fx.m(R1.holgura)}` : 'no cumple') +
      regla('r2', 'R2 · Mercadería en USD ≥ deuda financiera en USD', R2.activo.usd, Math.abs(R2.pasivo.usd), R2.cumple, R2.cumple ? `cumple · sobran ${fx.m(R2.holgura)}` : 'no cumple') +
      regla('r3', 'R3 · Lo que tenemos en pesos, cubierto con dólares', F.cubierto, MF.pos, ok3, ok3 ? `cubierto el ${fx.p(pct3, 0)}${pct3 < 0.995 ? ': cubrir todo costaría más de lo que protege' : ''}` : `quedan ${fx.m(F.sinCubrir)} en pesos sin cubrir`, ok3 && S.modo !== 'hoy' ? 'esp' : null));
    const dif = (v, o) => Math.abs(v - o) > 1000 ? `<div class="x">óptimo: ${fx.m(o)}</div>` : '';
    const c5 = col('5', 'La decisión', 'Qué hacer con cada peso',
      nodo('d_res', `<div class="t">Quedan en pesos, para 15 días de pagos</div><div class="v tin">${fx.m(RP.reservado_pesos_pico_15d_usd)}</div><div class="x">sueldos, cargas, impuestos y gastos, en un fondo de dinero (rescate en el día)${F.h > 0 ? '; su devaluación la cubre el futuro' : ''}</div>`, '',
        tip('Pesos para 15 días', [['Pico de 15 días de pagos en pesos', 'USD ' + fx.m(RP.reservado_pesos_pico_15d_usd)]], 'No se pasan a dólares porque se pagan en pesos.')) +
      nodo('d_usd', `<div class="t">Caja que sobra, a dólares invertidos</div><div class="v ${F.a > 0 ? 'esp' : 'tin'}">${fx.m(F.m)}</div><div class="x">de ${fx.m(MF.cajaP)} en pesos que no hacen falta · a 48 h</div>${dif(F.m, F0.m)}`, '',
        tip('Caja a dólares', [['Caja en pesos que sobra', 'USD ' + fx.m(MF.cajaP)], ['Pasa a dólares', fx.p(F.a, 0) + ' = USD ' + fx.m(F.m)], ['Rinde neto en 90 días', 'USD ' + nf(F.a * (D.optimizacion.optimo.esperado_usd || 0))]])) +
      nodo('d_fut', `<div class="t">Cheques y créditos en pesos, con dólar futuro</div><div class="v ${F.h > 0 ? 'esp' : 'tin'}">${fx.m(F.hf)}</div><div class="x">de ${fx.m(MF.Prest)} · A3 hasta el cobro · comisión ${fx.m(F.comision, 3)} · garantía ${fx.m(F.garantia)}</div>${dif(F.hf, F0.hf)}`, '',
        tip('Cobertura con dólar futuro', [['Pesos que no son caja', 'USD ' + fx.m(MF.Prest)], ['Cubierto', fx.p(F.h, 0) + ' = USD ' + fx.m(F.hf)], ['Futuro ÷ spot', nf(MF.fs, 4)], ['Comisión', 'USD ' + nf(F.comision)], ['Garantía', 'USD ' + nf(F.garantia)]],
          'Se fija hoy el dólar al que se van a convertir esos pesos cuando se cobren.')) +
      nodo('d_col', `<div class="t">Colchón líquido</div><div class="v tin">${fx.m(RP.colchon_liquido_por_error_de_proyeccion_usd)}</div><div class="x">por el error de la proyección de caja: tiene que poder rescatarse en el día</div>`, '',
        tip('Colchón líquido', [['Monto', 'USD ' + fx.m(RP.colchon_liquido_por_error_de_proyeccion_usd)]], 'Es una condición sobre dónde se pone la caja, no plata adicional.')));
    const cRes = v => v < -1000 ? 'neg' : v > 1000 ? 'esp' : 'tin';
    const SC = MF.fin(0, 0), rEsc = F.r(dev), rEsc0 = SC.r(dev);
    const RO = D.roic, nrHoy = RO.hoy.no_repetible;
    const c6 = col('6', `Qué deja, a ${D.dias} días`, 'Resultado en dólares de la posición en pesos y de la caja',
      nodo('res_esc', `<div class="t">Si el dólar sube ${fx.ps(dev, 0)}</div><div class="v ${cRes(rEsc)}">${fx.ms(rEsc)}</div><div class="x">sin hacer nada: ${fx.ms(rEsc0)}</div>`, '',
        tip('Escenario elegido', [['Devaluación', fx.ps(dev, 1)], ['Pesos sin cubrir', '−' + fx.m(F.sinCubrir) + ' × (1 − 1 ÷ (1 + d))'], ['Futuro', fx.m(F.hf) + ' × (1 − F/S) ÷ (1 + d)'], ['Resultado', 'USD ' + nf(rEsc)], ['Sin hacer nada', 'USD ' + nf(rEsc0)]])) +
      nodo('res_e', `<div class="t">En promedio</div><div class="v ${cRes(F.E)}">${fx.ms(F.E)}</div><div class="x">sin hacer nada: ${fx.ms(SC.E)}</div>`, '',
        tip('Resultado esperado', [['Promedio de 20.000 escenarios', 'USD ' + nf(F.E)], ['Sin hacer nada', 'USD ' + nf(SC.E)]])) +
      nodo('res_cola', `<div class="t">En el peor 5 %</div><div class="v ${cRes(F.cola)}">${fx.ms(F.cola)}</div><div class="x">promedio de los 1.000 escenarios más malos (suba del dólar de más de ${fx.p(MF.cuantil(0.95), 0)}) · sin hacer nada: ${fx.ms(SC.cola)}</div>`, '',
        tip('Peor 5 % de los escenarios', [['Promedio del peor 5 %', 'USD ' + nf(F.cola)], ['Sin hacer nada', 'USD ' + nf(SC.cola)]], 'Es lo que se pierde en una devaluación brusca.')) +
      nodo('res_roic', `<div class="t">ROIC no repetible</div><div class="v ${S.nr < 0 ? 'neg' : 'esp'}">${fx.p(S.nr, 2)}</div><div class="x">${S.modo === 'hoy' ? 'medido en los 12 meses a ' + D.hoy.slice(0, 7) : `esperado en 12 meses con esta posición (medido: ${fx.p(nrHoy, 2)})`}</div>`, 'clave',
        tip('ROIC no repetible', Object.entries(S.norep).map(([c, v]) => [CORTO[c] || c, fx.Ms(v) + ' → ' + fx.pp(v * (1 - RO.t) / S.K, 2)]).concat([['Total', fx.p(S.nr, 2)]]), 'Cada renta: M USD antes de impuesto × (1 − t) ÷ capital.')));
    const html = `<div class="fl a" id="mp-flA">${c1}${c2}${c3}${c4}${c5}${c6}</div>`;
    const ar = [['vars', 'f_modelo', { c: LINEA }]];
    FU.forEach(f => ar.push(['f_' + f.id, 'pron', { w: 0.8 + f.peso * 9, c: '#C9D6E3' }]));
    ar.push(['dist', 'r3', { da: '4 3', lab: 'acá pega la devaluación' }], ['r3', 'd_usd'], ['r3', 'd_fut'], ['d_usd', 'res_e'], ['d_fut', 'res_esc'], ['d_fut', 'res_cola'], ['d_res', 'res_e', { da: '2 3' }]);
    return { html, ar };
  }

  // ---------------------------------------------------------------- flujograma B: el negocio (ROIC repetible)
  function flujoB(D, MN, B, B0) {
    const T = B.T, T0 = B0.T, w = MN.w, t = MN.t, EXP = D.negocio.explica;
    const maxC = Math.max(...MN.causas.map(c => Math.abs(T.c[c])));
    const cambia = (a, b) => Math.abs(a - b) > 1e-6;
    const causa = c => nodo('c_' + MN.causas.indexOf(c), `<div class="fl-r" style="grid-template-columns:1fr auto 64px"><span><b style="font-weight:600">${CORTO[c] || c}</b></span>
        <span class="val ${cambia(T.c[c], T0.c[c]) ? 'esp' : T.c[c] < 0 ? 'neg' : ''}">${fx.Ms(T.c[c])}</span>${barraDiv(T.c[c], maxC, T.c[c] < 0 ? NEG : cambia(T.c[c], T0.c[c]) ? VERDE : AZUL)}</div>
        <div class="x">${fx.p(T.c[c] / T.ventas, 1)} de la venta${cambia(T.c[c], T0.c[c]) ? ` · hoy ${fx.Ms(T0.c[c])}` : ''}</div>`, '',
      tip(CORTO[c] || c, MN.ORDEN.map(id => [B.U[id].n, fx.Ms(B.U[id].c[c] || 0)]).concat([['Total antes de impuesto', fx.Ms(T.c[c])], ['% de la venta', fx.p(T.c[c] / T.ventas, 2)]]), EXP[c]));
    const maxK = Math.max(...MN.partes.map(p => T.cap[p]));
    const parte = p => nodo('k_' + p, `<div class="fl-r" style="grid-template-columns:1fr auto 64px"><span><b style="font-weight:600">${MN.CAPN[p]}</b></span>
        <span class="val ${cambia(T.cap[p], T0.cap[p]) ? 'esp' : ''}">${fx.M(T.cap[p])}</span>${barra(T.cap[p], maxK, cambia(T.cap[p], T0.cap[p]) ? VERDE : AZUL)}</div><div class="x">${nf(T.dias[p])} días de venta${cambia(T.cap[p], T0.cap[p]) ? ` · hoy ${nf(T0.dias[p])}` : ''}</div>`, '',
      tip(MN.CAPN[p], MN.ORDEN.map(id => [B.U[id].n, fx.M(B.U[id].cap[p] || 0) + ' · ' + nf(B.U[id].dias[p]) + ' días']).concat([['Total', fx.M(T.cap[p]) + ' = ' + nf(T.dias[p], 1) + ' días × ' + nf(T.ventas / 365, 3) + ' M por día']])));
    const c1 = col('1', 'Por qué gana o pierde', 'Las causas del margen y lo que hay que financiar para vender',
      `<div class="fl-sub">NOPAT repetible · M USD antes de impuesto, 12 meses</div>` + MN.causas.map(causa).join('') +
      `<div class="fl-sub" style="margin-top:14px">Capital empleado · promedio de 12 meses</div>` + MN.partes.map(parte).join(''));
    const c2 = col('2', 'Lo que deja y lo que usa', 'Después de impuesto, contra el capital',
      nodo('nopat', `<div class="t">NOPAT repetible</div><div class="v ${T.nopat < 0 ? 'neg' : cambia(T.nopat, T0.nopat) ? 'esp' : ''}">${fx.M(T.nopat)}</div><div class="x">${fx.Ms(T.antes)} antes de impuesto × (1 − ${fx.p(t, 0)}) · margen ${fx.p(T.margen, 2)} de la venta${cambia(T.nopat, T0.nopat) ? ` · hoy ${fx.M(T0.nopat)}` : ''}</div>`, 'clave',
        tip('NOPAT repetible', MN.causas.map(c => [CORTO[c] || c, fx.Ms(T.c[c])]).concat([['Antes de impuesto', fx.Ms(T.antes)], ['× (1 − t)', fx.M(T.nopat)]]))) +
      nodo('cap', `<div class="t">Capital empleado</div><div class="v">${fx.M(T.K)}</div><div class="x">${nf(T.diasTot)} días de venta · rota ${nf(T.rot, 2)} veces por año${cambia(T.K, T0.K) ? ` · hoy ${fx.M(T0.K)}` : ''}</div>`, 'clave',
        tip('Capital empleado', MN.partes.map(p => [MN.CAPN[p], fx.M(T.cap[p])]).concat([['Total', fx.M(T.K)], ['Rotación', fx.M(T.ventas, 1) + ' ÷ ' + fx.M(T.K, 1) + ' = ' + nf(T.rot, 2)]]))), 'centro');
    const c3 = col('3', 'ROIC repetible', 'Lo que rinde el negocio por cada dólar invertido',
      nodo('roic', `<div class="t">NOPAT ÷ capital</div><div class="v ${T.roic < w ? 'neg' : cambia(T.roic, T0.roic) ? 'esp' : ''}" style="font-size:34px">${fx.p(T.roic, 2)}</div>
        <div class="x">= margen ${fx.p(T.margen, 2)} × rotación ${nf(T.rot, 2)} × (1 − ${fx.p(t, 0)})</div><div class="x" style="margin-top:6px">contra el costo del capital (WACC) <b style="color:var(--tinta)">${fx.p(w, 2)}</b></div>`, 'clave',
        tip('ROIC repetible', [['NOPAT ÷ capital', fx.M(T.nopat) + ' ÷ ' + fx.M(T.K) + ' = ' + fx.p(T.roic, 2)], ['Margen × rotación × (1 − t)', fx.p(T.margen, 2) + ' × ' + nf(T.rot, 2) + ' × ' + nf(1 - t, 2)], ['WACC', fx.p(w, 2)], ['Hoy', fx.p(T0.roic, 2)]])), 'centro');
    // qué falta para crear valor
    const faltaN = (w * T.K - T.nopat) / (1 - t), faltaD = T.nopat > 0 ? (T.K - T.nopat / w) / (T.ventas / 365) : null;
    const c4 = col('4', 'EVA repetible', 'Si el negocio crea o destruye valor',
      nodo('eva', `<div class="t">(ROIC − WACC) × capital</div><div class="v ${T.eva < 0 ? 'neg' : 'esp'}" style="font-size:34px">${fx.Ms(T.eva)}</div><div class="x">${fx.pp(T.roic - w, 2)} × ${fx.M(T.K, 1)} · por año${cambia(T.eva, T0.eva) ? ` · hoy ${fx.Ms(T0.eva)}` : ''}</div>`, 'clave',
        tip('EVA repetible', [['ROIC − WACC', fx.p(T.roic, 2) + ' − ' + fx.p(w, 2) + ' = ' + fx.pp(T.roic - w, 2)], ['× capital', fx.M(T.K)], ['EVA', fx.Ms(T.eva)]])) +
      nodo('falta', T.eva >= 0 ? `<div class="t">El negocio crea valor</div><div class="d">Sobran ${fx.M(-faltaN)} antes de impuesto sobre el costo del capital. Lo que hay que cuidar: margen, bonificaciones y días de cobro.</div>`
        : `<div class="t">Para cubrir el costo del capital falta</div><div class="v neg">${fx.M(faltaN)}</div><div class="x">de NOPAT antes de impuesto por año${faltaD != null && faltaD < T.dias.deudores ? `, o financiar ${nf(faltaD)} días menos de venta (hoy ${nf(T.diasTot)})` : ''}</div>`, '',
        tip('Qué falta', [['NOPAT que pide el capital', fx.p(w, 2) + ' × ' + fx.M(T.K) + ' = ' + fx.M(w * T.K)], ['NOPAT que hay', fx.M(T.nopat)], ['Falta antes de impuesto', fx.M(faltaN) + ' = diferencia ÷ (1 − t)'], faltaD != null ? ['O días menos de capital', nf(faltaD, 1)] : null])), 'centro');
    const html = `<div class="fl b" id="mp-flB">${c1}${c2}${c3}${c4}</div>`;
    const ar = MN.causas.map((c, i) => ['c_' + i, 'nopat', { w: 0.8 + Math.abs(T.c[c]) / maxC * 3, c: T.c[c] < 0 ? '#D9B8BE' : '#C9D6E3' }])
      .concat(MN.partes.map(p => ['k_' + p, 'cap', { w: 0.8 + T.cap[p] / maxK * 3, c: '#C9D6E3' }]))
      .concat([['nopat', 'roic'], ['cap', 'roic'], ['roic', 'eva'], ['roic', 'falta', { da: '2 3' }]]);
    return { html, ar };
  }

  // ---------------------------------------------------------------- matriz por unidad de negocio
  function matriz(D, MN, B, B0) {
    const U = MN.ORDEN.map(id => B.U[id]), T = B.T, w = MN.w, t = MN.t;
    const celda = (v, v0, fmt, neg = true) => `<td class="${Math.abs(v - v0) > 1e-6 ? 'esp' : neg && v < -1e-9 ? 'neg' : ''}">${Math.abs(v) < 5e-4 ? '·' : fmt(v)}</td>`;
    const rb = r => { const lo = -0.4, hi = 0.15, X = v => (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) * 100;
      return `<span class="rb"><i style="left:${Math.min(X(0), X(r))}%;width:${Math.abs(X(r) - X(0))}%;background:${r < w ? NEG : VERDE}"></i><b style="left:${X(w)}%"></b></span>`; };
    const hacer = u => {
      const falta = (w * u.K - u.nopat) / (1 - t);
      if (u.roic >= w) return `Crea valor: sobran ${fx.M(-falta)}. Cuidar margen y días de cobro.`;
      if (u.nopat <= 0) return `El margen (${fx.M(u.antes - (u.c['Estructura (TC real de EJ26)'] || 0))}) no paga la estructura que lleva (${fx.M(-(u.c['Estructura (TC real de EJ26)'] || 0))}). Necesita ${fx.M(falta)} más de margen por año, o achicar su estructura.`;
      const dias = (u.K - u.nopat / w) / (u.ventas / 365);
      return `Le faltan ${fx.M(falta)} antes de impuesto${dias < u.dias.deudores ? `, o cobrar ${nf(dias)} días antes (hoy ${nf(u.dias.deudores)} días de crédito)` : ''}.${u.id === 'ins' && B.bon < MN.meta - 1e-9 ? ` Las bonificaciones en ${fx.p(MN.meta, 1)} de la venta suman ${fx.M((MN.meta - B.bon) * D.negocio.ventas_insumos)}.` : ''}`;
    };
    const fila = (n, f, cl = '') => `<tr class="${cl}"><td>${n}</td>${U.map(u => f(u, B0.U[u.id])).join('')}${f(T, B0.T, true)}</tr>`;
    return `<table class="mp-t mp-uni"><thead><tr><th>M USD, 12 meses a ${D.hoy.slice(0, 7)}</th>${U.map(u => `<th>${u.n}</th>`).join('')}<th>Total</th></tr></thead><tbody>
      ${fila('Ventas', u => `<td>${fx.M(u.ventas, 1)}</td>`)}
      <tr class="grupo"><td colspan="${U.length + 2}">Lo que deja (antes de impuesto)</td></tr>
      ${MN.causas.map(c => fila(CORTO[c] || c, (u, u0, tot) => celda(u.c[c] || 0, (u0.c || {})[c] || 0, fx.Ms))).join('')}
      ${fila('NOPAT repetible (después de impuesto)', (u, u0) => celda(u.nopat, u0.nopat, fx.Ms), 'tot')}
      <tr class="grupo"><td colspan="${U.length + 2}">Lo que usa (capital empleado)</td></tr>
      ${MN.partes.map(p => fila(MN.CAPN[p], (u, u0) => `<td class="${Math.abs((u.cap[p] || 0) - (u0.cap[p] || 0)) > 1e-6 ? 'esp' : ''}">${(u.cap[p] || 0) < 5e-4 ? '·' : fx.M(u.cap[p])}<span class="sub">${nf(u.dias[p])} días</span></td>`)).join('')}
      ${fila('Capital empleado', (u, u0) => celda(u.K, u0.K, v => fx.M(v), false), 'tot')}
      <tr class="grupo"><td colspan="${U.length + 2}">Resultado</td></tr>
      ${fila('ROIC repetible <span style="color:var(--gris);font-weight:400">(raya: WACC ' + fx.p(w, 2) + ')</span>', (u, u0) => `<td class="${Math.abs(u.roic - u0.roic) > 1e-6 ? 'esp' : u.roic < w ? 'neg' : ''}">${fx.p(u.roic, 1)}${rb(u.roic)}</td>`)}
      ${fila('EVA repetible', (u, u0) => celda(u.eva, u0.eva, fx.Ms), 'tot')}
      <tr><td><b>Qué hacer</b></td>${U.map(u => `<td class="txt">${hacer(u)}</td>`).join('')}<td class="txt">${hacer(Object.assign({ id: 'tot' }, T))}</td></tr>
    </tbody></table>`;
  }

  // ======================================================================= página
  function pagina(D, ctx, MF, OPT) {
    const { encab } = ctx, SC0 = MF.fin(0, 0);
    const RO = D.roic, H = RO.hoy, P = RO.propuesta, pos = D.posicion.pesos, pr = D.reglas[2].propuesta;
    const titular = `DESAB está calzada en dólares; lo que falta es cubrir los pesos y que el negocio pague su capital`;
    const bajada = `La macro le sacó ${fx.pp(-H.no_repetible, 1).replace('+', '')} de ROIC en 12 meses porque tiene USD ${fx.m(pos)} en pesos sin cubrir. El negocio deja ${fx.p(H.repetible, 2)}, menos que su costo de capital (${fx.p(RO.wacc, 2)}). Cubrir los pesos y llevar las bonificaciones a la meta pone el EVA en ${fx.M(P.eva, 1)} por año (12 meses a ${D.hoy.slice(0, 7)}).`;
    const cifra = (n, v, d) => `<div class="mp-cifra"><div class="n">${n}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;
    const cifras = `<div class="mp-cifras">
      ${cifra('Pesos sin cubrir', 'USD ' + fx.m(pos), `cada 10 % de suba del dólar resta ${fx.m(pos * (1 - 1 / 1.1))}`)}
      ${cifra('Chance de un salto', fx.p(D.devaluacion.prob_salto_3m, 0), `de más de ${fx.p(D.devaluacion.umbral_salto, 0)} en 3 meses · ${fx.p(D.devaluacion.prob_salto_historica_3m, 0)} en la historia`)}
      ${cifra('ROIC · hoy → propuesta', `${fx.p(H.total, 1)} → <span class="esp">${fx.p(P.total, 1)}</span>`, `WACC ${fx.p(RO.wacc, 2)}`)}
      ${cifra('EVA · hoy → propuesta', `${fx.Ms(H.eva, 1)} → <span class="esp">${fx.Ms(P.eva, 1)}</span>`, 'M USD por año')}</div>`;
    const ver = `<div class="mp-ver"><span class="mp-l">Ver</span><span class="mp-seg" id="mp-modo"><button data-v="hoy">Hoy</button><button data-v="prop">Con la propuesta</button><button data-v="manual" disabled>Tu escenario</button></span>
      <span class="nota" style="font-size:12.5px">Con las palancas de cada parte probás otras posiciones; los números de toda la página se recalculan.</span></div>`;

    const secA = `<section class="mp-sec">${'<div class="mp-etq"><i></i>Lo que no se repite · la macro y cómo nos cubrimos</div>'}
      <h2>Los pesos sin cubrir son el único flanco: cubrirlos baja la pérdida de un salto de ${fx.m(-SC0.cola)} a ${fx.m(-OPT.cola)}</h2>
      <p class="baj">De izquierda a derecha: qué empuja al dólar, cómo se pronostica, qué puede pasar y con qué probabilidad, dónde pega en el balance, qué hacemos y qué deja. Pasá el mouse por una caja para ver de dónde viene y la cuenta.</p>
      <div class="mp-pal">
        <div><div class="q">¿Qué pasa si el dólar sube…? <span class="nota">(en ${D.dias} días, al ${D.hasta.split('-').reverse().join('/')})</span></div><div class="mp-chips" id="mp-chips"></div>
          <input type="range" id="mp-dev" min="-10" max="60" step="1"><div class="r" id="mp-dev-r"></div></div>
        <div><div class="q">Caja que sobra, a dólares</div><input type="range" id="mp-a" min="0" max="100" step="5"><div class="r" id="mp-a-r"></div></div>
        <div><div class="q">Cheques y créditos en pesos, cubiertos con futuro</div><input type="range" id="mp-h" min="0" max="100" step="5"><div class="r" id="mp-h-r"></div></div>
        <div><button class="mp-btn" id="mp-max">Maximizar la posición</button><div class="r" style="max-width:190px">Busca la mezcla con el mejor resultado esperado castigando ${LAMBDA} veces la pérdida del peor 5 %.</div></div>
      </div>
      <div class="mp-scroll"><div id="mp-flA-w"></div></div>
      <div class="mp-lee" id="mp-leeA"></div></section>`;

    const secB = `<section class="mp-sec"><div class="mp-etq"><i></i>Lo que se repite · el negocio, unidad por unidad</div>
      <h2 id="mp-h2B"></h2>
      <p class="baj">El ROIC repetible es lo que el negocio deja (NOPAT) sobre lo que usa (capital empleado). A la izquierda, de qué se compone cada uno; a la derecha, si alcanza para pagar el capital. Abajo, la misma cuenta por unidad de negocio y qué le falta a cada una.</p>
      <div class="mp-pal b">
        <div><div class="q">Bonificaciones de proveedores <span class="nota">(% de la venta de insumos)</span></div><input type="range" id="mp-bon" min="2" max="8" step="0.1"><div class="r" id="mp-bon-r"></div></div>
        <div><div class="q">Días de crédito a clientes de insumos</div><input type="range" id="mp-dd" step="1"><div class="r" id="mp-dd-r"></div></div>
        <div><button class="mp-btn" id="mp-meta">Llevar a la meta</button><div class="r" style="max-width:190px">Bonificaciones en ${fx.p(D.negocio.meta_bonif, 1)} de la venta de insumos (plan del 25/11).</div></div>
      </div>
      <div class="mp-scroll"><div id="mp-flB-w"></div></div>
      <div class="mp-graf-t" style="margin-top:22px">Por unidad de negocio</div><div class="mp-scroll" id="mp-uni"></div>
      <div class="mp-lee" id="mp-leeB"></div></section>`;

    const secC = `<section class="mp-sec"><div class="mp-etq"><i></i>Del margen al EVA</div><h2 id="mp-h2C"></h2>
      <p class="baj">Las dos partes juntas: primero lo que deja el negocio, después lo que suma o resta la macro, y contra el costo del capital. Puntos de ROIC después de impuesto.</p>
      <div class="mp-graf-t" id="mp-g6-t"></div><div id="mp-g6" class="mp-graf mp-alta"></div><div class="mp-leer" id="mp-leeC"></div></section>`;

    const FU = [...D.fuentes].sort((a, b) => b.peso - a.peso), AH = D.al_horizonte, Dv = D.devaluacion, AL = D.alternativas;
    const det = `<section class="mp-sec"><div class="mp-etq"><i></i>El detalle</div><h2>Cómo llega el modelo a cada número</h2>
      <details class="mp-det"><summary>Las seis miradas del dólar y su peso</summary>
        <div class="mp-graf-t">Devaluación esperada a 3 meses, por mirada · % · al ${D.hoy}</div><div id="mp-g1" class="mp-graf"></div>
        <div class="mp-leer">La barra es lo que espera cada mirada. La combinación da <b>${fx.p(Dv.media_3m_combinada, 1)}</b> = Σ mirada × peso. El modelo entrenado es el más pesimista (${fx.p(FU.find(f => f.id === 'modelo').dev3, 1)}) y pesa ${fx.p(FU.find(f => f.id === 'modelo').peso, 0)} porque es el que más erró en la prueba.</div></details>
      <details class="mp-det"><summary>Los escenarios y qué rinde cada lugar para la plata</summary>
        <div class="mp-dos"><div><div class="mp-graf-t">Devaluación al ${D.hasta.split('-').reverse().join('/')} · cantidad de escenarios</div><div id="mp-g2" class="mp-graf"></div></div>
          <div><div class="mp-graf-t">Qué rinde un dólar en cada lugar al ${D.hasta.split('-').reverse().join('/')} · %</div><div id="mp-g3" class="mp-graf"></div></div></div>
        <div class="mp-leer">La mayoría de los escenarios cae entre ${fx.ps(AH.p25, 0)} y ${fx.ps(AH.p75, 0)}, pero la cola llega a ${fx.ps(AH.p95, 0)} (dólar ${fx.tc(AH.tc_p95)}). Los pesos ganan poco en el promedio y pierden mucho en la cola; los dólares invertidos ganan ${fx.p(AL.find(a => a.instrumento === 'dolares_invertidos').esperado, 1)} sin cola.</div></details>
      <details class="mp-det"><summary>La posición en pesos a lo largo del año</summary>
        <div class="mp-graf-t">Posición neta en pesos del balance · M USD · fechas de cierre</div><div id="mp-g4" class="mp-graf"></div>
        <div class="mp-leer">Estar <b>largo en pesos</b> es tener más pesos que deudas en pesos: si el dólar sube, se pierde. Estar <b>corto</b> es lo contrario. DESAB pasa de corta en marzo (deudas en pesos de la campaña) a larga en junio (entran los cheques de la cosecha).</div></details></section>`;

    return encab('Qué prevemos · Caja', titular, bajada) + cifras + ver + secA + secB + secC + det +
      `<p class="nota" style="margin-top:14px">Fuente: balance de Clarion al ${D.hoy}; mercado (BCRA, A3, REM, FRED); pronóstico y optimización de <a href="#/posicion-optima">Posición financiera óptima</a>; ROIC por causa y unidad de <a href="#/porque-roic">Por qué cambia el ROIC</a>. Supuestos de la propuesta: ${esc(RO.supuestos_propuesta.bonificaciones)} ${esc(RO.supuestos_propuesta.remedicion)} ${esc(RO.supuestos_propuesta.caja)} ${esc(RO.supuestos_propuesta.resto)} Calculado ${D.generado.replace('T', ' ')}. Equipo JPR.</p>`;
  }

  // ---------------------------------------------------------------- textos «qué estás viendo»
  function leeA(D, MF, F, S) {
    const SC = MF.fin(0, 0), FO = MF.fin(1, 1), RO = D.roic, H = RO.hoy, pr = D.reglas[2].propuesta, RP = D.reparto;
    const hoy = `DESAB tiene <b>USD ${fx.m(MF.pos)}</b> más en pesos que deudas en pesos: cheques de terceros, cuentas a cobrar, créditos fiscales y caja. R1 y R2 se cumplen: lo que se debe en dólares está respaldado por lo que se cobra en dólares y por la mercadería. Los pesos, en cambio, no están cubiertos. En los próximos ${D.dias} días se pierden en promedio <b>${fx.m(-SC.E)}</b>, y <b>${fx.m(-SC.cola)}</b> si hay un salto (peor 5 %). En los últimos 12 meses la macro restó <b>${nf(-H.no_repetible * 100, 2)} pp</b> de ROIC; la remedición de esos pesos, ${nf(-H.causas_norep['Remedición en pesos'].pp * 100, 2)} pp.`;
    const prop = `La caja en pesos que sobra (<b>${fx.m(MF.cajaP)}</b>) pasa a dólares invertidos. Los <b>${fx.m(MF.Prest)}</b> que no son caja (cheques y créditos, incluidos los ${fx.m(RP.reservado_pesos_pico_15d_usd)} para 15 días de pagos) se cubren con dólar futuro hasta que se cobran. Cubrir casi no cambia el promedio (${fx.ms(FO.E)} contra ${fx.ms(SC.E)}), porque el futuro ya cobra la suba esperada. Lo que hace es <b>cortar la cola</b>: el peor 5 % pasa de ${fx.ms(SC.cola)} a ${fx.ms(FO.cola)}. La remedición deja de ser una apuesta y el ROIC no repetible esperado pasa a <b>${fx.p(RO.propuesta.no_repetible, 2)}</b>.`;
    const tu = S.modo === 'manual' ? `<div style="grid-column:1/-1;border-top:1px solid var(--grilla)"><h4>Tu escenario</h4>Con ${fx.p(F.a, 0)} de la caja a dólares y ${fx.p(F.h, 0)} de los pesos cubiertos quedan <b>${fx.m(F.sinCubrir)}</b> sin cubrir: promedio ${fx.ms(F.E)}, peor 5 % ${fx.ms(F.cola)}. El óptimo da ${fx.ms(MF.maximizar().E)} y ${fx.ms(MF.maximizar().cola)}.</div>` : '';
    return `<div><h4>Qué estás viendo · hoy</h4>${hoy}</div><div class="esp"><h4>Con la propuesta</h4>${prop}</div>${tu}`;
  }
  function leeB(D, MN, B, B0, BP) {
    const T = B0.T, w = MN.w, U = B0.U, E = 'Estructura (TC real de EJ26)';
    const pierden = MN.ORDEN.filter(id => U[id].nopat < 0).map(id => U[id].n.toLowerCase());
    const hoy = `El negocio deja <b>${fx.M(T.antes)}</b> antes de impuesto sobre <b>USD ${fx.M(T.K, 1)}</b> de capital: ROIC repetible <b>${fx.p(T.roic, 2)}</b>, debajo del WACC (${fx.p(w, 2)}). El margen de insumos (${fx.M(T.c['Margen insumos a reposición'])}) y las bonificaciones y servicios (${fx.M(T.c['Servicios y bonificaciones'])}) no alcanzan a pagar la estructura (${fx.M(-T.c[E])}, ${fx.p(-T.c[E] / T.ventas, 1)} de la venta). El capital está casi todo en crédito a clientes: <b>${nf(T.dias.deudores)} días de venta</b>. Insumos rinde ${fx.p(U.ins.roic, 1)}; ${pierden.join(' y ')} pierden${pierden.length ? ' plata con la estructura que llevan' : ''}.`;
    const P = BP.T, dias10 = 10 * (D.negocio.ventas_insumos_unidad || 0) / 365;
    const prop = `Con las bonificaciones en <b>${fx.p(MN.meta, 1)}</b> de la venta de insumos (hoy ${fx.p(MN.bon0, 1)}) el NOPAT antes de impuesto sube <b>${fx.Ms(BP.dBon)}</b> y el ROIC repetible pasa a <b>${fx.p(P.roic, 2)}</b>, arriba del WACC: EVA repetible ${fx.Ms(P.eva)}. Es la palanca más grande y no pide capital. La segunda es cobrar antes: cada 10 días menos de crédito en insumos libera <b>${fx.M(dias10)}</b> de capital. Granos y servicios necesitan margen o menos estructura: el capital que usan es chico.`;
    return `<div><h4>Qué estás viendo · hoy</h4>${hoy}</div><div class="esp"><h4>Con la propuesta</h4>${prop}</div>`;
  }

  // ======================================================================= vista y estado
  async function vista(app, ctx) {
    estilos();
    const { api } = ctx;
    app.innerHTML = `<div class="cargando">Armando el modelo (balance de hoy, 20.000 escenarios y ROIC por unidad)…</div>`;
    let D;
    try { D = await api('/api/tesoreria/modelo-posicion'); if (D.ok === false) throw new Error(D.error); }
    catch (e) { app.innerHTML = `<p class="nota">No se pudo armar el modelo: ${esc(e.message || e)}</p>`; return; }
    const MF = motorFin(D), MN = motorNeg(D), OPT = MF.maximizar();
    const B0 = MN.calc(MN.bon0, 0), BP = MN.calc(MN.meta, 0);
    const S = { modo: 'hoy', dev: Math.round((D.al_horizonte.mediana || 0.05) * 100) / 100, a: 0, h: 0, bon: MN.bon0, dd: 0 };
    app.innerHTML = `<div id="mp-cuerpo">${pagina(D, ctx, MF, OPT)}</div><div class="mp-tip" id="mp-tip"></div>`;
    const AH = D.al_horizonte;
    const PRE = [['Lo más probable', AH.mediana], ['El promedio', AH.esperada], ['1 de cada 4', MF.cuantil(0.75)], ['1 de cada 10', MF.cuantil(0.90)], ['1 de cada 20', MF.cuantil(0.95)]];
    $('#mp-chips').innerHTML = PRE.map(([n, v], i) => `<button class="mp-chip" data-i="${i}">${n}: ${fx.ps(v, 0)}</button>`).join('');
    const dd = $('#mp-dd'); dd.min = Math.max(0, Math.round(MN.insDias - 90)); dd.max = Math.round(MN.insDias);

    function modoDe() {
      if (S.a === 0 && S.h === 0 && Math.abs(S.bon - MN.bon0) < 1e-6 && S.dd === 0) return 'hoy';
      if (Math.abs(S.a - OPT.a) < 1e-6 && Math.abs(S.h - OPT.h) < 1e-6 && Math.abs(S.bon - MN.meta) < 1e-6 && S.dd === 0) return 'prop';
      return 'manual';
    }
    let tRes;
    function actualizar(conGraficos = true) {
      S.modo = modoDe();
      $$('#mp-modo button').forEach(b => b.classList.toggle('on', b.dataset.v === S.modo));
      const F = MF.fin(S.a, S.h), B = MN.calc(S.bon, S.dd);
      // ROIC no repetible: medido (hoy) o esperado con la posición elegida
      const Hn = D.roic.hoy.causas_norep, norep = {};
      Object.keys(Hn).forEach(c => norep[c] = Hn[c].musd);
      if (S.modo !== 'hoy') { norep['Remedición en pesos'] = F.remAnual; norep['Intereses en pesos'] = Hn['Intereses en pesos'].musd + F.cajaAnual; }
      S.norep = norep; S.K = B.T.K; S.nr = Object.values(norep).reduce((s, v) => s + v, 0) * (1 - D.roic.t) / B.T.K;
      // palancas
      $('#mp-dev').value = Math.round(S.dev * 100);
      $$('#mp-chips .mp-chip').forEach(c => c.classList.toggle('on', Math.abs(PRE[+c.dataset.i][1] - S.dev) < 0.006));
      $('#mp-dev-r').innerHTML = `El dólar sube <b>${fx.ps(S.dev, 0)}</b>, a ${fx.tc(D.mercado.spot * (1 + S.dev))}. Según el modelo, la probabilidad de que suba eso o más es <b>${fx.p(MF.pMayor(S.dev), 0)}</b>.`;
      $('#mp-a').value = Math.round(S.a * 100); $('#mp-a-r').innerHTML = `<b>${fx.p(S.a, 0)}</b> = USD ${fx.m(F.m)} de ${fx.m(MF.cajaP)} · óptimo ${fx.p(OPT.a, 0)}`;
      $('#mp-h').value = Math.round(S.h * 100); $('#mp-h-r').innerHTML = `<b>${fx.p(S.h, 0)}</b> = USD ${fx.m(F.hf)} de ${fx.m(MF.Prest)} · óptimo ${fx.p(OPT.h, 0)}`;
      $('#mp-bon').value = (S.bon * 100).toFixed(1); $('#mp-bon-r').innerHTML = `<b>${fx.p(S.bon, 1)}</b> = ${fx.M(S.bon * D.negocio.ventas_insumos)} por año · hoy ${fx.p(MN.bon0, 1)} · meta ${fx.p(MN.meta, 1)}`;
      dd.value = Math.round(MN.insDias - S.dd); $('#mp-dd-r').innerHTML = `<b>${nf(MN.insDias - S.dd)} días</b> · hoy ${nf(MN.insDias)}${S.dd > 0 ? ` · libera ${fx.M(B0.U.ins.K - B.U.ins.K)} de capital` : ''}`;
      // flujogramas
      const A = flujoA(D, MF, F, OPT, S.dev, S); $('#mp-flA-w').innerHTML = A.html;
      const Bf = flujoB(D, MN, B, B0); $('#mp-flB-w').innerHTML = Bf.html;
      const dib = () => { const a = $('#mp-flA'), b = $('#mp-flB'); if (a) conectar(a, A.ar); if (b) conectar(b, Bf.ar); };
      dib(); interaccion($('#mp-flA')); interaccion($('#mp-flB'));
      window.removeEventListener('resize', window.__mpRes || (() => {})); window.__mpRes = () => { clearTimeout(tRes); tRes = setTimeout(dib, 120); }; window.addEventListener('resize', window.__mpRes);
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(dib);
      $('#mp-uni').innerHTML = matriz(D, MN, B, B0);
      $('#mp-leeA').innerHTML = leeA(D, MF, F, S);
      $('#mp-leeB').innerHTML = leeB(D, MN, B, B0, BP);
      const T = B.T;
      $('#mp-h2B').textContent = T.roic >= MN.w ? `Con ${fx.p(S.bon, 1)} de bonificaciones el negocio rinde ${fx.p(T.roic, 1)} y paga su capital` : `El negocio rinde ${fx.p(T.roic, 1)} y no paga su capital: la estructura se come el margen y el capital está en crédito a clientes`;
      const roicT = T.roic + S.nr, eva = (roicT - MN.w) * T.K;
      $('#mp-h2C').textContent = eva >= 0 ? `${S.modo === 'prop' ? 'Con la propuesta' : 'Así'}, el ROIC llega a ${fx.p(roicT, 1)} y el EVA da ${fx.Ms(eva, 1)} por año` : `${S.modo === 'hoy' ? 'Hoy' : 'Así'}, el ROIC es ${fx.p(roicT, 1)} y el EVA da ${fx.Ms(eva, 1)} por año`;
      $('#mp-g6-t').textContent = `Del margen al EVA · puntos de ROIC, 12 meses a ${D.hoy.slice(0, 7)} · ${S.modo === 'hoy' ? 'hoy (medido)' : S.modo === 'prop' ? 'con la propuesta' : 'tu escenario'}`;
      $('#mp-leeC').innerHTML = `El negocio deja <b>${fx.p(T.roic, 2)}</b>${S.modo === 'hoy' ? '' : ` (hoy ${fx.p(B0.T.roic, 2)})`}. La macro ${S.nr < 0 ? 'resta' : 'suma'} <b>${fx.pp(S.nr, 2)}</b>${S.modo === 'hoy' ? ', casi todo por remedición de los pesos sin cubrir' : ' con la posición elegida (remedición esperada y rendimiento de la caja; tenencia, licuación y provisión quedan como en los 12 meses)'}. Contra el WACC de ${fx.p(MN.w, 2)}, el EVA es <b>USD ${fx.Ms(eva, 2)}</b> = (${fx.p(roicT, 2)} − ${fx.p(MN.w, 2)}) × ${fx.M(T.K, 1)}. Verde: lo que cambia contra hoy.`;
      if (conGraficos) cascada(D, MN, B, B0, S);
    }
    function cascada(D, MN, B, B0, S) {
      const G = window.G; if (!G) return;
      const T = B.T, K = T.K, t = MN.t, H = D.roic.hoy.causas_norep, pasos = [];
      MN.causas.forEach(c => { const v = T.c[c] * (1 - t) / K, v0 = B0.T.c[c] * (1 - t) / B0.T.K, ch = Math.abs(v - v0) > 1e-6;
        pasos.push({ n: CORTO[c] || c, v, color: ch ? VERDE : v < 0 ? NEG : AZUL2, tip: G.tTip(CORTO[c] || c, [['Antes de impuesto', fx.Ms(T.c[c])], ['Cuenta', nf(T.c[c], 2) + ' × (1 − ' + fx.p(t, 0) + ') ÷ ' + nf(K, 1) + ' = ' + fx.pp(v, 2)], ch ? ['Hoy', fx.pp(v0, 2)] : null].filter(Boolean)) }); });
      pasos.push({ n: 'Repetible', v: T.roic, total: true, color: AZUL });
      Object.keys(H).forEach(c => { const v = S.norep[c] * (1 - t) / K, ch = Math.abs(S.norep[c] - H[c].musd) > 1e-6;
        pasos.push({ n: CORTO[c] || c, v, color: ch ? VERDE : v < 0 ? NEG : AZUL2, tip: G.tTip(CORTO[c] || c, [['Antes de impuesto', fx.Ms(S.norep[c])], ['Cuenta', nf(S.norep[c], 2) + ' × (1 − ' + fx.p(t, 0) + ') ÷ ' + nf(K, 1) + ' = ' + fx.pp(v, 2)], ch ? ['Medido en 12 meses', fx.Ms(H[c].musd)] : null].filter(Boolean)) }); });
      const roicT = T.roic + S.nr;
      pasos.push({ n: 'ROIC', v: roicT, total: true, color: AZUL });
      pasos.push({ n: 'Costo del capital (WACC)', v: -MN.w, color: GRIS, tip: G.tTip('WACC', [['Costo efectivo del capital', fx.p(MN.w, 2)]]) });
      pasos.push({ n: 'ROIC − WACC', v: roicT - MN.w, total: true, color: roicT - MN.w >= 0 ? VERDE : NEG,
        tip: G.tTip('ROIC − WACC', [['Cuenta', fx.p(roicT, 2) + ' − ' + fx.p(MN.w, 2) + ' = ' + fx.pp(roicT - MN.w, 2)], ['EVA', fx.pp(roicT - MN.w, 2) + ' × USD ' + nf(K, 1) + ' M = USD ' + fx.Ms((roicT - MN.w) * K, 2)]]) });
      G.cascada('#mp-g6', pasos, { unidad: 'p', rot: 35 });
    }
    // eventos
    $$('#mp-modo button').forEach(b => b.onclick = () => {
      if (b.dataset.v === 'hoy') Object.assign(S, { a: 0, h: 0, bon: MN.bon0, dd: 0 });
      if (b.dataset.v === 'prop') Object.assign(S, { a: OPT.a, h: OPT.h, bon: MN.meta, dd: 0 });
      actualizar();
    });
    $$('#mp-chips .mp-chip').forEach(c => c.onclick = () => { S.dev = PRE[+c.dataset.i][1]; actualizar(false); });
    const desliz = (id, f) => { const e = $(id); e.oninput = () => { f(+e.value); actualizar(false); }; e.onchange = () => actualizar(true); };
    desliz('#mp-dev', v => S.dev = v / 100);
    desliz('#mp-a', v => S.a = v / 100);
    desliz('#mp-h', v => S.h = v / 100);
    desliz('#mp-bon', v => S.bon = v / 100);
    desliz('#mp-dd', v => S.dd = Math.max(0, MN.insDias - v));
    $('#mp-max').onclick = () => { S.a = OPT.a; S.h = OPT.h; actualizar(); };
    $('#mp-meta').onclick = () => { S.bon = MN.meta; actualizar(); };
    actualizar();
    graficos(D);
    $$('details.mp-det').forEach(d => d.addEventListener('toggle', () => { if (d.open) window.dispatchEvent(new Event('resize')); }));
  }

  function graficos(D) {
    const G = window.G; if (!G) return;
    const FU = [...D.fuentes].sort((a, b) => b.peso - a.peso);
    G.barras('#mp-g1', { cats: FU.map(f => FNOM[f.id] + ' · peso ' + fx.p(f.peso, 0)), series: [{ n: 'Devaluación a 3 meses', d: FU.map(f => f.dev3),
      colores: FU.map(f => f.id === 'modelo' ? AZUL2 : AZUL), tips: FU.map(f => G.tTip(FNOM[f.id], [['Devaluación a 3 meses', fx.p(f.dev3, 1)], ['Peso', fx.p(f.peso, 1)], ['Aporta a la combinación', fx.p(f.dev3, 1) + ' × ' + nf(f.peso, 3) + ' = ' + fx.p(f.dev3 * f.peso, 2)]])) }] },
      { unidad: 'p', horizontal: true, etiq: 220, medida: 'Devaluación a 3 meses', periodo: '' });
    const hg = D.al_horizonte.histograma, tot = hg.n.reduce((a, b) => a + b, 0);
    const cats = hg.n.map((_, i) => (hg.bordes[i] + hg.bordes[i + 1]) / 2);
    G.barras('#mp-g2', { cats: cats.map(v => fx.p(v, 0)), series: [{ n: 'Escenarios', d: hg.n, colores: cats.map(v => v > D.devaluacion.umbral_salto ? NEG : AZUL),
      tips: hg.n.map((n, i) => G.tTip('Devaluación entre ' + fx.p(hg.bordes[i]) + ' y ' + fx.p(hg.bordes[i + 1]), [['Escenarios', nf(n) + ' de ' + nf(tot)], ['Probabilidad', fx.p(n / tot)], ['Dólar', fx.tc(D.mercado.spot * (1 + hg.bordes[i])) + ' a ' + fx.tc(D.mercado.spot * (1 + hg.bordes[i + 1]))]])) }] },
      { unidad: 'n', medida: 'Escenarios (rojo oscuro: salto de más de ' + fx.p(D.devaluacion.umbral_salto, 0) + ')', periodo: '', ancho: 14 });
    const NOMA = { dolares_invertidos: 'USD invertidos', dolares_en_cuenta: 'USD en cuenta', pesos_plazo_fijo: '$ plazo fijo', dolar_sintetico: 'Dólar sintético', pesos_fci_dinero: '$ fondo de dinero', pesos_en_cuenta: '$ en cuenta' };
    const AL = D.alternativas;
    G.barras('#mp-g3', { cats: AL.map(a => NOMA[a.instrumento] || a.instrumento), series: [
      { n: 'Promedio', d: AL.map(a => a.esperado), colores: AL.map(a => a.esperado < 0 ? NEG : AZUL), tips: AL.map(a => G.tTip(NOMA[a.instrumento], [['Promedio de 20.000 escenarios', fx.p(a.esperado, 2)], ['Probabilidad de perder', fx.p(a.prob_perder_vs_cero, 0)]])) },
      { n: 'Peor 5 %', d: AL.map(a => a.cvar5), color: AZUL2, tips: AL.map(a => G.tTip(NOMA[a.instrumento], [['Promedio del peor 5 %', fx.p(a.cvar5, 1)]])) }] },
      { unidad: 'p', horizontal: true, etiq: 120, medida: 'Resultado en USD al horizonte', periodo: '' });
    const HP = D.historia_posicion || [];
    if (HP.length) G.barras('#mp-g4', { cats: HP.map(h => h.fecha.split('-').reverse().join('/')), series: [{ n: 'Posición neta en pesos', d: HP.map(h => h.pesos_neta / 1e6),
      colores: HP.map(h => h.pesos_neta > 0 ? NEG : AZUL), tips: HP.map(h => G.tTip(h.fecha, [['Posición neta en pesos', 'USD ' + fx.m(h.pesos_neta)], ['Lectura', h.pesos_neta > 0 ? 'larga en pesos: la suba del dólar resta' : 'corta en pesos: la suba del dólar suma']])) }] },
      { unidad: 'M', medida: 'Posición neta en pesos (rojo oscuro: larga; azul: corta)', periodo: '' });
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['modelo-posicion', 'Modelo de posición financiera', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Plan de valor', [['modelo-posicion', 'Modelo de posición financiera']]]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Caja', [['modelo-posicion', 'Modelo de posición financiera']]]);
})();
