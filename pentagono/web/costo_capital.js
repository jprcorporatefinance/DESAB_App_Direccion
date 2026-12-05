/* Tablero de la Dirección · Costo de capital y por qué rinde poco el capital (29/11/2026, pedido de JPR tras la observación del Directorio).
   Nivel 1 (Dirección): qué tasa se compara con qué, el puente entre el costo efectivo y el Ku de Damodaran, lo que el mercado le cobra a DESAB,
   por qué subsiste con EVA negativo y la vara del sector. Nivel 2: por unidad de negocio, causa por causa, con palancas y presupuesto.
   Datos: GET /api/pentagono/costo-capital (pentagono/costo_capital.py). Registro: RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const AZUL = '#1F4E79', AZUL2 = '#4F7AA8', AZUL3 = '#9DB4CC', VERDE = '#2B8A3E', NEG = '#9B2335', GRIS = '#8C8C8C', TINTA = '#121212', GRILLA = '#E6E3DD';
  const nf = (v, d = 2) => v == null || !isFinite(v) ? '–' : Number(v).toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const sg = v => v > 0 ? '+' : v < 0 ? '−' : '';
  const P = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) * 100, d) + ' %';
  const pp = (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v) * 100, d) + ' pp';
  const M = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v), d) + ' M';
  const Ms = (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v), d) + ' M';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const charts = [];
  const tip = { backgroundColor: '#fff', borderColor: TINTA, borderWidth: 1, extraCssText: 'border-radius:0;max-width:420px;white-space:normal', textStyle: { color: TINTA, fontSize: 12 } };
  const ejeCat = d => ({ type: 'category', data: d, axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { color: '#3D3D3D', fontSize: 11, interval: 0, width: 110, overflow: 'break' } });
  const ejeVal = f => ({ type: 'value', axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { color: '#3D3D3D', fontSize: 11, formatter: f } });
  const chart = (el, opt) => { const c = echarts.init(el, null, { renderer: 'svg' }); c.setOption(Object.assign({ animation: false }, opt)); charts.push(c); return c; };

  function estilos() {
    if ($('#cc-est')) return;
    const s = document.createElement('style'); s.id = 'cc-est';
    s.textContent = `
.cc{max-width:1120px}
.cc-kick{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.09em;color:var(--tinta2);display:flex;align-items:center;gap:8px;margin:0 0 6px}
.cc-kick i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.cc h1{font:400 42px/1.08 var(--serif);letter-spacing:-.02em;margin:4px 0 10px;max-width:1040px}
.cc .baj{font:italic 19px/1.45 var(--serif);color:var(--tinta2);margin:0 0 8px;max-width:940px}
.cc .firma{font:600 11.5px var(--sans);color:var(--gris);text-transform:uppercase;letter-spacing:.07em;margin:6px 0 18px}
.cc-cifras{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:14px 0 18px}
.cc-cifra{padding:12px 16px 12px 0}.cc-cifra+.cc-cifra{padding-left:16px;border-left:1px solid var(--grilla)}
.cc-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.cc-cifra .v{font:400 32px/1.15 var(--serif);color:${AZUL};margin:4px 0}.cc-cifra.esp .v{color:${VERDE}}.cc-cifra.mal .v{color:${NEG}}.cc-cifra .d{font-size:12.5px;color:var(--tinta2)}
@media(max-width:900px){.cc-cifras{grid-template-columns:1fr 1fr}.cc-cifra:nth-child(3){padding-left:0;border-left:0}.cc h1{font-size:30px}}
.cc-sec{border-top:2px solid var(--tinta);margin-top:40px;padding-top:8px;scroll-margin-top:90px}
.cc-sec h2{font:400 28px/1.18 var(--serif);margin:4px 0 6px;max-width:1040px}
.cc-p{font:16px/1.6 var(--serif);max-width:860px;margin:8px 0}
.cc-porque{font:15px/1.55 var(--serif);max-width:950px;margin:10px 0 6px}
.cc-porque b{font-family:var(--sans);font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-right:6px}
.cc-graf{position:relative;border-top:1px solid var(--tinta);padding-top:10px;margin:12px 0 6px}
.cc-graf:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.cc-graf h3{font:700 15px var(--sans);margin:4px 0 2px}.cc-graf .sub{font-size:12.5px;color:var(--gris);margin:0 0 6px}
.cc-graf .lz{width:100%;height:320px}.cc-graf .fte{font-size:11.5px;color:var(--gris);margin-top:4px}
.cc-tab{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
.cc-tab th{text-align:left;font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--tinta2);border-bottom:1px solid var(--tinta);padding:6px 10px 6px 0;vertical-align:bottom}
.cc-tab td{border-bottom:1px solid var(--grilla);padding:7px 10px 7px 0;vertical-align:top;line-height:1.4}.cc-tab td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.cc-tab tr.dest td{border-top:2px solid ${VERDE};font-weight:600}.cc-tab tr.mal td:first-child{color:${NEG}}
.cc-tab tr.clic{cursor:pointer}.cc-tab tr.clic:hover td{background:#F7F5F0}
.cc-dos{display:grid;grid-template-columns:1fr 1fr;gap:28px}@media(max-width:900px){.cc-dos{grid-template-columns:1fr}}
.cc-rec{border-top:2px solid var(--tinta);border-bottom:1px solid var(--grilla);padding:10px 0;margin:12px 0;font:15.5px/1.55 var(--serif);max-width:960px}
.cc-rec.esp{border-top-color:${VERDE}}.cc-rec.mal{border-top-color:${NEG}}
.cc-rec b.t{display:block;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-bottom:4px}
.cc-uni{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}.cc-uni button{border:1px solid var(--grilla);background:transparent;font:600 12px var(--sans);padding:5px 12px;cursor:pointer}
.cc-uni button.on{border-color:var(--tinta);background:var(--tinta);color:#fff}
.cc-pal li{border-top:1px solid var(--grilla);padding:6px 0;list-style:none;font:14.5px/1.45 var(--serif)}.cc-pal{padding:0;margin:6px 0}
.cc-pal li b{font-family:var(--sans);font-size:12.5px;color:${VERDE}}
.cc-mini{font-size:12px;color:var(--gris)}
`;
    document.head.appendChild(s);
  }
  const graf = (id, t, sub, fte, alto = 320) => `<div class="cc-graf"><h3>${esc(t)}</h3><p class="sub">${esc(sub)}</p><div class="lz" id="${id}" style="height:${alto}px"></div><div class="fte">Fuente: ${esc(fte)}</div></div>`;
  const porque = t => `<p class="cc-porque"><b>Por qué este gráfico</b>${t}</p>`;

  function cascada(el, pasos, { fmt = v => nf(v, 2), dec = 2, marca } = {}) {
    let acc = 0; const base = [], val = [], col = [];
    pasos.forEach(p => {
      if (p.total) { base.push(Math.min(0, p.valor)); val.push(Math.abs(p.valor)); col.push(p.color || (p.especial ? VERDE : p.valor < 0 ? NEG : AZUL)); acc = p.valor; }
      else { const a = acc, b = acc + p.valor; base.push(Math.min(a, b)); val.push(Math.abs(p.valor)); col.push(p.valor >= 0 ? AZUL2 : NEG); acc = b; }
    });
    return chart(el, { grid: { left: 60, right: 20, top: 30, bottom: 86 },
      tooltip: { ...tip, trigger: 'item', formatter: q => { const p = pasos[q.dataIndex]; return `<b>${esc(p.nombre)}</b><br>${p.total ? fmt(p.valor) : (p.valor >= 0 ? '+' : '') + fmt(p.valor)}<div style="margin-top:4px;color:#444">${esc(p.op || '')}</div>`; } },
      xAxis: (a => (a.axisLabel.width = Math.max(48, ((el.clientWidth || 900) - 130) / pasos.length - 4), a))(ejeCat(pasos.map(p => p.corto || p.nombre))), yAxis: ejeVal(fmt),
      series: [{ type: 'bar', stack: 'c', silent: true, itemStyle: { color: 'transparent' }, data: base, tooltip: { show: false } },
        { type: 'bar', stack: 'c', barMaxWidth: 54, data: val.map((v, i) => ({ value: v, itemStyle: { color: col[i] } })),
          label: { show: true, position: 'top', fontSize: 11, color: TINTA, formatter: q => { const p = pasos[q.dataIndex]; return p.total ? fmt(p.valor) : (p.valor >= 0 ? '+' : '') + fmt(p.valor); } },
          markLine: marca ? { silent: true, symbol: 'none', lineStyle: { color: VERDE, type: 'dashed', width: 1.5 }, label: { show: false }, data: [{ yAxis: marca.y }] } : undefined }] });
  }

  // ------------------------------------------------------------------ vista
  async function vista(app, ctx) {
    estilos(); charts.splice(0).forEach(c => { try { c.dispose(); } catch (e) { /* */ } });
    app.innerHTML = '<div class="cargando">Calculando el costo de capital con un solo juego de parámetros…</div>';
    let D;
    try { D = await ctx.cache('costo-capital', () => ctx.api('/api/pentagono/costo-capital')); } catch (e) { app.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message || e)}</div>`; return; }
    const E = {}; D.escenarios.forEach(x => E[x.id] = x);
    const rec = D.recomendada, R = D.roic, K = D.K_ej26, C = D.crecimiento;
    const evaRec26 = (R.rep_ej26 - rec) * K, eva12 = (R.rep_12m - rec) * R.K_12m;
    const ult = D.subsiste[D.subsiste.length - 1];
    const mes = D.mes_12m;

    app.innerHTML = `<div class="cc">
      <div class="cc-kick"><i></i>2 · Por qué pasó · Causas y negocios · Costo de capital</div>
      <h1>El capital de DESAB cuesta ${P(rec, 1)}, no 17,7 %: rinde ${P(R.rep_ej26, 1)} y le faltan ${nf((rec - R.rep_ej26) * 100, 1)} puntos para crear valor</h1>
      <p class="baj">Con un solo juego de parámetros, las tasas dejan de contradecirse: cada una responde una pregunta distinta. El ROIC del período se mide contra el WACC devengado (${P(E.oficial.tasa)} en EJ26); el RONIC y toda decisión, contra el WACC marginal de hoy (${P(rec)}, el mismo de #/capital-empleado; rango ${P(E.unif_sin.tasa, 1)} a ${P(E.dueno.tasa, 1)}); el ${P(E.ku.tasa)} sólo sirve para valuar la empresa entera.</p>
      <div class="firma">Equipo JPR · cifras EJ26 y 12 meses a ${esc(mes)} · propuesta del 29/11/2026, a aprobar</div>
      <div class="cc-cifras">
        <div class="cc-cifra esp"><div class="n">WACC marginal (para decidir)</div><div class="v">${P(rec)}</div><div class="d">costo del capital empleado, estructura real; rango ${P(E.unif_sin.tasa, 1)}–${P(E.dueno.tasa, 1)}</div></div>
        <div class="cc-cifra"><div class="n">ROIC repetible</div><div class="v">${P(R.rep_ej26)}</div><div class="d">EJ26; en 12 meses a ${esc(mes)}: ${P(R.rep_12m)}</div></div>
        <div class="cc-cifra mal"><div class="n">EVA repetible al WACC marginal</div><div class="v">${M(evaRec26)}</div><div class="d">EJ26 = (${P(R.rep_ej26)} − ${P(rec)}) × ${nf(K, 1)} M; 12 meses: ${M(eva12)}</div></div>
        <div class="cc-cifra"><div class="n">Ku de mercado</div><div class="v">${P(E.ku.tasa)}</div><div class="d">sólo para valuar (APV), nunca como vara del ROIC</div></div>
      </div>
      <div class="cc-rec esp"><b class="t">La respuesta, en tres líneas</b>
        1. <b>Contra el ROIC del período</b> se compara el WACC devengado, con las tasas que efectivamente se pagaron (${P(E.oficial.tasa)} en EJ26). <b>Contra el RONIC y cada decisión</b>, el WACC marginal: lo que cuesta hoy el próximo dólar (${P(rec)}: patrimonio a Ke de hoy, bancos y proveedores a lo que cobran hoy, con la estructura del último cierre). La «vara» de 5,79 % del 29/11 quedó retirada el 01/12/2026: volvía a sumar como fuente gratis a los proveedores sin costo, que el capital empleado ya resta.<br>
        2. <b>El 8 % intuitivo</b> es el techo razonable del rango (${P(E.dueno.tasa)}): exige al patrimonio lo que exigiría un dueño con todo su capital en DESAB e imputa costo al crédito gratuito.<br>
        3. <b>El 17–22 %</b> es el Ku: el costo de los activos si los pagaran sólo los dueños. Sirve para valuar con APV, sumando aparte el subsidio de los proveedores. Usarlo como vara del ROIC rechaza todo, porque ignora que el ${P(D.pesos_ej26.prov_interes + D.pesos_ej26.prov_sin_costo, 0)} del capital lo ponen los proveedores a ${P(D.parametros.i_prov.valor, 1)} o gratis.</div>

      <div class="cc-sec" id="cc-tres"><div class="cc-kick"><i></i>Tres preguntas, tres tasas</div>
        <h2>Cada tasa responde una pregunta: confundirlas es lo que dispersa el resultado</h2>
        ${porque('Las barras ordenan todas las tasas de la menor a la mayor. En verde, el rango que se compara con el ROIC; en gris, la vara de un proyecto financiado sólo por dueños y bancos; en rojo oscuro, las tasas de valuación. Pasá el cursor para ver cómo se arma cada una.')}
        ${graf('cc-g-tasas', 'Costo de capital según la pregunta', 'tasa anual en USD · parámetros únicos medidos el 25/11/2026 · estructura de capital EJ26', 'pentagono/costo_capital.py sobre el grafo de conocimiento y la medición de fuentes (Clarion)', 360)}
        <table class="cc-tab"><thead><tr><th>Tasa</th><th class="n">Valor</th><th>Pregunta que responde</th><th>Se compara con</th><th>Cómo se arma</th><th>Estado</th></tr></thead>
          <tbody>${D.escenarios.map(x => `<tr class="${x.id === 'recomendada' ? 'dest' : ''}"><td>${esc(x.nombre)}</td><td class="n">${P(x.tasa)}</td><td>${esc(x.pregunta)}</td><td>${esc(x.compara)}</td><td class="cc-mini">${esc(x.como)}</td><td class="cc-mini">${esc(x.estado)}</td></tr>`).join('')}</tbody></table>
      </div>

      <div class="cc-sec" id="cc-puente"><div class="cc-kick"><i></i>Conciliación</div>
        <h2>De ${P(E.anterior.tasa)} a ${P(E.dam.tasa)}: el salto grande no es de mercado, es dejar de contar a los proveedores</h2>
        ${porque('El puente suma, paso a paso, lo que agrega cada decisión de método. Los dos primeros pasos son la unificación de parámetros y las primas de la regla JPR. Después vienen las pruebas de estrés hasta el techo de 8 %. El salto a 17,72 % aparece cuando se supone que los activos los pagan sólo los dueños.')}
        ${graf('cc-g-puente', 'Puente entre las tasas', 'puntos porcentuales por paso · tasa anual en USD · EJ26 · línea verde punteada: ROIC repetible EJ26 (' + P(R.rep_ej26, 1) + '); toda tasa sobre la línea queda por encima del ROIC del negocio', 'pentagono/costo_capital.py', 400)}
      </div>

      <div class="cc-sec" id="cc-mercado"><div class="cc-kick"><i></i>Validación de mercado</div>
        <h2>El mercado le presta a DESAB a 6–9 %; el WACC marginal de ${P(rec, 1)} está anclado en esos precios</h2>
        ${porque('Lo observado son precios reales: los préstamos vigentes y los planes de proveedores, comparando precio financiado contra contado. Las referencias son el bono del Tesoro de EE. UU. y el soberano argentino. El Ke es modelo y se ubica, como corresponde, sobre el soberano.')}
        ${graf('cc-g-mercado', 'Lo que cuesta cada fuente', 'tasa anual en USD · azul: observado en Clarion · gris: referencia de mercado · verde: modelo (Ke)', 'financiamiento/datos/costo_financiamiento.json; grafo de conocimiento', 340)}
      </div>

      <div class="cc-sec" id="cc-sens"><div class="cc-kick"><i></i>Qué implica cada tasa</div>
        <h2>Con la tasa correcta (WACC marginal), DESAB está a ${M(-evaRec26, 1)} de crear valor; con el Ku parecería un negocio sin arreglo (${M((R.rep_ej26 - E.ku.tasa) * K, 1)})</h2>
        ${porque('La línea es el EVA repetible de EJ26 según la tasa que se use: (ROIC repetible − tasa) × capital. Las marcas muestran dónde cae cada tasa. El corte con el cero es el ROIC repetible: cualquier tasa por debajo dice que el negocio crea valor.')}
        ${graf('cc-g-sens', 'EVA repetible según la tasa', 'M USD por año · EJ26 y 12 meses a ' + mes, 'roic_descompuesto.json; unidades de negocio (12 meses)', 340)}
        <table class="cc-tab"><thead><tr><th>Medida</th><th>Se compara con</th><th>Por qué</th><th>Qué pasa si se usa otra</th></tr></thead><tbody>
          <tr class="dest"><td>ROIC (capital empleado bruto, como lo mide la app)</td><td>${P(rec)}</td><td>el denominador incluye lo que financian los proveedores: la tasa tiene que incluir su costo</td><td>con el Ku, se cobra 17,7 % sobre plata que cuesta 0–6 %: todo da destrucción de valor</td></tr>
          <tr class="dest"><td>RONIC del crecimiento (capital nuevo con la misma mezcla)</td><td>${P(rec)}</td><td>el crecimiento del capital de trabajo se financia como hoy: ${P(C.d_prov / C.dK, 0)} lo pusieron los proveedores</td><td>con el Ku, ningún aumento de ventas pasaría la prueba</td></tr>
          <tr><td>TIR de un proyecto pagado por dueños y bancos (planta, sociedad en China)</td><td>${P(E.inversor.tasa)}</td><td>ese proyecto no trae financiación de proveedores</td><td>con ${P(rec, 1)}, se aprobarían proyectos con ROIC debajo del costo del capital propio</td></tr>
          <tr><td>Valor de la empresa entera (APV)</td><td>${P(E.ku.tasa)} + subsidio de proveedores aparte</td><td>un comprador exige el riesgo del activo; el crédito barato se valúa por separado</td><td>con ${P(rec, 1)} se inflaría el valor; sin sumar el subsidio, se lo subestimaría</td></tr>
        </tbody></table>
        <div class="cc-rec"><b class="t">RONIC de los últimos tres años</b>${R.ronic.slice(-4).map(r => `EJ${String(r.ej).slice(2)}: ${r.ronic == null ? '–' : P(r.ronic, 1)} (ΔNOPAT repetible ${Ms(r.dNOPAT_rep)} ÷ Δcapital ${Ms(r.dK)})`).join(' · ')}. Contra el WACC marginal de ${P(rec, 1)}, el capital agregado en los últimos dos ejercicios no la pagó.</div>
      </div>

      <div class="cc-sec" id="cc-subsiste"><div class="cc-kick"><i></i>¿Por qué subsiste con EVA negativo?</div>
        <h2>EVA negativo no es pérdida: DESAB gana plata todos los años, pero ${P(C.macro_acum / C.nopat_acum, 0)} vino de la macro y el crecimiento lo financiaron los proveedores</h2>
        ${porque('Las barras apilan la ganancia operativa repetible (azul) y la que vino de la macro: licuación, remedición, tenencia (gris). La línea es lo que cuesta el capital al WACC marginal. Cuando la barra azul queda debajo de la línea, el ROIC está por debajo del costo del capital aunque haya utilidad.')}
        ${graf('cc-g-subsiste', 'Ganancia operativa contra costo del capital', 'M USD por ejercicio · NOPAT repetible + rentas de la macro contra WACC marginal × capital', 'roic_descompuesto.json', 360)}
        <div class="cc-dos">
          <div>${graf('cc-g-fin', 'Quién financió el crecimiento del capital', `M USD · de EJ${String(C.desde).slice(2)} a EJ${String(C.hasta).slice(2)}`, 'roic_descompuesto.json (fuentes del capital)', 300)}</div>
          <div class="cc-rec" style="margin-top:22px"><b class="t">Cómo se lee</b>
            <p class="cc-p" style="margin:0 0 8px"><b>Subsiste</b> porque la ganancia contable fue positiva ${C.anios_nopat_pos} de ${C.n} ejercicios (${M(C.nopat_acum, 1)} acumulados) y porque los proveedores pusieron ${M(C.d_prov, 1)} de los ${M(C.dK, 1)} que creció el capital, casi gratis.</p>
            <p class="cc-p" style="margin:0 0 8px"><b>Pero</b> el negocio repetible ganó ${M(C.nopat_rep_acum, 1)} en ${C.n} años: al WACC marginal de hoy (${P(C.tasa_acum)}) aplicado a todos los años, un EVA repetible acumulado de ${M(C.eva_rep_acum, 1)}; el EVA total a esa misma tasa (${Ms(C.eva_acum, 1)}) es positivo sólo por la macro. ${C.eva_acum_oficial != null ? `<span style="color:#666">La serie oficial, con el WACC de cada ejercicio, suma ${Ms(C.eva_acum_oficial, 2)} (repetible ${Ms(C.eva_rep_acum_oficial, 2)}): la diferencia es sólo la tasa.</span>` : ''}</p>
            <p class="cc-p" style="margin:0"><b>Qué implica:</b> los dueños ganan menos de lo que ganarían con el mismo riesgo en otro lado, y la empresa depende de dos cosas que no controla: la macro y el crédito de Corteva. Cuando la macro deja de sumar, como en los 12 meses a ${esc(mes)}, aparece la pérdida de valor.</p></div>
        </div>
      </div>

      <div class="cc-sec" id="cc-vara"><div class="cc-kick"><i></i>La vara: el sector y nosotros</div>
        <h2>El sector agro apenas cubre su capital; lo que separa a DESAB no es el margen sino que necesita ${nf(D.vara.filas[1].cap_trabajo_ventas / D.vara.filas[2].cap_trabajo_ventas, 1)} veces más capital por dólar vendido</h2>
        ${porque('Se comparan las mismas medidas con reglas fijas: ROIC contra su costo, margen operativo, capital por dólar de venta y sus partes. DESAB aparece en su mejor año (EJ16) y hoy; los sectores son de Damodaran, empresas de EE. UU. Sirven como vara de forma, no de nivel.')}
        <div class="cc-dos">${graf('cc-g-vara1', 'ROIC contra su costo', 'tanto por ciento · DESAB repetible al WACC marginal; sectores con su costo de capital', 'Damodaran ene-2026; roic_descompuesto.json', 320)}${graf('cc-g-vara2', 'Capital por dólar vendido y sus partes', 'tanto por uno de las ventas · deudores, stock y proveedores', 'Damodaran ene-2026 (wcdata); roic_descompuesto.json (días ÷ 365)', 320)}</div>
        <table class="cc-tab"><thead><tr><th>Quién</th><th class="n">ROIC</th><th class="n">Su costo</th><th class="n">Margen operativo</th><th class="n">Capital ÷ ventas</th><th class="n">Deudores ÷ ventas</th><th class="n">Stock ÷ ventas</th><th class="n">Proveedores ÷ ventas</th></tr></thead>
          <tbody>${D.vara.filas.map((f, i) => `<tr class="${i < 2 ? 'dest' : ''}"><td>${esc(f.quien)}</td><td class="n">${P(f.roic, 1)}</td><td class="n">${P(f.wacc, 1)}</td><td class="n">${P(f.margen_op_dt, 1)}</td><td class="n">${P(f.cap_trabajo_ventas, 0)}</td><td class="n">${P(f.deudores_ventas, 0)}</td><td class="n">${P(f.stock_ventas, 0)}</td><td class="n">${P(f.proveedores_ventas, 0)}</td></tr>`).join('')}</tbody></table>
        <p class="cc-mini">${esc(D.vara.nota)}</p>
      </div>

      <div class="cc-sec" id="cc-unidades"><div class="cc-kick"><i></i>Por unidad de negocio</div>
        <h2>Ninguna unidad, salvo Semillas, paga ${P(rec, 1)}; en Fitosanitarios y Fertilizantes falta margen o sobran días, y en Combustibles, Servicios y Granos la estructura se come el margen</h2>
        ${porque('Cada barra es el EVA repetible de 12 meses de la unidad al WACC marginal: lo que gana sin la macro menos lo que cuesta su capital. La suma da el EVA de la empresa. Hacé clic en una barra o en un botón para abrir la unidad: sus causas, qué le falta, sus palancas y su presupuesto.')}
        ${graf('cc-g-uni', 'EVA repetible por unidad de negocio', `M USD · 12 meses a ${mes} · a ${P(rec)} (y al Ku, en gris, para ver el error)`, 'plan_valor/datos/unidades.json (Σ unidades = empresa)', 340)}
        <div class="cc-uni" id="cc-unibtn">${D.unidades.map((u, i) => `<button data-i="${i}" class="${i === 0 ? 'on' : ''}">${esc(u.nombre)}</button>`).join('')}</div>
        <div id="cc-unidet"></div>
      </div>

      <div class="cc-sec"><div class="cc-kick"><i></i>Parámetros únicos</div><h2>Una sola tabla, con su fuente, para todas las tasas de la app</h2>
        <table class="cc-tab"><thead><tr><th>Parámetro</th><th class="n">Valor</th><th>Fuente</th></tr></thead><tbody>
          ${Object.entries(D.parametros).map(([k, x]) => `<tr><td>${esc(k)}</td><td class="n">${['T', 'erp', 'rf', 'embi', 'tam', 'ili', 'kd_banco', 'i_prov', 'ke_dueno', 'r2'].includes(k) ? P(x.valor) : nf(x.valor, 4)}</td><td class="cc-mini">${esc(x.fuente)}</td></tr>`).join('')}
        </tbody></table>
        <div class="cc-rec esp"><b class="t">Qué se corrigió el 29/11/2026</b>La medición oficial del EVA usaba un Ke de ${P(D.ke.anterior)}, con βu 0,80 y R² 0,30, sin βpaís ni primas, y la valuación usaba otros parámetros. Desde hoy todas las tasas salen de esta tabla (parametros_capital.py), con la misma fórmula. El costo efectivo oficial de EJ26 pasa de ${P(E.anterior.tasa)} a ${P(E.oficial.tasa)}, con Ke ${P(D.ke.oficial)} y Rf, ERP y EMBI promedio del ejercicio. El WACC marginal de hoy es ${P(rec)}: la misma fórmula, con el mercado del último dato. El grafo ya compara el RONIC con el costo del capital empleado y no con el Ku.</div>
      </div>
    </div>`;

    // ---------- gráficos
    const zona = id => ['anterior', 'unif_sin', 'oficial', 'recomendada', 'conservadora', 'dueno'].includes(id) ? (id === 'recomendada' ? VERDE : '#6FA77A') : id === 'inversor' ? GRIS : NEG;
    const ord = [...D.escenarios].sort((a, b) => a.tasa - b.tasa);
    chart($('#cc-g-tasas'), { grid: { left: 300, right: 70, top: 30, bottom: 30 },
      tooltip: { ...tip, trigger: 'item', formatter: p => { const x = ord[p.dataIndex]; return `<b>${esc(x.nombre)}: ${P(x.tasa)}</b><br>${esc(x.pregunta)}<div style="margin-top:4px;color:#444">${esc(x.como)}</div>`; } },
      yAxis: { type: 'category', inverse: true, data: ord.map(x => x.nombre), axisTick: { show: false }, axisLine: { lineStyle: { color: TINTA } }, axisLabel: { fontSize: 11.5, color: TINTA, width: 290, overflow: 'break' } },
      xAxis: ejeVal(v => nf(v * 100, 0) + ' %'),
      series: [{ type: 'bar', barMaxWidth: 22, data: ord.map(x => ({ value: x.tasa, itemStyle: { color: zona(x.id) } })), label: { show: true, position: 'right', formatter: p => P(p.value), fontSize: 11.5, color: TINTA },
        markLine: { silent: true, symbol: 'none', data: [{ xAxis: R.rep_ej26, lineStyle: { color: AZUL, type: 'dashed' }, label: { formatter: 'ROIC repetible EJ26 ' + P(R.rep_ej26, 1), color: AZUL, fontWeight: 700, position: 'start' } }] } }] });

    const CORTO = ['Anterior', 'Tabla única', 'Oficial EJ26', 'Mercado hoy', 'WACC marginal', 'Prov. a su costo', 'Ke del dueño', 'Techo 8 %', 'Sin prov.', 'Ku', 'Ruta Dam.', 'Ku Dam.'];
    cascada($('#cc-g-puente'), D.puente.map((p, i) => ({ ...p, corto: CORTO[i], valor: p.valor, color: p.total ? (p.nombre.startsWith('Recomendada') ? VERDE : p.nombre.startsWith('Techo') ? '#6FA77A' : p.nombre.startsWith('Costo efectivo') ? GRIS : p.nombre.startsWith('Oficial') ? AZUL : NEG) : null })),
      { fmt: v => nf(v * 100, 2) + ' %', marca: { y: R.rep_ej26, t: 'ROIC repetible EJ26' } });

    const mk = D.mercado.filter(m => m.tasa != null);
    chart($('#cc-g-mercado'), { grid: { left: 330, right: 70, top: 30, bottom: 30 },
      tooltip: { ...tip, trigger: 'item', formatter: p => { const x = mk[p.dataIndex]; return `<b>${esc(x.fuente)}: ${P(x.tasa)}</b><div style="margin-top:4px;color:#444">${esc(x.detalle)}</div>`; } },
      yAxis: { type: 'category', inverse: true, data: mk.map(x => x.fuente), axisTick: { show: false }, axisLine: { lineStyle: { color: TINTA } }, axisLabel: { fontSize: 11.5, color: TINTA, width: 320, overflow: 'break' } },
      xAxis: ejeVal(v => nf(v * 100, 0) + ' %'),
      series: [{ type: 'bar', barMaxWidth: 20, data: mk.map(x => ({ value: x.tasa, itemStyle: { color: x.tipo === 'observado' ? AZUL : x.tipo === 'referencia' ? GRIS : VERDE } })), label: { show: true, position: 'right', formatter: p => P(p.value), fontSize: 11.5 },
        markLine: { silent: true, symbol: 'none', data: [{ xAxis: rec, lineStyle: { color: VERDE, type: 'dashed', width: 1.5 }, label: { formatter: 'marginal ' + P(rec, 1), color: VERDE, fontWeight: 700, position: 'start' } }] } }] });

    const S = D.sensibilidad, marcas = ['recomendada', 'dueno', 'inversor', 'ku', 'dam'].map(id => E[id]);
    chart($('#cc-g-sens'), { grid: { left: 60, right: 30, top: 40, bottom: 50 }, legend: { top: 0, right: 0, textStyle: { fontSize: 11.5 } },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => `<b>Tasa ${P(ps[0].value[0], 1)}</b>` + ps.map(p => `<br>${esc(p.seriesName)}: <b>${M(p.value[1])}</b>`).join('') + '<div style="margin-top:4px;color:#444">(ROIC repetible − tasa) × capital</div>' },
      xAxis: { type: 'value', min: 0.02, max: 0.23, axisLine: { lineStyle: { color: TINTA } }, splitLine: { show: false }, axisLabel: { formatter: v => nf(v * 100, 0) + ' %', fontSize: 11 }, name: 'tasa contra la que se mide', nameLocation: 'middle', nameGap: 30, nameTextStyle: { fontWeight: 600 } },
      yAxis: ejeVal(v => nf(v, 0) + ' M'),
      series: [{ type: 'line', name: 'EJ26', showSymbol: false, lineStyle: { width: 3, color: AZUL }, data: S.map(s => [s.tasa, s.eva_rep_ej26]),
        markLine: { silent: true, symbol: 'none', data: [{ yAxis: 0, lineStyle: { color: TINTA, width: 1 }, label: { show: false } },
          ...marcas.map(m => ({ xAxis: m.tasa, lineStyle: { color: m.id === 'recomendada' ? VERDE : m.id === 'ku' || m.id === 'dam' ? NEG : GRIS, type: 'dashed' }, label: { formatter: m.id === 'recomendada' ? 'marginal ' + P(m.tasa, 1) : m.id === 'dueno' ? '≈ 8 %' : m.id === 'ku' ? 'Ku' : m.id === 'dam' ? 'Damodaran' : m.id === 'inversor' ? 'proyectos' : 'oficial', fontSize: 10.5, color: m.id === 'recomendada' ? VERDE : '#555', position: 'insideEndTop' } }))] } },
        { type: 'line', name: '12 meses', showSymbol: false, lineStyle: { width: 2, color: AZUL3, type: 'dashed' }, data: S.map(s => [s.tasa, s.eva_rep_12m]) }] });

    const sb = D.subsiste;
    chart($('#cc-g-subsiste'), { grid: { left: 56, right: 20, top: 40, bottom: 40 }, legend: { top: 0, right: 0, textStyle: { fontSize: 11.5 } },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => { const z = sb[ps[0].dataIndex]; return `<b>EJ${String(z.ej).slice(2)}</b><br>NOPAT repetible ${M(z.nopat_rep)} + macro ${Ms(z.macro)} = ${M(z.nopat)}<br>costo del capital ${M(rec * z.K)} (${P(rec, 1)} × ${nf(z.K, 1)} M)<br>EVA repetible <b>${M(z.eva_rep)}</b> · informado ${M(z.eva)}<br>proveedores financian ${P(z.pct_prov, 0)} del capital`; } },
      xAxis: ejeCat(sb.map(z => 'EJ' + String(z.ej).slice(2))), yAxis: ejeVal(v => nf(v, 0) + ' M'),
      series: [{ type: 'bar', name: 'NOPAT repetible', stack: 'n', barMaxWidth: 34, itemStyle: { color: AZUL }, data: sb.map(z => z.nopat_rep) },
        { type: 'bar', name: 'Rentas de la macro', stack: 'n', barMaxWidth: 34, itemStyle: { color: AZUL3 }, data: sb.map(z => z.macro) },
        { type: 'line', name: 'Costo del capital (WACC marginal × capital)', symbol: 'circle', symbolSize: 6, lineStyle: { color: NEG, width: 2 }, itemStyle: { color: NEG }, data: sb.map(z => rec * z.K) }] });

    cascada($('#cc-g-fin'), [{ nombre: 'Capital EJ' + String(C.desde).slice(2), valor: D.subsiste[0].K, total: true, op: 'capital empleado' },
      { nombre: 'Proveedores', valor: C.d_prov, op: 'aumento del crédito de proveedores (con y sin interés)' }, { nombre: 'Patrimonio', valor: C.d_patrimonio, op: 'ganancias retenidas y aportes' },
      { nombre: 'Bancos', valor: C.d_banco, op: 'aumento de la deuda bancaria' }, { nombre: 'Resto', valor: C.dK - C.d_prov - C.d_patrimonio - C.d_banco, op: 'caja operativa y diferencias de medición' },
      { nombre: 'Capital EJ' + String(C.hasta).slice(2), valor: ult.K, total: true, op: 'capital empleado' }], { fmt: v => nf(v, 1) + ' M' });

    const V = D.vara.filas;
    chart($('#cc-g-vara1'), { grid: { left: 210, right: 60, top: 26, bottom: 30 }, legend: { top: 0, right: 0, textStyle: { fontSize: 11 } },
      tooltip: { ...tip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: ps => `<b>${esc(V[ps[0].dataIndex].quien)}</b>` + ps.map(p => `<br>${esc(p.seriesName)}: ${P(p.value, 1)}`).join('') + `<br>spread ${pp(V[ps[0].dataIndex].roic - V[ps[0].dataIndex].wacc, 1)}` },
      yAxis: { type: 'category', inverse: true, data: V.map(f => f.quien), axisTick: { show: false }, axisLabel: { fontSize: 11, width: 200, overflow: 'break', color: TINTA } }, xAxis: ejeVal(v => nf(v * 100, 0) + ' %'),
      series: [{ type: 'bar', name: 'ROIC', barMaxWidth: 12, data: V.map((f, i) => ({ value: f.roic, itemStyle: { color: i < 2 ? AZUL : AZUL3 } })) }, { type: 'bar', name: 'Su costo', barMaxWidth: 12, itemStyle: { color: GRIS }, data: V.map(f => f.wacc) }] });
    chart($('#cc-g-vara2'), { grid: { left: 210, right: 30, top: 26, bottom: 30 }, legend: { top: 0, right: 0, textStyle: { fontSize: 11 } },
      tooltip: { ...tip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: ps => `<b>${esc(V[ps[0].dataIndex].quien)}</b>` + ps.map(p => `<br>${esc(p.seriesName)}: ${P(p.value, 0)} de las ventas`).join('') },
      yAxis: { type: 'category', inverse: true, data: V.map(f => f.quien), axisTick: { show: false }, axisLabel: { fontSize: 11, width: 200, overflow: 'break', color: TINTA } }, xAxis: ejeVal(v => nf(v * 100, 0) + ' %'),
      series: [{ type: 'bar', name: 'Deudores', stack: 'k', barMaxWidth: 16, itemStyle: { color: AZUL }, data: V.map(f => f.deudores_ventas) }, { type: 'bar', name: 'Stock', stack: 'k', barMaxWidth: 16, itemStyle: { color: AZUL2 }, data: V.map(f => f.stock_ventas) },
        { type: 'scatter', name: 'Proveedores', symbol: 'diamond', symbolSize: 11, itemStyle: { color: NEG }, data: V.map(f => f.proveedores_ventas) }] });

    const U = D.unidades;
    const cu = chart($('#cc-g-uni'), { grid: { left: 110, right: 70, top: 30, bottom: 30 }, legend: { top: 0, right: 0, textStyle: { fontSize: 11.5 } },
      tooltip: { ...tip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: ps => { const u = U[ps[0].dataIndex]; return `<b>${esc(u.nombre)}</b><br>NOPAT repetible ${M(u.nopat_rep)} − ${P(rec, 1)} × capital ${nf(u.K, 1)} M = <b>${M(u.eva_rep_rec)}</b><br>ROIC repetible ${P(u.roic_rep, 1)} · al Ku: ${M(u.eva_rep_ku)}<br><i>clic para abrir la unidad</i>`; } },
      yAxis: { type: 'category', inverse: true, data: U.map(u => u.nombre), axisTick: { show: false }, axisLabel: { fontSize: 12, color: TINTA } }, xAxis: ejeVal(v => nf(v, 1) + ' M'),
      series: [{ type: 'bar', name: 'a la vara ' + P(rec, 1), barMaxWidth: 16, data: U.map(u => ({ value: u.eva_rep_rec, itemStyle: { color: u.eva_rep_rec >= 0 ? VERDE : NEG } })), label: { show: true, position: 'right', formatter: p => Ms(p.value), fontSize: 11 } },
        { type: 'bar', name: 'al Ku (error)', barMaxWidth: 8, itemStyle: { color: '#CFCFCF' }, data: U.map(u => u.eva_rep_ku) }] });
    const abrirU = i => { $$('#cc-unibtn button').forEach((b, k) => b.classList.toggle('on', k === i)); unidad(U[i], D, rec); };
    cu.on('click', p => abrirU(p.dataIndex));
    $$('#cc-unibtn button').forEach(b => b.onclick = () => abrirU(+b.dataset.i));
    abrirU(0);
  }

  // ------------------------------------------------------------------ nivel 2: una unidad
  const NCAUSA = { 'Margen insumos a reposición': 'Margen a reposición', 'Margen granos': 'Margen de granos', 'Servicios y bonificaciones': 'Servicios y bonificaciones', 'Estructura (TC real de EJ26)': 'Estructura', 'Financiación de proveedores': 'Financiación de proveedores' };
  const CCORTO = { 'Margen insumos a reposición': 'Margen', 'Margen granos': 'Granos', 'Servicios y bonificaciones': 'Bonif.', 'Estructura (TC real de EJ26)': 'Estructura', 'Financiación de proveedores': 'Financ.' };
  function unidad(u, D, rec) {
    const box = $('#cc-unidet');
    const peor = NCAUSA[u.peor_causa] || u.peor_causa;
    const ctas = (D.presupuesto.causa_a_cuentas[u.peor_causa] || []).flatMap(cat => (D.presupuesto.cuentas[cat] || []).slice(0, 4).map(c => ({ cat, ...c })));
    const pr = u.presupuesto || {};
    const falta = u.margen_falta;
    const cd = u.clientes_destructores;
    const rz = u.raiz || {}, mb12 = rz.venta_erp ? (rz.venta_erp + (rz.costo_erp || 0)) / rz.venta_erp : null;
    box.innerHTML = `
      <h2 style="font:400 26px/1.2 var(--serif);margin:14px 0 4px">${esc(u.nombre)}: ${u.eva_rep_rec >= 0 ? `paga su capital (${Ms(u.eva_rep_rec)})` : `le faltan ${M(-u.eva_rep_rec)} por año`}; ${falta > 0 ? `necesita ${pp(falta)} más de margen` : 'el margen alcanza'}${u.dias_faltan ? ` o ${nf(u.dias_faltan, 0)} días menos de capital` : ''}</h2>
      <div class="cc-cifras">
        <div class="cc-cifra"><div class="n">Ventas 12 meses</div><div class="v">${M(u.ventas, 1)}</div><div class="d">capital ${M(u.K, 1)} · rotación ${nf(u.rotacion, 2)} veces</div></div>
        <div class="cc-cifra ${u.roic_rep >= rec ? 'esp' : 'mal'}"><div class="n">ROIC repetible</div><div class="v">${P(u.roic_rep, 1)}</div><div class="d">contra el WACC marginal ${P(rec, 1)}</div></div>
        <div class="cc-cifra"><div class="n">Margen repetible / necesario</div><div class="v">${P(u.margen_rep, 2)}</div><div class="d">necesario ${P(u.margen_necesario, 2)} = ${P(rec, 1)} × capital ÷ ventas</div></div>
        <div class="cc-cifra"><div class="n">Margen bruto: real / presupuesto EJ27</div><div class="v">${mb12 != null ? P(mb12, 1) : '–'}</div><div class="d">${pr.margen_pct != null ? `presupuesto EJ27: ${P(pr.margen_pct, 1)} sobre ventas ${M(pr.ventas, 1)} (${pp(pr.margen_pct - (mb12 || 0), 1)})` : 'la unidad no tiene línea propia en el presupuesto'}</div></div>
      </div>
      <div class="cc-dos">
        <div>${graf('cc-g-ucausas', 'De qué está hecho su EVA repetible', 'M USD · 12 meses a ' + D.mes_12m + ' · causas repetibles → NOPAT → costo del capital → EVA', 'plan_valor/datos/unidades.json', 330)}</div>
        <div>${graf('cc-g-udias', 'Dónde está su capital', 'días de venta · deudores, stock y bienes de uso', 'plan_valor/datos/unidades.json', 330)}</div>
      </div>
      <div class="cc-rec ${u.eva_rep_rec >= 0 ? 'esp' : 'mal'}"><b class="t">Qué está fallando</b>La causa que más resta es <b>${esc(peor)}</b> (${Ms(u.causas[u.peor_causa])} por año).
        ${u.lectura ? esc(u.lectura) + ' ' : ''}${falta > 0 ? `Para pagar ${P(rec, 1)} sobre ${M(u.K, 1)} de capital, el margen repetible tiene que pasar de ${P(u.margen_rep)} a ${P(u.margen_necesario)}${u.dias_faltan ? `, o el capital bajar el equivalente a ${nf(u.dias_faltan, 0)} días de venta` : ''}.` : 'Con el margen de hoy cubre su capital: hay que protegerlo.'}
        ${cd ? ` En la unidad, ${nf(cd.n, 0)} clientes suman EVA ${M(cd.eva)} (cobran en promedio a ${nf(cd.cobro_medio, 0)} días); si cobraran a la mediana, sumarían ${Ms(cd.eva_si_cobran_a_la_mediana)}.` : ''}</div>
      <div class="cc-dos">
        <div><div class="cc-kick" style="margin-top:14px"><i></i>Palancas de la unidad (sin doble conteo: ${Ms(u.eva_palancas)})</div>
          <ul class="cc-pal">${(u.palancas || []).map(p => `<li><b>${Ms(p.eva)}</b> ${esc(p.t)}${p.caja ? ` · caja ${M(p.caja, 1)}` : ''}<br><span class="cc-mini">${esc(p.evidencia || '')}${p.riesgo ? ' · riesgo: ' + esc(p.riesgo) : ''}</span></li>`).join('') || '<li>Sin palancas propias medidas.</li>'}</ul></div>
        <div><div class="cc-kick" style="margin-top:14px"><i></i>Cuentas del presupuesto EJ27 que mueven «${esc(peor)}»</div>
          <table class="cc-tab"><thead><tr><th>Categoría</th><th>Cuenta</th><th class="n">EJ27</th></tr></thead><tbody>${ctas.map(c => `<tr><td class="cc-mini">${esc(c.cat)}</td><td>${esc(c.cuenta)}</td><td class="n">${M(c.total)}</td></tr>`).join('') || '<tr><td colspan="3">Sin cuentas asociadas.</td></tr>'}</tbody></table>
          <p class="cc-mini">Cuentas de la empresa (el presupuesto no se abre por unidad): son las líneas donde se verá el efecto de las palancas.</p></div>
      </div>
      ${(u.productos_top || []).length ? graf('cc-g-uprod', 'Productos: margen contra el mínimo que paga el capital', 'cada punto un producto · tamaño = ventas · azul EVA positivo, rojo EVA negativo después del costo de sus actividades (pedidos chicos, logística) · clic: detalle', 'composición EJ26 de la unidad (EVA por factura)', 360) : ''}`;

    const pasos = Object.entries(u.causas).filter(([, x]) => Math.abs(x) > 0.0005).map(([k, x]) => ({ nombre: NCAUSA[k] || k, corto: CCORTO[k] || k, valor: x, op: k }));
    pasos.push({ nombre: 'NOPAT repetible', corto: 'NOPAT', valor: u.nopat_rep, total: true, op: 'suma de las causas repetibles' });
    pasos.push({ nombre: 'Costo del capital', corto: 'Capital', valor: -rec * u.K, op: `${P(rec, 2)} × capital ${nf(u.K, 2)} M` });
    pasos.push({ nombre: 'EVA repetible', corto: 'EVA', valor: u.eva_rep_rec, total: true, especial: u.eva_rep_rec >= 0, op: 'NOPAT repetible − costo del capital' });
    cascada($('#cc-g-ucausas'), pasos, { fmt: v => nf(v, 2) + ' M' });
    const d = u.dias || {}, dd = [['Deudores', d.deudores], ['Stock', d.inventario], ['Bienes de uso', d.bienes_uso], ['Caja operativa', d.caja_op]].filter(x => x[1] != null);
    const sectorD = { Deudores: 365 * 0.1283, Stock: 365 * 0.1667 };
    chart($('#cc-g-udias'), { grid: { left: 60, right: 20, top: 30, bottom: 40 }, legend: { top: 0, right: 0, textStyle: { fontSize: 11 } },
      tooltip: { ...tip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: ps => `<b>${esc(dd[ps[0].dataIndex][0])}</b>` + ps.map(p => `<br>${esc(p.seriesName)}: ${nf(p.value, 0)} días`).join('') + (u.dias_faltan ? `<div style="margin-top:4px;color:#444">cada día de venta = ${M(u.ventas / 365, 3)} de capital</div>` : '') },
      xAxis: ejeCat(dd.map(x => x[0])), yAxis: ejeVal(v => nf(v, 0) + ' d'),
      series: [{ type: 'bar', name: esc(u.nombre), barMaxWidth: 34, itemStyle: { color: AZUL }, data: dd.map(x => x[1]), label: { show: true, position: 'top', formatter: p => nf(p.value, 0) + ' d', fontSize: 11 } },
        { type: 'bar', name: 'Distribuidores EE. UU. (Damodaran)', barMaxWidth: 34, itemStyle: { color: '#CFCFCF' }, data: dd.map(x => sectorD[x[0]] ?? null) }] });
    if ((u.productos_top || []).length) {
      const pt = u.productos_top;
      const c = chart($('#cc-g-uprod'), { grid: { left: 60, right: 30, top: 20, bottom: 50 },
        tooltip: { ...tip, trigger: 'item', formatter: p => { const x = pt[p.dataIndex]; return `<b>${esc(x.producto)}</b><br>margen ${P(x.margen_pct, 1)} contra mínimo ${P(x.m_min, 1)}<br>ventas ${M(x.ventas, 2)} · ${nf(x.clientes, 0)} clientes<br>EVA ${nf(x.eva, 1)} mil USD`; } },
        xAxis: { type: 'value', name: 'margen mínimo que paga el capital', nameLocation: 'middle', nameGap: 30, axisLabel: { formatter: v => nf(v * 100, 0) + ' %' }, splitLine: { show: false }, axisLine: { lineStyle: { color: TINTA } } },
        yAxis: { ...ejeVal(v => nf(v * 100, 0) + ' %'), name: 'margen', nameTextStyle: { color: '#555' } },
        series: [{ type: 'scatter', data: pt.map(x => ({ value: [x.m_min, x.margen_pct], symbolSize: Math.max(8, Math.sqrt(x.ventas) * 14), itemStyle: { color: x.eva >= 0 ? AZUL : NEG, opacity: 0.8 } })) }] });
      c.on('click', p => { const x = pt[p.dataIndex]; window.CTX_DRILL ? window.CTX_DRILL(x) : alert(`${x.producto}\nmargen ${P(x.margen_pct, 1)} · mínimo ${P(x.m_min, 1)} · EVA ${nf(x.eva, 1)} mil USD · ${x.clientes} clientes`); });
    }
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['costo-capital', 'Costo de capital y por qué rinde poco el capital', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-porque', 'Valor', [['costo-capital', 'Costo de capital: qué tasa y por qué rinde poco']]]);
})();
