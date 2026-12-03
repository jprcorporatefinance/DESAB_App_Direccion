/* Síntesis de la Dirección: los siete indicadores para decidir creando valor (pedido de JPR del 02/12/2026).
   Rentabilidad (EVA, margen repetible), liquidez (días de capital, FCFF = FCFE + FCFD con su destino), solvencia (deuda con costo ÷ PN,
   Merton agro) y riesgo (P(EVA < 0)). Cada uno con historia real, el mes elegido y la proyección a 12 meses en línea de punto.
   Datos: GET /api/pentagono/sintesis (pentagono/sintesis.py). Registro: window.RUTAS_EXTRA; el menú lo pone primero en «Síntesis» (app.js). */
(function () {
  const nf = d => new Intl.NumberFormat('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const NF = [nf(0), nf(1), nf(2)];
  const ok = v => v != null && isFinite(v);
  const ab = (v, d) => NF[d].format(Math.abs(v));
  const sg = v => v < 0 ? '−' : '';
  const M = (v, d = 2) => ok(v) ? sg(v) + ab(v, d) + ' M' : '–';
  const MS = (v, d = 2) => ok(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + ab(v, d) + ' M' : '–';
  const P = (v, d = 1) => ok(v) ? sg(v) + ab(v * 100, d) + ' %' : '–';
  const MU = (v, d = 2) => ok(v) ? M(v, d) + ' USD' : '–';
  const PP = (v, d = 1) => ok(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + ab(v * 100, d) + ' pp' : '–';
  const D = v => ok(v) ? sg(v) + ab(v, 0) + ' días' : '–';
  const X = (v, d = 2) => ok(v) ? sg(v) + ab(v, d) + ' veces' : 'sin dato';
  const E = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  const MESL = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  const fm = ym => ym ? MES[+ym.slice(5) - 1] + '-' + ym.slice(2, 4) : '';
  const fmL = ym => ym ? MESL[+ym.slice(5) - 1] + ' de ' + ym.slice(0, 4) : '';
  const sumaM = (ym, k) => { const y = +ym.slice(0, 4), m = +ym.slice(5) - 1 + k; return (y + Math.floor(m / 12)) + '-' + String(((m % 12) + 12) % 12 + 1).padStart(2, '0'); };
  const ejL = ej => 'EJ' + String(ej).slice(2);
  const tok = () => { const c = getComputedStyle(document.documentElement); return n => c.getPropertyValue(n).trim(); };
  const iniciar = el => { const o = echarts.getInstanceByDom(el); if (o) o.dispose(); return echarts.init(el, null, { renderer: 'svg' }); };
  const tip = (t, filas, nota) => `<div style="font-weight:700;margin-bottom:4px">${t}</div>` + filas.map(([a, b]) => `<div style="display:flex;justify-content:space-between;gap:18px"><span>${a}</span><b>${b}</b></div>`).join('') + (nota ? `<div style="margin-top:5px;color:#666;max-width:280px;white-space:normal">${nota}</div>` : '');

  /* ---------------------------------------------------------------- los siete indicadores */
  const IND = [
    { k: 'eva', n: 'EVA', q: '¿Creamos valor?', eje: 'Rentabilidad', u: 'M USD por año', fmt: v => MS(v), meta: () => 0, metaTxt: 'EVA 0', refTxt: 'EVA 0: ROIC igual al WACC oficial (el sector agro de EE. UU. está en ese punto, Damodaran ene-26)',
      bien: v => v >= 0, ir: [['formacion-valor', 'ROE contra Ke'], ['roic', 'ROIC repetible'], ['spread', 'Spread y EVA']],
      extra: { k: 'eva_rep', n: 'EVA repetible (sin macro)' },
      op: f => [['NOPAT 12 meses', M(f.nopat)], ['− WACC × capital', P(f.wacc, 2) + ' × ' + M(f.K, 1)], ['= EVA', MS(f.eva)], ['EVA repetible', MS(f.eva_rep)]],
      lee: (f, a) => `EVA ${MS(f.eva)} USD por año = NOPAT ${M(f.nopat)} − cargo por capital ${M(f.wacc * f.K)} (WACC ${P(f.wacc)} sobre ${M(f.K, 1)}). Con el WACC ±1 pp: de ${MS(f.eva_lo)} a ${MS(f.eva_hi)}. Un año antes: ${MS(a && a.eva)}.`,
      sector: (f, d, X) => X.sec('agro') && X.sec('distr') ? `Sector agro de EE. UU.: ROIC ${P(X.sec('agro').roic)} contra WACC ${P(X.sec('agro').wacc)}, EVA ≈ 0; distribuidores: ${P(X.sec('distr').roic)} contra ${P(X.sec('distr').wacc)} (Damodaran, ene-26). DESAB: ${P(f.roic)} contra ${P(f.wacc)}.` : '' },
    { k: 'margen_rep', n: 'Margen repetible', q: '¿El precio y el gasto alcanzan?', eje: 'Rentabilidad', u: '% de la venta, NOPAT repetible', fmt: v => P(v, 2), meta: f => f.margen_eq, metaTxt: 'margen con EVA repetible 0', refTxt: 'margen con EVA repetible 0 = WACC oficial × capital ÷ venta', sec: X => X.sec('agro') && { v: X.sec('agro').margen_op_dt, n: 'sector agro EE. UU., margen op. desp. de imp. (Damodaran ene-26)' },
      bien: (v, f) => v >= f.margen_eq, ir: [['porque-roic', 'Por qué cambia el ROIC'], ['plan-eva', 'Causas del ROIC y EVA'], ['negocios', 'ROIC por negocio']],
      op: f => [['NOPAT repetible ÷ venta', M(f.nopat_rep) + ' ÷ ' + M(f.ventas, 1)], ['= margen repetible', P(f.margen_rep, 2)], ['Margen que pide el capital', P(f.margen_eq, 2)], ['= WACC × capital ÷ venta', P(f.wacc, 2) + ' × ' + M(f.K, 1) + ' ÷ ' + M(f.ventas, 1)]],
      lee: f => `Margen repetible ${P(f.margen_rep, 2)} de la venta. Con ${D(f.dias)} de capital y un WACC de ${P(f.wacc)}, el EVA repetible es cero con un margen de ${P(f.margen_eq, 2)} (diferencia ${PP(f.margen_rep - f.margen_eq, 2)}).`,
      sector: (f, d, X) => `Margen operativo después de impuestos: sector agro ${P(X.sec('agro') && X.sec('agro').margen_op_dt)}, distribuidores ${P(X.sec('distr') && X.sec('distr').margen_op_dt)} (Damodaran, ene-26). Margen operativo 2025, antes de impuestos: The Andersons ${P(X.c('ANDE', 2025, 'margen_op') / 100)}, Três Tentos ${P(X.c('TTEN3', 2025, 'margen_op') / 100)}.` },
    { k: 'dias', n: 'Días de capital', q: '¿Cuánto capital pide cada venta?', eje: 'Liquidez', u: 'días de venta inmovilizados (capital empleado promedio)', fmt: v => D(v), meta: f => f.dias_eq > 0 ? f.dias_eq : null, metaTxt: 'días con EVA repetible 0', refTxt: 'días con EVA repetible 0 = NOPAT repetible ÷ WACC oficial ÷ venta diaria', menor: true, sec: X => X.sec('agro') && { v: X.sec('agro').cap_trabajo_ventas * 365, n: 'sector agro EE. UU., capital de trabajo en días de venta (Damodaran ene-26; sin bienes de uso)' },
      bien: (v, f) => f.dias_eq > 0 && v <= f.dias_eq, ir: [['capital-empleado', 'Capital empleado'], ['palancas', 'Palancas del ROIC'], ['plan-caja', 'Caja multiescala']],
      op: f => [['Capital ÷ venta × 365', M(f.K, 1) + ' ÷ ' + M(f.ventas, 1) + ' × 365'], ['= días de capital', D(f.dias)], ['Días que permite el margen', D(f.dias_eq)], ['= NOPAT rep. ÷ WACC ÷ venta × 365', M(f.nopat_rep) + ' ÷ ' + P(f.wacc, 2)]],
      sector: (f, d, X) => `Capital de trabajo ÷ venta: sector agro ${P(X.sec('agro') && X.sec('agro').cap_trabajo_ventas, 0)} (unos ${NF[0].format((X.sec('agro') ? X.sec('agro').cap_trabajo_ventas : 0) * 365)} días), distribuidores ${P(X.sec('distr') && X.sec('distr').cap_trabajo_ventas, 0)}; DESAB EJ26 ${P(X.desab26 && X.desab26.cap_trabajo_ventas, 0)} (Damodaran, ene-26).`,
      lee: f => f.dias_eq > 0 ? `Capital empleado: ${D(f.dias)} de venta. Con el margen repetible de hoy, el EVA repetible es cero con ${D(f.dias_eq)} (diferencia ${NF[0].format(f.dias - f.dias_eq)} días).` : `Capital empleado: ${D(f.dias)} de venta. Con margen repetible negativo no hay nivel de capital con EVA repetible cero.` },
    { k: 'fcff', n: 'Flujo de fondos libre', q: '¿Entró o salió dinero?', eje: 'Liquidez', u: 'M USD, 12 meses: FCFF = FCFE + FCFD', fmt: v => MS(v), meta: () => 0, metaTxt: 'FCFF 0', refTxt: 'FCFF 0: ni genera ni consume caja. Flujo libre del sector en dólares comparables: sin dato (los comparables, abajo, en su moneda)',
      sector: (f, d, X) => `Flujo libre 2025 de los comparables: Nutrien ${MS(X.c('NTR', 2025, 'fcf'), 0)} USD, The Andersons ${MS(X.c('ANDE', 2025, 'fcf'), 0)} USD, Três Tentos ${MS(X.c('TTEN3', 2025, 'fcf'), 0)} BRL. Montos en millones de la moneda de cada empresa.`,
      bien: v => v >= 0, ir: [['flujos', 'FCFF · FCFE · FCFD'], ['capital-empleado', 'Capital empleado'], ['cobertura-vencimientos', '¿Alcanzan los fondos?']],
      extra: { k: 'fcfe', n: 'FCFE (para el accionista)' },
      op: f => [['NOPAT', M(f.nopat)], ['− reinversión en capital (ΔK)', MS(-f.dK)], ['= FCFF', MS(f.fcff)]].concat(f.fcfd == null ? [['FCFD y FCFE', 'sin proyección']] : [['FCFD (a acreedores)', MS(f.fcfd)], ['FCFE (al accionista)', MS(f.fcfe)]]),
      lee: f => f.fcfd == null ? `La operación ${f.fcff >= 0 ? 'generaría' : 'consumiría'} ${M(Math.abs(f.fcff))}.` : `${f.fcff >= 0 ? 'La operación generó' : 'La operación consumió'} ${M(Math.abs(f.fcff))}: NOPAT ${M(f.nopat)} ${f.dK >= 0 ? 'menos' : 'más'} ${M(Math.abs(f.dK))} ${f.dK >= 0 ? 'reinvertidos' : 'liberados'} en capital. ${f.fcfd >= 0 ? 'A los acreedores se les pagaron' : 'Los acreedores pusieron'} ${M(Math.abs(f.fcfd))}; FCFE (accionista): ${MS(f.fcfe)}.` },
    { k: 'de', n: 'Deuda con costo ÷ patrimonio', q: '¿Cuánto pone el acreedor por cada dólar del dueño?', eje: 'Solvencia', u: 'veces, bancos + proveedores con costo ÷ PN operativo (12 meses); escala cortada en 12, sin dato con PN operativo negativo', fmt: v => X(v), meta: () => 3, metaTxt: 'EJ16', refTxt: 'EJ16, el único ejercicio con los siete indicadores dentro de su referencia (EVA oficial)', ref16: true, menor: true,
      bien: (v, f, R16) => ok(v) && v <= (R16 || 3), ir: [['limites-deuda', '¿Cuánto le prestan los bancos?'], ['costo-capital', 'Costo del capital'], ['formacion-valor', 'ROE contra Ke']],
      op: f => [['Deuda con costo, promedio 12 m', M(f.deuda_cc_p, 1)], ['÷ PN operativo, promedio 12 m', M(f.pn_op, 1)], ['= deuda con costo ÷ PN', X(f.de)], ['Deuda con costo al cierre', M(f.deuda_cc, 1)]],
      lee: f => ok(f.de) ? `Por cada dólar del dueño, los acreedores con costo ponen ${ab(f.de, 2)}. Esta razón entra en el Ke y en el punto de default de Merton.` : 'Con patrimonio operativo negativo la razón no se calcula.',
      sector: (f, d, X) => `Deuda ÷ patrimonio 2025: Nutrien ${NF[2].format(X.c('NTR', 2025, 'de') || 0)}, The Andersons ${NF[2].format(X.c('ANDE', 2025, 'de') || 0)}, Três Tentos ${NF[2].format(X.c('TTEN3', 2025, 'de') || 0)} (deuda financiera); AgroGalaxy y Lavoro terminaron con patrimonio negativo. En la misma base, DESAB debe a los bancos ${f.pn_p > 0 ? NF[2].format(f.banco_cc_p / f.pn_p) : '–'} veces su patrimonio: más ${f.pn_p > 0 ? NF[1].format(f.prov_con_p / f.pn_p) : '–'} veces de proveedores con costo.` },
    { k: 'pd', n: 'Merton: probabilidad de default', q: '¿Puede la empresa pagar lo que debe?', eje: 'Solvencia', u: '% a un año, lente agro (bancos + proveedores); escala cortada en 40 %', fmt: v => P(v, 1), meta: () => 0.045, metaTxt: '4,5 %: límite BB', refTxt: '4,5 %: límite de la calificación BB en la escala de Merton del trilema', menor: true,
      bien: v => v <= 0.045, ir: [['merton', 'Merton y solvencia'], ['trilema', 'Trilema y simulador'], ['limites-deuda', 'Límites de deuda']],
      op: f => [['Valor de los activos V', M(f.V, 1)], ['Punto de default F', M(f.F, 1)], ['Distancia al default', NF[2].format(f.dd) + ' σ'], ['PD = N(−DD)', P(f.pd, 2)], ['Calificación (Merton agro)', f.rating]],
      sector: () => 'AgroGalaxy y Lavoro, distribuidores de insumos de Brasil financiados por sus proveedores, pasaron de un ROIC de 13–19 % en 2022 a patrimonio negativo en 2024–2025. Por esa razón el punto de default de la lente agro incluye a los proveedores.',
      lee: f => `Los activos valen ${M(f.V, 1)} contra un punto de default de ${M(f.F, 1)}: ${NF[2].format(f.dd)} desvíos de distancia, ${P(f.pd, 1)} de probabilidad de default a un año (${f.rating} Merton agro).` },
    { k: 'p_eva_neg', n: 'Riesgo: P(EVA < 0)', q: '¿Qué probabilidad tiene un EVA negativo a 12 meses?', eje: 'Riesgo', u: '% a 12 meses · cifra del mes: Monte Carlo oficial (rombo) · línea: Φ(−spread ÷ σ), referencia histórica', fmt: v => P(v, 0), meta: () => 0.5, metaTxt: '50 %', refTxt: '50 %: tan probable un EVA negativo como uno positivo', menor: true, sv: f => f.tipo === 'proyectado' ? f.p_eva_neg : f.p_eva_neg_phi,
      bien: v => v < 0.5, ir: [['manual-riesgo', 'Riesgo (Monte Carlo)'], ['trilema', 'Trilema y simulador'], ['spread', 'Spread y EVA']],
      op: f => [['Spread (ROIC − WACC)', PP(f.spread, 2)], ['σ del spread', P(f.sigma_tot, 1)], ['Φ(−spread ÷ σ)', P(f.tipo === 'proyectado' ? f.p_eva_neg : f.p_eva_neg_phi, 1)]].concat(f.p_eva_metodo ? [['Monte Carlo oficial', P(f.p_eva_neg, 1)]] : []),
      lee: f => f.p_eva_metodo ? `El Monte Carlo oficial (10.000 escenarios de venta, margen, ciclo, riesgo país y tasa) da ${P(f.p_eva_neg, 0)} de probabilidad de que el EVA de los próximos 12 meses sea negativo; la referencia histórica Φ(−spread ÷ σ) da ${P(f.p_eva_neg_phi, 0)}.` : `Con un spread de ${PP(f.spread, 2)} y una volatilidad de ${P(f.sigma_tot, 1)}, la referencia histórica da ${P(f.p_eva_neg_phi, 0)} de probabilidad de EVA negativo a 12 meses.`,
      sector: (f, d, X) => X.embi(f.ym) ? `Riesgo país ${NF[0].format(X.embi(f.ym))} pb en ${fm(f.ym)}${X.embi(sumaM(f.ym, -12)) ? ' (un año antes, ' + NF[0].format(X.embi(sumaM(f.ym, -12))) + ' pb)' : ''}${(() => { const k = Object.keys(d.macro.series.embi || {}).sort().pop(); return k && k > f.ym ? `; último dato, ${fm(k)}: ${NF[0].format(d.macro.series.embi[k])} pb` : ''; })()}. Entra en el WACC y en la volatilidad de Merton.` : '' }
  ];

  /* rótulos propios: el módulo de etiquetas sólo agrega la ficha de unidad y medida al pie */
  const ETQ0 = { etiquetas: false, lectura: false, nota: false, reglas: false, ref: false };

  /* ---------------------------------------------------------------- gráfico de una serie con proyección punteada */
  function linea(el, d, I, sel) {
    const c = tok(), ch = iniciar(el);
    const ms = d.meses, cats = ms.map(f => f.ym), Pi = cats.indexOf(d.presentable), si = Math.max(0, cats.indexOf(sel));
    const tope = I.k === 'pd' ? 0.4 : I.k === 'de' ? 12 : null;
    const val = f => I.sv ? I.sv(f) : f[I.k];
    const v = f => val(f) == null || !isFinite(val(f)) ? null : (I.k === 'de' && !(f.pn_op > 0)) ? null : tope != null ? Math.min(val(f), tope) : val(f);
    const esJun = (f, i) => f.ym.slice(5) === '06' || i === si;
    const real = ms.map((f, i) => i <= Pi ? v(f) : null), proy = ms.map((f, i) => i >= Pi ? v(f) : null);
    const meta = ms.map((f, i) => { const m = I.meta(f); return m == null || !(i <= Pi ? esJun(f, i) || i >= Pi : true) ? null : (tope != null ? Math.min(m, tope) : m); });
    const ult = ms.length - 1;
    const lab = (i, pos, col) => ({ show: true, position: pos, formatter: () => I.fmt(val(ms[i])), color: col, fontSize: 11, fontWeight: 700, fontFamily: c('--sans') });
    // ejercicios (cierres de junio) + el mes elegido en trazo grueso; el mensual de 12 meses móviles, tenue detrás
    const ai = si - 12;
    const ejer = ms.map((f, i) => i <= Pi && i <= Math.max(0, ai) && (esJun(f, i) || i === ai) ? (i === ai ? { value: v(f), symbol: 'circle', symbolSize: 6 } : v(f)) : null);
    const proyD = proy.map((y, i) => i === ult && y != null ? { value: y, symbolSize: 6, symbol: 'emptyCircle', label: { show: true, position: 'right', distance: 6, formatter: () => I.fmt(val(ms[ult])), color: c('--tinta2'), fontSize: 10, fontFamily: c('--sans') } } : y);
    const ser = [
      { name: I.metaTxt, type: 'line', data: meta, connectNulls: true, symbol: 'none', lineStyle: { color: c('--sube'), width: 1.2, type: [4, 3] }, z: 1, silent: true },
      { name: 'Mensual (12 meses móviles)', type: 'line', data: real, symbol: 'none', lineStyle: { color: c('--c1'), width: 1, opacity: 0.28 }, z: 2, silent: true,
        markLine: { silent: true, symbol: 'none', lineStyle: { color: c('--gris2'), type: 'dotted', width: 1 }, label: { show: false }, data: [{ xAxis: si }].concat(Pi >= 0 ? [{ xAxis: Pi }] : []) },
        markArea: Pi >= 0 ? { silent: true, itemStyle: { color: c('--tinte') }, data: [[{ xAxis: Pi }, { xAxis: ult }]] } : undefined },
      { name: 'Ejercicios anteriores (junio)', type: 'line', data: ejer, connectNulls: true, symbol: 'circle', symbolSize: 4, showSymbol: true, showAllSymbol: true, lineStyle: { color: c('--c1'), width: 1.5, opacity: 0.5 }, itemStyle: { color: c('--c1'), opacity: 0.6 }, z: 4,
        label: { show: true, position: 'top', distance: 4, fontSize: 9.5, color: c('--gris'), textBorderColor: '#fff', textBorderWidth: 2, formatter: p => p.value == null ? '' : I.fmt(val(ms[p.dataIndex])) }, labelLayout: { moveOverlap: 'shiftY', hideOverlap: true } },
      { name: 'Últimos 12 meses', type: 'line', data: ms.map((f, i) => i >= Math.max(0, ai) && i <= si && i <= Pi ? (i === si ? { value: v(f), symbol: 'circle', symbolSize: 8, label: lab(i, 'left', c('--tinta')) } : v(f)) : null), symbol: 'none', showAllSymbol: true, lineStyle: { color: c('--c1'), width: 2.8 }, itemStyle: { color: c('--c1') }, z: 5, labelLayout: { moveOverlap: 'shiftY' } },
      { name: 'Proyección', type: 'line', data: proyD, symbol: 'none', showAllSymbol: true, lineStyle: { color: c('--c1'), width: 2, type: [2, 3] }, itemStyle: { color: c('--c1') }, z: 4, labelLayout: { moveOverlap: 'shiftY' } }
    ];
    const SX = (I.sec && linea.CX) ? I.sec(linea.CX) : null;
    if (SX && ok(SX.v)) ser.push({ name: SX.n, type: 'line', data: ms.map(() => SX.v), symbol: 'none', silent: true, lineStyle: { color: c('--gris'), width: 1, type: [3, 3] }, z: 1,
      endLabel: { show: true, formatter: () => 'sector ' + I.fmt(SX.v), color: c('--gris'), fontSize: 10 } });
    if (I.extra) ser.push({ name: I.extra.n, type: 'line', data: ms.map((f, i) => i <= Pi && esJun(f, i) ? f[I.extra.k] : null), connectNulls: true, symbol: 'none', lineStyle: { color: c('--c4'), width: 1.3, type: 'solid' }, z: 3 });
    if (I.k === 'p_eva_neg' && d.montecarlo.p_eva_neg != null) ser.push({ name: 'Monte Carlo oficial', type: 'scatter', data: ms.map((f, i) => i === Pi ? d.montecarlo.p_eva_neg : null), symbol: 'diamond', symbolSize: 9, itemStyle: { color: c('--c5') },
      label: { show: true, position: 'top', formatter: p => 'MC ' + P(p.value, 0), color: c('--c5'), fontSize: 10.5, fontWeight: 600 } });
    ch.setOption({
      animation: false, textStyle: { fontFamily: c('--sans') }, etq: Object.assign({}, ETQ0, { unidad: I.u.split(/[,·:(]/)[0].trim(), mide: I.n + ' · ' + (q => q.charAt(0).toLowerCase() + q.slice(1))(I.q.replace(/[¿?]/g, '')) + ', 12 meses móviles por mes; puntos: cierres de junio' }),
      grid: { left: 46, right: SX ? 86 : 66, top: 24, bottom: 24 },
      tooltip: { trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: c('--gris2') } }, backgroundColor: c('--papel'), borderColor: c('--tinta'), textStyle: { color: c('--tinta'), fontSize: 12 },
        formatter: ps => { const f = ms[ps[0].dataIndex]; return tip(I.n + ' · 12 meses a ' + fm(f.ym) + (f.tipo === 'proyectado' ? ' (proyección)' : ''), I.op(f), f.tipo === 'proyectado' ? 'Proyección del motor anclada al último mes presentable.' : 'Clic: ' + I.ir[0][1] + '.'); } },
      xAxis: { type: 'category', data: cats, boundaryGap: false, axisLine: { lineStyle: { color: c('--tinta') } }, axisTick: { show: false },
        axisLabel: { color: c('--gris'), fontSize: 10.5, interval: i => cats[i].slice(5) === '06' && (+cats[i].slice(2, 4)) % 2 === 0, formatter: ym => ejL(+ym.slice(0, 4)) } },
      yAxis: { type: 'value', scale: !['pd', 'p_eva_neg', 'de'].includes(I.k), min: ['pd', 'p_eva_neg', 'de'].includes(I.k) ? 0 : undefined, max: tope != null ? tope : I.k === 'p_eva_neg' ? 1 : undefined,
        splitNumber: 4, axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: c('--grilla') } },
        axisLabel: { color: c('--gris'), fontSize: 10.5, formatter: y => I.k === 'dias' ? NF[0].format(y) : I.k === 'de' ? NF[1].format(y) : ['margen_rep', 'pd', 'p_eva_neg'].includes(I.k) ? NF[I.k === 'margen_rep' ? 1 : 0].format(y * 100) + ' %' : NF[0].format(y) } },
      series: ser
    });
    ch.on('click', () => { location.hash = '#/' + I.ir[0][0]; });
    return ch;
  }

  /* ---------------------------------------------------------------- puente del FCFF (cascada) */
  function puente(el, f) {
    const c = tok(), ch = iniciar(el);
    const pasos = [
      ['NOPAT', f.nopat, 't', 'Resultado operativo después de impuestos, 12 meses'],
      ['Reinversión en capital', -f.dK, 'p', 'ΔK de cierre a cierre: clientes, stock, bienes de uso, menos proveedores sin costo'],
      ['FCFF', f.fcff, 't', 'Flujo libre de la empresa = NOPAT − ΔK'],
      ['Intereses netos', -f.interes_neto, 'p', 'Bancos y proveedores con costo, después del escudo fiscal'],
      [f.d_deuda >= 0 ? 'Deuda tomada' : 'Deuda pagada', f.d_deuda, 'p', 'Δ deuda con costo (bancos + proveedores con costo): positivo entra dinero, negativo se pagó'],
      ['FCFE', f.fcfe, 't', 'Flujo libre del accionista = FCFF − FCFD'],
      ['Dividendos', -f.dividendos, 'p', 'Retiros de los dueños (mayor, cuentas del patrimonio)'],
      ['Recompras', -f.recompras, 'p', 'No hubo recompra de acciones'],
      ['Caja excedente', -(f.d_excedente || 0), 'p', 'Lo que quedó en caja por encima de un mes de estructura (aumento = queda en la empresa)'],
      ['Inversiones no operativas', -(f.d_no_op || 0), 'p', 'Sociedades, UTE y cuenta comitente'],
      ['Medición del PN en USD', -(f.otros_pn || 0), 'p', 'Residuo, no es caja: (NOPAT − intereses) − ΔPN − dividendos. Junta la remedición del patrimonio en dólares, los resultados fuera del NOPAT y la diferencia entre el interés estimado (tasa × promedio) y el devengado'],
      ['Cierra', 0, 't', 'Cierra porque en cada cierre el capital por usos es igual al capital por fuentes']
    ];
    let acc = 0; const base = [], val = [], col = [];
    pasos.forEach(([n, v, t]) => {
      if (t === 't') { base.push(Math.min(0, v)); val.push(Math.abs(v)); col.push(n === 'Cierra' ? c('--gris2') : c('--c1')); acc = v; }
      else { const a = acc, b = acc + v; base.push(Math.min(a, b)); val.push(Math.abs(v)); col.push(v >= 0 ? c('--c3') : c('--baja')); acc = b; }
    });
    ch.setOption({
      animation: false, etq: Object.assign({}, ETQ0, { unidad: 'millones de dólares, 12 meses', mide: 'De dónde sale y a dónde va el flujo de fondos libre: NOPAT → FCFF → FCFE → destinos' }), textStyle: { fontFamily: c('--sans') }, grid: { left: 44, right: 12, top: 28, bottom: 70 },
      tooltip: { trigger: 'item', backgroundColor: c('--papel'), borderColor: c('--tinta'), textStyle: { color: c('--tinta'), fontSize: 12 },
        formatter: p => { const s = pasos[p.dataIndex]; return tip(s[0], [['Monto', MS(s[1])]], s[3]); } },
      xAxis: { type: 'category', data: pasos.map(p => p[0]), axisTick: { show: false }, axisLine: { lineStyle: { color: c('--tinta') } }, axisLabel: { color: c('--tinta2'), fontSize: 10.5, interval: 0, rotate: 32 } },
      yAxis: { type: 'value', axisLine: { show: false }, splitLine: { lineStyle: { color: c('--grilla') } }, axisLabel: { color: c('--gris'), fontSize: 10.5, formatter: y => NF[0].format(y) } },
      series: [{ type: 'bar', stack: 'a', data: base, itemStyle: { color: 'transparent' }, silent: true },
        { type: 'bar', stack: 'a', barWidth: '58%', data: val.map((y, i) => ({ value: y, itemStyle: { color: col[i] } })),
          label: { show: true, position: 'top', fontSize: 10.5, fontWeight: 600, color: c('--tinta'), formatter: p => Math.abs(pasos[p.dataIndex][1]) < 0.005 ? (pasos[p.dataIndex][0] === 'Cierra' ? '0,00' : '–') : MS(pasos[p.dataIndex][1]) },
          labelLayout: { hideOverlap: true } }]
    });
    return ch;
  }

  /* ---------------------------------------------------------------- historia por ejercicio: FCFD + FCFE = FCFF */
  function historia(el, d) {
    const c = tok(), ch = iniciar(el);
    const filas = d.meses.filter(f => f.ym.slice(5) === '06' && f.tipo === 'real').concat(d.meses.filter(f => f.ym === d.presentable || f.ym === d.horizonte));
    const cats = filas.map(f => f.ym === d.presentable && f.ym.slice(5) !== '06' ? '12m ' + fm(f.ym) : f.tipo === 'proyectado' ? 'Proy. ' + fm(f.ym) : ejL(f.ej));
    const est = (k, color) => filas.map((f, i) => ({ value: f[k], itemStyle: { color, opacity: f.ym === d.presentable ? 1 : 0.45 } }));
    ch.setOption({
      animation: false, etq: { lectura: false, nota: false, reglas: false, ref: false, unidad: 'millones de dólares por ejercicio', mide: 'A dónde fue el flujo de fondos libre: a los acreedores (FCFD) y al accionista (FCFE)' }, textStyle: { fontFamily: c('--sans') }, grid: { left: 44, right: 12, top: 34, bottom: 30 },
      legend: { top: 0, left: 0, icon: 'rect', itemWidth: 10, itemHeight: 10, textStyle: { color: c('--tinta2'), fontSize: 11.5 }, data: ['FCFD: a acreedores', 'FCFE: al accionista', 'FCFF'] },
      tooltip: { trigger: 'axis', backgroundColor: c('--papel'), borderColor: c('--tinta'), textStyle: { color: c('--tinta'), fontSize: 12 },
        formatter: ps => { const f = filas[ps[0].dataIndex]; return tip(cats[ps[0].dataIndex] + (f.tipo === 'proyectado' ? ' (proyección)' : ''), [['NOPAT', M(f.nopat)], ['− ΔK', MS(-f.dK)], ['= FCFF', MS(f.fcff)], ['FCFD = intereses − Δdeuda', M(f.interes_neto) + ' − ' + M(f.d_deuda) + ' = ' + MS(f.fcfd)], ['FCFE = FCFF − FCFD', MS(f.fcfe)], ['Dividendos', M(f.dividendos)]], 'Positivo: sale dinero hacia ese destino. Negativo: ese destino puso dinero.'); } },
      xAxis: { type: 'category', data: cats, axisTick: { show: false }, axisLine: { lineStyle: { color: c('--tinta') } }, axisLabel: { color: c('--tinta2'), fontSize: 10.5, interval: 0, hideOverlap: true } },
      yAxis: { type: 'value', axisLine: { show: false }, splitLine: { lineStyle: { color: c('--grilla') } }, axisLabel: { color: c('--gris'), fontSize: 10.5, formatter: y => NF[0].format(y) } },
      series: [
        { name: 'FCFD: a acreedores', type: 'bar', stack: 's', data: est('fcfd', c('--c4')), barWidth: '56%', itemStyle: { color: c('--c4') } },
        { name: 'FCFE: al accionista', type: 'bar', stack: 's', data: est('fcfe', c('--c1')), itemStyle: { color: c('--c1') } },
        { name: 'FCFF', type: 'line', data: filas.map(f => f.tipo === 'proyectado' ? { value: f.fcff, symbol: 'emptyCircle', itemStyle: { borderType: 'dotted', borderWidth: 2, color: c('--papel'), borderColor: c('--tinta') } } : f.fcff), symbol: 'circle', symbolSize: 7, lineStyle: { width: 0 }, itemStyle: { color: c('--tinta') },
          label: { show: true, position: 'top', fontSize: 10.5, fontWeight: 700, color: c('--tinta'), formatter: p => NF[1].format(p.value) }, labelLayout: { moveOverlap: 'shiftY', hideOverlap: true } }]
    });
    return ch;
  }


  /* ---------------------------------------------------------------- la economía: series mensuales con rótulo al final (sin superposición) */
  function macro(el, d, sel, series, o) {
    const c = tok(), ch = iniciar(el);
    const cats = [];
    for (let ym = o.desde; ym <= d.presentable; ym = sumaM(ym, 1)) cats.push(ym);
    const si = cats.indexOf(sel);
    const ini12 = si >= 0 ? Math.max(0, si - 12) : -1;
    const ser = [];
    if (o.anio) ser.push({ name: series[0].n + ' un año antes', type: 'line', data: cats.map(ym => { const v = series[0].d[sumaM(ym, -12)]; return v == null ? null : v; }), symbol: 'none', connectNulls: true, silent: true,
      lineStyle: { color: c('--gris'), width: 1, type: [3, 3] }, z: 1, endLabel: { show: true, formatter: p => 'un año antes ' + o.fmt(p.value), color: c('--gris'), fontSize: 10 }, labelLayout: { moveOverlap: 'shiftY' } });
    if (si >= 0) ser.push({ name: series[0].n + ' (anterior)', type: 'line', data: cats.map((ym, i) => i <= ini12 && series[0].d[ym] != null ? series[0].d[ym] : null), symbol: 'none', connectNulls: true, silent: true,
      lineStyle: { color: c(series[0].color), width: 1.3, opacity: 0.45 }, z: 2 });
    series.forEach((x, k) => ser.push({
      name: x.n, type: 'line', data: cats.map((ym, i) => x.d[ym] == null || (k === 0 && si >= 0 && i < ini12) ? null : x.d[ym]), symbol: 'none', connectNulls: true,
      lineStyle: { color: c(x.color), width: x.ancho || 1.8 }, itemStyle: { color: c(x.color) }, z: x.z || 3,
      endLabel: { show: true, formatter: p => x.n + ' ' + o.fmt(p.value), color: c(x.color), fontSize: 10.5, fontWeight: 600 },
      labelLayout: { moveOverlap: 'shiftY' }
    }));
    ser[0].markLine = { silent: true, symbol: 'none', lineStyle: { color: c('--gris2'), type: 'dotted' }, label: { show: false }, data: si >= 0 ? [{ xAxis: si }] : [] };
    if (o.cero) ser[0].markLine.data.push({ yAxis: 0, lineStyle: { color: c('--tinta'), type: 'solid', width: 1 } });
    ch.setOption({
      animation: false, etq: Object.assign({}, ETQ0), textStyle: { fontFamily: c('--sans') }, grid: { left: 42, right: o.derecha || 118, top: 14, bottom: 24 },
      tooltip: { trigger: 'axis', backgroundColor: c('--papel'), borderColor: c('--tinta'), textStyle: { color: c('--tinta'), fontSize: 12 },
        formatter: ps => tip(fmL(cats[ps[0].dataIndex]), ps.filter(q => q.value != null).map(q => [q.seriesName, o.fmt(q.value)]), o.nota) },
      xAxis: { type: 'category', data: cats, boundaryGap: false, axisTick: { show: false }, axisLine: { lineStyle: { color: c('--tinta') } },
        axisLabel: { color: c('--gris'), fontSize: 10.5, interval: i => cats[i].slice(5) === '06' && (+cats[i].slice(2, 4)) % 2 === 0, formatter: ym => ejL(+ym.slice(0, 4)) } },
      yAxis: { type: 'value', scale: true, splitNumber: 4, axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: c('--grilla') } },
        axisLabel: { color: c('--gris'), fontSize: 10.5, formatter: o.eje } },
      series: ser
    });
    return ch;
  }

  /* ---------------------------------------------------------------- DESAB contra comparables y sector: ROIC por año */
  function competencia(el, d) {
    /* DESAB: EJ25 → EJ26 en trazo pleno (lo actual), lo anterior liviano; proyección en línea de puntos; referencia: comparables y sector */
    const c = tok(), ch = iniciar(el);
    const anios = []; for (let y = 2016; y <= 2027; y++) anios.push(String(y));
    const PISO = -0.15;
    const jun = {}; d.meses.forEach(f => { if (f.tipo === 'real' && f.ym.slice(5) === '06') jun[f.ym.slice(0, 4)] = f; });
    const h = d.meses[d.meses.length - 1], u = d.meses.find(f => f.ym === d.presentable);
    const desabPas = anios.map(y => jun[y] && y <= '2025' ? jun[y].roic : null);
    const desab = anios.map(y => !jun[y] || y < '2025' ? null : y === '2026' ? { value: jun[y].roic, label: { show: true, position: 'bottom', distance: 8, formatter: () => 'DESAB EJ26 ' + P(jun[y].roic), color: c('--c1'), fontSize: 11, fontWeight: 700 } } : jun[y].roic);
    const proyD = anios.map(y => y === '2026' ? (jun[y] ? jun[y].roic : null) : y === '2027' ? h.roic : null);
    const cols = ['--c3', '--c4', '--c5', '--c8', '--gris2'];
    const emp = ((d.comparables || {}).empresas || []);
    const ser = [
      { name: 'DESAB, ejercicios anteriores', type: 'line', data: desabPas, symbol: 'circle', symbolSize: 4, connectNulls: true, silent: true, lineStyle: { color: c('--c1'), width: 1.5, opacity: 0.5 }, itemStyle: { color: c('--c1'), opacity: 0.6 }, z: 5 },
      { name: 'DESAB (ROIC oficial, ejercicio a junio)', type: 'line', data: desab, symbol: 'circle', symbolSize: 5, connectNulls: true, showAllSymbol: true, lineStyle: { color: c('--c1'), width: 2.6 }, itemStyle: { color: c('--c1') }, z: 6 },
      { name: 'DESAB proyección', type: 'line', data: proyD, symbol: 'circle', symbolSize: 5, showAllSymbol: true, lineStyle: { color: c('--c1'), width: 2, type: [2, 3] }, itemStyle: { color: c('--c1') }, z: 6,
        endLabel: { show: true, formatter: () => 'proy. ' + fm(d.horizonte) + ' ' + P(h.roic), color: c('--c1'), fontSize: 10.5 }, labelLayout: { moveOverlap: 'shiftY' } }
    ].concat(emp.map((e, i) => ({
      name: e.empresa, type: 'line', connectNulls: true, symbol: 'circle', symbolSize: 3,
      data: anios.map(y => { const a = e.anios[y]; return a && a.roic != null ? Math.max(PISO, a.roic / 100) : null; }),
      lineStyle: { color: c(cols[i % cols.length]), width: 1.3 }, itemStyle: { color: c(cols[i % cols.length]) },
      endLabel: { show: true, formatter: q => e.empresa + ' ' + (q.value <= PISO ? '(PN negativo)' : P(q.value)), color: c(cols[i % cols.length]), fontSize: 10.5 },
      labelLayout: { moveOverlap: 'shiftY' }
    })));
    const sec = ((d.comparables || {}).sector || []).filter(r => /Farming|Distributors/.test(r.quien));
    ser[1].markLine = { silent: true, symbol: 'none', label: { position: 'insideStartTop', fontSize: 10, color: c('--gris') },
      data: sec.map(r => ({ yAxis: r.roic, lineStyle: { color: c('--sube'), type: [4, 3], width: 1 }, label: { formatter: (/Farming/.test(r.quien) ? 'sector agro EE. UU.' : 'distribuidores EE. UU.') + ' ' + P(r.roic) + ' (ene-26)' } }))
        .concat([{ yAxis: 0, lineStyle: { color: c('--tinta'), type: 'solid', width: 1 }, label: { show: false } }]) };
    ch.setOption({
      animation: false, etq: Object.assign({}, ETQ0, { unidad: 'porcentaje (ROIC anual)', mide: 'ROIC de DESAB contra comparables y sector, por año' }), textStyle: { fontFamily: c('--sans') }, grid: { left: 44, right: 190, top: 16, bottom: 30 },
      tooltip: { trigger: 'axis', backgroundColor: c('--papel'), borderColor: c('--tinta'), textStyle: { color: c('--tinta'), fontSize: 12 },
        formatter: ps => tip(anios[ps[0].dataIndex] === '2027' ? 'Proyección ' + fm(d.horizonte) : 'Año ' + anios[ps[0].dataIndex] + ' (DESAB: ejercicio a junio)',
          ps.filter(q => q.value != null).map(q => [q.seriesName, q.value <= PISO ? 'patrimonio negativo' : P(q.value)]), 'Comparables: ejercicio calendario (Lavoro, a junio); 2026 = último dato publicado. ROIC según S&P Global MI; DESAB, ROIC oficial del EVA.') },
      xAxis: { type: 'category', data: anios, axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: c('--gris'), fontSize: 10.5 } },
      yAxis: { type: 'value', min: -0.2, max: 0.30, splitNumber: 4, axisLine: { show: false }, splitLine: { lineStyle: { color: c('--grilla') } }, axisLabel: { color: c('--gris'), fontSize: 10.5, formatter: y => NF[0].format(y * 100) + ' %' } },
      series: ser
    });
    return ch;
  }

  /* ---------------------------------------------------------------- flujograma de Merton (SVG) */
  function flujograma(f, mm, sens) {
    const nodo = (x, y, w, t, v, s, cls, ir) => `<g class="sx-n ${cls || ''}" ${ir ? `data-ir="${ir}"` : ''} transform="translate(${x},${y})"><rect width="${w}" height="64" rx="0"/>
      <text x="10" y="18" class="sx-t">${E(t)}</text><text x="10" y="40" class="sx-v">${E(v)}</text><text x="10" y="56" class="sx-s">${E(s)}</text></g>`;
    const fl = (x1, y1, x2, y2, t) => { const mx = (x1 + x2) / 2; return `<path class="sx-f" d="M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2 - 6},${y2}" marker-end="url(#sx-pf)"/>${t ? `<text class="sx-ft" x="${mx}" y="${(y1 + y2) / 2 - 4}" text-anchor="middle">${E(t)}</text>` : ''}`; };
    const W = 1100, c1 = 0, c2 = 290, c3 = 580, c4 = 860, w = 220;
    const s = `<svg viewBox="0 0 ${W} 470" class="sx-svg" role="img" aria-label="Flujograma de Merton">
      <defs><marker id="sx-pf" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L8,4 L0,8 z" class="sx-pm"/></marker></defs>
      <text class="sx-col" x="${c1}" y="14">Los indicadores</text><text class="sx-col" x="${c2}" y="14">Insumos de Merton</text><text class="sx-col" x="${c3}" y="14">Distancia al default</text><text class="sx-col" x="${c4}" y="14">Solvencia</text>
      ${nodo(c1, 30, w, '1 · EVA (12 meses)', MS(f.eva), 'valor presente: EVA ÷ WACC = ' + MS(mm.mva, 1), '', 'formacion-valor')}
      ${nodo(c1, 112, w, '2-3 · Margen × rotación', P(f.margen_rep, 2) + ' · ' + D(f.dias), 'EBITDA ' + M(mm.ebitda) + ' × 6,2 (comparables)', '', 'capital-empleado')}
      ${nodo(c1, 194, w, '4 · FCFF', MS(f.fcff), f.fcfd < 0 ? 'faltó caja: entró deuda ' + M(-f.fcfd) : 'sobró caja: pagó ' + M(f.fcfd), '', 'flujos')}
      ${nodo(c1, 276, w, '5 · Deuda con costo ÷ PN', X(f.de), 'bancos ' + M(mm.f_banco, 1) + ' (' + M(f.tasa0_p, 2) + ' a tasa 0) · prov. c/costo ' + M(mm.f_prov_con / 0.8, 1), '', 'limites-deuda')}
      ${nodo(c1, 358, w, '7 · Riesgo: EMBI y volatilidad', P(mm.sigma_A, 1) + ' σ de activos', 'industria ' + P(mm.sigma_ind, 0) + ' + país ' + P(mm.sigma_pais, 1), '', 'manual-riesgo')}
      ${nodo(c2, 70, w, 'V · valor de los activos', M(mm.V, 1), mm.piso ? 'operativo en el piso: 72 % del capital (capital + EVA ÷ WACC no llega)' : '55 % capital + EVA ÷ WACC · 45 % EBITDA × 6,2 · + ' + NF[1].format(mm.no_op) + ' no op.', 'sx-ins')}
      ${nodo(c2, 236, w, 'F · punto de default', M(mm.F, 1), 'bancos + 80 % prov. con costo + 35 % sin costo', 'sx-ins')}
      ${nodo(c2, 358, w, 'σ y μ · riesgo y deriva', P(mm.sigma_A, 1) + ' · ' + P(mm.mu, 1), 'μ = rf + ½ (ROIC repetible − rf)', 'sx-ins')}
      ${nodo(c3, 194, w, 'DD = [ln(V/F) + (μ − σ²/2)] ÷ σ', NF[2].format(mm.dd) + ' desvíos', 'ln(V/F) = ' + NF[2].format(mm.ln_vf) + ' · palanca F/V ' + P(mm.palanca_VF, 0), 'sx-dd')}
      ${nodo(c4, 150, w - 10, 'PD a un año = N(−DD)', P(mm.pd, 2), 'calificación ' + mm.rating + ' (Merton agro)', 'sx-pd sx-' + mm.sem, 'merton')}
      ${nodo(c4, 250, w - 10, 'Valor del riesgo de default', M(mm.put_default, 2), 'put de Merton · spread implícito ' + P(mm.spread_credito, 2), 'sx-pd', 'trilema')}
      ${fl(c1 + w, 62, c2, 96, 'EVA → valor')}${fl(c1 + w, 144, c2, 108, 'EBITDA → valor')}
      ${fl(c1 + w, 226, c2, 262, 'caja → deuda')}${fl(c1 + w, 308, c2, 274, 'palanca → F')}
      ${fl(c1 + w, 390, c2, 390, '')}
      ${fl(c2 + w, 102, c3, 214, 'ln V')}${fl(c2 + w, 268, c3, 226, 'ln F')}${fl(c2 + w, 390, c3, 240, 'σ, μ')}
      ${fl(c3 + w, 226, c4, 182, '')}${fl(c3 + w, 226, c4, 282, '')}
    </svg>`;
    const mx = Math.max(...sens.map(x => Math.abs(x.d_dd)), 0.01);
    const tab = `<table class="t sx-sens"><thead><tr><th>Si cambia…</th><th>Cambio en la distancia al default</th><th></th><th>PD a un año</th></tr></thead><tbody>
      ${sens.map(x => `<tr><td>${E(x.palanca)}</td><td>${(x.d_dd > 0 ? '+' : x.d_dd < 0 ? '−' : '') + NF[2].format(Math.abs(x.d_dd))} σ</td>
        <td style="width:180px"><span class="sx-bar ${x.d_dd >= 0 ? 'p' : 'n'}" style="width:${Math.round(Math.abs(x.d_dd) / mx * 160)}px"></span></td><td>${P(x.pd, 2)}</td></tr>`).join('')}</tbody></table>`;
    return s + tab;
  }

  const CSS = `<style>
    .sx-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(380px,100%),1fr));gap:6px 30px}
    .sx-ind{padding-top:14px;border-top:1px solid var(--tinta);position:relative;margin-bottom:22px}
    .sx-ind:before{content:"";position:absolute;left:0;top:-1px;width:22px;height:6px;background:var(--roja)}
    .sx-ind .sx-eje{font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--gris);font-weight:600}
    .sx-ind h3{font-family:var(--sans);font-size:16px;font-weight:700;margin:2px 0 0;color:var(--tinta)}
    .sx-ind .sx-q{font-family:var(--serif);font-style:italic;color:var(--tinta2);font-size:14px;margin:0 0 6px}
    .sx-cif{display:flex;gap:22px;align-items:baseline;flex-wrap:wrap;margin:4px 0 2px}
    .sx-cif .v{font-family:var(--serif);font-size:28px;font-weight:700;letter-spacing:-.02em;color:var(--c1)}
    .sx-cif .v.no{color:var(--baja)} .sx-cif .v.ok{color:var(--sube)}
    .sx-cif .o{font-size:12px;color:var(--tinta2)} .sx-cif .o b{font-variant-numeric:tabular-nums}
    .sx-ind .sub{font-size:12px;color:var(--gris);margin:0}
    .sx-ind .lienzo{height:200px;cursor:pointer}
    .sx-ind .lee{font-size:13px;line-height:1.45;color:var(--tinta2);margin:4px 0 4px;max-width:560px}
    .sx-ind .sx-sec{color:var(--gris);font-size:12.5px} .sx-ind .sx-sec span{font-size:10.5px;letter-spacing:.06em;text-transform:uppercase;font-weight:600;color:var(--tinta2);margin-right:4px}
    .sx-ind .ir{font-size:12px} .sx-ind .ir a{margin-right:12px}
    .sx-ley{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;color:var(--tinta2);margin:6px 0 14px}
    .sx-ley i{display:inline-block;width:22px;height:0;border-top:2.2px solid var(--c1);vertical-align:middle;margin-right:6px}
    .sx-ley i.p{border-top-style:dotted} .sx-ley i.pas{border-top:1.4px solid var(--c1);opacity:.45} .sx-ley i.s{border-top:1.2px dashed var(--gris)} .sx-ley-c{font-size:11.5px;gap:4px 14px;margin:4px 0 2px} .sx-ley i.m{border-top:1.4px dashed var(--sube)} .sx-ley i.r{border-top:1.2px solid var(--c4)} .sx-ley i.a{border:0;height:10px;width:16px;background:var(--tinte)}
    .sx-tab td:first-child{white-space:normal;min-width:190px} .sx-tab td.s{font-size:12px;color:var(--tinta2);white-space:normal;text-align:left;min-width:220px}
    .sx-svg{width:100%;height:auto;max-height:520px;font-family:var(--sans)}
    .sx-n rect{fill:var(--papel);stroke:var(--tinta);stroke-width:1}
    .sx-n.sx-ins rect{stroke:var(--c1)} .sx-n.sx-dd rect{stroke:var(--c1);stroke-width:2} .sx-n.sx-pd rect{stroke:var(--tinta);stroke-width:2}
    .sx-n[data-ir]{cursor:pointer} .sx-n[data-ir]:hover rect{fill:var(--tinte)}
    .sx-t{font-size:11.5px;font-weight:700;fill:var(--tinta)} .sx-v{font-family:var(--serif);font-size:18px;font-weight:700;fill:var(--c1)} .sx-s{font-size:10px;fill:var(--gris)}
    .sx-ok .sx-v{fill:var(--sube)} .sx-no .sx-v{fill:var(--baja)} .sx-av .sx-v{fill:var(--av)}
    .sx-f{fill:none;stroke:var(--gris2);stroke-width:1.2} .sx-pm{fill:var(--gris2)} .sx-ft{font-size:10px;fill:var(--gris)}
    .sx-col{font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;fill:var(--gris);font-weight:600}
    .sx-bar{display:inline-block;height:9px;vertical-align:middle} .sx-bar.p{background:var(--c1)} .sx-bar.n{background:var(--baja)}
    .sx-dos{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:0 30px} @media (max-width:980px){.sx-dos{grid-template-columns:1fr}}
    .sx-rec{border-top:1px solid var(--tinta);border-bottom:1px solid var(--tinta);padding:12px 0;margin:18px 0;font-size:13.5px;line-height:1.5;max-width:1000px}
    .sx-rec.esp{border-color:var(--sube)}
    @media (max-width:700px){.sx-cif .v{font-size:23px}}
  </style>`;

  /* ---------------------------------------------------------------- vista */
  async function vista(app, ctx) {
    const { api, cache, S, encab } = ctx;
    const d = await (cache ? cache('sintesis', () => api('/api/pentagono/sintesis')) : api('/api/pentagono/sintesis'));
    const ms = d.meses, idx = {}; ms.forEach((f, i) => { idx[f.ym] = i; });
    const real = ms.filter(f => f.tipo === 'real');
    let sel = S && S.mes && S.mes <= d.presentable ? S.mes : d.presentable;
    if (!(sel in idx)) sel = sel < real[0].ym ? real[0].ym : d.presentable;
    const f = ms[idx[sel]], a = ms[idx[sel] - 12], h = ms[ms.length - 1];
    const fuera = S && S.mes && S.mes > d.presentable;
    const per = '12 meses a ' + fm(sel), perP = fm(ms[idx[d.presentable] + 1] && ms[idx[d.presentable] + 1].ym) + ' a ' + fm(d.horizonte);
    const j16 = ms.find(x => x.ym === '2016-06'); const R16 = j16 && j16.de;
    IND.forEach(I => { if (I.ref16) { I.meta = () => R16; if (!I._b) I._b = I.bien; I.bien = (v, ff) => I._b(v, ff, R16); } });
    const estados = IND.map(I => I.bien(f[I.k], f));
    const nBien = estados.filter(Boolean).length;
    const tit = `${per[0].toUpperCase() + per.slice(1)}: EVA ${MS(f.eva)} USD, FCFF ${MS(f.fcff)} USD y probabilidad de default ${P(f.pd, 1)} (${f.rating}, Merton agro)`;
    const baj = `${nBien} de los 7 indicadores ${nBien === 1 ? "está" : "están"} dentro de su referencia. Margen repetible ${P(f.margen_rep, 2)} (referencia ${P(f.margen_eq, 2)}), capital ${D(f.dias)} de venta (referencia ${D(f.dias_eq)}), deuda con costo ${X(f.de, 1)} el patrimonio y P(EVA < 0) ${P(f.p_eva_neg, 0)}. Proyección a ${fm(d.horizonte)} sin decisiones nuevas: EVA ${MS(h.eva)} USD.`;
    const fila = I => `<tr><td><b>${IND.indexOf(I) + 1} · ${I.n}</b><div class="chico" style="font-size:11px;color:var(--gris)">${I.eje}</div></td>
      <td>${a ? I.fmt(a[I.k]) + (I.k === 'p_eva_neg' ? ' (Φ)' : '') : '–'}</td><td><b>${I.fmt(f[I.k])}</b>${I.k === 'p_eva_neg' && f.p_eva_metodo ? ' (MC)' : ''}</td><td>${I.fmt(h[I.k])}${I.k === 'p_eva_neg' ? ' (Φ)' : ''}</td><td>${I.meta(f) == null ? '–' : I.fmt(I.meta(f))}</td>
      <td><span class="sem ${I.bien(f[I.k], f) ? 'ok' : 'nd'}"></span></td><td class="s">${E(I.q)}</td></tr>`;
    const tarjeta = (I, i) => `<div class="sx-ind" id="sx-${I.k}">
      <div class="sx-eje">${i + 1} · ${I.eje}</div><h3>${I.n}</h3><p class="sx-q">${E(I.q)}</p>
      <div class="sx-cif"><span class="v">${I.fmt(f[I.k])}</span>
        <span class="o">un año antes <b>${a ? I.fmt(a[I.k]) : '–'}</b>${I.k === 'p_eva_neg' ? ' (Φ)' : ''}</span><span class="o">proyección ${fm(d.horizonte)} <b>${I.fmt(h[I.k])}</b>${I.k === 'p_eva_neg' ? ' (Φ; hoy Φ ' + P(f.p_eva_neg_phi, 0) + ')' : ''}</span>
        ${I.meta(f) != null ? `<span class="o">${E(I.metaTxt)} <b>${I.fmt(I.meta(f))}</b></span>` : ''}</div>
      <p class="sub">${E(I.u)} · ${per} · punteado: proyección ${perP}</p>
      <div class="sx-ley sx-ley-c"><span><i></i>últimos 12 meses</span><span><i class="pas"></i>ejercicios anteriores (junio)</span><span><i class="p"></i>proyección</span><span><i class="m"></i>${E(I.refTxt || I.metaTxt)}</span>${I.sec && I.sec(CX) ? `<span><i class="s"></i>${E(I.sec(CX).n)}</span>` : ''}${I.extra ? `<span><i class="r"></i>${E(I.extra.n)}</span>` : ''}</div>
      <div class="lienzo" id="sx-g-${I.k}"></div>
      <p class="lee">${I.lee(f, a)}</p>
      ${I.sector && I.sector(f, d, CX) ? `<p class="lee sx-sec"><span>Sector y competencia</span> ${E(I.sector(f, d, CX))}</p>` : ''}
      <div class="ir">Por qué → ${I.ir.map(([r, t]) => `<a href="#/${r}">${E(t)}</a>`).join('')}</div></div>`;
    const dest = [['Reinvertido en el capital operativo', f.dK], ['Pagado a acreedores (intereses netos)', f.interes_neto], [f.d_deuda >= 0 ? 'Deuda tomada (entró dinero)' : 'Deuda pagada (salió dinero)', -f.d_deuda],
      ['Retirado por los dueños (dividendos)', f.dividendos], ['Recompra de acciones', f.recompras], ['Quedó en caja excedente', f.d_excedente || 0], ['Invertido fuera de la operación', f.d_no_op || 0], ['Diferencia de medición del PN en USD (residuo; no es caja)', f.otros_pn || 0]];
    const sumaDest = dest.reduce((s, x) => s + x[1], 0);
    const destA = a ? [a.dK, a.interes_neto, -a.d_deuda, a.dividendos, a.recompras, a.d_excedente || 0, a.d_no_op || 0, a.otros_pn || 0] : [];
    const det = (d.detalle[sel] || {}).dK_usos || {};
    const mm = (d.detalle[sel] || {}).merton || d.flujograma.merton;
    const mtri = (d.controles.merton_vs_trilema || []).find(x => x.ej === 2026);
    const CP = d.comparables || {}, SEC = CP.sector || [], MAC = (d.macro || {}).series || {};
    const CX = { sec: k => SEC.find(r => k === 'agro' ? /Farming/.test(r.quien) : /Distributors/.test(r.quien)),
      c: (t, y, k) => { const e = (CP.empresas || []).find(x => x.ticker === t); const a = e && e.anios[String(y)]; return a ? a[k] : null; },
      desab26: SEC.find(r => r.quien === 'DESAB EJ26'), embi: ym => (MAC.embi || {})[ym] };

    app.innerHTML = CSS + `${encab('Síntesis · los siete indicadores de la Dirección', E(tit), E(baj))}
      ${fuera ? `<p class="nota">El mes elegido (${fmL(S.mes)}) todavía no está cerrado: la síntesis muestra el último mes presentable, ${fmL(d.presentable)}.</p>` : ''}
      <div class="tabla-env" style="max-height:none"><table class="t sx-tab"><thead><tr><th>Indicador</th><th>Un año antes</th><th>${E(per)}</th><th>Proyección ${fm(d.horizonte)}</th><th>Referencia</th><th></th><th style="text-align:left">Qué pregunta</th></tr></thead>
        <tbody>${IND.map(fila).join('')}</tbody></table></div>
      <p class="nota">Rentabilidad (1–2), liquidez (3–4), solvencia (5–6) y riesgo (7). El punto indica si el indicador está dentro de su referencia (columna «Referencia»). Todo en dólares y en 12 meses móviles. Clic en cualquier gráfico para ver las causas.</p>

      <div class="regla-roja"></div><div class="sobre">La marcha</div>
      <h2 class="tit2" style="margin-top:0">Los siete indicadores, ${E(per)}: ${nBien} dentro de su referencia</h2>
      <div class="sx-ley"><span><i></i>últimos 12 meses, hasta ${E(fm(sel))} (pleno)</span><span><i class="pas"></i>ejercicios anteriores, cierre de junio</span><span><i style="opacity:.25;border-top-width:1px"></i>mes a mes, 12 meses móviles</span><span><i class="p"></i>proyección ${E(perP)}</span><span><i class="m"></i>referencia de cada indicador (verde)</span><span><i class="a"></i>zona proyectada</span></div>
      <div class="sx-grid">${IND.map(tarjeta).join('')}</div>

      <div class="regla-roja"></div><div class="sobre">Liquidez · FCFF = FCFE + FCFD</div>
      <h2 class="tit2" style="margin-top:0">${E(per[0].toUpperCase() + per.slice(1))}: FCFF ${MS(f.fcff)} USD = FCFD ${MS(f.fcfd)} + FCFE ${MS(f.fcfe)}; dividendos ${M(f.dividendos)}</h2>
      <div class="sx-dos">
        <div class="graf"><h3>De dónde vino y adónde fue el dinero</h3><p class="sub">M USD · ${E(per)} · verde: entra o suma; rojo: sale o resta · cierra en cero</p><div class="lienzo" id="sx-puente" style="height:360px"></div>
          <div class="fuente">Fuente: EVA oficial del 01/12/2026 (NOPAT), capital empleado de cierre (usos = fuentes), mayor de las cuentas del patrimonio (dividendos).</div></div>
        <div><table class="t" style="margin-top:14px"><thead><tr><th style="text-align:left">Destino del NOPAT</th><th>${E(per)}</th><th style="color:var(--gris)">un año antes</th></tr></thead><tbody>
          ${dest.map(([n, v], k) => `<tr><td class="izq">${E(n)}</td><td><b>${MS(v)}</b></td><td style="color:var(--gris)">${a ? MS(destA[k]) : '–'}</td></tr>`).join('')}
          <tr class="tot"><td class="izq">Generado: NOPAT</td><td>${MS(sumaDest)}</td><td style="color:var(--gris)">${a ? MS(a.nopat) : '–'}</td></tr></tbody></table>
          <p class="nota">NOPAT ${M(f.nopat)} = reinversión ${MS(f.dK)} + FCFF ${MS(f.fcff)}; FCFF = FCFD ${MS(f.fcfd)} + FCFE ${MS(f.fcfe)}. Control: diferencia ${NF[2].format(Math.abs(f.nopat - sumaDest))} M.</p>
          <table class="t" style="margin-top:10px"><thead><tr><th style="text-align:left">Reinversión en capital, por uso</th><th>Δ 12 meses</th></tr></thead><tbody>
          ${Object.entries(det).filter(([, v]) => Math.abs(v) >= 0.005).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])).map(([k, v]) => `<tr><td class="izq">${E(k)}</td><td>${MS(v)}</td></tr>`).join('')}
          <tr class="tot"><td class="izq">Δ capital empleado</td><td>${MS(f.dK)}</td></tr></tbody></table></div>
      </div>
      <div class="graf" style="margin-top:22px"><h3>FCFF = FCFD + FCFE, por ejercicio</h3><p class="sub">M USD · ejercicios julio a junio, ${E(per)} y proyección a ${fm(d.horizonte)} · barras plenas: el período actual; claras: ejercicios anteriores; círculo punteado: FCFF proyectado (FCFD y FCFE sin proyección) · positivo: sale dinero hacia ese destino; negativo: ese destino puso dinero</p>
        <div class="lienzo" id="sx-hist" style="height:330px"></div>
        <div class="fuente">El único retiro de los dueños registrado desde EJ13 es la desafectación de reserva de ${M((d.duenos || {})['2023-07'] || 0)} de julio de 2023 (EJ24). No hubo recompras de acciones ni aportes en efectivo.</div></div>

      <div class="regla-roja"></div><div class="sobre">Solvencia · Merton adaptado a empresa que no cotiza</div>
      <h2 class="tit2" style="margin-top:0">Distancia al default ${NF[2].format(mm.dd)} desvíos (${E(mm.rating)}, Merton agro): valor de los activos ${M(mm.V, 1)} USD contra un punto de default de ${M(mm.F, 1)} USD</h2>
      <p class="nota" style="max-width:1000px">DESAB no cotiza, así que el valor de sus activos no sale de la bolsa: se arma con el capital más el valor presente del EVA (EVA ÷ WACC) y con un múltiplo de EBITDA de comparables, más los activos no operativos. El punto de default suma la deuda que se retira primero en una crisis agro: bancos, 80 % de los proveedores con costo y 35 % de los sin costo. La volatilidad combina la de la industria con la del riesgo país (EMBI). Clic en cada caja para ver la pantalla que la explica.</p>
      ${flujograma(f, mm, d.flujograma.sens)}
      <p class="nota">Sensibilidades medidas a ${fmL(d.presentable)} con la misma función de Merton. Leer: si el EVA mejora 1 M por año, la distancia al default sube lo que indica la barra; con PD más baja, la calificación mejora.
        Control: con las cifras del EVA oficial coherente, EJ26 da DD ${mtri ? NF[2].format(mtri.dd_sintesis) : '–'} (PD ${mtri ? P(mtri.pd_sintesis, 1) : '–'}); el trilema, que todavía usa el EVA bruto, da ${mtri ? NF[2].format(mtri.dd_trilema) : '–'} (PD ${mtri ? P(mtri.pd_trilema, 1) : '–'}). Misma calificación.</p>


      <div class="regla-roja"></div><div class="sobre">La economía</div>
      <h2 class="tit2" style="margin-top:0">${(() => { const va = MAC.emae_agro || {}, k = Object.keys(va).filter(x => x <= sel).pop(); const vy = f.venta_yoy; return k ? `En ${E(per)} la venta de DESAB ${vy >= 0 ? 'creció' : 'cayó'} ${P(Math.abs(vy || 0))} y la actividad agropecuaria ${va[k] >= 0 ? 'creció' : 'cayó'} ${P(Math.abs(va[k]))} (a ${fm(k)})` : 'La economía'; })()}</h2>
      <div class="sx-grid">
        <div class="graf"><h3>Venta de DESAB contra la actividad</h3><p class="sub">% de variación interanual del promedio de 12 meses · ${E(per)} · referencias: actividad agropecuaria y economía (INDEC)</p><div class="lienzo" id="sx-mac-act" style="height:230px"></div><div class="fuente">Fuente: INDEC, EMAE y EMAE agropecuario; venta de DESAB en USD.</div></div>
        <div class="graf"><h3>Riesgo país</h3><p class="sub">puntos básicos, promedio del mes · ${E(per)} · referencia: el mismo mes del año anterior (línea de trazos)</p><div class="lienzo" id="sx-mac-embi" style="height:230px"></div><div class="fuente">Fuente: EMBI Argentina, argentinadatos.com (serie diaria desde 2019). El costo de capital usa su propio promedio del EMBI.</div></div>
        <div class="graf"><h3>Dólar real multilateral</h3><p class="sub">índice ITCRM, promedio del mes; más alto = peso más barato · ${E(per)} · referencia: el mismo mes del año anterior</p><div class="lienzo" id="sx-mac-tcr" style="height:230px"></div><div class="fuente">Fuente: BCRA, ITCRM (serie diaria desde 2019).</div></div>
      </div>
      ${(() => { const r = (d.macro || {}).rem || {}; return r.tc_esperado_12m ? `<p class="nota" style="max-width:1000px">Lo que espera el mercado (REM del BCRA, ${fm(r.mes)}): dólar mayorista de ${NF[0].format(r.tc_esperado_12m)} pesos en 12 meses contra ${NF[0].format(r.tc_hoy)} hoy (${P(r.tc_esperado_12m / r.tc_hoy - 1)}) e inflación de ${P(r.inflacion_12m)}. La proyección de la síntesis no supone devaluación: si el dólar sube más que la inflación, la remedición en pesos vuelve a mover el EVA no repetible.</p>` : ''; })()}

      <div class="regla-roja"></div><div class="sobre">El sector y la competencia</div>
      <h2 class="tit2" style="margin-top:0">${(() => { const vivos = (CP.empresas || []).map(e => e.anios['2025']).filter(x => x && x.roic != null && x.de > 0); if (!vivos.length) return 'DESAB contra el sector'; const r = vivos.map(x => x.roic / 100), dd = vivos.map(x => x.de); const bp = f.pn_p > 0 ? f.banco_cc_p / f.pn_p : null, pp = f.pn_p > 0 ? f.prov_con_p / f.pn_p : null; return `Deuda bancaria ÷ patrimonio: DESAB ${bp == null ? '–' : NF[2].format(bp)} veces, comparables cotizantes ${NF[2].format(Math.min(...dd))} a ${NF[2].format(Math.max(...dd))} (2025). Proveedores con costo ÷ patrimonio: DESAB ${pp == null ? '–' : NF[1].format(pp)} veces`; })()}</h2>
      <p class="nota" style="max-width:1000px">${(() => { const vivos = (CP.empresas || []).map(e => e.anios['2025']).filter(x => x && x.roic != null && x.de > 0).map(x => x.roic / 100); return vivos.length ? `Rentabilidad: ROIC repetible de DESAB ${P(f.roic_rep)} (total ${P(f.roic)}, 12 meses a ${fm(sel)}) contra ${P(Math.min(...vivos))} a ${P(Math.max(...vivos))} de esos comparables en 2025. Son bases distintas: S&amp;P neta a los proveedores del capital y DESAB los cuenta como fuente, así que la comparación sirve para el orden de magnitud.` : ''; })()}</p>
      <div class="graf"><h3>ROIC: DESAB contra comparables cotizantes y el sector</h3><p class="sub">% del capital invertido por año · DESAB por ejercicio a junio y proyección a ${fm(d.horizonte)} en línea de punto · líneas verdes: sector de EE. UU. (Damodaran, ene-26) · escala cortada en −15 %</p>
        <div class="lienzo" id="sx-comp" style="height:420px"></div>
        <div class="fuente">${E(CP.fuente || '')} ${E(CP.sin_dato || '')}</div></div>
      <div class="tabla-env" style="max-height:none"><table class="t"><thead><tr><th>Último año</th><th>ROIC</th><th>Margen operativo</th><th>Deuda ÷ patrimonio</th><th>Deuda ÷ EBITDA</th><th>Flujo libre</th></tr></thead><tbody>
        <tr class="destacada"><td><b>DESAB</b> · ${E(per)}</td><td><b>${P(f.roic)}</b></td><td>${P(f.nopat / 0.65 / f.ventas)}</td><td>${f.pn_p > 0 ? NF[2].format(f.banco_cc_p / f.pn_p) + ' veces' : '–'}<div style="font-size:11px;color:var(--gris)">+ prov. con costo ${f.pn_p > 0 ? NF[1].format(f.prov_con_p / f.pn_p) : '–'}</div></td><td>${mm.ebitda > 0 ? NF[1].format(f.banco_cc_p / mm.ebitda) + ' veces' : '–'}<div style="font-size:11px;color:var(--gris)">con prov. ${mm.ebitda > 0 ? NF[1].format(f.deuda_cc_p / mm.ebitda) : '–'}</div></td><td>${MS(f.fcff)} USD<div style="font-size:11px;color:var(--gris)">FCFF</div></td></tr>
        ${(CP.empresas || []).map(e => { const ys = Object.keys(e.anios).sort(); const y = ys.filter(k => k <= '2025').pop() || ys.pop(); const a = e.anios[y]; return `<tr><td>${E(e.empresa)} · ${y}<div style="font-size:11px;color:var(--gris)">${E(e.rol)}</div></td><td>${a.roic == null ? '–' : (a.roic < -50 ? 'PN negativo' : P(a.roic / 100))}</td><td>${P(a.margen_op / 100)}</td><td>${a.de == null ? '–' : a.de < 0 ? 'PN negativo' : NF[2].format(a.de) + ' veces'}</td><td>${a.d_ebitda == null ? '–' : NF[1].format(a.d_ebitda) + ' veces'}</td><td>${MS(a.fcf, 0)} ${E(e.moneda)}</td></tr>`; }).join('')}
        ${SEC.filter(r => /Farming|Distributors/.test(r.quien)).map(r => `<tr><td>${E(r.quien)}<div style="font-size:11px;color:var(--gris)">Damodaran, ene-26, empresas de EE. UU.</div></td><td>${P(r.roic)}</td><td>${P(r.margen_op_dt)} (desp. de imp.)</td><td>–</td><td>–</td><td>–</td></tr>`).join('')}
      </tbody></table></div>
      <p class="nota" style="max-width:1000px">Bases distintas: el ROIC de los comparables es el de S&amp;P Global y el de DESAB el oficial del EVA; el margen operativo de DESAB es el NOPAT ÷ 0,65, antes de impuestos; la deuda de DESAB es la bancaria con costo (debajo, los proveedores con costo, que los comparables no cuentan como deuda); el flujo libre de DESAB es el FCFF (NOPAT − ΔK) y el de los comparables, el de S&amp;P (flujo operativo − inversiones). Sirve para ver el orden de magnitud y la tendencia, no para comparar décimas.</p>

      <div class="sx-rec esp"><b>Cómo se conectan.</b> El margen (2) y los días de capital (3) hacen el ROIC; contra el WACC dan el EVA (1). Cuando el FCFF (4) es negativo, la diferencia la financian los acreedores (FCFD negativo): cambia la deuda con costo sobre el patrimonio (5), que entra en el Ke, en el WACC y en el punto de default de Merton (6). El EVA entra en el valor de los activos de Merton. La probabilidad de EVA negativo (7) mide la distancia del spread a cero en desvíos. Un cambio en los días de capital mueve a la vez el cargo por capital del EVA, el FCFF y la deuda que hace falta.</div>
      <p class="nota">${E(d.nota_proyeccion)} Monte Carlo oficial de ${fm(d.montecarlo.mes)}: P(EVA &lt; 0) ${P(d.montecarlo.p_eva_neg, 1)}, mediana ${MS(d.montecarlo.p50)} (${E(d.montecarlo.metodo || '')}). Controles: FCFF − (FCFD + FCFE) ${NF[2].format(d.controles.control_fcff)}; FCFE − destinos ${NF[2].format(d.controles.control_fcfe)}; capital usos − fuentes ${NF[2].format(d.controles.control_K)} (máximo en todos los meses).</p>`;

    linea.CX = CX;
    const graficos = IND.map(I => linea(document.getElementById('sx-g-' + I.k), d, I, sel));
    graficos.push(puente(document.getElementById('sx-puente'), f), historia(document.getElementById('sx-hist'), d));
    const vy = {}; ms.forEach(x => { if (x.tipo === 'real' && x.venta_yoy != null) vy[x.ym] = x.venta_yoy; });
    const pc = v => ok(v) ? (v > 0 ? '+' : v < 0 ? '−' : '') + ab(v * 100, 1) + ' %' : '–';
    graficos.push(macro(document.getElementById('sx-mac-act'), d, sel, [{ n: 'DESAB', d: vy, color: '--c1', ancho: 2.4, z: 5 }, { n: 'agro', d: MAC.emae_agro || {}, color: '--c4' }, { n: 'economía', d: MAC.emae || {}, color: '--c8', ancho: 1.2 }], { desde: '2014-06', fmt: pc, eje: y => NF[0].format(y * 100) + ' %', cero: true, derecha: 96 }));
    graficos.push(macro(document.getElementById('sx-mac-embi'), d, sel, [{ n: 'EMBI', d: MAC.embi || {}, color: '--c1', ancho: 2.4 }], { desde: '2019-01', fmt: v => NF[0].format(v) + ' pb', eje: y => NF[0].format(y), derecha: 120, anio: true }));
    graficos.push(macro(document.getElementById('sx-mac-tcr'), d, sel, [{ n: 'ITCRM', d: MAC.itcrm || {}, color: '--c1', ancho: 2.4 }], { desde: '2019-01', fmt: v => NF[1].format(v), eje: y => NF[0].format(y), derecha: 120, anio: true }));
    graficos.push(competencia(document.getElementById('sx-comp'), d));
    app.querySelectorAll('.sx-n[data-ir]').forEach(n => n.addEventListener('click', () => { location.hash = '#/' + n.dataset.ir; }));
    const ro = () => graficos.forEach(g => g && !g.isDisposed() && g.resize());
    window.removeEventListener('resize', window.__sxRO || (() => {})); window.__sxRO = ro; window.addEventListener('resize', ro);
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['sintesis', 'Los siete indicadores de la Dirección', (app, ctx) => vista(app, ctx)]);
})();
