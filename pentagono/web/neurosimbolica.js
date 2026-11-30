/* Tablero de la Dirección · Finanzas neurosimbólicas (28/11/2026, pedido de JPR).
   El libro de JPR «Finanzas Neurosimbólicas» (22 capítulos en siete partes) aplicado a DESAB, capítulo por capítulo:
   qué valor compone cada concepto, con qué datos reales, qué causa lo mueve y qué hacer. Diseño editorial (semanario):
   titular que afirma, una sola marca roja por bloque, azules para los datos, verde sólo para la propuesta; cada gráfico con su
   porqué antes y la cuenta en el globo de cada marca; drill-down al concepto del libro (RAG de lectura obligada, DOC del libro)
   y a la pantalla de la app.
   Datos: /api/pentagono/neurosimbolica (pentagono/neurosimbolica.py) · /api/pentagono/rag · /api/pentagono/trilema (Beneish).
   Registro: window.RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const AZUL = '#1F4E79', AZUL2 = '#4F7AA8', AZUL3 = '#9DB4CC', VERDE = '#2B8A3E', NEG = '#9B2335', GRIS = '#8C8C8C', TINTA = '#121212', GRILLA = '#E6E3DD';
  const nf = (v, d = 2) => v == null || !isFinite(v) ? '–' : Number(v).toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const sg = v => v > 0 ? '+' : v < 0 ? '−' : '';
  const M = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v), d) + ' M';
  const Ms = (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v), d) + ' M';
  const P = (v, d = 1) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' %';
  const pp = (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v * 100), d) + ' pp';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const PARTES = { I: 'El nuevo paradigma', II: 'Medir el valor sin engañarse', III: 'Las cuatro decisiones, optimizadas', IV: 'Crecer', V: 'Salir de crisis', VI: 'Gobernar con inteligencia artificial', VII: 'La empresa que aprende' };
  const charts = [];

  function estilos() {
    if ($('#ns-estilos')) return;
    const s = document.createElement('style'); s.id = 'ns-estilos';
    s.textContent = `
.ns{max-width:1120px}
.ns-kick{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.09em;color:var(--tinta2);display:flex;align-items:center;gap:8px;margin:0 0 6px}
.ns-kick i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.ns h1{font:400 44px/1.08 var(--serif);letter-spacing:-.02em;margin:4px 0 10px;max-width:1000px}
.ns .baj{font:italic 19px/1.45 var(--serif);color:var(--tinta2);margin:0 0 8px;max-width:900px}
.ns .firma{font:600 11.5px var(--sans);color:var(--gris);text-transform:uppercase;letter-spacing:.07em;margin:6px 0 18px}
.ns-cifras{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:14px 0 18px}
.ns-cifra{padding:12px 16px 12px 0}.ns-cifra+.ns-cifra{padding-left:16px;border-left:1px solid var(--grilla)}
.ns-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.ns-cifra .v{font:400 32px/1.15 var(--serif);color:${AZUL};margin:4px 0}.ns-cifra .v.esp{color:${VERDE}}
.ns-cifra .d{font-size:12.5px;color:var(--tinta2)}
@media(max-width:900px){.ns-cifras{grid-template-columns:1fr 1fr}.ns-cifra:nth-child(3){padding-left:0;border-left:0}.ns h1{font-size:32px}}
.ns-rec{border-top:1px solid var(--tinta);border-bottom:1px solid var(--tinta);padding:12px 0;margin:16px 0;font:15.5px/1.55 var(--serif);max-width:1000px}
.ns-rec.esp{border-top:2px solid ${VERDE}}.ns-rec.alerta{border-top:2px solid ${NEG}}
.ns-rec b.t{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;display:block;margin-bottom:4px;color:var(--tinta2)}
.ns-rec.esp b.t{color:${VERDE}}
.ns-indice{display:grid;grid-template-columns:repeat(2,1fr);gap:0 36px;margin:10px 0 8px}
@media(max-width:900px){.ns-indice{grid-template-columns:1fr}}
.ns-parte{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);border-bottom:1px solid var(--grilla);padding:12px 0 4px}
.ns-ix{display:grid;grid-template-columns:34px 1fr;gap:8px;padding:8px 0;border-bottom:1px solid var(--grilla);cursor:pointer;text-decoration:none;color:inherit}
.ns-ix:hover .tt{text-decoration:underline}
.ns-ix .nn{font:400 24px/1 var(--serif);color:${AZUL}}
.ns-ix .tt{font:500 15px/1.3 var(--serif)}.ns-ix .cc{font-size:12.5px;color:var(--tinta2);margin-top:2px}
.ns-cap{border-top:2px solid var(--tinta);margin-top:40px;padding-top:8px;scroll-margin-top:90px}
.ns-cap h2{font:400 29px/1.18 var(--serif);margin:4px 0 6px;max-width:1000px;letter-spacing:-.01em}
.ns-cap .libro{font:italic 16px/1.5 var(--serif);color:var(--tinta2);margin:2px 0 8px;max-width:950px}
.ns-cap .valor{font:13px/1.5 var(--sans);color:var(--tinta);margin:0 0 10px}
.ns-cap .valor b{font-weight:700}
.ns-porque{font:15px/1.55 var(--serif);max-width:950px;margin:12px 0 6px}
.ns-porque b{font-family:var(--sans);font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-right:6px}
.ns-graf{position:relative;border-top:1px solid var(--tinta);padding-top:10px;margin:10px 0 6px}
.ns-graf:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.ns-graf h3{font:700 15px var(--sans);margin:4px 0 2px}.ns-graf .sub{font-size:12.5px;color:var(--gris);margin:0 0 6px}
.ns-graf .lz{width:100%;height:320px}.ns-graf .fte{font-size:11.5px;color:var(--gris);margin-top:4px}
.ns-tab{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
.ns-tab th{text-align:left;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--tinta2);border-bottom:1px solid var(--tinta);padding:6px 8px 6px 0}
.ns-tab td{border-bottom:1px solid var(--grilla);padding:6px 8px 6px 0;vertical-align:top}
.ns-tab td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.ns-tab tr.dest td{font-weight:700;color:${VERDE}}
.ns-si{color:${AZUL};font-weight:700}.ns-no{color:${NEG};font-weight:700}
.ns-acc{display:flex;flex-wrap:wrap;gap:10px;margin:12px 0 4px}
.ns-btn{border:1px solid var(--tinta);background:var(--papel);color:var(--tinta);padding:5px 12px;font:600 12px var(--sans);cursor:pointer;text-decoration:none}
.ns-btn:hover{background:var(--tinta);color:#fff}
.ns-dos{display:grid;grid-template-columns:1fr 1fr;gap:28px}@media(max-width:900px){.ns-dos{grid-template-columns:1fr}}
.ns-causas{margin:8px 0;padding-left:18px;font:15px/1.55 var(--serif);max-width:950px}.ns-causas li{margin:3px 0}
.ns-rag{border-bottom:1px solid var(--grilla);padding:10px 0}.ns-rag .h{font:700 12px var(--sans)}.ns-rag .x{font:14px/1.5 var(--serif);margin-top:3px}
`;
    document.head.appendChild(s);
  }

  // ---------------------------------------------------------------- gráficos (echarts, svg)
  const tipBox = { backgroundColor: '#fff', borderColor: TINTA, borderWidth: 1, extraCssText: 'border-radius:0;max-width:380px;white-space:normal', textStyle: { color: TINTA, fontSize: 12 } };
  const ejeX = d => ({ type: 'category', data: d, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { color: '#3D3D3D', fontSize: 10.5, interval: 0, width: 110, overflow: 'break' } });
  const ejeY = (f = v => nf(v, 1)) => ({ type: 'value', axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { color: '#3D3D3D', fontSize: 10.5, formatter: f } });
  function chart(el, opt) { const c = echarts.init(el, null, { renderer: 'svg' }); c.setOption(Object.assign({ animation: false, grid: { left: 52, right: 24, top: 26, bottom: 60 } }, opt)); charts.push(c); return c; }
  // barras: items [{n, v, op, color}] — op = la cuenta del globo
  function barras(el, items, { fmt = v => Ms(v), onClick } = {}) {
    const c = chart(el, {
      tooltip: { ...tipBox, trigger: 'item', formatter: p => `<b>${esc(items[p.dataIndex].n)}</b><br>${esc(fmt(items[p.dataIndex].v))}<div style="margin-top:4px;color:#444">${esc(items[p.dataIndex].op || '')}</div>` },
      xAxis: ejeX(items.map(i => i.n)), yAxis: ejeY(v => fmt(v)),
      series: [{ type: 'bar', barMaxWidth: 46, data: items.map(i => ({ value: i.v, itemStyle: { color: i.color || AZUL } })),
        label: { show: true, position: 'top', formatter: p => fmt(p.value), fontSize: 10.5, color: TINTA },
        markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } }]
    });
    if (onClick) c.on('click', p => onClick(p.dataIndex));
    return c;
  }
  // cascada: pasos [{n, v, total, op}]
  function cascada(el, pasos, { fmt = v => Ms(v) } = {}) {
    let acc = 0; const base = [], val = [], col = [];
    pasos.forEach(p => {
      if (p.total) { base.push(Math.min(0, p.v)); val.push(Math.abs(p.v)); col.push(p.especial ? VERDE : AZUL); acc = p.v; }
      else { const a = acc, b = acc + p.v; base.push(Math.min(a, b)); val.push(Math.abs(p.v)); col.push(p.v >= 0 ? AZUL2 : NEG); acc = b; }
    });
    return chart(el, {
      tooltip: { ...tipBox, trigger: 'item', formatter: q => { const p = pasos[q.dataIndex]; return `<b>${esc(p.n)}</b><br>${esc(fmt(p.v))}<div style="margin-top:4px;color:#444">${esc(p.op || '')}</div>`; } },
      xAxis: ejeX(pasos.map(p => p.n)), yAxis: ejeY(v => fmt(v)),
      series: [{ type: 'bar', stack: 'c', silent: true, itemStyle: { color: 'transparent' }, data: base, tooltip: { show: false } },
        { type: 'bar', stack: 'c', barMaxWidth: 50, data: val.map((v, i) => ({ value: v, itemStyle: { color: col[i] } })),
          label: { show: true, position: 'top', formatter: q => fmt(pasos[q.dataIndex].v), fontSize: 10.5, color: TINTA } }]
    });
  }
  function lineas(el, x, series, { fmt = v => nf(v, 2), fmtX = v => v } = {}) {
    return chart(el, {
      tooltip: { ...tipBox, trigger: 'axis', formatter: ps => `<b>${esc(fmtX(x[ps[0].dataIndex]))}</b>` + ps.map(p => { const s = series[p.seriesIndex]; return `<br>${esc(s.nombre)}: <b>${esc(fmt(p.value))}</b>${s.ops ? `<div style="color:#444;font-size:11px">${esc(s.ops[p.dataIndex] || '')}</div>` : ''}`; }).join('') },
      xAxis: { ...ejeX(x.map(fmtX)), axisLabel: { color: '#3D3D3D', fontSize: 10.5 } }, yAxis: ejeY(fmt),
      series: series.map(s => ({ name: s.nombre, type: 'line', data: s.valores, symbol: 'circle', symbolSize: 4, showSymbol: false, lineStyle: { color: s.color || AZUL, width: s.ancho || 2, type: s.tipo || 'solid' }, itemStyle: { color: s.color || AZUL },
        endLabel: { show: true, formatter: s.nombre, color: s.color || AZUL, fontSize: 10.5 }, markLine: s.marca ? { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1, type: [3, 3] }, label: { formatter: s.marca.t, fontSize: 10.5 }, data: [{ xAxis: x.reduce((bi, v, i) => Math.abs(+v - +s.marca.x) < Math.abs(+x[bi] - +s.marca.x) ? i : bi, 0) }] } : undefined })),
      grid: { left: 52, right: 110, top: 26, bottom: 40 }
    });
  }

  // ---------------------------------------------------------------- piezas comunes
  const graf = (id, t, sub, fte, alto = 320) => `<div class="ns-graf"><h3>${esc(t)}</h3><p class="sub">${esc(sub)}</p><div class="lz" id="${id}" style="height:${alto}px"></div><div class="fte">Fuente: ${esc(fte)}</div></div>`;
  const porque = t => `<p class="ns-porque"><b>Por qué este gráfico</b>${t}</p>`;
  const hacer = t => `<div class="ns-rec esp"><b class="t">Qué hacer para el mejor resultado</b>${t}</div>`;
  const tabla = (cab, filas, nums = []) => `<table class="ns-tab"><thead><tr>${cab.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${filas.map(f => `<tr class="${f._dest ? 'dest' : ''}">${(f._c || f).map((v, i) => `<td class="${nums.includes(i) ? 'n' : ''}">${v}</td>`).join('')}</tr>`).join('')}</tbody></table>`;

  function cabCap(c) {
    return `<div class="ns-kick"><i></i>Parte ${c.parte} · ${esc(PARTES[c.parte])} · Capítulo ${c.cap}</div>
      <h2>${esc(c.titular)}</h2>
      <p class="libro">«${esc(c.titulo)}». ${esc(c.concepto)} <span style="font:12px var(--sans);color:var(--gris);font-style:normal">(libro, cap. ${c.cap}${c.libro_pagina ? ` · RAG DOC 3113, pág. ${c.libro_pagina}` : ""})</span></p>
      <p class="valor"><b>Qué valor de DESAB compone:</b> ${esc(c.valor)}.</p>`;
  }
  function acciones(c) {
    return `<div class="ns-acc"><button class="ns-btn" data-rag="${c.cap}">El concepto en el libro (RAG)</button>${(c.pantalla || []).map(([r, t]) => `<a class="ns-btn" href="#/${r}">Ver en la app: ${esc(t)} →</a>`).join('')}</div>`;
  }

  // ---------------------------------------------------------------- un renderizador por capítulo: devuelve {html, despues()}
  const R = {};
  R[1] = (c, D) => {
    const b = c.busqueda, o = b.optimo;
    const NOMF = { caja: 'caja', z: 'Z″', ley_div: 'ley de dividendos', ronic: 'RONIC' };
    const items = [{ n: 'Hoy (12 m a ago-26)', v: b.base, op: 'EVA repetible de 12 meses a ago-26, punto de partida del puente del plan de valor', color: AZUL3 }]
      .concat(b.intuitivos.map(i => ({ n: i.t, v: i.eva, color: i.fallas.length ? GRIS : AZUL2, op: `caja ${M(i.caja)} · Z″ ${nf(i.z, 2)}${i.fallas.length ? ' · rompe: ' + i.fallas.map(f => NOMF[f]).join(', ') : ' · cumple las reglas'}` })))
      .concat([{ n: 'El que nadie propuso (óptimo)', v: o.eva, color: VERDE, op: `palancas: ${o.palancas.map(p => p.nivel * 100 + ' %').join(' · ')}; crecer ${P(o.crecimiento, 0)}; dividendos ${P(o.payout, 0)}; Corteva en término: ${o.corteva_en_termino ? 'sí' : 'no'}; caja ${M(o.caja)}; Z″ ${nf(o.z, 2)}` }]);
    return {
      html: `${porque(`En una reunión se discuten cinco planes. El motor recorre los ${nf(b.n, 0)} posibles (tres niveles de cada una de las ocho palancas del plan de valor, crecer 0, 4 u 8 %, repartir 0, 50 o 100 % y pagar o no a Corteva en término), los evalúa con la respuesta aprendida de la venta al plazo y descarta los ${nf(b.n - b.n_ok, 0)} que rompen alguna regla. Las barras grises rompen reglas.`)}
        ${graf('ns-g1', 'EVA repetible esperado de cada plan', 'M USD por año, 12 meses; probabilidad de ejecución por factibilidad (alta 90 %, media 60 %, baja 30 %)', 'plan_valor/agregar_valor.json (palancas, factibilidad, decisiones), valor y solvencia (Z″), ¿se pagó bien? (Corteva); búsqueda exhaustiva en pentagono/neurosimbolica.py', 340)}
        <div class="ns-dos"><div>${tabla(['Palanca', 'ΔEVA', 'Caja', 'Nivel óptimo'], b.palancas.map((p, i) => [esc(p.t), Ms(p.eva), M(p.caja, 1), P(o.palancas[i].nivel, 0)]), [1, 2, 3])}</div>
        <div>${tabla(['Regla (capa simbólica)', 'Fuente'], b.reglas.map(r => [esc(r.t), esc(r.fuente)]))}<p class="valor" style="font-size:12px;color:var(--gris)">${esc(b.modelo)}</p></div></div>
        ${hacer(`Ejecutar el plan óptimo: las ocho palancas completas, pagar a Corteva en término, crecer recién cuando el EVA del plan sea positivo y no repartir dividendos en EJ27. Lleva el EVA repetible esperado de ${Ms(b.base)} a ${Ms(o.eva)} por año y deja ${M(o.caja, 1)} de caja con Z″ ${nf(o.z, 2)}. Ninguno de los cinco planes intuitivos llega: el mejor de ellos da ${Ms(Math.max(...b.intuitivos.filter(i => !i.fallas.length).map(i => i.eva)))}.`)}`,
      despues: () => barras($('#ns-g1'), items)
    };
  };
  R[2] = c => ({ html: `${porque('Cada capa corrige un error distinto. La tabla dice qué decisión de DESAB cambia si se quita una.')}
      ${tabla(['Capa', 'En DESAB', 'Qué pasa si se quita', 'Pantalla'], c.capas.map(k => [`<b>${esc(k.capa)}</b>`, esc(k.que), esc(k.sin), `<a href="#/${k.pantalla}">abrir →</a>`]))}
      ${hacer('Mantener las cuatro capas vivas: la réplica diaria de Clarion, los modelos reentrenados cada mes, las reglas escritas como datos y la búsqueda corriendo con cada cierre. La que más valor protege hoy es la de reglas: sin ella, NOPAT 30,0 M de EJ19–26 se lee como mérito cuando la operación dio 5,3 M.')}` });
  R[3] = c => ({ html: `${porque('Las reglas de DESAB, escritas como datos, se evalúan con las cifras de hoy. Cuando dos chocan, la búsqueda dice cuál gana y por cuánto.')}
      ${tabla(['', 'Tipo', 'Regla', 'Hoy', '¿Cumple?', 'Fuente'], c.reglas.map(r => [r.id, esc(r.tipo), esc(r.regla), esc(r.hoy), r.cumple ? '<span class="ns-si">Sí</span>' : '<span class="ns-no">No</span>', esc(r.fuente)]))}
      <h3 style="font:700 14px var(--sans);margin:14px 0 4px">Las reglas que chocan</h3>
      ${tabla(['Choque', 'Cómo se resuelve'], c.choques.map(x => [`<b>${esc(x.a)} contra ${esc(x.b)}</b>: ${esc(x.t)}`, esc(x.resuelve)]))}
      ${hacer('Cargar estas diez reglas en el motor (ya están en la app) y resolver los cuatro choques con la regla de valor: pagar a Corteva en término, cobrar más corto, no repartir y crecer recién con margen.')}` });
  R[4] = c => {
    const s = c.shapley, N = { margen: 'Margen', rotacion: 'Rotación', wacc: 'WACC', capital: 'Capital' };
    const pasos = sh => [{ n: sh.de, v: sh.inicio, total: true, op: 'EVA = margen × rotación × K − WACC × K' }].concat(Object.entries(sh.efectos).map(([k, v]) => ({ n: N[k], v, op: `promedio de los 24 órdenes posibles del efecto de cambiar ${N[k].toLowerCase()} de ${sh.de} a ${sh.a}` }))).concat([{ n: sh.a, v: sh.fin, total: true, op: `control: Σ efectos − ΔEVA = ${nf(sh.control, 6)}` }]);
    const al = (c.alertas || []).map(a => [esc(a.indicador), esc(a.alerta), esc(a.umbral), a.activa ? '<span class="ns-no">Encendida</span>' : '<span class="ns-si">Apagada</span>', esc(a.responde)]);
    return {
      html: `${porque('El ROIC es un cociente: el efecto de cada causa depende del orden en que se aplica. Shapley promedia los 24 órdenes y reparte la variación exacta; el control da cero.')}
        <div class="ns-dos">${graf('ns-g4a', `EVA repetible: ${s.rep.de} contra ${s.rep.a}`, 'M USD por año; puente de Shapley exacto', 'pentagono/datos/serie.json (ejercicios, método de la plataforma)')}
        ${graf('ns-g4b', `EVA repetible: ${s.ltm.de} contra ${s.ltm.a}`, 'M USD, 12 meses móviles; puente de Shapley exacto', 'pentagono/datos/serie.json')}</div>
        <h3 style="font:700 14px var(--sans);margin:14px 0 4px">Los cinco vértices como reglas</h3>${tabla(['Vértice', 'Regla', 'Umbral', 'Hoy', 'Responde'], al)}
        ${hacer(`La caída larga (${s.rep.de}→${s.rep.a}) es de rotación: el capital creció más que la venta. La de los últimos 12 meses es de margen (${Ms(s.ltm.efectos.margen)}). Primero recuperar margen (compras bajo el mínimo, atención por segmento, cuota de cosecha) y en paralelo bajar capital (stock y cobro).`)}`,
      despues: () => { cascada($('#ns-g4a'), pasos(s.rep)); cascada($('#ns-g4b'), pasos(s.ltm)); }
    };
  };
  R[5] = c => {
    const w = c.ballena; if (!w || w.error) return { html: `<p>Sin datos por cliente: ${esc(w && w.error)}</p>` };
    return {
      html: `${porque(`El EVA promedio por cliente es casi cero, pero esconde dos mundos. Ordenados de mayor a menor y acumulados, ${nf(w.pico, 0)} clientes llevan el EVA a ${M(w.pico_usd)}; los demás lo bajan hasta el oficial de EJ26 (${M(w.total)}).`)}
        ${graf('ns-g5', 'Curva ballena: EVA acumulado por cliente, de mayor a menor', 'M USD, EJ26; Σ clientes = EVA repetible oficial', w.fuente)}
        <div class="ns-cifras"><div class="ns-cifra"><div class="n">Crean valor</div><div class="v">${nf(w.n_pos, 0)}</div><div class="d">de ${nf(w.n, 0)} clientes · ${M(w.eva_pos)}</div></div>
        <div class="ns-cifra"><div class="n">Destruyen</div><div class="v">${M(w.eva_neg)}</div><div class="d">${nf(w.n_neg_chicos, 0)} clientes de menos de 20 mil USD restan ${M(w.neg_chicos)}</div></div>
        <div class="ns-cifra"><div class="n">Cobro, crean / destruyen</div><div class="v">${nf(w.cobro_pos, 0)} / ${nf(w.cobro_neg, 0)}</div><div class="d">días promedio ponderado por venta</div></div>
        <div class="ns-cifra"><div class="n">Margen, crean / destruyen</div><div class="v">${P(w.margen_pos)} / ${P(w.margen_neg)}</div><div class="d">la diferencia no es el margen: es el capital</div></div></div>
        <p class="valor" style="font-size:12px;color:var(--gris)">${esc(w.formula)}. Estructura central repartida por facturas: ${M(w.estructura_repartida)}.</p>
        ${hacer('Política comercial por segmento, no por promedio: plazo y pedido mínimo según el EVA del cliente (el cotizador ya pone el piso), canal de retiro para los pedidos chicos y cobranza dirigida a los clientes de más de 100 días. Es la palanca «Atención por segmento» del plan.')}`,
      despues: () => lineas($('#ns-g5'), w.curva.map(x => x[0]), [{ nombre: 'EVA acumulado', valores: w.curva.map(x => x[1]), ops: w.curva.map(x => `Σ EVA de los ${nf(x[0], 0)} mejores clientes = ${M(x[1], 3)}`), marca: { x: String(w.pico), t: 'pico' } }], { fmt: v => M(v), fmtX: v => nf(v, 0) })
    };
  };
  R[6] = c => ({ html: `${porque('El M-Score de Beneish mira el balance; las tres señales del libro mayor miran cómo se arma el resultado.')}
      <div class="ns-cifras"><div class="ns-cifra"><div class="n">Beneish M (simplificado)</div><div class="v" id="ns-ben">…</div><div class="d">umbral −1,78: arriba, sospecha</div></div>
      ${c.senales.slice(0, 3).map(x => `<div class="ns-cifra"><div class="n">${esc(x.t)}</div><div class="d" style="font-size:13.5px;margin-top:6px">${esc(x.v)}</div><div class="d" style="margin-top:4px;color:var(--gris)">${esc(x.lectura)}</div></div>`).join('')}</div>
      <p class="valor">${esc(c.senales[3].t)}: ${esc(c.senales[3].v)}. ${esc(c.senales[3].lectura)}</p>
      ${graf('ns-g6', 'Provisión de rebates al cierre por ejercicio', 'M USD, efecto en el resultado (no repetible)', 'pentagono/datos/serie.json (motor: provisión mensual de 4.1.06.01 sin proveedor)', 260)}
      ${hacer('Separar siempre lo repetible (la app ya lo hace), pedir a Sistemas la regla del costo asignado tarde y que el cierre trimestral no dependa de la provisión de rebates: registrar el rebate cuando se gana, con su contrato.')}`,
    despues: async (ctx) => {
      barras($('#ns-g6'), c.senales[1].serie.map(x => ({ n: 'EJ' + String(x.ej).slice(2), v: x.prov, op: `provisión de rebates al cierre: Σ asientos del último día − reversos del primero, EJ${String(x.ej).slice(2)}` })));
      try { const t = await ctx.cache('ns-trilema', () => ctx.api('/api/pentagono/trilema')); const m = t.calidad_contable && t.calidad_contable.beneish_m; $('#ns-ben').textContent = m == null ? '–' : nf(m, 2); } catch (e) { $('#ns-ben').textContent = 's/d'; }
    } });
  R[7] = c => {
    const k = c.cartera, sel = new Set(k.optimo.ids);
    const items = k.proyectos.map(p => ({ n: p.t.replace('China · ', 'China: ').slice(0, 44), v: p.vp, color: sel.has(p.id) ? VERDE : AZUL3, op: `VP ${M(p.vp)} × probabilidad (${p.fact}); capital ${p.K < 0 ? 'que libera ' + M(-p.K) : 'que pide ' + M(p.K)}${p.china ? '; EVA 2030 ' + M(p.eva) + ' al Ku' : ''}` }));
    return { html: `${porque(`El presupuesto de capital es una mochila: ${nf(k.n, 0)} combinaciones de ${k.proyectos.length} proyectos, con la caja libre (${M(k.presupuesto)}) como tope. Las palancas de stock y cobro liberan capital y financian las demás. En verde, la cartera elegida.`)}
        ${graf('ns-g7', 'Valor presente de cada proyecto', 'M USD; plan de valor (VP ponderado) y frentes de la sociedad en China (EVA ÷ Ku)', 'plan_valor/agregar_valor.json (vp) y DESAB_ENTREGA_INTEGRAL/_china/datos/modelo.json', 360)}
        ${hacer(`Ejecutar la cartera elegida (valor esperado ${M(k.optimo.vp)}, libera ${M(-k.optimo.K)} netos) y tratar la sociedad en China como opción real por etapas: puerta 1 en sep-27, puerta 2 en jun-28. VAN central ${M(k.china_base.van)} al Ku ${P(k.ku, 2)}; P5 del Monte Carlo ${M(k.china_mc && k.china_mc.p5)}.`)}`,
      despues: () => barras($('#ns-g7'), items) };
  };
  R[8] = c => {
    const t = c.tasas, v = k => (t[k] || {}).valor;
    const pasos = [{ n: 'Tasa libre de riesgo', v: v('rf'), total: true, op: (t.rf || {}).formula }, { n: 'Riesgo país (EMBI)', v: v('embi'), op: (t.embi || {}).formula },
      { n: 'βpaís·βu·(1−R²)·ERP', v: v('beta_pais') * v('beta_u') * (1 - v('r2')) * v('erp'), op: `${nf(v('beta_pais'), 3)} × ${nf(v('beta_u'), 3)} × (1 − ${nf(v('r2'), 3)}) × ${P(v('erp'), 2)}` },
      { n: 'Tamaño', v: v('tamano'), op: (t.tamano || {}).fuente }, { n: 'Iliquidez', v: v('iliquidez'), op: (t.iliquidez || {}).fuente },
      { n: 'Ku (valuar)', v: v('ku'), total: true, op: (t.ku || {}).formula }, { n: 'Doble conteo evitado', v: c.doble_conteo, op: `βpaís × βu × R² × ERP = ${nf(v('beta_pais'), 3)} × ${nf(v('beta_u'), 3)} × ${nf(v('r2'), 3)} × ${P(v('erp'), 2)}: la parte de la prima que el EMBI ya trae` }];
    const f = c.fuentes_capital.map(x => ({ n: x.f, v: x.aporte, op: `peso ${P(x.peso)} × costo después de impuesto ${P(x.costo, 2)} = ${pp(x.aporte)}` }));
    return { html: `${porque('Si la bolsa argentina ya incluye el riesgo país, sumarle el EMBI entero lo cuenta dos veces. Pereiro escala la prima de mercado por (1 − R²). Y para medir el EVA no se usa el Ku sino el costo efectivo de cada fuente.')}
        <div class="ns-dos">${graf('ns-g8a', 'Cómo se arma el Ku de DESAB', '% anual, nov-26', 'valuacion/datos/valor_solvencia.json (Pereiro, CAPM híbrido ajustado)')}
        ${graf('ns-g8b', 'Aporte de cada fuente al WACC efectivo', 'puntos porcentuales, EJ26; Σ = WACC efectivo ' + P(c.wacc_efectivo, 2), 'rentabilidad/roic_descompuesto.json y financiamiento/costo_financiamiento.json')}</div>
        ${hacer(`Mantener la estructura: proveedores (73 % del capital, la mitad sin costo) y bancos sólo para el pico. El covenant que manda es el techo de Donaldson: ${M(c.donaldson && c.donaldson.mas_probable_sin_renovacion)} sin renovación, así que no se toma deuda bancaria nueva. Lo que hay que cuidar es la tasa 0 de Corteva: perderla resta 3,5 M de valor.`)}`,
      despues: () => { cascada($('#ns-g8a'), pasos.map(p => ({ ...p, especial: p.n.startsWith('Ku') })), { fmt: x => P(x, 2) }); barras($('#ns-g8b'), f, { fmt: x => pp(x) }); } };
  };
  R[9] = c => ({ html: `${porque('El dividendo óptimo sale de tres reglas a la vez: la ley, la solvencia y el valor. La ley pide ganancias realizadas y líquidas y la reserva legal; la solvencia, no bajar el Z″ ni subir la deuda sobre el techo; el valor, repartir sólo lo que no rinde más que el WACC.')}
      ${graf('ns-g9', 'Efecto de repartir en el valor del patrimonio y en la solvencia', 'M USD de valor (APV) y cambio del Z″ mínimo en cinco años', 'valuacion/valor_solvencia.json (decisiones)', 280)}
      <div class="ns-rec"><b class="t">La ley como regla</b>LGS art. 68: «los dividendos no pueden ser aprobados ni distribuidos a los socios, sino por ganancias realizadas y líquidas». Art. 70: reserva no menor del 5 % de las ganancias realizadas y líquidas hasta el 20 % del capital. <span style="color:var(--gris);font-size:12px">Ley 19.550 (TO 1984), arts. 68 y 70, vigentes; infoleg.gob.ar.</span></div>
      ${hacer(`No repartir en EJ27. Con el plan, la regla libera ${M(c.optimo_div_5a, 1)} de dividendos en cinco años (óptimo de valor y solvencia). Hoy el RONIC de 3 años (${P(c.ronic3)}) está debajo del WACC (${P(c.wacc, 2)}): la única reinversión que crea valor es la que baja capital.`)}`,
    despues: () => barras($('#ns-g9'), c.decisiones.map(d => ({ n: d.decision, v: d.dE, color: d.no_empeora_solvencia ? AZUL : GRIS, op: `ΔAPV ${Ms(d.dE)}; Z″ mínimo ${sg(d.dz_min)}${nf(Math.abs(d.dz_min), 3)}; deuda bancaria máxima ${M(d.db_max)}; dividendos en 5 años ${M(d.dividendos_5a)}` }))) });
  R[10] = c => {
    const r = c.respuesta, x = c.eva_plazo.map(f => f.dias);
    return { html: `${porque(`La capa aprendida mide cuánto cambia la venta cuando cambia el plazo, con 13 años de historia mensual. Si «el crédito vende», cobrar antes cuesta venta. En DESAB la pendiente es ${P(c.b_central, 2)} por día (t ${nf(r.t_solapado, 1)}, R² ${nf(r.r2, 2)}): no hay evidencia de que más plazo traiga más venta. Para no engañarse, la búsqueda usa la cota adversa (${P(c.b_robusta, 2)} por día).`)}
        <div class="ns-cifras"><div class="ns-cifra"><div class="n">Cobro</div><div class="v">${nf(c.ciclo.cobro, 0)}</div><div class="d">días, 12 m</div></div><div class="ns-cifra"><div class="n">Stock</div><div class="v">${nf(c.ciclo.stock, 0)}</div><div class="d">días</div></div>
        <div class="ns-cifra"><div class="n">Proveedores</div><div class="v">${nf(c.ciclo.proveedores, 0)}</div><div class="d">días</div></div><div class="ns-cifra"><div class="n">Ciclo neto</div><div class="v">${nf(c.ciclo.cce, 0)}</div><div class="d">días de venta (sector ${c.ciclo.sector})</div></div></div>
        ${graf('ns-g10', 'Cambio del EVA según los días de cobro', 'M USD por año contra el plazo de hoy; respuesta central y cota adversa', 'serie.json (ventas y días de cobro, 12 m móviles); margen bruto medido 21/11 × 0,65')}
        ${hacer(`Bajar el cobro con el plan (105 → 85 días a jun-27): con la cota adversa, ir a 85 días suma ${Ms((c.eva_plazo_robusta.find(f => f.dias === 85) || {}).dEVA)} por año. El plazo largo se cobra con precio (tasa del plazo) y se concentra en los clientes que crean valor.`)}`,
      despues: () => lineas($('#ns-g10'), x, [{ nombre: 'Central', valores: c.eva_plazo.map(f => f.dEVA), ops: c.eva_plazo.map(f => f.op), marca: { x: String(5 * Math.round(c.ciclo.cobro / 5)), t: 'hoy' } }, { nombre: 'Cota adversa', valores: c.eva_plazo_robusta.map(f => f.dEVA), ops: c.eva_plazo_robusta.map(f => f.op), color: AZUL2, tipo: [5, 4] }], { fmt: v => Ms(v), fmtX: v => v + ' d' }) };
  };
  R[11] = c => ({ html: `${porque(`El ritmo máximo financiable sale de la identidad: el capital nuevo (g × K) lo pagan el resultado retenido y los proveedores (${P(c.prov_share, 0)} del capital). ${esc(c.op)}. Pero tener caja para crecer no dice que crecer cree valor.`)}
      ${graf('ns-g11', 'Crecer con el margen de hoy contra crecer con el del plan', 'M USD de valor del patrimonio (APV)', 'valuacion/valor_solvencia.json (decisiones)', 260)}
      ${hacer(`Primero margen, después volumen. Con el spread repetible en ${pp(c.spread_rep)} cada dólar de venta nueva destruye valor; con el margen del plan, crecer 8 % crea valor. Mientras tanto, crecer no más que la historia (${P(c.g_hist)} anual) y sólo en clientes que crean valor.`)}`,
    despues: () => barras($('#ns-g11'), c.decisiones.map(d => ({ n: d.decision, v: d.dE, color: d.dE >= 0 ? VERDE : NEG, op: `ΔAPV ${Ms(d.dE)}; Z″ mínimo ${nf(d.z_min, 2)}; deuda bancaria máxima ${M(d.db_max)}` }))) });
  R[12] = c => ({ html: `${porque(`El precio crea valor si cubre el costo del dinero del plazo y la pérdida esperada. Se midió en ${nf(c.meta && c.meta.lineas, 0)} renglones facturados: el plazo largo se cobra a una tasa implícita de ${P(c.tasa_cobrada)} anual y, más allá de 180 días, el margen económico se desploma.`)}
      ${graf('ns-g12', 'Margen económico por plazo de la factura', '% de la venta, nov-25 a nov-26; margen bruto − costo del dinero del plazo − pérdida esperada', 'DESAB_extracciones/politica_de_precios (ERP, renglones FC en USD)')}
      ${hacer(`Ordenar precios: piso de margen económico 3 % y mercado como referencia, con tope de +10 % por renglón. Suma ${M(c.propuesta && c.propuesta.total / 1e6)} por año a volumen constante. El plazo de más de 180 días se ofrece sólo con tasa.`)}`,
    despues: () => barras($('#ns-g12'), (c.plazo || []).map(x => ({ n: x.n, v: x.me, color: x.me < 0.05 ? AZUL3 : AZUL, op: `venta ${M(x.usd / 1e6)} · ${nf(x.dias, 0)} días · margen bruto ${P(x.mb)} → margen económico ${P(x.me)}` })), { fmt: v => P(v) }) });
  R[13] = c => {
    const h = c.china, mc = h.mc || {};
    const pasos = [{ n: 'VAN P5 (Monte Carlo)', v: mc.p5, total: true, op: 'percentil 5 de 10.000 corridas: sinergias inciertas con el piso prudente' }, { n: 'Llegar un año antes', v: c.prima_tiempo, op: c.op }, { n: 'Precio máximo', v: c.precio_max_p5, total: true, especial: true, op: 'lo más que se puede pagar sobre el capital del agente comprado' }, { n: 'VAN central de construir', v: h.van, total: true, op: `VAN al Ku ${P(h.ku, 2)}; capital máximo ${M(h.k_max)}; recupero ${h.recupero_m} meses` }];
    return { html: `${porque('Comprar un agente ya armado ahorra el año de registros (SENASA) y la curva de aprendizaje. Eso vale VAN × Ku. Con sinergias inciertas, el precio se fija con el percentil bajo.')}
        ${graf('ns-g13', 'Precio máximo por comprar en lugar de construir', 'M USD, sociedad en China (frente insumos)', 'DESAB_ENTREGA_INTEGRAL/_china/datos/modelo.json (26/11/2026)')}
        ${hacer(`Construir por etapas (1,20 M en 2027) y comprar sólo si aparece un agente registrado por menos de ${M(c.precio_max_p5, 1)} sobre su capital.`)}`, despues: () => cascada($('#ns-g13'), pasos) };
  };
  R[14] = c => ({ html: `${porque(`En el plan óptimo ninguna regla ata: exigir un millón más de caja o 0,1 más de Z″ no cambia el EVA (precio sombra ${nf(c.sombra.caja, 2)} y ${nf(c.sombra.z, 2)}). En un rescate la caja es lo primero que falta, y entonces manda el orden de sus usos: cuánto EVA da cada dólar de caja.`)}
      ${graf('ns-g14', 'Cuánto EVA rinde por año cada dólar de caja', '% anual sobre la caja que usa; contra el WACC de 12 meses', 'tesoreria/pago_proveedores (Corteva), plan de valor, posición financiera', 280)}
      ${tabla(['Días', 'Etapa del protocolo', 'Pantalla'], c.etapas.map(e => [esc(e.d), esc(e.t), `<a href="#/${e.ruta}">abrir →</a>`]))}
      ${hacer(`La primera caja disponible va a pagar a Corteva en término (${P(c.manda.rinde, 0)} anual), antes que crecer o colocar. Dividendos, ninguno.`)}`,
    despues: () => barras($('#ns-g14'), c.usos_caja.map(u => ({ n: u.uso, v: u.rinde, color: u.rinde > 0.1 ? VERDE : u.rinde > 0 ? AZUL : GRIS, op: `${u.op} → ΔEVA ${Ms(u.eva, 3)} sobre ${M(u.caja, 2)} de caja` })), { fmt: v => P(v, 1) }) });
  R[15] = c => {
    const m = c.merton;
    return { html: `${porque('Merton trata al patrimonio como una opción sobre los activos. Con el activo contable la probabilidad de default es baja; con el valor de lo que el negocio rinde hoy, casi segura; con el plan, una moneda al aire. Nash reparte entre acreedores y accionista el excedente de seguir sobre liquidar.')}
        ${graf('ns-g15', 'Probabilidad de default a un año (Merton)', `% ; deuda ${M(m.D)}, σ ${P(m.sigma)}, r ${P(m.rf)}`, 'valuacion/valor_solvencia.json (balance EJ26, APV status quo y plan)', 260)}
        ${tabla(['Quita al liquidar activos', 'Recuperan los acreedores', 'Excedente de seguir con el plan', 'Nash: acreedores', 'Quita negociable de la deuda'], c.nash.map(n => [P(n.quita_activos, 0), M(n.recupero), M(n.excedente), M(n.acreedores), P(n.quita_deuda)]), [1, 2, 3, 4])}
        ${hacer('No hace falta pedir quita: si se liquidara con una quita de activos de hasta 20 %, los acreedores cobran todo. La negociación con Corteva no es de quita sino de plazo y tasa (Z41), y vale sólo si el plan corre: sin plan la probabilidad de default con el valor en marcha es casi 100 %.')}`,
      despues: () => barras($('#ns-g15'), [['Balance (activo contable)', m.contable], ['Valor en marcha hoy', m.marcha], ['Valor con el plan', m.plan]].map(([n, x], i) => ({ n, v: x.pd, color: i === 2 ? VERDE : AZUL, op: `DD = [ln(${nf(x.V, 2)} / ${nf(m.D, 2)}) + (r − σ²/2)] / σ = ${nf(x.dd, 3)}; PD = N(−DD) = ${P(x.pd)}` })), { fmt: v => P(v, 0) }) };
  };
  R[16] = c => ({ html: `${porque('Una empresa en crisis sale vendiendo lo que no rinde. En DESAB los bienes de uso son el 7 % del capital: la salida está en el stock y en los deudores.')}
      ${graf('ns-g16', 'Dónde está el capital de DESAB', 'M USD, promedio de 12 meses a ' + 'oct-26', 'pentagono/datos/serie.json; capital que liberan las palancas de stock y cobro', 260)}
      ${tabla(['Tipo de bien', 'Bienes', 'Origen (M USD)', 'Residual (M USD)', 'Amortizados', 'Destino'], c.bienes.slice(0, 8).map(b => [esc(b.tipo), nf(b.n, 0), nf(b.origen, 2), nf(b.residual, 2), nf(b.amortizados, 0), esc(b.destino)]), [1, 2, 3, 4])}
      ${hacer(`Liberar ${M(c.liberable, 1)} de stock y deudores con el plan; de los bienes de uso, vender los rodados amortizados sin uso y evaluar vender y alquilar los inmuebles sólo si el alquiler cuesta menos que el Ku sobre su valor de mercado.`)}`,
    despues: () => barras($('#ns-g16'), [['Deudores', c.capital.deudores], ['Stock', c.capital.stock], ['Bienes de uso', c.capital.bienes_uso], ['Liberable con el plan', c.liberable]].map(([n, v], i) => ({ n, v, color: i === 3 ? VERDE : AZUL, op: i === 3 ? 'stock al cuartil favorable 7,8 M + plan de cobro 7,7 M' : 'saldo promedio de 12 meses' })), { fmt: v => M(v, 1) }) });
  R[17] = c => ({ html: `${porque(`¿Los días de cobro avisan antes de que caiga el EVA? Se correlaciona el cambio de 12 meses de los días de cobro con el cambio del EVA repetible 0 a 18 meses después. La señal es negativa desde los ${c.desde.rezago} meses y llega a ${nf(c.mejor.corr, 2)} a los ${c.mejor.rezago}: avisa, pero débil. El Z″ (${nf(c.z.ej26, 2)}) está sobre su percentil 10 (${nf(c.z.p10, 2)}) y no avisa.`)}
      ${graf('ns-g17', 'Correlación entre la cobranza de hoy y el EVA de mañana', 'correlación de Δ12 días de cobro con Δ12 EVA repetible, según los meses de anticipación', 'pentagono/datos/serie.json (2013–2026)', 260)}
      ${hacer(`Alerta combinada: encender cuando los días de cobro suban más de 10 en 12 meses (hoy ${sg(c.d_cobro_12)}${nf(Math.abs(c.d_cobro_12), 0)}) o el Z″ repetible baje de 4,81, y revisar el plan con el Directorio. Es la alerta que propone el manual.`)}`,
    despues: () => barras($('#ns-g17'), c.rezagos.map(l => ({ n: l.rezago + ' m', v: l.corr, color: l.corr <= -0.12 ? AZUL : AZUL3, op: `corr(Δ12 cobro_t, Δ12 EVA rep_t+${l.rezago}) con ${l.n} meses` })), { fmt: v => nf(v, 2) }) });
  R[18] = c => ({ html: `<ul class="ns-causas">${c.hechos.map(h => `<li>${esc(h)}</li>`).join('')}</ul>${hacer('Toda pregunta de la Dirección pasa por el motor de reglas: el modelo de lenguaje traduce la pregunta a una consulta formal, el motor calcula con las 29 reglas y el verificador rechaza cualquier cifra que no salió del cálculo. Abrí «Motor de reglas (Logic-LM)» para ver doce consultas resueltas de punta a punta.')}` });
  R[19] = c => ({ html: `${tabla(['Vértice', 'Regla', 'Umbral', 'Estado', 'Responde'], (c.alertas || []).map(a => [esc(a.indicador), esc(a.alerta), esc(a.umbral), a.activa ? '<span class="ns-no">Encendida</span>' : '<span class="ns-si">Apagada</span>', esc(a.responde)]))}${hacer('Abrir la Dirección cada lunes con la portada: reglas encendidas, plan sugerido (el óptimo de la búsqueda) y la decisión que pide la primera alerta.')}` });
  R[20] = c => ({ html: `${tabla(['Nivel', 'Cuándo (con el patrimonio de DESAB)', 'Ejemplos en DESAB', 'Qué queda registrado'], c.matriz.map(m => [`<b>${esc(m.decide)}</b>`, esc(m.umbral || ''), esc(m.que), esc(m.audita)]))}${hacer('Aprobar esta matriz en el Directorio y activar la regla del dominio: fuera del rango con que se entrenó, ningún modelo decide (el motor de reglas ya rechaza un aumento de precio de 25 %).')}` });
  R[21] = c => ({ html: `${tabla(['Etapa', 'Entregable del libro', 'En DESAB', 'Estado'], c.plan90.map(p => [`<b>${esc(p.etapa)}</b>`, esc(p.entregable), esc(p.desab), p.estado === 'hecho' ? '<span class="ns-si">Hecho</span>' : p.estado === 'pendiente' ? '<span class="ns-no">Pendiente</span>' : 'En curso']))}${hacer('Para llegar al nivel 5: que cada dueño firme su regla (etapa 2), medir la cartera vencida a 90 días y la respuesta al precio por segmento con su ficha y su dominio (etapa 4), y aprobar la matriz de autonomía con el calendario de revisión de modelos (etapa 6).')}` });
  R[22] = c => ({ html: `${tabla(['', 'Principio', 'La prueba en DESAB', 'Pantalla'], c.principios.map(p => [p.n, `<b>${esc(p.p)}</b>`, esc(p.evidencia), `<a href="#/${p.ruta}">abrir →</a>`]))}` });

  // ---------------------------------------------------------------- drill al libro (RAG)
  function drillRag(ctx, c) {
    ctx.D.abrir(`Capítulo ${c.cap} · ${c.titulo}`, async el => {
      const r = await ctx.api('/api/pentagono/rag?' + new URLSearchParams({ q: c.rag, k: 8 }));
      const res = (r.resultados || []);
      el.innerHTML = `<div class="ns" style="max-width:none"><div class="ns-kick"><i></i>El concepto en el libro</div>
        <h2 style="font:400 24px/1.2 var(--serif);margin:4px 0">${esc(c.titulo)}</h2>
        <p class="libro" style="font:italic 15px/1.5 var(--serif);color:var(--tinta2)">${esc(c.concepto)}</p>
        <p class="valor" style="font-size:12.5px">Parte ${c.parte} · ${esc(PARTES[c.parte])} · Capítulo ${c.cap}. Biblioteca RAG de lectura obligada: el libro es el DOC 3113 «Finanzas Neurosimbólicas» (JPR). Libro completo indexado: una página por capítulo (este capítulo es la pág. ${c.cap + 1}). La aplicación a DESAB usa datos de la app; los casos del libro son de laboratorio.</p>
        <h3 style="font:700 12px var(--sans);text-transform:uppercase;letter-spacing:.07em;margin:14px 0 2px">Pasajes de la biblioteca · búsqueda «${esc(c.rag)}»</h3>
        ${res.length ? res.map(x => `<div class="ns-rag"><div class="h">${esc(x.titulo)} — ${esc(x.autor)} · DOC ${x.doc_id}, pág. ${x.pagina}</div><div class="x">${esc(x.extracto)}</div></div>`).join('') : `<p>${esc(r.nota || 'Sin pasajes.')}</p>`}
        <div class="ns-acc">${(c.pantalla || []).map(([rr, t]) => `<a class="ns-btn" href="#/${rr}">Ver en la app: ${esc(t)} →</a>`).join('')}</div></div>`;
      $$('a', el).forEach(a => a.addEventListener('click', () => ctx.D.cerrar()));
    });
  }

  // ---------------------------------------------------------------- vista
  async function vista(app, ctx) {
    estilos(); charts.splice(0).forEach(c => { try { c.dispose(); } catch (e) { /* */ } });
    app.innerHTML = `<div class="cargando">Recorriendo 118 mil planes y los 22 capítulos…</div>`;
    const d = await ctx.cache('ns', () => ctx.api('/api/pentagono/neurosimbolica'));
    const C = d.capitulos, o = d.oficiales, b = C[0].busqueda;
    const porParte = {}; C.forEach(c => (porParte[c.parte] = porParte[c.parte] || []).push(c));
    const R1 = C[0];
    app.innerHTML = `<div class="ns">
      <div class="ns-kick"><i></i>4 · Qué prescribimos · Finanzas neurosimbólicas · ${esc(d.mes)}</div>
      <h1>DESAB destruye ${M(Math.abs(o.eva_12m))} por año; de ${nf(b.n, 0)} planes, el mejor que respeta las reglas lo vuelve positivo</h1>
      <p class="baj">El libro de JPR aplicado capítulo por capítulo: el ROIC repetible de EJ26 es ${P(o.roic_rep_ej26, 2)} (margen ${P(o.margen_rep_ej26, 2)} × rotación ${nf(o.rotacion_ej26, 2)}) contra un WACC efectivo de ${P(o.wacc_ej26, 2)}. La búsqueda con reglas lleva el EVA repetible esperado de ${Ms(b.base)} a ${Ms(b.optimo.eva)} por año.</p>
      <div class="firma">Equipo JPR · ${new Date(d.generado).toLocaleDateString('es-AR', { day: 'numeric', month: 'long', year: 'numeric' })}</div>
      <div class="ns-cifras">
        <div class="ns-cifra"><div class="n">EVA, 12 meses a ${esc(o.mes)}</div><div class="v">${M(o.eva_12m)}</div><div class="d">repetible ${M(o.eva_rep_12m)}; lo demás, la macro</div></div>
        <div class="ns-cifra"><div class="n">Spread repetible EJ26</div><div class="v">${pp(o.roic_rep_ej26 - o.wacc_ej26)}</div><div class="d">ROIC ${P(o.roic_rep_ej26, 2)} − WACC ${P(o.wacc_ej26, 2)}</div></div>
        <div class="ns-cifra"><div class="n">Planes que cumplen las reglas</div><div class="v">${nf(b.n_ok, 0)}</div><div class="d">de ${nf(b.n, 0)} recorridos</div></div>
        <div class="ns-cifra"><div class="n">EVA repetible con el óptimo</div><div class="v esp">${Ms(b.optimo.eva)}</div><div class="d">esperado por año, con probabilidad de ejecución</div></div></div>
      <div class="ns-rec"><b class="t">Cómo leerlo</b>Cada capítulo abre con su conclusión sobre DESAB, dice qué valor compone, muestra por qué con un gráfico (pasá el cursor: cada marca trae la cuenta) y termina en qué hacer. «El concepto en el libro» abre los pasajes del RAG de lectura obligada; «Ver en la app», la pantalla de origen. Recorrido del Directorio: capítulo 1, partes IV y V y parte VII. Recorrido del director financiero: partes I, II, III y VI.
        <br><span style="font-size:13px;color:var(--gris)">${esc(d.libro.nota)}</span></div>
      <div class="ns-kick" style="margin-top:22px"><i></i>Índice · del paradigma a la decisión, del crecimiento al rescate</div>
      <div class="ns-indice">${['I', 'II', 'III', 'IV', 'V', 'VI', 'VII'].map(p => `<div><div class="ns-parte">Parte ${p} · ${esc(PARTES[p])}</div>${(porParte[p] || []).map(c => `<a class="ns-ix" data-cap="${c.cap}"><span class="nn">${c.cap}</span><span><span class="tt">${esc(c.titulo)}</span><div class="cc">${esc(c.titular)}</div></span></a>`).join('')}</div>`).join('')}</div>
      ${C.map(c => { const r = R[c.cap] ? R[c.cap](c, d) : { html: '' }; c._r = r; return `<section class="ns-cap" id="ns-c${c.cap}">${cabCap(c)}${r.html}${acciones(c)}</section>`; }).join('')}
      <div class="ns-rec" style="margin-top:36px"><b class="t">Fuentes</b>${Object.values(d.fuentes).map(esc).join(' · ')}. Libro: «Finanzas Neurosimbólicas», Juan Pablo Rossi (RAG de lectura obligada, DOC 3113). Cálculo: pentagono/neurosimbolica.py, ${esc(d.generado)}.</div>
    </div>`;
    for (const c of C) { try { if (c._r && c._r.despues) await c._r.despues(ctx); } catch (e) { console.error('cap', c.cap, e); } }
    $$('.ns-ix').forEach(a => a.onclick = () => { const el = $('#ns-c' + a.dataset.cap); if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' }); });
    $$('[data-rag]').forEach(bt => bt.onclick = () => drillRag(ctx, C.find(c => String(c.cap) === bt.dataset.rag)));
    window.addEventListener('resize', () => charts.forEach(c => c.resize()));
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['neurosimbolica', 'Finanzas neurosimbólicas', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Finanzas neurosimbólicas', [['neurosimbolica', 'El libro aplicado a DESAB']]]);
})();
