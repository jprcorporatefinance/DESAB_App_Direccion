/* Tablero de la Dirección · Flujograma de la app (02/12/2026)
   Cómo se relaciona cada menú y cómo se navega de uno a otro, dibujado DESDE EL REGISTRO: lee el menú ya armado
   (window.TABLERO.grupos, que incluye GRUPOS de app.js y todo window.MENU_EXTRA) y busca los drill entre pantallas
   leyendo el código de cada script del Tablero (enlaces «#/ruta»). Una pantalla nueva aparece sola, con sus drill.
   - Flecha llena: la secuencia principal del relato (Síntesis → 1 Qué pasó → … → 6 Gobierno → Manual).
   - Flecha de puntos: drill cruzado (una pantalla tiene un enlace que lleva a otra).
   - Cada palabra lleva a su pantalla; al pasar el mouse, qué responde, de dónde viene y a dónde lleva.
   Registro: window.RUTAS_EXTRA; el menú lo pone primero en «Manual › Cómo se navega» (app.js). */
(function () {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  // la pregunta que une cada parte con la siguiente (flecha llena entre bandas)
  const PUENTE = { '': '¿qué pasó?', 'g-paso': '¿por qué pasó?', 'g-porque': '¿qué va a pasar?', 'g-prevemos': '¿qué hacemos?',
    'g-prescribimos': '¿se cumple?', 'g-control': '¿quién responde?', 'g-gobierno': '¿cómo se lee?' };

  // qué responde cada pantalla propia del Tablero (las de la plataforma toman la primera línea del índice del buscador)
  const RESPONDE = {
    'sintesis': '¿Cómo está DESAB en siete indicadores: valor, margen, días, flujos, deuda, quiebra y riesgo?',
    '': '¿Cuál es la tesis del mes, en una página?', 'pentagono': '¿Cómo están los cinco vértices del valor?',
    'spread': '¿El ROIC supera al WACC? ¿Cuánto EVA deja el spread?', 'plataforma': '¿Qué es la plataforma y qué encontró?',
    'presentacion': '¿Cuál es la situación y qué proponemos, en láminas?',
    'roic': '¿Cuánto rinde el capital sin las rentas macro, ejercicio por ejercicio?', 'resultados': '¿Cuánto ganó DESAB y en qué rubros?',
    'tradicional': '¿Cómo se ven los indicadores clásicos (liquidez, endeudamiento, rentabilidad)?',
    'liquidez-roic': '¿Por qué es más líquida y a la vez menos rentable?', 'capital-empleado': '¿Cuánto capital usa y quién lo financia?',
    'formacion-valor': '¿El ROE supera al costo del capital propio? ¿De qué fuentes sale?',
    'crecimiento-valor': 'Crecimiento y valor: venta, RONIC y WACC', 'limites-deuda': '¿Cuánto le prestan los bancos y cuánto queda libre?',
    'flujos': '¿Cuánto flujo generó para la firma, la deuda y los dueños?', 'bienes': '¿Qué bienes de uso hay y cómo se amortizan?',
    'plan-valor': '¿Cuánto vale DESAB (APV) y qué tan solvente es?',
    'porque-roic': '¿Qué causas movieron el ROIC de un ejercicio al otro?', 'plan-eva': '¿Qué causas separan al ROIC del EVA positivo?',
    'negocios': 'EVA de cada negocio', 'plan-unidades': '¿Cómo rinde cada unidad de negocio?',
    'costo-capital': '¿Qué tasa cuesta el capital y por qué rinde poco?',
    'territorio': '¿Qué regiones y localidades crean valor?', 'mapa': '¿Cómo se reparte el valor por zona?',
    'mapa-plazas': '¿Dónde están las plazas, los clientes y el mercado?', 'pagos-proveedores': '¿Se pagó bien o mal a los proveedores?',
    'plan-presupuesto': '¿Cuál es el presupuesto óptimo del EJ27 y cómo va?', 'presupuesto': '¿Qué dice el presupuesto del Tablero?',
    'vivo-presupuesto': '¿Qué pasa si cambio los impulsores del presupuesto?', 'motor-venta': '¿Qué venta presupuestamos, editable?',
    'motor-estados': '¿Cómo quedan los tres estados proyectados?', 'motor-caja': '¿Qué caja deja la proyección integrada?',
    'motor-escenarios': '¿Qué palanca mueve más el resultado proyectado?',
    'caja': '¿Cuánta caja hay hoy y cuánta habrá en los próximos días?', 'plan-caja': '¿Cómo se ve la caja en varias escalas de tiempo?',
    'vivo-caja': '¿Qué caja deja cada escenario y qué la mueve?', 'vivo-flujo': '¿Cómo se mueven los bancos día por día?',
    'caja-unidades': '¿Cuánta caja pide cada unidad? ¿Hay que financiar el faltante?',
    'cobertura-vencimientos': '¿Alcanzan los fondos para cada vencimiento?', 'posicion-oficial': '¿Cuál es la posición financiera oficial?',
    'trilema': '¿Crecer, rendir o ser solvente: qué se puede a la vez?', 'merton': '¿Qué probabilidad de quiebra tiene?',
    'plan': '¿Cuál es el plan de valor y qué falta?', 'agregar-valor': '¿Cómo DESAB puede agregar valor, palanca por palanca?',
    'palancas': '¿Qué palanca del ROIC mover y cuánto vale?', 'financiamiento-cero': '¿Se puede financiar la necesidad a tasa 0?',
    'posicion-optima': '¿Convenía estar en pesos o en dólares?', 'modelo-posicion': '¿Qué posición financiera conviene hoy?',
    'mellizo': '¿Cómo funciona el mellizo digital?', 'mellizo-bandeja': '¿Qué decisiones esperan respuesta?',
    'mellizo-plantel': '¿Qué agentes hay y qué hace cada uno?', 'mellizo-corridas': '¿Qué se preguntó antes?',
    'mellizo-directorio': '¿Qué temas van al Directorio?', 'consultas-cfo': '¿Qué le preguntaron al CFO y qué respondió?',
    'neurosimbolica': '¿Qué dice el libro aplicado a DESAB?', 'logic-lm': '¿Qué reglas de decisión se cumplen y cuáles no?',
    'seguimiento': '¿El plan óptimo se cumple día por día?', 'cierre': '¿En qué estado está el cierre del mes?',
    'eecc': '¿Qué dicen los estados contables RT 54?', 'verificador': '¿Las cifras pasaron el control de calidad?',
    'organizacion': '¿Quién decide qué y cómo está organizada DESAB?', 'glosario-escalas': '¿Cómo se leen las escalas (Z″, Merton, BRE)?',
    'manual': '¿Cómo entra la macro en el balance, el resultado y el valor?', 'flujograma': '¿Cómo se relacionan los menús y cómo se navega?'
  };
  const PROCESO = 'Paso del proceso de cierre contable e impositivo';

  // ---- drill: se leen los scripts del Tablero y se buscan los «#/ruta» de cada pantalla
  let DRILL = null;
  async function leerDrill(rutasValidas) {
    if (DRILL) return DRILL;
    const srcs = [...document.scripts].map(s => s.getAttribute('src') || '').filter(s => s.startsWith('/pentagono/web/') && !/etiquetas|graf\.js|flujograma/.test(s));
    const textos = await Promise.all(srcs.map(s => fetch(s).then(r => r.ok ? r.text() : '').catch(() => '')));
    const aristas = new Map();   // 'a→b' → { a, b }
    const sumar = (a, b) => { if (a == null || b == null || a === b || !rutasValidas.has(a) || !rutasValidas.has(b)) return; aristas.set(a + '→' + b, { a, b }); };
    // función → rutas (app.js: RUTAS con vX o window.MOD.vX; módulos: RUTAS_EXTRA con su función)
    const fnRuta = {};
    const ponFn = (fn, r) => { (fnRuta[fn] = fnRuta[fn] || []).push(r); };
    // la función se identifica con su módulo («PV.vUnidades», «MD.vista»); las de app.js van sin módulo
    textos.forEach(t => {
      for (const m of t.matchAll(/\[\s*'([a-z0-9\-]*)'\s*,\s*'[^']*'\s*,\s*app\s*=>\s*(?:window\.(\w+)\.)?(v\w+|vista\w*)\b/g)) ponFn((m[2] ? m[2] + '.' : '') + m[3], m[1]);
      for (const m of t.matchAll(/\[\s*'([a-z0-9\-]*)'\s*,\s*'[^']*'\s*,\s*(v[A-Z]\w*)\s*\]/g)) ponFn(m[2], m[1]);
    });
    textos.forEach((t, i) => {
      const src = srcs[i];
      const mod = ((t.match(/window\.(\w+)\s*=\s*\(function/) || [])[1]) || (/mapa\.js/.test(src) ? 'MAPA' : '');
      // rutas que registra este archivo
      const propias = [];
      for (const k of t.matchAll(/RUTAS_EXTRA/g)) {
        const tramo = t.slice(k.index, k.index + 1600).split('MENU_EXTRA')[0];
        for (const m of tramo.matchAll(/\[\s*'([a-z0-9\-]+)'\s*,\s*'/g)) if (!propias.includes(m[1])) propias.push(m[1]);
      }
      if (/cierre_app\.js/.test(src) && window.CA) window.CA.RUTAS.forEach(([id]) => propias.push(id));
      // bloques de función: cada drill se atribuye a la pantalla cuya función lo contiene
      const fns = [...t.matchAll(/function\s+(v\w+|vista\w*)\s*\(/g)].map(m => ({ fn: m[1], i: m.index }));
      for (const m of t.matchAll(/#\/([a-z][a-z0-9\-\/]*)/g)) {
        const dest = t[m.index - 1] === '/' ? 'm/' + m[1] : m[1];   // «/#/x» abre la plataforma: el Tablero la muestra como m/x
        let bloque = null; for (const f of fns) if (f.i < m.index) bloque = f; else break;
        // un archivo que registra sus propias rutas sólo le atribuye drill a ellas; los demás, por la función con su módulo
        let origen;
        if (propias.length) origen = [(bloque && propias.find(r => new RegExp(`\\['${r}'\\s*,\\s*'[^']*'\\s*,[^\\]]*\\b${bloque.fn}\\b`).test(t))) || propias[0]];
        else origen = bloque ? (fnRuta[(mod ? mod + '.' : '') + bloque.fn] || []) : [];
        origen.forEach(o => sumar(o, dest));
      }
    });
    DRILL = [...aristas.values()];
    return DRILL;
  }

  // ---- medida de texto (para ubicar cajas y flechas)
  const lienzo = document.createElement('canvas').getContext('2d');
  const ancho = (txt, font) => { lienzo.font = font; return lienzo.measureText(txt).width; };
  const F_IT = '13px "IBM Plex Sans", Helvetica, Arial, sans-serif';
  const partir = (txt, max, font) => { const out = []; let l = ''; String(txt).split(/\s+/).forEach(w => { const p = l ? l + ' ' + w : w; if (ancho(p, font) > max && l) { out.push(l); l = w; } else l = p; }); if (l) out.push(l); return out; };

  const CSS = `
.fj-ley{display:flex;flex-wrap:wrap;gap:22px;align-items:center;font-size:12.5px;color:var(--tinta2);margin:0 0 14px;padding:10px 0;border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla)}
.fj-ley svg{vertical-align:middle;margin-right:6px}
.fj-ley label{cursor:pointer;display:inline-flex;gap:6px;align-items:center}
.fj-ley input[type=search]{border:0;border-bottom:1px solid var(--tinta);font:inherit;padding:3px 2px;min-width:190px;background:transparent}
.fj-ley input[type=search]:focus{outline:none;border-bottom-color:var(--c1)}
.fj-marco{position:relative;width:100%}
.fj-marco svg{display:block;width:100%;height:auto;overflow:visible}
.fj-marco text{font-family:var(--sans)}
.fj-marco .fj-pant{cursor:pointer}
.fj-marco .fj-pant text{fill:var(--tinta2);font-size:13px}
.fj-marco .fj-pant:hover text,.fj-marco .fj-pant.on text{fill:var(--c1);text-decoration:underline}
.fj-marco .fj-pant.apaga text{fill:var(--gris2)}
.fj-marco .fj-pant.hall text{fill:var(--c1);font-weight:600}
.fj-marco .fj-pant.yo text{fill:var(--c1);font-weight:600}
.fj-marco .fj-pant .fj-hit{fill:transparent}
.fj-marco .fj-pant.hall .fj-hit,.fj-marco .fj-pant.yo .fj-hit{fill:var(--tinte)}
.fj-marco .fj-dr{fill:none;stroke:var(--gris2);stroke-width:1;stroke-dasharray:2 3;opacity:.28;transition:opacity .15s}
.fj-marco.solo-hover .fj-dr{opacity:0}
.fj-marco .fj-dr.on{opacity:1;stroke:var(--c1);stroke-width:1.4}
.fj-marco .fj-dr.on.entra{stroke:var(--c3)}
.fj-marco .fj-sec-t{font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;fill:var(--gris);font-weight:600;cursor:pointer}
.fj-marco .fj-sec-t:hover{fill:var(--tinta)}
.fj-marco .fj-num{font-family:var(--serif);font-size:44px;fill:var(--tinta)}
.fj-marco .fj-g{font-family:var(--serif);font-size:23px;fill:var(--tinta);cursor:pointer}
.fj-marco .fj-g:hover{fill:var(--c1)}
.fj-marco .fj-baj{font-family:var(--serif);font-style:italic;font-size:13.5px;fill:var(--tinta2)}
.fj-marco .fj-puente{font-family:var(--serif);font-style:italic;font-size:13px;fill:var(--tinta)}
.fj-tip{position:absolute;z-index:5;max-width:340px;background:var(--papel);border-top:2px solid var(--tinta);border-bottom:1px solid var(--regla);box-shadow:0 6px 18px rgba(0,0,0,.08);padding:10px 12px 11px;font-size:12.5px;line-height:1.45;pointer-events:none;display:none}
.fj-tip b.t{display:block;font-family:var(--serif);font-size:16px;font-weight:600;margin-bottom:2px}
.fj-tip .d{color:var(--gris);font-size:11px;letter-spacing:.04em;text-transform:uppercase;margin-bottom:6px}
.fj-tip .r{font-family:var(--serif);font-style:italic;font-size:14px;color:var(--tinta);margin-bottom:6px}
.fj-tip .v{color:var(--tinta2)} .fj-tip .v i{font-style:normal;color:var(--gris)}
.fj-tip .ir{margin-top:6px;color:var(--c1);font-size:11.5px}
.fj-res{font-size:12.5px;color:var(--tinta2);margin:4px 0 22px;max-width:980px}
.fj-res b{color:var(--tinta)}
`;

  async function vista(app, ctx) {
    if (!document.getElementById('fj-css')) { const s = document.createElement('style'); s.id = 'fj-css'; s.textContent = CSS; document.head.append(s); }
    const T = window.TABLERO || {};
    const GR = (T.grupos || []).filter(g => g.secs && g.secs.length);
    if (!GR.length) { app.innerHTML = '<div class="aviso">El menú todavía no está armado.</div>'; return; }
    // pantallas del menú (la primera aparición manda, igual que en app.js)
    const P = new Map();
    GR.forEach((g, gi) => g.secs.forEach((s, si) => s.items.forEach(([r, t], ii) => { if (!P.has(r)) P.set(r, { r, t, g, gi, s, si, ii, rep: [] }); else P.get(r).rep.push(`${g.n ? g.n + ' · ' : ''}${g.tit} › ${s.t}`); })));
    let indice = {};
    try { indice = ((await fetch('/pentagono/web/indice_busqueda.json').then(r => r.json())) || {}).rutas || {}; } catch (e) { }
    const responde = r => RESPONDE[r] || (/^proceso/.test(r) ? PROCESO + '.' : null) || ((indice[r] || {}).c || [])[0] || (r.startsWith('m/') ? 'Pantalla operativa de la plataforma.' : '');
    const nPant = P.size, nRep = [...P.values()].filter(p => p.rep.length).length;
    const rutasReg = new Set([...(T.rutas || []).map(x => x[0]), ...P.keys()]);
    const huerf = (T.rutas || []).map(x => x[0]).filter(r => !P.has(r) && !/^manual-/.test(r));

    app.innerHTML = `${'<div class="sobre">Manual · cómo se navega</div>'}<h1 class="tit">La app cuenta a DESAB en seis preguntas, de la síntesis al gobierno</h1>
      <p class="bajada">${nPant} pantallas en ${GR.length} menús. La flecha llena sigue el relato; la de puntos, los drill de una pantalla a otra. Cada palabra lleva a su pantalla.</p>
      <div class="fj-ley">
        <span><svg width="38" height="10"><line x1="0" y1="5" x2="30" y2="5" stroke="var(--tinta)" stroke-width="1.6"/><path d="M30 1 L37 5 L30 9 Z" fill="var(--tinta)"/></svg>Secuencia principal</span>
        <span><svg width="38" height="10"><line x1="0" y1="5" x2="36" y2="5" stroke="var(--c1)" stroke-width="1.4" stroke-dasharray="2 3"/></svg>Lleva a (drill)</span>
        <span><svg width="38" height="10"><line x1="0" y1="5" x2="36" y2="5" stroke="var(--c3)" stroke-width="1.4" stroke-dasharray="2 3"/></svg>Viene de</span>
        <label><input type="checkbox" id="fj-todos" checked> Ver todos los drill</label>
        <input type="search" id="fj-q" placeholder="Buscar una pantalla…" aria-label="Buscar una pantalla en el flujograma">
      </div>
      <div class="fj-marco" id="fj-marco"><div class="cargando">Leyendo el registro…</div></div>
      <p class="fj-res" id="fj-res"></p>`;

    const DR = await leerDrill(rutasReg);
    const sale = {}, entra = {};
    DR.forEach(({ a, b }) => { (sale[a] = sale[a] || []).push(b); (entra[b] = entra[b] || []).push(a); });
    const marco = app.querySelector('#fj-marco');
    const nombre = r => (P.get(r) || {}).t || ((T.rutas || []).find(x => x[0] === r) || [])[1] || r;

    function dibujar() {
      const W = Math.max(360, marco.clientWidth || 1100);
      const angosto = W < 760;
      const cabW = angosto ? W : 250, x0 = angosto ? 0 : cabW + 24, util = W - x0;
      const colW = 236, cols = Math.max(1, Math.floor((util + 18) / (colW + 18))), gapC = cols > 1 ? (util - cols * colW) / (cols - 1) : 0;
      const LH = 19, out = [], pos = {}; let y = 8;
      const bandas = [];
      GR.forEach((g, gi) => {
        const yb = y;
        // cabeza de la banda: número, título y bajada
        const baj = partir(g.baj || '', angosto ? W - 70 : cabW - 66, 'italic 13.5px Newsreader, Georgia, serif');
        const cab = [];
        const xT = 62;
        cab.push(`<text class="fj-num" x="0" y="${yb + 40}">${esc(g.n || (gi === 0 ? '◆' : '¶'))}</text>`);
        cab.push(`<a href="#/${esc(g.secs[0].items[0][0])}"><text class="fj-g" x="${xT}" y="${yb + 22}">${esc(g.tit)}</text></a>`);
        baj.forEach((l, k) => cab.push(`<text class="fj-baj" x="${xT}" y="${yb + 44 + k * 17}">${esc(l)}</text>`));
        const cabH = 50 + baj.length * 17;
        // secciones en columnas (la más corta recibe la siguiente; el orden del menú se respeta de arriba abajo)
        const yS = angosto ? yb + cabH + 10 : yb;
        const alto = new Array(cols).fill(yS);
        g.secs.forEach(s => {
          const its = s.items.filter(([r]) => P.get(r) && P.get(r).g === g && P.get(r).s === s);
          if (!its.length) return;
          let c = 0; for (let k = 1; k < cols; k++) if (alto[k] < alto[c] - 4) c = k;
          const x = x0 + c * (colW + gapC), ys = alto[c];
          out.push(`<line x1="${x}" y1="${ys}" x2="${x + colW}" y2="${ys}" stroke="var(--tinta)" stroke-width="1"/>`);
          out.push(`<a href="#/${esc(its[0][0])}"><text class="fj-sec-t" x="${x}" y="${ys + 16}">${esc(s.t)}</text></a>`);
          its.forEach(([r, t], k) => {
            const yy = ys + 24 + k * LH + 13;
            const lines = t.length > 40 ? t.slice(0, 38) + '…' : t;
            pos[r] = { x, y: yy - 4, w: Math.min(colW - 4, ancho(lines, F_IT) + 2) };
            out.push(`<g class="fj-pant" data-r="${esc(r)}" tabindex="0" role="link" aria-label="${esc(t)}"><rect class="fj-hit" x="${x - 3}" y="${yy - 14}" width="${colW}" height="${LH}"/><text x="${x}" y="${yy}">${esc(lines)}</text></g>`);
          });
          alto[c] = ys + 24 + its.length * LH + 18;
        });
        const yF = Math.max(angosto ? yb + cabH : yb + cabH + 10, ...alto);
        bandas.push({ g, yb, yF, cab });
        y = yF + 54;
      });
      // flechas llenas entre bandas (el relato), con la pregunta que las une
      const flechas = [];
      bandas.forEach((b, i) => {
        out.push(...b.cab);
        const sig = bandas[i + 1]; if (!sig) return;
        const xa = 14, y1 = b.yb + (angosto ? 52 : Math.min(b.yF - b.yb, 60 + 17 * 3)), y2 = sig.yb + 4;
        if (!angosto) flechas.push(`<line x1="${xa}" y1="${b.yb + 52}" x2="${xa}" y2="${y2 - 8}" stroke="var(--tinta)" stroke-width="1.6"/><path d="M${xa - 5} ${y2 - 9} L${xa} ${y2 - 1} L${xa + 5} ${y2 - 9} Z" fill="var(--tinta)"/>`);
        const yr = sig.yb - 22;
        flechas.push(`<line x1="${angosto ? 0 : 28}" y1="${yr}" x2="${W}" y2="${yr}" stroke="var(--grilla)"/>`);
        flechas.push(`<text class="fj-puente" x="${angosto ? 0 : 28}" y="${yr - 7}">${esc(PUENTE[b.g.id] || '')}</text>`);
        void y1;
      });
      // drill cruzados (de puntos): de la derecha de la palabra de origen a la izquierda de la de destino
      const drills = DR.filter(({ a, b }) => pos[a] && pos[b]).map(({ a, b }) => {
        const A = pos[a], B = pos[b];
        const xa = A.x + A.w + 3, ya = A.y, xb = B.x - 6, yb = B.y;
        const dx = Math.max(40, Math.abs(xb - xa) * .4);
        const d = (Math.abs(ya - yb) < 2 && xb > xa) ? `M${xa} ${ya} L${xb} ${yb}` : `M${xa} ${ya} C${xa + dx} ${ya}, ${xb - dx} ${yb}, ${xb} ${yb}`;
        return `<path class="fj-dr" data-a="${esc(a)}" data-b="${esc(b)}" d="${d}"/>`;
      });
      const H = y - 30;
      marco.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Flujograma de los menús del Tablero">
        ${flechas.join('')}<g class="fj-drills">${drills.join('')}</g>${out.join('')}</svg><div class="fj-tip" id="fj-tip"></div>`;
      marco.classList.toggle('solo-hover', !app.querySelector('#fj-todos').checked);
      ligarEventos();
    }

    function ligarEventos() {
      const tip = marco.querySelector('#fj-tip');
      const prende = r => {
        marco.querySelectorAll('.fj-pant').forEach(n => n.classList.toggle('yo', n.dataset.r === r));
        marco.querySelectorAll('.fj-dr').forEach(p => { const on = p.dataset.a === r || p.dataset.b === r; p.classList.toggle('on', on); p.classList.toggle('entra', on && p.dataset.b === r); });
      };
      const apaga = () => { marco.querySelectorAll('.fj-pant.yo').forEach(n => n.classList.remove('yo')); marco.querySelectorAll('.fj-dr.on').forEach(p => p.classList.remove('on', 'entra')); tip.style.display = 'none'; };
      const vecinos = r => {
        const p = P.get(r); const its = p.s.items.filter(([x]) => P.get(x) && P.get(x).s === p.s);
        const k = its.findIndex(([x]) => x === r);
        const ant = k > 0 ? its[k - 1][0] : null, sig = k < its.length - 1 ? its[k + 1][0] : null;
        return { ant, sig };
      };
      marco.querySelectorAll('.fj-pant').forEach(n => {
        const r = n.dataset.r, p = P.get(r);
        const ir = () => { location.hash = '#/' + r; };
        n.addEventListener('click', ir);
        n.addEventListener('keydown', e => { if (e.key === 'Enter') ir(); });
        n.addEventListener('mouseenter', () => {
          prende(r);
          const { ant, sig } = vecinos(r);
          const de = [...new Set(entra[r] || [])].map(nombre), a = [...new Set(sale[r] || [])].map(nombre);
          tip.innerHTML = `<b class="t">${esc(p.t)}</b><div class="d">${esc((p.g.n ? p.g.n + ' · ' : '') + p.g.tit + ' › ' + p.s.t)}</div>
            ${responde(r) ? `<div class="r">${esc(responde(r))}</div>` : ''}
            <div class="v"><i>Viene de:</i> ${esc([ant ? nombre(ant) + ' (anterior en el menú)' : (p.si ? 'la sección anterior' : (p.gi ? GR[p.gi - 1].tit : 'el inicio')), ...de].join(' · '))}</div>
            <div class="v"><i>Lleva a:</i> ${esc([sig ? nombre(sig) + ' (siguiente en el menú)' : (p.gi < GR.length - 1 ? GR[p.gi + 1].tit : 'fin del relato'), ...a].join(' · '))}</div>
            ${p.rep.length ? `<div class="v"><i>También en:</i> ${esc(p.rep.join(' · '))}</div>` : ''}
            <div class="ir">Clic para abrirla →</div>`;
          const bb = n.getBoundingClientRect(), mb = marco.getBoundingClientRect();
          tip.style.display = 'block';
          let left = bb.right - mb.left + 14; if (left + 340 > mb.width) left = Math.max(0, bb.left - mb.left - 354);
          tip.style.left = left + 'px'; tip.style.top = Math.max(0, bb.top - mb.top - 8) + 'px';
        });
        n.addEventListener('mouseleave', apaga);
        n.addEventListener('focus', () => n.dispatchEvent(new Event('mouseenter')));
        n.addEventListener('blur', apaga);
      });
    }

    dibujar();
    let tR = null; const ro = new ResizeObserver(() => { clearTimeout(tR); tR = setTimeout(() => { if (document.body.contains(marco)) dibujar(); else ro.disconnect(); }, 150); }); ro.observe(marco);
    app.querySelector('#fj-todos').onchange = e => marco.classList.toggle('solo-hover', !e.target.checked);
    const sinT = s => (s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    app.querySelector('#fj-q').oninput = e => {
      const q = sinT(e.target.value.trim());
      marco.querySelectorAll('.fj-pant').forEach(n => { const p = P.get(n.dataset.r); const ok = !q || sinT(p.t + ' ' + (responde(p.r) || '')).includes(q); n.classList.toggle('hall', !!q && ok); n.classList.toggle('apaga', !!q && !ok); });
    };
    app.querySelector('#fj-res').innerHTML = `<b>Cómo está armado.</b> ${nPant} pantallas, ${DR.length} drill entre pantallas leídos del código del Tablero` +
      `${nRep ? `, <b>${nRep} pantallas repetidas en dos menús</b> (el flujograma las ubica donde aparecen primero; el globo dice dónde más están)` : ', ninguna repetida'}` +
      `${huerf.length ? `, ${huerf.length} sin menú (${huerf.map(esc).join(', ')})` : ''}. Los drill dentro de las pantallas de la plataforma embebida y de la app de cierre no se dibujan: se navegan dentro de su marco. ` +
      `Se dibuja solo desde el registro de rutas: una pantalla nueva aparece al recargar.`;
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['flujograma', 'Flujograma de la app', (app, ctx) => vista(app, ctx)]);
})();
