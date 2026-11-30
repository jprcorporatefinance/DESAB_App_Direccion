/* Tablero de la Dirección · Mellizo digital (gemelo digital de la organización)
   Un agente por puesto, generado del manual de Organización: lee la plataforma con el perfil de su puesto, delega en quien le
   reporta, propone y dictamina según la escala de autorizaciones. Decide siempre la persona, en la bandeja. Nada escribe en el ERP.
   Este módulo lo trae al Tablero con el diseño editorial:
     #/mellizo              portada: cómo funciona, qué espera decisión, últimas corridas
     #/mellizo-bandeja      propuestas con fundamento, dictámenes, efecto en EVA y caja; aprobar o rechazar
     #/mellizo-plantel      el organigrama de agentes; encargar una tarea, ver la instrucción generada del manual
     #/mellizo-corridas     cada tarea y lo que hizo cada agente (herramientas, delegaciones, propuestas)
     #/mellizo-directorio   temario de la reunión del Directorio que arma su agente
   y un botón «Preguntale al mellizo» en todas las pantallas, que encarga la pregunta al director del área con el contexto de la pantalla.
   API: /api/agentes/* (agentes/__init__.py). Registro: window.RUTAS_EXTRA y window.MENU_EXTRA. */
(function () {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const nf = (x, d = 0) => x == null || isNaN(x) ? '–' : Number(x).toLocaleString('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const usd = x => x == null ? '–' : (Math.abs(x) >= 1e6 ? nf(x / 1e6, 2) + ' M' : Math.abs(x) >= 1e3 ? nf(x / 1e3, 0) + ' mil' : nf(x, 0)) + ' USD';
  const pc = v => v == null ? '–' : nf(100 * v, 2) + ' %';
  const fecha = s => (s || '').replace('T', ' ').slice(0, 16);

  async function api(url, opt) {
    const o = Object.assign({ credentials: 'same-origin' }, opt || {});
    if (o.body && typeof o.body !== 'string') { o.body = JSON.stringify(o.body); o.headers = { 'Content-Type': 'application/json' }; }
    const r = await fetch(url, o), t = await r.text();
    let j; try { j = JSON.parse(t); } catch (e) { throw new Error(r.status === 401 || r.redirected ? 'Sesión vencida: volvé a ingresar.' : 'Respuesta inválida del servidor.'); }
    if (!r.ok || j.error) throw new Error(j.error || ('Error ' + r.status));
    return j;
  }

  // ---------------------------------------------------------------- estilos propios (tokens del Tablero)
  function estilos() {
    if ($('#mel-estilos')) return;
    const s = document.createElement('style'); s.id = 'mel-estilos';
    s.textContent = `
.mel-sub{display:flex;flex-wrap:wrap;gap:0;border-bottom:1px solid var(--tinta);margin:4px 0 18px}
.mel-sub a{font-size:13.5px;color:var(--tinta2);padding:7px 12px 8px;border-bottom:3px solid transparent;margin-bottom:-1px;text-decoration:none!important;white-space:nowrap}
.mel-sub a.act{color:var(--tinta);border-bottom-color:var(--roja);font-weight:600}
.mel-sub a b{display:inline-block;min-width:18px;margin-left:6px;padding:0 5px;background:var(--roja);color:#fff;font-size:11px;text-align:center}
.mel-flujo{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));border-top:1px solid var(--tinta);border-bottom:1px solid var(--regla);margin:8px 0 6px}
.mel-flujo div{padding:12px 12px 12px 0;border-right:1px solid var(--grilla);position:relative}
.mel-flujo div:last-child{border-right:0}
.mel-flujo b{display:block;font-family:var(--serif);font-size:30px;font-weight:400;line-height:1;color:var(--gris2)}
.mel-flujo h4{margin:6px 0 4px;font-size:13.5px}
.mel-flujo p{margin:0;font-size:12.5px;color:var(--tinta2);line-height:1.45}
.mel-est{display:inline-block;font-size:11px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;padding:1px 7px;border:1px solid currentColor;white-space:nowrap}
.mel-est.ok{color:var(--ok)} .mel-est.av{color:var(--av)} .mel-est.no{color:var(--no)} .mel-est.neu{color:var(--gris)}
.mel-arbol,.mel-arbol ul{list-style:none;margin:0;padding:0}
.mel-arbol ul{margin-left:22px;border-left:1px solid var(--regla);padding-left:14px}
.mel-dir{border-top:2px solid var(--tinta);margin:22px 0 0;padding-top:8px}
.mel-dir>h3{font-family:var(--serif);font-size:21px;font-weight:400;margin:0 0 4px}
.mel-nodo{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 14px;padding:9px 0;border-bottom:1px solid var(--grilla)}
.mel-nodo .n{font-weight:600}
.mel-nodo .d{font-size:12px;color:var(--gris);grid-column:1}
.mel-nodo .acc{grid-row:1/span 2;grid-column:2;align-self:center;display:flex;gap:6px}
.mel-tarea{width:100%;font:14px/1.5 var(--sans);border:1px solid var(--tinta);padding:10px;resize:vertical;background:var(--papel);color:var(--tinta)}
.mel-sug{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.mel-sug button{border:1px solid var(--regla);background:var(--papel);padding:4px 10px;font-size:12px;cursor:pointer;color:var(--tinta2);text-align:left}
.mel-sug button:hover{border-color:var(--tinta);color:var(--tinta)}
.mel-resp{border-top:2px solid var(--ok);border-bottom:1px solid var(--regla);padding:10px 0 4px;margin:12px 0}
.mel-resp h4{margin:0 0 6px;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--ok)}
.mel-md p{margin:6px 0} .mel-md ul{margin:4px 0 8px 18px;padding:0} .mel-md h4,.mel-md h5,.mel-md h6{font-family:var(--serif);font-weight:600;margin:12px 0 4px}
.mel-md table{border-collapse:collapse;font-size:12.5px;margin:8px 0;width:100%} .mel-md th,.mel-md td{border-bottom:1px solid var(--grilla);padding:4px 6px;text-align:left;vertical-align:top}
.mel-md th{border-bottom:1px solid var(--tinta);font-size:11px;text-transform:uppercase;letter-spacing:.04em}
.mel-paso{display:grid;grid-template-columns:22px minmax(0,1fr);gap:6px;padding:5px 0;border-bottom:1px dotted var(--grilla);font-size:12.5px}
.mel-paso .i{color:var(--gris);font-family:var(--mono);font-size:11px;padding-top:2px}
.mel-paso.herramienta{color:var(--tinta2)} .mel-paso.error{color:var(--no)}
.mel-corr{border-left:2px solid var(--regla);padding-left:12px;margin:10px 0}
.mel-corr .cab{font-size:12.5px;margin-bottom:4px}
.mel-fab{position:fixed;right:22px;bottom:22px;z-index:35;border:1px solid var(--tinta);background:var(--tinta);color:#fff;font:600 13px/1 var(--sans);padding:11px 16px;cursor:pointer;box-shadow:0 6px 18px rgba(0,0,0,.18);display:flex;gap:8px;align-items:center}
.mel-fab:before{content:"";width:12px;height:5px;background:var(--roja)}
.mel-fab:hover{background:var(--roja);border-color:var(--roja)}
.mel-fab:hover:before{background:#fff}
.mel-reloj{border-top:2px solid var(--tinta);padding:8px 0 10px;margin:6px 0 10px;font-size:14px}
.mel-reloj .t b{font-family:var(--serif);font-size:22px;font-weight:400;font-variant-numeric:tabular-nums;margin-left:4px}
.mel-reloj .barra{height:3px;background:var(--grilla);margin-top:6px}
.mel-reloj .barra i{display:block;height:3px;width:0;background:var(--roja);transition:width .9s linear}
.mel-reloj.fin{color:var(--ok);font-size:13.5px}.mel-reloj.fin span{color:var(--gris)}
.mel-ctx{font-size:12px;color:var(--gris);border-left:3px solid var(--c1);padding:4px 10px;margin:8px 0 12px}
.mel-campos{display:grid;grid-template-columns:auto 1fr;gap:8px 12px;align-items:center;margin:10px 0;font-size:12.5px}
.mel-campos select{font:13px var(--sans);padding:5px 8px;border:1px solid var(--tinta);background:var(--papel);color:var(--tinta);max-width:100%}
.mel-msg{font-size:12.5px;color:var(--no);margin-left:8px}
.mel-vacio{color:var(--gris);font-style:italic;padding:12px 0}
.mel-ficha dl{display:grid;grid-template-columns:9em minmax(0,1fr);gap:6px 12px;margin:10px 0;font-size:13.5px}
.mel-ficha dt{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--gris);padding-top:2px}
.mel-ficha dd{margin:0}
.mel-pre{white-space:pre-wrap;font:12px/1.5 var(--mono);background:var(--tinte);padding:12px;max-height:60vh;overflow:auto}
@media (max-width:760px){.mel-flujo{grid-template-columns:repeat(2,minmax(0,1fr))}.mel-flujo div{border-bottom:1px solid var(--grilla)}}
@media print{.mel-fab{display:none}}`;
    document.head.appendChild(s);
  }

  // ---------------------------------------------------------------- markdown mínimo (temario y respuestas)
  function md(t) {
    const nota = window.NOTA && window.NOTA.html(t, md);      // la respuesta del CFO como nota editorial (nota.js)
    if (nota) return nota;
    const inl = s => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`(.+?)`/g, '<code>$1</code>')
      .replace(/\[([^\]]+)\]\((#\/[^)\s"]+)\)/g, '<a href="$2">$1</a>');      // links a pantallas del Tablero: [título](#/ruta)
    let h = '', lista = 0, tab = false;
    const cerrar = () => { if (lista) { h += '</ul>'.repeat(lista); lista = 0; } if (tab) { h += '</tbody></table>'; tab = false; } };
    for (const l of (t || '').split(/\r?\n/)) {
      if (/^\s*\|/.test(l)) { const c = l.trim().replace(/^\||\|$/g, '').split('|').map(x => x.trim());
        if (c.every(x => /^:?-{2,}:?$/.test(x))) continue;
        if (!tab) { cerrar(); tab = true; h += `<table><thead><tr>${c.map(x => `<th>${inl(x)}</th>`).join('')}</tr></thead><tbody>`; }
        else h += `<tr>${c.map(x => `<td>${inl(x)}</td>`).join('')}</tr>`; continue; }
      const m = l.match(/^(#{1,4})\s+(.*)/); if (m) { cerrar(); h += `<h${m[1].length + 3}>${inl(m[2])}</h${m[1].length + 3}>`; continue; }
      const b = l.match(/^(\s*)(?:[-*]|\d+\.)\s+(.*)/);
      if (b) { if (tab) cerrar(); const n = Math.floor(b[1].length / 2) + 1; while (lista < n) { h += '<ul>'; lista++; } while (lista > n) { h += '</ul>'; lista--; } h += `<li>${inl(b[2])}</li>`; continue; }
      if (!l.trim()) { cerrar(); continue; }
      cerrar(); h += `<p>${inl(l)}</p>`;
    }
    cerrar(); return `<div class="mel-md">${h}</div>`;
  }

  // ---------------------------------------------------------------- tareas sugeridas por agente (las del módulo de la plataforma)
  const TAREAS = {
    directorio: 'Prepará el temario de la próxima reunión del Directorio: tomá lo que excede a los directores, pedí análisis a quien corresponda si falta, simulá el efecto de las palancas de capital (cobro y stock) y recomendá qué decidir en cada tema, ordenado por efecto en el EVA y urgencia. Guardá el temario.',
    dir_ayf: 'Con el diagnóstico de causas y la cartera vencida, armá un plan de 90 días para bajar los días de cobro hacia 85, delegando el análisis en tu gerente, y dictaminá lo que te llegue.',
    ger_ayf: 'Prepará el informe semanal de caja y cobranzas para el Comité de Dirección: posición del día contra la caja mínima, cartera vencida y propuestas de tus equipos. Dictaminá lo que esté dentro de tu escala.',
    sup_cc: 'Revisá la cartera vencida a más de 30 días: elegí los 10 clientes más críticos, pedile a la ejecutiva la carpeta y las propuestas, y dictaminalas.',
    ejec_cc: 'Armá la carpeta de crédito de los 5 clientes con más vencido a más de 30 días y proponé para cada uno la acción de cobranza y el límite que corresponde.',
    resp_tes: 'Revisá la posición de caja del día contra la caja mínima y proponé qué hacer con el excedente o el faltante dentro de la escala de financiamiento.',
    asist_tes: 'Listá los vencimientos de impuestos y deuda de las próximas cuatro semanas y marcá cuáles no se pueden mover.',
    dir_mlc: 'Pedile a cada gerente comercial el diagnóstico de su región (vendedores con EVA negativo, plazo que no se cobra, pedidos chicos) y armá un plan comercial de 90 días con las propuestas que entren en la escala.',
    ger_com1: 'Revisá los vendedores de tu región con EVA negativo y el recargo por plazo que no se cobra; proponé las tres acciones de mayor efecto en el EVA.',
    ger_com2: 'Revisá los vendedores de tu región con EVA negativo y el recargo por plazo que no se cobra; proponé las tres acciones de mayor efecto en el EVA.',
    ger_com3: 'Revisá los vendedores de tu región con EVA negativo y el recargo por plazo que no se cobra; proponé las tres acciones de mayor efecto en el EVA.',
    rtac1: 'Armá la tabla de recargo por plazo (30 a 240 días, grados A a D) para una venta de 10.000 USD y proponé cómo aplicarla en las ventas a cosecha de la región.',
    rtac2: 'Armá la tabla de recargo por plazo (30 a 240 días, grados A a D) para una venta de 10.000 USD y proponé cómo aplicarla en las ventas a cosecha de la región.',
    rtac3: 'Armá la tabla de recargo por plazo (30 a 240 días, grados A a D) para una venta de 10.000 USD y proponé cómo aplicarla en las ventas a cosecha de la región.',
    dir_cyg: 'Con tus gerentes, revisá la posición de granos, la cobertura propuesta y el stock por rubro contra el cuartil favorable; armá las propuestas para el Comité.',
    ger_gra: 'Revisá la exposición abierta por cereal contra la escala, los contratos a fijar vencidos y la propuesta de cobertura; proponé y dictaminá lo que corresponda.',
    ger_comp: 'Revisá el plan de valor de fitosanitarios, semillas y fertilizantes: stock contra el cuartil favorable y productos debajo del margen mínimo; proponé las compras contra pedido y las renegociaciones.',
    com_gra: 'Revisá la posición y el canje esperado y proponé cómo llevar la comisión de consignación hacia el equilibrio y qué coberturas hacen falta.'
  };
  const PREGUNTAS = ['¿Qué tendríamos que decidir esta semana según lo que muestra esta pantalla?', '¿Por qué se movió este número y qué lo está empujando?',
    '¿Qué palanca de las de esta pantalla tiene más efecto en el EVA y quién la tiene que mover?', 'Explicámelo como para el Directorio, con las cifras y su período.'];

  const ESTADO = { anulada: 'neu', corriendo: 'av', terminada: 'ok', error: 'no', truncada: 'av', declinada: 'no', 'en dictamen': 'neu', 'para aprobar': 'av', aprobada: 'ok', rechazada: 'no', 'rechazada por dictamen': 'no', 'medición': 'neu' };
  const est = s => `<span class="mel-est ${ESTADO[s] || 'neu'}">${esc(s)}</span>`;

  // ---------------------------------------------------------------- datos (con caché corta)
  let PL = null, EST = null;
  const nombre = id => (PL && PL[id] ? PL[id].puesto : id);
  async function base() {
    if (!PL) { const [e, pl] = await Promise.all([api('/api/agentes/estado'), api('/api/agentes/plantel')]); EST = e; PL = Object.fromEntries(pl.agentes.map(a => [a.id, a])); }
    return { EST, PL };
  }
  const viejo = x => (x || '') < ((EST && EST.vigencia_costo_capital) || '2026-11-20');

  // ---------------------------------------------------------------- piezas
  const SUB = [['mellizo', 'Cómo funciona'], ['mellizo-bandeja', 'Bandeja de decisiones'], ['mellizo-plantel', 'Plantel'], ['mellizo-corridas', 'Preguntas anteriores'], ['mellizo-directorio', 'Temario del Directorio']];
  function cabecera(app, ctx, id, tit, baj, nAbiertas) {
    app.innerHTML = ctx.encab('4 · Qué prescribimos › Mellizo digital', tit, baj) +
      `<nav class="mel-sub">${SUB.map(([r, t]) => `<a href="#/${r}" class="${r === id ? 'act' : ''}">${t}${r === 'mellizo-bandeja' && nAbiertas ? `<b>${nAbiertas}</b>` : ''}</a>`).join('')}</nav><div id="mel-cuerpo"></div>`;
    return $('#mel-cuerpo', app);
  }
  function avisoCredencial() {
    return EST && !EST.credencial ? `<div class="aviso">Falta la credencial de la API de Claude en el servidor (<code>ANTHROPIC_API_KEY_FILE</code>). Se puede ver todo, pero no encargar tareas nuevas.</div>` : '';
  }

  // ---------------------------------------------------------------- encargar (en el panel lateral)
  function encargar(ctx, aid, contexto, texto) {
    ctx.D.abrir('Encargar a ' + nombre(aid), async c => {
      const sug = contexto ? PREGUNTAS : (TAREAS[aid] ? [TAREAS[aid]] : []);
      const opciones = Object.values(PL).sort((a, b) => a.nivel - b.nivel).map(a => `<option value="${a.id}" ${a.id === aid ? 'selected' : ''}>${esc(a.puesto)} · nivel ${a.nivel}</option>`).join('');
      c.innerHTML = `<h3>${contexto ? 'Preguntale al mellizo' : 'Encargar una tarea'}</h3>
        <p class="lead" style="margin-bottom:6px">El agente trabaja con los datos que ve su puesto, delega en quien le reporta y deja sus propuestas en la bandeja. No ejecuta nada: decide la persona.</p>
        ${contexto ? `<div class="mel-ctx">Contexto que recibe: ${esc(contexto)}</div>` : ''}
        <div class="mel-campos"><span>Agente</span><select id="mel-ag">${opciones}</select></div>
        <textarea class="mel-tarea" id="mel-tx" rows="6" placeholder="${contexto ? 'Escribí la pregunta…' : 'Describí la tarea…'}">${esc(texto || (contexto ? '' : TAREAS[aid] || ''))}</textarea>
        ${sug.length ? `<div class="mel-sug">${sug.map(s => `<button data-s="${esc(s)}">${esc(s.length > 90 ? s.slice(0, 88) + '…' : s)}</button>`).join('')}</div>` : ''}
        <div style="margin-top:10px"><button class="btn roja" id="mel-ir">${contexto ? 'Preguntar' : 'Encargar'}</button><span class="mel-msg" id="mel-msg"></span></div>
        <p class="nota" style="font-size:12px;color:var(--gris);margin-top:14px">Una pregunta simple tarda entre uno y cuatro minutos; una tarea con delegaciones, hasta quince. Cada corrida queda registrada con su costo en tokens.</p>`;
      $$('[data-s]', c).forEach(b => b.onclick = () => { $('#mel-tx', c).value = b.dataset.s; $('#mel-tx', c).focus(); });
      let foto = null;                       // foto de un gráfico pegada o arrastrada: sólo con el CFO en esta PC (abono, sin ingreso)
      if (contexto && EST.cfo_en_pantalla && window.CFO && window.CFO.activo) {
        const z = document.createElement('div'); $('#mel-tx', c).after(z);
        window.CFO.zonaFoto(z, d => { foto = d; }, c);
      }
      $('#mel-ag', c).onchange = e => { if (!contexto && TAREAS[e.target.value]) $('#mel-tx', c).value = TAREAS[e.target.value]; };
      const b = $('#mel-ir', c);
      if (!EST.credencial) { b.disabled = true; $('#mel-msg', c).textContent = 'Falta la credencial de la API en el servidor.'; }
      b.onclick = async () => {
        const ag = $('#mel-ag', c).value, tx = $('#mel-tx', c).value.trim();
        if (!tx) { $('#mel-msg', c).textContent = 'Falta el texto.'; return; }
        const tarea = contexto ? `Pregunta hecha desde el Tablero de la Dirección. ${contexto}\nRespondé con datos de tus herramientas, citando cada cifra con su período y fuente, en lenguaje claro para la Dirección. Si de la respuesta sale una acción concreta, registrala como propuesta.\n\nPregunta: ${tx}` : tx;
        b.disabled = true; $('#mel-msg', c).textContent = '';
        if (foto) {                          // con foto: la analiza el CFO (identifica la pantalla y responde con los datos de la app)
          try { const r = await api('/api/agentes/analizar', { method: 'POST', body: { tipo: 'foto', puesto: ag, pregunta: tx, imagen: foto, pantalla: Object.assign(window.CFO.contexto(), { grafico: 'Foto pegada en «Preguntale al mellizo»' }) } }); seguir(ctx, r.corrida, false); }
          catch (e) { b.disabled = false; $('#mel-msg', c).textContent = e.message; }
          return;
        }
        try { const r = await api('/api/agentes/encargar', { method: 'POST', body: { agente: ag, tarea } }); seguir(ctx, r.corrida, false); }
        catch (e) { b.disabled = false; $('#mel-msg', c).textContent = e.message; }
      };
    }, true);
  }

  // ---------------------------------------------------------------- seguir una corrida (panel lateral, se actualiza solo)
  function pasos(c, nivel = 0) {
    const ic = { tarea: '▶', texto: '¶', herramienta: '⚙', resultado: '↳', error: '!' };
    const corto = (s, n) => { s = s || ''; return s.length > n ? s.slice(0, n) + '…' : s; };
    let h = `<div class="mel-corr" style="margin-left:${nivel * 14}px"><div class="cab"><b>${esc(nombre(c.agente))}</b> ${est(c.estado)} <span style="color:var(--gris)">#${c.id} · ${esc(fecha(c.inicio).slice(11))}${c.fin ? '–' + esc(fecha(c.fin).slice(11)) : ''} · ${nf(c.tokens_in)} tokens de entrada · ${nf(c.tokens_out)} de salida</span></div>`;
    const hijas = [...(c.hijas || [])];
    (c.pasos || []).forEach(p => {
      if (p.tipo === 'resultado' && p.nombre === 'delegar' && hijas.length) { h += pasos(hijas.shift(), nivel + 1); return; }
      if ((p.tipo === 'tarea' && nivel === 0) || p.tipo === 'estimado') return;
      const txt = p.tipo === 'herramienta' ? `<b>${esc(p.nombre)}</b> <span style="color:var(--gris)">${esc(corto(p.entrada, 220))}</span>` : p.tipo === 'texto' ? md(corto(p.salida || p.entrada, 6000)) : esc(corto(p.salida || p.entrada, 400));
      h += `<div class="mel-paso ${p.tipo}"><span class="i">${ic[p.tipo] || '·'}</span><div>${txt}</div></div>`;
    });
    hijas.forEach(x => h += pasos(x, nivel + 1));
    if (c.error) h += `<div class="aviso">${/401|invalid x-api-key|authentication/i.test(c.error) ? '<b>La clave de la API de Claude no es válida.</b> Hay que reemplazarla en el archivo de la clave del servidor (ANTHROPIC_API_KEY_FILE) y reiniciar la plataforma. ' : /credit|billing|402/i.test(c.error) ? '<b>No hay crédito en la cuenta de la API de Claude.</b> Hay que cargarlo y volver a encargar la tarea. ' : ''}<span style="color:var(--gris)">${esc(c.error)}</span></div>`;
    return h + '</div>';
  }
  /* reloj regresivo: estima con las medianas de la historia (por tipo y etapa) y la cola; reestima al pasar de etapa sin saltos */
  const mmss = n => { n = Math.max(0, Math.round(n)); return Math.floor(n / 60) + ':' + String(n % 60).padStart(2, '0'); };
  const RELOJ = {};
  function relojHTML(c) {
    const e = c.estimacion; if (!e || !e.fases) return '';
    const F = e.fases, ahora = Date.now(), t0 = new Date(c.inicio).getTime(), el = (ahora - t0) / 1000;
    if (c.estado !== 'corriendo') {
      const real = e.real != null ? e.real : null, est = (e.total || 0) + (e.cola || 0);
      return real == null ? '' : `<div class="mel-reloj fin"><b>Listo en ${mmss(real)}</b> <span>(estimado ${mmss(est)})</span></div>`;
    }
    const hijas = c.hijas || [], viva = hijas.find(h => h.estado === 'corriendo'), ult = hijas[hijas.length - 1];
    const enCola = (c.pasos || []).some(p => p.nombre === 'cola') && !hijas.length;
    let resta;
    if (enCola) resta = Math.max((e.cola || 0) - el, 10) + F.preparar + F.puesto + F.cierre;
    else if (!hijas.length) resta = Math.max(F.preparar - el, 3) + F.puesto + F.cierre;
    else if (viva) resta = Math.max(F.puesto - (ahora - new Date(hijas[0].inicio).getTime()) / 1000, 5) + F.cierre;
    else resta = Math.max(F.cierre - (ahora - new Date((ult && ult.fin) || c.inicio).getTime()) / 1000, 0);
    let fin = ahora + resta * 1000;
    const prev = RELOJ[c.id];
    if (prev) fin = prev + (fin - prev) * 0.35;          // reestima de a poco: el reloj no salta
    RELOJ[c.id] = fin;
    return `<div class="mel-reloj" data-ini="${t0}" data-fin="${Math.round(fin)}"><span class="t"></span><div class="barra"><i></i></div></div>`;
  }
  function tic() {
    $$('.mel-reloj[data-fin]').forEach(r => {
      const ini = +r.dataset.ini, fin = +r.dataset.fin, ahora = Date.now(), resta = (fin - ahora) / 1000, el = (ahora - ini) / 1000;
      r.querySelector('.t').innerHTML = resta > 0 ? `Termina en <b>~${mmss(resta)}</b>` : `Casi listo, verificando… <b>+${mmss(-resta)}</b>`;
      r.querySelector('.barra i').style.width = Math.min(99, 100 * el / Math.max(1, el + Math.max(resta, 0))).toFixed(1) + '%';
    });
  }
  setInterval(tic, 1000);
  window.MELLIZO_RELOJ = { relojHTML: c => relojHTML(c), tic };

  /* avance mientras piensa: etapa, puesto y modelo, herramienta en curso, cuántas lleva y el tiempo */
  function avance(c) {
    const seg = s => Math.max(0, Math.round((Date.now() - new Date(s).getTime()) / 1000));
    const hijas = (c.hijas || []), viva = hijas.find(h => h.estado === 'corriendo'), ult = hijas[hijas.length - 1];
    const herr = h => (h.pasos || []).filter(p => p.tipo === 'herramienta');
    const enCola = (c.pasos || []).some(p => p.nombre === 'cola') && !hijas.length;
    let etapa;
    if (enCola) etapa = 'En cola: hay otra corrida del CFO en curso; arranca apenas se libere.';
    else if (!hijas.length) etapa = 'Preparando: elige el puesto y la dificultad' + ((c.pasos || []).some(p => /camino rápido|puesto \w+, dificultad/.test(p.salida || '')) ? ' (camino rápido)' : '') + '.';
    else if (viva) { const hs = herr(viva), u = hs[hs.length - 1]; etapa = `Analiza ${esc(nombre(viva.agente))} con ${esc(String(viva.modelo || '').split('· ').pop())}: ${hs.length} herramienta${hs.length === 1 ? '' : 's'}` + (u ? `, ahora <b>${esc(u.nombre)}</b>` : '') + '.'; }
    else etapa = `Verificando las cifras contra lo que devolvieron las herramientas y entregando (${hijas.length > 1 ? hijas.length + ' corridas' : 'corrida #' + ult.id}).`;
    const notas = hijas.flatMap(h => (h.pasos || []).filter(p => p.tipo === 'texto' && p.salida)).slice(-2).map(p => `<div style="font-size:12px;color:var(--gris);margin-top:4px">¶ ${esc(String(p.salida).slice(0, 220))}</div>`).join('');
    return relojHTML(c) + `<div class="cargando" style="font-style:normal">${etapa} <span style="color:var(--gris)">· lleva ${mmss(seg(c.inicio))}</span>${notas}</div>`;
  }
  function seguir(ctx, cid, nuevo = true) {
    const pintar = async cuerpo => {
      const { corrida: c } = await api(`/api/agentes/corrida/${cid}`);
      const vivo = JSON.stringify(c).includes('"corriendo"');
      const final = c.resultado || ((c.pasos || []).filter(p => p.tipo === 'texto').pop() || {}).salida;
      const props = c.propuestas || [];
      cuerpo.innerHTML = `<h3>Corrida #${c.id} · ${esc(nombre(c.agente))}</h3>
        <p class="lead" style="font-size:13px">${esc((c.tarea || '').replace(/^Pregunta hecha desde el Tablero[\s\S]*?Pregunta: /, ''))}</p>
        ${viejo(c.inicio) ? '<div class="aviso">Corrida anterior al 20/11/2026: usó el WACC viejo de 17,15 %, así que los costos de capital y EVA que cita están sobrestimados.</div>' : ''}
        ${vivo ? avance(c) + (EST && EST.cfo_en_pantalla && c.estado === 'corriendo' ? '<p><button class="btn" id="mel-anular">Anular esta corrida</button> <span class="mel-msg" id="mel-anular-msg"></span></p>' : '') : ''}
        ${!vivo ? relojHTML(c) : ''}
        ${!vivo && final ? `<div class="mel-resp"><h4>Respuesta</h4>${md(final)}</div>` : ''}
        ${props.length ? `<h4 style="margin:16px 0 4px">Propuestas que dejó en la bandeja</h4><ul>${props.map(p => `<li><a href="#/mellizo-bandeja" data-p="${p.id}">#${p.id} ${esc(p.titulo)}</a> ${est(p.estado)}</li>`).join('')}</ul>` : ''}
        <details ${vivo ? 'open' : ''} style="margin-top:14px"><summary style="cursor:pointer;font-weight:600">Cómo trabajó: herramientas, delegaciones y razonamiento</summary>${pasos(c)}</details>`;
      $$('[data-p]', cuerpo).forEach(a => a.onclick = () => ctx.D.cerrar());
      const an = $('#mel-anular', cuerpo);
      if (an) an.onclick = async () => { if (!confirm('¿Anular la corrida #' + c.id + '? Se corta el proceso del CFO y queda registrada como anulada.')) return; an.disabled = true;
        try { await api('/api/agentes/corrida/' + c.id + '/anular', { method: 'POST', body: {} }); pintar(cuerpo); } catch (e) { an.disabled = false; $('#mel-anular-msg', cuerpo).textContent = e.message; } };
      $$('.mel-md a[href^="#/"]', cuerpo).forEach(a => a.addEventListener('click', () => ctx.D.cerrar()));
      if (window.CFO && window.CFO.repreguntar) window.CFO.repreguntar(cuerpo, c, vivo);      // seguir conversando sobre ese gráfico
      tic();
      if (vivo) setTimeout(() => { if ($('#drill').classList.contains('abierto') && cuerpo.isConnected && cuerpo.innerHTML.includes('Corrida #' + c.id)) pintar(cuerpo).catch(() => { }); }, 3000);
    };
    if (nuevo) ctx.D.abrir('Corrida #' + cid, pintar, true); else ctx.D.sumar('Corrida #' + cid, pintar);
  }

  // ---------------------------------------------------------------- propuesta (ficha + decidir)
  function ficha(ctx, p, alVolver) {
    ctx.D.abrir('Propuesta #' + p.id, async c => {
      const dict = (p.dictamenes || []).map(d => `<li><b>${esc(d.puesto)}</b>: ${esc(String(d.dictamen || '').replace('_', ' '))}. ${esc(d.motivo || '')}</li>`).join('');
      c.innerHTML = `<div class="mel-ficha"><h3>${esc(p.titulo)}</h3><p>${est(p.estado)}</p>
        <dl><dt>Acción</dt><dd>${esc(p.accion)}</dd><dt>Fundamento</dt><dd>${esc(p.fundamento)}</dd>
          <dt>Efecto</dt><dd>EVA ${usd(p.eva)} por año · caja ${usd(p.caja)}</dd>
          <dt>Concepto</dt><dd>${esc(p.concepto)} · monto ${nf(p.monto)}${p.cliente ? ' · cliente ' + p.cliente : ''}</dd>
          <dt>Propuso</dt><dd>${esc(nombre(p.agente))}, ${esc(fecha(p.fecha))} (corrida <a href="javascript:void 0" id="mel-vc">#${p.corrida}</a>)</dd>
          <dt>Aprueba</dt><dd>${esc(p.aprueba || '–')}${p.nivel_req ? ' · nivel ' + p.nivel_req : ''}${p.estado === 'en dictamen' && p.pendiente_de ? ' · dictamina ' + esc(nombre(p.pendiente_de)) : ''}</dd></dl>
        ${viejo(p.fecha) ? '<div class="aviso">Calculada con el WACC viejo de 17,15 %: el EVA que cita está sobrestimado. Conviene volver a encargarla.</div>' : ''}
        ${dict ? `<h4 style="margin:14px 0 4px">Dictámenes</h4><ul>${dict}</ul>` : ''}
        ${p.decision_usuario ? `<p style="color:var(--gris);font-size:12.5px">Decidió ${esc(p.decision_usuario)} el ${esc(fecha(p.decision_fecha))}: ${esc(p.decision_motivo || '')}</p>` : ''}
        ${p.estado === 'para aprobar' ? `<textarea class="mel-tarea" id="mel-mot" rows="3" placeholder="Motivo (obligatorio para rechazar: el agente aprende de él)"></textarea>
          <div style="margin-top:8px"><button class="btn roja" data-d="aprobar">Aprobar</button> <button class="btn" data-d="rechazar">Rechazar</button><span class="mel-msg" id="mel-msg"></span></div>
          <p style="font-size:12px;color:var(--gris)">Cuatro ojos: quien encargó la tarea no aprueba lo que salió de ella. Aprobar un plan de caja lo graba en el cash flow directo; el resto queda registrado como decisión.</p>` : ''}</div>`;
      $('#mel-vc', c).onclick = () => seguir(ctx, p.corrida, false);
      $$('[data-d]', c).forEach(b => b.onclick = async () => {
        try { await api('/api/agentes/decidir', { method: 'POST', body: { propuesta: p.id, decision: b.dataset.d, motivo: $('#mel-mot', c).value } }); ctx.D.cerrar(); alVolver && alVolver(); }
        catch (e) { $('#mel-msg', c).textContent = e.message; }
      });
    }, true);
  }

  // ---------------------------------------------------------------- vistas
  async function vPortada(app, ctx) {
    estilos(); await base();
    const [co, pr, te] = await Promise.all([api('/api/agentes/corridas'), api('/api/agentes/propuestas'), api('/api/agentes/temarios')]);
    const P = pr.propuestas, ab = P.filter(p => p.estado === 'para aprobar'), dic = P.filter(p => p.estado === 'en dictamen');
    const A = Object.values(PL), K = EST.costo_capital || {};
    const cuerpo = cabecera(app, ctx, 'mellizo', 'El mellizo propone, la persona decide: la organización entera trabajando sobre los mismos números',
      `${A.length} agentes, uno por puesto, generados del manual de Organización. Leen la plataforma con el perfil de su puesto, delegan, proponen y dictaminan según la escala de autorizaciones. Hoy hay ${ab.length} propuesta${ab.length === 1 ? '' : 's'} esperando decisión.`, ab.length);
    cuerpo.innerHTML = `${avisoCredencial()}
      <div class="kpis">${[ctx.kpi('Agentes', nf(A.length), `${A.filter(a => a.tipo === 'decisional').length} decisionales · ${A.filter(a => a.tipo === 'operativo').length} operativos`),
        ctx.kpi('Para aprobar', nf(ab.length), 'esperan a la persona', ab.length ? 'av' : 'ok', 'mellizo-bandeja'),
        ctx.kpi('En dictamen', nf(dic.length), 'entre agentes', '', 'mellizo-bandeja'),
        ctx.kpi('Corridas', nf(co.corridas.length), co.corridas[0] ? 'última ' + fecha(co.corridas[0].inicio) : 'ninguna todavía', '', 'mellizo-corridas'),
        ctx.kpi('Costo del capital', pc(K.wacc), `EJ${String(K.ejercicio || '').slice(2)} · ${pc(K.wacc_fuentes_con_costo)} fuentes con costo`)].join('')}</div>
      <div class="regla-roja"></div><div class="sobre">Cómo funciona</div><h2 class="tit2" style="margin-top:0">Seis pasos, del manual de procedimientos a una decisión registrada</h2>
      <div class="mel-flujo">${[
        ['El manual', 'Cada agente se genera del puesto, sus procedimientos y la escala de autorizaciones. Si RRHH cambia el manual, cambia el agente.'],
        ['El encargo', 'Una persona le encarga una tarea o le pregunta desde cualquier pantalla del Tablero.'],
        ['Los datos', 'Lee la plataforma con el perfil de su puesto: cartera, caja, causas, plan de valor, granos, normativa.'],
        ['La delegación', 'Pide análisis a quien le reporta, hasta tres niveles, igual que en la empresa.'],
        ['La propuesta', 'Registra la acción con su fundamento y su efecto en EVA y caja; si excede su escala, sube sola al jefe.'],
        ['La decisión', 'La persona aprueba o rechaza en la bandeja, con cuatro ojos. Nada se escribe en el ERP.']]
        .map(([t, p], i) => `<div><b>${i + 1}</b><h4>${t}</h4><p>${p}</p></div>`).join('')}</div>
      <div class="r2" style="display:grid;gap:28px;margin-top:8px">
        <div><div class="regla-roja"></div><div class="sobre">Esperan decisión</div><h2 class="tit2" style="margin-top:0">${ab.length ? 'Lo que el mellizo le pide decidir a la Dirección' : 'No hay propuestas esperando'}</h2>
          ${ab.length ? `<div class="tabla-env" style="max-height:360px"><table class="t"><thead><tr><th>#</th><th>Propuesta</th><th>EVA por año</th><th>Aprueba</th></tr></thead><tbody>${ab.slice(0, 8).map(p => `<tr class="clic" data-p="${p.id}"><td>${p.id}</td><td class="izq">${esc(p.titulo)}</td><td>${usd(p.eva)}</td><td class="izq">${esc(p.aprueba || '')}</td></tr>`).join('')}</tbody></table></div>` : '<p class="mel-vacio">La bandeja está al día.</p>'}</div>
        <div><div class="regla-roja"></div><div class="sobre">Últimas corridas</div><h2 class="tit2" style="margin-top:0">Qué estuvo haciendo cada agente</h2>
          ${co.corridas.length ? `<div class="tabla-env" style="max-height:360px"><table class="t"><thead><tr><th>#</th><th>Agente</th><th>Tarea</th><th>Estado</th></tr></thead><tbody>${co.corridas.slice(0, 8).map(r => `<tr class="clic" data-c="${r.id}"><td>${r.id}</td><td class="izq">${esc(nombre(r.agente))}</td><td class="izq">${esc((r.tarea || '').replace(/^Pregunta hecha desde el Tablero[\s\S]*?Pregunta: /, '').slice(0, 90))}</td><td>${est(r.estado)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="mel-vacio">Todavía no se encargó ninguna tarea.</p>'}</div>
      </div>
      ${te.temarios.length ? `<div class="regla-roja"></div><div class="sobre">Directorio</div><h2 class="tit2" style="margin-top:0">${esc(te.temarios[0].titulo)}</h2><p class="lead">Temario armado por el agente del Directorio el ${esc(fecha(te.temarios[0].fecha))}. <a href="#/mellizo-directorio">Leerlo completo</a>.</p>` : ''}
      <p style="margin-top:22px"><button class="btn roja" id="mel-preg">Preguntale al mellizo</button> <button class="btn" id="mel-dir">Preparar el temario del Directorio</button></p>
      <div class="fuente" style="font-size:11.5px;color:var(--gris);margin-top:14px">${EST.modo && EST.modo.startsWith('abono') ? 'Corre con el abono de JPR (Claude Code, plan Team): /cfo con recepción, modelo por dificultad y verificador' : 'Modelo ' + esc(EST.modelo) + ' · SDK ' + esc(EST.sdk || 'no instalado')}. Las corridas, propuestas y decisiones quedan registradas en la base del mellizo.</div>`;
    $$('[data-p]', cuerpo).forEach(t => t.onclick = () => ficha(ctx, P.find(p => p.id === +t.dataset.p), () => ctx.ir ? ctx.ir() : vPortada(app, ctx)));
    $$('[data-c]', cuerpo).forEach(t => t.onclick = () => seguir(ctx, +t.dataset.c));
    $$('[data-ir]', cuerpo).forEach(x => x.onclick = () => location.hash = '#/' + x.dataset.ir);
    $('#mel-preg', cuerpo).onclick = () => preguntar(ctx);
    $('#mel-dir', cuerpo).onclick = () => encargar(ctx, 'directorio');
  }

  async function vBandeja(app, ctx) {
    estilos(); await base();
    const pr = await api('/api/agentes/propuestas'), P = pr.propuestas, ab = P.filter(p => p.estado === 'para aprobar');
    const enDict = P.filter(p => p.estado === 'en dictamen' && p.pendiente_de);
    const cuerpo = cabecera(app, ctx, 'mellizo-bandeja', ab.length ? `${ab.length} propuesta${ab.length === 1 ? ' espera' : 's esperan'} la decisión de una persona` : 'La bandeja está al día',
      'Cada propuesta trae la acción, el fundamento con datos, el efecto estimado en EVA y caja y los dictámenes de los jefes. Tocala para decidir.', ab.length);
    let filtro = 'abiertas';
    const pinta = () => {
      const L = filtro === 'abiertas' ? P.filter(p => ['para aprobar', 'en dictamen'].includes(p.estado)) : filtro === 'todas' ? P : P.filter(p => p.estado === filtro);
      $('#mel-tb', cuerpo).innerHTML = L.length ? `<div class="tabla-env" style="max-height:620px"><table class="t"><thead><tr><th>#</th><th>Propuesta</th><th>Concepto</th><th>EVA por año</th><th>Caja</th><th>Propuso</th><th>Le toca</th><th>Estado</th></tr></thead><tbody>
        ${L.map(p => `<tr class="clic" data-p="${p.id}"><td>${p.id}</td><td class="izq">${esc(p.titulo)}${viejo(p.fecha) ? ' <span class="chico">(WACC viejo)</span>' : ''}</td><td class="izq">${esc(p.concepto || '')}</td><td>${usd(p.eva)}</td><td>${usd(p.caja)}</td><td class="izq">${esc(nombre(p.agente))}</td><td class="izq">${p.estado === 'en dictamen' && p.pendiente_de ? 'dictamina ' + esc(nombre(p.pendiente_de)) : esc(p.aprueba || '')}</td><td>${est(p.estado)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="mel-vacio">No hay propuestas en este filtro.</p>';
      $$('[data-p]', cuerpo).forEach(t => t.onclick = () => ficha(ctx, P.find(p => p.id === +t.dataset.p), () => vBandeja(app, ctx)));
    };
    cuerpo.innerHTML = `${avisoCredencial()}<div style="display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between">
      <span class="seg" id="mel-f">${[['abiertas', 'Abiertas'], ['para aprobar', 'Para aprobar'], ['aprobada', 'Aprobadas'], ['rechazada', 'Rechazadas'], ['todas', 'Todas']].map(([v, t]) => `<button data-v="${v}" class="${v === filtro ? 'act' : ''}">${t}</button>`).join('')}</span>
      ${enDict.length && EST.credencial ? `<button class="btn" id="mel-esc">Pasar ${enDict.length} elevada${enDict.length > 1 ? 's' : ''} a quien dictamina</button>` : ''}</div><div id="mel-tb"></div>`;
    $$('#mel-f button', cuerpo).forEach(b => b.onclick = () => { $$('#mel-f button', cuerpo).forEach(x => x.classList.toggle('act', x === b)); filtro = b.dataset.v; pinta(); });
    const be = $('#mel-esc', cuerpo);
    if (be) be.onclick = async () => { be.disabled = true; try { await api('/api/agentes/escalar', { method: 'POST', body: {} }); location.hash = '#/mellizo-corridas'; } catch (e) { be.disabled = false; alert(e.message); } };
    pinta();
  }

  async function vPlantel(app, ctx) {
    estilos(); await base();
    const A = Object.values(PL);
    const cuerpo = cabecera(app, ctx, 'mellizo-plantel', 'Un mellizo por puesto, con la misma escala de autorizaciones que la persona',
      `${A.length} agentes en ${A.filter(a => !a.jefe || (PL[a.jefe] && !PL[a.jefe].jefe)).length} niveles superiores. Los decisionales dictaminan contra la escala; los operativos buscan datos y proponen. Tocá «Encargar» para darle una tarea.`);
    const nodo = a => `<li><div class="mel-nodo"><div class="n">${esc(a.puesto)} <span class="mel-est ${a.tipo === 'decisional' ? 'av' : 'neu'}">${a.tipo}</span></div>
        <div class="d">nivel ${a.nivel} · ${esc((a.procs || []).join(', ') || 'gobierno')} · ${(a.herramientas || []).length} herramientas${(a.conceptos || []).length ? ' · autoriza: ' + esc(a.conceptos.join(', ')) : ''}</div>
        <div class="acc"><button class="btn" data-enc="${a.id}">Encargar</button><button class="btn" data-ins="${a.id}">Instrucción</button></div></div>
        ${(a.subordinados || []).length ? `<ul>${a.subordinados.filter(s => PL[s]).map(s => nodo(PL[s])).join('')}</ul>` : ''}</li>`;
    const raices = A.filter(a => !a.jefe || !PL[a.jefe]);
    cuerpo.innerHTML = avisoCredencial() + raices.map(r => `<div class="mel-dir"><h3>${esc(r.puesto)}</h3><ul class="mel-arbol">${nodo(r)}</ul></div>`).join('');
    $$('[data-enc]', cuerpo).forEach(b => b.onclick = () => encargar(ctx, b.dataset.enc));
    $$('[data-ins]', cuerpo).forEach(b => b.onclick = () => { const a = PL[b.dataset.ins];
      ctx.D.abrir('Instrucción · ' + a.puesto, async c => { c.innerHTML = `<h3>${esc(a.puesto)}</h3><p class="lead">La instrucción se arma sola con el puesto, sus procedimientos, la escala de autorizaciones vigente y los principios de gobierno. Nadie la escribe a mano.</p>
        <p style="font-size:12.5px"><b>Herramientas:</b> ${(a.herramientas || []).map(esc).join(', ')}</p><div class="mel-pre">${esc(a.sistema || '')}</div>`; }, true); });
  }

  async function vCorridas(app, ctx) {
    estilos(); await base();
    const cuerpo = cabecera(app, ctx, 'mellizo-corridas', 'Cada pregunta al mellizo queda guardada con su respuesta',
      'Buscá por texto y abrí una respuesta anterior: se lee de lo guardado, con sus gráficos y su drill, sin volver a llamar al modelo ni gastar tokens.');
    cuerpo.innerHTML = `${avisoCredencial()}${EST && EST.cfo_modo === 'bandeja' ? '<p class="mel-ctx">Tus consultas enviadas a JPR, con la respuesta validada, están en <a href="#/consultas-cfo">Consultas al CFO</a>.</p>' : ''}
      <div style="display:flex;gap:8px;align-items:center;margin:4px 0 14px;flex-wrap:wrap"><input id="mel-q" type="search" placeholder="Buscar en preguntas y respuestas (p. ej. granos, caja, Corteva)" style="flex:1;min-width:240px;font:14px var(--sans);padding:8px 10px;border:1px solid var(--tinta);background:var(--papel);color:var(--tinta)">
      <span id="mel-qn" style="font-size:12.5px;color:var(--gris)"></span></div><div id="mel-lista"><div class="cargando">Cargando…</div></div>`;
    const lista = $('#mel-lista', cuerpo), q = $('#mel-q', cuerpo);
    let t = null, pedido = 0;
    const limpiar = s => { s = s || ''; const m = s.match(/\. Pregunta: ([\s\S]*)$/), ruta = (s.match(/\(#\/([^)]+)\)/) || [])[1];
      const q = m ? m[1] : s.replace(/^(Preguntale al CFO|Analizar con el CFO|Repregunta al CFO)[^:]*: /, '');
      return esc(q.slice(0, 160)) + (m && ruta ? `<br><span class="chico">desde #/${esc(ruta)}</span>` : ''); };
    async function pintar() {
      const n = ++pedido, txt = q.value.trim();
      const co = await api('/api/agentes/corridas' + (txt ? '?q=' + encodeURIComponent(txt) : '?limite=60'));
      if (n !== pedido) return;
      const C = co.corridas;
      $('#mel-qn', cuerpo).textContent = `${nf(C.length)} ${txt ? 'encontradas' : 'últimas'}`;
      lista.innerHTML = C.length ? `<div class="tabla-env" style="max-height:none"><table class="t"><thead><tr><th>Fecha</th><th>Pregunta</th><th>Respuesta (titular)</th><th>Respondió</th><th>Estado</th></tr></thead><tbody>
        ${C.map(r => `<tr class="clic" data-c="${r.id}"><td style="white-space:nowrap">${esc(fecha(r.inicio))}<br><span class="chico">#${r.id}${viejo(r.inicio) ? ' · WACC viejo' : ''}</span></td>
          <td class="izq">${limpiar(r.tarea)}</td>
          <td class="izq" style="font-family:var(--serif);font-size:15px">${r.titular ? esc(r.titular) : '<span class="chico">' + (r.estado === 'corriendo' ? 'todavía respondiendo' : 'sin respuesta visible') + '</span>'}${r.nota ? ' <span class="chico">· nota con gráficos</span>' : ''}</td>
          <td class="izq">${esc(nombre(r.agente))}</td>
          <td>${est(r.estado)}${r.estado === 'corriendo' && EST.cfo_en_pantalla ? ` <button class="btn" data-anular="${r.id}" style="padding:2px 8px;font-size:11.5px">Anular</button>` : ''}</td></tr>`).join('')}</tbody></table></div>`
        : `<p class="mel-vacio">${txt ? 'Ninguna pregunta ni respuesta contiene «' + esc(txt) + '».' : 'Todavía no se le preguntó nada al mellizo.'}</p>`;
      $$('[data-c]', lista).forEach(tr => tr.onclick = () => seguir(ctx, +tr.dataset.c));
      $$('[data-anular]', lista).forEach(b => b.onclick = async e => { e.stopPropagation(); if (!confirm('¿Anular la corrida #' + b.dataset.anular + '?')) return; b.disabled = true;
        try { await api('/api/agentes/corrida/' + b.dataset.anular + '/anular', { method: 'POST', body: {} }); pintar(); } catch (x) { b.disabled = false; alert(x.message); } });
    }
    q.oninput = () => { clearTimeout(t); t = setTimeout(() => pintar().catch(e => { lista.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; }), 300); };
    await pintar();
  }

  async function vDirectorio(app, ctx) {
    estilos(); await base();
    const te = await api('/api/agentes/temarios'), T = te.temarios;
    const cuerpo = cabecera(app, ctx, 'mellizo-directorio', T.length ? esc(T[0].titulo) : 'Todavía no hay temario del Directorio',
      'El agente del Directorio toma lo que excede a los directores, pide análisis si falta, simula el efecto de las palancas y recomienda qué decidir, ordenado por efecto en el EVA y urgencia. Decide el Directorio real.');
    cuerpo.innerHTML = `${avisoCredencial()}<p><button class="btn roja" id="mel-nuevo">Preparar un temario nuevo</button>
      ${T.length > 1 ? ` <select id="mel-t" style="font:13px var(--sans);padding:5px 8px;border:1px solid var(--tinta);margin-left:8px">${T.map((t, i) => `<option value="${i}">${esc(t.titulo)} · ${esc(fecha(t.fecha))}</option>`).join('')}</select>` : ''}</p><div id="mel-txt"></div>`;
    const ver = i => { if (!T[i]) return; $('#mel-txt', cuerpo).innerHTML = (viejo(T[i].fecha) ? '<div class="aviso">Temario armado con el WACC viejo de 17,15 %: sus EVA están desactualizados. Conviene preparar uno nuevo.</div>' : '') +
      `<div style="max-width:860px">${md(T[i].contenido)}</div><p style="font-size:12px;color:var(--gris)">Armado por el agente del Directorio (corrida #${T[i].corrida}) el ${esc(fecha(T[i].fecha))}.</p>`; };
    ver(0);
    const s = $('#mel-t', cuerpo); if (s) s.onchange = () => ver(+s.value);
    $('#mel-nuevo', cuerpo).onclick = () => encargar(ctx, 'directorio');
  }

  // ---------------------------------------------------------------- «Preguntale al mellizo» desde cualquier pantalla
  const AREA = [[/caja|teso|bancos|flujos|cierre|proceso|eecc|merton|trilema|plan-valor/, 'dir_ayf'], [/clientes|vendedor|zonas|campanas|precio|cobranza|mapa|comercial|mercado-competencia|cotizador/, 'dir_mlc'],
    [/granos|cosecha/, 'ger_gra'], [/proveedor|bonificaciones|costo-stock|costo-nc|compras/, 'dir_cyg']];
  let CTX = null;
  function contextoPantalla() {
    const ruta = (location.hash || '#/').slice(2) || 'portada';
    const tit = ($('#app h1.tit') || $('h1.tit') || {}).textContent || document.title;
    const mes = (CTX && CTX.S && CTX.S.mes) || '';
    const cifras = $$('#app .kpi').slice(0, 6).map(k => `${(k.querySelector('.kl') || {}).textContent || ''}: ${(k.querySelector('.kv') || {}).textContent || ''}`.replace(/\s+/g, ' ').trim()).filter(x => x.length > 3);
    return { ruta, texto: `Pantalla «${tit.trim()}» (#/${ruta})${mes ? ', mes elegido ' + mes : ''}.${cifras.length ? ' Lo que muestra arriba: ' + cifras.join('; ') + '.' : ''}` };
  }
  async function preguntar(ctx) {
    ctx = ctx || CTX; if (!ctx) return;
    estilos(); await base();
    const c = contextoPantalla();
    const ag = (AREA.find(([re]) => re.test(c.ruta)) || [null, 'dir_ayf'])[1];
    encargar(ctx, PL[ag] ? ag : Object.keys(PL)[0], c.texto);
  }
  function boton(ctx) {
    CTX = ctx; estilos();
    if ($('#mel-fab')) return;
    const b = document.createElement('button'); b.id = 'mel-fab'; b.className = 'mel-fab'; b.type = 'button';
    b.textContent = 'Preguntale al mellizo'; b.title = 'Encarga la pregunta al director del área, con el contexto de esta pantalla';
    b.onclick = () => preguntar(); document.body.appendChild(b);
  }

  // ---------------------------------------------------------------- registro en el Tablero
  const con = fn => (app, ctx) => { boton(ctx); return fn(app, ctx); };
  const R = window.RUTAS_EXTRA = window.RUTAS_EXTRA || [];
  R.push(['mellizo', 'Mellizo digital', con(vPortada)], ['mellizo-bandeja', 'Mellizo · bandeja de decisiones', con(vBandeja)],
    ['mellizo-plantel', 'Mellizo · plantel', con(vPlantel)], ['mellizo-corridas', 'Mellizo · corridas', con(vCorridas)],
    ['mellizo-directorio', 'Mellizo · temario del Directorio', con(vDirectorio)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Mellizo digital', [['mellizo', 'Cómo funciona'], ['mellizo-bandeja', 'Bandeja de decisiones'],
    ['mellizo-plantel', 'Plantel de agentes'], ['mellizo-corridas', 'Preguntas anteriores'], ['mellizo-directorio', 'Temario del Directorio']]]);
  const puestoDe = r => (AREA.find(([re]) => re.test(r || '')) || [null, 'dir_ayf'])[1];
  window.MELLIZO = { preguntar, boton, seguir, base, puestoDe, md };
})();
