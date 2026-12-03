/* Tablero de la Dirección · Financiar la necesidad a 0 % (29/11/2026, pedido de JPR).
   Qué fuentes sin costo tiene DESAB, cuánto dan, en qué orden y qué se contradice; con la necesidad y las palancas de la caja por unidad.
   Datos: GET /api/pentagono/financiamiento-cero (pentagono/financiamiento_cero.py). */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const AZUL = '#1F4E79', AZUL2 = '#4F7AA8', AZUL3 = '#9DB4CC', VERDE = '#2B8A3E', NEG = '#9B2335', GRIS = '#8C8C8C', TINTA = '#121212', GRILLA = '#E6E3DD', AMBAR = '#B07A1A';
  const nf = (v, d = 2) => v == null || !isFinite(v) ? '–' : Number(v).toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const sg = v => v > 0 ? '+' : v < 0 ? '−' : '';
  const P = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) * 100, d) + ' %';
  const M = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, d) + ' M';
  const Ms = (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v) / 1e6, d) + ' M';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const fmes = m => { const [y, mm] = String(m).split('-'); return ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'][+mm - 1] + '-' + y.slice(2); };
  const charts = [];
  const tip = { backgroundColor: '#fff', borderColor: TINTA, borderWidth: 1, extraCssText: 'border-radius:0;max-width:420px;white-space:normal', textStyle: { color: TINTA, fontSize: 12 } };

  function estilos() {
    if ($('#f0-est')) return;
    const s = document.createElement('style'); s.id = 'f0-est';
    s.textContent = `
.f0{max-width:1120px}
.f0-kick{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.09em;color:var(--tinta2);display:flex;align-items:center;gap:8px;margin:0 0 6px}
.f0-kick i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.f0 h1{font:400 42px/1.08 var(--serif);letter-spacing:-.02em;margin:4px 0 10px;max-width:1040px}
.f0 .baj{font:italic 19px/1.45 var(--serif);color:var(--tinta2);margin:0 0 8px;max-width:940px}
.f0 .firma{font:600 11.5px var(--sans);color:var(--gris);text-transform:uppercase;letter-spacing:.07em;margin:6px 0 18px}
.f0-sec{border-top:2px solid var(--tinta);margin-top:40px;padding-top:8px}
.f0-sec h2{font:400 28px/1.18 var(--serif);margin:4px 0 6px;max-width:1040px}
.f0-porque{font:15px/1.55 var(--serif);max-width:950px;margin:10px 0 6px}
.f0-porque b{font-family:var(--sans);font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-right:6px}
.f0-cifras{display:grid;grid-template-columns:repeat(5,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:14px 0 18px}
.f0-cifra{padding:12px 14px 12px 0}.f0-cifra+.f0-cifra{padding-left:14px;border-left:1px solid var(--grilla)}
.f0-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.f0-cifra .v{font:400 30px/1.15 var(--serif);margin:4px 0}.f0-cifra .d{font-size:12.5px;color:var(--tinta2)}
@media(max-width:900px){.f0-cifras{grid-template-columns:1fr 1fr}.f0 h1{font-size:30px}}
.f0-graf{position:relative;border-top:1px solid var(--tinta);padding-top:10px;margin:12px 0 6px}
.f0-graf:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.f0-graf h3{font:700 15px var(--sans);margin:4px 0 2px}.f0-graf .sub{font-size:12.5px;color:var(--gris);margin:0 0 6px}.f0-graf .fte{font-size:11.5px;color:var(--gris);margin-top:4px}
.f0-dos{display:grid;grid-template-columns:1fr 1fr;gap:28px}@media(max-width:900px){.f0-dos{grid-template-columns:1fr}}
.f0-tab{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
.f0-tab th{text-align:left;font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--tinta2);border-bottom:1px solid var(--tinta);padding:6px 10px 6px 0;vertical-align:bottom}
.f0-tab td{border-bottom:1px solid var(--grilla);padding:7px 10px 7px 0;vertical-align:top;line-height:1.42}.f0-tab td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.f0-rec{border-top:2px solid var(--tinta);border-bottom:1px solid var(--grilla);padding:10px 0;margin:12px 0;font:15.5px/1.55 var(--serif);max-width:960px}
.f0-rec.esp{border-top-color:${VERDE}}.f0-rec.mal{border-top-color:${NEG}}.f0-rec.av{border-top-color:${AMBAR}}
.f0-rec b.t{display:block;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-bottom:4px}
.f0-int{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:0 28px;margin:8px 0}
.f0-int div.c{border-top:1px solid var(--tinta);padding:10px 0 12px}
.f0-int h4{font:700 14.5px var(--sans);margin:0 0 6px}
.f0-int p{font:14px/1.5 var(--serif);margin:3px 0}.f0-int p b{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--tinta2);margin-right:4px}
.f0-int .r{font:600 14px/1.45 var(--serif);border-left:3px solid ${VERDE};padding-left:8px;margin-top:6px}
.f0-int .fx{font-size:11.5px;color:var(--gris);margin-top:4px}
.f0-pasos{counter-reset:p;list-style:none;padding:0;margin:10px 0}
.f0-pasos li{counter-increment:p;display:grid;grid-template-columns:2.4em 1fr 260px;gap:4px 14px;border-top:1px solid var(--grilla);padding:10px 0}
.f0-pasos li:before{content:counter(p);font:400 28px/1 var(--serif);color:${AZUL}}
.f0-pasos b.t{font:600 15px var(--sans);display:block;margin-bottom:2px}.f0-pasos .d{font:14.5px/1.5 var(--serif)}
.f0-pasos .q{font-size:12.5px;color:var(--tinta2)}
@media(max-width:900px){.f0-pasos li{grid-template-columns:2.4em 1fr}.f0-pasos .q{grid-column:2}}
.f0-slider{display:flex;align-items:center;gap:12px;font:600 13px var(--sans);margin:8px 0}
.f0-slider input{width:260px}
.f0-mini{font-size:12px;color:var(--gris)}`;
    document.head.appendChild(s);
  }
  const graf = (id, t, sub, fte, alto = 360) => `<div class="f0-graf"><h3>${esc(t)}</h3><p class="sub">${esc(sub)}</p><div id="${id}" style="width:100%;height:${alto}px"></div><div class="fte">Fuente: ${esc(fte)}</div></div>`;
  const chart = (el, opt) => { const c = echarts.init(el, null, { renderer: 'svg' }); c.setOption({ animation: false, textStyle: { fontFamily: 'inherit' }, ...opt }); charts.push(c); return c; };

  async function vista(app, ctx) {
    estilos(); charts.splice(0).forEach(c => { try { c.dispose(); } catch (e) { /* */ } });
    app.innerHTML = '<div class="cargando">Leyendo la necesidad de la caja y las fuentes a 0 % medidas en Clarion…</div>';
    let D;
    try { D = await ctx.cache('financiamiento-cero', () => ctx.api('/api/pentagono/financiamiento-cero')); }
    catch (e) { app.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message || e)}</div>`; return; }
    const N = D.necesidad, F = {}; D.fuentes_costo.forEach(x => F[x.id] = x);
    const I = {}; D.interrelaciones.forEach(x => I[x.id] = x);
    const TJ = D.tarjetas, CO = D.corteva, T0 = D.tasa0;
    const desc = F.descubierto.tasa;

    app.innerHTML = `<div class="f0">
      <div class="f0-kick"><i></i>4 · Qué prescribimos · Financiamiento a 0 %</div>
      <h1>La necesidad de ${M(N.corregida, 1)} se cubre sin deuda cara: la caja propia y la actividad liberan ${M(N.corregida - N.plan75, 1)} y el resto lo ponen proveedores y tarjetas a 0 %</h1>
      <p class="baj">El faltante no viene de afuera: lo genera el capital que la operación inmoviliza en stock y en deudores. Liberarlo es la fuente más barata, porque además baja el capital. Lo que queda es un problema de calendario, no de monto, y se cubre con fuentes que DESAB ya usa a tasa 0. El orden importa: dos fuentes se contradicen.</p>
      <div class="firma">Equipo JPR · ${esc(new Date(D.generado).toLocaleString('es-AR'))} · caja de la foto del ${esc(D.foto_caja || '')} · fuentes medidas en Clarion el ${esc(new Date(D.medicion.leido).toLocaleDateString('es-AR'))}</div>
      <div class="f0-cifras">
        <div class="f0-cifra"><div class="n">Necesidad sin plan</div><div class="v">${M(N.corregida)}</div><div class="d">día de saldo mínimo, jun-27, renovando la deuda que vence; tope del Directorio ${M(D.tope, 1)}</div></div>
        <div class="f0-cifra"><div class="n">Con el plan al 75 %</div><div class="v">${M(N.plan75)}</div><div class="d">casi todo es de hoy (${M(N.falta_hoy)} debajo de la caja mínima): las palancas llegan desde diciembre</div></div>
        <div class="f0-cifra"><div class="n">Puente a 0 %</div><div class="v" style="color:${VERDE}">${M(N.puente)}</div><div class="d">préstamo a tasa 0 del proveedor y ventas a tarjeta</div></div>
        <div class="f0-cifra"><div class="n">Queda</div><div class="v">${M(N.queda)}</div><div class="d">para una línea comprometida, nunca descubierto (${P(desc, 1)})</div></div>
        <div class="f0-cifra"><div class="n">Valor que crea</div><div class="v" style="color:${VERDE}">${Ms(D.eva_total)}</div><div class="d">EVA por año, a ${P(D.wacc)} (costo oficial)</div></div>
      </div>

      <div class="f0-sec"><div class="f0-kick"><i></i>Lo que cuesta cada fuente</div>
        <h2>Entre la fuente más cara y la más barata hay 31 puntos: cada dólar que pasa del descubierto a una fuente a 0 % ahorra ${P(desc, 1)} por año</h2>
        <p class="f0-porque"><b>Por qué este gráfico</b>Ordena las fuentes por lo que le cuestan a DESAB por año, en dólares, antes de impuestos. En rojo, las que hay que evitar; en verde, las que cuestan 0 o casi 0. Las líneas punteadas son las varas: el costo oficial del capital y la vara de hoy. Todas las tasas son medidas, no supuestas.</p>
        ${graf('f0-g-costo', 'Costo anual de cada fuente de financiamiento', '% anual en USD · EJ26 · medido en Clarion y Tesorería', 'financiamiento/medir.py (planes y cartera real), Tesorería › Parámetros (BCRA), mayor EJ26 de tarjetas, tabla única del costo de capital', 420)}
      </div>

      <div class="f0-sec"><div class="f0-kick"><i></i>Cómo se cubre</div>
        <h2>De ${M(N.corregida, 1)} a ${M(N.queda)}: la actividad pone la mayor parte y el puente a 0 % cubre el calendario</h2>
        <p class="f0-porque"><b>Por qué este gráfico</b>Cada barra baja la necesidad con una fuente sin costo, en el orden en que conviene usarlas. Las barras oscuras son los saldos: sin plan, con el plan al 75 % y lo que queda. El puente sólo suma lo que el plan de la caja por unidad no incluye, para no contar dos veces.</p>
        ${graf('f0-g-escalera', 'Necesidad de fondos y fuentes a 0 % que la cubren', 'M USD · día de saldo mínimo hasta jun-27 contra la caja mínima de ' + M(D.caja_minima), 'datos/caja_unidades.json (proyección validada) y pentagono/financiamiento_cero.py', 400)}
        <div class="f0-slider"><label for="f0-tj">Ventas que pasan de cuenta corriente a tarjeta agro</label><input type="range" id="f0-tj" min="0" max="10" step="0.5" value="3"><span id="f0-tj-v"></span></div>
        <p class="f0-mini">Regla medida: cada 1 M de venta que pasa a tarjeta libera ${nf(TJ.libera_por_millon, 2)} M de deudores (${nf(TJ.dias_cobro_insumos, 0)} días de cobro de insumos EJ26) y cuesta ${P(TJ.costo_pct)} por única vez. En EJ26 se cobraron ${M(TJ.cobrado_ej26, 1)} con tarjeta (${P(TJ.participacion, 0)} de los cobros).</p>
      </div>

      <div class="f0-sec"><div class="f0-kick"><i></i>El calendario</div>
        <h2>El faltante es de ahora y de abril a junio; las palancas llegan desde diciembre y la caja del stock, en abril</h2>
        <p class="f0-porque"><b>Por qué este gráfico</b>El saldo de caja más bajo de cada mes, sin plan y con el plan al 75 %, contra la caja mínima. Donde la línea cae debajo de la mínima hace falta financiamiento: ahí tiene que estar el puente a 0 %, no después.</p>
        ${graf('f0-g-meses', 'Saldo de caja más bajo de cada mes', 'M USD · jul-26 a jun-27 · renovando la deuda que vence', 'datos/caja_unidades.json (caja multiescala: real de Clarion hasta ayer y proyección causal)', 360)}
      </div>

      <div class="f0-sec"><div class="f0-kick"><i></i>Lo que se contradice</div>
        <h2>Pasar los planes de Corteva a la cuenta corriente a 0 % rinde ${Ms(I.z41_a_cc.neto_si_actividad * 1e6)} por año si se paga con caja de la actividad, y ${Ms(I.z41_a_cc.neto_si_descubierto * 1e6)} si se paga con descubierto</h2>
        <p class="f0-porque"><b>Por qué importa</b>Cada fuente a 0 % tiene una condición. La cuenta corriente de Corteva es gratis pero vence antes; la tarjeta libera deudores pero tiene un descuento; bajar el stock achica también el crédito del proveedor. Estas son las reglas que salen de los números.</p>
        <div class="f0-int">${D.interrelaciones.map(x => `<div class="c"><h4>${esc(x.titulo)}</h4><p><b>A favor</b>${esc(x.a_favor)}</p><p><b>En contra</b>${esc(x.en_contra)}</p><div class="r">${esc(x.regla)}</div><div class="fx">${esc(x.formula)}</div></div>`).join('')}</div>
      </div>

      <div class="f0-sec"><div class="f0-kick"><i></i>Préstamos que paga el proveedor</div>
        <h2>DESAB ya tuvo hasta ${M(T0.maximo, 1)} a tasa 0 a la vez, con Corteva, Atanor e Inzira detrás; hoy tiene ${M(T0.hoy, 1)}</h2>
        <div class="f0-dos">
          <div>${graf('f0-g-t0', 'Préstamos a tasa 0 y resto de la cartera', 'M USD · saldo a fin de mes', 'pbi_deuda_financiera (Clarion)', 300)}</div>
          <div><p class="f0-porque"><b>Qué es</b>El banco le presta a DESAB a tasa 0 y el proveedor le paga el interés al banco como parte de la condición comercial. Para DESAB es plata a 0 %. Para el proveedor, un costo de venta que negocia contra volumen.</p>
            <table class="f0-tab"><thead><tr><th>Proveedor detrás</th><th class="n">Préstamos</th><th class="n">Mayor saldo</th></tr></thead><tbody>
              ${T0.destinos.map(x => `<tr><td>${esc(x.destino)}</td><td class="n">${x.n}</td><td class="n">${M(x.maximo)}</td></tr>`).join('')}
            </tbody></table>
            <p class="f0-porque"><b>La palanca</b>Vence el 26/12 un préstamo de Nación de 0,5 M al 7,75 %. Renovarlo con un proveedor detrás lo pasa a 0 %: ahorra 39 mil por año y es el puente para el faltante de hoy. El monto adicional es un supuesto: falta confirmar la capacidad con cada proveedor.</p></div>
        </div>
      </div>

      <div class="f0-sec"><div class="f0-kick"><i></i>Cómo crea valor</div>
        <h2>La estructura de financiamiento crea ${Ms(D.eva_total)} de EVA por año: menos capital, menos descubierto y el rebate cobrado; la segunda etapa suma ${Ms(D.valor_etapa2 ? D.valor_etapa2.eva : 0)}</h2>
        <table class="f0-tab"><thead><tr><th>Concepto</th><th class="n">EVA por año</th><th>De dónde sale</th></tr></thead><tbody>
          ${D.valor.map(x => `<tr><td>${esc(x.concepto)}</td><td class="n">${Ms(x.eva)}</td><td class="f0-mini">${esc(x.fuente)}</td></tr>`).join('')}
          <tr><td><b>Total de esta campaña</b></td><td class="n"><b>${Ms(D.eva_total)}</b></td><td></td></tr>
          ${D.valor_etapa2 ? `<tr><td style="color:var(--gris)">${esc(D.valor_etapa2.concepto)}</td><td class="n" style="color:var(--gris)">${Ms(D.valor_etapa2.eva)}</td><td class="f0-mini">${esc(D.valor_etapa2.fuente)}</td></tr>` : ''}
        </tbody></table>
      </div>

      <div class="f0-sec"><div class="f0-kick"><i></i>El orden</div>
        <h2>Cinco pasos, en este orden: si se invierte, el faltante crece y termina en el descubierto</h2>
        <ol class="f0-pasos">
          <li><div><b class="t">Puente de hoy: préstamo a tasa 0 y tarjeta en las ventas de campaña.</b><div class="d">Cubre los ${M(N.falta_hoy)} que hoy faltan contra la caja mínima, antes de que lleguen las palancas.</div></div><div class="q">Director AyF y comerciales · diciembre 2026</div></li>
          <li><div><b class="t">Cobro a la mediana en los clientes con EVA negativo.</b><div class="d">Libera caja todos los meses desde diciembre (fitosanitarios y fertilizantes, sobre todo).</div></div><div class="q">Créditos y cobranzas con cada plaza · dic-26 a jun-27</div></li>
          <li><div><b class="t">Condicionar la compra 26/27 al cuartil favorable de stock.</b><div class="d">La caja llega en abril–junio, cuando vencían los planes de lo que no se compró: justo el tramo del faltante.</div></div><div class="q">Gerente de Compras · antes del 28/02/2027</div></li>
          <li><div><b class="t">Pagar Corteva en término, ni antes ni después.</b><div class="d">Conserva la tasa 0 de la cuenta corriente y el rebate de 2,33 %.</div></div><div class="q">Tesorería · permanente</div></li>
          <li><div><b class="t">Recién con caja liberada, pasar compras de Z41/Z05 a la cuenta corriente.</b><div class="d">Ahorra ${nf(CO.z_interes, 2)} M/año de interés, pero pide ${nf(CO.extra_necesidad, 2)} M más de caja: sólo conviene si esa caja la puso la actividad.</div></div><div class="q">Director AyF con Compras · desde abril 2027</div></li>
        </ol>
        ${D.avisos.length ? `<div class="f0-rec av"><b class="t">Lo que falta confirmar</b>${D.avisos.map(esc).join(' ')}</div>` : ''}
      </div>
    </div>`;

    // ---------- costo de cada fuente
    const fc = [...D.fuentes_costo].sort((a, b) => b.tasa - a.tasa);
    const colF = x => x.tipo === 'evitar' ? NEG : x.tipo === 'cero' ? VERDE : x.tipo === 'referencia' ? GRIS : AZUL2;
    chart($('#f0-g-costo'), { grid: { left: 300, right: 70, top: 20, bottom: 30 },
      tooltip: { ...tip, trigger: 'item', formatter: p => { const x = fc[p.dataIndex]; return `<b>${esc(x.nombre)}: ${P(x.tasa)}</b>${x.unidad ? ' (' + esc(x.unidad) + ')' : ''}<div style="margin-top:4px;color:#444">${esc(x.fuente)}</div>`; } },
      yAxis: { type: 'category', inverse: true, data: fc.map(x => x.nombre), axisTick: { show: false }, axisLine: { lineStyle: { color: TINTA } }, axisLabel: { fontSize: 11.5, color: TINTA, width: 290, overflow: 'break' } },
      xAxis: { type: 'value', axisLine: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { formatter: v => nf(v * 100, 0) + ' %', fontSize: 11 } },
      series: [{ type: 'bar', barMaxWidth: 18, data: fc.map(x => ({ value: x.tasa, itemStyle: { color: colF(x) } })), label: { show: true, position: 'right', formatter: p => P(p.value), fontSize: 11.5 },
        markLine: { silent: true, symbol: 'none', data: [{ xAxis: D.wacc, lineStyle: { color: TINTA, type: 'dashed', width: 1 }, label: { formatter: 'oficial ' + P(D.wacc, 1), fontSize: 10.5, color: TINTA, position: 'insideEndTop' } }] } }] });

    // ---------- escalera (se rehace con el control de tarjeta)
    const cEsc = echarts.init($('#f0-g-escalera'), null, { renderer: 'svg' }); charts.push(cEsc);
    const pintarEscalera = tjM => {
      const lib = tjM * 1e6 * TJ.libera_por_millon;
      const pasos = D.escalera.map(x => ({ ...x }));
      const iT = pasos.findIndex(x => /tarjeta/.test(x.paso));
      const viejo = iT >= 0 ? -pasos[iT].valor : 0;
      if (iT >= 0) { pasos[iT].valor = -lib; pasos[iT].paso = `${nf(tjM, 1)} M de ventas a tarjeta agro en lugar de cuenta corriente`; }
      const last = pasos[pasos.length - 1]; last.valor = Math.max(N.plan75 - (N.puente - viejo + lib), 0);
      const sobra = Math.max((N.puente - viejo + lib) - N.plan75, 0);
      let acc = 0; const base = [], val = [], col = [];
      pasos.forEach(p => {
        if (p.total) { base.push(0); val.push(p.valor); col.push(p === last ? AZUL : TINTA); acc = p.valor; }
        else { const b = Math.max(acc + p.valor, 0); base.push(b); val.push(acc - b); col.push(/tarjeta|tasa 0/.test(p.paso) ? VERDE : AZUL2); acc = b; }
      });
      $('#f0-tj-v').textContent = `${nf(tjM, 1)} M → libera ${M(lib)} · queda ${M(last.valor)}${sobra > 0 ? ' · sobra ' + M(sobra) : ''}`;
      const corto = ['Sin plan', 'Inversiones', 'Palancas al 75 %', 'Con plan', 'Tasa 0', 'Tarjeta', 'Queda'];
      cEsc.setOption({ animation: false, grid: { left: 60, right: 20, top: 30, bottom: 60 },
        tooltip: { ...tip, trigger: 'item', formatter: q => { const p = pasos[q.dataIndex]; return `<b>${esc(p.paso)}</b><br>${p.total ? M(p.valor) : Ms(p.valor)}`; } },
        xAxis: { type: 'category', data: pasos.map((p, i) => corto[i] || p.paso), axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { interval: 0, fontSize: 11.5, color: '#3D3D3D' } },
        yAxis: { type: 'value', axisLine: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { formatter: v => nf(v / 1e6, 0) + ' M', fontSize: 11 } },
        series: [{ type: 'bar', stack: 'e', silent: true, itemStyle: { color: 'transparent' }, data: base },
          { type: 'bar', stack: 'e', barMaxWidth: 64, data: val.map((v, i) => ({ value: v, itemStyle: { color: col[i] } })),
            label: { show: true, position: 'top', fontSize: 11.5, color: TINTA, formatter: q => { const p = pasos[q.dataIndex]; return p.total ? M(p.valor) : Ms(p.valor); } },
            markLine: { silent: true, symbol: 'none', data: [{ yAxis: D.tope, lineStyle: { color: NEG, type: 'dashed', width: 1 }, label: { formatter: 'tope del Directorio ' + M(D.tope, 1), color: NEG, fontSize: 10.5, position: 'insideEndTop' } }] } }] }, true);
    };
    pintarEscalera(3);
    $('#f0-tj').addEventListener('input', e => pintarEscalera(+e.target.value));

    // ---------- calendario
    const mc = N.meses_corregida, m75 = N.meses_75;
    const meses = mc.map(x => x.mes), k75 = {}; m75.forEach(x => k75[x.mes] = x.min);
    chart($('#f0-g-meses'), { grid: { left: 60, right: 30, top: 40, bottom: 30 }, legend: { top: 0, left: 0, textStyle: { fontSize: 11.5 } },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => `<b>${fmes(meses[ps[0].dataIndex])}</b>` + ps.map(p => `<br>${esc(p.seriesName)}: ${M(p.value)}`).join('') + `<br>Caja mínima: ${M(D.caja_minima)}` },
      xAxis: { type: 'category', data: meses.map(fmes), axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { fontSize: 11 } },
      yAxis: { type: 'value', axisLine: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { formatter: v => nf(v / 1e6, 0) + ' M', fontSize: 11 } },
      series: [
        { type: 'line', name: 'Sin plan', data: mc.map(x => x.min), symbol: 'circle', symbolSize: 6, lineStyle: { color: GRIS, width: 2 }, itemStyle: { color: GRIS },
          markLine: { silent: true, symbol: 'none', data: [{ yAxis: D.caja_minima, lineStyle: { color: NEG, type: 'dashed', width: 1 }, label: { formatter: 'caja mínima ' + M(D.caja_minima), color: NEG, fontSize: 10.5, position: 'insideEndTop' } }, { yAxis: 0, lineStyle: { color: TINTA, width: 1 }, label: { show: false } }] } },
        { type: 'line', name: 'Con el plan al 75 %', data: meses.map(m => k75[m] ?? null), symbol: 'circle', symbolSize: 7, lineStyle: { color: AZUL, width: 2.5 }, itemStyle: { color: AZUL } }] });

    // ---------- tasa 0
    const h = T0.hist;
    chart($('#f0-g-t0'), { grid: { left: 50, right: 16, top: 34, bottom: 30 }, legend: { top: 0, left: 0, textStyle: { fontSize: 11.5 } },
      tooltip: { ...tip, trigger: 'axis', formatter: ps => `<b>${fmes(h[ps[0].dataIndex].mes)}</b>` + ps.map(p => `<br>${esc(p.seriesName)}: ${M(p.value)}`).join('') },
      xAxis: { type: 'category', data: h.map(x => fmes(x.mes)), axisLine: { lineStyle: { color: TINTA } }, axisTick: { show: false }, axisLabel: { fontSize: 10.5 } },
      yAxis: { type: 'value', axisLine: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { formatter: v => nf(v / 1e6, 0) + ' M', fontSize: 11 } },
      series: [{ type: 'bar', stack: 't', name: 'A tasa 0', data: h.map(x => x.tasa0), itemStyle: { color: VERDE }, barMaxWidth: 22 },
        { type: 'bar', stack: 't', name: 'Con tasa', data: h.map(x => x.total - x.tasa0), itemStyle: { color: AZUL3 }, barMaxWidth: 22 }] });
    // los gráficos se crean antes de que el contenedor tenga su ancho final: se ajustan al terminar de pintar y al cambiar la ventana
    requestAnimationFrame(() => charts.forEach(c => { try { c.resize(); } catch (e) { /* */ } }));
    if (!window.__f0rs) { window.__f0rs = true; window.addEventListener('resize', () => charts.forEach(c => { try { c.resize(); } catch (e) { /* */ } })); }
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['financiamiento-cero', 'Financiar la necesidad a 0 %', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Financiamiento y posición', [['financiamiento-cero', 'Financiar la necesidad a 0 %']]]);
})();
