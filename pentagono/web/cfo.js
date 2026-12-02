/* Tablero de la Dirección · El CFO digital en cada gráfico, tabla y conclusión
   · «Analizar con el CFO» en todos los gráficos (los de graf.js lo piden desde G.marco; los demás ECharts, las tablas y las
     conclusiones —KPIs, alertas, lecturas, recuadros— se encuentran solos), también dentro de las pantallas embebidas
     (#/m/<id> de la plataforma y #/proceso*, #/eecc de la app de cierre: mismo origen, se recorren desde acá).
   · El botón «Preguntale al mellizo» entra en MODO SELECCIÓN: se marcan uno o varios gráficos, tablas, KPIs o conclusiones,
     de esta pantalla y de otras (la selección se conserva al navegar), y el CFO responde interrelacionándolos.
   · Foto de un gráfico: Ctrl+V en cualquier lugar (o arrastrarla al panel); la imagen sólo sirve para saber qué pantalla es.
   · Responde en el panel lateral con la corrida registrada (abono, PC de JPR) o va a la bandeja que responde JPR (con ingreso).
   Modo: /api/agentes/estado → cfo_modo = abono | bandeja | null. Sin modo no aparece nada y el servidor rechaza el pedido. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const txt = el => (el && el.textContent || '').replace(/\s+/g, ' ').trim();
  let ACTIVO = false, MODO = null, CTX = null;

  // ------------------------------------------------------------------ estilos (tokens del Tablero; también se inyectan en los iframes)
  const CSS = `
.cfo-btn{float:right;margin:-2px 0 2px 10px;border:1px solid var(--regla,#d7d7d7);background:transparent;color:var(--tinta2,#3d3d3d);font:600 11px/1 var(--sans,Helvetica,Arial,sans-serif);letter-spacing:.03em;padding:4px 8px 4px 7px;cursor:pointer;display:inline-flex;gap:6px;align-items:center}
.cfo-btn:before{content:"";width:8px;height:4px;background:var(--roja,#E3120B)}
.cfo-btn:hover{border-color:var(--tinta,#121212);color:var(--tinta,#121212)}
.cfo-bar{display:flow-root;margin:0 0 4px}
.cfo-tabla{display:flow-root;margin:2px 0 4px}
.cfo-ico{position:absolute;top:4px;right:4px;z-index:2;border:1px solid var(--regla,#d7d7d7);background:var(--papel,#fff);color:var(--tinta2,#3d3d3d);font:700 9.5px/1 var(--sans,Helvetica,Arial,sans-serif);letter-spacing:.06em;padding:3px 5px;cursor:pointer;opacity:.35;transition:opacity .15s}
.cfo-ico:before{content:"";display:inline-block;width:6px;height:3px;background:var(--roja,#E3120B);margin-right:4px;vertical-align:middle}
*:hover>.cfo-ico,.cfo-ico:focus{opacity:1}
.cfo-ico:hover{border-color:var(--tinta,#121212);color:var(--tinta,#121212)}
body.cfo-sel .cfo-cand{outline:2px dashed #1F4E79;outline-offset:3px;cursor:copy!important;position:relative}
body.cfo-sel .cfo-cand:hover{outline-color:var(--roja,#E3120B)}
body.cfo-sel .cfo-cand.cfo-marcado{outline:3px solid var(--roja,#E3120B)}
.cfo-check{position:absolute;top:-10px;left:-10px;z-index:30;width:22px;height:22px;border:2px solid #1F4E79;background:#fff;font:700 13px/18px var(--sans,Helvetica,Arial);text-align:center;color:#fff;pointer-events:none}
.cfo-marcado>.cfo-check{background:var(--roja,#E3120B);border-color:var(--roja,#E3120B)}
@media print{.cfo-btn,.cfo-ico,.cfo-check{display:none!important}}`;
  function estilos(doc) {
    doc = doc || document;
    if (doc.getElementById('cfo-estilos')) return;
    const s = doc.createElement('style'); s.id = 'cfo-estilos';
    s.textContent = CSS + (doc === document ? `
.cfo-ctx{font-size:12px;color:var(--gris);border-left:3px solid var(--c1);padding:4px 10px;margin:8px 0 12px;line-height:1.45}
.cfo-ctx b{color:var(--tinta)}
.cfo-mir{display:flex;flex-wrap:wrap;gap:0;border-bottom:1px solid var(--tinta);margin:10px 0 12px}
.cfo-mir button{border:0;border-bottom:3px solid transparent;margin-bottom:-1px;background:none;padding:6px 10px 7px;font:13px var(--sans);color:var(--tinta2);cursor:pointer}
.cfo-mir button.act{border-bottom-color:var(--roja);color:var(--tinta);font-weight:600}
.cfo-foto{border:2px dashed var(--regla);padding:14px 10px;margin:10px 0;font-size:13px;color:var(--tinta2);text-align:center;background:var(--tinte,#f6f6f4)}
.cfo-foto b{color:var(--tinta)}
.cfo-foto.sobre{border-color:var(--roja);color:var(--tinta)}
.cfo-foto img{max-width:100%;max-height:220px;display:block;margin:6px auto 0;border:1px solid var(--grilla)}
.cfo-pos{border-top:2px solid var(--tinta);border-bottom:1px solid var(--regla);padding:10px 0 12px;margin:14px 0 18px;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 18px;align-items:center}
.cfo-pos .sobre{grid-column:1/-1;margin:0}
.cfo-pos p{margin:0;font-size:13.5px;color:var(--tinta2);line-height:1.5}
@media (max-width:700px){.cfo-pos{grid-template-columns:1fr}}
.cfo-aviso{position:fixed;right:22px;bottom:122px;z-index:35;background:var(--papel,#fff);border:1px solid var(--tinta);border-left:5px solid var(--roja);padding:8px 12px;font:13px var(--sans);color:var(--tinta)!important;text-decoration:none!important;box-shadow:0 6px 18px rgba(0,0,0,.14)}
.cfo-aviso b{color:var(--roja);margin-right:4px}
.cfo-hilo{border-left:2px solid var(--regla);padding-left:10px;margin:8px 0;font-size:13px}
.cfo-selbar{position:fixed;left:50%;transform:translateX(-50%);top:8px;z-index:60;background:var(--tinta,#121212);color:#fff;font:13px var(--sans);padding:8px 10px 8px 14px;display:flex;gap:10px;align-items:center;box-shadow:0 8px 24px rgba(0,0,0,.25);max-width:calc(100vw - 32px);flex-wrap:wrap}
.cfo-selbar:before{content:"";width:12px;height:5px;background:var(--roja)}
.cfo-selbar b{font-size:15px}
.cfo-selbar button{border:1px solid #fff;background:transparent;color:#fff;font:600 12.5px var(--sans);padding:5px 10px;cursor:pointer}
.cfo-selbar button.ir{background:var(--roja);border-color:var(--roja)}
.cfo-selbar span.ayuda{color:#bbb;font-size:12px}
body:has(#drill.abierto) .cfo-selbar,body:has(#drill.abierto) .cfo-flot{display:none}
.cfo-flot{position:fixed;right:22px;bottom:72px;z-index:61;border:1px solid var(--roja);background:var(--roja);color:#fff;font:700 14px/1 var(--sans);padding:12px 18px;cursor:pointer;box-shadow:0 6px 18px rgba(0,0,0,.22)}
.cfo-flot:hover{background:var(--tinta);border-color:var(--tinta)}
.cfo-bandeja-aviso{border-left:4px solid var(--av,#B7791F);background:var(--tinte,#f6f6f4);padding:8px 12px;font-size:13px;margin:8px 0 12px}
.cfo-lista{margin:8px 0 12px;padding:0;list-style:none;border-top:1px solid var(--grilla)}
.cfo-lista li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 10px;padding:6px 0;border-bottom:1px solid var(--grilla);font-size:13px}
.cfo-lista li small{grid-column:1;color:var(--gris);font-size:11.5px}
.cfo-lista li button{grid-row:1/span 2;grid-column:2;border:0;background:none;color:var(--gris);cursor:pointer;font-size:16px}
@media print{.cfo-pos,.cfo-aviso,.cfo-selbar{display:none!important}}` : '');
    (doc.head || doc.documentElement).appendChild(s);
  }

  // ------------------------------------------------------------------ contexto de la pantalla (también de una pantalla embebida)
  try { performance.setResourceTimingBufferSize(3000); } catch (e) { }
  let marcaRuta = 0;
  window.addEventListener('hashchange', () => { marcaRuta = performance.now(); });
  const ruta = () => (location.hash || '#/').slice(2).split('?')[0] || 'portada';
  function apisDe(win, desde) {
    const vistas = new Set();
    try {
      win.performance.getEntriesByType('resource').forEach(e => {
        if (e.startTime + 1 < (desde || 0)) return;
        try { const u = new URL(e.name); if (u.origin === location.origin && /^\/(api|cierre-app\/api)\//.test(u.pathname) && !u.pathname.startsWith('/api/agentes') && !/\.(xlsx|pdf|csv)$/.test(u.pathname)) vistas.add(u.pathname + u.search); } catch (x) { }
      });
    } catch (e) { }
    return [...vistas].slice(-25);
  }
  function pantallas() {                 // la lista del menú: para identificar la pantalla de una foto y citar con link
    const vistas = new Map();
    $$('a[href^="#/"]').forEach(a => { const r = a.getAttribute('href').slice(2); const t = txt(a); if (r && t && !vistas.has(r) && t.length < 80) vistas.set(r, t); });
    return [...vistas].map(([r, t]) => ({ ruta: r, titulo: t }));
  }
  function contexto(doc) {
    doc = doc || document;
    const app = $('#app'), S = (CTX && CTX.S) || {};
    const base = {
      ruta: ruta(), titulo: txt($('h1.tit', app)) || document.title, seccion: txt($('.sobre', app)), bajada: txt($('.bajada', app)).slice(0, 600),
      mes: S.mes || '', cifras: $$('.kpi', app).slice(0, 10).map(k => `${txt(k.querySelector('.kl'))}: ${txt(k.querySelector('.kv'))} ${txt(k.querySelector('.ks'))}`.trim()).filter(x => x.length > 3),
      apis: apisDe(window, marcaRuta), fecha: new Date().toISOString().slice(0, 16), pantallas: pantallas()
    };
    if (doc !== document) {              // pantalla embebida: su título, sus cifras y sus pedidos a la API
      const w = doc.defaultView;
      base.embebida = (w.location.pathname + w.location.search + w.location.hash).slice(0, 200);
      base.titulo_embebida = txt($('h1, h2, .titulo, .tit', doc)).slice(0, 160);
      base.cifras_embebida = $$('.kpi, .tarjeta, .card', doc).slice(0, 12).map(k => txt(k).slice(0, 140)).filter(x => x.length > 3);
      base.apis = apisDe(w, 0).concat(base.apis).slice(0, 30);
    }
    return base;
  }

  // ------------------------------------------------------------------ captura de un elemento (gráfico, tabla o conclusión), en cualquier documento
  const SIN_HTML = v => typeof v === 'string' ? v.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim() : v;
  function limpio(v) {
    if (v == null || typeof v !== 'object') return SIN_HTML(v);
    if (Array.isArray(v)) return v.map(limpio);
    if (v.p && typeof v.p === 'object') { const o = {}; ['n', 'v', 'x', 'y', 'total', 'k', 'sub'].forEach(k => { if (v.p[k] != null && typeof v.p[k] !== 'function') o[k] = SIN_HTML(v.p[k]); }); return o; }
    if ('value' in v) return limpio(v.value);
    if ('coords' in v) return limpio(v.coords);
    return null;
  }
  function serieDe(el) {
    const w = el.ownerDocument.defaultView, ec = w && w.echarts;
    const ch = ec && ec.getInstanceByDom(el);
    if (!ch) return null;
    const op = ch.getOption(), out = {};
    const cat = [].concat(op.xAxis || [], op.yAxis || []).find(a => a && a.type === 'category' && a.data);
    if (cat) out.categorias = cat.data.slice(0, 400).map(limpio);
    if (op.radar && op.radar[0]) out.ejes = (op.radar[0].indicator || []).map(i => i.name);
    if (op.title && op.title[0] && op.title[0].text) out.titulo_interno = SIN_HTML(op.title[0].text);
    out.series = (op.series || []).filter(s => s && !s.silent && s.data && s.data.length).map(s => {
      const d = s.data.map(limpio);
      return { nombre: SIN_HTML(s.name || ''), tipo: s.type, datos: d.length > 400 ? d.slice(0, 200).concat(['… ' + (d.length - 300) + ' puntos más …'], d.slice(-100)) : d };
    }).filter(s => s.datos.some(x => x != null));
    (op.series || []).forEach(s => { const ml = s.markLine && s.markLine.data; if (ml && ml.length) (out.marcas = out.marcas || []).push(...ml.map(m => ({ n: m.name || '', x: m.xAxis, y: m.yAxis })).filter(m => m.n || m.y != null)); });
    return out;
  }
  /* título más cercano hacia arriba: el h3 de la tarjeta, o el último encabezado antes del elemento */
  function tituloCercano(el) {
    const card = el.closest('.graf, .card, .tarjeta, .panel, section');
    if (card) { const h = $('h2, h3, h4, .tit-g, .titulo', card); if (h && !el.contains(h)) return txt(h); }
    for (let n = el, k = 0; n && k < 6; n = n.parentElement, k++) {
      for (let p = n.previousElementSibling, j = 0; p && j < 6; p = p.previousElementSibling, j++) if (/^H[1-4]$/.test(p.tagName) || p.classList.contains('tit2')) return txt(p);
    }
    return '';
  }
  function capturarGrafico(el) {
    const card = el.closest('.graf') || el.parentNode;
    const box = el.previousElementSibling && el.previousElementSibling.classList.contains('ibcs') ? el.previousElementSibling : null;
    const leyenda = box ? $$('.leyenda span', box).map(txt) : $$('.leyenda span', card).map(txt);
    const serie = serieDe(el);
    return { clase: 'grafico', grafico: tituloCercano(el) || (serie && serie.titulo_interno) || 'Gráfico sin título', subtitulo: txt(box && $('.ibcs-meta', box)),
      bajada_grafico: txt(card && $('.sub', card)), leyenda: leyenda.slice(0, 20), fuente: txt(card && $('.fuente', card)).slice(0, 300), serie };
  }
  function capturarTabla(t) {
    let tit = '', sub = '', p = t.closest('.tabla-env') || t;
    for (let k = 0, n = p.previousElementSibling; n && k < 6; n = n.previousElementSibling, k++) {
      if (/^H[2-4]$/.test(n.tagName) || n.classList.contains('tit2')) { tit = txt(n); break; }
      if (!sub && n.tagName === 'P') sub = txt(n).slice(0, 300);
    }
    const cab = $$('thead th', t).map(txt);
    const filas = $$('tbody tr', t).slice(0, 120).map(tr => $$('td,th', tr).map(td => txt(td).replace(/Analizar con el CFO|CFO$/g, '').slice(0, 80)));
    return { clase: 'tabla', grafico: tit || tituloCercano(t) || 'Tabla', subtitulo: sub, encabezados: cab, filas, total_filas: $$('tbody tr', t).length };
  }
  function capturarConclusion(el) {
    const t = txt(el).replace(/(CFO)?✓|CFO$/g, '').trim();
    const tit = tituloCercano(el);
    const tipoEl = el.classList.contains('kpi') ? 'KPI' : el.classList.contains('aviso') ? 'Alerta' : 'Conclusión';
    return { clase: 'conclusion', grafico: tipoEl + (tit ? ' · ' + tit : '') + ': ' + t.slice(0, 70) + (t.length > 70 ? '…' : ''), texto: t.slice(0, 3000),
      cifras_del_texto: (t.match(/[−-]?\d[\d.,]*\s*(?:%|pp|M|mil|USD|días)?/g) || []).slice(0, 40) };
  }
  const claseDe = el => el.hasAttribute('_echarts_instance_') ? 'grafico' : el.tagName === 'TABLE' ? 'tabla' : 'conclusion';
  function capturar(el) {
    const c = claseDe(el);
    const d = c === 'grafico' ? capturarGrafico(el) : c === 'tabla' ? capturarTabla(el) : capturarConclusion(el);
    return Object.assign(contexto(el.ownerDocument), d);
  }

  // ------------------------------------------------------------------ miradas sobre los estados contables (banco, ARCA, cliente, proveedor, Corteva)
  const CONTABLE = /^(eecc|proceso|cierre|resultados|tradicional|bienes|situacion|m\/cierre|m\/eecc|m\/estados)/;
  const MIRADAS = [
    ['direccion', 'Dirección', ''],
    ['banco', 'Banco', 'Leelo como lo ve un BANCO: capacidad de pago (deuda financiera ÷ EBITDA, flujo operativo ÷ servicio de deuda), endeudamiento y estructura, cobertura de intereses, liquidez corriente y ácida, calidad del capital de trabajo (cobrables, stock, plazo de proveedores), covenants típicos y un scoring de crédito; qué línea y a qué tasa le daría, y qué le pediría.'],
    ['arca', 'ARCA', 'Leelo como lo ve ARCA u otro organismo impositivo: consistencia entre el resultado impositivo y el contable, IVA (débito, crédito, saldo técnico y a favor), ganancias (tasa efectiva, ajuste por inflación impositivo), ingresos brutos y Convenio Multilateral, retenciones y percepciones, y las señales que llaman a una fiscalización. Citá la norma con legislacion_buscar / legislacion_leer.'],
    ['cliente', 'Cliente', 'Leelo como lo ve un CLIENTE (productor): solidez del proveedor, continuidad del abastecimiento y del crédito comercial, capacidad de financiar la campaña y de cumplir canjes y entregas.'],
    ['proveedor', 'Proveedor', 'Leelo como lo ve un PROVEEDOR: riesgo de crédito de DESAB, conducta de pago y días de pago, garantías, y qué plazo y límite le conviene dar.'],
    ['corteva', 'Corteva como socio', 'Leelo como lo ve CORTEVA como socio: concentración de la compra, deuda vencida y conducta de pago con Corteva, planes y grilla de bonificaciones, valor de la relación para ambos y qué negociaría.']
  ];

  // ------------------------------------------------------------------ el panel
  async function api(url, body) {
    const r = await fetch(url, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const j = await r.json().catch(() => ({ error: 'Respuesta inválida del servidor.' }));
    if (!r.ok || j.error) throw new Error(j.error || ('Error ' + r.status));
    return j;
  }
  /* abono: corre ya y el panel sigue la corrida. bandeja: queda en la cola que responde JPR y el panel muestra su estado. */
  async function lanzar(tipo, pantalla, pregunta, imagen, puesto, hilo) {
    if (MODO === 'bandeja') {
      const r = await api('/api/agentes/consultas', { tipo, pantalla, pregunta, imagen, hilo });
      verConsulta(r.consulta, true); avisos();
      return r.consulta;
    }
    const r = await api('/api/agentes/analizar', { tipo, pantalla, pregunta, imagen, puesto });
    if (window.MELLIZO && window.MELLIZO.seguir) { await (window.MELLIZO.base ? window.MELLIZO.base() : null); window.MELLIZO.seguir(CTX, r.corrida, true); }
    return r.corrida;
  }
  const puestoDe = r => (window.MELLIZO && window.MELLIZO.puestoDe) ? window.MELLIZO.puestoDe(r) : 'dir_ayf';
  function leerImagen(file) { return new Promise((ok, mal) => { const fr = new FileReader(); fr.onload = () => ok(fr.result); fr.onerror = mal; fr.readAsDataURL(file); }); }

  /* zona para pegar o arrastrar una foto: llama alCargar(dataURL); inicial = una foto ya pegada */
  function zonaFoto(cont, alCargar, pegarEn, inicial) {
    const z = document.createElement('div'); z.className = 'cfo-foto'; z.tabIndex = 0;
    const vacia = '<b>Foto de un gráfico</b>: pegala con Ctrl+V o arrastrala acá. El CFO identifica la pantalla y responde con los datos de la app, no con los números de la imagen. <button type="button" class="btn" style="margin-left:6px">Elegir archivo</button>';
    z.innerHTML = vacia;
    const inp = document.createElement('input'); inp.type = 'file'; inp.accept = 'image/*'; inp.style.display = 'none';
    const mostrar = d => { z.innerHTML = '<b>Foto lista para analizar</b> <button type="button" class="btn" style="margin-left:6px">Quitar</button><img alt="foto pegada">'; z.querySelector('img').src = d;
      z.querySelector('button').onclick = e => { e.stopPropagation(); alCargar(null); z.innerHTML = vacia; ligar(); }; };
    const cargar = async f => { if (!f || !/^image\//.test(f.type)) return; const d = await leerImagen(f); mostrar(d); alCargar(d); };
    const ligar = () => { const b = z.querySelector('button'); if (b && !z.querySelector('img')) b.onclick = e => { e.stopPropagation(); inp.click(); }; };
    inp.onchange = () => cargar(inp.files[0]);
    z.addEventListener('dragover', e => { e.preventDefault(); z.classList.add('sobre'); });
    z.addEventListener('dragleave', () => z.classList.remove('sobre'));
    z.addEventListener('drop', e => { e.preventDefault(); z.classList.remove('sobre'); cargar([...e.dataTransfer.files].find(f => /^image\//.test(f.type))); });
    const pegar = e => { const it = [...(e.clipboardData || {}).items || []].find(i => /^image\//.test(i.type)); if (it) { e.preventDefault(); e.stopPropagation(); cargar(it.getAsFile()); } };
    (pegarEn || cont).addEventListener('paste', pegar);
    cont.appendChild(z); cont.appendChild(inp); ligar();
    if (inicial) { mostrar(inicial); alCargar(inicial); }
    return z;
  }

  /* el panel de una pregunta: un elemento, varios (selección) o ninguno (pregunta libre); opcional una foto */
  function abrirPanel(tipo, pantalla, titulo, opc) {
    const D = CTX && CTX.D; if (!D) return;
    opc = opc || {};
    const elems = opc.elementos || null;
    const contable = elems ? elems.some(e => CONTABLE.test(e.ruta)) : CONTABLE.test(pantalla.ruta);
    D.abrir('CFO · ' + titulo, async c => {
      let mirada = 'direccion', foto = null;
      const que = elems ? `los ${elems.length} elementos elegidos con sus datos` : ({ tabla: 'este cuadro con sus filas', conclusion: 'esta conclusión con sus cifras', pregunta: 'tu pregunta con las cifras de esta pantalla', foto: 'la foto' }[tipo] || 'este gráfico con sus datos');
      const detalle = tipo === 'tabla' ? (pantalla.filas || []).length + ' filas' : tipo === 'conclusion' ? 'texto y cifras de la conclusión' : tipo === 'pregunta' || tipo === 'foto' ? 'cifras de la pantalla' : ((pantalla.serie && pantalla.serie.series) || []).length + ' series';
      c.innerHTML = `<h3>${elems ? 'Preguntale al CFO sobre lo elegido' : tipo === 'grafico' || tipo === 'tabla' ? 'Analizar con el CFO' : 'Preguntale al CFO'}</h3>
        <p class="lead" style="margin-bottom:6px">El CFO digital recibe ${que} y el contexto de la pantalla, lee las pantallas relacionadas y la historia de DESAB, junta lo que sabe (macro y mercado, costo de capital, normativa con cita, biblioteca de JPR) y responde con diagnóstico y acción${MODO === 'bandeja' ? '' : ', acá'}. Cada cifra sale de la app y pasa por el verificador.</p>
        ${elems ? `<ul class="cfo-lista">${elems.map((e, i) => `<li><span><b>${esc(e.grafico)}</b></span><small>${esc(e.titulo_embebida || e.titulo)} · #/${esc(e.ruta)}${e.subtitulo ? ' · ' + esc(e.subtitulo) : ''}</small><button data-q="${i}" title="Sacar">×</button></li>`).join('')}</ul>`
          : `<div class="cfo-ctx"><b>${esc(pantalla.grafico)}</b>${pantalla.subtitulo ? ' · ' + esc(pantalla.subtitulo) : ''}${pantalla.texto ? '<br>«' + esc(pantalla.texto.slice(0, 280)) + (pantalla.texto.length > 280 ? '…' : '') + '»' : ''}<br>Pantalla «${esc(pantalla.titulo_embebida || pantalla.titulo)}» (#/${esc(pantalla.ruta)})${pantalla.mes ? ' · mes ' + esc(pantalla.mes) : ''} · ${detalle} · ${pantalla.apis.length} pedidos a la API</div>`}
        ${contable ? `<div class="sobre" style="margin:12px 0 0">Desde qué mirada</div><div class="cfo-mir">${MIRADAS.map(([k, t]) => `<button data-m="${k}" class="${k === mirada ? 'act' : ''}">${t}</button>`).join('')}</div>` : ''}
        ${MODO === 'bandeja' ? `<div class="cfo-bandeja-aviso"><b>En esta copia la consulta va a la bandeja de JPR</b>: no se responde al momento. JPR la corre con el CFO, la revisa y te la envía validada${['127.0.0.1', 'localhost'].includes(location.hostname) ? '; para respuesta inmediata usá <a href="http://127.0.0.1:8796/pentagono/">http://127.0.0.1:8796</a>' : ''}.</div>` : ''}
        <textarea id="cfo-tx" rows="3" style="width:100%;font:14px/1.5 var(--sans);border:1px solid var(--tinta);padding:10px;background:var(--papel);color:var(--tinta)" placeholder="${elems ? 'Qué querés saber de estos elementos juntos (opcional)' : 'Pregunta (opcional en un gráfico o tabla): por ejemplo, ¿cómo lo revertimos?'}"></textarea>
        <div id="cfo-zf"></div>
        <div style="margin-top:10px"><button class="btn roja" id="cfo-ir">${MODO === 'bandeja' ? 'Enviar la consulta' : tipo === 'grafico' || tipo === 'tabla' ? 'Analizar' : 'Preguntar'}</button><span id="cfo-msg" style="font-size:12.5px;color:var(--no);margin-left:8px"></span></div>
        <p style="font-size:12px;color:var(--gris);margin-top:12px">${MODO === 'bandeja' ? 'La consulta va a la bandeja de JPR con los datos y el contexto. JPR la corre con el CFO digital, revisa la respuesta y te la envía validada; la ves acá y en <a href="#/consultas-cfo">Mis consultas</a>.' : 'Corre con el abono de JPR en esta PC (Claude Code, plan Team): recepción, puesto por dificultad y verificador. Tarda entre dos y ocho minutos; la corrida queda registrada en el mellizo.'}</p>`;
      $$('[data-m]', c).forEach(b => b.onclick = () => { mirada = b.dataset.m; $$('[data-m]', c).forEach(x => x.classList.toggle('act', x === b)); });
      $$('[data-q]', c).forEach(b => b.onclick = () => { SEL.splice(+b.dataset.q, 1); guardarSel(); pintarBarra(); if (SEL.length) abrirSeleccion(); else D.cerrar(); });
      zonaFoto($('#cfo-zf', c), d => { foto = d; }, c, opc.foto);
      const ir = $('#cfo-ir', c);
      ir.onclick = async () => {
        const m = MIRADAS.find(x => x[0] === mirada);
        const preg = [m && m[2], $('#cfo-tx', c).value.trim()].filter(Boolean).join('\n');
        if (tipo === 'pregunta' && !preg && !foto) { $('#cfo-msg', c).textContent = 'Escribí la pregunta o pegá una foto.'; return; }
        ir.disabled = true; $('#cfo-msg', c).textContent = '';
        const pan = Object.assign({}, pantalla, m && m[2] ? { mirada: m[1] } : {}, elems ? { elementos: elems } : {});
        try { await lanzar(foto && !elems ? 'foto' : tipo, pan, preg, foto, puestoDe(pantalla.ruta)); if (elems) { SEL.length = 0; guardarSel(); salirSeleccion(); } }
        catch (e) { ir.disabled = false; $('#cfo-msg', c).textContent = e.message; }
      };
      if (tipo === 'pregunta' || tipo === 'conclusion' || elems) $('#cfo-tx', c).focus(); else if (!contable && tipo !== 'tabla') ir.focus();
    }, true);
  }

  function analizar(el) { const d = capturar(el); abrirPanel(d.clase, d, d.clase === 'conclusion' ? d.grafico.split(':')[0] : d.grafico); }
  function preguntaLibre(foto) {
    const pan = Object.assign(contexto(), { grafico: (foto ? 'Foto pegada' : 'Pregunta libre') + ' desde «' + (txt($('#app h1.tit')) || 'el Tablero') + '»' });
    abrirPanel(foto ? 'foto' : 'pregunta', pan, foto ? 'foto' : 'pregunta libre', { foto });
  }

  // ------------------------------------------------------------------ botones (en el Tablero y en cada pantalla embebida)
  const CONCLUSIONES = '.kpi, .aviso, p.lead, .md-lectura, .pv-nota, .po-caja, .lectura, .conclusion, .que-decir, .recuadro, blockquote, .tarjeta';
  const fuera = () => /^(mellizo|consultas-cfo)/.test(ruta());
  function boton(doc, fn, titulo) {
    const b = doc.createElement('button'); b.type = 'button'; b.className = 'cfo-btn'; b.textContent = 'Analizar con el CFO';
    b.title = titulo || 'El CFO digital analiza este gráfico con sus datos y el contexto de la pantalla';
    b.onclick = e => { e.preventDefault(); e.stopPropagation(); fn(); };
    return b;
  }
  /* graf.js lo llama al final de G.marco (todo gráfico actual y futuro); también lo usa el barrido */
  function adjuntar(el, box) {
    if (!ACTIVO || !el || !el.isConnected || el.closest('#drill, [data-sin-cfo]') || fuera()) return;   // data-sin-cfo: paneles chicos (el botón va en el gráfico grande)
    const doc = el.ownerDocument;
    if (!box) { box = el.previousElementSibling; if (!box || !(box.classList.contains('ibcs') || box.classList.contains('cfo-bar'))) { box = doc.createElement('div'); box.className = 'cfo-bar'; el.parentNode.insertBefore(box, el); } }
    if (box.querySelector(':scope > .cfo-btn')) return;
    box.insertBefore(boton(doc, () => analizar(el)), box.firstChild);
  }
  function adjuntarTabla(t) {
    if (!ACTIVO || t.dataset.cfo || t.closest('#drill, .mel-md, .cfo-lista') || fuera()) return;
    if ($$('tbody tr', t).length < 3 || $$('thead th', t).length < 2) return;
    t.dataset.cfo = '1';
    const doc = t.ownerDocument, env = t.closest('.tabla-env') || t, bar = doc.createElement('div'); bar.className = 'cfo-tabla';
    bar.appendChild(boton(doc, () => analizar(t), 'El CFO digital analiza este cuadro con sus filas y el contexto de la pantalla'));
    env.parentNode.insertBefore(bar, env);
  }
  function adjuntarConclusion(el) {
    if (!ACTIVO || el.dataset.cfo || el.closest('#drill, .cfo-pos, .mel-md, .cfo-ctx, nav, header, .cfo-selbar') || fuera()) return;
    if (el.matches('p.lead') && txt(el).length < 60) return;
    if (el.matches('.aviso') && el.closest('.kpis')) return;
    el.dataset.cfo = '1';
    const doc = el.ownerDocument;
    if (doc.defaultView.getComputedStyle(el).position === 'static') el.style.position = 'relative';
    const b = doc.createElement('button'); b.type = 'button'; b.className = 'cfo-ico'; b.textContent = 'CFO';
    b.title = 'Preguntale al CFO sobre esta conclusión'; b.setAttribute('aria-label', 'Preguntale al CFO');
    b.onclick = e => { e.preventDefault(); e.stopPropagation(); analizar(el); };
    el.appendChild(b);
  }
  /* los documentos donde buscar: el Tablero y cada iframe del mismo origen (plataforma embebida y app de cierre por proxy) */
  const OBS = new WeakSet();
  function documentos() {
    const out = [[document, $('#app')]];
    const bajar = (raiz, nivel) => {               // iframes del mismo origen, a cualquier profundidad (p. ej. /estados/ dentro de #/m/estados)
      if (nivel > 4) return;
      $$('iframe', raiz).forEach(f => {
        let d = null; try { d = f.contentDocument; } catch (e) { }
        if (!f.dataset.cfoCarga) { f.dataset.cfoCarga = '1'; f.addEventListener('load', () => setTimeout(barrer, 400)); }
        if (!d || !d.body || d.readyState === 'loading') return;
        estilos(d);
        if (!OBS.has(d)) {                  // el iframe cambia solo (pestañas, filtros): se vuelve a barrer
          OBS.add(d); let p = 0;
          new MutationObserver(() => { if (p) return; p = setTimeout(() => { p = 0; barrer(); }, 300); }).observe(d.body, { childList: true, subtree: true });
          d.addEventListener('paste', pegarGlobal, true); d.addEventListener('keydown', teclas, true);
          d.addEventListener('click', clicSel, true);
        }
        out.push([d, d.body]);
        bajar(d.body, nivel + 1);
      });
    };
    bajar($('#app') || document.body, 1);
    return out;
  }
  function candidatos(raiz) {
    return [...$$('[_echarts_instance_]', raiz), ...$$('table', raiz).filter(t => (t.matches('table.t, table.tabla') || raiz.ownerDocument !== document) && t.querySelector('thead') && $$('tbody tr', t).length >= 3),
      ...$$(CONCLUSIONES, raiz).filter(el => !(el.matches('p.lead') && txt(el).length < 60) && !el.closest('#drill, nav, header, .cfo-selbar, .cfo-lista, .mel-md'))];
  }
  function barrer() {
    if (!ACTIVO) return;
    documentos().forEach(([d, raiz]) => {
      if (!raiz) return;
      $$('[_echarts_instance_]', raiz).forEach(el => adjuntar(el));
      $$(d === document ? 'table.t, table.tabla' : 'table', raiz).forEach(adjuntarTabla);
      $$(CONCLUSIONES, raiz).forEach(adjuntarConclusion);
      if (SELECCIONANDO) marcarCandidatos(d, raiz);
    });
    posicion();
  }

  // ------------------------------------------------------------------ modo selección (el botón del mellizo): varios elementos, de varias pantallas
  const CLAVE_SEL = 'cfo_seleccion';
  let SEL = [], SELECCIONANDO = false;
  try { SEL = JSON.parse(sessionStorage.getItem(CLAVE_SEL) || '[]'); } catch (e) { SEL = []; }
  const guardarSel = () => { try { sessionStorage.setItem(CLAVE_SEL, JSON.stringify(SEL)); } catch (e) { SEL = SEL.slice(-6); } };
  const huella = el => {
    const d = el.ownerDocument, c = claseDe(el);
    const pos = candidatos(d === document ? ($('#app') || d.body) : d.body).filter(x => claseDe(x) === c).indexOf(el);
    return (d === document ? '' : 'if:' + (d.defaultView.location.pathname + d.defaultView.location.hash).slice(0, 80) + ':') + ruta() + '|' + c + '|' + pos + '|' + (c === 'conclusion' ? txt(el).slice(0, 40) : tituloCercano(el).slice(0, 40));
  };
  function marcarCandidatos(d, raiz) {
    estilos(d); d.body.classList.add('cfo-sel');
    candidatos(raiz).forEach(el => {
      if (el.classList.contains('cfo-cand')) { el.classList.toggle('cfo-marcado', SEL.some(s => s.huella === huella(el))); return; }
      el.classList.add('cfo-cand');
      if (d.defaultView.getComputedStyle(el).position === 'static') el.style.position = 'relative';
      const k = d.createElement('span'); k.className = 'cfo-check'; k.textContent = '✓'; el.appendChild(k);
      el.classList.toggle('cfo-marcado', SEL.some(s => s.huella === huella(el)));
    });
  }
  function clicSel(e) {
    if (!SELECCIONANDO) return;
    const t = e.target && e.target.closest ? e.target : null;
    const el = t && t.closest('.cfo-cand');        // el candidato más interno bajo el clic (si hay anidados, gana el de adentro)
    if (!el || t.closest('.cfo-selbar, #drill, .cfo-flot, #mel-fab')) return;
    e.preventDefault(); e.stopPropagation();
    const h = huella(el), i = SEL.findIndex(s => s.huella === h);
    if (i >= 0) SEL.splice(i, 1);
    else { if (SEL.length >= 12) { alert('Hasta 12 elementos por pregunta.'); return; } SEL.push(Object.assign(capturar(el), { huella: h })); }
    el.classList.toggle('cfo-marcado', i < 0); guardarSel(); pintarBarra();
  }
  function pintarFlotante() {
    let f = $('#cfo-flot');
    if (!SEL.length && !SELECCIONANDO) { if (f) f.parentNode.removeChild(f); return; }
    if (!f) { f = document.createElement('button'); f.id = 'cfo-flot'; f.type = 'button'; f.className = 'cfo-flot'; document.body.appendChild(f); }
    f.textContent = SEL.length ? `Preguntar (${SEL.length})` : 'Preguntar sin elegir';
    f.onclick = () => SEL.length ? abrirSeleccion() : (salirSeleccion(), preguntaLibre());
  }
  function pintarBarra() {
    pintarFlotante();
    let b = $('#cfo-selbar');
    if (!SELECCIONANDO && !SEL.length) { if (b) b.parentNode.removeChild(b); return; }
    if (!b) { b = document.createElement('div'); b.id = 'cfo-selbar'; b.className = 'cfo-selbar'; document.body.appendChild(b); }
    const pant = new Set(SEL.map(s => s.ruta)).size;
    b.innerHTML = `<span><b>${SEL.length}</b> elemento${SEL.length === 1 ? '' : 's'} elegido${SEL.length === 1 ? '' : 's'}${pant > 1 ? ' en ' + pant + ' pantallas' : ''}</span>
      ${SELECCIONANDO ? '<span class="ayuda">Tocá gráficos, tablas, KPIs o conclusiones; podés cambiar de pantalla y seguir sumando. Ctrl+V pega una foto. Esc sale.</span>' : ''}
      <button class="ir" data-b="ir">${SEL.length ? 'Preguntar' : 'Preguntar sin elegir'}</button>${SEL.length ? '<button data-b="limpiar">Limpiar</button>' : ''}
      <button data-b="${SELECCIONANDO ? 'salir' : 'elegir'}">${SELECCIONANDO ? 'Salir' : 'Seguir eligiendo'}</button>`;
    b.querySelector('[data-b="ir"]').onclick = () => SEL.length ? abrirSeleccion() : (salirSeleccion(), preguntaLibre());
    const l = b.querySelector('[data-b="limpiar"]'); if (l) l.onclick = () => { SEL.length = 0; guardarSel(); documentos().forEach(([d]) => $$('.cfo-marcado', d).forEach(x => x.classList.remove('cfo-marcado'))); pintarBarra(); };
    const s = b.querySelector('[data-b="salir"]'); if (s) s.onclick = salirSeleccion;
    const g = b.querySelector('[data-b="elegir"]'); if (g) g.onclick = entrarSeleccion;
  }
  function entrarSeleccion() { if (!ACTIVO) return; SELECCIONANDO = true; if (CTX && CTX.D) CTX.D.cerrar(); barrer(); pintarBarra(); }
  function salirSeleccion() {
    SELECCIONANDO = false;
    documentos().forEach(([d]) => { d.body && d.body.classList.remove('cfo-sel'); $$('.cfo-cand', d).forEach(el => { el.classList.remove('cfo-cand', 'cfo-marcado'); const k = el.querySelector(':scope > .cfo-check'); if (k) el.removeChild(k); }); });
    pintarBarra();
  }
  function abrirSeleccion() {
    const elems = SEL.map(s => { const o = Object.assign({}, s); delete o.huella; delete o.pantallas; return o; });
    const pan = Object.assign(contexto(), { grafico: elems.length + ' elementos elegidos: ' + elems.map(e => e.grafico).join(' · ').slice(0, 140) });
    SELECCIONANDO = false; pintarBarra();
    documentos().forEach(([d]) => d.body && d.body.classList.remove('cfo-sel'));
    abrirPanel('seleccion', pan, elems.length + ' elementos', { elementos: elems });
  }
  function teclas(e) { if (e.key === 'Escape' && SELECCIONANDO) { e.preventDefault(); salirSeleccion(); } }
  /* Ctrl+V de una imagen en cualquier lugar (fuera de un campo de texto o del panel): abre el panel con la foto */
  function pegarGlobal(e) {
    if (!ACTIVO) return;
    const t = e.target; if (t && (t.closest && (t.closest('#drill') || t.closest('textarea, input, [contenteditable]')))) return;
    const it = [...((e.clipboardData || {}).items || [])].find(i => /^image\//.test(i.type)); if (!it) return;
    e.preventDefault();
    leerImagen(it.getAsFile()).then(d => {
      if (SEL.length || SELECCIONANDO) { const elems = SEL.map(s => { const o = Object.assign({}, s); delete o.huella; delete o.pantallas; return o; }); SELECCIONANDO = false; pintarBarra();
        abrirPanel('seleccion', Object.assign(contexto(), { grafico: 'Foto y ' + elems.length + ' elementos elegidos' }), 'foto y selección', { elementos: elems.length ? elems : null, foto: d }); }
      else preguntaLibre(d);
    });
  }
  document.addEventListener('keydown', teclas, true);
  document.addEventListener('click', clicSel, true);      // modo selección: un solo manejador, toma el candidato más interno
  document.addEventListener('paste', pegarGlobal);

  // ------------------------------------------------------------------ consultas (bandeja que responde JPR)
  const md = t => window.MELLIZO && window.MELLIZO.md ? window.MELLIZO.md(t) : `<pre>${esc(t)}</pre>`;
  const fecha = s => (s || '').replace('T', ' ').slice(0, 16);
  const EST = { pendiente: 'av', 'en análisis': 'neu', respondida: 'ok', rechazada: 'no' };
  const est = s => `<span class="mel-est ${EST[s] || 'neu'}">${esc(s)}</span>`;
  async function get(url) { const r = await fetch(url, { credentials: 'same-origin' }); const j = await r.json().catch(() => ({})); if (!r.ok || j.error) throw new Error(j.error || ('Error ' + r.status)); return j; }

  /* lo que ve quien preguntó (Andrés): estado, respuesta validada y repreguntas */
  function verConsulta(id, nuevo) {
    const pintar = async c => {
      const { consulta: x } = await get('/api/agentes/consulta/' + id);
      const vivo = x.estado === 'pendiente' || x.estado === 'en análisis';
      c.innerHTML = `<h3>Consulta #${x.id} al CFO</h3><p>${est(x.estado)} <span style="color:var(--gris);font-size:12.5px">enviada el ${esc(fecha(x.fecha))}${x.ruta ? ' desde <a href="#/' + esc(x.ruta) + '">#/' + esc(x.ruta) + '</a>' : ''}</span></p>
        <div class="cfo-ctx"><b>${esc(x.titulo)}</b>${x.pregunta ? '<br>' + esc(x.pregunta) : ''}</div>
        ${(x.hilo_previo || []).map(h => `<details class="cfo-hilo"><summary>Antes: ${esc((h.pregunta || '').slice(0, 120))}</summary>${md(h.respuesta || '')}</details>`).join('')}
        ${x.estado === 'pendiente' ? '<div class="mel-reloj"><span class="t"><b style="font-size:18px">Pendiente de JPR</b></span></div><p class="cargando">En la bandeja de JPR. Te avisamos acá cuando esté respondida.</p>' : ''}
        ${x.estado === 'en análisis' ? (x.reloj && x.reloj.estado === 'corriendo' && window.MELLIZO_RELOJ ? window.MELLIZO_RELOJ.relojHTML({ id: 'q' + x.id, estado: 'corriendo', inicio: x.reloj.inicio, estimacion: x.reloj.estimacion, hijas: [], pasos: [] }) : '') + `<p class="cargando">${x.reloj && x.reloj.estado !== 'corriendo' ? 'El CFO terminó: JPR está revisando la respuesta antes de enviártela.' : 'JPR la está analizando con el CFO digital.'}</p>` : ''}
        ${x.estado === 'rechazada' ? `<div class="aviso"><b>No se respondió.</b> ${esc(x.nota || '')}</div>` : ''}
        ${x.estado === 'respondida' ? `<div class="mel-resp"><h4>Respuesta · validada por JPR · ${esc(fecha(x.fecha_respuesta))}</h4>${md(x.respuesta || '')}</div>
          <div class="sobre" style="margin-top:14px">Seguir preguntando sobre esto</div>
          <textarea id="cfo-rq" rows="3" style="width:100%;font:14px/1.5 var(--sans);border:1px solid var(--tinta);padding:10px;background:var(--papel);color:var(--tinta)" placeholder="Repregunta (va a la bandeja de JPR con este contexto)"></textarea>
          <div style="margin-top:8px"><button class="btn roja" id="cfo-rq-ir">Enviar la repregunta</button><span id="cfo-rq-msg" style="font-size:12.5px;color:var(--no);margin-left:8px"></span></div>` : ''}
        <p style="font-size:12px;color:var(--gris);margin-top:14px"><a href="#/consultas-cfo">Ver todas mis consultas</a></p>`;
      const b = $('#cfo-rq-ir', c);
      if (b) b.onclick = async () => { const p = $('#cfo-rq', c).value.trim(); if (!p) { $('#cfo-rq-msg', c).textContent = 'Escribí la repregunta.'; return; }
        b.disabled = true; try { await lanzar('pregunta', Object.assign(contexto(), { ruta: x.ruta, grafico: 'Repregunta sobre «' + x.titulo + '»' }), p, null, null, x.id); } catch (e) { b.disabled = false; $('#cfo-rq-msg', c).textContent = e.message; } };
      if (window.MELLIZO_RELOJ) window.MELLIZO_RELOJ.tic();
      if (vivo) setTimeout(() => { if (c.isConnected && $('#drill').classList.contains('abierto') && c.innerHTML.includes('Consulta #' + x.id + ' al CFO')) pintar(c).catch(() => { }); }, 15000);
    };
    if (nuevo === false) CTX.D.sumar('Consulta #' + id, pintar); else CTX.D.abrir('Consulta #' + id, pintar, true);
  }

  /* lo que ve JPR: correr con el CFO, revisar y editar, aprobar y enviar o rechazar con nota */
  function fichaJPR(id, alVolver) {
    CTX.D.abrir('Consulta #' + id, async function pintar(c) {
      const { consulta: x } = await get('/api/agentes/consulta/' + id);
      const corriendo = x.corrida_estado === 'corriendo';
      const p = x.pantalla || {};
      c.innerHTML = `<h3>Consulta #${x.id} · ${esc(x.usuario)}</h3><p>${est(x.estado)} <span style="color:var(--gris);font-size:12.5px">${esc(fecha(x.fecha))} · ${esc(x.tipo)}${x.ruta ? ' · <a href="#/' + esc(x.ruta) + '">#/' + esc(x.ruta) + '</a>' : ''}${x.imagen ? ' · con foto' : ''}</span></p>
        <div class="cfo-ctx"><b>${esc(x.titulo)}</b>${p.subtitulo ? ' · ' + esc(p.subtitulo) : ''}${p.texto ? '<br>«' + esc(String(p.texto).slice(0, 300)) + '»' : ''}${x.pregunta ? '<br><b>Pregunta:</b> ' + esc(x.pregunta) : ''}</div>
        ${(x.hilo_previo || []).length ? `<p style="font-size:12.5px;color:var(--gris)">Repregunta: sigue ${x.hilo_previo.length} respuesta${x.hilo_previo.length > 1 ? 's' : ''} anterior${x.hilo_previo.length > 1 ? 'es' : ''} del mismo hilo (el CFO las recibe).</p>` : ''}
        ${x.estado === 'respondida' || x.estado === 'rechazada' ? `<p style="font-size:12.5px;color:var(--gris)">${x.estado === 'respondida' ? 'Enviada' : 'Rechazada'} por ${esc(x.respondio || '')} el ${esc(fecha(x.fecha_respuesta))}${x.nota ? ': ' + esc(x.nota) : ''}.</p>` : `
        <p><button class="btn ${x.corrida ? '' : 'roja'}" id="cq-run" ${corriendo ? 'disabled' : ''}>${x.corrida ? 'Volver a correr con el CFO' : 'Correr con el CFO'}</button>
          ${x.corrida ? ` <button class="btn" id="cq-ver">Seguir la corrida #${x.corrida}</button> <span class="chico">${corriendo ? 'corriendo…' : esc(x.corrida_estado || '')}</span>` : ''}</p>`}
        <div class="sobre" style="margin-top:12px">${x.estado === 'respondida' ? 'Respuesta enviada' : 'Respuesta (revisala y editala antes de enviar)'}</div>
        <div id="cq-prev" class="cq-prev" style="max-width:860px;border-top:1px solid var(--tinta);border-bottom:1px solid var(--regla);padding:6px 0 14px;margin:6px 0 4px"></div>
        <details id="cq-ed" style="margin:6px 0" ${(x.estado === 'respondida' || x.estado === 'rechazada') || (x.borrador || '').trim() ? '' : 'open'}><summary style="cursor:pointer;font-size:12.5px;color:var(--azul,#1F4E79);font-weight:600">${x.estado === 'respondida' || x.estado === 'rechazada' ? 'Ver el texto original' : 'Editar el texto'}</summary>
        <textarea id="cq-tx" rows="16" style="width:100%;font:13px/1.5 var(--mono);border:1px solid var(--tinta);padding:10px;margin-top:6px;background:var(--papel);color:var(--tinta)" ${x.estado === 'respondida' || x.estado === 'rechazada' ? 'readonly' : ''} placeholder="${corriendo ? 'El CFO está trabajando; el borrador aparece acá cuando termina.' : 'Corré la consulta con el CFO o escribí la respuesta.'}">${esc(x.estado === 'respondida' ? x.respuesta : (x.borrador || ''))}</textarea>
        <span style="font-size:12px;color:var(--gris)">Lo que escribas acá se ve arriba tal como le va a llegar.</span></details>
        ${x.estado === 'respondida' || x.estado === 'rechazada' ? '' : `<div style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <button class="btn roja" data-a="aprobar">Aprobar y enviar</button><button class="btn" data-a="guardar">Guardar borrador</button>
          <input id="cq-nota" placeholder="Nota para quien preguntó (obligatoria para rechazar)" style="flex:1;min-width:200px;font:13px var(--sans);padding:6px 8px;border:1px solid var(--regla)">
          <button class="btn" data-a="rechazar">Rechazar con nota</button></div><span id="cq-msg" style="font-size:12.5px;color:var(--no)"></span>
          <p style="font-size:12px;color:var(--gris)">Nada le llega a ${esc(x.usuario)} hasta que tocás «Aprobar y enviar»; la verá con la leyenda «Validada por JPR».</p>`}`;
      const prev = () => { const v = $('#cq-tx', c).value; $('#cq-prev', c).innerHTML = v.trim() ? md(v) : '<p style="color:var(--gris);font-style:italic">Todavía no hay respuesta.</p>'; };
      $('#cq-tx', c).addEventListener('input', prev); prev();
      const run = $('#cq-run', c); if (run) run.onclick = async () => { run.disabled = true; try { await api('/api/agentes/consulta/' + id + '/correr', {}); pintar(c); avisos(); } catch (e) { run.disabled = false; alert(e.message); } };
      const ver = $('#cq-ver', c); if (ver) ver.onclick = async () => { await (window.MELLIZO.base && window.MELLIZO.base()); window.MELLIZO.seguir(CTX, x.corrida, false); };
      $$('[data-a]', c).forEach(b => b.onclick = async () => {
        try { await api('/api/agentes/consulta/' + id + '/responder', { accion: b.dataset.a, respuesta: $('#cq-tx', c).value, nota: $('#cq-nota', c).value });
          avisos(); if (b.dataset.a === 'guardar') { $('#cq-msg', c).style.color = 'var(--ok)'; $('#cq-msg', c).textContent = 'Borrador guardado.'; } else { pintar(c); alVolver && alVolver(); } }
        catch (e) { $('#cq-msg', c).style.color = 'var(--no)'; $('#cq-msg', c).textContent = e.message; }
      });
      if (corriendo) setTimeout(() => { if (c.isConnected && c.innerHTML.includes('Consulta #' + x.id + ' · ')) pintar(c).catch(() => { }); }, 15000);
    }, true);
  }

  async function vConsultas(app, ctx) {
    CTX = ctx || CTX; estilos();
    if (!MODO) { app.innerHTML = ctx.encab('4 · Qué prescribimos › Mellizo digital', 'Consultas al CFO', '') + '<div class="aviso">Tu usuario no tiene el CFO digital.</div>'; return; }
    const { consultas: L } = await get('/api/agentes/consultas');
    const jpr = MODO === 'abono';
    const pend = L.filter(x => x.estado === 'pendiente' || x.estado === 'en análisis');
    app.innerHTML = ctx.encab('4 · Qué prescribimos › Mellizo digital', jpr ? (pend.length ? `${pend.length} consulta${pend.length > 1 ? 's' : ''} de la Dirección esperan tu respuesta` : 'Consultas de la Dirección: al día') : 'Mis consultas al CFO',
      jpr ? 'Lo que la Dirección le preguntó al CFO desde su link: el gráfico o la conclusión con sus datos y el contexto de la pantalla. Corré cada una con el CFO, revisá y editá la respuesta y enviala; nada sale sin tu aprobación.'
        : 'Lo que le preguntaste al CFO desde cada gráfico y conclusión. JPR las corre con el CFO digital, revisa la respuesta y te la envía validada.') +
      `<div class="kpis k4">${[ctx.kpi('Pendientes', String(L.filter(x => x.estado === 'pendiente').length), 'esperan a JPR', 'av'), ctx.kpi('En análisis', String(L.filter(x => x.estado === 'en análisis').length), 'el CFO trabaja'),
        ctx.kpi('Respondidas', String(L.filter(x => x.estado === 'respondida').length), 'validadas por JPR', 'ok'), ctx.kpi('Rechazadas', String(L.filter(x => x.estado === 'rechazada').length), 'con nota')].join('')}</div>
      ${L.length ? `<div class="tabla-env" style="max-height:640px"><table class="t"><thead><tr><th>#</th><th>Fecha</th>${jpr ? '<th>Quién</th>' : ''}<th>Sobre</th><th>Pregunta</th><th>Pantalla</th><th>Estado</th></tr></thead><tbody>
        ${L.map(x => `<tr class="clic" data-q="${x.id}"><td>${x.id}</td><td>${esc(fecha(x.fecha))}</td>${jpr ? `<td class="izq">${esc(x.usuario)}</td>` : ''}<td class="izq">${esc(x.titulo)}${x.hilo ? ' <span class="chico">repregunta</span>' : ''}</td><td class="izq">${esc((x.pregunta || '').slice(0, 110))}</td><td class="izq">${x.ruta ? '#/' + esc(x.ruta) : ''}</td><td>${est(x.estado)}${!jpr && x.estado === 'respondida' && !x.leida ? ' <b style="color:var(--roja)">nueva</b>' : ''}</td></tr>`).join('')}</tbody></table></div>`
        : `<p class="mel-vacio" style="color:var(--gris);font-style:italic">Todavía no hay consultas. ${jpr ? '' : 'Tocá «Analizar con el CFO» en cualquier gráfico, o «CFO» al lado de una conclusión.'}</p>`}
      ${jpr ? '' : '<p style="margin-top:16px"><button class="btn roja" id="cq-nueva">Hacer una pregunta libre</button></p>'}`;
    $$('[data-q]', app).forEach(t => t.onclick = () => jpr ? fichaJPR(+t.dataset.q, () => vConsultas(app, ctx)) : verConsulta(+t.dataset.q));
    const nv = $('#cq-nueva', app); if (nv) nv.onclick = preguntaLibre;
  }

  /* aviso con contador: a JPR las consultas que esperan; a la Dirección las respuestas nuevas */
  async function avisos() {
    if (!MODO) return;
    let n = 0, t = '';
    try {
      if (MODO === 'abono') { const e = await get('/api/agentes/estado'); n = (e.consultas || {}).pendiente || 0; t = n === 1 ? '1 consulta de la Dirección' : n + ' consultas de la Dirección'; }
      else { const { consultas: L } = await get('/api/agentes/consultas'); n = L.filter(x => x.estado === 'respondida' && !x.leida).length; t = n === 1 ? '1 respuesta nueva del CFO' : n + ' respuestas nuevas del CFO'; }
    } catch (e) { return; }
    let a = $('#cfo-aviso');
    if (!n) { if (a) a.style.display = 'none'; return; }
    if (!a) { a = document.createElement('a'); a.id = 'cfo-aviso'; a.className = 'cfo-aviso'; a.href = '#/consultas-cfo'; document.body.appendChild(a); }
    a.style.display = ''; a.innerHTML = `<b>${n}</b> ${esc(t.replace(/^\d+ /, ''))}`;
  }

  /* repreguntas en el panel de una corrida del CFO (abono): sigue la conversación con el mismo contexto */
  const ES_CFO = /^(Analizar con el CFO|Preguntale al CFO|Repregunta al CFO|El CFO determina|Consulta #)/;
  function repreguntar(cuerpo, c, vivo) {
    if (MODO !== 'abono' || vivo || !c || !ES_CFO.test(c.tarea || '') || /^Consulta #/.test(c.tarea || '')) return;
    const d = document.createElement('div');
    d.innerHTML = `<div class="sobre" style="margin-top:16px">Seguir preguntando sobre esto</div>
      <textarea rows="3" style="width:100%;font:14px/1.5 var(--sans);border:1px solid var(--tinta);padding:10px;background:var(--papel);color:var(--tinta)" placeholder="Repregunta: el CFO la recibe con el gráfico, su contexto y esta respuesta"></textarea>
      <div style="margin-top:8px"><button class="btn roja">Repreguntar</button><span style="font-size:12.5px;color:var(--no);margin-left:8px"></span></div>`;
    const resp = cuerpo.querySelector('.mel-resp'); (resp || cuerpo.querySelector('details') || cuerpo.lastChild).after(d);
    const [tx, b, m] = [d.querySelector('textarea'), d.querySelector('button'), d.querySelector('span')];
    b.onclick = async () => { const p = tx.value.trim(); if (!p) { m.textContent = 'Escribí la repregunta.'; return; } b.disabled = true;
      try { const r = await api('/api/agentes/analizar', { tipo: 'repregunta', anterior: c.id, pregunta: p, pantalla: {} }); window.MELLIZO.seguir(CTX, r.corrida, false); }
      catch (e) { b.disabled = false; m.textContent = e.message; } };
  }

  // ------------------------------------------------------------------ el CFO en la posición financiera óptima
  function posicion() {
    const r = ruta();
    if (!/^(posicion-optima|modelo-posicion)$/.test(r) || $('#cfo-pos')) return;
    const app = $('#app'), baj = $('.bajada', app) || $('h1.tit', app);
    if (!baj) return;
    const d = document.createElement('div'); d.id = 'cfo-pos'; d.className = 'cfo-pos';
    d.innerHTML = `<div class="sobre">El CFO en la decisión</div>
      <p>El modelo calcula; el CFO decide con fundamento. Explica qué propone el modelo y por qué, lo discute (supuestos, costos a confirmar, error medido en el seguimiento y el backtest), lo cruza con la caja real, el dólar futuro, la macro, la normativa cambiaria y la biblioteca de JPR, y deja la posición propuesta en la bandeja para que la apruebe la persona.</p>
      <button class="btn roja" type="button">Que el CFO determine la posición</button>`;
    baj.parentNode.insertBefore(d, baj.nextSibling);
    d.querySelector('button').onclick = () => {
      const pan = Object.assign(contexto(), { grafico: 'Posición financiera óptima', subtitulo: 'pesos, dólares, FCI, futuro y alternativas operativas · USD · a 90 días' });
      CTX.D.abrir('CFO · posición financiera', async c => {
        c.innerHTML = `<h3>El CFO determina la posición financiera</h3>
          <p class="lead">Trae el óptimo, el modelo de calce, la posición cambiaria del balance, el backtest y el seguimiento de errores; discute el modelo y propone la posición con su efecto en EVA y caja. La propuesta queda en la bandeja: decide la persona.</p>
          <textarea id="cfo-tx" rows="3" style="width:100%;font:14px/1.5 var(--sans);border:1px solid var(--tinta);padding:10px;background:var(--papel);color:var(--tinta)" placeholder="Indicación opcional (por ejemplo: con λ = 1, o con 2 M de pagos a Corteva en diciembre)"></textarea>
          <div style="margin-top:10px"><button class="btn roja" id="cfo-ir">Determinar la posición</button><span id="cfo-msg" style="font-size:12.5px;color:var(--no);margin-left:8px"></span></div>`;
        const ir = $('#cfo-ir', c);
        ir.onclick = async () => { ir.disabled = true; try { await lanzar('posicion', pan, $('#cfo-tx', c).value.trim(), null, 'dir_ayf'); } catch (e) { ir.disabled = false; $('#cfo-msg', c).textContent = e.message; } };
      }, true);
    };
  }

  // ------------------------------------------------------------------ arranque: sólo si el servidor dice abono local sin ingreso
  async function iniciar() {
    try {
      const r = await fetch('/api/agentes/estado', { credentials: 'same-origin' });
      const e = r.ok ? await r.json() : {};
      MODO = e && e.cfo_modo === 'abono' && ['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname) ? 'abono'
        : e && e.cfo_modo === 'bandeja' ? 'bandeja' : null;
    } catch (x) { MODO = null; }
    ACTIVO = !!MODO;
    window.CFO.activo = ACTIVO; window.CFO.modo = MODO;
    if (!ACTIVO) return;
    estilos();
    CTX = (window.TABLERO && window.TABLERO.ctx) || CTX;
    /* el botón del mellizo entra en modo selección (en la bandeja de la Dirección también: la consulta va a JPR) */
    const fab = $('#mel-fab');
    if (fab) { fab.textContent = MODO === 'bandeja' ? 'Preguntale al CFO' : 'Preguntale al mellizo'; fab.title = 'Elegí uno o varios gráficos, tablas o conclusiones (de esta pantalla y de otras) y preguntale al CFO'; fab.onclick = () => SELECCIONANDO ? salirSeleccion() : entrarSeleccion(); }
    if (SEL.length) pintarBarra();
    avisos(); setInterval(avisos, 60000);
    let pend = 0;
    new MutationObserver(() => { if (pend) return; pend = setTimeout(() => { pend = 0; barrer(); }, 250); }).observe(document.body, { childList: true, subtree: true });
    barrer();
  }
  window.CFO = { adjuntar, activo: false, modo: null, contexto, serieDe, zonaFoto, leerImagen, repreguntar, preguntaLibre, entrarSeleccion, salirSeleccion, barrer };
  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['consultas-cfo', 'Consultas al CFO', (app, ctx) => vConsultas(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Mellizo digital', [['consultas-cfo', 'Consultas al CFO']]]);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(iniciar, 0)); else setTimeout(iniciar, 0);
})();
