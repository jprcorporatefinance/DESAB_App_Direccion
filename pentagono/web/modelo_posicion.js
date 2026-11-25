/* Tablero de la Dirección · Modelo de posición financiera (flujograma).
   De izquierda a derecha: las variables (macro, mercado y teoría) con su peso → el pronóstico de devaluación y su riesgo de salto →
   el balance de DESAB con sus tres reglas de calce → la decisión (pesos que hacen falta, caja a dólares, cobertura con futuro) →
   el resultado en el ROIC repetible y no repetible, hoy y con la propuesta. Abajo, el árbol del ROIC con la macro que mueve cada
   causa no repetible. Interactivo: pasar el mouse resalta el razonamiento; «Hoy / Propuesta» cambia los números; el escenario de
   devaluación muestra qué le pasa a la posición con y sin cobertura.
   Datos: /api/tesoreria/modelo-posicion (tesoreria/modelo_posicion.py). Registro: window.RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const VERDE = '#2B8A3E', ROJO = '#C8102E', AZUL = '#1F4E79', AZUL2 = '#7FA7CF', ORO = '#B07D00', GRIS = '#8C8C8C', TINTA = '#121212', PAPEL = '#FFFFFF', SUAVE = '#F6F4EF';
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const fx = { p: (v, d = 1) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %', pp: (v, d = 2) => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' pp',
    m: (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, d) + ' M', ms: (v, d = 2) => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, d) + ' M',
    M: (v, d = 2) => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v), d) + ' M', tc: v => '$ ' + nf(v, 0) };
  const FNOM = { modelo: 'Modelo entrenado', paridad_tasas: 'Paridad de tasas', paridad_inflacion: 'Paridad de inflaciones', momento: 'Momento', futuro_A3: 'Dólar futuro A3', REM: 'REM (consultoras)' };
  const CORTO = { 'Margen insumos a reposición': 'Margen de insumos', 'Margen granos': 'Margen de granos', 'Servicios y bonificaciones': 'Servicios y bonificaciones',
    'Estructura (TC real de EJ26)': 'Estructura', 'Financiación de proveedores': 'Financiación de proveedores', 'Tenencia de stock': 'Tenencia de stock',
    'Remedición en pesos': 'Remedición en pesos', 'Intereses en pesos': 'Intereses y colocaciones', 'Licuación de estructura': 'Licuación de estructura',
    'Provisión de rebates al cierre': 'Provisión de rebates' };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  function estilos() {
    if ($('#mp-estilos')) return;
    const s = document.createElement('style'); s.id = 'mp-estilos';
    s.textContent = `
.mp-barra{display:flex;flex-wrap:wrap;gap:10px 22px;align-items:center;margin:12px 0 6px;font-size:12.5px}
.mp-barra .l{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--gris)}
.mp-seg{display:inline-flex;border:1px solid var(--tinta)}.mp-seg button{border:0;background:#fff;padding:6px 14px;font:600 12px var(--sans);cursor:pointer}
.mp-seg button.on{background:var(--tinta);color:#fff}
.mp-barra input[type=range]{width:220px;accent-color:${ROJO}}
.mp-tesis{display:grid;grid-template-columns:1.25fr 1fr 1fr 1fr;border-top:3px solid var(--tinta);border-bottom:1px solid var(--tinta);margin:14px 0}
.mp-tesis>div{padding:12px 16px;border-right:1px solid var(--grilla)}.mp-tesis>div:last-child{border-right:0}
.mp-tesis .n{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.mp-tesis .v{font:700 25px/1.15 var(--serif);margin:4px 0}.mp-tesis .d{font-size:12px;line-height:1.45;color:var(--tinta2)}
.mp-tesis .big{font:700 19px/1.3 var(--serif)}
@media(max-width:1000px){.mp-tesis{grid-template-columns:1fr 1fr}}
.mp-svg{width:100%;height:auto;display:block;background:${PAPEL}}
.mp-svg .arista.on{stroke-width:2.6}
.mp-svg text{font-family:Helvetica Neue,Arial,sans-serif}
.mp-svg .nodo{cursor:pointer;transition:opacity .15s}
.mp-svg .arista{transition:opacity .15s, stroke-width .15s}
.mp-svg.foco .nodo{opacity:.28}.mp-svg.foco .arista{opacity:.12}
.mp-svg.foco .nodo.on,.mp-svg.foco .arista.on{opacity:1}
.mp-svg .arista.sutil{opacity:0}.mp-svg.foco .arista.sutil.on{opacity:1}
.mp-scroll{overflow-x:auto}.mp-scroll .mp-svg{min-width:1180px}
.mp-tip{position:fixed;z-index:50;max-width:360px;background:#fff;border:1px solid ${TINTA};box-shadow:0 4px 18px rgba(0,0,0,.18);padding:10px 12px;font:12.5px/1.45 var(--sans);pointer-events:none;display:none}
.mp-tip b{font-family:var(--serif);font-size:14px}
.mp-conc{border-left:4px solid var(--roja,#E3120B);background:#FBFAF7;padding:14px 20px;margin:18px 0;font-size:14.5px;line-height:1.65;max-width:1180px}
.mp-conc h4{font:700 18px var(--serif);margin:0 0 6px}
.mp-conc ol{margin:6px 0 0 18px;padding:0}.mp-conc li{margin:4px 0}
.mp-sec{border-top:2px solid var(--tinta);margin-top:22px;padding-top:6px}
.mp-sec h3{font:700 19px/1.25 var(--serif);margin:4px 0}.mp-sec .baj{font-style:italic;color:var(--tinta2);font-size:13px;margin:0 0 8px}
.mp-sup{font-size:12px;color:var(--tinta2);line-height:1.5;margin:8px 0}
`;
    document.head.appendChild(s);
  }

  // ------------------------------------------------------------------ helpers SVG
  const T = (x, y, s, o = {}) => `<text x="${x}" y="${y}" font-size="${o.fs || 12}" font-weight="${o.fw || 400}" fill="${o.c || TINTA}" text-anchor="${o.a || 'start'}"${o.it ? ' font-style="italic"' : ''}${o.ser ? ' font-family="Georgia,serif"' : ''}>${esc(s)}</text>`;
  const R = (x, y, w, h, o = {}) => `<rect x="${x}" y="${y}" width="${Math.max(w, 0)}" height="${Math.max(h, 0)}" rx="${o.rx || 0}" fill="${o.f || 'none'}" stroke="${o.s || 'none'}" stroke-width="${o.sw || 1}"${o.da ? ` stroke-dasharray="${o.da}"` : ''}/>`;
  function curva(x1, y1, x2, y2, o = {}) {
    const mx = (x1 + x2) / 2;
    return `<path class="arista ${o.cl || ''}" data-de="${o.de || ''}" data-a="${o.a || ''}" d="M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}" fill="none" stroke="${o.c || GRIS}" stroke-width="${o.w || 1.2}"${o.da ? ` stroke-dasharray="${o.da}"` : ''} marker-end="url(#mp-fl-${o.mk || 'g'})"/>` +
      (o.lab ? `<text class="arista ${o.cl || ''}" data-de="${o.de || ''}" data-a="${o.a || ''}" x="${mx}" y="${(y1 + y2) / 2 - 4 + (o.ly || 0)}" font-size="10.5" fill="${o.c || GRIS}" text-anchor="middle" font-weight="600">${esc(o.lab)}</text>` : '');
  }
  const defs = `<defs>${[['g', GRIS], ['a', AZUL], ['r', ROJO], ['v', VERDE], ['o', ORO], ['t', TINTA]].map(([k, c]) => `<marker id="mp-fl-${k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="${c}"/></marker>`).join('')}</defs>`;
  const col = v => v > 0 ? ROJO : VERDE;

  // ======================================================================= vista
  async function vista(app, ctx) {
    estilos();
    const { api, encab } = ctx;
    app.innerHTML = `${encab('Qué prescribimos · Finanzas', 'Modelo de posición financiera', 'Cómo decide el CFO dónde tener la plata de DESAB: las variables de la macro y del mercado, con su peso, pronostican la devaluación y su riesgo de salto; el balance tiene que cumplir tres reglas de calce; la decisión mueve la caja y cubre lo que queda en pesos; y el resultado se ve en el ROIC repetible y no repetible. Pasá el mouse por cualquier caja para seguir el razonamiento.')}
      <div id="mp-cuerpo"><div class="cargando">Armando el modelo (balance de hoy, 20.000 escenarios y ROIC de 12 meses)…</div></div><div class="mp-tip" id="mp-tip"></div>`;
    let D;
    try { D = await api('/api/tesoreria/modelo-posicion'); if (D.ok === false) throw new Error(D.error); }
    catch (e) { $('#mp-cuerpo').innerHTML = `<p class="nota">No se pudo armar el modelo: ${esc(e.message || e)}</p>`; return; }
    let modo = 'hoy', dev = Math.round((D.al_horizonte.mediana || 0.05) * 100);
    const pintar = () => { $('#mp-cuerpo').innerHTML = cuerpo(D, modo, dev / 100); eventos(); };
    function eventos() {
      $$('#mp-modo button').forEach(b => b.onclick = () => { modo = b.dataset.v; pintar(); });
      const sl = $('#mp-dev'); if (sl) sl.oninput = () => { dev = +sl.value; const y = window.scrollY; pintar(); window.scrollTo(0, y); };
      $$('.mp-svg').forEach(svg => {
        const tip = $('#mp-tip');
        $$('.nodo', svg).forEach(n => {
          n.onmouseenter = e => {
            const id = n.dataset.id; svg.classList.add('foco'); n.classList.add('on');
            const vecinos = new Set([id]);
            $$('.arista', svg).forEach(a => { if (a.dataset.de === id || a.dataset.a === id) { a.classList.add('on'); vecinos.add(a.dataset.de); vecinos.add(a.dataset.a); } });
            $$('.nodo', svg).forEach(m => { if (vecinos.has(m.dataset.id)) m.classList.add('on'); });
            if (n.dataset.tip) { tip.innerHTML = decodeURIComponent(n.dataset.tip); tip.style.display = 'block'; }
          };
          n.onmousemove = e => { tip.style.left = Math.min(e.clientX + 14, window.innerWidth - 380) + 'px'; tip.style.top = (e.clientY + 14) + 'px'; };
          n.onmouseleave = () => { svg.classList.remove('foco'); $$('.on', svg).forEach(x => x.classList.remove('on')); tip.style.display = 'none'; };
        });
      });
    }
    pintar();
  }

  const tipA = (t, filas, nota) => encodeURIComponent(`<b>${esc(t)}</b><table style="margin-top:4px;font-size:12px">${filas.map(([a, b]) => `<tr><td style="padding:1px 10px 1px 0;color:#555">${esc(a)}</td><td style="text-align:right;font-weight:600">${esc(b)}</td></tr>`).join('')}</table>${nota ? `<div style="margin-top:6px;color:#444">${esc(nota)}</div>` : ''}`);

  function cuerpo(D, modo, dev) {
    const RO = D.roic, H = RO.hoy, P = RO.propuesta, X = modo === 'hoy' ? H : P;
    const R1 = D.reglas[0], R2 = D.reglas[1], R3 = D.reglas[2], pr = R3.propuesta;
    const OP = D.optimizacion, pos = D.posicion.pesos, F = D.mercado.futuro_al_horizonte, S = D.mercado.spot;
    const fs = F ? F / S : 1.06;
    // escenario de devaluación: posición en pesos sin cubrir y con la propuesta
    const sinCub = -pos * (1 - 1 / (1 + dev));
    const conCub = -Math.max(pos - pr.caja_a_dolares - pr.futuro_a3, 0) * (1 - 1 / (1 + dev)) + pr.futuro_a3 * (1 - fs) / (1 + dev);   // peso fijo + futuro: (1 − F/S) ÷ (1 + d)
    const ppDe = musd => (1 - RO.t) * musd / RO.K;      // M USD antes de impuesto → pp de ROIC
    // ------------------------------------------------------------------ tesis arriba
    const tesis = `<div class="mp-tesis">
      <div><div class="n">La conclusión</div><div class="big">Calzar en dólares lo que se debe en dólares y cubrir los pesos que sobran; el EVA positivo sale del negocio.</div>
        <div class="d">La posición ataja la macro; el ROIC repetible tiene que superar al WACC con las palancas.</div></div>
      <div><div class="n">Posición neta en pesos</div><div class="v" style="color:${pos > 0 ? ROJO : VERDE}">USD ${fx.m(pos)}</div><div class="d">largo pesos: cada 10 % de devaluación resta USD ${fx.m(pos * (1 - 1 / 1.1))}. Propuesta: ${fx.m(pr.caja_a_dolares)} de caja a dólares y ${fx.m(pr.futuro_a3)} con futuro.</div></div>
      <div><div class="n">ROIC de 12 meses · hoy → propuesta</div><div class="v">${fx.p(H.total, 2)} → <span style="color:${VERDE}">${fx.p(P.total, 2)}</span></div><div class="d">repetible ${fx.p(H.repetible, 2)} → ${fx.p(P.repetible, 2)} · no repetible ${fx.p(H.no_repetible, 2)} → ${fx.p(P.no_repetible, 2)} · WACC ${fx.p(RO.wacc, 2)}</div></div>
      <div><div class="n">EVA · hoy → propuesta</div><div class="v"><span style="color:${ROJO}">USD ${fx.M(H.eva)}</span> → <span style="color:${P.eva > 0 ? VERDE : ROJO}">${fx.M(P.eva)}</span></div><div class="d">EVA repetible ${fx.M(H.eva_repetible)} → ${fx.M(P.eva_repetible)}. Propuesta estimada: ver supuestos abajo.</div></div>
    </div>`;
    const barra = `<div class="mp-barra"><span class="l">Ver</span><span class="mp-seg" id="mp-modo"><button data-v="hoy" class="${modo === 'hoy' ? 'on' : ''}">Hoy</button><button data-v="prop" class="${modo !== 'hoy' ? 'on' : ''}">Propuesta</button></span>
      <span class="l">Escenario de devaluación a ${D.dias} días</span><input type="range" id="mp-dev" min="-10" max="60" step="1" value="${Math.round(dev * 100)}"><b>${dev >= 0 ? '+' : ''}${nf(dev * 100)} %</b>
      <span class="nota">(dólar ${fx.tc(S * (1 + dev))}; mediana del modelo ${fx.p(D.al_horizonte.mediana)}, p95 ${fx.p(D.al_horizonte.p95)})</span></div>`;

    // ================================================================== flujograma principal
    // Grilla fija de 5 columnas (ancho 250–380) separadas por pasillos de 54 px: las cajas nunca se tocan y las flechas viajan por
    // los pasillos. Letra mínima 11,5 (notas), 13 (rótulos), 14 (títulos), 26–32 (cifras clave). Textos largos en renglones (wrap).
    const W = 1640, Hh = 900;
    const C1 = 16, C2 = C1 + 290 + 54, C3 = C2 + 270 + 54, C4 = C3 + 390 + 54, C5 = C4 + 260 + 54;   // 16 · 360 · 684 · 1128 · 1442
    const CW1 = 290, CW2 = 270, CW3 = 390, CW4 = 260, CW5 = 190;
    let g = '';
    const lineas = (x, y, s, n, o = {}, lh = 15) => {         // corta un texto en renglones de n caracteres
      const pal = String(s).split(' '), out = []; let l = '';
      pal.forEach(p => { if ((l + ' ' + p).trim().length > n) { out.push(l.trim()); l = p; } else l += ' ' + p; });
      if (l.trim()) out.push(l.trim());
      return out.map((t, i) => T(x, y + i * lh, t, o)).join('');
    };
    const cab = (x, w, n, t, sub) => `<line x1="${x}" y1="10" x2="${x + w}" y2="10" stroke="${TINTA}" stroke-width="2"/>` + T(x, 32, n + '  ' + t, { fs: 16, fw: 700, ser: true }) + T(x, 50, sub, { fs: 12, c: GRIS, it: true });
    g += cab(C1, CW1, '①', 'Variables y su peso', 'macro (modelo) · mercado y teoría');
    g += cab(C2, CW2, '②', 'Pronóstico', 'devaluación y riesgo de salto');
    g += cab(C3, CW3, '③', 'Balance: tres reglas de calce', `al ${D.hoy}, en USD`);
    g += cab(C4, CW4, '④', 'Decisión', `hasta el ${D.hasta}`);
    g += cab(C5, CW5, '⑤', 'Resultado', modo === 'hoy' ? 'ROIC 12 meses · hoy' : 'ROIC 12 meses · propuesta');

    // ---------------------------------------------------------------- ① variables (aporte) y fuentes (peso)
    const V = D.variables, maxA = Math.max(...V.map(v => Math.abs(v.aporte || 0)), 0.01);
    const yV0 = 82, dV = 44;
    g += T(C1, yV0 - 10, 'MACRO · aporte al pronóstico', { fs: 11.5, fw: 700, c: GRIS });
    const posV = {};
    V.forEach((v, i) => {
      const y = yV0 + i * dV, cx = C1 + 206, bw = Math.abs(v.aporte || 0) / maxA * 34, ap = v.aporte || 0; posV[v.id] = y + 19;
      const unid = ['brecha', 'tasa_real', 'inflacion', 'emae_yoy', 'dev_pasada3'].includes(v.id) ? fx.p(v.valor, 1) : v.id === 'embi_k' ? nf(v.valor * 1000) + ' pb' : nf(v.valor, 2);
      g += `<g class="nodo" data-id="v-${v.id}" data-tip="${tipA(v.n, [['Hoy', unid], ['Coeficiente (dev. 3 m por unidad)', nf(v.coef, 3)], ['Aporte hoy', fx.pp(v.aporte, 2)]], 'Aporte = coeficiente × valor de hoy. Positivo empuja a más devaluación.')}">
        ${R(C1, y, CW1, 38, { f: 'transparent' })}<line x1="${C1}" y1="${y + 40}" x2="${C1 + CW1}" y2="${y + 40}" stroke="#ECE8DF"/>${T(C1 + 9, y + 16, v.n, { fs: 13, fw: 600 })}${T(C1 + 9, y + 32, unid, { fs: 12, c: GRIS })}
        <line x1="${cx}" y1="${y + 20}" x2="${cx}" y2="${y + 35}" stroke="#AAA"/>${R(ap >= 0 ? cx : cx - bw, y + 22, bw, 11, { f: col(ap) })}
        ${T(ap >= 0 ? cx + bw + 3 : cx - bw - 3, y + 32, fx.pp(ap, 1), { fs: 11.5, fw: 700, c: col(ap), a: ap >= 0 ? 'start' : 'end' })}</g>`;
    });
    const FU = D.fuentes, yF0 = yV0 + V.length * dV + 34, dF = 46, posF = {};
    g += T(C1, yF0 - 10, 'FUENTES · se combinan por su peso (acierto)', { fs: 11.5, fw: 700, c: GRIS });
    FU.forEach((f, i) => {
      const y = yF0 + i * dF; posF[f.id] = y + 20;
      const cMk = f.id === 'futuro_A3' || f.id === 'REM' ? AZUL : f.id === 'modelo' ? ROJO : '#4A79A8';
      g += `<g class="nodo" data-id="f-${f.id}" data-tip="${tipA(FNOM[f.id], [['Devaluación a 3 meses', fx.p(f.dev3, 1)], ['Peso en la combinación', fx.p(f.peso, 1)]], f.id === 'modelo' ? 'Regresión entrenada con la historia 2014→hoy sobre las variables de arriba.' : f.id === 'futuro_A3' || f.id === 'REM' ? 'Sin historia larga para medir su error: entra con el peso de la paridad de tasas.' : 'Peso = inversa de su error cuadrático en 113 meses de prueba sin mirar el futuro.')}">
        ${R(C1, y, CW1, 40, { f: '#FBFAF7' })}${R(C1, y, 4, 40, { f: cMk })}${T(C1 + 14, y + 17, FNOM[f.id], { fs: 13, fw: 700, c: cMk })}${T(C1 + 14, y + 33, 'devaluación 3 m ' + fx.p(f.dev3, 1), { fs: 12 })}
        ${R(C1 + 178, y + 24, f.peso * 380, 10, { f: cMk })}${T(C1 + 182 + f.peso * 380, y + 33, fx.p(f.peso, 0), { fs: 12, fw: 700, c: cMk })}</g>`;
    });
    // variables → modelo (sutiles: se encienden al pasar el mouse)
    V.forEach(v => { g += curva(C1 + CW1, posV[v.id], C1 + CW1 + 14, posF.modelo - 6, { c: '#BDB6A6', w: 0.8, da: '2 3', de: 'v-' + v.id, a: 'f-modelo', mk: 'g', cl: 'sutil' }); });

    // ---------------------------------------------------------------- ② pronóstico, salto, rinde
    const Dv = D.devaluacion, AH = D.al_horizonte, yP = 82, hP = 214;
    g += `<g class="nodo" data-id="pron" data-tip="${tipA('Devaluación a 3 meses (combinada)', [['Σ fuente × peso', fx.p(Dv.media_3m_combinada, 2)], ['Al ' + D.hasta + ' · mediana', fx.p(AH.mediana)], ['Esperada (con la cola)', fx.p(AH.esperada)], ['p5 – p95', fx.p(AH.p5) + ' a ' + fx.p(AH.p95)], ['Dólar mediana / p95', fx.tc(AH.tc_mediana) + ' / ' + fx.tc(AH.tc_p95)]], 'Los escenarios usan los errores reales del pronóstico, con más peso a lo reciente y a los saltos si hoy el riesgo político está alto.')}">
      ${R(C2, yP, CW2, hP, { f: '#fff', s: TINTA, sw: 2.2, rx: 2 })}${T(C2 + 14, yP + 24, 'Devaluación esperada', { fs: 14, fw: 700 })}
      ${T(C2 + 14, yP + 64, fx.p(Dv.media_3m_combinada, 1), { fs: 36, fw: 700, ser: true })}${T(C2 + 150, yP + 62, 'a 3 meses', { fs: 12.5, c: GRIS })}
      ${T(C2 + 14, yP + 92, 'Al ' + D.hasta + ': mediana ' + fx.p(AH.mediana), { fs: 12.5 })}
      ${T(C2 + 14, yP + 111, 'Cola p95: ' + fx.p(AH.p95) + ' (' + fx.tc(AH.tc_p95) + ')', { fs: 12.5, c: ROJO, fw: 700 })}
      ${(() => { const x0 = C2 + 16, w = CW2 - 32, y0 = yP + 150, sc = v => x0 + (Math.min(Math.max(v, -0.1), 0.6) + 0.1) / 0.7 * w;
        return T(x0, y0 - 16, 'rango de escenarios', { fs: 11.5, c: GRIS, it: true }) + `<line x1="${x0}" y1="${y0}" x2="${x0 + w}" y2="${y0}" stroke="#E2E2E2" stroke-width="10"/>` +
          `<line x1="${sc(AH.p5)}" y1="${y0}" x2="${sc(AH.p95)}" y2="${y0}" stroke="${AZUL2}" stroke-width="10"/><line x1="${sc(AH.p25)}" y1="${y0}" x2="${sc(AH.p75)}" y2="${y0}" stroke="${AZUL}" stroke-width="10"/>` +
          `<circle cx="${sc(AH.mediana)}" cy="${y0}" r="6" fill="${TINTA}"/><line x1="${sc(dev)}" y1="${y0 - 13}" x2="${sc(dev)}" y2="${y0 + 13}" stroke="${ROJO}" stroke-width="2.4" stroke-dasharray="3 2"/>` +
          T(x0, y0 + 30, '−10 %', { fs: 11, c: GRIS }) + T(x0 + w, y0 + 30, '+60 %', { fs: 11, c: GRIS, a: 'end' }) + T(x0 + w, y0 - 16, 'escenario ' + (dev >= 0 ? '+' : '') + nf(dev * 100) + ' %', { fs: 11.5, c: ROJO, fw: 700, a: 'end' }); })()}</g>`;
    FU.forEach((f, i) => { g += curva(C1 + CW1, posF[f.id], C2, yP + 110, { c: '#4A79A8', w: 1 + f.peso * 8, de: 'f-' + f.id, a: 'pron', mk: 'a', cl: 'sutil' }); });
    { const yM = yF0 + FU.length * dF / 2 - 3; g += `<path class="arista" data-de="fuentes" data-a="pron" d="M${C1 + CW1 + 4},${yF0} L${C1 + CW1 + 12},${yF0} L${C1 + CW1 + 12},${yF0 + FU.length * dF - 6} L${C1 + CW1 + 4},${yF0 + FU.length * dF - 6}" fill="none" stroke="${AZUL}" stroke-width="1.6"/>` + curva(C1 + CW1 + 12, yM, C2, yP + 110, { c: AZUL, w: 3, de: 'fuentes', a: 'pron', mk: 'a' }); }
    const yS = yP + hP + 26, hS = 118, altoSalto = Dv.prob_salto_3m > Dv.prob_salto_historica_3m;
    g += `<g class="nodo" data-id="salto" data-tip="${tipA('Riesgo de salto (político y cambiario)', [['P(devaluación > ' + fx.p(Dv.umbral_salto, 0) + ' en 3 m) hoy', fx.p(Dv.prob_salto_3m, 0)], ['Histórica', fx.p(Dv.prob_salto_historica_3m, 0)]], 'Regresión logística sobre las mismas variables (brecha, riesgo país, atraso cambiario, elecciones…). Si está arriba de la histórica, los escenarios dan más peso a los saltos.')}">
      ${R(C2, yS, CW2, hS, { f: altoSalto ? '#FBEDEF' : '#EEF6EF', s: altoSalto ? ROJO : VERDE, sw: 1.8, rx: 2 })}
      ${T(C2 + 14, yS + 24, 'Riesgo de salto (3 meses)', { fs: 14, fw: 700 })}
      ${T(C2 + 14, yS + 64, fx.p(Dv.prob_salto_3m, 0), { fs: 34, fw: 700, ser: true, c: altoSalto ? ROJO : VERDE })}${T(C2 + 112, yS + 60, 'contra ' + fx.p(Dv.prob_salto_historica_3m, 0) + ' histórico', { fs: 12.5, c: GRIS })}
      ${T(C2 + 14, yS + 94, 'brecha · riesgo país · atraso · elecciones', { fs: 11.5, c: GRIS, it: true })}</g>`;
    ['brecha', 'embi_k', 'd_embi3_k', 'desalineo_tcr', 'eleccion_6m'].forEach(k => { if (posV[k]) g += curva(C1 + CW1, posV[k], C2, yS + 60, { c: ROJO, w: 0.9, da: '2 4', de: 'v-' + k, a: 'salto', mk: 'r', cl: 'sutil' }); });
    const AL = D.alternativas, yC = yS + hS + 26, hC = 56 + AL.length * 30;
    const NOMA = { dolares_invertidos: 'USD invertidos', dolares_en_cuenta: 'USD en cuenta', pesos_plazo_fijo: '$ plazo fijo', dolar_sintetico: 'Dólar sintético', pesos_fci_dinero: '$ FCI de dinero', pesos_en_cuenta: '$ en cuenta' };
    g += `<g class="nodo" data-id="carry" data-tip="${tipA('Qué rinde cada lugar, en USD, hasta ' + D.hasta, AL.map(a => [NOMA[a.instrumento] || a.instrumento, 'esperado ' + fx.p(a.esperado, 2) + ' · peor 5 % ' + fx.p(a.cvar5, 0)]), 'Peor 5 % = CVaR: el promedio de los peores escenarios.')}">
      ${R(C2, yC, CW2, hC, { f: '#fff', s: '#E3E0D8', rx: 2 })}${T(C2 + 14, yC + 22, 'Rinde en USD hasta ' + D.hasta.slice(5).split('-').reverse().join('/'), { fs: 14, fw: 700 })}
      ${T(C2 + 132, yC + 40, 'esperado', { fs: 11, c: VERDE, fw: 700 })}${T(C2 + 200, yC + 40, 'peor 5 %', { fs: 11, c: ROJO, fw: 700 })}
      ${AL.map((a, i) => { const y = yC + 62 + i * 30, z = C2 + 172, w1 = Math.max(Math.min(a.esperado * 1000, 40), -40), w2 = Math.max(a.cvar5 * 90, -50);
        return T(C2 + 14, y, NOMA[a.instrumento] || a.instrumento, { fs: 12.5 }) + `<line x1="${z}" y1="${y - 14}" x2="${z}" y2="${y + 6}" stroke="#CCC"/>` +
          R(w1 >= 0 ? z : z + w1, y - 12, Math.abs(w1), 7, { f: w1 >= 0 ? VERDE : ROJO }) + R(z + w2, y - 3, Math.abs(w2), 7, { f: '#E8A0A8' }) +
          T(C2 + CW2 - 8, y, fx.p(a.esperado, 1), { fs: 11.5, fw: 700, a: 'end', c: a.esperado >= 0 ? VERDE : ROJO }); }).join('')}</g>`;
    g += curva(C2 + CW2 / 2, yP + hP, C2 + CW2 / 2, yS, { c: TINTA, w: 1.2, de: 'pron', a: 'salto', mk: 't' });
    g += curva(C2 + CW2 / 2, yS + hS, C2 + CW2 / 2, yC, { c: TINTA, w: 1.2, de: 'salto', a: 'carry', mk: 't' });

    // ---------------------------------------------------------------- ③ reglas, escenario, estacionalidad
    const TIT = { R1: 'R1 · Cobrar en USD ≥ pagar en USD', R2: 'R2 · Mercadería ≥ deuda en USD', R3: 'R3 · Pesos cubiertos con dólares' };
    const regla = (r, y, h, nota) => {
      const cubP = r.id === 'R3' && modo === 'prop' ? (pr.caja_a_dolares + pr.futuro_a3) : r.id === 'R3' ? 0 : Math.abs(r.pasivo.usd);
      const a = Math.abs(r.activo.usd), mx = Math.max(a, Math.abs(r.pasivo.usd), cubP, 1), bwM = 210;
      const ok = r.id === 'R3' ? (modo === 'prop' || r.cumple) : r.cumple;
      return `<g class="nodo" data-id="${r.id}" data-tip="${tipA(TIT[r.id], [[r.activo.n, 'USD ' + fx.m(r.activo.usd)], [r.pasivo.n, 'USD ' + fx.m(r.pasivo.usd)], ['Holgura', 'USD ' + fx.m(r.holgura)]].concat(r.id === 'R3' ? [['Propuesta: caja a USD', 'USD ' + fx.m(pr.caja_a_dolares)], ['Propuesta: futuro A3', 'USD ' + fx.m(pr.futuro_a3)]] : []), r.id === 'R3' ? 'La devaluación le resta a la posición en pesos; con la propuesta se pasa la caja sobrante a dólares y el resto se cubre con dólar futuro.' : 'Calzado: lo que se debe en dólares está respaldado por algo que vale dólares; la devaluación no lo mueve.')}">
        ${R(C3, y, CW3, h, { f: ok ? '#F6FAF6' : '#FDF5F6', s: ok ? '#9CC7A4' : '#E5A3AD', sw: 1.2, rx: 3 })}${R(C3, y, 5, h, { f: ok ? VERDE : ROJO })}
        ${T(C3 + 12, y + 22, TIT[r.id], { fs: 14, fw: 700 })}${T(C3 + CW3 - 12, y + 22, ok ? '✓ cumple' : '✗ no cumple', { fs: 13, fw: 700, c: ok ? VERDE : ROJO, a: 'end' })}
        ${T(C3 + 12, y + 48, r.id === 'R3' ? 'En pesos' : 'Cubre', { fs: 12, c: GRIS })}${R(C3 + 82, y + 38, a / mx * bwM, 13, { f: r.id === 'R3' ? ORO : AZUL })}${T(C3 + 88 + a / mx * bwM, y + 49, fx.m(r.activo.usd), { fs: 12.5, fw: 700 })}
        ${T(C3 + 12, y + 72, r.id === 'R3' ? 'Cubierto' : 'Debe', { fs: 12, c: GRIS })}${R(C3 + 82, y + 62, cubP / mx * bwM, 13, { f: r.id === 'R3' ? VERDE : '#5B5B5B' })}${T(C3 + 88 + cubP / mx * bwM, y + 73, r.id === 'R3' ? fx.m(cubP) : fx.m(-Math.abs(r.pasivo.usd)), { fs: 12.5, fw: 700 })}
        ${lineas(C3 + 12, y + 96, nota, 56, { fs: 12, c: '#3D3D3D', it: true })}</g>`;
    };
    const yR1 = 82, yR2 = yR1 + 130, yR3 = yR2 + 130, hR = 116, hR3 = 132;
    g += regla(R1, yR1, hR, `holgura USD ${fx.m(R1.holgura)}: calzado, neutral a la devaluación`);
    g += regla(R2, yR2, hR, `holgura USD ${fx.m(R2.holgura)}: el stock respalda la deuda en dólares`);
    g += regla(R3, yR3, hR3, modo === 'prop' ? `aquí pega la devaluación · propuesta: caja ${fx.m(pr.caja_a_dolares)} a USD y futuro A3 por ${fx.m(pr.futuro_a3)}` : `aquí pega la devaluación: largo pesos, cada 10 % resta USD ${fx.m(pos * (1 - 1 / 1.1))}`);
    const yE = yR3 + hR3 + 24, hE = 150;
    g += `<g class="nodo" data-id="pos" data-tip="${tipA('Posición cambiaria del balance', [['Neta en pesos', 'USD ' + fx.m(pos)], ['Dólares monetarios netos', 'USD ' + fx.m(D.posicion.dolares_monetarios)], ['Mercadería (atada al dólar)', 'USD ' + fx.m(D.posicion.mercaderia)], ['Neta en dólares', 'USD ' + fx.m(D.posicion.neta_dolares)]].concat((D.sensibilidad || []).map(s => ['Devaluación ' + fx.p(s.devaluacion, 0), 'USD ' + fx.m(s.resultado_usd)])), 'Pesos fijos que no ganan interés: cheques de terceros, cuentas a cobrar en pesos, créditos fiscales y caja, menos deudas en pesos.')}">
      ${R(C3, yE, CW3, hE, { f: '#fff', s: '#E3E0D8', rx: 2 })}${T(C3 + 12, yE + 24, 'Escenario: devaluación ' + (dev >= 0 ? '+' : '') + nf(dev * 100) + ' %', { fs: 14, fw: 700 })}
      ${T(C3 + 12, yE + 52, 'Posición en pesos sin cubrir', { fs: 13 })}${T(C3 + CW3 - 12, yE + 52, 'USD ' + fx.m(sinCub), { fs: 15, fw: 700, a: 'end', c: col(-sinCub) })}
      ${T(C3 + 12, yE + 78, 'Con la propuesta', { fs: 13 })}${T(C3 + CW3 - 12, yE + 78, 'USD ' + fx.m(conCub), { fs: 15, fw: 700, a: 'end', c: col(-conCub) })}
      ${T(C3 + 12, yE + 104, 'ROIC no repetible por esto: ' + fx.pp(ppDe(sinCub / 1e6), 2) + ' → ' + fx.pp(ppDe(conCub / 1e6), 2), { fs: 13, fw: 700 })}
      ${lineas(C3 + 12, yE + 126, 'Con cobertura se paga la prima del futuro (' + fx.p(fs - 1, 1) + ') y se corta la cola. Mové el escenario arriba.', 58, { fs: 11.5, c: GRIS, it: true })}</g>`;
    g += curva(C3 + CW3 / 2, yR3 + hR3, C3 + CW3 / 2, yE, { c: ORO, w: 1.4, de: 'R3', a: 'pos', mk: 'o' });
    const HP = D.historia_posicion || [];
    const yHi = yE + hE + 24, hHi = 182;
    if (HP.length) {
      const mx = Math.max(...HP.map(h => Math.abs(h.pesos_neta)), 1), bw = (CW3 - 40) / HP.length, z = yHi + 40 + (hHi - 76) / 2;
      g += `<g class="nodo" data-id="hist" data-tip="${tipA('La posición en pesos cambia con la estación', HP.map(h => [h.fecha, 'USD ' + fx.m(h.pesos_neta)]), 'Marzo: corta en pesos (la devaluación suma). Junio: larga por los cheques de la cosecha. Por eso se mide todas las semanas.')}">
        ${R(C3, yHi, CW3, hHi, { f: '#FBFAF7', s: '#E3E0D8', rx: 2 })}${T(C3 + 12, yHi + 24, 'Posición en pesos en el año (estacional)', { fs: 14, fw: 700 })}
        <line x1="${C3 + 16}" y1="${z}" x2="${C3 + CW3 - 16}" y2="${z}" stroke="#888"/>
        ${HP.map((h, i) => { const v = h.pesos_neta / mx * ((hHi - 76) / 2 - 4), x = C3 + 24 + i * bw, bwi = bw - 22;
          return R(x, v >= 0 ? z - v : z, bwi, Math.abs(v), { f: v >= 0 ? ROJO : VERDE }) + T(x + bwi / 2, v >= 0 ? z - v - 5 : z - v + 15, fx.m(h.pesos_neta, 1), { fs: 11.5, fw: 700, a: 'middle' }) +
            T(x + bwi / 2, yHi + hHi - 10, ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'][+h.fecha.slice(5, 7) - 1] + '-' + h.fecha.slice(2, 4), { fs: 11.5, c: GRIS, a: 'middle' }); }).join('')}</g>`;
      g += curva(C3 + CW3 / 2, yE + hE, C3 + CW3 / 2, yHi, { c: '#B5B5B5', w: 1, da: '3 3', de: 'pos', a: 'hist', mk: 'g' });
    }
    g += curva(C2 + CW2, yP + 120, C3, yR3 + 60, { c: ROJO, w: 2.6, de: 'pron', a: 'R3', mk: 'r' });
    g += curva(C2 + CW2, yP + 40, C3, yR1 + 58, { c: '#B5B5B5', w: 1.1, da: '4 4', de: 'pron', a: 'R1', mk: 'g', cl: 'sutil' });
    g += curva(C2 + CW2, yP + 80, C3, yR2 + 58, { c: '#B5B5B5', w: 1.1, da: '4 4', de: 'pron', a: 'R2', mk: 'g', cl: 'sutil' });

    // ---------------------------------------------------------------- ④ decisión
    const RP = D.reparto, opt = OP.optimo;
    const dec = [
      { id: 'd1', t: 'Reservar pesos 15 días', v: 'USD ' + fx.m(RP.reservado_pesos_pico_15d_usd), d: 'sueldos, cargas, impuestos y gastos: en un FCI de dinero (T+0)', c: ORO,
        tip: [['Pico de 15 días', 'USD ' + fx.m(RP.reservado_pesos_pico_15d_usd)]] },
      { id: 'd2', t: 'Caja sobrante a dólares', v: 'USD ' + fx.m(pr.caja_a_dolares), d: `invertidos a 48 h · cuesta ${fx.m(opt.costo_usd, 3)} · mejora esperada ${fx.m(OP.mejora_esperada_usd, 3)}`, c: AZUL,
        tip: [['Monto', 'USD ' + fx.m(pr.caja_a_dolares)], ['Costo (spread + débitos y créditos)', 'USD ' + fx.m(opt.costo_usd, 3)], ['Mejora esperada', 'USD ' + fx.m(OP.mejora_esperada_usd, 3)], ['Peor 5 % evitado', 'USD ' + fx.m(OP.mejora_en_el_peor_5pct_usd, 3)]] },
      { id: 'd3', t: 'Cubrir con dólar futuro A3', v: 'USD ' + fx.m(pr.futuro_a3), d: `peor 5 %: ${fx.m(pr.cola_sin_cubrir)} → ${fx.m(pr.cola_cubierta)} · comisión ${fx.m(pr.comision, 3)}`, c: VERDE,
        tip: [['Monto', 'USD ' + fx.m(pr.futuro_a3)], ['Peor 5 % sin cubrir', 'USD ' + fx.m(pr.cola_sin_cubrir)], ['Peor 5 % cubierto', 'USD ' + fx.m(pr.cola_cubierta)], ['Comisión', 'USD ' + fx.m(pr.comision, 3)], ['Garantía inmovilizada', 'USD ' + fx.m(pr.garantia)]] },
      { id: 'd4', t: 'Colchón líquido', v: 'USD ' + fx.m(RP.colchon_liquido_por_error_de_proyeccion_usd), d: 'por el error de la proyección de caja: en algo que se rescate en el día', c: GRIS,
        tip: [['Colchón', 'USD ' + fx.m(RP.colchon_liquido_por_error_de_proyeccion_usd)]] },
      { id: 'd5', t: 'Sostener R1 y R2', v: '✓ calzado', d: 'cobrar en USD lo que se compra en USD; stock ≥ deuda en USD', c: TINTA,
        tip: [['Holgura R1', 'USD ' + fx.m(R1.holgura)], ['Holgura R2', 'USD ' + fx.m(R2.holgura)]] },
    ];
    const yD0 = 82, hD = 118, dD = 134, posD = {};
    dec.forEach((d, i) => {
      const y = yD0 + i * dD; posD[d.id] = y + hD / 2;
      g += `<g class="nodo" data-id="${d.id}" data-tip="${tipA(d.t, d.tip)}">${R(C4, y, CW4, hD, { f: '#fff', s: '#DDD8CC', sw: 1, rx: 3 })}${R(C4, y, 5, hD, { f: d.c })}
        ${T(C4 + 16, y + 22, d.t, { fs: 14, fw: 700, c: d.c })}${T(C4 + 16, y + 56, d.v, { fs: 26, fw: 700, ser: true })}
        ${lineas(C4 + 16, y + 80, d.d, 35, { fs: 12, c: '#555' })}</g>`;
    });
    g += curva(C3 + CW3, yR3 + 50, C4, posD.d2, { c: AZUL, w: 2.4, de: 'R3', a: 'd2', mk: 'a' });
    g += curva(C3 + CW3, yR3 + 90, C4, posD.d3, { c: VERDE, w: 2.4, de: 'R3', a: 'd3', mk: 'v' });
    g += curva(C3 + CW3, yR1 + 58, C4, posD.d5 - 20, { c: '#B5B5B5', w: 1.1, da: '4 4', de: 'R1', a: 'd5', mk: 'g', cl: 'sutil' });
    g += curva(C3 + CW3, yR2 + 58, C4, posD.d5, { c: '#B5B5B5', w: 1.1, da: '4 4', de: 'R2', a: 'd5', mk: 'g', cl: 'sutil' });
    g += curva(C3 + CW3, yE + 60, C4, posD.d1, { c: ORO, w: 1.1, da: '4 4', de: 'pos', a: 'd1', mk: 'o', cl: 'sutil' });

    // ---------------------------------------------------------------- ⑤ resultado
    const yRes = 82, hRes = 380, sc = v => Math.max(Math.min(v * 1500, 92), -92);
    const filasR = [['Repetible', X.repetible, AZUL], ['No repetible', X.no_repetible, ORO], ['ROIC total', X.total, TINTA]];
    g += `<g class="nodo" data-id="res" data-tip="${tipA('ROIC de 12 meses', [['Repetible hoy → propuesta', fx.p(H.repetible, 2) + ' → ' + fx.p(P.repetible, 2)], ['No repetible', fx.p(H.no_repetible, 2) + ' → ' + fx.p(P.no_repetible, 2)], ['Total', fx.p(H.total, 2) + ' → ' + fx.p(P.total, 2)], ['WACC', fx.p(RO.wacc, 2)], ['EVA', fx.M(H.eva) + ' → ' + fx.M(P.eva)]], 'Propuesta estimada: bonificaciones a la meta y posición en pesos cubierta. Ver supuestos.')}">
      ${R(C5, yRes, CW5, hRes, { f: '#fff', s: TINTA, sw: 2.2, rx: 2 })}${T(C5 + 12, yRes + 24, modo === 'hoy' ? 'Hoy (12 meses)' : 'Con la propuesta', { fs: 14, fw: 700 })}
      ${filasR.map(([n, v, cc], i) => { const y = yRes + 54 + i * 84, z = C5 + CW5 / 2, w = sc(v), wz = z + sc(RO.wacc);
        return T(C5 + 12, y, n, { fs: 13, fw: 600 }) + T(C5 + 12, y + 30, fx.p(v, 2), { fs: 26, fw: 700, ser: true, c: v >= RO.wacc ? VERDE : v >= 0 ? TINTA : ROJO }) +
          `<line x1="${z}" y1="${y + 40}" x2="${z}" y2="${y + 62}" stroke="#AAA"/>` + R(w >= 0 ? z : z + w, y + 44, Math.abs(w), 14, { f: v < 0 ? ROJO : cc }) +
          `<line x1="${wz}" y1="${y + 38}" x2="${wz}" y2="${y + 64}" stroke="${TINTA}" stroke-width="1.4" stroke-dasharray="3 2"/>`; }).join('')}
      ${T(C5 + CW5 / 2 + sc(RO.wacc) - 4, yRes + 44, 'WACC ' + fx.p(RO.wacc, 2), { fs: 11, fw: 700, a: 'end' })}
      <line x1="${C5 + 12}" y1="${yRes + 306}" x2="${C5 + CW5 - 12}" y2="${yRes + 306}" stroke="#DDD"/>
      ${T(C5 + 12, yRes + 328, 'EVA (12 meses)', { fs: 13, fw: 700 })}${T(C5 + 12, yRes + 362, 'USD ' + fx.M(X.eva), { fs: 26, fw: 700, ser: true, c: X.eva >= 0 ? VERDE : ROJO })}</g>`;
    const yPal = yRes + hRes + 30, hPal = 210;
    g += `<g class="nodo" data-id="pal" data-tip="${tipA('Palanca del repetible (meta)', [['Bonificaciones de proveedores', RO.supuestos_propuesta.bonificaciones]], 'El repetible no se arregla con la caja: sale del negocio (bonificaciones, cobro, stock, margen).')}">
      ${R(C5, yPal, CW5, hPal, { f: '#F6FAF6', s: '#9CC7A4', sw: 1.2, rx: 3 })}${R(C5, yPal, 5, hPal, { f: VERDE })}${lineas(C5 + 12, yPal + 24, 'El EVA positivo sale del negocio', 22, { fs: 14, fw: 700, c: VERDE }, 17)}
      ${lineas(C5 + 12, yPal + 70, 'Bonificaciones a 6,5 % de la venta de insumos:', 26, { fs: 12.5 })}
      ${T(C5 + 12, yPal + 112, fx.pp(P.repetible - H.repetible, 2), { fs: 24, fw: 700, ser: true, c: VERDE })}${T(C5 + 108, yPal + 110, 'de ROIC', { fs: 12, c: GRIS })}
      ${lineas(C5 + 12, yPal + 138, 'La caja suma ' + fx.pp(P.causas_norep['Intereses en pesos'].pp - H.causas_norep['Intereses en pesos'].pp, 2) + ' y la cobertura evita ' + fx.pp(P.causas_norep['Remedición en pesos'].pp - H.causas_norep['Remedición en pesos'].pp, 2) + ' de remedición (no repetible).', 27, { fs: 11.5, c: '#444' })}</g>`;
    g += curva(C4 + CW4, posD.d2, C5, yRes + 140, { c: AZUL, w: 2, de: 'd2', a: 'res', mk: 'a' });
    g += curva(C4 + CW4, posD.d3, C5, yRes + 160, { c: VERDE, w: 2, de: 'd3', a: 'res', mk: 'v' });
    g += curva(C5 + CW5 / 2, yPal, C5 + CW5 / 2, yRes + hRes, { c: VERDE, w: 1.8, da: '4 3', de: 'pal', a: 'res', mk: 'v' });
    // leyenda
    const yL = Hh - 22;
    g += `<line x1="16" y1="${yL - 18}" x2="${W - 16}" y2="${yL - 18}" stroke="#E6E2D8"/>` +
      `<line x1="20" y1="${yL}" x2="60" y2="${yL}" stroke="${AZUL}" stroke-width="5"/>` + T(68, yL + 5, 'línea llena: flujo del modelo (grosor = peso)', { fs: 12.5 }) +
      `<line x1="400" y1="${yL}" x2="440" y2="${yL}" stroke="${GRIS}" stroke-width="1.6" stroke-dasharray="4 4"/>` + T(448, yL + 5, 'línea de puntos: razonamiento o relación (no es plata)', { fs: 12.5 }) +
      R(820, yL - 8, 16, 16, { f: '#EEF6EF', s: VERDE }) + T(842, yL + 5, 'cumple', { fs: 12.5 }) + R(910, yL - 8, 16, 16, { f: '#FBEDEF', s: ROJO }) + T(932, yL + 5, 'no cumple / riesgo', { fs: 12.5 }) +
      T(W - 20, yL + 5, 'Pasá el mouse por una caja: se encienden sus conexiones y sus números', { fs: 12.5, c: GRIS, it: true, a: 'end' });
    const svg1 = `<div class="mp-scroll"><svg class="mp-svg" viewBox="0 0 ${W} ${Hh}" xmlns="http://www.w3.org/2000/svg">${defs}${g}</svg></div>`;

    // ================================================================== árbol del ROIC con la macro
    // Repetibles (izquierda) → ROIC (centro) ← no repetibles ← macro (derecha): ninguna flecha cruza una caja.
    const W2 = 1600, H2 = 690;
    let g2 = '';
    const NR = Object.keys(X.causas_norep), RP2 = Object.keys(X.causas_rep);
    const CORR = D.macro_correlaciones, VN = D.macro_nombres, MU = D.macro_ultimo_ejercicio;
    const MV = ['devaluacion', 'inflacion', 'tcr', 'badlar', 'tasa_real', 'embi', 'fed', 'brecha', 'emae_agro', 'cosecha_var', 'soja_var'];
    const A1 = 16, AW1 = 360, A2 = A1 + AW1 + 60, AW2 = 210, A3 = A2 + AW2 + 60, AW3 = 400, A4 = A3 + AW3 + 150, AW4 = W2 - 16 - (A3 + AW3 + 150);
    const cab2 = (x, w, t, sub) => `<line x1="${x}" y1="10" x2="${x + w}" y2="10" stroke="${TINTA}" stroke-width="2"/>` + T(x, 32, t, { fs: 16, fw: 700, ser: true }) + T(x, 50, sub, { fs: 12, c: GRIS, it: true });
    g2 += cab2(A1, AW1, 'Repetible: el negocio', 'aporte al ROIC en puntos, por causa') + cab2(A2, AW2, 'ROIC y EVA', modo === 'hoy' ? '12 meses · hoy' : '12 meses · propuesta') +
      cab2(A3, AW3, 'No repetible: la macro', 'aporte al ROIC en puntos, por renta') + cab2(A4, AW4, 'Variables de la macro', 'último ejercicio cerrado (' + MU.ejercicio + ')');
    const caja = (x, y, w, h, nombre, v, h0, p0, tipo, id, tip, alt) => {
      const cambia = Math.abs(p0 - h0) > 1e-6, otra = modo === 'hoy' ? p0 : h0;
      const mx = tipo === 'rep' ? mxR : mxN, zb = x + w - 150, bwM = 120, bw = Math.abs(v) / mx * bwM;
      return `<g class="nodo" data-id="${id}" data-tip="${tip}">${R(x, y, w, h, { f: tipo === 'rep' && cambia ? '#F6FAF6' : '#fff', s: '#DDD8CC', sw: 1, rx: 3 })}${R(x, y, 5, h, { f: v < 0 ? ROJO : tipo === 'rep' ? (cambia ? VERDE : AZUL) : VERDE })}
        ${T(x + 16, y + 22, nombre, { fs: 14, fw: 700 })}${T(x + 16, y + 54, fx.pp(v), { fs: 26, fw: 700, ser: true, c: v < 0 ? ROJO : tipo === 'rep' ? AZUL : VERDE })}
        ${T(x + 16, y + 76, cambia ? (modo === 'hoy' ? 'con la propuesta: ' : 'hoy: ') + fx.pp(otra) : alt, { fs: 12, c: cambia ? (tipo === 'rep' ? VERDE : '#555') : GRIS })}
        <line x1="${zb + (v < 0 ? bwM : 0)}" y1="${y + 34}" x2="${zb + (v < 0 ? bwM : 0)}" y2="${y + 66}" stroke="#AAA"/>
        ${R(v < 0 ? zb + bwM - bw : zb, y + 42, bw, 16, { f: v < 0 ? ROJO : tipo === 'rep' ? AZUL : VERDE })}</g>`;
    };
    const mxR = Math.max(...RP2.map(c => Math.max(Math.abs(H.causas_rep[c].pp), Math.abs(P.causas_rep[c].pp))), 0.005);
    const mxN = Math.max(...NR.map(c => Math.max(Math.abs(H.causas_norep[c].pp), Math.abs(P.causas_norep[c].pp))), 0.005);
    const hB = 92, dB = 112, yB0 = 70;
    RP2.forEach((c, i) => {
      const y = yB0 + i * dB, h0 = H.causas_rep[c].pp, p0 = P.causas_rep[c].pp;
      g2 += caja(A1, y, AW1, hB, CORTO[c] || c, X.causas_rep[c].pp, h0, p0, 'rep', 'r-' + i,
        tipA(CORTO[c] || c, [['Hoy', fx.pp(h0) + ' · ' + fx.p(H.causas_rep[c].pct_venta, 2) + ' de la venta'], ['Con la propuesta', fx.pp(p0)]], Math.abs(p0 - h0) > 1e-6 ? RO.supuestos_propuesta.bonificaciones : 'Sin cambio en la propuesta.'), 'igual en la propuesta');
      g2 += curva(A1 + AW1, y + hB / 2, A2, yB0 + 60 + i * 12, { c: AZUL2, w: 1.2, de: 'r-' + i, a: 'tot', mk: 'a' });
    });
    NR.forEach((c, i) => {
      const y = yB0 + i * dB, h0 = H.causas_norep[c].pp, p0 = P.causas_norep[c].pp;
      g2 += caja(A3, y, AW3, hB, CORTO[c] || c, X.causas_norep[c].pp, h0, p0, 'norep', 'n-' + i,
        tipA(CORTO[c] || c, [['Hoy (12 meses)', fx.pp(h0) + ' · USD ' + fx.M(H.causas_norep[c].musd) + ' antes de impuesto'], ['Con la propuesta', fx.pp(p0) + ' · USD ' + fx.M(P.causas_norep[c].musd)], ['% de la venta hoy', fx.p(H.causas_norep[c].pct_venta, 2)]].concat(MV.filter(k => CORR[c] && CORR[c][k] != null && Math.abs(CORR[c][k]) >= 0.4).map(k => ['se mueve con ' + (VN[k] || k), 'r = ' + nf(CORR[c][k], 2)]))), 'igual en la propuesta');
      g2 += curva(A3, y + hB / 2, A2 + AW2, yB0 + 200 + i * 12, { c: '#B5AD9A', w: 1.2, de: 'n-' + i, a: 'tot', mk: 'g' });
    });
    const posM = {}, dM = 54;
    MV.forEach((k, i) => {
      const y = yB0 + i * dM; posM[k] = y + 22; const v = MU[k];
      const val = k === 'embi' ? nf(v) + ' pb' : v == null ? 's/d' : fx.p(v, 1);
      g2 += `<g class="nodo" data-id="m-${k}" data-tip="${tipA(VN[k] || k, [['Último ejercicio', val]].concat(NR.filter(c => CORR[c] && CORR[c][k] != null).map(c => [CORTO[c] || c, 'r = ' + nf(CORR[c][k], 2)])), 'Correlación entre la variable y la renta (en % de la venta) en 13 ejercicios: una pista, no una ley.')}">
        ${R(A4, y, AW4, 44, { f: 'transparent' })}<line x1="${A4}" y1="${y + 47}" x2="${A4 + AW4}" y2="${y + 47}" stroke="#ECE8DF"/>${T(A4 + 12, y + 19, VN[k] || k, { fs: 13, fw: 600 })}${T(A4 + 12, y + 36, val, { fs: 12, c: GRIS })}</g>`;
    });
    NR.forEach((c, i) => {
      const y = yB0 + i * dB + hB / 2;
      MV.forEach(k => { const r = CORR[c] && CORR[c][k]; if (r != null && Math.abs(r) >= 0.4) g2 += curva(A4, posM[k], A3 + AW3, y, { c: r > 0 ? AZUL : ORO, w: 0.6 + Math.abs(r) * 3.2, da: '3 3', de: 'm-' + k, a: 'n-' + i, mk: r > 0 ? 'a' : 'o', cl: Math.abs(r) >= 0.6 ? '' : 'sutil' }); });
    });
    const yT = 70, hT = 520;
    g2 += `<g class="nodo" data-id="tot" data-tip="${tipA('ROIC = repetible + no repetible', [['Repetible', fx.p(X.repetible, 2)], ['No repetible', fx.p(X.no_repetible, 2)], ['Total', fx.p(X.total, 2)], ['WACC', fx.p(RO.wacc, 2)], ['EVA', 'USD ' + fx.M(X.eva)]], 'Aporte de cada causa = (1 − 35 %) × causa antes de impuesto ÷ capital (' + nf(RO.K, 1) + ' M).')}">
      ${R(A2, yT, AW2, hT, { f: '#fff', s: TINTA, sw: 2.2, rx: 2 })}
      ${T(A2 + 14, yT + 28, 'Repetible', { fs: 13 })}${T(A2 + 14, yT + 62, fx.p(X.repetible, 2), { fs: 30, fw: 700, ser: true, c: X.repetible >= RO.wacc ? VERDE : AZUL })}
      ${T(A2 + 14, yT + 104, '+ No repetible', { fs: 13 })}${T(A2 + 14, yT + 138, fx.p(X.no_repetible, 2), { fs: 30, fw: 700, ser: true, c: X.no_repetible < 0 ? ROJO : VERDE })}
      <line x1="${A2 + 14}" y1="${yT + 160}" x2="${A2 + AW2 - 14}" y2="${yT + 160}" stroke="${TINTA}" stroke-width="1.4"/>
      ${T(A2 + 14, yT + 188, '= ROIC', { fs: 13, fw: 700 })}${T(A2 + 14, yT + 226, fx.p(X.total, 2), { fs: 36, fw: 700, ser: true, c: X.total >= RO.wacc ? VERDE : ROJO })}
      ${T(A2 + 14, yT + 262, '− WACC ' + fx.p(RO.wacc, 2), { fs: 13, c: GRIS })}
      <line x1="${A2 + 14}" y1="${yT + 280}" x2="${A2 + AW2 - 14}" y2="${yT + 280}" stroke="#DDD"/>
      ${T(A2 + 14, yT + 308, 'EVA (12 meses)', { fs: 13, fw: 700 })}${T(A2 + 14, yT + 344, 'USD ' + fx.M(X.eva), { fs: 28, fw: 700, ser: true, c: X.eva >= 0 ? VERDE : ROJO })}
      ${T(A2 + 14, yT + 372, 'repetible: USD ' + fx.M(X.eva_repetible), { fs: 12.5, c: GRIS })}
      <line x1="${A2 + 14}" y1="${yT + 392}" x2="${A2 + AW2 - 14}" y2="${yT + 392}" stroke="#DDD"/>
      ${T(A2 + 14, yT + 418, modo === 'hoy' ? 'Con la propuesta' : 'Hoy', { fs: 13, fw: 700, c: modo === 'hoy' ? VERDE : '#555' })}
      ${T(A2 + 14, yT + 444, 'ROIC ' + fx.p((modo === 'hoy' ? P : H).total, 2), { fs: 14 })}${T(A2 + 14, yT + 468, 'EVA USD ' + fx.M((modo === 'hoy' ? P : H).eva), { fs: 14, fw: 700, c: (modo === 'hoy' ? P : H).eva >= 0 ? VERDE : ROJO })}
      ${T(A2 + 14, yT + 496, 'cambiá con «Hoy / Propuesta»', { fs: 11.5, c: GRIS, it: true })}</g>`;
    g2 += T(16, H2 - 14, 'Líneas de puntos: correlación de 13 ejercicios entre la variable y la renta (azul: se mueven juntas; dorado: en contra); grosor = fuerza. Se ven las de |r| ≥ 0,6; las de 0,4 a 0,6 aparecen al pasar el mouse.', { fs: 12, c: GRIS, it: true });
    const svg2 = `<div class="mp-scroll"><svg class="mp-svg" viewBox="0 0 ${W2} ${H2}" xmlns="http://www.w3.org/2000/svg">${defs}${g2}</svg></div>`;

    // ================================================================== conclusión redactada
    const conc = `<div class="mp-conc"><h4>Qué aconseja el modelo y por qué</h4>
      <p><b>La regla general.</b> DESAB vende y compra en dólares, pero cobra y paga en pesos. Para que la macro no le saque valor, el balance tiene que estar calzado: lo que se debe en dólares a proveedores se respalda con lo que nos deben en dólares (R1), la deuda financiera en dólares con mercadería que vale dólares (R2), y la plata que queda en pesos se cubre con dólares en la medida en que el pronóstico de devaluación y su riesgo de salto lo justifiquen (R3).</p>
      <ol>
        <li><b>R1 y R2 se cumplen hoy</b> (holguras de USD ${fx.m(R1.holgura)} y ${fx.m(R2.holgura)}): ese tramo del balance es neutral a la devaluación y hay que sostenerlo al comprar y al vender.</li>
        <li><b>R3 no se cumple</b>: DESAB está larga en pesos por USD ${fx.m(pos)} (cheques de terceros, cuentas a cobrar en pesos, créditos fiscales y caja), pesos que no ganan interés. Con una devaluación esperada de ${fx.p(Dv.media_3m_combinada, 1)} a 3 meses y un riesgo de salto de ${fx.p(Dv.prob_salto_3m, 0)} (contra ${fx.p(Dv.prob_salto_historica_3m, 0)} histórico), tener pesos rinde menos que tener dólares y con una cola mucho peor.</li>
        <li><b>La decisión</b>: reservar en pesos sólo el pico de 15 días (USD ${fx.m(RP.reservado_pesos_pico_15d_usd)}), pasar la caja sobrante a dólares invertidos (USD ${fx.m(pr.caja_a_dolares)}) y cubrir con dólar futuro lo que sigue en pesos (USD ${fx.m(pr.futuro_a3)}). La cobertura no cambia el resultado esperado —el futuro ya cobra la devaluación— pero corta el peor 5 % de USD ${fx.m(pr.cola_sin_cubrir)} a ${fx.m(pr.cola_cubierta)} por USD ${fx.m(pr.comision, 3)} de comisión.</li>
        <li><b>El resultado</b>: con la posición calzada, el ROIC no repetible deja de restar (${fx.p(H.no_repetible, 2)} → ${fx.p(P.no_repetible, 2)}). Pero el EVA positivo no sale de la caja: el ROIC repetible (${fx.p(H.repetible, 2)}) está debajo del WACC (${fx.p(RO.wacc, 2)}). Recién con las bonificaciones de proveedores en la meta (${fx.pp(P.repetible - H.repetible, 2)}) el repetible pasa a ${fx.p(P.repetible, 2)} y el EVA a USD ${fx.M(P.eva)} por año.</li>
        <li><b>Cuándo cambia el consejo</b>: si el riesgo de salto baja de su promedio histórico y la tasa en pesos supera con holgura a la devaluación esperada, el modelo vuelve a recomendar pesos a tasa para la caja; en marzo, cuando DESAB queda corta en pesos, la cobertura se desarma. Se recalcula todos los días.</li>
      </ol>
      <p class="mp-sup"><b>Supuestos de la propuesta (estimación, no medición):</b> ${esc(RO.supuestos_propuesta.bonificaciones)} ${esc(RO.supuestos_propuesta.remedicion)} ${esc(RO.supuestos_propuesta.caja)} ${esc(RO.supuestos_propuesta.resto)}</p></div>`;

    return tesis + barra + `<section class="mp-sec"><h3>El modelo, de las variables a la decisión</h3><p class="baj">Cada caja tiene sus números; las líneas llenas son el flujo del modelo y su grosor es el peso; las de puntos, el razonamiento que las une.</p>${svg1}</section>` +
      conc + `<section class="mp-sec"><h3>El ROIC, abierto en repetible y no repetible, con la macro que lo mueve</h3><p class="baj">Cada causa en puntos de ROIC de los 12 meses, hoy y con la propuesta; a la izquierda, las variables de la macro que acompañan a cada renta no repetible.</p>${svg2}</section>` +
      `<p class="nota" style="margin-top:14px">Datos: balance de Clarion al ${D.hoy}, pronóstico y optimización de <a href="#/posicion-optima">Posición financiera óptima</a>, ROIC de <a href="#/porque-roic">Por qué cambia el ROIC</a>. Calculado ${D.generado.replace('T', ' ')}.</p>`;
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['modelo-posicion', 'Modelo de posición financiera', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Plan de valor', [['modelo-posicion', 'Modelo de posición financiera']]]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Caja', [['modelo-posicion', 'Modelo de posición financiera']]]);
})();
