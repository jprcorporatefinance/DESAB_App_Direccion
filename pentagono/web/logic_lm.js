/* Tablero de la Dirección · Motor de reglas tipo Logic-LM (28/11/2026, pedido de JPR; libro «Finanzas Neurosimbólicas», cap. 18).
   Pregunta del Directorio → consulta formal (modelo de lenguaje, con autocorrección) → reglas que se dispararon → cálculo determinístico
   con sus valores → resultado → interpretación verificada (ninguna cifra fuera de la traza). Por decisión: inversión, financiamiento,
   capital de trabajo y dividendos. Gráficos: cascadas, barras, líneas con cinta, dispersión; globo con la cuenta en cada marca y drill.
   Datos: /api/pentagono/logic y POST /api/pentagono/logic/preguntar (pentagono/logic_lm.py). Registro: RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const AZUL = '#1F4E79', AZUL2 = '#4F7AA8', AZUL3 = '#9DB4CC', VERDE = '#2B8A3E', NEG = '#9B2335', GRIS = '#8C8C8C', TINTA = '#121212', GRILLA = '#E6E3DD';
  const nf = (v, d = 2) => v == null || !isFinite(v) ? '–' : Number(v).toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const sg = v => v > 0 ? '+' : v < 0 ? '−' : '';
  const M = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v), d) + ' M';
  const Ms = (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v), d) + ' M';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const DEC = { inversion: 'Inversión', financiamiento: 'Financiamiento', capital_trabajo: 'Capital de trabajo', dividendos: 'Política de dividendos' };
  const TIPO = { clarion: 'Clarion', app: 'App (lee Clarion)', supuesto: 'Supuesto' };
  const charts = [];
  const fmtU = (v, u) => u === 'M USD' || u === 'M USD/año' ? M(v) : u === 'tanto por uno' ? nf(v * 100, 2) + ' %' : u === '0/1' ? (v >= 1 ? 'sí' : 'no') : nf(v, 2) + (u ? ' ' + u : '');

  function estilos() {
    if ($('#ll-estilos')) return;
    const s = document.createElement('style'); s.id = 'll-estilos';
    s.textContent = `
.ll{max-width:1120px}
.ll-kick{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.09em;color:var(--tinta2);display:flex;align-items:center;gap:8px;margin:0 0 6px}
.ll-kick i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.ll h1{font:400 42px/1.08 var(--serif);letter-spacing:-.02em;margin:4px 0 10px;max-width:1000px}
.ll .baj{font:italic 19px/1.45 var(--serif);color:var(--tinta2);margin:0 0 8px;max-width:920px}
.ll .firma{font:600 11.5px var(--sans);color:var(--gris);text-transform:uppercase;letter-spacing:.07em;margin:6px 0 18px}
.ll-cifras{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:14px 0 18px}
.ll-cifra{padding:12px 16px 12px 0}.ll-cifra+.ll-cifra{padding-left:16px;border-left:1px solid var(--grilla)}
.ll-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.ll-cifra .v{font:400 32px/1.15 var(--serif);color:${AZUL};margin:4px 0}.ll-cifra .d{font-size:12.5px;color:var(--tinta2)}
@media(max-width:900px){.ll-cifras{grid-template-columns:1fr 1fr}.ll-cifra:nth-child(3){padding-left:0;border-left:0}.ll h1{font-size:30px}}
.ll-pasos{display:grid;grid-template-columns:repeat(5,1fr);gap:0;border-top:1px solid var(--tinta);margin:12px 0 18px}
.ll-paso{padding:10px 14px 10px 0}.ll-paso+.ll-paso{padding-left:14px;border-left:1px solid var(--grilla)}
.ll-paso .nn{font:400 26px/1 var(--serif);color:${AZUL}}.ll-paso .tt{font:700 12px var(--sans);text-transform:uppercase;letter-spacing:.06em;margin:4px 0}
.ll-paso .dd{font:14px/1.45 var(--serif);color:var(--tinta2)}
@media(max-width:900px){.ll-pasos{grid-template-columns:1fr}.ll-paso+.ll-paso{padding-left:0;border-left:0;border-top:1px solid var(--grilla)}}
.ll-sec{border-top:2px solid var(--tinta);margin-top:38px;padding-top:8px;scroll-margin-top:90px}
.ll-sec h2{font:400 28px/1.18 var(--serif);margin:4px 0 6px;max-width:1000px}
.ll-porque{font:15px/1.55 var(--serif);max-width:950px;margin:10px 0 6px}
.ll-porque b{font-family:var(--sans);font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-right:6px}
.ll-graf{position:relative;border-top:1px solid var(--tinta);padding-top:10px;margin:10px 0 6px}
.ll-graf:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.ll-graf h3{font:700 15px var(--sans);margin:4px 0 2px}.ll-graf .sub{font-size:12.5px;color:var(--gris);margin:0 0 6px}
.ll-graf .lz{width:100%;height:300px}.ll-graf .fte{font-size:11.5px;color:var(--gris);margin-top:4px}
.ll-tab{width:100%;border-collapse:collapse;font-size:12.8px;margin:8px 0}
.ll-tab th{text-align:left;font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--tinta2);border-bottom:1px solid var(--tinta);padding:6px 8px 6px 0}
.ll-tab td{border-bottom:1px solid var(--grilla);padding:6px 8px 6px 0;vertical-align:top}.ll-tab td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.ll-si{color:${AZUL};font-weight:700}.ll-no{color:${NEG};font-weight:700}
.ll-badge{display:inline-block;font:700 10px var(--sans);text-transform:uppercase;letter-spacing:.05em;padding:1px 6px;border:1px solid currentColor}
.ll-badge.clarion{color:${VERDE}}.ll-badge.app{color:${AZUL}}.ll-badge.supuesto{color:${GRIS}}
.ll-ej{border-top:1px solid var(--tinta);margin:16px 0 0;padding-top:8px}
.ll-ej summary{cursor:pointer;font:500 18px/1.35 var(--serif);list-style:none}.ll-ej summary::-webkit-details-marker{display:none}
.ll-ej summary .q{color:var(--tinta)}.ll-ej summary .r{display:block;font:13px var(--sans);color:var(--tinta2);margin-top:3px}
.ll-et{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin:14px 0 4px;display:flex;gap:8px;align-items:baseline}
.ll-et span{font:400 22px/1 var(--serif);color:${AZUL};letter-spacing:0}
.ll-json{font:12px/1.5 var(--mono,monospace);background:transparent;border-left:2px solid var(--grilla);padding:6px 10px;white-space:pre-wrap;margin:4px 0;max-height:260px;overflow:auto}
.ll-resp{font:16px/1.6 var(--serif);border-top:1px solid var(--tinta);border-bottom:1px solid var(--tinta);padding:10px 0;margin:6px 0}
.ll-resp.esp{border-top:2px solid ${VERDE}}
.ll-mal{color:${NEG};font-weight:700;text-decoration:underline}
.ll-btn{border:1px solid var(--tinta);background:var(--papel);color:var(--tinta);padding:6px 14px;font:600 12px var(--sans);cursor:pointer}
.ll-btn:hover{background:var(--tinta);color:#fff}
.ll-preg{display:flex;gap:10px;margin:10px 0}.ll-preg input{flex:1;border:0;border-bottom:1px solid var(--tinta);font:16px var(--serif);padding:6px 2px;background:transparent}
.ll-onts{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:10px 0}@media(max-width:1000px){.ll-onts{grid-template-columns:1fr 1fr}}@media(max-width:640px){.ll-onts{grid-template-columns:1fr}}
.ll-ont{border-top:4px solid;padding:8px 0 6px;font-size:12.5px}.ll-ont-k{font:600 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--tinta2);display:flex;justify-content:space-between;gap:6px}
.ll-ont-k em{font-style:normal}.ll-ont-t{font:500 17px/1.25 var(--serif);margin:4px 0 6px}.ll-oc{display:grid;grid-template-columns:78px 1fr;gap:6px;border-top:1px solid var(--grilla);padding:3px 0;line-height:1.4}
.ll-oc span{font:700 9.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--gris);padding-top:2px}.ll-oc code{font-size:11px}.ll-ont-m{margin-top:5px;font:italic 13px/1.4 var(--serif);color:var(--tinta2)}
.ll-mapa-dom{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 4px}.ll-mapa-dom button{border:1px solid var(--grilla);background:transparent;font:600 11.5px var(--sans);padding:4px 10px;cursor:pointer}.ll-mapa-dom button.on{border-color:var(--tinta);background:var(--tinta);color:#fff}
.ll-mapa-ley{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--tinta2);margin:2px 0 6px}.ll-mapa-ley i{display:inline-block;width:10px;height:10px;margin-right:5px;vertical-align:-1px}
.ll-dos{display:grid;grid-template-columns:1fr 1fr;gap:28px}
.ll-p5{border-top:2px solid var(--tinta);margin:14px 0 6px}
.ll-p5-cab{display:flex;flex-wrap:wrap;gap:6px 18px;align-items:baseline;font:12.5px var(--sans);color:var(--tinta2);padding:8px 0;border-bottom:1px solid var(--grilla)}
.ll-p5-cab b{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--tinta)}
.ll-p5-fila{display:grid;grid-template-columns:150px minmax(0,1fr);gap:0 22px;border-bottom:1px solid var(--grilla);padding:14px 0}
.ll-p5-n{font:400 38px/1 var(--serif);color:${AZUL}}.ll-p5-t{font:700 12px var(--sans);text-transform:uppercase;letter-spacing:.07em;margin:6px 0 2px}
.ll-p5-ok{font:600 11.5px var(--sans);color:${AZUL}}.ll-p5-ok.no{color:${NEG}}
.ll-p5-d{font:13px/1.4 var(--serif);color:var(--tinta2);margin-top:4px}
.ll-p5-q{font:italic 21px/1.35 var(--serif);margin:0 0 10px}
.ll-chips{display:flex;flex-wrap:wrap;gap:8px}.ll-chip{border:1px solid var(--tinta);padding:4px 10px;font:13px/1.35 var(--sans);background:var(--papel)}
.ll-chip i{font-style:normal;font:700 10px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--gris);display:block}
.ll-chip.esp{border-color:${VERDE};border-width:2px}.ll-chip.ok{border-color:${AZUL};color:${AZUL}}.ll-chip.no{border-color:${NEG};color:${NEG}}
.ll-p5-resp{font:19px/1.55 var(--serif);border-left:3px solid ${VERDE};padding:4px 0 4px 14px;margin:0}
.ll-p5-resp mark{background:transparent;color:inherit;border-bottom:2px solid ${VERDE};font-weight:600;padding:0 1px}
.ll-traza{display:flex;flex-wrap:wrap;align-items:stretch;gap:10px 0}
.ll-tz{border-top:2px solid var(--tinta);padding:6px 10px 6px 0;width:190px;font-size:12.5px;line-height:1.35}
.ll-tz.fin{border-top:3px solid ${VERDE}}.ll-tz b{font:700 13px var(--sans);display:block}.ll-tz .v{font:400 22px/1.15 var(--serif);color:${AZUL};margin:2px 0}
.ll-tz.fin .v{color:${VERDE}}.ll-tz code{font-size:11px;color:var(--tinta2);display:block;word-break:break-word}.ll-tz .c{color:var(--gris);font-size:11.5px;margin-top:3px}
.ll-tz-fl{align-self:center;font:22px var(--serif);color:var(--gris);padding:0 10px}
@media(max-width:760px){.ll-p5-fila{grid-template-columns:1fr}.ll-tz{width:100%}.ll-tz-fl{display:none}}
.ll-sctl{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px 18px;border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);padding:10px 0 12px;margin:10px 0 4px;align-items:end}
.ll-sctl label{display:block;font:700 10px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris);margin-bottom:3px}
.ll-sctl select,.ll-sctl input{width:100%;box-sizing:border-box;font:15px var(--serif);border:0;border-bottom:1px solid var(--tinta);background:transparent;padding:4px 2px;color:var(--tinta)}
.ll-sctl .ancho2{grid-column:span 2}
.ll-sctl .cfo-bar,.ll-sctl .cfo-btn{display:none!important}
@media(max-width:900px){.ll-sctl{grid-template-columns:1fr 1fr}.ll-sctl .ancho2{grid-column:span 2}}
.ll-spres{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 2px}.ll-spres button{border:1px solid var(--grilla);background:transparent;font:600 11.5px var(--sans);padding:4px 10px;cursor:pointer}
.ll-spres button:hover{border-color:var(--tinta)}
.ll-sumb{list-style:none;padding:0;margin:6px 0 0;font:14px/1.45 var(--serif)}.ll-sumb li{border-top:1px solid var(--grilla);padding:5px 0}
.ll-sumb b{font-family:var(--sans);font-size:12px}@media(max-width:900px){.ll-dos{grid-template-columns:1fr}}
`;
    document.head.appendChild(s);
  }
  const tip = { backgroundColor: '#fff', borderColor: TINTA, borderWidth: 1, extraCssText: 'border-radius:0;max-width:400px;white-space:normal', textStyle: { color: TINTA, fontSize: 12 } };
  const ejeX = d => ({ type: 'category', data: d, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { color: '#3D3D3D', fontSize: 10.5, interval: 0, width: 96, overflow: 'break' } });
  const ejeY = f => ({ type: 'value', axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { color: '#3D3D3D', fontSize: 10.5, formatter: f } });
  function chart(el, opt) { const c = echarts.init(el, null, { renderer: 'svg' }); c.setOption(Object.assign({ animation: false, grid: { left: 54, right: 24, top: 26, bottom: 64 } }, opt)); charts.push(c); return c; }
  function barras(el, items, { fmt = v => nf(v, 2), onClick } = {}) {
    const c = chart(el, { tooltip: { ...tip, trigger: 'item', formatter: p => `<b>${esc(items[p.dataIndex].n)}</b><div style="margin-top:4px;color:#333">${items[p.dataIndex].op}</div>` },
      xAxis: ejeX(items.map(i => i.n)), yAxis: ejeY(fmt),
      series: [{ type: 'bar', barMaxWidth: 40, data: items.map(i => ({ value: i.v, itemStyle: { color: i.color || AZUL } })), label: { show: true, position: 'top', formatter: p => items[p.dataIndex].etq || fmt(p.value), fontSize: 10, color: TINTA },
        markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } }] });
    if (onClick) c.on('click', p => onClick(p.dataIndex));
  }
  function cascada(el, pasos) {
    let acc = 0; const base = [], val = [], col = [];
    pasos.forEach(p => { if (p.total) { base.push(Math.min(0, p.v)); val.push(Math.abs(p.v)); col.push(p.especial ? VERDE : AZUL); acc = p.v; } else { const a = acc, b = acc + p.v; base.push(Math.min(a, b)); val.push(Math.abs(p.v)); col.push(p.v >= 0 ? AZUL2 : NEG); acc = b; } });
    chart(el, { tooltip: { ...tip, trigger: 'item', formatter: q => { const p = pasos[q.dataIndex]; return `<b>${esc(p.n)}</b><br>${Ms(p.v, 3)}<div style="margin-top:4px;color:#333">${esc(p.op || '')}</div>`; } },
      xAxis: ejeX(pasos.map(p => p.n)), yAxis: ejeY(v => nf(v, 1)),
      series: [{ type: 'bar', stack: 'c', silent: true, itemStyle: { color: 'transparent' }, data: base, tooltip: { show: false } },
        { type: 'bar', stack: 'c', barMaxWidth: 50, data: val.map((v, i) => ({ value: v, itemStyle: { color: col[i] } })), label: { show: true, position: 'top', formatter: q => Ms(pasos[q.dataIndex].v), fontSize: 10.5, color: TINTA } }] });
  }

  // ---------------------------------------------------------------- piezas
  const graf = (id, t, sub, fte, alto = 300) => `<div class="ll-graf"><h3>${esc(t)}</h3><p class="sub">${esc(sub)}</p><div class="lz" id="${id}" style="height:${alto}px"></div><div class="fte">Fuente: ${esc(fte)}</div></div>`;
  const porque = t => `<p class="ll-porque"><b>Por qué este gráfico</b>${t}</p>`;
  const fuentesTxt = fs => fs.map(f => `${esc(f.libro)}${f.autor ? ', ' + esc(f.autor) : ''}${f.capitulo ? ', cap. ' + f.capitulo : ''}${f.pagina ? ', pág. ' + f.pagina : ''}${f.doc ? ` <span style="color:var(--gris)">(DOC ${f.doc})</span>` : ''}`).join(' · ');
  function holguraRel(r) { const den = Math.max(Math.abs(r.umbral), Math.abs(r.valor), 1e-6); return Math.max(-1, Math.min(1, r.holgura / den)); }
  function opRegla(r, pref = 'valor') {
    const vars = Object.entries(r.variables || {}).map(([k, v]) => `${k} = ${typeof v === 'number' ? nf(v, 4) : esc(v)}`).join('; ');
    return `<b>${esc(r.id)} · ${esc(r.nombre)}</b><br>${esc(r.expr)} = ${nf(r[pref], 4)} ${esc(r.op)} ${nf(r.umbral, 4)} → ${r.cumple ? 'cumple' : 'no cumple'}<br><span style="color:#555">${esc(vars)}</span>`;
  }
  function marcar(texto, malos) { let t = esc(texto); (malos || []).forEach(m => { t = t.split(esc(m)).join(`<span class="ll-mal" title="No salió del cálculo">${esc(m)}</span>`); }); return t; }

  function bloqueEjemplo(e, i, ctx) {
    if (e.error) return `<details class="ll-ej"><summary><span class="q">${esc(e.pregunta)}</span><span class="r">${esc(e.error)}</span></summary></details>`;
    const r = e.resultado, f = e.formulacion, it = e.interpretacion, s = r.escenario, b = r.base;
    const ultimo = it.borradores[it.borradores.length - 1];
    return `<details class="ll-ej" ${i === 0 ? 'open' : ''} data-ej="${i}"><summary><span class="q">«${esc(e.pregunta)}»</span>
      <span class="r">EVA ${Ms(b.eva_esc)} → ${Ms(s.eva_esc)} · ${r.cumplen} de ${r.reglas.length} reglas se cumplen${r.violan.length ? ' · no: ' + r.violan.join(', ') : ''} · ${ultimo.aprobado ? 'respuesta verificada' : 'sin respuesta verificada'}</span></summary>
      <div class="ll-et"><span>1</span>Formulación · el modelo traduce la pregunta</div>
      ${f.intentos.map(x => `<div style="font-size:12.5px;color:var(--tinta2)">Intento ${x.intento} · ${esc(x.traductor)} ${x.errores.length ? '· <span class="ll-no">rechazado:</span> ' + x.errores.map(esc).join(' ') : '· <span class="ll-si">válido</span>'}</div>`).join('')}
      <pre class="ll-json">${esc(JSON.stringify(f.consulta, null, 1))}</pre>
      <div class="ll-et"><span>2</span>Reglas que se dispararon</div>
      <div class="lz" id="ll-h${i}" style="height:250px"></div>
      <div class="ll-et"><span>3</span>Cálculo determinístico · del EVA de EJ26 al del escenario</div>
      <div class="ll-dos"><div class="lz" id="ll-c${i}" style="height:260px"></div>
      <div><table class="ll-tab"><thead><tr><th>Variable</th><th>Base</th><th>Escenario</th></tr></thead><tbody>
      ${[['Ventas', 'ventas_esc', M], ['EBIT', 'ebit_esc', M], ['NOPAT repetible', 'nopat_esc', M], ['Capital', 'K_esc', M], ['ROIC', 'roic_esc', v => nf(v * 100, 2) + ' %'], ['EVA', 'eva_esc', Ms], ['Caja libre', 'caja_libre_esc', M], ['Z″', 'z2_esc', v => nf(v, 2)], ['Distancia de Merton (3 años)', 'dmf', v => nf(v, 2)], ['Default a 3 años', 'pd3', v => nf(v * 100, 1) + ' %']]
        .map(([t, k, fm]) => `<tr><td>${t}</td><td class="n">${fm(b[k])}</td><td class="n">${fm(s[k])}</td></tr>`).join('')}</tbody></table>
      <button class="ll-btn" data-traza="${i}">Ver la traza completa (${r.traza.length} pasos)</button></div></div>
      <div class="ll-et"><span>4</span>Resultado · regla por regla</div>
      <table class="ll-tab"><thead><tr><th></th><th>Regla</th><th>Base</th><th>Escenario</th><th>Umbral</th><th>¿Cumple?</th><th>Fuente</th></tr></thead><tbody>
      ${r.reglas.map(x => `<tr><td>${x.id}</td><td>${esc(x.nombre)}${x.supuesto ? `<div style="font-size:11px;color:var(--gris)">supuesto: ${esc(x.supuesto)}</div>` : ''}</td><td class="n">${nf(x.valor_base, 3)}</td><td class="n">${nf(x.valor, 3)}</td><td class="n">${esc(x.op)} ${nf(x.umbral, 3)}</td><td>${x.cumple ? '<span class="ll-si">Sí</span>' : '<span class="ll-no">No</span>'}</td><td style="font-size:11.5px">${fuentesTxt(x.fuentes)}</td></tr>`).join('')}</tbody></table>
      <div class="ll-et"><span>5</span>Interpretación verificada</div>
      ${it.borradores.map(x => `<div style="font-size:12px;color:var(--tinta2);margin-top:6px">Borrador ${x.borrador} · ${esc(x.redactor)} · ${x.aprobado ? `<span class="ll-si">aprobado</span>: ${x.cifras.length} cifras, todas en la traza` : `<span class="ll-no">rechazado</span>: ${x.rechazadas.map(esc).join(', ')} no salieron del cálculo`}</div>
        <div class="ll-resp ${x.aprobado ? 'esp' : ''}">${marcar(x.texto, x.rechazadas)}</div>`).join('')}
    </details>`;
  }
  function pintarEjemplo(e, i, ctx) {
    if (e.error) return;
    const r = e.resultado, s = r.escenario, b = r.base, w = r.reglas.length ? null : null;
    barras($('#ll-h' + i), r.reglas.map(x => ({ n: x.id, v: holguraRel(x), color: x.cumple ? AZUL : NEG, etq: x.cumple ? '✓' : '✗', op: opRegla(x) })), { fmt: v => nf(v, 1) });
    const wacc = r.traza.find(t => t.var === 'eva_esc'); const wv = (b.nopat_esc - b.eva_esc) / b.K_esc;
    const dN = s.nopat_esc - b.nopat_esc, dC = -wv * (s.K_esc - b.K_esc);
    cascada($('#ll-c' + i), [{ n: 'EVA EJ26', v: b.eva_esc, total: true, op: `NOPAT ${nf(b.nopat_esc, 3)} − WACC ${nf(wv * 100, 2)} % × K ${nf(b.K_esc, 2)}` },
      { n: 'Δ NOPAT', v: dN, op: `NOPAT del escenario ${nf(s.nopat_esc, 3)} − base ${nf(b.nopat_esc, 3)}` },
      { n: 'Δ cargo de capital', v: dC, op: `−WACC ${nf(wv * 100, 2)} % × (K ${nf(s.K_esc, 2)} − ${nf(b.K_esc, 2)})` },
      { n: 'EVA escenario', v: s.eva_esc, total: true, especial: s.eva_esc > b.eva_esc, op: wacc ? wacc.op : '' }]);
  }
  function verTraza(ctx, e) {
    ctx.D.abrir('Traza del cálculo · ' + e.pregunta, async el => {
      el.innerHTML = `<div class="ll" style="max-width:none"><div class="ll-kick"><i></i>Razonamiento simbólico · motor determinístico</div>
        <p style="font:italic 15px/1.5 var(--serif)">Cada paso con su fórmula y la cuenta con los valores. Mismo pedido, mismo resultado.</p>
        <table class="ll-tab"><thead><tr><th>Variable</th><th>Fórmula</th><th>Cuenta</th><th>Valor</th></tr></thead><tbody>
        ${e.resultado.traza.map(t => `<tr><td><b>${esc(t.var)}</b></td><td>${esc(t.formula)}</td><td style="font-family:var(--mono,monospace);font-size:11.5px">${esc(t.op)}</td><td class="n">${nf(t.valor, 4)}</td></tr>`).join('')}</tbody></table></div>`;
    });
  }
  function drillRegla(ctx, r) {
    ctx.D.abrir(`${r.id} · ${r.nombre}`, async el => {
      const q = await ctx.api('/api/pentagono/rag?' + new URLSearchParams({ q: r.nombre + ' ' + r.condicion.split('(')[0], k: 5 })).catch(() => ({ resultados: [] }));
      el.innerHTML = `<div class="ll" style="max-width:none"><div class="ll-kick"><i></i>La regla como dato · ${esc(DEC[r.decision])}</div>
        <h2 style="font:400 24px/1.2 var(--serif);margin:4px 0">${esc(r.nombre)}</h2>
        <table class="ll-tab"><tbody>${[['Condición', r.condicion], ['Fórmula', r.formula + ' ' + r.op + ' ' + r.umbral], ['Tipo', r.tipo], ['Unidad', r.unidad], ['Dueño', r.duenio], ['Negociable', r.negociable], ['Frecuencia', r.frecuencia], ['Versión', r.version], ['Supuesto', r.supuesto || '—']]
          .map(([a, b]) => `<tr><td style="width:120px"><b>${a}</b></td><td>${esc(b)}</td></tr>`).join('')}<tr><td><b>Fuentes</b></td><td>${fuentesTxt(r.fuentes)}</td></tr></tbody></table>
        <div class="ll-kick" style="margin-top:14px"><i></i>Pasajes de la biblioteca RAG</div>
        ${(q.resultados || []).map(x => `<div style="border-bottom:1px solid var(--grilla);padding:8px 0"><div style="font:700 12px var(--sans)">${esc(x.titulo)} — ${esc(x.autor)} · DOC ${x.doc_id}, pág. ${x.pagina}</div><div style="font:14px/1.5 var(--serif)">${esc(x.extracto)}</div></div>`).join('') || '<p>Sin pasajes.</p>'}</div>`;
    });
  }

  // ---------------------------------------------------------------- grafo de conocimiento · costo de capital (grafo_conocimiento/, 28/11/2026)
  const pc = (v, d = 2) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %';
  const pp = (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v), d) + ' pp';
  const LIB = { pereiro: 'Pereiro', dam_iv: 'Damodaran, Investment Valuation', dam_ds: 'Damodaran, The Dark Side', dam_acf: 'Damodaran, Applied Corporate Finance' };
  const citaG = cs => (cs || []).map(c => c.doc ? `${LIB[c.libro] || esc(c.libro)} <span style="color:var(--gris)">(DOC ${c.doc}, pág. ${c.pag}${c.ref ? ', ' + esc(c.ref) : ''})</span>` : esc(c.fuente || '')).join(' · ');
  const corto = t => /^JPR/.test(t) ? 'JPR\nPereiro + primas' : /^Pereiro sin/.test(t) ? 'Pereiro\nsin primas' : /mismas primas/.test(t) ? 'Damodaran\nλ = 1 + primas' : /EMBI/.test(t) ? 'Damodaran\ncon el EMBI' : /puro/.test(t) ? 'Damodaran\npuro' : t;
  const ESTADO = { 'OK': 'll-si', 'OK en cadena': '', 'a revisar': 'll-no', 'sin ejemplo': '' };
  const valG = (v, u, propPct) => v == null ? '–' : typeof v === 'string' ? esc(v) : (u === 'tasa' || (propPct && u === 'prop')) ? pc(v, 2) : nf(v, 4);
  Object.assign(LIB, { altman: 'Altman, Hotchkiss y Wang', jorion: 'Jorion, FRM Handbook', saunders: 'Saunders y Cornett', christoffersen: 'Christoffersen' });

  function trazaG(pasos) {
    return `<table class="ll-tab"><thead><tr><th>Nodo</th><th>Fórmula</th><th>Entradas</th><th>Valor</th><th>Fuente</th></tr></thead><tbody>
      ${(pasos || []).map(t => t.eleccion
        ? `<tr><td><b>${esc(t.nodo)}</b></td><td colspan="2">regla de elección <b>${esc(t.eleccion)}</b>: ${esc(t.texto)} → toma <b>${esc(t.de)}</b></td><td class="n">${pc(t.valor, 4)}</td><td style="font-size:11.5px">${esc(t.fuente)}</td></tr>`
        : `<tr><td><b>${esc(t.nodo)}</b></td><td style="font-family:var(--mono,monospace);font-size:11.5px">${esc(t.expresion)}<div style="font-family:var(--sans);color:var(--gris)">${esc(t.autor)}</div></td>
           <td style="font-size:11.5px">${Object.entries(t.entradas || {}).map(([k, x]) => `${esc(k)} = ${typeof x.valor === 'number' ? nf(x.valor, 4) : esc(x.valor)}`).join('; ')}${t.extra && t.extra.rating ? ` · rating ${esc(t.extra.rating)}` : ''}</td>
           <td class="n">${typeof t.valor === 'number' ? nf(t.valor, 4) : '–'}</td><td style="font-size:11.5px">${citaG(t.cita)}</td></tr>`).join('')}</tbody></table>`;
  }
  // ---------------------------------------------------------------- los cinco pasos de una pregunta al grafo, ejecutados y graficados
  let p5n = 0;
  const uGuess = (v, u) => u || (typeof v === 'number' && Math.abs(v) < 1 ? 'tasa' : '');
  const vP = (v, u) => u === 'flujo' ? nf(v, 2) + ' M' : vMapa(v, u);
  const difP = (a, b, u) => { const d = b - a; return pctU(u) ? sg(d) + nf(Math.abs(d) * 100, 2) + ' pp' : sg(d) + vP(Math.abs(d), u); };
  const marcarCifras = t => esc(t).replace(/(\d+(?:[.,]\d+)?)/g, '<mark>$1</mark>');
  function pasosGrafo(g) {
    const r = g && g.resultado; if (!r) return bloqueGrafo(g);
    const id = 'll-p5-' + (++p5n), F = g.formulacion || {}, q = F.consulta || {}, v = g.verificador || {}, cam = r.cambios || {};
    const dom = ((g.motor || '').match(/\(([^)]+)\)/) || [])[1] || 'grafo';
    const fij = Object.entries(q.fijar || {}).map(([k, x]) => { const c = cam[k] || {}; const u = c.unidad || uGuess(x);
      return `<span class="ll-chip esp"><i>dato que se mueve</i>${esc(k)}: ${c.antes != null ? esc(vMapa(c.antes, u)) + ' → ' : ''}<b>${esc(vMapa(x, u))}</b></span>`; }).join('');
    const valida = !(F.errores || []).length;
    const cifras = v.cifras || [], nOk = cifras.filter(c => c.ok).length;
    const ncam = Object.keys(cam).length;
    const tz = (r.traza || []).map((t, i, a) => { const u = t.nodo === r.nodo ? r.unidad : (cam[t.nodo] || {}).unidad || uGuess(t.valor);
      const cita = (t.cita || []).map(c => c.libro ? `${c.libro} DOC ${c.doc} pág. ${c.pag}` : (c.fuente || '')).filter(Boolean).join(' · ');
      return `<div class="ll-tz${i === a.length - 1 ? ' fin' : ''}"><b>${esc(t.nodo)}</b><div class="v">${esc(typeof t.valor === 'number' ? vMapa(t.valor, u) : t.valor)}</div>` +
        `<code>${esc(t.expresion || t.regla || t.formula || '')}</code><div class="c">${esc(t.autor || '')}${cita ? ' · ' + esc(cita) : ''}</div></div>` + (i < a.length - 1 ? '<span class="ll-tz-fl">→</span>' : ''); }).join('');
    const fila = (n, t, ok, d, cuerpo) => `<div class="ll-p5-fila"><div><div class="ll-p5-n">${n}</div><div class="ll-p5-t">${t}</div><div class="ll-p5-ok${ok ? '' : ' no'}">${ok ? '✓ hecho' : '✗ con problemas'}</div><div class="ll-p5-d">${d}</div></div><div>${cuerpo}</div></div>`;
    return `<div class="ll-p5" id="${id}">
      <div class="ll-p5-cab"><b>La pregunta, paso a paso</b><span>grafo de ${esc(dom)}</span><span>${nf(g.segundos || 0, 1)} s en total</span><span>${esc(F.traductor || '')}</span></div>
      ${fila(1, 'Traduce', valida, 'El modelo de lenguaje sólo convierte la pregunta en una consulta formal; no calcula.',
        `<p class="ll-p5-q">«${esc(g.pregunta || '')}»</p><div class="ll-chips"><span class="ll-chip"><i>materia</i>${esc(q.tipo || '')}</span><span class="ll-chip"><i>cifra pedida</i>${esc(q.nodo || r.nodo)}</span>${fij}${q.variante ? `<span class="ll-chip"><i>variante</i>${esc(q.variante)}</span>` : ''}<span class="ll-chip ${valida ? 'ok' : 'no'}"><i>validación</i>${valida ? '✓ consulta válida' : '✗ ' + esc((F.errores || []).join('; '))}</span></div>`)}
      ${fila(2, 'Calcula', true, `El grafo recalcula sólo lo que depende del dato: ${ncam ? ncam + ' nodos cambiaron' : 'sin datos movidos, valor de hoy'}.`,
        ncam ? `<div class="lz" id="${id}-cal" style="height:${Math.max(160, ncam * 30 + 50)}px"></div><div class="fte" style="font-size:11.5px;color:var(--gris)">Barra: variación contra hoy, en % del valor de hoy. Rótulo: antes → después. En verde, la cifra pedida.</div>`
          : `<div class="ll-chips"><span class="ll-chip esp"><i>${esc(r.nodo)}</i>${esc(vMapa(r.valor, r.unidad))}</span></div>`)}
      ${fila(3, 'Redacta', !!g.respuesta, 'La respuesta se arma con los valores calculados; las cifras quedan subrayadas.',
        `<p class="ll-p5-resp">${marcarCifras(g.respuesta || g.error || 'Sin respuesta verificada')}</p>`)}
      ${fila(4, 'Verifica', !!v.ok, 'Cada número del texto se compara con los que calculó el grafo. Uno inventado rechaza la respuesta.',
        `<div class="ll-chips">${cifras.map(c => `<span class="ll-chip ${c.ok ? 'ok' : 'no'}">${c.ok ? '✓' : '✗'} ${esc(c.cifra)}<i>${c.ok ? 'sale del grafo' : 'no la calculó el grafo'}</i></span>`).join('') || '<span class="ll-chip">sin cifras</span>'}</div>
         <p style="font:15px var(--serif);margin:10px 0 0">${cifras.length ? `${nOk} de ${cifras.length} cifras salen del cálculo: ` : ''}<b class="${v.ok ? 'll-si' : 'll-no'}">${v.ok ? 'aprobado' : 'rechazado'}</b>.</p>`)}
      ${fila(5, 'Traza', (r.traza || []).length > 0, `${(r.traza || []).length} fórmulas, de los datos a la cifra pedida, con su libro y página.`, `<div class="ll-traza">${tz}</div>`)}
      <details style="margin-top:8px"><summary style="cursor:pointer;font:600 12px var(--sans)">Ver la respuesta técnica (consulta en JSON y tabla de la traza)</summary>${bloqueGrafo(g)}</details>
    </div>`;
  }
  function pintarPasos(box, g) {
    const r = g && g.resultado; if (!r || !r.cambios) return;
    const el = box.querySelector('[id$="-cal"]'); if (!el) return;
    const q = (g.formulacion || {}).consulta || {}, fij = Object.keys(q.fijar || {});
    const filas = Object.entries(r.cambios).map(([k, c]) => ({ k, ...c, rel: c.antes ? (c.despues - c.antes) / Math.abs(c.antes) * 100 : 0 }))
      .sort((a, b) => (b.k === r.nodo) - (a.k === r.nodo) || (fij.includes(b.k)) - (fij.includes(a.k)) || Math.abs(b.rel) - Math.abs(a.rel));
    const c = echarts.init(el, null, { renderer: 'svg' }); charts.push(c);
    const etq = f => `${vP(f.antes, f.unidad)} → ${vP(f.despues, f.unidad)}  (${difP(f.antes, f.despues, f.unidad)})`;
    c.setOption({ animation: false, grid: { left: 150, right: 250, top: 8, bottom: 26 },
      tooltip: { ...tip, trigger: 'item', formatter: p => { const f = filas[p.dataIndex]; return `<b>${esc(f.k)}</b><br>antes ${esc(vP(f.antes, f.unidad))} → después ${esc(vP(f.despues, f.unidad))}<br>${esc(difP(f.antes, f.despues, f.unidad))} · ${sg(f.rel)}${nf(Math.abs(f.rel), 1)} % del valor de hoy`; } },
      xAxis: { type: 'value', axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { fontSize: 10.5, color: '#3D3D3D', formatter: v => nf(v, 0) + ' %' } },
      yAxis: [{ type: 'category', inverse: true, data: filas.map(f => f.k), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { fontSize: 11.5, color: TINTA, fontWeight: 600 } },
        { type: 'category', inverse: true, position: 'right', data: filas.map(etq), axisTick: { show: false }, axisLine: { show: false }, axisLabel: { fontSize: 11, color: '#333', margin: 14 } }],
      series: [{ type: 'bar', barMaxWidth: 16, data: filas.map(f => ({ value: f.rel, itemStyle: { color: f.k === r.nodo ? VERDE : fij.includes(f.k) ? AZUL3 : f.rel < 0 ? NEG : AZUL } })),
        label: { show: false },
        markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ xAxis: 0 }] } }] });
  }
  function bloqueGrafo(g) {
    if (!g) return '';
    if (g.error) return `<div class="ll-et"><span>G</span>Grafo de conocimiento · costo de capital</div><p class="ll-no">${esc(g.error)}</p>`;
    const r = g.resultado, v = g.verificador || {}, dom = ((g.motor || '').match(/\(([^)]+)\)/) || [])[1] || 'costo de capital';
    return `<div class="ll-et"><span>G</span>Grafo de conocimiento · ${esc(dom)}</div>
      <div style="font-size:12.5px;color:var(--tinta2)">${esc(g.formulacion.traductor)} · consulta ${g.formulacion.errores.length ? '<span class="ll-no">rechazada</span>' : '<span class="ll-si">válida</span>'}${r && r.recalculados.length ? ` · recalculados ${r.recalculados.length} nodos: ${r.recalculados.map(esc).join(', ')}` : ''}</div>
      <pre class="ll-json">${esc(JSON.stringify(g.formulacion.consulta, null, 1))}</pre>
      ${g.respuesta ? `<div class="ll-resp esp">${esc(g.respuesta)}</div><div style="font-size:12px;color:var(--tinta2)">Verificador: <span class="ll-si">aprobado</span>, todas las cifras salen del grafo.</div>`
        : `<div class="ll-resp">${esc(g.error || 'Sin respuesta verificada')}</div>${v.cifras_fuera_del_calculo ? `<div class="ll-no" style="font-size:12px">Fuera del cálculo: ${v.cifras_fuera_del_calculo.map(esc).join(', ')}</div>` : ''}`}
      ${r ? `<details style="margin-top:6px"><summary style="cursor:pointer;font:600 12px var(--sans)">Traza del grafo (${r.traza.length} pasos, con la fuente de cada fórmula)</summary>${trazaG(r.traza)}</details>` : ''}`;
  }
  // ---------------------------------------------------------------- ontología: cada restricción y regla con sus ocho campos
  const CLASE_N = { libro: 'del libro', politica: 'política', 'política': 'política', escuela: 'de escuela', control: 'control', contrato: 'contrato' };
  function tarjetasReglas(lista, eleccion) {
    const est = x => x.viola == null ? 'regla' : x.viola ? (x.tipo === 'error' ? 'error' : 'aviso') : 'ok';
    const COL = { ok: AZUL, aviso: '#B07A1A', error: NEG, regla: VERDE };
    const ET = { ok: 'no se enciende', aviso: 'encendida · aviso', error: 'encendida · error', regla: 'regla de elección' };
    const hoy = x => Object.entries(x.valores || {}).map(([k, v]) => `${esc(k)} ${typeof v === 'number' ? (Math.abs(v) < 1 ? nf(v * 100, 2) + ' %' : nf(v, 2)) : esc(v)}`).join(' · ');
    const campo = (n, v) => v ? `<div class="ll-oc"><span>${n}</span>${v}</div>` : '';
    const card = x => { const e = est(x);
      return `<div class="ll-ont" style="border-top-color:${COL[e]}"><div class="ll-ont-k"><b>${esc(x.id)}</b> · ${esc(CLASE_N[x.clase] || x.clase || '')}<em style="color:${COL[e]}">${ET[e]}</em></div>
        <div class="ll-ont-t">${esc(x.nombre || x.concepto || x.id)}</div>
        ${campo('Condición', esc(x.condicion_texto || x.texto || ''))}
        ${x.condicion ? campo('Fórmula', `<code>${esc(x.condicion)}</code>`) : x.elige ? campo('Elige', `<code>${esc(x.elige)}</code>${x.descarta ? ' · descarta ' + esc([].concat(x.descarta).join(', ')) : ''}`) : ''}
        ${campo('Umbral', x.umbral != null ? esc(x.umbral) + (x.unidad ? ' <span style="color:var(--gris)">' + esc(x.unidad) + '</span>' : '') : '')}
        ${x.valores ? campo('Hoy', hoy(x)) : ''}
        ${campo('Fuente', esc(x.fuente || ''))}
        ${campo('Dueño', esc(x.dueno || ''))}${campo('Negociable', esc(x.negociable || ''))}${campo('Frecuencia', esc(x.frecuencia || ''))}
        ${x.viola && x.mensaje ? `<div class="ll-ont-m">${esc(x.mensaje)}</div>` : ''}</div>`; };
    const n = { ok: 0, aviso: 0, error: 0 }; lista.forEach(x => n[est(x)]++);
    return `<p class="ll-porque"><b>Ocho campos por regla</b>Cada restricción es una regla que se puede evaluar, auditar y negociar: qué mide y con qué definición, el umbral y su unidad, la fuente para verificarla, el dueño que responde, con quién se negocia y cada cuánto se mide. Hoy: ${n.error} errores, ${n.aviso} avisos y ${n.ok} que no se encienden. Dueño, negociable y frecuencia son una propuesta de JPR, a firmar.</p>
      <div class="ll-onts">${(eleccion || []).map(card).join('')}${lista.slice().sort((a, b) => ['error', 'aviso', 'ok'].indexOf(est(a)) - ['error', 'aviso', 'ok'].indexOf(est(b))).map(card).join('')}</div>`;
  }
  // ---------------------------------------------------------------- mapa visual del grafo entero
  const DOM_N = { costo_capital: 'Costo de capital', solvencia: 'Solvencia', valor: 'Valor y EVA', cfroi: 'CFROI', deuda: 'Capacidad de deuda', manipulacion: 'Calidad contable', finanzas: 'Finanzas operativas' };
  const EST_COL = { 'OK': AZUL, 'OK en cadena': AZUL2, 'a revisar': NEG, 'sin ejemplo': GRIS };
  const vMapa = (v, u) => v == null ? '–' : typeof v === 'string' ? v : (u === 'tasa' || u === 'prop') ? nf(v * 100, 2) + ' %' : u === 'monto' ? nf(v, 2) + ' M' : Math.abs(v) >= 100 ? nf(v, 0) : nf(v, Math.abs(v) < 1 ? 4 : 2);
  function seccionMapa(G) {
    const Mp = G && G.mapa; if (!Mp || !Mp.nodos) return '';
    const C = Mp.conteo, f = Mp.nodos.filter(n => n.tipo === 'formula'), est = {};
    f.forEach(n => est[n.estado] = (est[n.estado] || 0) + 1);
    const datos = Mp.nodos.filter(n => n.tipo === 'dato' && typeof n.valor === 'number').sort((a, b) => a.id.localeCompare(b.id));
    const nReg = (G.reglas_eleccion || []).length + ((G.solvencia && G.solvencia.reglas_eleccion) || []).length;
    const nRes = (G.conteo ? G.conteo.restricciones : 0) + (G.solvencia ? G.solvencia.conteo.restricciones : 0);
    return `<div class="ll-sec" id="ll-mapa"><div class="ll-kick"><i></i>Grafo de conocimiento · el mapa entero</div>
      <h2>${C.formulas} fórmulas con cita y ${C.datos} datos de DESAB unidos por ${C.flechas} flechas: cada cifra se puede seguir hasta su libro</h2>
      <p class="ll-porque" style="font-style:italic">Así se ve el grafo que calcula. A la izquierda, los datos de DESAB; hacia la derecha, cada fórmula toma sus entradas y entrega su resultado, hasta el Ku, el WACC, el Z″, la probabilidad de default, el EVA o el valor de continuidad. El color dice si la fórmula reproduce el ejemplo de su libro. Pasá el cursor por un nodo para ver de dónde viene y adónde va; hacé clic para abrir su ficha.</p>
      <div class="ll-pasos" style="grid-template-columns:repeat(4,1fr)">${[
        ['Capa simbólica', `${C.formulas} fórmulas, ${nReg} reglas de elección y ${nRes} restricciones escritas como fichas. No cuesta nada y ordena el conocimiento aunque no se agregue nada más.`],
        ['Búsqueda', 'Mové un dato y el grafo recalcula sólo lo que depende de él. Es el mismo principio que evaluar miles de planes en Excel 365 con matrices dinámicas.'],
        ['Capa neuronal', 'El modelo chico del abono (Haiku, sin API) sólo traduce la pregunta a una consulta formal. No calcula ni inventa cifras.'],
        ['Traza siempre', 'Toda cifra lleva su cadena de fórmulas con libro, DOC y página. Una respuesta sin traza no pasa el verificador.']]
        .map(([t, x], k) => `<div class="ll-paso"><div class="nn">${k + 1}</div><div class="tt">${t}</div><div class="dd">${x}</div></div>`).join('')}</div>
      <div class="ll-graf"><h3>El grafo de DESAB, del dato a la cifra</h3>
        <p class="sub">círculos: datos · rectángulos: fórmulas, por color según su verificación · rombos: reglas de elección JPR · flecha punteada: la variante que la regla no eligió</p>
        <div class="ll-mapa-ley">${Object.entries(EST_COL).map(([k, c]) => `<span><i style="background:${c}"></i>${esc(k)} · ${est[k] || 0}</span>`).join('')}<span><i style="background:${VERDE};transform:rotate(45deg)"></i>regla de elección</span><span><i style="background:#fff;border:1.5px solid ${AZUL3};border-radius:50%"></i>dato de DESAB</span></div>
        <div class="ll-mapa-dom" id="ll-mapa-dom"></div>
        <div style="overflow-x:auto"><div class="lz" id="ll-mapa-g" style="height:920px;min-width:1000px"></div></div>
        <div class="fte">Fuente: grafo_conocimiento (fichas de costo de capital, solvencia y valor, motor SymPy) con valuacion/datos/valor_solvencia.json y rentabilidad/roic_descompuesto.json · EJ26</div></div>
      <div class="ll-et"><span>↻</span>Mover un dato y ver qué se recalcula</div>
      <div class="ll-preg" style="align-items:center;flex-wrap:wrap"><select id="ll-m-dato" style="font:15px var(--serif);border:0;border-bottom:1px solid var(--tinta);background:transparent;padding:5px 2px">
        ${datos.map(n => `<option value="${esc(n.id)}" data-u="${esc(n.unidad)}" data-v="${n.valor}">${esc(n.id)}${n.concepto ? ' · ' + esc(n.concepto.replace(/_/g, ' ')) : ''}</option>`).join('')}</select>
        <span style="font:14px var(--serif)">hoy <b id="ll-m-hoy"></b> → </span><input id="ll-m-val" style="max-width:140px;flex:0 0 140px" placeholder="valor nuevo">
        <button class="ll-btn" id="ll-m-ir">Recalcular el grafo</button><button class="ll-btn" id="ll-m-reset" style="border-color:var(--grilla)">Volver a hoy</button></div>
      <p style="font-size:12.5px;color:var(--gris);margin:0">Porcentajes en puntos (riesgo país 9,48 = 9,48 %). Los nodos que cambian se pintan en verde y sus flechas se marcan.</p>
      <div id="ll-m-res"></div></div>`;
  }
  function pintarMapa(G, ctx) {
    const el = $('#ll-mapa-g'); if (!el || !G || !G.mapa) return;
    let Mp = G.mapa, cm = null;
    const fichaNodo = n => {
      const ent = Mp.flechas.filter(e => e.a === n.id), sal = Mp.flechas.filter(e => e.de === n.id), por = {}; Mp.nodos.forEach(x => por[x.id] = x);
      ctx.D.abrir(`${n.id} · ${n.tipo === 'dato' ? 'dato de DESAB' : n.tipo === 'eleccion' ? 'regla de elección' : 'fórmula'}`, async box => {
        box.innerHTML = `<div class="ll" style="max-width:none"><div class="ll-kick"><i></i>${esc(DOM_N[n.dominio] || n.dominio || '')}</div>
          <h2 style="font:400 26px/1.2 var(--serif);margin:2px 0 6px">${esc(n.nombre || n.concepto || n.id)}: ${esc(vMapa(n.valor, n.unidad))}</h2>
          ${n.cambio && n.valor_base != null ? `<p class="ll-porque">Antes del cambio: <b>${esc(vMapa(n.valor_base, n.unidad))}</b></p>` : ''}
          ${n.tipo === 'formula' ? `<p style="font-family:var(--mono,monospace);font-size:13px;border-left:2px solid var(--grilla);padding:4px 10px">${esc(n.id)} = ${esc(n.expresion)}</p>
            <p style="font-size:13px">Autor: <b>${esc(n.autor)}</b> · verificación: <span class="${ESTADO[n.estado] || ''}" style="font-weight:700">${esc(n.estado)}</span></p>
            <p style="font-size:13px">Fuente: ${citaG(n.cita)}</p>` : ''}
          ${n.tipo === 'eleccion' ? `<p class="ll-porque"><b>${esc(n.regla)}</b>${esc(n.texto)} <span style="color:var(--gris)">${esc(n.fuente || '')}</span></p><p style="font-size:13px">Elige: <b>${esc(n.elegido)}</b></p>` : ''}
          ${n.tipo === 'dato' ? `<p style="font-size:13px">Unidad: ${esc(n.unidad)} · fuente: ${esc(n.fuente || 'dato de entrada')}</p>` : ''}
          ${n.avisos ? `<p class="ll-no" style="font-size:13px">Restricciones encendidas: ${n.avisos.map(esc).join('; ')}</p>` : ''}
          ${ent.length ? `<div class="ll-kick" style="margin-top:12px"><i></i>Entradas</div><table class="ll-tab"><tbody>${ent.map(e => `<tr><td>${esc(e.var)}</td><td><b>${esc(e.de)}</b>${e.activa ? '' : ' <span style="color:var(--gris)">(no elegida)</span>'}</td><td class="n">${esc(vMapa(por[e.de] && por[e.de].valor, por[e.de] && por[e.de].unidad))}</td></tr>`).join('')}</tbody></table>` : ''}
          ${sal.length ? `<div class="ll-kick" style="margin-top:12px"><i></i>Alimenta a</div><p style="font-size:13px">${sal.map(e => `<b>${esc(e.a)}</b> (${esc(vMapa(por[e.a] && por[e.a].valor, por[e.a] && por[e.a].unidad))})`).join(' · ')}</p>` : ''}</div>`;
      });
    };
    let filtro = 'todos';
    const dibujar = () => {
      let H = 880; const porCapa = {};
      const todos = Mp;
      if (filtro !== 'todos') {
        const propios = new Set(todos.nodos.filter(n => n.dominio === filtro).map(n => n.id));
        const vecinos = new Set(todos.flechas.filter(e => propios.has(e.a)).map(e => e.de));
        const ids = new Set([...propios, ...vecinos]);
        Mp = { ...todos, nodos: todos.nodos.filter(n => ids.has(n.id)), flechas: todos.flechas.filter(e => ids.has(e.de) && ids.has(e.a)) };
        const cap = {};
        [...Mp.nodos].sort((a, b) => a.capa - b.capa).forEach(n => { cap[n.id] = Math.max(0, ...Mp.flechas.filter(e => e.a === n.id).map(e => (cap[e.de] ?? 0) + 1)); });
        Mp.nodos = Mp.nodos.map(n => ({ ...n, capa: cap[n.id] ?? 0 }));
      }
      Mp.nodos.forEach(n => (porCapa[n.capa] = porCapa[n.capa] || []).push(n));
      H = Math.max(620, Math.max(...Object.values(porCapa).map(l => l.length)) * 19); el.style.height = (H + 40) + 'px';
      el.style.minWidth = Math.max(1000, Object.keys(porCapa).length * 300 + 400) + 'px'; if (cm) cm.resize();   // 300 px por columna: los rótulos no pisan la columna siguiente
      const ordD = { costo_capital: 0, solvencia: 1, valor: 2 };
      Object.values(porCapa).forEach(l => l.sort((a, b) => (ordD[a.dominio] ?? 9) - (ordD[b.dominio] ?? 9) || a.id.localeCompare(b.id)));
      // desenredar: ordenar cada columna por el baricentro de sus vecinos (heurística de Sugiyama), ida y vuelta
      const capas = Object.keys(porCapa).map(Number).sort((a, b) => a - b), rk = {};
      const fijarRk = () => capas.forEach(c => porCapa[c].forEach((n, i) => rk[n.id] = i / Math.max(1, porCapa[c].length - 1)));
      const ent = {}, sal = {}; Mp.flechas.forEach(e => { (ent[e.a] = ent[e.a] || []).push(e.de); (sal[e.de] = sal[e.de] || []).push(e.a); });
      const bc = (id, m) => { const v = (m[id] || []).filter(x => rk[x] != null); return v.length ? v.reduce((s, x) => s + rk[x], 0) / v.length : rk[id]; };
      fijarRk();
      for (let it = 0; it < 4; it++) {
        capas.slice(1).forEach(c => { porCapa[c].sort((a, b) => bc(a.id, ent) - bc(b.id, ent)); fijarRk(); });
        capas.slice(0, -1).reverse().forEach(c => { porCapa[c].sort((a, b) => bc(a.id, sal) - bc(b.id, sal)); fijarRk(); });
      }
      const pos = {};
      Object.entries(porCapa).forEach(([c, l]) => { const alto = Math.min(H - 40, Math.max(120, l.length * 46)), y0 = (H - alto) / 2;
        l.forEach((n, i) => pos[n.id] = [ +c * 300, l.length === 1 ? H / 2 : y0 + i * alto / (l.length - 1)]); });
      const data = Mp.nodos.map(n => {
        const col = n.tipo === 'dato' ? '#fff' : n.tipo === 'eleccion' ? VERDE : EST_COL[n.estado] || GRIS;
        const borde = n.cambio ? VERDE : n.tipo === 'dato' ? AZUL3 : col;
        return { id: n.id, name: n.id, x: pos[n.id][0], y: pos[n.id][1], n,
          symbol: n.tipo === 'dato' ? 'circle' : n.tipo === 'eleccion' ? 'diamond' : 'rect',
          symbolSize: n.tipo === 'dato' ? 9 : n.tipo === 'eleccion' ? 18 : [16, 11],
          itemStyle: { color: n.cambio && n.tipo !== 'dato' ? VERDE : col, borderColor: borde, borderWidth: n.cambio ? 3 : 1.5 },
          label: { show: true, position: n.tipo === 'dato' ? 'left' : 'right', fontSize: n.capa >= 4 ? 11 : 9.5, color: TINTA, fontWeight: n.capa >= 4 || n.tipo === 'eleccion' ? 700 : 400,
            formatter: `${n.id}  ${vMapa(n.valor, n.unidad)}${n.cambio && n.valor_base != null && n.valor !== n.valor_base && n.tipo !== 'dato' ? '  ←' + vMapa(n.valor_base, n.unidad) : ''}` } };
      });
      const cambiados = new Set(Mp.nodos.filter(n => n.cambio).map(n => n.id));
      const links = Mp.flechas.map(e => ({ source: e.de, target: e.a, lineStyle: { color: cambiados.has(e.de) && cambiados.has(e.a) ? VERDE : e.activa ? '#B9C6D3' : '#D8D8D8', width: cambiados.has(e.de) && cambiados.has(e.a) ? 2 : 1, type: e.activa ? 'solid' : [4, 3], curveness: 0.12, opacity: 0.9 } }));
      const opt = { animation: false, grid: undefined, tooltip: { ...tip, trigger: 'item', formatter: p => {
          if (p.dataType === 'edge') return `${esc(p.data.source)} → ${esc(p.data.target)}`;
          const n = p.data.n; return `<b>${esc(n.nombre || n.id)}</b> · ${esc(vMapa(n.valor, n.unidad))}${n.cambio && n.valor_base != null ? ` <span style="color:#555">(antes ${esc(vMapa(n.valor_base, n.unidad))})</span>` : ''}<br>${n.tipo === 'formula' ? `<span style="font-family:monospace;font-size:11px">${esc(n.expresion)}</span><br>${esc(n.autor)} · <b>${esc(n.estado)}</b><br><span style="color:#555">${citaG(n.cita)}</span>` : n.tipo === 'eleccion' ? esc(n.texto) : esc(n.fuente || '')}${n.avisos ? `<br><span style="color:${NEG}">${n.avisos.map(esc).join('; ')}</span>` : ''}`; } },
        series: [{ type: 'graph', layout: 'none', roam: true, left: 190, right: 230, labelLayout: { hideOverlap: true }, top: 16, bottom: 16, edgeSymbol: ['none', 'arrow'], edgeSymbolSize: 5, data, links,
          emphasis: { focus: 'adjacency', lineStyle: { width: 2.5, color: AZUL } }, blur: { itemStyle: { opacity: 0.15 }, lineStyle: { opacity: 0.05 }, label: { opacity: 0.2 } } }] };
      if (!cm) { cm = echarts.init(el, null, { renderer: 'svg' }); charts.push(cm); cm.on('click', p => { if (p.dataType === 'node') fichaNodo(p.data.n); }); }
      cm.setOption(opt, true);
      Mp = todos;
    };
    const doms = [...new Set(G.mapa.nodos.map(n => n.dominio).filter(Boolean))];
    const chips = $('#ll-mapa-dom');
    if (chips) {
      chips.innerHTML = ['todos', ...doms].map(d => `<button data-dom="${esc(d)}" class="${d === filtro ? 'on' : ''}">${d === 'todos' ? 'Todo el grafo' : esc(DOM_N[d] || d)} <span style="font-weight:400;opacity:.7">${d === 'todos' ? G.mapa.nodos.length : G.mapa.nodos.filter(n => n.dominio === d).length}</span></button>`).join('');
      $$('button', chips).forEach(bt => bt.onclick = () => { filtro = bt.dataset.dom; $$('button', chips).forEach(x => x.classList.toggle('on', x === bt)); dibujar(); });
    }
    dibujar();
    const sel = $('#ll-m-dato'), hoy = $('#ll-m-hoy'), inp = $('#ll-m-val');
    const pct = u => u === 'tasa' || u === 'prop';
    const mostrarHoy = () => { const o = sel.selectedOptions[0]; const v = +o.dataset.v, u = o.dataset.u; hoy.textContent = vMapa(v, u); inp.value = pct(u) ? nf(v * 100, 2) : nf(v, 4); };
    if (sel.querySelector('option[value="embi"]')) sel.value = 'embi';
    sel.onchange = mostrarHoy; mostrarHoy();
    $('#ll-m-ir').onclick = async () => {
      const o = sel.selectedOptions[0], u = o.dataset.u; let x = parseFloat(inp.value.replace(/\./g, '').replace(',', '.'));
      if (!isFinite(x)) return; if (pct(u)) x = x / 100;
      const res = $('#ll-m-res'); res.innerHTML = '<div class="cargando" style="padding:12px 0">Recalculando…</div>';
      try {
        const r = await fetch('/api/pentagono/grafo/mapa', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ fijar: { [sel.value]: x } }) }).then(z => z.json());
        if (!r.ok) throw new Error(r.error || 'error');
        Mp = r; dibujar();
        const ch = r.nodos.filter(n => n.cambio && n.tipo !== 'dato' && n.valor !== n.valor_base);
        const fin = ch.filter(n => !r.flechas.some(e => e.de === n.id && ch.some(m => m.id === e.a)));
        res.innerHTML = ch.length ? `<p class="ll-porque"><b>Resultado</b>Con ${esc(sel.value)} en ${esc(vMapa(x, u))} se recalculan ${ch.length} nodos de ${r.nodos.length}; los demás no dependen de ese dato y quedan quietos.</p>
          <table class="ll-tab"><thead><tr><th>Nodo</th><th>Antes</th><th>Después</th><th>Cambio</th></tr></thead><tbody>${ch.sort((a, b) => b.capa - a.capa).map(n => { const d = typeof n.valor === 'number' && typeof n.valor_base === 'number' ? n.valor - n.valor_base : null;
            return `<tr${fin.includes(n) ? ' style="font-weight:700"' : ''}><td>${esc(n.id)}</td><td class="n">${esc(vMapa(n.valor_base, n.unidad))}</td><td class="n">${esc(vMapa(n.valor, n.unidad))}</td><td class="n">${d == null ? '–' : pct(n.unidad) ? (d >= 0 ? '+' : '−') + nf(Math.abs(d) * 100, 2) + ' pp' : (d >= 0 ? '+' : '−') + nf(Math.abs(d), 4)}</td></tr>`; }).join('')}</tbody></table>`
          : `<p class="ll-porque"><b>Resultado</b>${esc(sel.value)} no mueve ningún resultado con las reglas de elección vigentes.</p>`;
      } catch (e) { res.innerHTML = `<p class="ll-no">${esc(e.message)}</p>`; }
    };
    $('#ll-m-reset').onclick = () => { Mp = G.mapa; dibujar(); $('#ll-m-res').innerHTML = ''; mostrarHoy(); };
  }
  // ---------------------------------------------------------------- sensibilidad: una cifra contra un dato (y contra dos, en mapa de calor)
  const pctU = u => u === 'tasa' || u === 'prop';
  const aDisp = (v, u) => v == null ? '' : String(+Number(pctU(u) ? v * 100 : +v).toPrecision(4)).replace('.', ',');
  const deDisp = (t, u) => { let q = String(t).trim(); q = q.includes(',') ? q.replace(/\./g, '').replace(',', '.') : q; const x = parseFloat(q); return isFinite(x) ? (pctU(u) ? x / 100 : x) : null; };
  const NOMB = { embi: 'riesgo país (EMBI)', ku: 'Ku', ke: 'Ke', wacc: 'WACC para valuar', beta_pais: 'beta país', ebit: 'EBIT', cobertura_aw: 'cobertura de intereses', z2: 'Z″ de Altman', intereses: 'intereses',
    sigma: 'volatilidad del activo', pd_merton: 'PD de Merton', kd_merton: 'Kd de Merton', dcob_aw: 'días de cobro', ciclo_caja: 'ciclo de caja', dpag_aw: 'días de proveedores', dinv_aw: 'días de stock',
    caja_0: 'caja inicial', caja_recesion: 'caja en la recesión', nopat: 'NOPAT', eva: 'EVA', roic: 'ROIC', rf: 'tasa libre de riesgo', tam: 'prima de tamaño', ili: 'prima de iliquidez', erp: 'prima de mercado',
    beta_u: 'beta desapalancada', r2: 'R² país', kd: 'Kd observado', ku_real: 'Ku real', techo_deuda: 'techo de deuda', pd_posterior: 'PD del banco', m_score: 'M-Score', cfroi: 'CFROI', valor_creado: 'valor creado (CFROI)' };
  const nom = n => NOMB[n.id] || (n.nombre && n.nombre !== n.id ? n.nombre : n.id);
  const ejeU = u => v => pctU(u) ? nf(v * 100, 1) + ' %' : u === 'monto' || u === 'flujo' ? nf(v, 1) + ' M' : u === 'dias' ? nf(v, 0) + ' d' : nf(v, Math.abs(v) < 10 ? 2 : 0);
  const difU = (d, u) => d == null ? '–' : pctU(u) ? sg(d) + nf(Math.abs(d * 100), 2) + ' pp' : sg(d) + vMapa(Math.abs(d), u);
  const S_PRES = [['embi', 'ku', 'wacc', 'beta_pais', 'Riesgo país → Ku y WACC'], ['ebit', 'cobertura_aw', 'z2', 'intereses', 'EBIT → cobertura y Z″'],
    ['sigma', 'pd_merton', 'kd_merton', '', 'Volatilidad → PD de Merton'], ['dcob_aw', 'ciclo_caja', '', 'dpag_aw', 'Días de cobro → ciclo de caja'],
    ['caja_0', 'caja_recesion', '', '', 'Caja inicial → caja en la recesión'], ['nopat', 'eva', 'roic', '', 'NOPAT → EVA y ROIC']];
  function seccionSens(G) {
    const Mp = G && G.mapa; if (!Mp || !Mp.nodos) return '';
    const datos = Mp.nodos.filter(n => n.tipo === 'dato' && typeof n.valor === 'number');
    const grupos = {}; datos.forEach(n => (grupos[n.dominio || 'otros'] = grupos[n.dominio || 'otros'] || []).push(n));
    const opts = Object.entries(grupos).map(([d, l]) => `<optgroup label="${esc(DOM_N[d] || d)}">${l.sort((a, b) => a.id.localeCompare(b.id)).map(n => `<option value="${esc(n.id)}" data-u="${esc(n.unidad || '')}">${esc(nom(n))}${nom(n) !== n.id ? ' · ' + esc(n.id) : ''}</option>`).join('')}</optgroup>`).join('');
    return `<div class="ll-sec" id="ll-sens"><div class="ll-kick"><i></i>Grafo de conocimiento · sensibilidad</div>
      <h2 id="ll-s-tit">Cuánto se mueve una cifra cuando se mueve un dato</h2>
      <p class="ll-porque"><b>Por qué este gráfico</b>Cada punto de la curva es el grafo entero recalculado con las mismas fórmulas, reglas de elección y restricciones que la cifra oficial; no es una aproximación lineal. La línea punteada vertical marca dónde se enciende o se apaga una regla; el punto verde es hoy. El mapa de calor cruza dos datos a la vez.</p>
      <div class="ll-spres" id="ll-s-pres">${S_PRES.map((p, i) => `<button data-i="${i}">${esc(p[4])}</button>`).join('')}</div>
      <div class="ll-sctl">
        <div class="ancho2"><label>Mover el dato (X)</label><select id="ll-s-x">${opts}</select></div>
        <div><label>Desde</label><input id="ll-s-de"></div><div><label>Hasta</label><input id="ll-s-ha"></div>
        <div class="ancho2"><label>Mirar la cifra (Y)</label><select id="ll-s-y"></select></div>
        <div class="ancho2"><label>Y además (eje derecho)</label><select id="ll-s-y2"></select></div>
        <div class="ancho2"><label>Cruzar con otro dato (mapa de calor)</label><select id="ll-s-z"><option value="">— ninguno —</option>${opts}</select></div>
        <div class="ancho2"><button class="ll-btn" id="ll-s-ir" style="width:100%">Calcular la sensibilidad</button></div>
      </div>
      <div class="ll-graf"><h3 id="ll-s-h3">Sensibilidad</h3><p class="sub" id="ll-s-sub"></p><div class="lz" id="ll-s-g" style="height:400px"></div>
        <div class="fte">Fuente: grafo de conocimiento, recálculo punto por punto (motor.fijar); fórmulas con cita en la ficha de cada nodo.</div></div>
      <div class="ll-cifras" id="ll-s-cif"></div>
      <ul class="ll-sumb" id="ll-s-umb"></ul>
      <div class="ll-graf" id="ll-s-hmbox" style="display:none"><h3 id="ll-s-hmh3"></h3><p class="sub" id="ll-s-hmsub"></p><div class="lz" id="ll-s-hm" style="height:420px"></div>
        <div class="fte">Fuente: grafo de conocimiento; cada celda es el grafo recalculado con los dos datos fijados. El recuadro negro es hoy.</div></div></div>`;
  }
  function pintarSens(G, ctx) {
    const sx = $('#ll-s-x'); if (!sx) return;
    const sy = $('#ll-s-y'), sy2 = $('#ll-s-y2'), sz = $('#ll-s-z'), de = $('#ll-s-de'), ha = $('#ll-s-ha'), uX = () => sx.selectedOptions[0] ? sx.selectedOptions[0].dataset.u : '';
    let cl = null, chm = null, pendY = null;
    const post = (u, b) => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }).then(r => r.json());
    async function cargarY(y1, y2) {
      const o = await fetch('/api/pentagono/grafo/sensibilidad/opciones?x=' + encodeURIComponent(sx.value)).then(r => r.json()).catch(() => null);
      if (!o || !o.ok) { sy.innerHTML = '<option value="">(ninguna cifra depende de este dato)</option>'; sy2.innerHTML = ''; return; }
      const op = o.afectados.map(n => `<option value="${esc(n.id)}">${esc(nom(n))}${nom(n) !== n.id ? ' · ' + esc(n.id) : ''}</option>`).join('');
      sy.innerHTML = op; sy2.innerHTML = '<option value="">— ninguna —</option>' + op;
      const tiene = id => o.afectados.some(n => n.id === id);
      if (y1 && tiene(y1)) sy.value = y1; else { const pref = ['ku', 'eva', 'z2', 'pd_merton', 'caja_recesion', 'ciclo_caja', 'wacc']; const p = pref.find(tiene); if (p) sy.value = p; }
      sy2.value = y2 && tiene(y2) ? y2 : '';
      const x0 = o.x0, u = uX(); de.value = aDisp(x0 * (x0 >= 0 ? 0.5 : 1.5), u); ha.value = aDisp(x0 * (x0 >= 0 ? 1.5 : 0.5), u); if (x0 === 0) { de.value = 0; ha.value = aDisp(1, u); }
    }
    async function calcular() {
      const u = uX(), ys = [sy.value, sy2.value].filter(Boolean); if (!ys.length) return;
      $('#ll-s-sub').textContent = 'Recalculando el grafo punto por punto…';
      const r = await post('/api/pentagono/grafo/sensibilidad', { x: sx.value, ys, desde: deDisp(de.value, u), hasta: deDisp(ha.value, u), n: 31, z: sz.value || null, nz: 13 }).catch(e => ({ ok: false, error: e.message }));
      if (!r.ok) { $('#ll-s-sub').textContent = r.error || 'No se pudo calcular.'; return; }
      dibujar(r);
    }
    function dibujar(r) {
      const X = r.x, Y = r.ys[0], Y2 = r.ys[1], ux = X.unidad, uy = Y.unidad, fx = ejeU(ux), fy = ejeU(uy);
      const nomX = nom(X), nomY = nom(Y);
      // titular que afirma: cuánto mueve 1 unidad (o 1 pp) de X a Y, y la elasticidad
      const paso = pctU(ux) ? 0.01 : (Math.abs(X.x0) >= 10 ? Math.pow(10, Math.floor(Math.log10(Math.abs(X.x0))) - 1) : 0.1);
      const efecto = Y.pendiente != null ? Y.pendiente * paso : null;
      const pasoT = pctU(ux) ? '1 pp' : vMapa(paso, ux);
      $('#ll-s-tit').textContent = efecto == null ? `${nomY} contra ${nomX}` : `Cada ${pasoT} más de ${nomX} mueve ${nomY} ${difU(efecto, uy)}${Y.elasticidad != null ? `; elasticidad ${nf(Y.elasticidad, 2)}` : ''}`;
      $('#ll-s-h3').textContent = `${nomY}${Y2 ? ' y ' + nom(Y2) : ''} según ${nomX}`;
      $('#ll-s-sub').textContent = `eje horizontal: ${nomX} (${pctU(ux) ? '%' : ux || 'valor'}) · eje vertical: ${nomY}${Y2 ? ' (izquierda) y ' + nom(Y2) + ' (derecha, punteada)' : ''} · ${r.xs.length} recálculos del grafo · clic en un punto para ver su traza`;
      const umb = r.umbrales || [], CIR = '①②③④⑤⑥⑦⑧⑨⑩';
      const grupos = []; umb.forEach(m => { const g0 = grupos.find(g => Math.abs(g.x - m.x) < 1e-9); if (g0) g0.items.push(m); else grupos.push({ x: m.x, items: [m] }); });
      grupos.forEach((g, i) => { g.n = CIR[i] || String(i + 1); g.items.forEach(m => m.n = g.n); });
      const serie = (yy, color, eje, dash) => ({ type: 'line', name: nom(yy), yAxisIndex: eje, smooth: false, showSymbol: true, symbolSize: 4, lineStyle: { width: eje ? 2 : 3, color, type: dash ? 'dashed' : 'solid' }, itemStyle: { color },
        data: r.xs.map((x, i) => [x, yy.valores[i]]),
        markPoint: { symbol: 'circle', symbolSize: 12, itemStyle: { color: VERDE, borderColor: '#fff', borderWidth: 2 }, label: { show: !eje, position: 'top', formatter: `hoy ${vMapa(yy.y0, yy.unidad)}`, color: VERDE, fontWeight: 700, fontSize: 11 }, data: [{ coord: [X.x0, yy.y0] }] },
        markLine: eje ? undefined : { silent: true, symbol: 'none', data: [{ xAxis: X.x0, lineStyle: { color: VERDE, type: 'dotted', width: 1 }, label: { show: false } },
          ...grupos.map(g => ({ xAxis: g.x, lineStyle: { color: NEG, type: 'dashed', width: 1.4 }, label: { show: true, position: 'end', formatter: g.n, color: NEG, fontSize: 15, fontWeight: 700, rotate: 0 } }))] } });
      const ser = [serie(Y, AZUL, 0, false)]; if (Y2) ser.push(serie(Y2, AZUL3, 1, true));
      if (!cl) { cl = echarts.init($('#ll-s-g'), null, { renderer: 'svg' }); charts.push(cl); cl.on('click', () => { if (pendY) abrirTraza(ctx, `Traza de ${pendY.id} · sensibilidad`, pendY.traza); }); }
      pendY = { id: Y.id, traza: r.traza };
      cl.setOption({ animation: false, grid: { left: 70, right: Y2 ? 78 : 28, top: 48, bottom: 52 }, legend: Y2 ? { top: 0, right: 0, textStyle: { fontSize: 11.5 } } : undefined,
        tooltip: { ...tip, trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: TINTA, width: 1 } }, formatter: ps => {
          const x = ps[0].value[0]; return `<b>${esc(nomX)} = ${esc(vMapa(x, ux))}</b> <span style="color:#666">(hoy ${esc(vMapa(X.x0, ux))}; ${esc(difU(x - X.x0, ux))})</span>` +
            ps.map((p, k) => { const yy = r.ys[k]; const v = p.value[1]; return `<br>${esc(nom(yy))}: <b>${esc(vMapa(v, yy.unidad))}</b> <span style="color:#666">(${esc(difU(v - yy.y0, yy.unidad))} contra hoy)</span>`; }).join('') +
            '<div style="margin-top:4px;color:#555">grafo recalculado con ese valor; las demás cifras quedan como hoy</div>'; } },
        xAxis: { type: 'value', min: r.xs[0], max: r.xs[r.xs.length - 1], axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, splitLine: { show: false }, axisLabel: { color: '#3D3D3D', fontSize: 11, formatter: fx }, name: nomX, nameLocation: 'middle', nameGap: 30, nameTextStyle: { color: '#3D3D3D', fontSize: 11.5, fontWeight: 600 } },
        yAxis: [{ type: 'value', scale: true, axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { color: '#3D3D3D', fontSize: 11, formatter: fy } },
          ...(Y2 ? [{ type: 'value', scale: true, axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false }, axisLabel: { color: '#6B6B6B', fontSize: 11, formatter: ejeU(Y2.unidad) } }] : [])],
        series: ser }, true);
      // franja de cifras
      const ymin = Math.min(...Y.valores.filter(v => v != null)), ymax = Math.max(...Y.valores.filter(v => v != null));
      $('#ll-s-cif').innerHTML = [['Hoy', `${vMapa(X.x0, ux)} → ${vMapa(Y.y0, uy)}`, `${nomX} → ${nomY}`],
        ['Efecto de ' + pasoT, efecto == null ? '–' : difU(efecto, uy), 'pendiente en el valor de hoy (diferencia central)'],
        ['Elasticidad', Y.elasticidad == null ? '–' : nf(Y.elasticidad, 2), '1 % más de X mueve Y en ese %'],
        ['Rango de Y', `${vMapa(ymin, uy)} a ${vMapa(ymax, uy)}`, `con X de ${vMapa(r.xs[0], ux)} a ${vMapa(r.xs[r.xs.length - 1], ux)}`]]
        .map(([n, v, d]) => `<div class="ll-cifra"><div class="n">${esc(n)}</div><div class="v" style="font-size:24px">${esc(v)}</div><div class="d">${esc(d)}</div></div>`).join('');
      $('#ll-s-umb').innerHTML = umb.length ? umb.map(m => `<li><b style="color:${NEG};font-size:15px">${m.n}</b> <b style="color:${NEG}">${m.se === 'enciende' ? 'Se enciende' : 'Se apaga'}</b> «${esc(m.nombre)}» con ${esc(nomX)} ≈ ${esc(vMapa(m.x, ux))}${m.hoy ? ' · hoy está encendida' : ''}.</li>`).join('')
        : `<li>En este rango ninguna regla cambia de estado: ${esc(nomX)} puede moverse sin encender alertas nuevas.</li>`;
      // mapa de calor
      const box = $('#ll-s-hmbox'), H = r.mapa;
      if (!H) { box.style.display = 'none'; return; }
      box.style.display = '';
      const Z = H.z, uz = Z.unidad, nomZ = nom(Z), vals = [];
      H.grilla.forEach((fila, j) => fila.forEach((v, i) => vals.push([i, j, v])));
      const nums = vals.map(v => v[2]).filter(v => v != null), lo = Math.min(...nums), hi = Math.max(...nums);
      const iHoy = H.xs.reduce((b, x, i) => Math.abs(x - X.x0) < Math.abs(H.xs[b] - X.x0) ? i : b, 0), jHoy = H.zs.reduce((b, z, j) => Math.abs(z - Z.z0) < Math.abs(H.zs[b] - Z.z0) ? j : b, 0);
      $('#ll-s-hmh3').textContent = `${nomY} cruzando ${nomX} y ${nomZ}`;
      $('#ll-s-hmsub').textContent = `columnas: ${nomX} · filas: ${nomZ} · color: ${nomY} (más oscuro, más alto) · ${H.xs.length * H.zs.length} recálculos`;
      if (!chm) { chm = echarts.init($('#ll-s-hm'), null, { renderer: 'svg' }); charts.push(chm); }
      chm.setOption({ animation: false, grid: { left: 80, right: 90, top: 16, bottom: 56 },
        tooltip: { ...tip, formatter: p => `<b>${esc(nomY)}: ${esc(vMapa(p.value[2], uy))}</b><br>${esc(nomX)} ${esc(vMapa(H.xs[p.value[0]], ux))} · ${esc(nomZ)} ${esc(vMapa(H.zs[p.value[1]], uz))}<div style="margin-top:4px;color:#555">${esc(difU(p.value[2] - Y.y0, uy))} contra hoy (${esc(vMapa(Y.y0, uy))})</div>` },
        xAxis: { type: 'category', data: H.xs.map(fx), name: nomX, nameLocation: 'middle', nameGap: 34, nameTextStyle: { fontWeight: 600, color: '#3D3D3D' }, axisTick: { show: false }, axisLine: { lineStyle: { color: TINTA } }, axisLabel: { fontSize: 10.5, color: '#3D3D3D', interval: Math.ceil(H.xs.length / 9) - 1 } },
        yAxis: { type: 'category', data: H.zs.map(ejeU(uz)), name: nomZ, nameLocation: 'middle', nameGap: 58, nameTextStyle: { fontWeight: 600, color: '#3D3D3D' }, axisTick: { show: false }, axisLine: { show: false }, axisLabel: { fontSize: 10.5, color: '#3D3D3D' } },
        visualMap: { min: lo, max: hi, calculable: false, orient: 'vertical', right: 0, top: 'middle', itemHeight: 220, text: [vMapa(hi, uy), vMapa(lo, uy)], textStyle: { fontSize: 11 }, inRange: { color: ['#F4F1EA', AZUL3, AZUL2, AZUL, '#0E2A44'] } },
        series: [{ type: 'heatmap', data: vals, itemStyle: { borderColor: '#fff', borderWidth: 1 }, label: { show: H.xs.length <= 11, fontSize: 9.5, formatter: p => fy(p.value[2]) },
          markPoint: { symbol: 'rect', symbolSize: [Math.max(10, 700 / H.xs.length), Math.max(10, 340 / H.zs.length)], itemStyle: { color: 'transparent', borderColor: TINTA, borderWidth: 2.5 }, label: { show: false }, data: [{ coord: [iHoy, jHoy] }] } }] }, true);
    }
    sx.onchange = async () => { await cargarY(); };
    $('#ll-s-ir').onclick = calcular;
    $$('#ll-s-pres button').forEach(b => b.onclick = async () => { const p = S_PRES[+b.dataset.i]; sx.value = p[0]; await cargarY(p[1], p[2]); sz.value = p[3] || ''; await calcular(); });
    (async () => { if (sx.querySelector('option[value="embi"]')) sx.value = 'embi'; await cargarY('ku', 'wacc'); sz.value = sz.querySelector('option[value="beta_pais"]') ? 'beta_pais' : ''; await calcular(); })();
  }
  function seccionGrafo(G) {
    if (!G || !G.desab || !G.verificacion) return '';
    const D = G.desab, V = G.verificacion, vr = D.variantes, jpr = vr[0], dam = vr.find(f => /mismas primas/.test(f.variante));
    const nOK = V.resumen['OK'] + V.resumen['OK en cadena'], nEj = nOK + V.resumen['a revisar'];
    const repOK = D.reproduccion.every(x => x.ok), viol = D.restricciones.filter(x => x.viola), errs = viol.filter(x => x.tipo === 'error');
    const R = G.reglas_eleccion.find(x => x.id === 'JPR.riesgo_pais');
    return `<div class="ll-sec" id="ll-grafo"><div class="ll-kick"><i></i>Grafo de conocimiento · costo de capital</div>
      <h2>El Ku de ${pc(jpr.ku)} sale de ${G.conteo.formulas} fórmulas con cita; con la ruta de Damodaran el riesgo país pesa ${nf(Math.abs(dam.dku_pp), 2)} pp ${dam.dku_pp >= 0 ? 'más' : 'menos'}</h2>
      <p class="ll-porque" style="font-style:italic">Del RAG plano a un grafo que calcula: cada fórmula de Pereiro y Damodaran es una ficha con libro, DOC y página. Antes de entrar al grafo reproduce el ejemplo numérico de su libro. El grafo arma la cadena βu → βL → Ke → Kd → WACC, controla las unidades y evalúa las restricciones. ${repOK ? 'Reproduce al sexto decimal el Ku, el Ke, la βL, el WACC y el Ku real que usa la app.' : '<span class="ll-no">No reproduce todas las cifras de la app.</span>'}</p>
      <div class="ll-cifras">
        <div class="ll-cifra"><div class="n">Ejemplos de los libros</div><div class="v">${nOK} de ${nEj}</div><div class="d">reproducidos · ${V.resumen['a revisar']} a revisar · ${V.resumen['sin ejemplo']} fórmulas sin ejemplo</div></div>
        <div class="ll-cifra"><div class="n">Ku · regla JPR</div><div class="v">${pc(jpr.ku)}</div><div class="d">Pereiro (1 − R²) + tamaño 3 pp + iliquidez 2 pp · Ke ${pc(jpr.ke)}</div></div>
        <div class="ll-cifra"><div class="n">Ku · Damodaran λ = 1</div><div class="v">${pc(dam.ku)}</div><div class="d">con las mismas primas · ${pp(dam.dku_pp)} · Ke ${pc(dam.ke)}</div></div>
        <div class="ll-cifra"><div class="n">Restricciones</div><div class="v">${errs.length} errores</div><div class="d">${viol.length} avisos de ${D.restricciones.length}: ${viol.map(x => esc(x.nombre.toLowerCase())).join('; ')}</div></div></div>
      <p class="ll-porque"><b>Regla de elección</b>${esc(R.texto)} <span style="color:var(--gris)">${esc(R.fuente)}</span></p>
      <div class="ll-dos"><div>${porque('Cada barra es una forma de medir el mismo Ku con los datos de DESAB. Verde es la de la regla JPR. Pasá el cursor para ver la cuenta; hacé clic para abrir la traza con la fuente de cada fórmula.')}
        ${graf('ll-g-var', 'Ku de DESAB según la escuela', 'tanto por ciento anual en USD · la variante JPR en verde', 'grafo_conocimiento/salidas/desab_costo_capital.json con valuacion/datos/valor_solvencia.json', 300)}</div>
        <div>${porque('Las dos rutas comparten Rf y βu × ERP. La diferencia está en el riesgo país. Pereiro suma el EMBI entero y achica la prima de mercado con βpaís × (1 − R²). Damodaran suma el spread del país por la volatilidad relativa, con λ = 1.')}
        ${graf('ll-g-puente', 'De qué está hecho el Ku en cada ruta', 'puntos porcentuales · con las primas de la regla JPR en las dos', 'grafo_conocimiento (motor SymPy) · Pereiro ec. 3.10, DOC 40 pág. 134 · Damodaran, DOC 551 págs. 264–266', 300)}</div></div>
      <div class="ll-et"><span>?</span>Preguntarle al grafo</div>
      <div class="ll-preg"><input id="ll-gq" placeholder="Por ejemplo: ¿cuánto da el Ku si el riesgo país sube a 1.070 pb? · ¿qué PD da Merton con σ 35 %? · ¿qué grado da Altman con el EBIT repetible?" maxlength="300"><button class="ll-btn" id="ll-gir">Preguntar</button></div>
      <div id="ll-gvivo"></div>
      <div class="ll-et"><span>✓</span>Verificación · cada fórmula contra el ejemplo de su libro</div>
      <details><summary style="cursor:pointer;font:500 16px var(--serif)">${V.filas.length} filas: ${Object.entries(V.resumen).map(([k, n]) => `${n} ${esc(k)}`).join(' · ')} — ver la tabla</summary>
      <table class="ll-tab"><thead><tr><th>Fórmula</th><th>Ejemplo</th><th>Libro</th><th>Fórmula da</th><th>Estado</th><th>Cita</th></tr></thead><tbody>
      ${V.filas.map(x => `<tr><td style="font-family:var(--mono,monospace);font-size:11px">${esc(x.formula)}<div style="font-family:var(--sans);color:var(--gris)">${esc(x.autor)}</div></td><td>${esc(x.ejemplo)}</td>
        <td class="n">${valG(x.esperado, x.unidad)}${x.esperado_rating ? ' ' + esc(x.esperado_rating) : ''}</td><td class="n">${x.valor == null ? '–' : valG(x.valor, x.unidad) + (x.rating ? ' ' + esc(x.rating) : '')}${x.estado === 'OK en cadena' ? `<div style="font-size:11px;color:var(--gris)">en cadena ${valG(x.valor_cadena, x.unidad)}</div>` : ''}</td>
        <td><span class="${ESTADO[x.estado] || ''}">${esc(x.estado)}</span>${x.nota ? `<div style="font-size:11px;color:var(--gris)">${esc(x.nota)}</div>` : ''}</td><td style="font-size:11.5px">${esc(x.cita)}</td></tr>`).join('')}</tbody></table>
      <p style="font-size:12px;color:var(--gris)">Control de unidades: ${V.unidades.filter(u => u.ok).length} de ${V.unidades.length} pruebas (rechaza tasa + veces, monto + días, días sin pasar a años y un Ku cargado en puntos).</p></details>
      <div class="ll-et"><span>!</span>Reglas y restricciones con los datos de DESAB</div>${tarjetasReglas(D.restricciones, G.reglas_eleccion)}
      <p class="ll-porque"><b>Recálculo incremental</b>Con el EMBI diario del 20/11 (1.070 pb) se recalculan ${D.recalculo_embi.recalculados.length} nodos y quedan quietos ${D.recalculo_embi.no_tocados.length}: Ku ${pc(D.recalculo_embi.cambios.ku.antes)} → ${pc(D.recalculo_embi.cambios.ku.despues)}, WACC ${pc(D.recalculo_embi.cambios.wacc.antes)} → ${pc(D.recalculo_embi.cambios.wacc.despues)}. βL, Kd y toda la ruta de Damodaran no dependen del EMBI.</p>
      <p style="font-size:12px;color:var(--gris)">Fichas: ${G.conteo.conceptos} conceptos, ${G.conteo.formulas} fórmulas, ${G.conteo.parametros} parámetros, ${G.conteo.restricciones} restricciones, ${G.conteo.relaciones} relaciones · grafo_conocimiento/fichas/costo_capital.json · versión ${esc(G.version)}</p></div>`;
  }
  function tablaVerif(V, propPct) {
    return `<details><summary style="cursor:pointer;font:500 16px var(--serif)">${V.filas.filter(x => x.estado !== 'paso intermedio').length} filas: ${Object.entries(V.resumen).map(([k, n]) => `${n} ${esc(k)}`).join(' · ')} — ver la tabla</summary>
      <table class="ll-tab"><thead><tr><th>Fórmula</th><th>Ejemplo</th><th>Libro</th><th>Fórmula da</th><th>Estado</th><th>Cita</th></tr></thead><tbody>
      ${V.filas.filter(x => x.estado !== 'paso intermedio').map(x => `<tr><td style="font-family:var(--mono,monospace);font-size:11px">${esc(x.formula)}<div style="font-family:var(--sans);color:var(--gris)">${esc(x.autor)}</div></td><td>${esc(x.ejemplo)}</td>
        <td class="n">${x.esperado != null ? valG(x.esperado, x.unidad, propPct) : ''}${x.esperado_rating ? ' ' + esc(x.esperado_rating) : x.esperado == null ? '–' : ''}</td>
        <td class="n">${x.valor == null ? '–' : typeof x.valor === 'string' ? esc(x.valor) : valG(x.valor, x.unidad, propPct) + (x.rating ? ' ' + esc(x.rating) : '')}${x.estado === 'OK en cadena' ? `<div style="font-size:11px;color:var(--gris)">en cadena ${valG(x.valor_cadena, x.unidad, propPct)}</div>` : ''}</td>
        <td><span class="${ESTADO[x.estado] || ''}">${esc(x.estado)}</span>${x.nota ? `<div style="font-size:11px;color:var(--gris)">${esc(x.nota)}</div>` : ''}</td><td style="font-size:11.5px">${esc(x.cita)}</td></tr>`).join('')}</tbody></table>
      <p style="font-size:12px;color:var(--gris)">Control de unidades: ${V.unidades.filter(u => u.ok).length} de ${V.unidades.length} pruebas.</p></details>`;
  }
  function seccionSolvencia(G) {
    const S = G && G.solvencia; if (!S || !S.desab) return '';
    const D = S.desab, v = D.valores, V = S.verificacion, nOK = V.resumen['OK'] + V.resumen['OK en cadena'], nEj = nOK + V.resumen['a revisar'];
    const repOK = D.reproduccion.every(x => x.ok), viol = D.restricciones.filter(x => x.viola), kds = D.kd_vias.map(k => k.kd);
    const ejemplos = ['¿Qué grado equivalente da Altman con el EBIT repetible?', '¿Qué probabilidad de default da Merton si la volatilidad es 35 %?', '¿Qué Kd implica Merton?', '¿Qué Z″ de Altman tiene DESAB si el EBIT es 4 millones?'];
    return `<div class="ll-sec" id="ll-solv"><div class="ll-kick"><i></i>Grafo de conocimiento · solvencia (Altman y Merton)</div>
      <h2>Altman da ${esc(v.bre)} y Merton ${pc(v.pd_merton, 1)} de default a un año; unidos al costo de capital, el Kd va de ${pc(Math.min(...kds), 1)} a ${pc(Math.max(...kds), 1)} según la vía</h2>
      <p class="ll-porque" style="font-style:italic">Mismo método que el costo de capital: ${S.conteo.formulas} fórmulas con libro, DOC y página, verificadas contra los ejemplos de Altman, Jorion y Saunders. El grafo de solvencia comparte nodos con el del costo de capital (Rf, spread del país, tabla de ratings y Kd): así el Z″ y Merton dan dos vías más para el costo de la deuda. ${repOK ? `Reproduce los ${D.reproduccion.length} números de solvencia de la app (Z″, grados, PD de Altman, DD y PD de Merton) y su sensibilidad a σ.` : '<span class="ll-no">No reproduce todas las cifras de la app.</span>'}</p>
      <div class="ll-cifras">
        <div class="ll-cifra"><div class="n">Ejemplos de los libros</div><div class="v">${nOK} de ${nEj}</div><div class="d">reproducidos · ${V.resumen['a revisar']} a revisar · ${V.resumen['sin ejemplo']} fórmulas sin ejemplo</div></div>
        <div class="ll-cifra"><div class="n">Z″ de Altman · EJ26</div><div class="v">${nf(v.z2, 2)} <span style="font-size:20px">${esc(v.bre)}</span></div><div class="d">repetible ${nf(v.z2_rep, 2)} (${esc(v.bre_rep)}) · PD del grado ${pc(v.pd1_altman)} a 1 año, ${pc(v.pd5_altman)} a 5</div></div>
        <div class="ll-cifra"><div class="n">Merton · un año</div><div class="v">${pc(v.pd_merton, 1)}</div><div class="d">DD ${nf(v.dd_merton, 2)} con σ 24,5 % y el activo contable · spread ${pc(v.spread_merton)}</div></div>
        <div class="ll-cifra"><div class="n">Restricciones</div><div class="v">${viol.filter(x => x.tipo === 'error').length} errores</div><div class="d">${viol.length} avisos: ${viol.map(x => esc(x.nombre.toLowerCase())).join('; ')}</div></div></div>
      <p class="ll-porque"><b>Reglas de elección</b>${S.reglas_eleccion.map(r => esc(r.texto)).join(' ')}</p>
      <div class="ll-dos"><div>${porque('El Z″ es una suma: la constante de Altman más cuatro cocientes del balance con sus pesos. La última barra repite la cuenta con el EBIT repetible, sin rentas de la macro: baja de BB− a B+. Hacé clic para ver la traza hasta la PD.')}
        ${graf('ll-s-z', 'De qué está hecho el Z″ de DESAB', 'aporte de cada término · EJ26, balance a jun-26 en USD', 'grafo_conocimiento con valuacion/datos/valor_solvencia.json · Altman, DOC 1 pág. 215', 300)}</div>
        <div>${porque('Cuatro maneras de medir el costo de la deuda en el mismo grafo. Verde es el observado, el que usa la regla JPR. El sintético por cobertura y el del grado de Altman suman el spread del país. Merton suma a Rf el spread que implica la distancia al default.')}
        ${graf('ll-s-kd', 'Costo de la deuda según la vía', 'tanto por ciento anual en USD', 'grafo_conocimiento (costo de capital + solvencia)', 300)}</div></div>
      <div class="ll-dos"><div>${porque('La PD de Merton depende de la volatilidad de los activos, que en DESAB no se observa: la app supone 24,5 %. Las barras grises son la mortalidad histórica del grado de Altman, una frecuencia real, no neutral al riesgo; por eso no se promedian.')}
        ${graf('ll-s-pd', 'Probabilidad de default: Merton según σ y Altman según el grado', 'tanto por ciento · Merton a un año; Altman a uno y cinco años', 'Merton: Christoffersen, DOC 1091 pág. 285 · mortalidad: Altman, DOC 1 pág. 211', 300)}</div>
        <div><div class="ll-et"><span>?</span>Preguntas de solvencia para el grafo</div>
        <p style="font-size:13px;color:var(--tinta2)">Van a la misma caja de preguntas del grafo, más arriba. Hacé clic en una:</p>
        ${ejemplos.map(q => `<p><a href="#" class="ll-btn" data-gq="${esc(q)}" style="display:inline-block;text-decoration:none;font-weight:500">${esc(q)}</a></p>`).join('')}
        <p class="ll-porque"><b>Recálculo incremental</b>Con el EBIT repetible en lugar del informado se recalculan ${D.recalculo_ebit_repetible.recalculados.length} nodos: ${D.recalculo_ebit_repetible.recalculados.map(esc).join(', ')}. Merton no cambia: no usa el EBIT.</p>
        <p class="ll-porque"><b>Dos Rf</b>Merton usa 4,20 % y el costo de capital ${pc(D.merton_con_rf.r)}. Con el mismo Rf, la PD de Merton baja a ${pc(D.merton_con_rf.pd)} y el spread a ${pc(D.merton_con_rf.spread)}.</p></div></div>
      <div class="ll-et"><span>✓</span>Verificación · cada fórmula contra el ejemplo de su libro</div>${tablaVerif(V, true)}
      <div class="ll-et"><span>!</span>Reglas y restricciones con los datos de DESAB</div>${tarjetasReglas(D.restricciones, S.reglas_eleccion)}
      <p style="font-size:12px;color:var(--gris)">Fichas: ${S.conteo.conceptos} conceptos, ${S.conteo.formulas} fórmulas, ${S.conteo.parametros} parámetros, ${S.conteo.restricciones} restricciones, ${S.conteo.relaciones} relaciones · grafo_conocimiento/fichas/solvencia.json y grafo_solvencia.json · versión ${esc(S.version)}</p></div>`;
  }
  // ---------------------------------------------------------------- valor y EVA (Koller)
  function seccionValor(G) {
    const S = G && G.valor; if (!S || !S.desab) return '';
    const D = S.desab, v = D.valores, d = D.datos, V = S.verificacion, nOK = V.resumen['OK'] + V.resumen['OK en cadena'], nEj = nOK + V.resumen['a revisar'];
    const repOK = D.reproduccion.every(x => x.ok), hOK = D.historia.filter(h => h.ok).length, kneg = D.historia.filter(h => h.k_negativo);
    const peso = d.ronic_term / v.ku;
    const ejemplos = ['¿Cuál es el EVA de DESAB?', '¿Y el EVA con un NOPAT de 4 millones?', '¿Qué EVA da al Ku?', '¿Cuánto vale el valor de continuidad si el RONIC es 20 %?', '¿Cuál es la tasa de reinversión?'];
    return `<div class="ll-sec" id="ll-valor"><div class="ll-kick"><i></i>Grafo de conocimiento · valor y EVA (McKinsey, Koller)</div>
      <h2>El ROIC de ${pc(v.roic)} no llega al costo efectivo de ${pc(d.wacc_efectivo)}: EVA ${M(v.eva)} por año. Y con un RONIC de ${pc(d.ronic_term)} contra un Ku de ${pc(v.ku)}, cada peso que se reinvierte para crecer vale ${nf(peso, 2)}</h2>
      <p class="ll-porque" style="font-style:italic">Tercer dominio, con el mismo método: ${S.conteo.formulas} fórmulas de Koller, Goedhart y Wessels con DOC y página, verificadas contra Value Inc., Volume Inc., Lily's Dresses y GlobalCo. El grafo de valor toma el Ku del grafo del costo de capital: así quedan escritas como reglas las dos tasas de la app, el costo efectivo para medir el EVA y el Ku para valuar. ${repOK ? `Reproduce el ROIC, el EVA, el EVA repetible y el valor de continuidad de la app, y el EVA de ${hOK} ejercicios con el mismo grafo.` : '<span class="ll-no">No reproduce todas las cifras de la app.</span>'}</p>
      <div class="ll-cifras">
        <div class="ll-cifra"><div class="n">Ejemplos de Koller</div><div class="v">${nOK} de ${nEj}</div><div class="d">reproducidos · ${V.resumen['a revisar']} a revisar (redondeos que el libro declara) · ${V.resumen['sin ejemplo']} sin ejemplo</div></div>
        <div class="ll-cifra"><div class="n">EVA · EJ26</div><div class="v">${M(v.eva)}</div><div class="d">repetible ${M(v.eva_rep)} · al Ku sería ${M(v.eva_ku)}</div></div>
        <div class="ll-cifra"><div class="n">ROIC · costo efectivo</div><div class="v">${pc(v.roic)}</div><div class="d">contra ${pc(d.wacc_efectivo)} · capital ${M(d.ic, 1)} · NOPAT ${M(d.nopat)}</div></div>
        <div class="ll-cifra"><div class="n">Valor de continuidad</div><div class="v">${M(v.vt)}</div><div class="d">al Ku, g ${pc(d.g_term, 0)} · hoy vale ${M(v.vt_vp)} · reinversión ${pc(v.reinversion, 0)} del NOPAT</div></div></div>
      <p class="ll-porque"><b>Reglas de elección</b>${S.reglas_eleccion.map(r => esc(r.texto)).join(' ')}</p>
      <div class="ll-dos"><div>${porque('El ROIC es la suma de lo que aporta cada fuente de resultado sobre el capital. Las barras azules se repiten año a año; las grises son rentas de la macro que no se repiten. La línea es el costo efectivo del capital: lo que falta para llegar es el EVA negativo. Hacé clic para ver la traza del EVA.')}
        ${graf('ll-v-roic', 'De qué está hecho el ROIC de DESAB', 'puntos porcentuales del capital invertido · EJ26 · línea: costo efectivo del capital', 'rentabilidad/roic_descompuesto.json (EJ26) · Koller, DOC 571 págs. 61 y 208', 320)}</div>
        <div>${porque(`El EVA de cada ejercicio, recalculado por el mismo grafo: capital × (ROIC − costo efectivo). Las líneas son el ROIC y el costo efectivo. ${kneg.length ? `En ${kneg.map(h => 'EJ' + (h.ej % 100)).join(' y ')} el capital invertido fue negativo, así que el ROIC no tiene sentido: la app toma EVA = NOPAT y el grafo lo marca como restricción.` : ''}`)}
        ${graf('ll-v-hist', 'EVA por ejercicio, recalculado por el grafo', 'M USD por año (barras) · ROIC y costo efectivo en % (líneas)', 'grafo_conocimiento con rentabilidad/roic_descompuesto.json', 320)}</div></div>
      <div class="ll-dos"><div>${porque('El cuadro de Koller (Exhibit 3.6) con los números de DESAB: cuántas veces el NOPAT vale la empresa en la perpetuidad, según el rendimiento del capital nuevo y el crecimiento, a la tasa Ku. Por debajo de la fila del Ku, crecer baja el valor; por encima, lo sube. El recuadro rojo es DESAB.')}
        ${graf('ll-v-mapa', 'Valor de continuidad como múltiplo del NOPAT, según RONIC y crecimiento', 'veces el NOPAT del año siguiente · tasa Ku · el recuadro es DESAB', 'Koller, DOC 571 págs. 53–54 (fórmula de los impulsores y Exhibit 3.6) · grafo_conocimiento', 320)}</div>
        <div>${porque('Las dos reglas de elección, en números. El EVA se mide con el costo efectivo; si se midiera con el Ku, el año destruiría ocho veces más. El valor se calcula con el Ku; si se usara el costo efectivo (con proveedores a tasa 0), el valor de continuidad se multiplicaría por cinco gracias a un subsidio. Verde es lo que eligió la regla JPR.')}
        ${graf('ll-v-reglas', 'Qué cambia según la tasa que se use', 'M USD · EVA por año y valor de continuidad', 'grafo_conocimiento (valor + costo de capital) · reglas JPR.tasa_eva y JPR.tasa_valor', 320)}</div></div>
      <div class="ll-et"><span>?</span>Preguntas de valor para el grafo</div>
      <p style="font-size:13px;color:var(--tinta2)">Van a la caja de preguntas del grafo, más arriba. Hacé clic en una:</p>
      <p>${ejemplos.map(q => `<a href="#" class="ll-btn" data-gq="${esc(q)}" style="display:inline-block;text-decoration:none;font-weight:500;margin:0 8px 8px 0">${esc(q)}</a>`).join('')}</p>
      <p class="ll-porque"><b>Recálculo incremental</b>Con RONIC = Ku, el caso de convergencia de Koller, el valor de continuidad pasa a ${M(D.recalculo_ronic_ku.vt)} (hoy ${M(D.recalculo_ronic_ku.vt_vp)}). Con RONIC de 20 % llega a ${M(D.recalculo_ronic_20.vt)}. Se recalculan ${D.recalculo_ronic_ku.recalculados.length} nodos: ${D.recalculo_ronic_ku.recalculados.map(esc).join(', ')}.</p>
      <div class="ll-et"><span>✓</span>Verificación · cada fórmula contra el ejemplo de Koller</div>${tablaVerif(V, true)}
      <div class="ll-et"><span>!</span>Reglas y restricciones con los datos de DESAB</div>${tarjetasReglas(D.restricciones, S.reglas_eleccion)}
      <p style="font-size:12px;color:var(--gris)">Fichas: ${S.conteo.conceptos} conceptos, ${S.conteo.formulas} fórmulas, ${S.conteo.parametros} parámetros, ${S.conteo.restricciones} restricciones, ${S.conteo.relaciones} relaciones · grafo_conocimiento/fichas/valor.json y grafo_valor.json · versión ${esc(S.version)}</p></div>`;
  }
  function pintarValor(G, ctx) {
    const S = G && G.valor; if (!S || !S.desab || !$('#ll-v-roic')) return;
    const D = S.desab, v = D.valores, d = D.datos, C = D.componentes;
    const abrir = (titulo, pasos, expr) => ctx.D.abrir(titulo, async el => {
      el.innerHTML = `<div class="ll" style="max-width:none"><div class="ll-kick"><i></i>Del dato a la cifra · cada paso con su fórmula y su fuente</div>
        ${expr ? `<p style="font:italic 15px/1.5 var(--serif)">Expresión compuesta: <span style="font-family:var(--mono,monospace);font-style:normal;font-size:12.5px">${esc(expr)}</span></p>` : ''}${trazaG(pasos)}</div>`; });
    // 1 · ROIC en cascada
    const P = Object.entries(C.rep).map(([n, x]) => ({ n, x, rep: true })).concat(Object.entries(C.norep).map(([n, x]) => ({ n, x, rep: false })));
    let acc = 0; const base = [], val = [], col = [], et = [], op = [];
    P.forEach(p => { const a = acc, b = acc + p.x * 100; base.push(Math.min(a, b)); val.push(Math.abs(p.x * 100)); col.push(p.rep ? (p.x >= 0 ? AZUL2 : NEG) : GRIS); et.push((p.x >= 0 ? '+' : '−') + nf(Math.abs(p.x * 100), 2)); op.push(`${esc(p.n)}: ${nf(p.x * C.K, 3)} M USD ÷ capital ${nf(C.K, 2)} M = ${nf(p.x * 100, 2)} pp · ${p.rep ? 'repetible' : 'no repetible (renta de la macro)'}`); acc = b; });
    base.push(0); val.push(v.roic * 100); col.push(AZUL); et.push(pc(v.roic)); op.push(`ROIC = NOPAT ÷ capital = ${nf(d.nopat, 3)} ÷ ${nf(d.ic, 3)} = ${pc(v.roic, 3)} (repetible ${pc(v.roic_rep, 2)})`);
    const cats = P.map(p => p.n.replace(' (TC real de EJ26)', '').replace('Margen insumos a reposición', 'Margen insumos').replace('Provisión de rebates al cierre', 'Provisión de rebates')).concat(['ROIC']);
    const c1 = chart($('#ll-v-roic'), { grid: { left: 50, right: 20, top: 30, bottom: 92 }, tooltip: { ...tip, trigger: 'item', formatter: q => `<b>${esc(cats[q.dataIndex])}</b><br>${op[q.dataIndex]}` },
      xAxis: { ...ejeX(cats), axisLabel: { color: '#3D3D3D', fontSize: 9.5, interval: 0, rotate: 38 } }, yAxis: ejeY(x => nf(x, 0)),
      series: [{ type: 'bar', stack: 'r', silent: true, itemStyle: { color: 'transparent' }, data: base, tooltip: { show: false } },
        { type: 'bar', stack: 'r', barMaxWidth: 34, data: val.map((x, i) => ({ value: x, itemStyle: { color: col[i] } })), label: { show: true, position: 'top', formatter: q => et[q.dataIndex], fontSize: 9.5, color: TINTA },
          markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1.2, type: [5, 3] }, label: { formatter: `costo efectivo ${pc(d.wacc_efectivo)} · EVA ${M(v.eva)}`, position: 'insideEndTop', fontSize: 10, color: TINTA }, data: [{ yAxis: d.wacc_efectivo * 100 }] } }] });
    c1.on('click', () => abrir('Traza del EVA · grafo de conocimiento', D.traza_eva, 'eva = ' + D.simbolica.eva));
    // 2 · historia del EVA
    const H = D.historia.filter(h => h.ej >= 2011);
    chart($('#ll-v-hist'), { grid: { left: 50, right: 52, top: 34, bottom: 40 }, legend: { top: 0, textStyle: { fontSize: 10.5 }, itemWidth: 12, itemHeight: 8 },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => { const h = H[ps[0].dataIndex]; return `<b>EJ${h.ej % 100}</b><br>EVA = ${nf(h.K, 2)} × (${pc(h.roic)} − ${pc(h.wacc)}) = ${Ms(h.eva, 3)}<br>repetible ${Ms(h.eva_rep, 3)} · app ${Ms(h.eva_app, 3)} ${h.ok ? '<span style="color:' + AZUL + '">igual</span>' : '<span style="color:' + NEG + '">capital negativo: la app toma EVA = NOPAT</span>'}`; } },
      xAxis: ejeX(H.map(h => 'EJ' + (h.ej % 100))), yAxis: [ejeY(x => nf(x, 0)), { type: 'value', axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false }, axisLabel: { formatter: x => nf(x, 0) + ' %', fontSize: 10 }, max: 30, min: -10 }],
      series: [{ name: 'EVA', type: 'bar', barMaxWidth: 22, data: H.map(h => ({ value: h.k_negativo ? null : h.eva, itemStyle: { color: h.eva >= 0 ? AZUL : NEG } })) },
        { name: 'EVA repetible', type: 'bar', barMaxWidth: 22, data: H.map(h => h.k_negativo ? null : h.eva_rep), itemStyle: { color: AZUL3 } },
        { name: 'ROIC', type: 'line', yAxisIndex: 1, data: H.map(h => h.k_negativo ? null : h.roic * 100), symbol: 'circle', symbolSize: 4, lineStyle: { color: TINTA, width: 1.5 }, itemStyle: { color: TINTA } },
        { name: 'Costo efectivo', type: 'line', yAxisIndex: 1, data: H.map(h => h.wacc * 100), symbol: 'none', lineStyle: { color: GRIS, width: 1.5, type: [5, 3] }, itemStyle: { color: GRIS } }] });
    // 3 · mapa de Koller
    const Gr = D.grilla, xs = Gr.g.map(g => 'g ' + nf(g * 100, 0) + ' %'), ys = Gr.ronic.map(r => Math.abs(r - Gr.ku) < 1e-4 ? `RONIC ${nf(r * 100, 2)} % = Ku` : Math.abs(r - d.ronic_term) < 1e-4 ? `RONIC ${nf(r * 100, 2)} % (DESAB)` : `RONIC ${nf(r * 100, 0)} %`);
    const celdas = Gr.celdas.map(c => [Gr.g.indexOf(c.g), Gr.ronic.indexOf(c.ronic), c.multiplo]);
    const neutro = 1 / Gr.ku, mx = Math.max(...celdas.map(c => c[2])), mn = Math.min(...celdas.map(c => c[2]));
    const iD = [Gr.g.indexOf(d.g_term), Gr.ronic.findIndex(r => Math.abs(r - d.ronic_term) < 1e-4)];
    const c3 = chart($('#ll-v-mapa'), { grid: { left: 150, right: 20, top: 16, bottom: 40 },
      tooltip: { ...tip, trigger: 'item', formatter: q => { const [i, j, m] = q.value; return `<b>RONIC ${nf(Gr.ronic[j] * 100, 2)} % · g ${nf(Gr.g[i] * 100, 0)} %</b><br>(1 − g/RONIC)/(Ku − g) = (1 − ${nf(Gr.g[i], 2)}/${nf(Gr.ronic[j], 4)})/(${nf(Gr.ku, 4)} − ${nf(Gr.g[i], 2)}) = <b>${nf(m, 2)} veces</b><br>sin crecer valdría ${nf(neutro, 2)} veces: ${m > neutro + 1e-9 ? 'crecer suma valor' : m < neutro - 1e-9 ? 'crecer resta valor' : 'crecer no cambia el valor'}`; } },
      xAxis: { type: 'category', data: xs, splitArea: { show: false }, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false } },
      yAxis: { type: 'category', data: ys, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { fontSize: 10.5 } },
      visualMap: { show: false, min: mn, max: mx, inRange: { color: ['#F1E3E3', '#F4F2EE', AZUL3, AZUL] }, dimension: 2 },
      series: [{ type: 'heatmap', data: celdas, label: { show: true, formatter: q => nf(q.value[2], 1), fontSize: 11, color: TINTA }, itemStyle: { borderColor: '#fff', borderWidth: 2 },
        markPoint: { symbol: 'rect', symbolSize: [10, 10], silent: true, data: [] } },
        { type: 'scatter', data: [[iD[0], iD[1]]], symbol: 'rect', symbolSize: [Math.max(40, ($('#ll-v-mapa').clientWidth - 170) / xs.length - 4), 280 / ys.length - 6], itemStyle: { color: 'transparent', borderColor: '#C8102E', borderWidth: 2.5 }, silent: true, z: 5 }] });
    c3.on('click', () => abrir('Traza del valor de continuidad · grafo de conocimiento', D.traza_vt, 'vt_vp = ' + D.simbolica.vt_vp));
    // 4 · las dos reglas
    barras($('#ll-v-reglas'), [
      { n: 'EVA · costo efectivo (regla JPR)', v: v.eva_efectivo, color: VERDE, etq: Ms(v.eva_efectivo), op: `${nf(d.ic, 2)} × (${pc(v.roic)} − ${pc(d.wacc_efectivo)}) = ${Ms(v.eva_efectivo, 3)} por año` },
      { n: 'EVA · al Ku', v: v.eva_ku, color: AZUL3, etq: Ms(v.eva_ku), op: `${nf(d.ic, 2)} × (${pc(v.roic)} − ${pc(v.ku)}) = ${Ms(v.eva_ku, 3)} por año` },
      { n: 'Valor de continuidad · Ku (regla JPR)', v: v.vt_ku, color: VERDE, etq: M(v.vt_ku), op: `NOPAT ${nf(v.nop6, 3)} × (1 − ${pc(d.g_term, 0)}/${pc(d.ronic_term)}) ÷ (${pc(v.ku)} − ${pc(d.g_term, 0)}) = ${M(v.vt_ku, 3)}` },
      { n: 'Valor de continuidad · costo efectivo', v: v.vt_efectivo, color: AZUL3, etq: M(v.vt_efectivo), op: `mismo NOPAT ÷ (${pc(d.wacc_efectivo)} − ${pc(d.g_term, 0)}) = ${M(v.vt_efectivo, 3)}: el subsidio de los proveedores pasa a ser valor` }],
      { fmt: x => nf(x, 0), onClick: i => i < 2 ? abrir('Traza del EVA · grafo de conocimiento', D.traza_eva, 'eva = ' + D.simbolica.eva) : abrir('Traza del valor de continuidad · grafo de conocimiento', D.traza_vt, 'vt_vp = ' + D.simbolica.vt_vp) });
    charts[charts.length - 1].setOption({ grid: { top: 34, bottom: 64 }, xAxis: { axisLabel: { width: 110, fontSize: 10 } } });
  }
  // ---------------------------------------------------------------- piezas comunes de los dominios nuevos
  const abrirTraza = (ctx, titulo, pasos, expr) => ctx.D.abrir(titulo, async el => {
    el.innerHTML = `<div class="ll" style="max-width:none"><div class="ll-kick"><i></i>Del dato a la cifra · cada paso con su fórmula y su fuente</div>
      ${expr ? `<p style="font:italic 15px/1.5 var(--serif)">Expresión compuesta: <span style="font-family:var(--mono,monospace);font-style:normal;font-size:12.5px">${esc(expr)}</span></p>` : ''}${trazaG(pasos)}</div>`; });
  const cifrasEj = (S, extra) => { const V = S.verificacion, n = V.resumen['OK'] + V.resumen['OK en cadena'], t = n + V.resumen['a revisar'];
    return `<div class="ll-cifra"><div class="n">Ejemplos del libro</div><div class="v">${n} de ${t}</div><div class="d">reproducidos · ${V.resumen['a revisar']} a revisar · ${V.resumen['sin ejemplo']} sin ejemplo${extra ? ' · ' + extra : ''}</div></div>`; };
  const pieDominio = (S, archivo, ejemplos) => `
      ${ejemplos && ejemplos.length ? `<div class="ll-et"><span>?</span>Preguntas para el grafo</div><p style="font-size:13px;color:var(--tinta2)">Van a la caja de preguntas del grafo, más arriba. Hacé clic en una:</p>
      <p>${ejemplos.map(q => `<a href="#" class="ll-btn" data-gq="${esc(q)}" style="display:inline-block;text-decoration:none;font-weight:500;margin:0 8px 8px 0">${esc(q)}</a>`).join('')}</p>` : ''}
      <div class="ll-et"><span>✓</span>Verificación · cada fórmula contra el ejemplo de su libro</div>${tablaVerif(S.verificacion, true)}
      <div class="ll-et"><span>!</span>Reglas y restricciones con los datos de DESAB</div>${tarjetasReglas(S.desab.restricciones, S.reglas_eleccion)}
      <p style="font-size:12px;color:var(--gris)">Fichas: ${S.conteo.conceptos} conceptos, ${S.conteo.formulas} fórmulas, ${S.conteo.parametros} parámetros, ${S.conteo.restricciones} restricciones, ${S.conteo.relaciones} relaciones · grafo_conocimiento/fichas/${archivo} · versión ${esc(S.version)}</p>`;
  const conectarPreguntas = () => $$('[data-gq]').forEach(a => a.onclick = ev => { ev.preventDefault(); const inp = $('#ll-gq'); if (!inp) return; inp.value = a.dataset.gq; inp.scrollIntoView({ block: 'center' }); $('#ll-gir').click(); });

  // ---------------------------------------------------------------- CFROI (Madden)
  function seccionCfroi(G) {
    const S = G && G.cfroi; if (!S || !S.desab) return '';
    const D = S.desab, v = D.valores, d = D.datos, repOK = D.reproduccion.every(x => x.ok), hOK = D.historia.filter(h => h.ok).length;
    return `<div class="ll-sec" id="ll-cfroi"><div class="ll-kick"><i></i>Grafo de conocimiento · CFROI (Madden, HOLT)</div>
      <h2>El CFROI real de DESAB es ${pc(v.cfroi)} contra un Ku real de ${pc(v.ku_real)}: los activos brutos pierden ${M(-v.valor_creado)} por año, y con el fade de HOLT el pronóstico sube sólo a ${pc(v.cfroi_futuro)} en cinco años</h2>
      <p class="ll-porque" style="font-style:italic">Cuarto dominio: ${S.conteo.formulas} fórmulas de Madden verificadas contra la firma modelo del capítulo 3, Hershey 1993 y Donaldson Co. El CFROI es una TIR real, sin contabilidad: los activos brutos ajustados por inflación, el flujo bruto durante la vida de los activos (${nf(d.vida, 0)} años) y la liberación de los no depreciables. Se compara con el Ku real del grafo del costo de capital. ${repOK ? `Reproduce el CFROI de la app en los ${hOK} ejercicios, el % Future, el valor y el crecimiento sostenible.` : '<span class="ll-no">No reproduce todas las cifras de la app.</span>'}</p>
      <div class="ll-cifras">${cifrasEj(S)}
        <div class="ll-cifra"><div class="n">CFROI · EJ26</div><div class="v">${pc(v.cfroi)}</div><div class="d">activos brutos ${M(d.activos_brutos, 1)} · flujo bruto ${M(d.flujo_bruto)} · vida ${nf(d.vida, 0)} años</div></div>
        <div class="ll-cifra"><div class="n">Diferencial · valor creado</div><div class="v">${pp(v.spread_cfroi * 100)}</div><div class="d">contra Ku real ${pc(v.ku_real)} · ${Ms(v.valor_creado)} por año</div></div>
        <div class="ll-cifra"><div class="n">% Future</div><div class="v">${nf(v.pct_future * 100, 0)} %</div><div class="d">existentes ${M(d.pv_existentes, 1)} · futuras ${Ms(d.pv_futuras, 1)} · crecimiento sostenible ${pc(v.g_sostenible)}</div></div></div>
      <p class="ll-porque"><b>Regla de elección</b>${S.reglas_eleccion.map(r => esc(r.texto)).join(' ')}</p>
      <div class="ll-dos"><div>${porque('El CFROI de cada ejercicio, recalculado por el grafo con la TIR de Madden, contra la tasa real de ese año. Las barras son el valor que los activos brutos crearon o destruyeron: activos × (CFROI − tasa). Hacé clic para ver la traza.')}
        ${graf('ll-c-hist', 'CFROI contra la tasa real, por ejercicio', 'tanto por ciento real (líneas) · valor creado en M USD (barras)', 'grafo_conocimiento con valor_solvencia.json (cfroi.hist) · Madden, DOC 27 pág. 130', 320)}</div>
        <div>${porque('Lo que pronostica cada fade a partir del CFROI de hoy. HOLT elimina el 10 % del diferencial por año hacia el 6 % real; el fade medido en DESAB elimina el 54 %. Aun en el mejor caso el CFROI queda lejos del Ku real: la línea punteada de arriba.')}
        ${graf('ll-c-fade', 'CFROI pronosticado según el fade', 'tanto por ciento real · años desde hoy', 'Madden, DOC 27 págs. 110 y 193 · fade propio: regresión EJ13–EJ26', 320)}</div></div>
      <div class="ll-dos"><div>${porque('El valor de Madden es la suma de dos partes: lo que valen los activos que ya están (el flujo que se apaga en su vida remanente) y lo que agregan las inversiones futuras al CFROI pronosticado. En DESAB las futuras restan: por eso el % Future es negativo.')}
        ${graf('ll-c-pf', 'Valor de las operaciones: activos existentes más inversiones futuras', 'M USD de hoy · caso con fade HOLT', 'valor_solvencia.json (cfroi.casos.fade_holt) · Madden, DOC 27 pág. 200', 300)}</div>
        <div>${porque('Cuatro maneras de medir el rendimiento y dos de medir la tasa, en el mismo grafo. El ROIC y el costo efectivo son nominales; el CFROI y el Ku real son reales. El 6 % es el promedio de largo plazo de HOLT.')}
        ${graf('ll-c-comp', 'Rendimientos y tasas de DESAB en un solo lugar', 'tanto por ciento · EJ26', 'grafo_conocimiento: costo de capital, valor y CFROI', 300)}</div></div>
      ${pieDominio(S, 'cfroi.json y grafo_cfroi.json', ['¿Cuál es el CFROI de DESAB?', '¿Qué CFROI tendría en 10 años con el fade de HOLT?', '¿Cuál es el % Future?', '¿Cuánto valor creó según Madden?'])}</div>`;
  }
  function pintarCfroi(G, ctx) {
    const S = G && G.cfroi; if (!S || !S.desab || !$('#ll-c-hist')) return;
    const D = S.desab, v = D.valores, d = D.datos, H = D.historia;
    const tr = () => abrirTraza(ctx, 'Traza del valor creado · CFROI', D.traza_cfroi);
    const c1 = chart($('#ll-c-hist'), { grid: { left: 50, right: 52, top: 34, bottom: 40 }, legend: { top: 0, textStyle: { fontSize: 10.5 }, itemWidth: 12, itemHeight: 8 },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => { const h = H[ps[0].dataIndex]; return `<b>EJ${h.ej % 100}</b><br>CFROI = TIR(activos ${nf(h.A, 2)}; flujo ${nf(h.gcf, 3)} × ${nf(d.vida, 0)} años; libera ${nf(h.nda, 2)}) = ${pc(h.cfroi, 2)}<br>tasa real ${pc(h.tasa_real)} · valor creado ${Ms(h.valor_creado, 2)} · app ${pc(h.cfroi_app, 2)}`; } },
      xAxis: ejeX(H.map(h => 'EJ' + (h.ej % 100))), yAxis: [ejeY(x => nf(x, 0) + ' %'), { type: 'value', axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false }, axisLabel: { formatter: x => nf(x, 0), fontSize: 10 } }],
      series: [{ name: 'Valor creado (M USD)', type: 'bar', yAxisIndex: 1, barMaxWidth: 20, data: H.map(h => ({ value: h.valor_creado, itemStyle: { color: h.valor_creado >= 0 ? AZUL3 : '#E3C5C8' } })) },
        { name: 'CFROI', type: 'line', data: H.map(h => h.cfroi * 100), symbol: 'circle', symbolSize: 5, lineStyle: { color: AZUL, width: 2 }, itemStyle: { color: AZUL } },
        { name: 'Tasa real', type: 'line', data: H.map(h => h.tasa_real * 100), symbol: 'none', lineStyle: { color: TINTA, width: 1.5, type: [5, 3] }, itemStyle: { color: TINTA } }] });
    c1.on('click', tr);
    const F = D.fade;
    chart($('#ll-c-fade'), { grid: { left: 50, right: 110, top: 26, bottom: 40 },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => { const f = F[ps[0].dataIndex]; return `<b>año ${f.t}</b><br>HOLT: 6 % + (${pc(v.cfroi)} − 6 %) × 0,9^${f.t} = ${pc(f.holt)}<br>propio: 6 % + (${pc(v.cfroi)} − 6 %) × ${nf(1 - d.fade_propio, 3)}^${f.t} = ${pc(f.propio)}`; } },
      xAxis: { type: 'category', data: F.map(f => f.t), boundaryGap: false, axisLine: { lineStyle: { color: TINTA } } }, yAxis: { ...ejeY(x => nf(x, 0) + ' %'), max: Math.ceil(v.ku_real * 100) + 1, min: 0 },
      series: [{ type: 'line', data: F.map(f => f.holt * 100), symbol: 'none', lineStyle: { color: VERDE, width: 2.5 }, endLabel: { show: true, formatter: 'HOLT (regla)', color: VERDE, fontSize: 10.5 } },
        { type: 'line', data: F.map(f => f.propio * 100), symbol: 'none', lineStyle: { color: AZUL2, width: 1.8 }, endLabel: { show: true, formatter: 'fade de DESAB', color: AZUL2, fontSize: 10.5 },
          markLine: { silent: true, symbol: 'none', data: [{ yAxis: v.ku_real * 100, lineStyle: { color: TINTA, type: [5, 3] }, label: { formatter: `Ku real ${pc(v.ku_real)}`, fontSize: 10 } }, { yAxis: 6, lineStyle: { color: GRIS, type: [2, 3] }, label: { formatter: '6 % HOLT', fontSize: 10 } }] } }] });
    cascada($('#ll-c-pf'), [{ n: 'Activos existentes', v: d.pv_existentes, total: true, op: 'flujo bruto que se apaga en la vida remanente + liberación del capital de trabajo' },
      { n: 'Inversiones futuras', v: d.pv_futuras, op: 'reposición y crecimiento al CFROI pronosticado con fade HOLT, menos lo invertido' },
      { n: 'Valor de las operaciones', v: v.valor_madden, total: true, especial: true, op: `${nf(d.pv_existentes, 2)} + (${nf(d.pv_futuras, 2)}) = ${nf(v.valor_madden, 2)} · % Future = ${nf(v.pct_future * 100, 1)} %` }]);
    $('#ll-c-pf') && charts[charts.length - 1].on('click', () => abrirTraza(ctx, 'Traza del % Future · CFROI', D.traza_pct));
    const vv = (G.valor && G.valor.desab) ? G.valor.desab : null;
    const it = [{ n: 'CFROI (real)', v: v.cfroi * 100, color: AZUL, op: 'TIR real sobre activos brutos (Madden)' }];
    if (vv) it.push({ n: 'ROIC (nominal)', v: vv.valores.roic * 100, color: AZUL2, op: 'NOPAT ÷ capital invertido (Koller)' }, { n: 'Costo efectivo', v: vv.datos.wacc_efectivo * 100, color: GRIS, op: 'préstamos reales y proveedores por plan: la tasa del EVA' });
    it.push({ n: 'Ku real', v: v.ku_real * 100, color: TINTA, op: 'Ku de Pereiro con primas, pasado a real: la tasa de Madden' }, { n: '6 % HOLT', v: 6, color: AZUL3, op: 'promedio de largo plazo hacia el que converge el CFROI' });
    barras($('#ll-c-comp'), it.map(x => ({ ...x, etq: nf(x.v, 2) + ' %' })), { fmt: x => nf(x, 0) });
  }
  // ---------------------------------------------------------------- capacidad de deuda (Donaldson y van Frederikslust)
  function seccionDeuda(G) {
    const S = G && G.deuda; if (!S || !S.desab) return '';
    const D = S.desab, v = D.valores, d = D.datos, repOK = D.reproduccion.every(x => x.ok), eOK = D.escenarios.filter(e => e.ok).length;
    const presta = v.lr_vf < v.critico_vf;
    return `<div class="ll-sec" id="ll-deuda"><div class="ll-kick"><i></i>Grafo de conocimiento · capacidad de deuda (Donaldson y van Frederikslust)</div>
      <h2>Dos libros, dos respuestas: en la recesión más probable de Donaldson DESAB termina con ${M(v.caja_recesion)} de caja; el banco de van Frederikslust, que mira el balance y la PD de Altman, ${presta ? 'le presta' : 'no le presta'}</h2>
      <p class="ll-porque" style="font-style:italic">Quinto dominio: ${S.conteo.formulas} fórmulas de Donaldson (1961) y van Frederikslust (1978), verificadas contra la Compañía «A», el Apéndice B y la cadena de crédito del capítulo 8. Donaldson mide el riesgo de la deuda como quedarse sin caja en una recesión; van Frederikslust lo mide como la probabilidad de fracaso que ve el que presta. Los dos se enganchan con lo que ya estaba: el a priori del banco es la PD del grado de Altman y las tasas son el Kd y el Rf del costo de capital. ${repOK ? `Reproduce la caja de la recesión, el servicio, el techo de deuda y los ${eOK} escenarios de la app.` : '<span class="ll-no">No reproduce todas las cifras de la app.</span>'}</p>
      <div class="ll-cifras">${cifrasEj(S)}
        <div class="ll-cifra"><div class="n">Caja en la recesión</div><div class="v">${M(v.caja_recesion)}</div><div class="d">más probable, renovando · máxima adversa ${M(d.caja_0 + d.ncf_mal - v.servicio_recesion)} · mínimo ${M(d.caja_min)}</div></div>
        <div class="ll-cifra"><div class="n">Techo de deuda</div><div class="v">${M(v.techo_deuda)}</div><div class="d">si los bancos no renuevan · hoy ${M(d.deuda_banc)} de deuda bancaria</div></div>
        <div class="ll-cifra"><div class="n">Banco de van Frederikslust</div><div class="v">${presta ? 'presta' : 'no presta'}</div><div class="d">puntaje ${nf(v.y_vf, 2)} (corte 0,50) · PD ${pc(v.pd1_altman)} → ${pc(v.pd_posterior)}</div></div></div>
      <p class="ll-porque"><b>Regla de elección</b>${S.reglas_eleccion.map(r => esc(r.texto)).join(' ')}</p>
      <div class="ll-dos"><div>${porque('La prueba de Donaldson en un gráfico: la caja con que DESAB entra a la recesión, lo que el negocio deja (o se lleva) en ese año y el servicio de la deuda. La línea es la caja mínima. Hacé clic para ver la traza.')}
        ${graf('ll-d-casc', 'Caja en la recesión más probable', 'M USD · 12 meses desde el 30/6/2026 · los bancos renuevan', 'valor_solvencia.json (donaldson) · Donaldson, DOC 38 págs. 182 y 217', 320)}</div>
        <div>${porque('Los doce escenarios de la app recalculados por el grafo: tres de ventas y margen, dos de capital de trabajo y dos de financiamiento. Ninguno termina sobre la caja mínima: el capital de trabajo de la recesión se come la caja.')}
        ${graf('ll-d-esc', 'Caja al final de la recesión en los doce escenarios', 'M USD · azul: los bancos renuevan · gris: no renuevan', 'grafo_conocimiento con valor_solvencia.json (donaldson.escenarios)', 320)}</div></div>
      <div class="ll-dos"><div>${porque('El banco parte de una probabilidad de fracaso (el a priori) y la corrige con lo que dice el modelo discriminante. El puntaje de DESAB queda sobre el corte, así que la probabilidad baja. Con un a priori de Merton (18,5 %), aunque baja, el banco igual tiene que comparar contra su razón de pérdidas.')}
        ${graf('ll-d-bayes', 'Probabilidad de fracaso antes y después del modelo', 'tanto por ciento · a priori según el grado de Altman o Merton', 'van Frederikslust, DOC 39 págs. 84–92 · a priori: grafo de solvencia', 320)}</div>
        <div>${porque('La regla de préstamo: conviene prestar si la razón de verosimilitud es menor que el valor crítico, que depende del a priori y de la razón de pérdidas (lo que se pierde por no prestarle a una sana contra lo que se pierde si quiebra). Con el Kd y el Rf de DESAB esa razón es de 2,5 %.')}
        ${graf('ll-d-regla', 'Regla de préstamo: razón de verosimilitud contra valor crítico', 'veces · según el a priori', 'van Frederikslust, DOC 39 pág. 92 (Tabla 7.7) con el Kd y el Rf de DESAB', 320)}</div></div>
      ${pieDominio(S, 'deuda.json y grafo_deuda.json', ['¿Cuánta caja le queda a DESAB en la recesión de Donaldson?', '¿Y en la recesión máxima adversa?', '¿Cuál es el techo de deuda?', '¿Hay que prestarle según van Frederikslust?'])}</div>`;
  }
  function pintarDeuda(G, ctx) {
    const S = G && G.deuda; if (!S || !S.desab || !$('#ll-d-casc')) return;
    const D = S.desab, v = D.valores, d = D.datos, c = D.componentes_mpa;
    cascada($('#ll-d-casc'), [{ n: 'Caja al 30/6/2026', v: d.caja_0, total: true, op: 'caja disponible al inicio de la recesión' },
      { n: 'NOPAT de la recesión', v: c.nopat, op: `ventas ${nf(c.ventas, 1)} M × margen ${pc(c.margen)} (percentil 10)` },
      { n: 'Capital de trabajo', v: -c.d_capital_trabajo, op: 'los días netos suben al percentil 90: la recesión inmoviliza caja' },
      { n: 'Reposición mínima', v: -c.capex, op: 'amortización EJ26 como reposición mínima' },
      { n: 'Servicio de la deuda', v: -v.servicio_recesion, op: `deuda ${nf(d.deuda_banc, 2)} × interés ${pc(d.i_banco_d)} (los bancos renuevan)` },
      { n: 'Caja al final', v: v.caja_recesion, total: true, especial: v.caja_recesion >= d.caja_min, op: `${nf(d.caja_0, 2)} + (${nf(v.ncf_recesion, 2)}) − ${nf(v.servicio_recesion, 3)} = ${nf(v.caja_recesion, 2)}` }]);
    const cc = charts[charts.length - 1]; cc.setOption({ series: [{}, { markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, type: [5, 3] }, label: { formatter: `caja mínima ${nf(d.caja_min, 2)}`, fontSize: 10 }, data: [{ yAxis: d.caja_min }] } }] });
    cc.on('click', () => abrirTraza(ctx, 'Traza de la caja en la recesión · Donaldson', D.traza_caja));
    const E = D.escenarios, NV = { base: 'base', mpa: 'más probable', mal: 'máxima' };
    barras($('#ll-d-esc'), E.map(e => ({ n: `${NV[e.ventas_margen]} · CT ${NV[e.capital_trabajo]}`, v: e.cb_r, color: e.financiamiento === 'renueva' ? AZUL2 : GRIS, etq: nf(e.cb_r, 1),
      op: `ventas y margen: ${NV[e.ventas_margen]} · capital de trabajo: ${NV[e.capital_trabajo]} · ${e.financiamiento === 'renueva' ? 'los bancos renuevan' : 'no renuevan'}<br>caja ${nf(d.caja_0, 2)} + flujo ${nf(e.ncf, 2)} − servicio ${nf(e.servicio, 3)} = ${nf(e.cb_r, 2)} (app ${nf(e.cb_r_app, 2)})${e.techo != null ? `<br>techo de deuda ${nf(e.techo, 2)}` : ''}` })), { fmt: x => nf(x, 0) });
    charts[charts.length - 1].setOption({ grid: { bottom: 92 }, xAxis: { axisLabel: { rotate: 40, width: 120, fontSize: 9.5 } }, series: [{ markLine: { silent: true, symbol: 'none', data: [{ yAxis: 0, lineStyle: { color: TINTA } }, { yAxis: d.caja_min, lineStyle: { color: TINTA, type: [5, 3] }, label: { formatter: 'caja mínima', fontSize: 10 } }] } }] });
    const SA = D.sensibilidad_a_priori, GN = ['BBB', 'BB (DESAB)', 'B', 'CCC', 'Merton'];
    chart($('#ll-d-bayes'), { grid: { left: 50, right: 20, top: 34, bottom: 40 }, legend: { top: 0, textStyle: { fontSize: 10.5 }, itemWidth: 12, itemHeight: 8 },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => { const x = SA[ps[0].dataIndex]; return `<b>${GN[ps[0].dataIndex]}</b><br>P(quiebra | z1) = ${nf(x.a_priori, 4)} × 0,111 ÷ (${nf(x.a_priori, 4)} × 0,111 + ${nf(1 - x.a_priori, 4)} × 0,944) = ${pc(x.posterior, 2)}`; } },
      xAxis: ejeX(GN), yAxis: ejeY(x => nf(x, 0) + ' %'),
      series: [{ name: 'A priori', type: 'bar', barMaxWidth: 26, data: SA.map(x => x.a_priori * 100), itemStyle: { color: AZUL3 }, label: { show: true, position: 'top', formatter: q => nf(q.value, 1), fontSize: 9.5 } },
        { name: 'A posteriori', type: 'bar', barMaxWidth: 26, data: SA.map((x, i) => ({ value: x.posterior * 100, itemStyle: { color: i === 1 ? VERDE : AZUL } })), label: { show: true, position: 'top', formatter: q => nf(q.value, 2), fontSize: 9.5 } }] });
    const cr = chart($('#ll-d-regla'), { grid: { left: 50, right: 20, top: 34, bottom: 40 }, legend: { top: 0, textStyle: { fontSize: 10.5 }, itemWidth: 12, itemHeight: 8 },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => { const x = SA[ps[0].dataIndex]; return `<b>${GN[ps[0].dataIndex]}</b><br>valor crítico = (1 − ${nf(x.a_priori, 4)})/${nf(x.a_priori, 4)} × ${nf(v.razon_perdidas, 4)} = ${nf(x.critico, 2)}<br>razón de verosimilitud ${nf(x.lr, 3)} → ${x.presta ? 'conviene prestar' : 'conviene no prestar'}`; } },
      xAxis: ejeX(GN), yAxis: { type: 'log', axisLabel: { formatter: x => nf(x, x < 1 ? 2 : 0), fontSize: 10 }, splitLine: { lineStyle: { color: GRILLA } } },
      series: [{ name: 'Valor crítico', type: 'bar', barMaxWidth: 30, data: SA.map(x => ({ value: x.critico, itemStyle: { color: x.presta ? AZUL2 : NEG } })), label: { show: true, position: 'top', formatter: q => nf(q.value, 2), fontSize: 9.5 } },
        { name: 'Razón de verosimilitud', type: 'line', data: SA.map(x => x.lr), symbol: 'none', lineStyle: { color: TINTA, width: 2, type: [5, 3] } }] });
    cr.on('click', () => abrirTraza(ctx, 'Traza de la regla de préstamo · van Frederikslust', D.traza_post));
  }
  // ---------------------------------------------------------------- calidad contable (Beneish)
  const IDX = ['dsri', 'gmi', 'aqi', 'sgi', 'depi', 'sgai', 'lvgi', 'tata'];
  const IDX_N = { dsri: 'DSRI · días de cobro', gmi: 'GMI · margen bruto', aqi: 'AQI · activos blandos', sgi: 'SGI · ventas', depi: 'DEPI · depreciación', sgai: 'SGAI · gastos', lvgi: 'LVGI · apalancamiento', tata: 'TATA · devengamientos' };
  function seccionManipulacion(G) {
    const S = G && G.manipulacion; if (!S || !S.desab) return '';
    const D = S.desab, v = D.valores;
    return `<div class="ll-sec" id="ll-beneish"><div class="ll-kick"><i></i>Grafo de conocimiento · calidad contable (Beneish)</div>
      <h2>El M-Score de DESAB es ${nf(v.m_score, 2)}, lejos del corte de −1,78: la probabilidad de que los números estén inflados es ${pc(v.prob_manipulacion, 2)}</h2>
      <p class="ll-porque" style="font-style:italic">Sexto dominio: las ocho variables y el probit de Beneish (1999). El artículo no calcula ninguna empresa, así que se verifican la probabilidad y el a priori, y el M-Score de DESAB es una cifra nueva: la app no lo tenía. Cada índice sale de una fuente de la app (EJ26 contra EJ25); el AQI vale 1 por la regla del propio Beneish, porque todo el activo de DESAB es corriente o bienes de uso, y los devengamientos se aproximan con la variación del capital.</p>
      <div class="ll-cifras">${cifrasEj(S)}
        <div class="ll-cifra"><div class="n">M-Score · EJ26</div><div class="v">${nf(v.m_score, 2)}</div><div class="d">corte −1,78 · probabilidad ${pc(v.prob_manipulacion, 2)}</div></div>
        <div class="ll-cifra"><div class="n">Créditos contra ventas</div><div class="v">${nf(v.dsri, 2)}</div><div class="d">DSRI: los días de cobro bajaron mientras las ventas subieron ${pc(v.sgi - 1, 0)}</div></div>
        <div class="ll-cifra"><div class="n">Devengamientos</div><div class="v">${pc(v.tata, 1)}</div><div class="d">TATA: el capital bajó en EJ26, el flujo superó al resultado</div></div></div>
      <div class="ll-dos"><div>${porque('El M-Score es una suma: la constante de Beneish más cada índice por su coeficiente. Las barras muestran cuánto empuja cada uno; la línea es el corte de −1,78. Hacé clic para ver la traza.')}
        ${graf('ll-b-casc', 'De qué está hecho el M-Score de DESAB', 'aporte de cada índice al puntaje · EJ26 contra EJ25 · línea: corte de −1,78', 'Beneish, DOC 2 pág. 7 (Tabla 3) · datos de la app', 320)}</div>
        <div>${porque('Cada índice de DESAB al lado de la media de las empresas que manipularon y de las que no (Tabla 2 de Beneish). DESAB queda en casi todos debajo de las dos: cobra más rápido, el margen bruto mejoró y la depreciación no se estiró.')}
        ${graf('ll-b-idx', 'Los ocho índices de DESAB contra los dos grupos de Beneish', 'veces (el TATA en proporción del activo)', 'Beneish, DOC 2 pág. 5 (Tabla 2)', 320)}</div></div>
      ${pieDominio(S, 'manipulacion.json y grafo_manipulacion.json', ['¿Cuál es el M-Score de Beneish de DESAB?', '¿Qué probabilidad de manipulación da Beneish?'])}</div>`;
  }
  function pintarManipulacion(G, ctx) {
    const S = G && G.manipulacion; if (!S || !S.desab || !$('#ll-b-casc')) return;
    const D = S.desab, v = D.valores;
    const P = [{ n: 'Constante', v: D.constante, total: true, op: 'constante del probit sin ponderar' }].concat(IDX.map(k => ({ n: k.toUpperCase(), v: D.aportes[k], op: `${IDX_N[k]}: ${nf(D.coef[k], 3)} × ${nf(v[k], 4)} = ${nf(D.aportes[k], 3)}` })))
      .concat([{ n: 'M-Score', v: v.m_score, total: true, especial: v.m_score < -1.78, op: `M = ${nf(v.m_score, 3)} · Φ(M) = ${pc(v.prob_manipulacion, 3)}` }]);
    let acc = 0; const base = [], val = [], col = [];
    P.forEach(p => { if (p.total) { base.push(Math.min(0, p.v)); val.push(Math.abs(p.v)); col.push(p.especial ? VERDE : AZUL); acc = p.v; } else { const a = acc, b = acc + p.v; base.push(Math.min(a, b)); val.push(Math.abs(p.v)); col.push(p.v >= 0 ? NEG : AZUL2); acc = b; } });
    const c = chart($('#ll-b-casc'), { grid: { left: 50, right: 20, top: 26, bottom: 50 }, tooltip: { ...tip, trigger: 'item', formatter: q => `<b>${esc(P[q.dataIndex].n)}</b><br>${esc(P[q.dataIndex].op)}` },
      xAxis: ejeX(P.map(p => p.n)), yAxis: ejeY(x => nf(x, 0)),
      series: [{ type: 'bar', stack: 'm', silent: true, itemStyle: { color: 'transparent' }, data: base, tooltip: { show: false } },
        { type: 'bar', stack: 'm', barMaxWidth: 34, data: val.map((x, i) => ({ value: x, itemStyle: { color: col[i] } })), label: { show: true, position: 'top', formatter: q => (P[q.dataIndex].total ? '' : P[q.dataIndex].v >= 0 ? '+' : '−') + nf(Math.abs(P[q.dataIndex].v), 2), fontSize: 9.5, color: TINTA },
          markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, type: [5, 3] }, label: { formatter: 'corte −1,78', fontSize: 10 }, data: [{ yAxis: -1.78 }] } }] });
    c.on('click', () => abrirTraza(ctx, 'Traza del M-Score · Beneish', D.traza));
    const Mm = D.medias_tabla2;
    chart($('#ll-b-idx'), { grid: { left: 50, right: 20, top: 34, bottom: 60 }, legend: { top: 0, textStyle: { fontSize: 10.5 }, itemWidth: 12, itemHeight: 8 },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => `<b>${IDX_N[IDX[ps[0].dataIndex]]}</b><br>` + ps.map(p => `${esc(p.seriesName)}: ${nf(p.value, 3)}`).join('<br>') },
      xAxis: ejeX(IDX.map(k => k.toUpperCase())), yAxis: ejeY(x => nf(x, 1)),
      series: [{ name: 'DESAB', type: 'bar', barMaxWidth: 16, data: IDX.map(k => v[k]), itemStyle: { color: VERDE } },
        { name: 'manipuladores (media)', type: 'bar', barMaxWidth: 16, data: IDX.map(k => Mm.manipuladores[k]), itemStyle: { color: NEG } },
        { name: 'no manipuladores (media)', type: 'bar', barMaxWidth: 16, data: IDX.map(k => Mm.no_manipuladores[k]), itemStyle: { color: AZUL3 } }] });
  }

  // ---------------------------------------------------------------- finanzas operativas (Asquith y Weiss)
  function seccionFinanzas(G) {
    const S = G && G.finanzas; if (!S || !S.desab) return '';
    const D = S.desab, v = D.valores, d = D.datos, repOK = D.reproduccion.every(x => x.ok);
    return `<div class="ll-sec" id="ll-aw"><div class="ll-kick"><i></i>Grafo de conocimiento · finanzas operativas (Asquith y Weiss)</div>
      <h2>Ciclo de caja de ${nf(v.ciclo_caja, 1)} días, el EBIT cubre los intereses ${nf(v.cobertura_aw, 2)} veces y el colateral cubre ${nf(v.cob_colateral_banco, 1)} veces la deuda bancaria pero sólo ${pc(v.cob_colateral_total, 0)} del pasivo total</h2>
      <p class="ll-porque" style="font-style:italic">Séptimo dominio: ${S.conteo.formulas} fórmulas de los casos PIPES, AT&T y Sungreen de Asquith y Weiss, todas verificadas contra el libro. Se enganchan con lo anterior: el EBIT es el del grafo de solvencia, la rentabilidad del patrimonio la del grafo de deuda y la caja la del período cero de Donaldson. ${repOK ? 'Reproduce el ciclo de caja de la app a junio de 2026.' : '<span class="ll-no">No reproduce el ciclo de caja de la app.</span>'}</p>
      <div class="ll-cifras">${cifrasEj(S)}
        <div class="ll-cifra"><div class="n">Ciclo de caja · jun-26</div><div class="v">${nf(v.ciclo_caja, 1)} días</div><div class="d">inventario ${nf(d.dinv_aw, 0)} + cobro ${nf(d.dcob_aw, 0)} − proveedores ${nf(d.dpag_aw, 0)}</div></div>
        <div class="ll-cifra"><div class="n">Crecimiento sostenible</div><div class="v">${pc(v.g_sost_aw, 1)}</div><div class="d">ROE × (1 − payout) contra ventas ${pc(d.g_ventas_aw, 1)} · sin dividendos</div></div>
        <div class="ll-cifra"><div class="n">Cobertura de intereses</div><div class="v">${nf(v.cobertura_aw, 2)}</div><div class="d">EBIT ${M(v.ebit)} ÷ intereses ${M(d.intereses_aw)}</div></div></div>
      <div class="ll-dos"><div>${porque('El ciclo de caja mes a mes desde 2016: los días de inventario y de cobro que hay que financiar menos los días que financian los proveedores. La línea gruesa es el ciclo; cuando baja, el capital de trabajo lo pagan otros.')}
        ${graf('ll-a-ciclo', 'Ciclo de caja de DESAB, mes a mes', 'días · 12 meses móviles', 'serie.json (días de cobro, inventario y proveedores) · Asquith y Weiss, DOC 8 pág. 41', 320)}</div>
        <div>${porque('Cuánto le daría un banco si liquidara los activos a los porcentajes del caso PIPES: toda la caja, 80 % de los créditos, 60 % del inventario y 85 % de los bienes de uso. Alcanza de sobra para los bancos, no para todo el pasivo, que en DESAB es casi todo de proveedores. Hacé clic para ver la traza.')}
        ${graf('ll-a-col', 'Colateral de liquidación contra la deuda', 'M USD · balance a jun-26', 'Asquith y Weiss, DOC 8 págs. 62–63 · datos: donaldson.periodo_cero y altman.anual', 320)}</div></div>
      ${pieDominio(S, 'finanzas.json y grafo_finanzas.json', ['¿Cuál es el ciclo de caja?', '¿Cuánto cubre el colateral a la deuda bancaria?', '¿Y al pasivo total el colateral?', '¿Cuál es la cobertura de intereses?'])}</div>`;
  }
  function pintarFinanzas(G, ctx) {
    const S = G && G.finanzas; if (!S || !S.desab || !$('#ll-a-ciclo')) return;
    const D = S.desab, v = D.valores, d = D.datos, H = D.historia_ciclo;
    chart($('#ll-a-ciclo'), { grid: { left: 50, right: 100, top: 26, bottom: 40 },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => { const h = H[ps[0].dataIndex]; return `<b>${esc(h.ym)}</b><br>${nf(h.inv, 1)} + ${nf(h.cobro, 1)} − ${nf(h.prov, 1)} = <b>${nf(h.cce, 1)} días</b>`; } },
      xAxis: { type: 'category', data: H.map(h => h.ym), axisLine: { lineStyle: { color: TINTA } }, axisLabel: { fontSize: 10, interval: 11 } }, yAxis: ejeY(x => nf(x, 0)),
      series: [{ type: 'line', data: H.map(h => h.cobro), symbol: 'none', lineStyle: { color: AZUL2, width: 1.3 }, endLabel: { show: true, formatter: 'cobro', fontSize: 10, color: AZUL2 } },
        { type: 'line', data: H.map(h => h.inv), symbol: 'none', lineStyle: { color: AZUL3, width: 1.3 }, endLabel: { show: true, formatter: 'inventario', fontSize: 10, color: AZUL3 } },
        { type: 'line', data: H.map(h => h.prov), symbol: 'none', lineStyle: { color: GRIS, width: 1.3 }, endLabel: { show: true, formatter: 'proveedores', fontSize: 10, color: GRIS } },
        { type: 'line', data: H.map(h => h.cce), symbol: 'none', lineStyle: { color: TINTA, width: 2.5 }, endLabel: { show: true, formatter: 'ciclo', fontSize: 10.5, color: TINTA }, markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } }] });
    const cc = barras($('#ll-a-col'), [
      { n: 'Caja', v: d.caja_0, color: AZUL3, etq: M(d.caja_0, 1), op: '100 % de la caja' },
      { n: '80 % créditos', v: 0.8 * v.creditos_aw, color: AZUL3, etq: M(0.8 * v.creditos_aw, 1), op: `créditos = ventas 12 m × días de cobro / 365 = ${nf(v.creditos_aw, 2)}` },
      { n: '60 % inventario', v: 0.6 * v.inventario_aw, color: AZUL3, etq: M(0.6 * v.inventario_aw, 1), op: `inventario = costo 12 m × días / 365 = ${nf(v.inventario_aw, 2)}` },
      { n: '85 % bienes de uso', v: 0.85 * d.bu_aw, color: AZUL3, etq: M(0.85 * d.bu_aw, 1), op: `bienes de uso ${nf(d.bu_aw, 2)}` },
      { n: 'Colateral', v: v.colateral_aw, color: VERDE, etq: M(v.colateral_aw, 1), op: `suma = ${nf(v.colateral_aw, 2)}` },
      { n: 'Deuda bancaria', v: d.deuda_banc, color: AZUL, etq: M(d.deuda_banc, 1), op: `colateral / deuda bancaria = ${nf(v.cob_colateral_banco, 2)} veces` },
      { n: 'Pasivo total', v: d.pasivo_aw, color: NEG, etq: M(d.pasivo_aw, 1), op: `colateral / pasivo = ${pc(v.cob_colateral_total, 1)}` }], { fmt: x => nf(x, 0) });
    charts[charts.length - 1].on('click', () => abrirTraza(ctx, 'Traza del colateral · Asquith y Weiss', D.traza));
  }
  function pintarSolvencia(G, ctx) {
    const S = G && G.solvencia; if (!S || !S.desab || !$('#ll-s-z')) return;
    const D = S.desab, v = D.valores;
    const abrir = (titulo, pasos, expr) => ctx.D.abrir(titulo, async el => {
      el.innerHTML = `<div class="ll" style="max-width:none"><div class="ll-kick"><i></i>Del dato a la cifra · cada paso con su fórmula y su fuente</div>
        ${expr ? `<p style="font:italic 15px/1.5 var(--serif)">Expresión compuesta: <span style="font-family:var(--mono,monospace);font-style:normal;font-size:12.5px">${esc(expr)}</span></p>` : ''}${trazaG(pasos)}</div>`; });
    // Z″ en cascada
    const T = [['Constante', 3.25, 'constante del Z″ (Altman, Hartzell y Peck 1995) · fórmula única altman.py v1.0, 30/11/2026'], ['6,56 × X1', 6.56 * v.x1, `X1 = (activo corriente 1.1 − pasivo)/activo = ${nf(v.x1, 4)} (todo el pasivo es corriente; bienes de uso, inversiones y créditos no corrientes fuera)`],
      ['3,26 × X2', 3.26 * v.x2, `X2 = PN/activo = ${nf(v.x2, 4)} (el BI no separa ganancias retenidas)`], ['6,72 × X3', 6.72 * v.x3, `X3 = EBIT/activo = ${nf(v.x3, 4)}`], ['1,05 × X4', 1.05 * v.x4, `X4 = PN/pasivo = ${nf(v.x4, 4)}`]];
    let acc = 0; const base = [], val = [], col = [], et = [], op = [];
    T.forEach(([n, x, o]) => { base.push(acc); val.push(x); col.push(AZUL2); et.push('+' + nf(x, 2)); op.push(o); acc += x; });
    base.push(0); val.push(v.z2); col.push(VERDE); et.push(nf(v.z2, 2) + ' ' + v.bre); op.push(`Z″ = ${nf(v.z2, 4)} → ${v.bre} (primer grado cuya mediana de 2013 no supera el Z″)`);
    base.push(0); val.push(v.z2_rep); col.push(AZUL3); et.push(nf(v.z2_rep, 2) + ' ' + v.bre_rep); op.push(`con el EBIT repetible: X3 = ${nf(v.x3_rep, 4)} → Z″ ${nf(v.z2_rep, 4)} → ${v.bre_rep}`);
    const cats = T.map(t => t[0]).concat(['Z″', 'Z″ repetible']);
    const cz = chart($('#ll-s-z'), { tooltip: { ...tip, trigger: 'item', formatter: q => `<b>${esc(cats[q.dataIndex])}</b><br>${esc(op[q.dataIndex])}` }, xAxis: ejeX(cats), yAxis: ejeY(x => nf(x, 0)),
      series: [{ type: 'bar', stack: 'z', silent: true, itemStyle: { color: 'transparent' }, data: base, tooltip: { show: false } },
        { type: 'bar', stack: 'z', barMaxWidth: 44, data: val.map((x, i) => ({ value: x, itemStyle: { color: col[i] } })), label: { show: true, position: 'top', formatter: q => et[q.dataIndex], fontSize: 10, color: TINTA } }] });
    cz.on('click', () => abrir('Traza de la PD de Altman · grafo de conocimiento', D.traza_pd_altman, 'z2 = ' + D.simbolica.z2));
    // Kd por vía
    barras($('#ll-s-kd'), D.kd_vias.map((k, i) => ({ n: k.via.split(' (')[0], v: k.kd * 100, color: i === 0 ? VERDE : AZUL2, etq: pc(k.kd), op: `<b>${esc(k.via)}</b><br>${esc(k.detalle)}` })),
      { fmt: x => nf(x, 0), onClick: i => i === 3 ? abrir('Traza del Kd de Merton · grafo de conocimiento', D.traza_kd_merton) : null });
    charts[charts.length - 1].setOption({ grid: { top: 34, bottom: 60 }, xAxis: { axisLabel: { width: 110, fontSize: 10 } } });
    // PD
    const it = D.sensibilidad_sigma.map(s => ({ n: `Merton σ ${nf(s.sigma * 100, 1)} %`, v: s.pd * 100, color: Math.abs(s.sigma - 0.245) < 1e-9 ? AZUL : AZUL2, etq: pc(s.pd, 1),
      op: `DD = [ln(V/D) + (r − σ²/2)T]/(σ√T) = ${nf(s.dd, 4)} · PD = N(−DD) = ${pc(s.pd, 2)}<br>app: ${pc(s.pd_app, 2)} · spread ${pc(s.spread)} · Kd ${pc(s.kd_merton)}` }))
      .concat([{ n: `Altman ${v.bre} · 1 año`, v: v.pd1_altman * 100, color: GRIS, etq: pc(v.pd1_altman, 1), op: `mortalidad acumulada del grado ${esc(D.extra.pd1_altman ? D.extra.pd1_altman.grado : '')} a un año (1971–2017)` },
        { n: `Altman ${v.bre} · 5 años`, v: v.pd5_altman * 100, color: GRIS, etq: pc(v.pd5_altman, 1), op: 'mortalidad acumulada del grado a cinco años' },
        { n: `Altman repetible ${v.bre_rep} · 5 años`, v: v.pd5_altman_rep * 100, color: AZUL3, etq: pc(v.pd5_altman_rep, 1), op: 'con el EBIT repetible el grado baja y la mortalidad a cinco años sube' }]);
    barras($('#ll-s-pd'), it, { fmt: x => nf(x, 0), onClick: i => i < 3 ? abrir('Traza de la PD de Merton · grafo de conocimiento', D.traza_pd_merton, 'pd = ' + D.simbolica.pd_merton) : abrir('Traza de la PD de Altman · grafo de conocimiento', D.traza_pd_altman, 'z2 = ' + D.simbolica.z2) });
    charts[charts.length - 1].setOption({ grid: { top: 34, bottom: 64 }, xAxis: { axisLabel: { width: 90, fontSize: 10 } } });
    $$('[data-gq]').forEach(a => a.onclick = ev => { ev.preventDefault(); const inp = $('#ll-gq'); if (!inp) return; inp.value = a.dataset.gq; inp.scrollIntoView({ block: 'center' }); $('#ll-gir').click(); });
  }
  function pintarGrafo(G, ctx) {
    if (!G || !G.desab || !$('#ll-g-var')) return;
    const D = G.desab, vr = D.variantes.filter(f => f.ku != null), P = D.puente;
    const abrirTraza = () => ctx.D.abrir('Traza del Ku · grafo de conocimiento', async el => {
      el.innerHTML = `<div class="ll" style="max-width:none"><div class="ll-kick"><i></i>Del dato a la tasa · cada paso con su fórmula y su fuente</div>
        <p style="font:italic 15px/1.5 var(--serif)">Expresión compuesta: <span style="font-family:var(--mono,monospace);font-style:normal;font-size:12.5px">ku = ${esc(D.simbolica.ku)}</span></p>${trazaG(D.traza_ku)}
        <div class="ll-kick" style="margin-top:14px"><i></i>Sensibilidad · derivada simbólica en los valores de DESAB</div>
        <table class="ll-tab"><thead><tr><th>Dato</th><th>∂Ku/∂dato (Pereiro)</th><th>∂Ku/∂dato (Damodaran)</th></tr></thead><tbody>
        ${Object.keys({ ...D.sensibilidad.ku, ...D.sensibilidad.ku_damodaran_base }).sort().map(k => `<tr><td>${esc(k)}</td><td class="n">${nf(D.sensibilidad.ku[k] || 0, 4)}</td><td class="n">${nf(D.sensibilidad.ku_damodaran_base[k] || 0, 4)}</td></tr>`).join('')}</tbody></table></div>`;
    });
    barras($('#ll-g-var'), vr.map(f => ({ n: corto(f.variante), v: f.ku * 100, color: /^JPR/.test(f.variante) ? VERDE : /Pereiro/.test(f.variante) ? AZUL3 : AZUL2, etq: pc(f.ku),
      op: `${esc(f.variante)}<br>Ku ${pc(f.ku)} · Ke ${pc(f.ke)}${f.wacc != null ? ' · WACC ' + pc(f.wacc) : ''}<br>contra la regla JPR: ${pp(f.dku_pp)}<div style="color:#555">${esc(f.nota)}</div>` })),
      { fmt: v => nf(v, 1), onClick: abrirTraza });
    charts[charts.length - 1].setOption({ grid: { top: 34, bottom: 52 }, yAxis: { max: Math.ceil(Math.max(...vr.map(f => f.ku * 100)) * 1.15) }, xAxis: { axisLabel: { width: 120, overflow: 'none', fontSize: 10 } } });
    const prim = (vr[0].ku - vr[1].ku) * 100, comp = [
      ['Rf', P.rf * 100, P.rf * 100, AZUL3, 'Treasury a 10 años, igual en las dos'], ['βu × ERP', P.beta_u_por_erp * 100, P.beta_u_por_erp * 100, AZUL2, 'beta desapalancada × prima de mercado de EE.UU.'],
      ['Riesgo país', P.pereiro_riesgo_pais_neto * 100, P.damodaran_riesgo_pais * 100, AZUL, 'Pereiro: EMBI + βu·ERP·(βpaís·(1 − R²) − 1) · Damodaran: λ × spread × σ acciones / σ bono'],
      ['Primas JPR', prim, prim, VERDE, 'tamaño 3 pp + iliquidez 2 pp en la tasa']];
    const c = chart($('#ll-g-puente'), { grid: { left: 120, right: 70, top: 30, bottom: 30 }, legend: { top: 0, textStyle: { fontSize: 10.5 }, itemWidth: 12, itemHeight: 8 },
      tooltip: { ...tip, trigger: 'item', formatter: p => `<b>${esc(p.seriesName)} · ${esc(p.name)}</b><br>${nf(p.value, 2)} pp<div style="color:#555;margin-top:4px">${esc(comp[p.seriesIndex][4])}</div>` },
      xAxis: { type: 'value', axisLabel: { formatter: v => nf(v, 0), fontSize: 10.5 }, splitLine: { lineStyle: { color: GRILLA } } },
      yAxis: { type: 'category', data: ['Pereiro (JPR)', 'Damodaran λ = 1'], inverse: true, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false } },
      series: comp.map(([n, a, b, col], i) => ({ name: n, type: 'bar', stack: 'k', barMaxWidth: 34, itemStyle: { color: col }, data: [a, b],
        label: { show: true, formatter: p => nf(p.value, 2), fontSize: 10, color: i === 0 ? TINTA : '#fff' },
        ...(i === comp.length - 1 ? { label: { show: true, position: 'inside', formatter: p => nf(p.value, 2), fontSize: 10, color: '#fff' } } : {}) })) });
    c.on('click', abrirTraza);
    const irG = async () => { const q = $('#ll-gq').value.trim(); if (!q) return; const box = $('#ll-gvivo'); box.innerHTML = '<div class="cargando" style="padding:20px 0">Traduciendo, recalculando el grafo y verificando…</div>';
      try { const r = await fetch('/api/pentagono/grafo/preguntar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pregunta: q }) }).then(x => x.json());
        if (!r.ok && !r.formulacion) throw new Error(r.error || 'error'); box.innerHTML = pasosGrafo(r); pintarPasos(box, r);
      } catch (e) { box.innerHTML = `<p class="ll-no">${esc(e.message)}</p>`; } };
    $('#ll-gir').onclick = irG; $('#ll-gq').addEventListener('keydown', e => { if (e.key === 'Enter') irG(); });
    { const mq = location.hash.match(/[?&]q=([^&]+)/);   // #/logic-lm?q=... (la presentación abre la pantalla con la pregunta lista)
      if (mq) { $('#ll-gq').value = decodeURIComponent(mq[1].replace(/\+/g, ' ')); setTimeout(() => { $('#ll-gq').scrollIntoView({ block: 'center' }); irG(); }, 300); } }
  }

  // ---------------------------------------------------------------- vista
  async function vista(app, ctx) {
    estilos(); charts.splice(0).forEach(c => { try { c.dispose(); } catch (e) { /* */ } });
    app.innerHTML = '<div class="cargando">Leyendo las reglas y las consultas resueltas…</div>';
    const d = await ctx.cache('logic', () => ctx.api('/api/pentagono/logic'));
    const G = await ctx.cache('grafo-cc', () => ctx.api('/api/pentagono/grafo')).catch(() => null);
    const RG = d.reglas, EJ = d.ejemplos, R = RG.reglas, PAR = RG.parametros;
    const porDec = k => EJ.ejemplos.map((e, i) => ({ e, i })).filter(x => x.e.decision_principal === k);
    const base = EJ.ejemplos.find(e => e.resultado);
    const reglasBase = {}; (base ? base.resultado.reglas : []).forEach(r => reglasBase[r.id] = r);
    const nClar = Object.values(PAR).filter(p => p.tipo === 'clarion').length, nApp = Object.values(PAR).filter(p => p.tipo === 'app').length, nSup = Object.values(PAR).filter(p => p.tipo === 'supuesto').length;
    const verif = EJ.ejemplos.filter(e => e.interpretacion && e.interpretacion.respuesta).length;
    const llm = EJ.ejemplos.some(e => e.formulacion && e.formulacion.intentos.some(x => x.traductor.startsWith('modelo')));
    app.innerHTML = `<div class="ll">
      <div class="ll-kick"><i></i>4 · Qué prescribimos · Finanzas neurosimbólicas · Motor de reglas</div>
      <h1>El modelo de lenguaje traduce, el motor calcula: ${R.length} reglas responden al Directorio sin una cifra inventada</h1>
      <p class="baj">Como Logic-LM, pero con un motor financiero: ${RG.por_decision.inversion} reglas de inversión, ${RG.por_decision.financiamiento} de financiamiento, ${RG.por_decision.capital_trabajo} de capital de trabajo y ${RG.por_decision.dividendos} de dividendos, cada una con su fórmula, su umbral, su fuente y sus parámetros calibrados con la historia de DESAB. De ${EJ.ejemplos.length} preguntas resueltas de punta a punta, ${verif} terminan en una respuesta verificada.</p>
      <div class="firma">Equipo JPR · ${new Date(EJ.generado).toLocaleDateString('es-AR', { day: 'numeric', month: 'long', year: 'numeric' })} · ${llm ? 'traducción y redacción con modelo de lenguaje' : 'traducción y redacción determinísticas'}</div>
      <div class="ll-cifras">${Object.entries(DEC).map(([k, t]) => { const ids = R.filter(r => r.decision === k).map(r => r.id); const no = ids.filter(id => reglasBase[id] && !reglasBase[id].cumple);
        return `<div class="ll-cifra"><div class="n">${t}</div><div class="v">${ids.length}</div><div class="d">reglas · ${no.length ? 'no cumple hoy: ' + no.join(', ') : 'todas se cumplen hoy'}</div></div>`; }).join('')}</div>
      <div class="ll-pasos">${[['Formulación', 'El modelo de lenguaje traduce la pregunta a una consulta formal: palancas fijadas, reglas activas, qué devolver.'],
        ['Validación y autocorrección', 'Un esquema verifica palancas, reglas y dominio. Si la consulta no se puede ejecutar, el error vuelve al modelo.'],
        ['Razonamiento simbólico', 'Un motor determinístico en Python arma el escenario y evalúa cada regla. Mismo pedido, mismo resultado.'],
        ['Interpretación', 'El modelo de lenguaje redacta la respuesta con las cifras de la traza.'],
        ['Verificador', 'Toda cifra del borrador se busca en la traza; si una no salió del cálculo, el borrador se rechaza.']].map(([t, x], k) => `<div class="ll-paso"><div class="nn">${k + 1}</div><div class="tt">${t}</div><div class="dd">${x}</div></div>`).join('')}</div>
      <div class="ll-sec"><div class="ll-kick"><i></i>Preguntar ahora</div><h2>Cualquier pregunta del Directorio pasa por los mismos cinco pasos</h2>
        <div class="ll-preg"><input id="ll-q" placeholder="Por ejemplo: ¿qué pasa si subimos precios 4 % y no pagamos dividendos?" maxlength="300"><button class="ll-btn" id="ll-ir">Preguntar</button></div>
        <p style="font-size:12.5px;color:var(--gris)">En esta computadora, sin ingreso, traduce y redacta el modelo de lenguaje del abono (tarda alrededor de un minuto); en otro caso, el traductor y el redactor determinísticos. El motor y el verificador son siempre los mismos.</p>
        <div id="ll-vivo"></div></div>
      ${Object.entries(DEC).map(([k, t]) => { const reg = R.filter(r => r.decision === k); const no = reg.filter(r => reglasBase[r.id] && !reglasBase[r.id].cumple);
        return `<div class="ll-sec" id="ll-${k}"><div class="ll-kick"><i></i>${t}</div>
        <h2>${t}: ${no.length ? `${no.length} de ${reg.length} reglas no se cumplen hoy (${no.map(r => r.nombre.toLowerCase()).join('; ')})` : `las ${reg.length} reglas se cumplen hoy`}</h2>
        ${porque(`Cada barra es una regla evaluada con los datos de DESAB, sin cambiar nada: hacia arriba, la holgura que le sobra; hacia abajo, lo que le falta, en proporción a su umbral. Pasá el cursor para ver la fórmula, los valores y la cuenta; hacé clic para abrir la regla y su fuente en la biblioteca.`)}
        ${graf('ll-r-' + k, `Holgura de cada regla de ${t.toLowerCase()} en la situación de hoy`, 'holgura ÷ máx(|umbral|, |valor|) · azul cumple, rojo oscuro no cumple · EJ26 y 12 meses a oct-26', 'pentagono/datos/reglas_finanzas.json (motor de reglas sobre serie, valor y solvencia, plan de valor y Clarion)', 250)}
        ${porDec(k).map(x => bloqueEjemplo(x.e, x.i, ctx)).join('')}</div>`; }).join('')}
      <div class="ll-sec"><div class="ll-kick"><i></i>Las doce consultas juntas</div><h2>Ninguna pregunta del Directorio mejora el EVA sin costar caja o romper una regla</h2>
        ${porque('Cada punto es una consulta: hacia la derecha libera caja, hacia arriba crea valor. El tamaño es la cantidad de reglas que rompe. Verde, las que no rompen ninguna regla de su decisión principal.')}
        ${graf('ll-disp', 'Cambio del EVA contra cambio de la caja libre de cada consulta', 'M USD por año (EVA) y M USD (caja), contra la situación de EJ26', 'motor de reglas, doce consultas de ejemplo', 340)}</div>
      <div class="ll-sec"><div class="ll-kick"><i></i>Lo que se aprende no se calcula</div><h2>La cinta del plazo de cobro: la respuesta aprendida decide cuánto vale cada día</h2>
        ${porque('El cambio del EVA según los días de cobro, con la respuesta de la venta al plazo que aprendió la capa neuronal: la línea es la central, la cinta llega hasta la cota adversa del 95 %. La regla W1 usa la cota adversa.')}
        ${graf('ll-cinta', 'Cambio del EVA según el plazo de cobro', 'M USD por año contra el plazo de hoy · línea: respuesta central · cinta: hasta la cota adversa', 'serie.json (ventas y días de cobro, 12 m móviles); margen bruto medido 21/11', 300)}</div>
      <div class="ll-sec"><div class="ll-kick"><i></i>El verificador en acción</div><h2>Un borrador con una cifra que el motor nunca calculó no llega al Directorio</h2>
        ${EJ.demo_verificador.borradores.map(x => `<div style="font-size:12px;color:var(--tinta2);margin-top:8px">Borrador ${x.borrador} · ${esc(x.redactor)} · ${x.aprobado ? '<span class="ll-si">aprobado</span>' : `<span class="ll-no">rechazado</span>: ${x.rechazadas.map(esc).join(', ')} no está en la traza`}</div><div class="ll-resp ${x.aprobado ? 'esp' : ''}">${marcar(x.texto, x.rechazadas)}</div>`).join('')}
        <div class="ll-kick" style="margin-top:20px"><i></i>Autocorrección</div>
        <p class="ll-porque">«¿Qué pasa si subimos precios 25 %?» La respuesta del volumen al precio sólo vale entre −10 % y +10 %. El validador rechaza la consulta y la devuelve con el motivo.</p>
        ${EJ.demo_autocorreccion.intentos.map(x => `<div style="font-size:12.5px">Intento ${x.intento} · ${esc(x.traductor)} · ${x.errores.length ? '<span class="ll-no">rechazado</span>: ' + x.errores.map(esc).join(' ') : '<span class="ll-si">válido</span>'}</div><pre class="ll-json">${esc(JSON.stringify(x.consulta.fijar))}</pre>`).join('')}</div>
      ${seccionMapa(G)}
      ${seccionSens(G)}
      ${seccionGrafo(G)}
      ${seccionSolvencia(G)}
      ${seccionValor(G)}
      ${seccionCfroi(G)}
      ${seccionDeuda(G)}
      ${seccionManipulacion(G)}
      ${seccionFinanzas(G)}
      <div class="ll-sec"><div class="ll-kick"><i></i>Calibración</div><h2>${nClar} parámetros salen directo de Clarion, ${nApp} de los motores de la app que lo leen y ${nSup} son supuestos declarados</h2>
        <table class="ll-tab"><thead><tr><th>Parámetro</th><th>Valor</th><th>Origen</th><th>Fuente</th></tr></thead><tbody>
        ${Object.entries(PAR).sort((a, b) => ['clarion', 'app', 'supuesto'].indexOf(a[1].tipo) - ['clarion', 'app', 'supuesto'].indexOf(b[1].tipo)).map(([k, p]) => `<tr><td><b>${esc(k)}</b></td><td class="n">${p.valor == null ? '–' : fmtU(p.valor, p.unidad)}</td><td><span class="ll-badge ${p.tipo}">${TIPO[p.tipo]}</span></td><td style="font-size:12px">${esc(p.fuente)}</td></tr>`).join('')}</tbody></table>
        <p style="font-size:12px;color:var(--gris)">Clarion medido el ${esc(RG.clarion.medido)} con consultas SELECT a la réplica de sólo lectura (asientos de capital, reservas, resultados y dividendos a pagar).</p></div>
      <div class="ll-sec"><div class="ll-kick"><i></i>La ontología</div><h2>Las ${R.length} reglas como datos: fórmula, umbral, dueño, fuente y versión</h2>
        <table class="ll-tab"><thead><tr><th></th><th>Regla</th><th>Fórmula</th><th>Hoy</th><th>Fuente</th></tr></thead><tbody>
        ${R.map(r => { const b = reglasBase[r.id]; return `<tr data-regla="${r.id}" style="cursor:pointer"><td>${r.id}</td><td><b>${esc(r.nombre)}</b><div style="font-size:11.5px;color:var(--tinta2)">${esc(r.condicion)}</div></td><td style="font-family:var(--mono,monospace);font-size:11px">${esc(r.formula)} ${esc(r.op)} ${r.umbral}</td><td>${b ? (b.cumple ? '<span class="ll-si">cumple</span>' : '<span class="ll-no">no cumple</span>') : '–'}</td><td style="font-size:11.5px">${fuentesTxt(r.fuentes)}</td></tr>`; }).join('')}</tbody></table>
        <p style="font-size:12px;color:var(--gris)">Versión ${esc(RG.version)}. El archivo de reglas es pentagono/datos/reglas_finanzas.json; cambiar un umbral no requiere programar, requiere que el dueño de la regla lo firme (libro, cap. 3).</p></div>
      <div class="ll-sec"><div class="ll-acc" style="display:flex;gap:10px;flex-wrap:wrap"><a class="ll-btn" href="#/neurosimbolica">← Finanzas neurosimbólicas: el libro aplicado a DESAB</a><a class="ll-btn" href="#/mellizo">El mellizo digital →</a></div></div>
    </div>`;
    // gráficos por decisión (situación de hoy)
    Object.keys(DEC).forEach(k => { const rr = (base ? base.resultado.reglas : []).filter(r => r.decision === k);
      const todas = EJ.ejemplos.flatMap(e => e.resultado ? e.resultado.reglas : []); const uniq = {}; todas.forEach(r => { if (r.decision === k && !uniq[r.id]) uniq[r.id] = r; });
      const lista = R.filter(r => r.decision === k).map(r => uniq[r.id]).filter(Boolean);
      barras($('#ll-r-' + k), lista.map(x => { const ok = OPS(x.op)(x.valor_base, x.umbral); const h = x.op.startsWith('>') ? x.valor_base - x.umbral : x.umbral - x.valor_base;
        return { n: x.id + ' ' + x.nombre, v: Math.max(-1, Math.min(1, h / Math.max(Math.abs(x.umbral), Math.abs(x.valor_base), 1e-6))), color: ok ? AZUL : NEG, etq: ok ? '✓' : '✗', op: opRegla({ ...x, valor: x.valor_base, cumple: ok }, 'valor') }; }),
        { fmt: v => nf(v, 1), onClick: i => drillRegla(ctx, R.filter(r => r.decision === k)[i]) }); });
    EJ.ejemplos.forEach((e, i) => { try { pintarEjemplo(e, i, ctx); } catch (er) { console.error(er); } });
    try { pintarMapa(G, ctx); } catch (er) { console.error(er); }
    try { pintarSens(G, ctx); } catch (er) { console.error(er); }
    try { pintarGrafo(G, ctx); } catch (er) { console.error(er); }
    try { pintarSolvencia(G, ctx); } catch (er) { console.error(er); }
    try { pintarValor(G, ctx); } catch (er) { console.error(er); }
    try { pintarCfroi(G, ctx); } catch (er) { console.error(er); }
    try { pintarDeuda(G, ctx); } catch (er) { console.error(er); }
    try { pintarManipulacion(G, ctx); } catch (er) { console.error(er); }
    try { pintarFinanzas(G, ctx); } catch (er) { console.error(er); }
    conectarPreguntas();
    // dispersión
    const pts = EJ.ejemplos.filter(e => e.resultado).map(e => { const r = e.resultado, dP = r.reglas.filter(x => x.decision === e.decision_principal && !x.cumple).length;
      return { x: r.escenario.caja_libre_esc - r.base.caja_libre_esc, y: r.escenario.eva_esc - r.base.eva_esc, n: r.violan.length, ok: dP === 0, q: e.pregunta, v: r.violan }; });
    chart($('#ll-disp'), { grid: { left: 60, right: 30, top: 30, bottom: 50 }, tooltip: { ...tip, trigger: 'item', formatter: p => { const o = pts[p.dataIndex]; return `<b>${esc(o.q)}</b><br>Δ EVA ${Ms(o.y, 3)} · Δ caja ${Ms(o.x)}<br>Rompe ${o.n} reglas${o.v.length ? ': ' + o.v.join(', ') : ''}`; } },
      xAxis: { type: 'value', name: 'Δ caja libre (M USD)', nameLocation: 'middle', nameGap: 28, axisLine: { lineStyle: { color: TINTA } }, splitLine: { show: false } }, yAxis: ejeY(v => nf(v, 1)),
      series: [{ type: 'scatter', data: pts.map(o => ({ value: [o.x, o.y], symbolSize: 8 + 3 * o.n, itemStyle: { color: o.ok ? VERDE : AZUL2, opacity: 0.85 } })),
        markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }, { xAxis: 0 }] } }] });
    // cinta del plazo
    const ci = RG.cinta_plazo || [];
    if (ci.length) chart($('#ll-cinta'), { grid: { left: 60, right: 110, top: 26, bottom: 40 },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => { const o = ci[ps[0].dataIndex]; return `<b>${o.dias} días</b><br>Central ${Ms(o.central, 3)}<br>Cota adversa ${Ms(o.adversa, 3)}<div style="color:#555;font-size:11px">${esc(o.op)}</div>`; } },
      xAxis: { type: 'category', data: ci.map(o => o.dias + ' d'), boundaryGap: false, axisLine: { lineStyle: { color: TINTA } } }, yAxis: ejeY(v => nf(v, 1)),
      series: [{ type: 'custom', silent: true, z: 1, data: ci.map((o, i) => [i]),
          renderItem: (params, api) => { const i = api.value(0); if (i >= ci.length - 1) return null; const P = (k, v) => api.coord([k, v]);
            return { type: 'polygon', shape: { points: [P(i, ci[i].central), P(i + 1, ci[i + 1].central), P(i + 1, ci[i + 1].adversa), P(i, ci[i].adversa)] }, style: { fill: AZUL3, opacity: 0.45 } }; } },
        { type: 'line', name: 'Central', data: ci.map(o => o.central), symbol: 'none', lineStyle: { color: AZUL, width: 2 }, endLabel: { show: true, formatter: 'Central', color: AZUL, fontSize: 10.5 } },
        { type: 'line', name: 'Cota adversa', data: ci.map(o => o.adversa), symbol: 'none', lineStyle: { color: AZUL2, width: 1.5, type: [5, 4] }, endLabel: { show: true, formatter: 'Cota adversa', color: AZUL2, fontSize: 10.5 },
          markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1, type: [3, 3] }, label: { formatter: 'hoy', fontSize: 10.5 }, data: [{ xAxis: ci.reduce((bi, o, i) => Math.abs(o.dias - (PAR.d_cobro.valor || 100)) < Math.abs(ci[bi].dias - (PAR.d_cobro.valor || 100)) ? i : bi, 0) }] } }] });
    // interacciones
    $$('[data-traza]').forEach(bt => bt.onclick = ev => { ev.preventDefault(); verTraza(ctx, EJ.ejemplos[+bt.dataset.traza]); });
    $$('[data-regla]').forEach(tr => tr.onclick = () => drillRegla(ctx, R.find(r => r.id === tr.dataset.regla)));
    $$('details.ll-ej').forEach(dt => dt.addEventListener('toggle', () => charts.forEach(c => c.resize())));
    const ir = async () => { const q = $('#ll-q').value.trim(); if (!q) return; const box = $('#ll-vivo'); box.innerHTML = '<div class="cargando" style="padding:30px 0;font-size:15px">Traduciendo, calculando y verificando…</div>';
      try { const r = await fetch('/api/pentagono/logic/preguntar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pregunta: q }) }).then(x => x.json());
        if (!r.ok) throw new Error(r.error || 'error'); const k = 900 + Math.floor(Math.random() * 1000); box.innerHTML = bloqueEjemplo(r, k, ctx) + (r.grafo ? `<div style="border-top:1px solid var(--tinta);margin-top:14px;padding-top:4px">${bloqueGrafo(r.grafo)}</div>` : ''); $('details', box).open = true; pintarEjemplo(r, k, ctx);
        $$('[data-traza]', box).forEach(bt => bt.onclick = ev => { ev.preventDefault(); verTraza(ctx, r); });
      } catch (e) { box.innerHTML = `<p class="ll-no">${esc(e.message)}</p>`; } };
    $('#ll-ir').onclick = ir; $('#ll-q').addEventListener('keydown', e => { if (e.key === 'Enter') ir(); });
    window.addEventListener('resize', () => charts.forEach(c => c.resize()));
  }
  const OPS = op => ({ '>': (a, b) => a > b, '>=': (a, b) => a >= b, '<': (a, b) => a < b, '<=': (a, b) => a <= b }[op]);

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['logic-lm', 'Motor de reglas (Logic-LM)', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Finanzas neurosimbólicas', [['logic-lm', 'Motor de reglas (Logic-LM)']]]);
})();
