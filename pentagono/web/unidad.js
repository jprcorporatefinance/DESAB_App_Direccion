/* DESAB · Controles globales MES, VER y UNIDAD en toda la app (04/12/2026).
   Una sola fuente para el corte por unidad de negocio: /api/pentagono/negocios?mes= (pentagono/negocios.py), la misma que usan
   «ROIC por negocio», «Spread y EVA» y la franja de contexto. La suma de Insumos + Combustibles + Granos + Servicios da el consolidado
   al centavo (EVA, EVA repetible, capital, NOPAT y causas). La apertura existe desde la ventana de 12 meses a jun-23 (EJ23).
   Reglas: NOPAT = EVA + WACC × K (así se arma el EVA de cada unidad); venta consolidada = venta de bienes (Servicios cobra ingresos fuera
   de la venta, como en el Tablero); nada que no tenga corte se muestra como si fuera de la unidad: lleva el sello «Esta figura es consolidada». */
window.UNI = (function () {
  const UK = ['ins', 'comb', 'gra', 'serv'];
  const NOM = { cons: 'Consolidado', ins: 'Insumos', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios' };
  const NR = { remedicion: 'Remedición en pesos', tenencia: 'Tenencia de stock', intereses: 'Intereses en pesos', licuacion: 'Licuación de estructura', rebates: 'Provisión de rebates al cierre' };
  const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  const mesC = ym => ym ? MESES[+ym.slice(5, 7) - 1] + '-' + ym.slice(2, 4) : '';
  const resta = (ym, n) => { let y = +ym.slice(0, 4), m = +ym.slice(5, 7) - n; while (m < 1) { m += 12; y--; } while (m > 12) { m -= 12; y++; } return y + '-' + String(m).padStart(2, '0'); };
  const ejDe = ym => +ym.slice(0, 4) + (+ym.slice(5, 7) >= 7 ? 1 : 0);
  const sinNorm = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

  /* datos del mes elegido. Si el mes es anterior a la primera ventana, la API devuelve la última: se descarta (no hay corte). */
  async function datos(ctx) {
    const { S, api, cache } = ctx;
    if (!S || !S.mes) return null;
    let N; try { N = await cache('neg:' + S.mes, () => api('/api/pentagono/negocios?mes=' + S.mes)); } catch (e) { return null; }
    if (!N || !N.mes || N.mes > S.mes || !(N.historia || []).length) return null;
    return N;
  }
  const hist = (N, ym) => (N && N.historia || []).find(x => x.ym === ym) || null;
  function m12(N, ym) {               // ventana completa (con causas): la del mes elegido o un cierre de junio
    if (!N) return null;
    if (N.ventana && N.ventana.ym === ym) return N.ventana.m12;
    const e = Object.values(N.ejercicios || {}).find(x => x.ym === ym); return e ? e.m12 : null;
  }
  /* una unidad (o 'cons' = Σ de las cuatro) en la ventana de 12 meses que termina en ym */
  function fila(N, u, ym) {
    const h = hist(N, ym); if (!h) return null;
    const ks = u === 'cons' ? UK.filter(k => h.u[k]) : [u]; if (!ks.length || !ks.every(k => h.u[k])) return null;
    const s = k => ks.reduce((a, z) => a + (h.u[z][k] || 0), 0);
    const K = s('K'), eva = s('eva'), eva_rep = s('eva_rep');
    const nopat = eva + h.wacc * K, nopat_rep = eva_rep + h.wacc * K;
    const ventas = u === 'cons' ? s('ventas') - ((h.u.serv || {}).ventas || 0) : s('ventas');
    const W = m12(N, ym); let macro = null;
    if (W) {
      macro = {};
      Object.entries(NR).forEach(([k, nombre]) => {
        macro[k] = ks.reduce((a, z) => { const c = ((W.unidades[z] || {}).causas) || {}; const kk = Object.keys(c).find(q => sinNorm(q) === sinNorm(nombre)); return a + (kk ? c[kk] : 0); }, 0);
      });
    }
    return { u, ym, ej: h.ej, wacc: h.wacc, ventas, K, eva, eva_rep, eva_norep: eva - eva_rep, nopat, nopat_rep, roic: K ? nopat / K : null, roic_rep: K ? nopat_rep / K : null,
      roic_norep: K ? (nopat - nopat_rep) / K : null, eva_margen: ventas ? eva / ventas : null, macro, ventasServ: u === 'serv' };
  }
  /* la dinámica del EVA (capítulo 8, Ec. 8.4–8.5) con el mismo método del manual: calidad = ΔEVA repetible − efecto WACC;
     macro = ΔEVA no repetible; costo de capital = −ΔWACC × K del año anterior. Σ unidades = consolidado. */
  function dinamica(N, u, ym) {
    const x = fila(N, u, ym); if (!x) return null;
    const a = fila(N, u, resta(ym, 12)), b = fila(N, u, resta(ym, 36)), o = Object.assign({}, x);
    if (a) {
      o.dEVA = x.eva - a.eva; o.dEVA_wacc = -(x.wacc - a.wacc) * a.K; o.dEVA_calidad = (x.eva_rep - a.eva_rep) - o.dEVA_wacc; o.dEVA_macro = x.eva_norep - a.eva_norep;
      o.g_ventas = a.ventas ? x.ventas / a.ventas - 1 : null; o.eva_momentum = a.ventas ? o.dEVA / a.ventas : null;
      o.mom_productividad = a.ventas && x.ventas ? x.eva / x.ventas - a.eva / a.ventas : null; o.mom_crecimiento = o.g_ventas != null && x.ventas ? (x.eva / x.ventas) * o.g_ventas : null;
      o.dK = x.K - a.K; o.ronic = Math.abs(o.dK) > 0.05 * Math.abs(a.K) ? (x.nopat - a.nopat) / o.dK : null;
      o.g_nopat = a.nopat ? x.nopat / a.nopat - 1 : null; o.reinversion = x.nopat ? o.dK / x.nopat : null;
    }
    if (b) {
      o.dK3 = x.K - b.K; o.ronic3 = Math.abs(o.dK3) > 0.05 * Math.abs(b.K) ? (x.nopat - b.nopat) / o.dK3 : null;
      const dv = x.ventas - b.ventas; o.ronic3_margen = dv ? (x.nopat - b.nopat) / dv : null; o.ronic3_rotacion = o.dK3 ? dv / o.dK3 : null;
    }
    return o;
  }
  /* períodos disponibles a S.mes: cierres de junio y, si el mes no es junio, los 12 meses a S.mes */
  function periodos(N, mes) {
    const js = Object.values(N && N.ejercicios || {}).map(e => e.ym).filter(ym => ym <= mes).sort();
    const P = js.map(ym => ({ k: ejDe(ym), ym, l: 'EJ' + String(ejDe(ym)).slice(2) }));
    if (N && hist(N, mes) && !mes.endsWith('-06')) P.push({ k: 'm12', ym: mes, l: '12 m a ' + mesC(mes) });
    return P;
  }
  /* VER sobre columnas anuales: deja las que caen en el horizonte (y la de 12 meses al mes elegido) */
  function recorteEj(cols) {
    const H = window.G && window.G.hor; if (!H || !H.activo) return cols;
    const d = H.desde(), h = H.hasta();
    const en = c => c.k === 'm12' || (typeof c.k === 'number' && `${c.k}-06` >= d && `${c.k - 1}-07` <= h);
    const r = cols.filter(en);
    if (!r.some(c => c.k !== 'm12')) { const ult = cols.filter(c => c.k !== 'm12').slice(-1); return ult.concat(r.filter(c => c.k === 'm12')); }
    return r;
  }
  /* marca una figura como abierta por la unidad elegida (no lleva el sello de consolidada) */
  const marcar = sel => { const el = typeof sel === 'string' ? document.querySelector(sel) : sel; const g = el && (el.closest('.graf, .sx-ind, .kpis') || el); if (g) g.dataset.uni = '1'; };
  const FIGS = { 'negocios': '*', 'plan-unidades': '*', 'spread': ['#sp-foto', '#sp-mapa'], 'porque-roic': ['#pq-nr', '#pq-nv', '#pq-nt'], 'roic': ['#r-uni', '#r-ucasc'] };
  /* sello visible en cada figura que no se abre por unidad */
  function sellar(app, S) {
    if (!app) return;
    const u = S && S.uni || 'cons';
    app.querySelectorAll('.sello-cons').forEach(s => { if (u === 'cons' || (s.parentElement && s.parentElement.dataset.uni === '1')) s.remove(); });
    if (u === 'cons') return;
    const f = FIGS[app.dataset.ruta || ''];       // figuras que ya se abren por unidad en pantallas que las tienen
    if (f === '*') app.querySelectorAll('.graf').forEach(g => { g.dataset.uni = '1'; });
    else if (f) f.forEach(s => { const el = app.querySelector(s); if (el) marcar(el); });
    app.querySelectorAll('.sello-cons').forEach(s => { if (s.parentElement && s.parentElement.dataset.uni === '1') s.remove(); });
    app.querySelectorAll('.graf, .sx-ind, .mod-marco').forEach(g => {
      if (g.dataset.uni === '1' || g.closest('.uni-blq')) return;
      if (g.querySelector(':scope > .sello-cons')) return;
      const s = document.createElement('div'); s.className = 'sello-cons';
      s.innerHTML = `<b>Esta figura es consolidada.</b> No tiene corte por ${NOM[u] || u}: muestra DESAB entera.`;
      g.prepend(s);
    });
  }

  /* bloque de la unidad elegida, arriba de las pantallas cuyas figuras propias son de la empresa entera:
     las cifras de la unidad a S.mes contra un año antes, su EVA y su ROIC en 12 meses móviles y el control Σ unidades = consolidado. */
  const NF = d => new Intl.NumberFormat('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const nf = (v, d = 1) => v == null || !isFinite(v) ? '–' : NF(d).format(v);
  const pc = (v, d = 1) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' %';
  const mu = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + 'USD ' + nf(Math.abs(v), Math.abs(v) >= 10 ? 1 : 2) + ' M';
  const kp = (l, v, s) => `<div class="kpi"><div class="kl">${l}</div><div class="kv">${v}</div><div class="ks">${s || ''}</div></div>`;
  async function bloque(app, ctx) {
    const S = ctx.S, u = S.uni || 'cons';
    if (u === 'cons' || !app || app.querySelector('.uni-blq')) return;
    const N = await datos(ctx);
    const div = document.createElement('section'); div.className = 'uni-blq'; div.dataset.uni = '1';
    const ref = app.querySelector(':scope > .bajada') || app.querySelector(':scope > h1.tit') || app.querySelector('.bajada');
    if (!N || !fila(N, u, N.mes)) {
      div.innerHTML = `<div class="sobre">Unidad elegida · ${NOM[u]}</div><p class="nota"><b>${NOM[u]}: sin corte para ${mesC(S.mes)}.</b> La apertura por unidad empieza en la ventana de 12 meses a jun-23 (EJ23). Las figuras de abajo son de DESAB entera.</p>`;
      if (ref) ref.after(div); else app.prepend(div);
      return;
    }
    const ym = N.mes, x = dinamica(N, u, ym), c = fila(N, 'cons', ym), a = fila(N, u, resta(ym, 12));
    const su = UK.map(k => fila(N, k, ym)).filter(Boolean), sEva = su.reduce((s, z) => s + z.eva, 0), sK = su.reduce((s, z) => s + z.K, 0);
    const vt = u === 'serv' ? 'Ingresos (fuera de la venta)' : 'Venta';
    div.innerHTML = `<div class="regla-roja"></div><div class="sobre">Unidad elegida · ${NOM[u]} · 12 meses a ${mesC(ym)}</div>
      <h2 class="tit2" style="margin-top:0">${NOM[u]}: EVA ${mu(x.eva)} (repetible ${mu(x.eva_rep)}), ROIC ${pc(x.roic)} contra WACC ${pc(x.wacc)}</h2>
      <div class="kpis k6">${[kp(vt, mu(x.ventas), u === 'serv' ? 'un año antes ' + mu(a && a.ventas) : pc(x.ventas / c.ventas) + ' de la venta de DESAB · un año antes ' + mu(a && a.ventas)),
        kp('Capital empleado', mu(x.K), pc(x.K / c.K) + ' del capital · un año antes ' + mu(a && a.K)), kp('NOPAT', mu(x.nopat), 'repetible ' + mu(x.nopat_rep) + ' · NOPAT = EVA + WACC × K'),
        kp('ROIC', pc(x.roic), 'repetible ' + pc(x.roic_rep) + ' · un año antes ' + pc(a && a.roic)), kp('EVA', mu(x.eva), 'un año antes ' + mu(a && a.eva) + ' · ΔEVA ' + mu(x.dEVA)),
        kp('EVA margin · momentum', pc(x.eva_margen, 2) + ' · ' + pc(x.eva_momentum, 2), 'EVA ÷ ' + (u === 'serv' ? 'ingresos' : 'venta') + ' · ΔEVA ÷ ' + (u === 'serv' ? 'ingresos' : 'venta') + ' del año anterior')].join('')}</div>
      <div class="r2"><div class="graf" data-uni="1"><h3>EVA de ${NOM[u]}, 12 meses móviles</h3><p class="sub">M USD · total y repetible (sin la macro) · referencia: cero</p><div class="lienzo" id="ub-eva"></div><div class="fuente">Fuente: Rentabilidad por negocio del Tablero (pentagono/negocios).</div></div>
      <div class="graf" data-uni="1"><h3>ROIC de ${NOM[u]} contra el WACC</h3><p class="sub">% anual, 12 meses móviles · WACC de DESAB punteado</p><div class="lienzo" id="ub-roic"></div><div class="fuente">Fuente: idem. ROIC = NOPAT ÷ capital de la unidad.</div></div></div>
      <p class="nota">Control: las cuatro unidades suman EVA ${mu(sEva)} y capital ${mu(sK)}; el consolidado es EVA ${mu(c.eva)} y capital ${mu(c.K)} (12 meses a ${mesC(ym)}). ${Math.abs(sEva - c.eva) < 0.005 ? 'Cierra.' : '<b>No cierra: revisar.</b>'} Las figuras de abajo con el sello «Esta figura es consolidada» no tienen corte por unidad.</p>`;
    if (ref) ref.after(div); else app.prepend(div);
    const H = (N.historia || []).map(h => h.ym).filter(m => fila(N, u, m));
    const F = H.map(m => fila(N, u, m)), G = window.G;
    G.lineas('#ub-eva', { x: H, series: [{ n: 'EVA', d: F.map(z => z.eva), color: G.C.real }, { n: 'EVA repetible', d: F.map(z => z.eva_rep), color: G.C.s[0] }] }, { unidad: 'M', xFmt: mesC, cero: true });
    G.lineas('#ub-roic', { x: H, series: [{ n: 'ROIC', d: F.map(z => z.roic), color: G.C.real }, { n: 'ROIC repetible', d: F.map(z => z.roic_rep), color: G.C.s[0] }, { n: 'WACC', d: F.map(z => z.wacc), color: G.C.roja, punteada: true }] }, { unidad: 'p', xFmt: mesC, cero: true });
  }

  return { UK, NOM, NR, mesC, resta, ejDe, datos, fila, dinamica, periodos, recorteEj, marcar, sellar, bloque };
})();
