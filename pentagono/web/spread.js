/* DESAB · Tablero de la Dirección: spread ROIC − WACC y EVA (capítulo 1 de «El Pentágono del Valor» llevado a la práctica).
   Gramática visual (Tabla 1.3): cascada para composiciones, barras para comparaciones, líneas o cintas para series, dispersión para relaciones.
   Foto (ROIC → componentes del WACC → spread), película (cinta con banda del WACC), mapa de valor por negocio, Mekko de EVA, momentum,
   P(EVA < 0) en densidad, abanico y excedencia, resolución del desafío con las cifras de DESAB, aplicaciones prácticas, lista de verificación
   y la nota del IVA. Todo en USD nominales; 12 meses móviles sobre capital promedio de 12 meses. Lee S.serie y /api/pentagono/negocios. */
window.SP = (function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const T = 0.35, KAPPA = 0.30;
  // IVA medido en Clarion: comprobantes de 12 meses a oct-26, IVA 32,35 mil M $ sobre neto gravado 167,15 mil M $ (mezcla 21 % y 10,5 %)
  const IVA = { ins: 0.1935, comb: 0.21, gra: 0.105, serv: 0.21 };
  const nf = (v, d = 1) => v == null || !isFinite(v) ? '–' : new Intl.NumberFormat('es-AR', { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
  const pc = (v, d = 1) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' %';
  const pp = (v, d = 1) => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' pp';
  const mu = (v, d) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + 'USD ' + nf(Math.abs(v), d != null ? d : Math.abs(v) >= 10 ? 1 : 2) + ' M';
  const mus = v => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : '') + mu(v);
  const mil = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + 'USD ' + nf(Math.abs(v) / 1e3, 1) + ' mil';
  const dd = v => v == null || !isFinite(v) ? '–' : nf(v, 0) + ' días';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const graf = (id, t, sub, fuente, clase = '') => `<div class="graf"><h3>${t}</h3>${sub ? `<p class="sub">${sub}</p>` : ''}<div class="lienzo ${clase}" id="${id}"></div>${fuente ? `<div class="fuente">${fuente}</div>` : ''}</div>`;
  const kpi = (l, v, s, sem, tip) => `<div class="kpi" ${tip ? `title="${esc(tip)}"` : ''}><div class="kl">${sem ? `<span class="sem ${sem}"></span>` : ''}${l}</div><div class="kv">${v}</div><div class="ks">${s || ''}</div></div>`;
  const seg = (id, ops, act) => `<span class="seg" id="${id}">${ops.map(([v, t]) => `<button data-v="${v}" class="${v === act ? 'act' : ''}">${t}</button>`).join('')}</span>`;
  const onSeg = (id, fn) => $$('#' + id + ' button').forEach(b => b.onclick = () => { $$('#' + id + ' button').forEach(x => x.classList.toggle('act', x === b)); fn(b.dataset.v); });
  const sec = (n, sobre, tit, lead) => `<div class="regla-roja"></div><div class="sobre">${n} · ${sobre}</div><h2 class="tit2" style="margin-top:0">${tit}</h2>${lead ? `<p class="lead">${lead}</p>` : ''}`;
  const FUENTE = 'Fuente: pentágono de DESAB (réplica de Clarion), 12 meses móviles sobre capital promedio de 12 meses, USD nominales.';
  const NOMU = { ins: 'Insumos', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios', fito: 'Fitosanitarios', fert: 'Fertilizantes', sem: 'Semillas', var: 'Varios' };

  // detalle del WACC del mes (o del último mes revisado antes)
  function wdDe(S, ym) {
    const W = S.serie.wacc_detalle || {};
    if (W[ym]) return W[ym];
    const ks = Object.keys(W).filter(k => k <= ym).sort();
    return ks.length ? W[ks[ks.length - 1]] : null;
  }
  // componentes ponderados del WACC: patrimonio abierto en Rf, prima de mercado y riesgo país; bancos y proveedores netos de impuesto
  function componentes(wd) {
    const P = wd.pesos || {}, A = wd.aporte || {}, pE = P['Patrimonio neto'] || 0, prima = wd.ke - wd.rf - wd.embi;
    const pB = P['Bancos'] || 0, pP = P['Proveedores con interés'] || 0, p0 = P['Proveedores sin costo'] || 0, pT0 = P['Préstamos a tasa 0'] || 0;
    // costo: la tasa de la fuente (bancos y proveedores, neta del 35 %); peso: su parte del capital; aporte = costo × peso
    return [
      { n: 'Tasa libre de riesgo', v: pE * wd.rf, costo: wd.rf, peso: pE, op: `peso del patrimonio ${pc(pE)} × Rf ${pc(wd.rf, 2)}` },
      { n: 'Prima de mercado', v: pE * prima, costo: prima, peso: pE, op: `peso ${pc(pE)} × β·(1 − R²)·ERP ${pc(prima, 2)} (ERP ${pc(wd.erp, 1)})` },
      { n: 'Riesgo país', v: pE * wd.embi, costo: wd.embi, peso: pE, op: `peso ${pc(pE)} × EMBI promedio de 6 meses ${pc(wd.embi, 2)}` },
      { n: 'Bancos (neto de imp.)', v: A['Bancos'] || 0, costo: (wd.kd || 0) * 0.65, peso: pB, op: `peso ${pc(pB)} × Kd ${pc(wd.kd, 2)} × (1 − 35 %)${wd.kd_promedio != null ? ` · con los préstamos a tasa 0 el promedio de la cartera es ${pc(wd.kd_promedio, 2)}` : ''}` },
      { n: 'Préstamos a tasa 0', v: 0, costo: 0, peso: pT0, op: `peso ${pc(pT0)} × 0 %: líneas bancarias atadas a Corteva, Atanor e Inzira (${pc(wd.peso_tasa_cero || 0, 0)} del saldo bancario). Se separan para que «Bancos» muestre su tasa real; el WACC no cambia.` },
      { n: 'Proveedores con interés', v: A['Proveedores con interés'] || 0, costo: (wd.i_prov || 0) * 0.65, peso: pP, op: `peso ${pc(pP)} × ${wd.i_prov != null ? pc(wd.i_prov, 2) : 'tasa'} implícita medida en los planes × (1 − 35 %)` },
      { n: 'Proveedores sin costo', v: 0, costo: 0, peso: p0, op: `peso ${pc(p0)} × 0 % (Corteva y planes a tasa 0)` }
    ];
  }
  // banda del WACC (precaución 8): ERP ± 1 pp y el rango del EMBI de 12 meses sobre el patrimonio, Kd ± 1 pp, tasa implícita de proveedores ± 2 pp
  function banda(S, ym, wd) {
    const W = S.serie.wacc_detalle || {};
    const ks = Object.keys(W).filter(k => k <= ym).sort().slice(-12), em = ks.map(k => W[k].embi).filter(v => v != null);
    const rEmbi = em.length ? (Math.max(...em) - Math.min(...em)) / 2 : 0;
    const P = wd.pesos || {};
    const d = (P['Patrimonio neto'] || 0) * (0.01 + rEmbi) + (P['Bancos'] || 0) * 0.01 * (1 - T) + (P['Proveedores con interés'] || 0) * 0.02 * (1 - T);
    return { lo: wd.wacc - d, hi: wd.wacc + d, d, rEmbi };
  }
  const Nz = p => { // inversa de la normal estándar para los percentiles del abanico
    const t = { 0.05: -1.6449, 0.25: -0.6745, 0.5: 0, 0.75: 0.6745, 0.95: 1.6449 }; return t[p];
  };

  // ---------- Mekko de EVA: ancho = capital, alto = ROIC repetible, área entre el techo y el WACC = EVA
  function mekko(el, items, wacc, o = {}) {
    const c = G.montar(el); if (!c) return;
    const C = G.C, tot = items.reduce((a, x) => a + x.K, 0);
    let acc = 0; const it = items.map(x => { const r = Object.assign({}, x, { x0: acc }); acc += x.K; return r; });
    const rmin = Math.min(0, ...it.map(x => x.roic)), techo = Math.max(wacc * 3, 0.15);
    const lo = Math.max(-0.30, Math.floor(rmin * 20) / 20 - 0.02), hi = Math.min(techo, Math.max(...it.map(x => x.roic), wacc) + 0.03);
    const cl = v => Math.max(lo, Math.min(hi, v));
    // lectura dinámica (etiquetas.js): la unidad que más capital pesa, la que más EVA destruye y el total
    const grande = it.slice().sort((a, b) => b.K - a.K)[0], peor = it.slice().sort((a, b) => a.eva - b.eva)[0], evaT = it.reduce((a, x) => a + x.eva, 0), crean = it.filter(x => x.roic >= wacc).length;
    const lectura = grande ? `<b>${grande.n}</b> es la que más capital usa (${pc(grande.K / tot)}) y rinde ${pc(grande.roic)} contra un WACC de ${pc(wacc)}. ${crean} de ${it.length} crean valor; ` +
      (peor && peor.eva < 0 ? `el EVA más bajo es el de <b>${peor.n}</b> (${mus(peor.eva)}). ` : '') + `En total, EVA repetible <b>${mus(evaT)}</b>.` : '';
    c.setOption({
      etq: { lectura },
      animationDuration: 300, textStyle: { fontFamily: 'Helvetica Neue,Arial,sans-serif', color: C.tinta },
      grid: { left: 8, right: 70, top: 26, bottom: 54, containLabel: true },
      tooltip: { trigger: 'item', confine: true, backgroundColor: '#fff', borderColor: C.tinta, borderWidth: 1, textStyle: { color: C.tinta, fontSize: 12 }, extraCssText: 'max-width:340px;white-space:normal;border-radius:0',
        formatter: p => { const x = it[p.dataIndex]; if (!x) return ''; return G.tTip(x.n, [['Capital promedio (ancho)', mu(x.K)], ['% del capital', pc(x.K / tot)], ['ROIC repetible (alto)', pc(x.roic)], ['WACC', pc(wacc)], ['Spread', pp(x.roic - wacc)], ['EVA repetible = spread × capital', mus(x.eva)]], 'El área verde o roja entre el techo de la columna y la línea del WACC es el EVA. ' + (x.roic > hi ? 'La columna sigue arriba del eje: ROIC ' + pc(x.roic) + '.' : '')); } },
      xAxis: { type: 'value', min: 0, max: tot, show: false },
      yAxis: { type: 'value', min: lo, max: hi, position: 'right', axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: C.grilla } }, axisLabel: { color: C.gris, fontSize: 11, formatter: v => nf(v * 100, 0) + '%' } },
      series: [{
        type: 'custom', data: it.map(x => [x.x0, x.K, x.roic]),
        renderItem: (params, api) => {
          const x = it[params.dataIndex], a = api.coord([x.x0, 0]), b = api.coord([x.x0 + x.K, 0]), w = Math.max(b[0] - a[0] - 2, 1);
          const y0 = api.coord([0, 0])[1], yr = api.coord([0, cl(x.roic)])[1], yw = api.coord([0, wacc])[1];
          const crea = x.roic >= wacc, ch = [];
          ch.push({ type: 'rect', shape: { x: a[0] + 1, y: Math.min(y0, Math.max(yr, yw)), width: w, height: Math.abs(y0 - (x.roic >= 0 ? Math.max(yr, yw) : yr)) }, style: { fill: '#DDE3EC' } });
          ch.push({ type: 'rect', shape: { x: a[0] + 1, y: Math.min(yr, yw), width: w, height: Math.abs(yr - yw) }, style: { fill: crea ? C.sube : C.baja, opacity: 0.78 } });
          if (w > 46) {
            ch.push({ type: 'text', style: { x: a[0] + 1 + w / 2, y: api.coord([0, lo])[1] + 8, text: x.n, fill: C.tinta, font: '600 11px Helvetica Neue,Arial', textAlign: 'center' } });
            ch.push({ type: 'text', style: { x: a[0] + 1 + w / 2, y: api.coord([0, lo])[1] + 24, text: 'CI ' + nf(x.K, 1), fill: C.gris, font: '11px Helvetica Neue,Arial', textAlign: 'center' } });
            ch.push({ type: 'text', style: { x: a[0] + 1 + w / 2, y: (crea ? Math.min(yr, yw) - 12 : Math.max(yr, yw) + 4), text: (x.eva >= 0 ? '+' : '−') + nf(Math.abs(x.eva), 2), fill: crea ? C.sube : C.baja, font: '700 11px Helvetica Neue,Arial', textAlign: 'center' } });
          }
          return { type: 'group', children: ch };
        }
      }, { type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: C.roja, type: 'dashed', width: 1.4 }, label: { position: 'insideStartTop', color: C.roja, fontSize: 11, fontWeight: 700, formatter: 'WACC ' + pc(wacc) }, data: [{ yAxis: wacc }] } },
      { type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: C.tinta, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } }]
    });
    if (o.alClic) c.on('click', p => it[p.dataIndex] && o.alClic(it[p.dataIndex]));
    G.marco(c.getDom(), { items: [{ n: 'ROIC repetible hasta el WACC', c: '#DDE3EC' }, { n: 'EVA positivo (ROIC sobre el WACC)', c: C.sube }, { n: 'EVA negativo (ROIC debajo del WACC)', c: C.baja }, { n: 'WACC', c: C.roja, k: 'lin dash' }],
      medida: 'Ancho = capital invertido; alto = ROIC repetible; área = EVA repetible', unidad: '% y millones de USD', periodo: o.periodo });
    return c;
  }

  // ---------- abanico del spread: percentiles 5–25–50–75–95 con el desvío de cada mes (Ec. 9.1)
  function abanico(el, ss, xf) {
    const c = G.montar(el); if (!c) return;
    const C = G.C, q = p => ss.map(x => x.spread == null || x.sigma_tot == null ? null : x.spread + Nz(p) * x.sigma_tot);
    const p5 = q(0.05), p25 = q(0.25), p50 = q(0.5), p75 = q(0.75), p95 = q(0.95);
    const dif = (a, b) => a.map((v, i) => v == null || b[i] == null ? null : b[i] - v);
    const az = C.s[0];
    c.setOption({
      animationDuration: 300, textStyle: { fontFamily: 'Helvetica Neue,Arial,sans-serif', color: C.tinta }, grid: { left: 8, right: 70, top: 22, bottom: 26, containLabel: true },
      tooltip: { trigger: 'axis', confine: true, backgroundColor: '#fff', borderColor: C.tinta, borderWidth: 1, textStyle: { color: C.tinta, fontSize: 12 }, extraCssText: 'max-width:340px;white-space:normal;border-radius:0',
        formatter: ps => { const i = ps[0].dataIndex, x = ss[i]; return G.tTip(xf(x.ym) + ' · 12 meses', [['Spread medido', pp(x.spread)], ['Desvío σ', pp(x.sigma_tot)], ['P5 – P95', pp(p5[i]) + ' a ' + pp(p95[i])], ['P25 – P75', pp(p25[i]) + ' a ' + pp(p75[i])], ['P(EVA < 0) = Φ(−spread ÷ σ)', pc(x.p_eva_neg)]], 'Percentiles = spread + z × σ, con σ de las variaciones de doce meses del spread y el error de medición.'); } },
      xAxis: { type: 'category', data: ss.map(x => xf(x.ym)), boundaryGap: false, axisLine: { lineStyle: { color: C.tinta } }, axisTick: { show: false }, axisLabel: { color: '#3D3D3D', fontSize: 11, hideOverlap: true } },
      yAxis: { type: 'value', position: 'right', axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: C.grilla } }, axisLabel: { color: C.gris, fontSize: 11, formatter: v => nf(v * 100, 0) + ' pp' } },
      series: [
        { type: 'line', data: p5, stack: 'f', symbol: 'none', lineStyle: { opacity: 0 }, silent: true },
        { type: 'line', data: dif(p5, p25), stack: 'f', symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: az, opacity: 0.12 }, silent: true },
        { type: 'line', data: dif(p25, p75), stack: 'f', symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: az, opacity: 0.28 }, silent: true },
        { type: 'line', data: dif(p75, p95), stack: 'f', symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: az, opacity: 0.12 }, silent: true },
        { type: 'line', name: 'Spread', data: p50, symbol: 'none', lineStyle: { width: 2.2, color: C.real }, endLabel: { show: true, formatter: p => 'Spread ' + pp(p.value), fontSize: 10.5, fontWeight: 600 } },
        { type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: C.baja, width: 1.2 }, label: { formatter: 'EVA = 0', color: C.baja, fontSize: 10 }, data: [{ yAxis: 0 }] } }
      ]
    });
    G.marco(c.getDom(), { items: [{ n: 'Spread medido (mediana)', c: C.real, k: 'lin' }, { n: '50 % central (P25–P75)', c: 'rgba(29,78,137,.35)' }, { n: '90 % (P5–P95)', c: 'rgba(29,78,137,.15)' }, { n: 'EVA cero', c: C.baja, k: 'lin' }],
      medida: 'Abanico de percentiles del spread', unidad: 'pp', periodo: ss.length ? xf(ss[0].ym) + ' a ' + xf(ss[ss.length - 1].ym) : '' });
  }

  /* ---------- drill-down por categorías de «Del ROIC al spread» (27/11/2026)
     ROIC → repetible / no repetible → causas → cuentas → asientos → comprobante
     Patrimonio (Rf, prima, riesgo país) → componentes del Ke → movimientos del patrimonio → asiento → comprobante
     Bancos → banco → préstamo → asientos de intereses del banco → comprobante · Préstamos a tasa 0 → banco → préstamo → asientos del préstamo → comprobante
     Proveedores con interés (o sin costo) → proveedor → plan de pago → factura → asiento y comprobante */
  function drillFoto(ctx, ym, wd, f) {
    const { api, cache, nivelLista, nivelRoic, nivelAsientos, nivelComprobante, sumaMes, S } = ctx;
    if (!nivelLista) return null;
    const desde = sumaMes(ym, -11), per = '12 meses a ' + G.F.mesL(ym), P = wd.pesos || {};
    const comps = componentes(wd);
    const prestamos = cero => cache('wacc-pr:' + ym + ':' + (cero ? 1 : 0), () => api(`/api/pentagono/wacc/prestamos?mes=${ym}${cero ? '&cero=1' : ''}`));
    // sin el endpoint nuevo (servidor sin reiniciar): los bancos salen de sus cuentas contables
    const porCuenta = async pref => {
      const d = await cache('wacc-as:' + pref + ':' + ym, () => api(`/api/pentagono/asientos?cuenta=${pref}&desde=${desde}&hasta=${ym}`));
      const g = {}; d.filas.forEach(x => { const k = x.cta; (g[k] = g[k] || { cta: k, n: x.cuenta, usd: 0, k: 0 }); g[k].usd += x.usd; g[k].k++; });
      return Object.values(g).sort((a, b) => Math.abs(b.usd) - Math.abs(a.usd));
    };
    const nivelBancos = cero => nivelLista({ titulo: (cero ? 'Préstamos a tasa 0' : 'Bancos') + ' · por banco', serie: 'M USD', unidad: 'M', col0: 'Banco', periodo: 'cartera a ' + G.F.mesL(ym),
      nota: cero ? `Peso en el capital ${pc(P['Préstamos a tasa 0'] || 0)} × 0 %: líneas atadas a Corteva, Atanor e Inzira. No suman al WACC; se separan para que «Bancos» muestre su tasa real. Tocá un banco para ver sus préstamos.`
        : `Peso en el capital ${pc(P['Bancos'] || 0)} × Kd ${pc(wd.kd, 2)} × (1 − 35 %) = ${pc((wd.aporte || {})['Bancos'] || 0, 2)} del WACC. Tocá un banco para ver sus préstamos.`,
      cols: [['Tasa', x => x.t != null ? pc(x.t, 2) : ''], ['Préstamos o renglones', x => x.k]],
      cargar: async () => {
        try {
          const d = await prestamos(cero);
          return d.bancos.map(b => ({ n: b.acreedor, v: b.saldo, t: b.tasa, k: b.n, color: G.C.real,
            tip: G.tTip(esc(b.acreedor), [['Saldo', mu(b.saldo, 2)], ['Tasa ponderada', pc(b.tasa, 2)], ['Préstamos', b.n], ['Cuenta de intereses', esc((b.cuenta_interes || {}).cuenta || '–')]], 'Cartera de deuda financiera del ERP a fin de ' + esc(d.foto) + '. Tocá para ver cada préstamo.'),
            sig: () => ({ titulo: b.acreedor, nivel: nivelLista({ titulo: b.acreedor + ' · préstamos', serie: 'Saldo (M USD)', unidad: 'M', col0: 'Préstamo', periodo: 'cartera a ' + G.F.mesL(ym),
              nota: `Cada préstamo con su tasa y vencimiento. Tocá uno para ver los asientos ${cero ? 'de la cuenta del préstamo' : 'de intereses del banco'} (${esc(((cero ? b.cuenta_prestamo : b.cuenta_interes) || {}).cuenta || 'cuenta sin identificar')}) en ${per}.`,
              cols: [['Tasa', x => pc(x.t, 2)], ['Vence', x => esc(x.vence || '')], ['Destino', x => esc(x.dest || '')]],
              cargar: async () => b.prestamos.map(p => {
                const cta = (cero ? b.cuenta_prestamo : b.cuenta_interes) || b.cuenta_interes || b.cuenta_prestamo;
                return { n: `${p.instrumento || 'Préstamo'} ${pc(p.tasa, 2)} · vence ${p.vence || '–'}`, v: p.saldo, t: p.tasa, vence: p.vence, dest: p.destino, color: G.C.real,
                  sig: cta ? () => ({ titulo: cta.cuenta, nivel: nivelAsientos(cta.cta, desde, ym, cta.cuenta + ' · ' + per) }) : null };
              }) }) })
          }));
        } catch (e) {
          const cc = await porCuenta(cero ? '210104001' : '510603006');
          return cc.map(x => ({ n: x.n, v: Math.abs(x.usd) / 1e6, k: x.k, color: G.C.real, nota: 'Movimiento de la cuenta en ' + per + '.',
            sig: () => ({ titulo: x.n, nivel: nivelAsientos(x.cta, desde, ym, x.n + ' · ' + per) }) }));
        }
      } });
    const nivelProv = con => nivelLista({ titulo: (con ? 'Proveedores con interés' : 'Proveedores sin costo') + ' · por proveedor', serie: 'Saldo financiado (M USD)', unidad: 'M', col0: 'Proveedor', periodo: per,
      nota: con ? `Peso en el capital ${pc(P['Proveedores con interés'] || 0)} × tasa implícita ${pc(wd.i_prov, 2)} × (1 − 35 %) = ${pc((wd.aporte || {})['Proveedores con interés'] || 0, 2)} del WACC. Saldo que financia cada proveedor = compras × días pactados ÷ 365. Tocá un proveedor para ver sus planes.`
        : `Peso en el capital ${pc(P['Proveedores sin costo'] || 0)} × 0 %: planes a tasa cero, contado y los días que DESAB paga tarde sin interés. Tocá un proveedor para ver sus planes.`,
      cols: [['Tasa', x => pc(x.t, 2)], ['Interés implícito', x => mu(x.i, 2)], ['Compras', x => mu(x.c, 1)]],
      cargar: async () => {
        let d;
        try { d = await cache('wacc-pv:' + ym + ':' + con, () => api(`/api/pentagono/wacc/proveedores?desde=${desde}&hasta=${ym}&con=${con ? 1 : 0}`)); }
        catch (e) {
          const C = await cache('man-capital', () => api('/api/pentagono/manual/capital'));
          const e0 = (C.ejercicios || []).filter(x => x.ej <= (+ym.slice(0, 4) + (+ym.slice(5, 7) >= 7))).pop() || {};
          return (e0.proveedores_planes || []).filter(p => con ? p.tasa > 0 : !(p.tasa > 0)).map(p => ({ n: (p.grupo === 'corteva' ? 'Corteva · ' : 'Resto · ') + p.plan, v: p.saldo, t: p.tasa, i: p.interes, c: p.compras, color: G.C.real,
            nota: 'Plan del ejercicio EJ' + String(e0.ej).slice(2) + '. El detalle por proveedor y factura se habilita al reiniciar el servidor.' }));
        }
        return d.filas.slice(0, 40).map(x => ({ n: x.proveedor, v: x.saldo, t: x.tasa, i: x.interes, c: x.compras, color: x.grupo === 'corteva' ? G.C.s[1] : G.C.real,
          tip: G.tTip(esc(x.proveedor), [['Saldo financiado', mu(x.saldo, 2)], ['Tasa ponderada', pc(x.tasa, 2)], ['Interés implícito', mu(x.interes, 2)], ['Compras', mu(x.compras, 2)], ['Facturas', x.n]], 'Tocá para ver sus planes de pago.'),
          sig: () => ({ titulo: x.proveedor, nivel: nivelLista({ titulo: x.proveedor + ' · por plan de pago', serie: 'Saldo financiado (M USD)', unidad: 'M', col0: 'Plan', periodo: per,
            nota: 'Cada plan con su tasa medida (pares precio financiado contra contado) y su fuente. Tocá un plan para ver sus facturas.',
            cols: [['Tasa', z => pc(z.t, 2)], ['Días', z => nf(z.dias, 0)], ['Interés', z => mu(z.i, 2)], ['Fuente de la tasa', z => esc(z.f)]],
            cargar: async () => x.planes.map(z => ({ n: z.plan, v: z.saldo, t: z.tasa, dias: z.dias, i: z.interes, f: z.fuente_tasa, color: G.C.real,
              sig: () => ({ titulo: z.plan, nivel: nivelLista({ titulo: x.proveedor + ' · ' + z.plan + ' · facturas', serie: 'Importe (M USD)', unidad: 'M', col0: 'Factura', periodo: per,
                nota: `Tasa del plan ${pc(z.tasa, 2)} (${esc(z.fuente_tasa)}). Interés implícito de cada factura = importe × días ÷ 365 × tasa. Tocá una factura para ver su asiento y el comprobante de compra.`,
                cols: [['Fecha', y => esc(y.fecha)], ['Vence', y => esc(y.vence || '')], ['Días', y => y.dias], ['Interés implícito', y => mu(y.i / 1e6, 3)]],
                cargar: async () => (await api(`/api/pentagono/wacc/proveedores?desde=${desde}&hasta=${ym}&prov=${x.prov}&cond=${z.cond}`)).filas.slice(0, 60)
                  .map(y => ({ n: `${y.tipo} ${y.letra || ''} ${y.nro} · ${y.fecha}`, v: y.usd / 1e6, fecha: y.fecha, vence: y.vence, dias: y.dias, i: y.interes, color: G.C.real,
                    sig: y.idasiento ? () => ({ titulo: 'Asiento de la factura', nivel: nivelComprobante(y.idasiento) }) : null })) }) }) })) }) })
        }));
      } });
    const nivelPatrimonio = () => {
      const pE = P['Patrimonio neto'] || 0, prima = wd.ke - wd.rf - wd.embi;
      const W = S.serie.wacc_detalle || {}, ks = Object.keys(W).filter(k => k <= ym).sort().slice(-12);
      const movs = () => ({ titulo: 'Patrimonio neto · movimientos', nivel: nivelAsientos('3', desde, ym, 'Patrimonio neto · movimientos de ' + per) });
      return nivelLista({ titulo: 'Patrimonio neto · Ke ' + pc(wd.ke, 2), serie: 'Costo (% anual)', unidad: 'p', col0: 'Componente', periodo: G.F.mesL(ym),
        nota: `Ke = Rf + β·(1 − R²)·ERP + EMBI. Peso del patrimonio en el capital ${pc(pE)}: cada componente aporta costo × peso al WACC. Rf y prima abren los movimientos del patrimonio; el riesgo país, su serie.`,
        cols: [['× peso', () => pc(pE)], ['= aporte al WACC', x => pc(x.v * pE, 2)]],
        cargar: async () => [
          { n: 'Tasa libre de riesgo', v: wd.rf, color: G.C.s[0], nota: 'Bono del Tesoro de EE. UU. del ejercicio.', sig: movs },
          { n: 'Prima de mercado', v: prima, color: G.C.s[1], nota: `β·(1 − R²)·ERP; ERP ${pc(wd.erp, 1)}.`, sig: movs },
          { n: 'Riesgo país', v: wd.embi, color: G.C.s[3], nota: 'EMBI promedio de seis meses.', sig: () => ({ titulo: 'Riesgo país', nivel: nivelLista({ titulo: 'Riesgo país (EMBI) usado en cada revisión del WACC', serie: 'EMBI', unidad: 'p', col0: 'Mes', periodo: '12 meses a ' + G.F.mesL(ym),
            nota: 'Promedio de seis meses del EMBI de la Argentina vigente en cada mes. Es un dato de mercado: no tiene asiento ni comprobante.', cargar: async () => ks.map(k => ({ n: G.F.mesL(k), v: W[k].embi, color: G.C.s[3] })) }) }) }] });
    };
    const nivelWacc = () => nivelLista({ titulo: 'WACC ' + pc(f.wacc) + ' · por fuente', serie: 'Aporte al WACC', unidad: 'p', col0: 'Fuente', periodo: G.F.mesL(ym),
      nota: 'Aporte de cada fuente = costo × peso en el capital. Tocá una fuente para abrirla.', cols: [['Costo', x => pc(x.c, 2)], ['Peso', x => pc(x.p, 1)]],
      cargar: async () => comps.filter(x => x.v || x.peso).map(x => ({ n: x.n, v: x.v, c: x.costo, p: x.peso, color: G.C.baja, nota: esc(x.op), sig: () => abrir(x.n) })) });
    const abrir = n => {
      if (n === 'ROIC') return { titulo: 'ROIC', nivel: nivelRoic(ym) };
      if (n === 'Spread') return { titulo: 'Spread', nivel: nivelLista({ titulo: 'Spread ' + pp(f.spread) + ' · ' + per, serie: '% anual', unidad: 'p', col0: 'Parte',
        nota: 'Spread = ROIC − WACC; × capital promedio = EVA ' + mus(f.eva) + '.', cargar: async () => [
          { n: 'ROIC', v: f.roic, color: G.C.real, sig: () => ({ titulo: 'ROIC', nivel: nivelRoic(ym) }) },
          { n: 'WACC', v: -f.wacc, color: G.C.baja, sig: () => ({ titulo: 'WACC', nivel: nivelWacc() }) }] }) };
      if (n === 'WACC') return { titulo: 'WACC', nivel: nivelWacc() };
      if (/libre de riesgo|Prima de mercado|Riesgo país/.test(n)) return { titulo: 'Patrimonio neto', nivel: nivelPatrimonio() };
      if (/^Bancos/.test(n)) return { titulo: 'Bancos', nivel: nivelBancos(false) };
      if (/tasa 0/.test(n)) return { titulo: 'Préstamos a tasa 0', nivel: nivelBancos(true) };
      if (/Proveedores con/.test(n)) return { titulo: 'Proveedores con interés', nivel: nivelProv(true) };
      if (/Proveedores sin/.test(n)) return { titulo: 'Proveedores sin costo', nivel: nivelProv(false) };
      return null;
    };
    // con una unidad elegida, el ROIC se abre con las causas de esa unidad (Rentabilidad por negocio)
    let UN = null;
    abrir.unidad = (u, nom, t) => { UN = { u, nom, t }; };
    const roicUni = () => { const { u, nom, t } = UN, Kx = u.K, ppx = v => (v || 0) * (1 - t) / Kx, cs = u.causas || {};
      const grupo = (lista, g) => nivelLista({ titulo: nom + ' · ' + g + ' · ' + per, serie: 'Puntos de ROIC', unidad: 'pp', col0: 'Causa', periodo: per,
        nota: `Causas de ${nom}: resultado de 12 meses × (1 − 35 %) ÷ capital de la unidad ${mu(Kx)}. Las cuentas que siguen son las de toda la empresa para esa causa.`,
        cargar: async () => lista.filter(k => cs[k] != null).map(k => ({ n: k, v: ppx(cs[k]), sig: () => ({ titulo: k, nivel: ctx.nivelCausa(k, desde, ym) }) })) });
      return nivelLista({ titulo: nom + ' · ROIC ' + pc(u.roic) + ' · ' + per, serie: 'Puntos de ROIC', unidad: 'pp', col0: 'Parte', periodo: per,
        nota: `ROIC de ${nom} = NOPAT ÷ capital de la unidad (${mu(Kx)}); se abre en repetible y no repetible y cada uno en sus causas.`,
        cargar: async () => [{ n: 'Repetible', v: u.roic_rep, color: G.C.s[0], sig: () => ({ titulo: 'Repetible', nivel: grupo(S.serie.rep, 'Repetible') }) },
          { n: 'No repetible', v: u.roic_norep, color: G.C.s[3], sig: () => ({ titulo: 'No repetible', nivel: grupo(S.serie.norep, 'No repetible') }) }] }); };
    const abrir0 = abrir;
    const abrirU = n => n === 'ROIC' && UN ? { titulo: UN.nom + ' · ROIC', nivel: roicUni() } : abrir0(n);
    abrirU.unidad = abrir.unidad;
    return abrirU;
  }

  async function vSpread(app, ctx) {
    const { S, fila, api, cache, enHor, horTxt } = ctx;
    const ym = S.mes, f = fila(ym), wd = wdDe(S, ym);
    if (!f || f.roic == null || !wd) { app.innerHTML = '<div class="aviso">No hay datos del pentágono para ' + G.F.mesL(ym) + '.</div>'; return; }
    const abrirF = drillFoto(ctx, ym, wd, f);
    const MC = S.serie.montecarlo, a12 = fila((() => { const d = new Date(+ym.slice(0, 4), +ym.slice(5, 7) - 13, 1); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0'); })());
    const R = await cache('neg:' + ym, () => api('/api/pentagono/negocios?mes=' + ym));
    const CIF = await cache('cifras', () => api('/api/pentagono/cifras').catch(() => ({})));   // Ku de la valuación (auditoría 24/11/2026)
    const ku = (CIF.valuacion || {}).ku;
    const V = R.ventana, U = V.m12.unidades, RB = V.m12.rubros, PL = (V.plazas || []).filter(p => p.ventas > 0.2 && p.K > 0.05);
    // unidad elegida arriba («Unidad»): KPI y foto de esa unidad con el WACC de la empresa (una sola fuente de financiación)
    const uSel = S.uni && S.uni !== 'cons' && U[S.uni] ? U[S.uni] : null, uNom = { ins: 'Insumos', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios' }[S.uni];
    if (uSel && abrirF) abrirF.unidad(uSel, uNom, R.t != null ? R.t : T);
    const comps = componentes(wd), bd = banda(S, ym, wd), per = '12 meses a ' + G.F.mesL(ym);
    const K = f.K_p, nop = f.nopat, nopR = f.nopat_rep, w = f.wacc, ven = f.ventas;
    // resolución del desafío
    const Kcero = nop / w, KceroR = nopR / w, dia = ven / 365;
    const libera = K - Kcero, liberaR = K - KceroR;
    const dmar = (w * K - nop) / ven, dmarR = (w * K - nopR) / ven;
    const pE = (wd.pesos || {})['Patrimonio neto'] || 0, costoE = pE * K * wd.ke;
    const rp = pE * wd.embi, waccSinRP = w - rp;
    const vvc = K * f.spread_rep / (w + KAPPA), tmed = Math.log(2) / KAPPA;
    // IVA: el capital de la plataforma lleva deudores con IVA (saldos del ERP)
    const ivaDeu = Object.entries(U).reduce((s, [k, u]) => s + ((u.capital || {}).deudores || 0) * (IVA[k] || 0.1935) / (1 + (IVA[k] || 0.1935)), 0);
    const Ksin = K - ivaDeu;
    const uniOrden = Object.entries(U).map(([k, u]) => ({ k, n: NOMU[k] || k, K: u.K, roic: u.roic_rep, eva: u.eva_rep, m: u.margen_rep, rot: u.rotacion, mmin: u.margen_minimo }));
    const crean = uniOrden.filter(x => x.eva > 0), destruyen = uniOrden.filter(x => x.eva <= 0).sort((a, b) => a.eva - b.eva);
    const dentroBanda = f.spread_rep > -bd.d && f.spread_rep < bd.d, totalFuera = f.spread < -bd.d;
    const bu = f.bienes_uso_p, roicBU = nop / (K + 0.5 * bu);
    const titular = `EVA de ${mus(f.eva)} por año: ROIC de ${pc(f.roic)} contra un WACC de ${pc(w)}`;

    app.innerHTML = `<div class="sobre">Tablero de la Dirección · ${G.F.mesL(ym)}</div><h1 class="tit">${titular}</h1>
      <p class="bajada">Spread ${pp(f.spread)} sobre un capital promedio de ${mu(K)}. La parte que depende de DESAB —el ROIC repetible de ${pc(f.roic_rep)}— queda ${pp(f.spread_rep)} debajo del WACC: ${dentroBanda ? 'dentro de la banda de error del WACC (±' + nf(bd.d * 100, 1) + ' pp), una alerta y no una certeza' : 'fuera de la banda de error del WACC'}. El resto es el efecto de la macro.</p>
      ${uSel ? `<div class="kpis k6">${kpi(uNom + ' · ROIC 12 meses', pc(uSel.roic), `repetible ${pc(uSel.roic_rep)} · macro ${pp(uSel.roic_norep)}`, uSel.roic >= w ? 'ok' : 'no')}${kpi('WACC (el de la empresa)', pc(w), 'una sola fuente de financiación para las cuatro')}${kpi('Spread repetible', pp(uSel.roic_rep - w), 'ROIC repetible − WACC', uSel.roic_rep >= w ? 'ok' : 'no')}${kpi('EVA repetible', mus(uSel.eva_rep), 'de ' + mus(f.eva_rep) + ' consolidado', uSel.eva_rep >= 0 ? 'ok' : 'no')}${kpi('Margen × rotación', pc(uSel.margen_rep, 2) + ' × ' + nf(uSel.rotacion, 2), 'margen repetible × veces por año')}${kpi('Capital', mu(uSel.K), pc(uSel.K / K) + ' del capital consolidado')}</div><p class="nota" style="margin:-6px 0 12px">Arriba, ${uNom}; la fila siguiente y el resto de la página, salvo la foto, son del consolidado de DESAB.</p>` : ''}
      <div class="kpis k6">
        ${kpi('ROIC 12 meses', pc(f.roic), `repetible ${pc(f.roic_rep)} · macro ${pp(f.roic_norep)}`, f.roic >= w ? 'ok' : 'no', 'NOPAT de 12 meses ÷ capital promedio de 12 meses')}
        ${kpi('WACC (con su banda)', pc(w), `${pc(bd.lo)} a ${pc(bd.hi)} · revisado ${G.F.mes(wd.revisado || ym)}`, '', 'Todas las fuentes: patrimonio, bancos, proveedores con interés y sin costo')}
        ${kpi('Spread', pp(f.spread), `repetible ${pp(f.spread_rep)}`, f.spread >= 0 ? 'ok' : 'no', 'ROIC − WACC, mismo período y misma moneda')}
        ${kpi('EVA por año', mus(f.eva), `repetible ${mus(f.eva_rep)}`, f.eva >= 0 ? 'ok' : 'no', 'EVA = NOPAT − WACC × capital = spread × capital')}
        ${kpi('EVA Momentum', G.F.pv(f.momentum), `ΔEVA ${mus(f.d_eva)} contra hace 12 meses`, f.momentum >= 0 ? 'ok' : 'no', '(EVA − EVA de hace 12 meses) ÷ ventas de hace 12 meses')}
        ${kpi('P(EVA < 0)', pc(MC.p_eva_neg), `Monte Carlo de 10.000 escenarios a ${G.F.mesL(MC.mes || f.ym)} · referencia histórica Φ(−spread ÷ σ) ${pc(f.p_eva_neg)}`, MC.p_eva_neg > 0.5 ? 'no' : 'av', 'Cifra oficial: Monte Carlo de los próximos 12 meses')}
      </div>

      ${sec('1', 'La foto', `El WACC de ${pc(w)} se come el ROIC de ${pc(f.roic)}; el costo más grande son los proveedores con interés`,
        `Cada barra roja es lo que aporta una fuente al WACC (peso × tasa). El riesgo país consume ${pp(rp).replace('+', '')} y los proveedores con interés ${pp(comps[4].v).replace('+', '')}, el mayor costo: la financiación comercial pesa ${pc((wd.pesos || {})['Proveedores con interés'])} del capital. Las primas de tamaño e iliquidez no entran en este WACC —es el costo efectivo de las fuentes de DESAB—; sí entran en la tasa${ku != null ? ' de ' + pc(ku) : ''} con que se valúa la empresa (Ku).`)}
      <div class="rejilla r21">${graf('sp-foto', 'Del ROIC al spread, componente por componente', 'pp de ROIC, ' + per + '<span class="insig"><span><i style="background:#006BA2"></i><b style="color:#006BA2">Costo de la fuente</b></span><span><i style="background:#8A8A8A"></i><b style="color:#6E6E6E">Peso en el capital</b></span><span><i style="background:#121212"></i><b>Aporte al WACC = costo × peso</b> (cifra sobre la barra)</span></span>', 'Tocá cualquier barra para abrirla por categorías hasta el comprobante. Ke = Rf + β·(1 − R²)·ERP + EMBI; bancos y proveedores netos del 35 %. ' + FUENTE, 'alto')}
        ${graf('sp-mom', 'Por qué cambió el EVA', 'Identidad ΔEVA = (RONIC − WACC)·ΔCI − ΔWACC·CI, M USD contra hace 12 meses', FUENTE, 'alto')}</div>
      ${(() => { const P = wd.pesos || {}, pE = P['Patrimonio neto'] || 0, pB = P['Bancos'] || 0, pP = P['Proveedores con interés'] || 0, p0 = P['Proveedores sin costo'] || 0, pT0 = P['Préstamos a tasa 0'] || 0;
        return `<div class="recuadro-resumen"><b>¿Por qué el WACC da ${pc(w)}, casi lo mismo que la tasa libre de riesgo (${pc(wd.rf, 1)})?</b> Porque es un promedio ponderado y DESAB casi no usa capital caro.
        Sólo el ${pc(pE, 0)} del capital es patrimonio, que cuesta ${pc(wd.ke, 1)} (tasa libre de riesgo ${pc(wd.rf, 1)} + prima de mercado ${pc(wd.ke - wd.rf - wd.embi, 1)} + riesgo país ${pc(wd.embi, 1)}).
        El resto lo ponen bancos (${pc(pB, 0)} del capital, a ${pc(wd.kd, 1)}; ${pc((wd.kd || 0) * 0.65, 1)} después de impuestos), préstamos bancarios a tasa 0 atados a Corteva, Atanor e Inzira (${pc(pT0, 0)}, a 0 %), proveedores con interés (${pc(pP, 0)}, a ${pc(wd.i_prov, 1)}; ${pc((wd.i_prov || 0) * 0.65, 1)} después de impuestos) y proveedores sin costo (${pc(p0, 0)}, a 0 %).
        La cuenta: ${pc(pE, 0)} × ${pc(wd.ke, 1)} + ${pc(pB, 0)} × ${pc((wd.kd || 0) * 0.65, 1)} + ${pc(pT0, 0)} × 0 + ${pc(pP, 0)} × ${pc((wd.i_prov || 0) * 0.65, 1)} + ${pc(p0, 0)} × 0 = <b>${pc(w)}</b>.
        <br><br><b>Qué significa y qué no.</b> Es lo que DESAB <i>efectivamente paga</i> por su capital, gracias al crédito barato de proveedores (Corteva a tasa 0) y al escudo fiscal; sirve para medir el EVA: si el negocio cubre lo que cuesta financiarlo. <b>No es el retorno que exigiría un inversor</b> por el riesgo de DESAB: ninguna tasa en dólares de riesgo argentino puede estar debajo de la tasa libre de riesgo más el riesgo país (${pc(wd.rf + wd.embi, 1)}). Para valuar la empresa se usa el costo de oportunidad${ku != null ? ', Ku ' + pc(ku) : ''}, y el beneficio de los proveedores se suma aparte (APV).
        Por eso un WACC tan bajo también es una <b>fragilidad</b>: si Corteva corta la tasa 0 o acorta el plazo, el costo del capital sube y el spread baja.</div>`; })()}

      ${sec('2', 'La película', 'La cinta muestra lo que una tabla esconde', `ROIC contra WACC mes a mes, con la banda de error del WACC (precaución 8: ERP ± 1 pp, rango del riesgo país de 12 meses, Kd ± 1 pp y tasa implícita de proveedores ± 2 pp). Un spread dentro de la banda es una alerta; fuera, destrucción de valor.`)}
      <div class="ctrl">Ver ${seg('sp-v', [['mes', 'Mes a mes'], ['anual', 'Un punto por ejercicio']], 'anual')}<span class="nota">Horizonte: ${horTxt()}.</span></div>
      ${graf('sp-cinta', 'ROIC y WACC', 'Verde: el ROIC supera al WACC; rojo: debajo. Líneas punteadas: banda del WACC', FUENTE, 'alto')}

      ${sec('3', 'Mapa de creación de valor', crean.length ? `${crean.map(x => x.n).join(' y ')} con EVA positivo; ${destruyen.map(x => x.n).join(' y ')} con EVA negativo` : 'Ningún negocio con EVA positivor', `Margen NOPAT repetible contra rotación del capital. La curva es el margen mínimo exigido m* = WACC ÷ rotación (Ec. 1.3): arriba, EVA positivo; abajo, negativo. DESAB tiene una sola fuente de financiación, así que el WACC es el mismo en todos los negocios; por eso el mapa usa la rotación en lugar de un WACC por unidad. El tamaño de la burbuja es el capital: una burbuja grande debajo de la curva es la prioridad.`)}
      <div class="ctrl">Puntos ${seg('sp-g', [['unidades', 'Unidades de negocio'], ['rubros', 'Rubros de insumos'], ['plazas', 'Plazas']], 'unidades')}</div>
      <div class="rejilla r2">${graf('sp-mapa', 'Margen contra rotación', 'Margen NOPAT repetible y ventas ÷ capital, ' + per + '; curva m* = WACC ÷ rotación', FUENTE, 'alto')}
        ${graf('sp-mekko', 'Mekko de EVA: el valor como superficie', 'Ancho = capital; alto = ROIC repetible; área entre el techo y el WACC = EVA (M USD por año)', FUENTE, 'alto')}</div>

      ${sec('4', 'La probabilidad', `Con un desvío de ${pp(f.sigma_tot).replace('+', '')}, un spread de ${pp(f.spread)} el Monte Carlo da P(EVA < 0) = ${pc(MC.p_eva_neg)}`,
        `La foto es la densidad de los 10.000 EVA posibles de los próximos 12 meses, con la cola roja; la película, el abanico de percentiles del spread; la curva de excedencia lee cualquier umbral: la probabilidad de que el EVA quede debajo de cada valor. EVA esperado ${mus(MC.media)}, P5 ${mus(MC.p5)}, P95 ${mus(MC.p95)}; calificación de valor ${MC.calificacion}.`)}
      <div class="rejilla r3">${graf('sp-dens', 'Densidad del EVA con cola roja', 'Iteraciones por tramo de EVA, M USD, próximos 12 meses', 'Monte Carlo de 10.000 iteraciones, semilla 2026, correlaciones por Cholesky.')}
        ${graf('sp-fan', 'Abanico del spread', 'Percentiles 5, 25, 50, 75 y 95, pp, 12 meses móviles', FUENTE)}
        ${graf('sp-exc', 'Curva de excedencia', 'Probabilidad de que el EVA de 12 meses quede debajo de cada valor (M USD)', 'Monte Carlo de 10.000 iteraciones.')}</div>

      ${sec('5', 'Resolución del desafío', 'Las cinco preguntas del capítulo, respondidas con las cifras de DESAB')}
      <div class="resol">
        <p><b>¿Cómo puede tener EVA negativo con utilidad positiva?</b> Porque el NOPAT de ${mu(nop)} sólo descuenta el costo de la deuda que cobra interés. El costo del patrimonio —${pc(wd.ke)} anual sobre ${mu(pE * K)} de capital propio, unos ${mu(costoE)}— no figura en el estado de resultados. El capital entero cuesta ${mu(w * K)} por año (${pc(w)} × ${mu(K)}); el EVA de ${mus(f.eva)} es lo que queda después de pagarlo.</p>
        <p><b>¿Cuánto del WACC es riesgo país?</b> ${pp(rp).replace('+', '')} de los ${nf(w * 100, 1)} pp. Sin riesgo país el WACC sería ${pc(waccSinRP)} y el spread ${pp(f.roic - waccSinRP)}. DESAB no controla ese riesgo, pero sí cuánto patrimonio expone: cada 100 puntos básicos de EMBI mueven el WACC ${pp(pE * 0.01, 2).replace('+', '')} y el EVA ${mu(pE * 0.01 * K)} por año.</p>
        <p><b>¿Qué negocio tiene EVA positivo?</b> ${crean.length ? crean.map(x => `${x.n} (${mus(x.eva)})`).join(' y ') + ' con EVA positivo' : 'Ninguno con EVA positivo'}; ${destruyen.map(x => `${x.n} (${mus(x.eva)})`).join(' y ')} con EVA repetible negativo. Insumos tiene ${pc((U.ins || {}).K / K)} del capital: es la burbuja grande debajo de la curva. Antes de cerrar algo, la pregunta es cuánto capital se libera a valor de mercado (los deudores de una plaza se cobran; los bienes de uso no se recuperan a libros).</p>
        <p><b>¿Cuántos días de ciclo hacen falta para llevar el spread a cero?</b> El spread es cero cuando el capital cae a NOPAT ÷ WACC = ${nf(nop, 2)} ÷ ${nf(w, 4)} = ${mu(Kcero)}: hay que liberar ${mu(libera)}. Cada día de ciclo, en días de venta, equivale a ${nf(ven, 1)} ÷ 365 = ${mu(dia)} de capital: harían falta ${dd(libera / dia)} menos. Con el ROIC repetible alcanza con ${mu(liberaR)}, ${dd(liberaR / dia)}; o bien ${pp(dmarR, 2).replace('+', '')} más de margen NOPAT, o la mitad de cada cosa (${dd(liberaR / dia / 2)} y ${pp(dmarR / 2, 2).replace('+', '')}). El presupuesto con EVA positivo lo hace por los dos lados.</p>
        <p><b>¿Cuánto vale la ventaja —o la desventaja— competitiva?</b> VVC = CI × s ÷ (WACC − g + κ) = ${mu(K, 1)} × ${pp(f.spread_rep, 2)} ÷ (${pc(w)} + ${nf(KAPPA * 100, 0)} %) = ${mus(vvc)}, con g = 0 y κ = ${nf(KAPPA, 2)} (mediana de emergentes, Ec. 1.12). La vida media del spread es ln 2 ÷ κ = ${nf(tmed, 1)} años: si no se corrige, la competencia lo lleva a cero, pero mientras tanto resta valor.</p>
      </div>

      ${sec('6', 'Aplicaciones prácticas', 'Seis decisiones que cambian con el spread')}
      <div class="rejilla r2">
        <div><table class="t"><thead><tr><th class="izq">Rubro o negocio</th><th>Margen NOPAT repetible</th><th>Rotación</th><th>Margen mínimo m* = WACC ÷ rotación</th><th>Brecha</th></tr></thead><tbody>
          ${Object.entries(RB).map(([k, r]) => ({ n: NOMU[k] || k, m: r.margen_rep, rot: r.rotacion, mm: w / r.rotacion })).concat(uniOrden.filter(x => x.k !== 'ins').map(x => ({ n: x.n, m: x.m, rot: x.rot, mm: w / x.rot })))
            .map(r => `<tr><td class="izq">${r.n}</td><td>${pc(r.m, 2)}</td><td>${nf(r.rot, 2)}</td><td>${pc(r.mm, 2)}</td><td class="${r.m - r.mm >= 0 ? 'pos' : 'neg'}">${pp(r.m - r.mm, 2)}</td></tr>`).join('')}
        </tbody></table><div class="fuente">Política de precios: el piso de cada línea es su margen mínimo. Un descuento que lo perfora destruye valor aunque la operación deje utilidad. ${per}.</div></div>
        <ol class="aplic">
          <li><b>Asignación de capital.</b> Se prioriza por EVA, no por ROIC: Granos rinde ${pc((U.gra || {}).roic_rep)} sobre ${mu((U.gra || {}).K)} y crea ${mus((U.gra || {}).eva_rep)}; Insumos rinde ${pc((U.ins || {}).roic_rep)} sobre ${mu((U.ins || {}).K)} y resta ${mu(-(U.ins || {}).eva_rep)}. El dólar que importa es el de Insumos.</li>
          <li><b>Crédito a clientes.</b> Treinta días más de plazo a un cliente que compra USD 1 M por año inmovilizan ${mil(1e6 * 30 / 365)}; al WACC de ${pc(w)} cuestan ${mil(1e6 * 30 / 365 * w)} por año, más la mora esperada. Es el recargo del cotizador (WACC × días ÷ 365 + mora).</li>
          <li><b>Cerrar o reestructurar.</b> ${PL.filter(p => p.eva_rep < 0).length} plazas tienen EVA repetible negativo; la de EVA más bajo, ${(PL.slice().sort((a, b) => a.eva_rep - b.eva_rep)[0] || {}).plaza || '–'} (${mus((PL.slice().sort((a, b) => a.eva_rep - b.eva_rep)[0] || {}).eva_rep)}). Cerrar suma EVA sólo si el capital se libera: sus deudores se cobran, sus bienes de uso no valen libros.</li>
          <li><b>Remuneración variable.</b> Atar el bono a la mejora del EVA, no a su nivel: en los últimos 12 meses el EVA cambió ${mus(f.d_eva)} (momentum ${pp(f.momentum)}), ${mus(f.d_eva_ronic)} por el capital nuevo y ${mus(f.d_eva_wacc)} por el WACC, que la gerencia no controla.</li>
          <li><b>Diálogo con los bancos.</b> Un spread negativo con utilidad positiva anticipa problemas que el balance todavía no muestra. Hoy el spread es ${pp(f.spread)} y la probabilidad de EVA negativo ${pc(MC.p_eva_neg)}: conviene llegar al banco con el plan de EVA positivo, no con el balance.</li>
          <li><b>El ciclo de caja.</b> Un día de cobro inmoviliza ${mu(dia)} y cuesta ${mil(dia * 1e6 * w)} de EVA por año. Bajar el cobro a 85 días libera capital sin tocar precios.</li>
        </ol>
      </div>

      ${sec('7', 'Gramática visual del tablero', 'Dónde está cada gráfico del capítulo en la plataforma')}
      <table class="t"><thead><tr><th class="izq">Indicador</th><th class="izq">Foto (un momento)</th><th class="izq">Película (serie histórica)</th><th class="izq">Gráfico disruptivo</th></tr></thead><tbody>
        <tr><td class="izq"><b>Spread ROIC − WACC</b></td><td class="izq">Cascada ROIC → componentes del WACC → spread (§1, aquí)</td><td class="izq">Cinta ROIC contra WACC con banda (§2, aquí)</td><td class="izq">Mekko de EVA y mapa de valor (§3, aquí)</td></tr>
        <tr><td class="izq"><b>EVA Momentum</b></td><td class="izq">Cascada de ΔEVA: capital nuevo y WACC (§1, aquí)</td><td class="izq"><a href="#/pentagono">Barras de calidad y prestado</a></td><td class="izq"><a href="#/pentagono">Cuadrante margen de EVA contra momentum</a></td></tr>
        <tr><td class="izq"><b>Ciclo de conversión</b></td><td class="izq"><a href="#/pentagono">Cascada de días: cobro + stock − proveedores</a></td><td class="izq"><a href="#/pentagono">Líneas de los tres plazos</a></td><td class="izq"><a href="#/pentagono">Línea de tiempo del ciclo</a></td></tr>
        <tr><td class="izq"><b>RONIC</b></td><td class="izq"><a href="#/">RONIC contra ROIC y WACC (portada)</a></td><td class="izq"><a href="#/pentagono">Líneas con el WACC</a></td><td class="izq"><a href="#/palancas">Palancas del ROIC</a></td></tr>
        <tr><td class="izq"><b>P(EVA &lt; 0)</b></td><td class="izq">Densidad con cola roja (§4, aquí)</td><td class="izq">Abanico de percentiles (§4, aquí)</td><td class="izq">Curva de excedencia (§4, aquí)</td></tr>
      </tbody></table>

      ${sec('8', 'Precauciones de medición', 'Lista de verificación antes de mostrar el spread')}
      <table class="t verif"><thead><tr><th></th><th class="izq">Precaución</th><th class="izq">Cómo lo hace DESAB · ${G.F.mes(ym)}</th></tr></thead><tbody>
        ${[
          ['ok', 'Período y base explícitos', `ROIC ${pc(f.roic)} anual, 12 meses a ${G.F.mesL(ym)}, sobre capital promedio de 12 meses de ${mu(K)}.`],
          ['ok', 'Anualizar con cuidado', 'NOPAT de los últimos 12 meses sobre capital promedio de 12 meses; nunca un mes por doce (Granos es estacional).'],
          ['ok', 'Moneda coherente', `ROIC y WACC en USD nominales. Las ventas y los costos se pasan a dólares mes a mes; la remedición en pesos (${pp(f.roic_norep)} con el resto de la macro) se separa como no repetible.`],
          ['parcial', 'Capital a valor económico', `Bienes de uso ${mu(bu)} (${pc(bu / K)} del capital), reexpresados por RT 54, sin tasación. Si valieran 50 % más, el ROIC bajaría de ${pc(f.roic)} a ${pc(roicBU)}: el efecto es chico porque el capital de DESAB es capital de trabajo. Pendiente: tasación anual documentada.`],
          ['ok', 'Caja operativa mínima, no toda la caja', 'Un mes de estructura como caja operativa; la caja excedente y las inversiones financieras quedan afuera.'],
          ['ok', 'Impuesto operativo', 'NOPAT = (resultado operativo + interés implícito de proveedores) × (1 − 35 %): la tasa que se pagaría sin deuda.'],
          ['ok', 'Normalizaciones documentadas', 'El ROIC se abre en cinco causas repetibles y cuatro rentas macro; las partidas no recurrentes de estructura (refundición de TIC, ajustes de Dirección, siniestro) están listadas con su cuenta en «EVA positivo».'],
          [dentroBanda ? 'alerta' : 'ok', 'WACC como banda', `WACC ${pc(w)} en una banda de ${pc(bd.lo)} a ${pc(bd.hi)} (±${nf(bd.d * 100, 1)} pp). El spread total ${pp(f.spread)} ${totalFuera ? 'cae fuera de la banda: destrucción' : 'cae dentro de la banda'}; el repetible ${pp(f.spread_rep)} ${dentroBanda ? 'cae dentro: es una alerta, no una certeza' : 'cae fuera'}.`],
          ['na', 'Goodwill a la vista', 'No aplica: DESAB no tiene plusvalía por adquisiciones.'],
          ['ok', 'No recalcular el WACC cada mes', `Riesgo país promedio de los últimos seis meses (${pc(wd.embi, 2)}); revisión trimestral, la última en ${G.F.mesL(wd.revisado || ym)}.`]
        ].map(([e, t, d], i) => `<tr><td><span class="est ${e}">${{ ok: 'Cumple', parcial: 'Parcial', alerta: 'Alerta', na: 'No aplica' }[e]}</span></td><td class="izq"><b>${i + 1}. ${t}</b></td><td class="izq">${d}</td></tr>`).join('')}
      </tbody></table>

      ${sec('9', 'En la práctica', 'De dónde sale cada número y cómo se trata el IVA')}
      <p class="lead">El capital de la plataforma toma los deudores del ERP <b>con IVA</b>; las ventas y el NOPAT van <b>sin IVA</b>. Sacando el IVA de los deudores (${mu(ivaDeu)}, con la mezcla de alícuotas medida en Clarion: ${pc(IVA.ins, 1)} en insumos, 10,5 % en granos, 21 % en combustibles y servicios) el capital baja a ${mu(Ksin)}, el ROIC sube a ${pc(nop / Ksin)} y el EVA pasa de ${mus(f.eva)} a ${mus(nop - w * Ksin)}. Los proveedores también llevan IVA y pesan en el WACC, así que la lente con IVA es la coherente: se elige un criterio y no se cambia.</p>
      <table class="t"><thead><tr><th class="izq">Medida</th><th class="izq">Fórmula</th><th class="izq">De dónde sale en DESAB</th><th class="izq">IVA</th><th>${G.F.mes(ym)}</th></tr></thead><tbody>
        <tr><td class="izq"><b>Ventas netas</b></td><td class="izq">Ventas − IVA − devoluciones − bonificaciones</td><td class="izq">Comprobantes de venta de Clarion, pasados a USD mes a mes</td><td class="izq">Sin IVA</td><td>${mu(ven, 1)}</td></tr>
        <tr><td class="izq"><b>NOPAT</b></td><td class="izq">(Resultado operativo + interés implícito de proveedores) × (1 − 35 %)</td><td class="izq">Resultados por familia del ERP; causas repetibles y no repetibles</td><td class="izq">Sin IVA</td><td>${mu(nop)}</td></tr>
        <tr><td class="izq"><b>Capital invertido</b></td><td class="izq">Deudores + inventario + bienes de uso + caja operativa (los proveedores son fuente)</td><td class="izq">Saldos promedio de 12 meses del ERP; cuadro de bienes de uso RT 54</td><td class="izq">Deudores con IVA; inventario y bienes de uso sin IVA</td><td>${mu(K, 1)} (sin IVA ${mu(Ksin, 1)})</td></tr>
        <tr><td class="izq"><b>ROIC</b></td><td class="izq">NOPAT ÷ capital promedio</td><td class="izq">Cociente de las dos filas anteriores</td><td class="izq">Numerador sin IVA; denominador mixto</td><td>${pc(f.roic)} (sin IVA ${pc(nop / Ksin)})</td></tr>
        <tr><td class="izq"><b>WACC</b></td><td class="izq">Σ peso × costo de cada fuente, neto de impuesto</td><td class="izq">Patrimonio (Rf, ERP, beta, EMBI), bancos y proveedores con su tasa implícita medida</td><td class="izq">No aplica</td><td>${pc(w)}</td></tr>
        <tr><td class="izq"><b>EVA</b></td><td class="izq">(ROIC − WACC) × capital = NOPAT − WACC × capital</td><td class="izq">Cálculo</td><td class="izq">Coherente con el capital usado</td><td>${mus(f.eva)}</td></tr>
      </tbody></table>
      <div class="recuadro-resumen"><b>Resumen.</b> El spread ROIC − WACC es la medida primaria de creación de valor y el EVA lo pasa a dólares. El ROIC se abre en margen × rotación (${pc(f.margen_nopat, 2)} × ${nf(f.rotacion, 2)}); el WACC, en Rf, prima de mercado, riesgo país y el costo de bancos y proveedores. La identidad ΔEVA = (RONIC − WACC)·ΔCI − ΔWACC·CI une el spread con el momentum, el RONIC y el ciclo de caja, y la probabilidad de EVA negativo mide la incertidumbre del conjunto.</div>`;

    // ---- 1 · foto
    const roicF = uSel ? uSel.roic : f.roic;
    G.cascada('#sp-foto', [{ n: 'ROIC', v: roicF, total: true, color: G.C.real, tip: G.tTip('ROIC de 12 meses', [['NOPAT', mu(nop)], ['Capital promedio', mu(K)], ['Repetible', pc(f.roic_rep)], ['No repetible', pp(f.roic_norep)]], 'ROIC = NOPAT ÷ capital promedio') }]
      .concat(comps.filter(x => x.v || x.peso).map(x => ({ n: x.n, v: -x.v, costo: pc(x.costo, 1), peso: pc(x.peso, 0),
        tip: G.tTip(x.n, [['Costo de la fuente', pc(x.costo, 2)], ['× Peso en el capital', pc(x.peso, 1)], ['= Aporte al WACC', pc(x.v, 2)]], x.op) })))
      .concat([{ n: 'Spread', v: roicF - w, total: true, color: roicF - w >= 0 ? G.C.sube : G.C.baja, tip: G.tTip('Spread', [['ROIC', pc(f.roic)], ['− WACC', pc(w)], ['= Spread', pp(f.spread)], ['EVA = spread × capital', mus(f.eva)]]) }]),
      { unidad: 'p', rot: 30, medida: 'ROIC − aporte de cada fuente al WACC = spread', periodo: per, drill: p => abrirF && p && abrirF(p.n), llave: { desde: 1, hasta: comps.filter(x => x.v || x.peso).length, texto: 'WACC ' + pc(w), sub: 'lo que cuesta todo el capital' } });
    // ---- 1 · momentum
    if (a12 && a12.eva != null) G.cascada('#sp-mom', [
      { n: 'EVA hace 12 meses', v: a12.eva, total: true, color: G.C.ant, tip: G.tTip('EVA de 12 meses a ' + G.F.mesL(a12.ym), [['EVA', mus(a12.eva)]]) },
      { n: 'Capital nuevo', v: f.d_eva_ronic, tip: G.tTip('Efecto del capital nuevo', [['ΔNOPAT', mus(nop - a12.nopat)], ['ΔCapital', mus(K - a12.K_p)], ['(RONIC − WACC)·ΔCI', mus(f.d_eva_ronic)]], 'Lo que explica la operación.') },
      { n: 'Cambio del WACC', v: f.d_eva_wacc, tip: G.tTip('Efecto del WACC', [['WACC hace 12 meses', pc(a12.wacc)], ['WACC hoy', pc(w)], ['−ΔWACC × CI', mus(f.d_eva_wacc)]], 'No lo controla la gerencia: no debería entrar en el bono.') },
      { n: 'EVA hoy', v: f.eva, total: true, color: f.eva >= 0 ? G.C.sube : G.C.baja }], { unidad: 'M', medida: 'EVA de hace 12 meses → EVA de hoy', periodo: per,
        drill: p => !p || !ctx.nivelRoic ? null : p.n === 'EVA hace 12 meses' ? { titulo: 'ROIC de ' + G.F.mesL(a12.ym), nivel: ctx.nivelRoic(a12.ym) } : p.n === 'Cambio del WACC' ? abrirF && abrirF('WACC') : { titulo: 'ROIC de ' + G.F.mesL(ym), nivel: ctx.nivelRoic(ym) } });

    // ---- 2 · película con banda
    let vista = 'anual';
    const pintaCinta = () => {
      const ss = S.serie.meses.filter(x => x.roic != null && enHor(x.ym) && (vista !== 'anual' || x.ym.slice(5) === '06' || x.ym === ym));
      const xf = vista === 'anual' ? (m => m.slice(5) === '06' ? 'EJ' + m.slice(2, 4) : G.F.mes(m)) : G.F.mes;
      const bs = ss.map(x => { const d = wdDe(S, x.ym); return d ? banda(S, x.ym, Object.assign({}, d, { wacc: x.wacc })) : { lo: null, hi: null, d: null }; });
      G.cinta('#sp-cinta', { x: ss.map(x => x.ym), a: { n: 'ROIC', d: ss.map(x => x.roic) }, b: { n: 'WACC', d: ss.map(x => x.wacc) } }, { xFmt: xf, periodo: horTxt(),
        drill: i => ss[i] && ctx.nivelRoic ? { titulo: 'ROIC de ' + G.F.mesL(ss[i].ym), nivel: ctx.nivelRoic(ss[i].ym) } : null,
        extra: [{ type: 'line', name: 'ROIC repetible', data: ss.map(x => x.roic_rep), symbol: 'none', lineStyle: { width: 1.6, color: G.C.s[0] } },
          { type: 'line', name: 'Banda del WACC', data: bs.map(b => b.hi), symbol: 'none', lineStyle: { width: 1, type: 'dotted', color: G.C.gris } },
          { type: 'line', data: bs.map(b => b.lo), symbol: 'none', lineStyle: { width: 1, type: 'dotted', color: G.C.gris } }],
        tip: i => { const x = ss[i], b = bs[i]; return G.tTip(xf(x.ym) + ' · 12 meses', [['ROIC', pc(x.roic)], ['  repetible', pc(x.roic_rep)], ['WACC', pc(x.wacc)], ['  banda', pc(b.lo) + ' a ' + pc(b.hi)], ['Spread', pp(x.spread)], ['EVA', mus(x.eva)], ['Capital promedio', mu(x.K_p)]], 'Banda = peso del patrimonio × (1 pp + mitad del rango del EMBI) + peso de bancos × 1 pp × 0,65 + peso de proveedores con interés × 2 pp × 0,65.'); } });
    };
    pintaCinta();
    onSeg('sp-v', v => { vista = v; pintaCinta(); });

    // ---- 3 · mapa y mekko
    const grupo = g => g === 'rubros' ? Object.entries(RB).map(([k, r]) => ({ n: NOMU[k] || k, K: r.K, roic: r.roic_rep, eva: r.eva_rep, m: r.margen_rep, rot: r.rotacion }))
      : g === 'plazas' ? PL.map(p => ({ n: p.plaza, K: p.K, roic: p.roic_rep, eva: p.eva_rep, m: p.margen_rep, rot: p.rotacion }))
      : uniOrden;
    const pintaMapa = g => {
      const it = grupo(g).filter(x => x.rot > 0 && x.m != null);
      const kmax = Math.max(...it.map(x => x.K));
      const c = G.dispersion('#sp-mapa', { puntos: it.map(x => ({ x: x.rot, y: x.m, n: x.n, r: 10 + 34 * Math.sqrt(x.K / kmax), color: x.roic >= w ? G.C.sube : G.C.baja, op: 0.55,
        tip: G.tTip(x.n, [['Margen NOPAT repetible', pc(x.m, 2)], ['Rotación (ventas ÷ capital)', nf(x.rot, 2)], ['ROIC repetible = margen × rotación', pc(x.roic)], ['Margen mínimo = WACC ÷ rotación', pc(w / x.rot, 2)], ['Capital', mu(x.K)], ['EVA repetible', mus(x.eva)]], 'Arriba de la curva, EVA positivo; abajo, negativo.') })) },
        { ux: 'x', uy: 'p', xt: 'Rotación del capital (veces por año, escala logarítmica)', yt: 'Margen NOPAT repetible', etiquetas: true, medida: 'Margen contra rotación; tamaño = capital', periodo: per,
          leyenda: [{ n: 'EVA positivo', c: G.C.sube }, { n: 'EVA negativo', c: G.C.baja }, { n: 'Margen mínimo = WACC ÷ rotación', c: G.C.roja, k: 'lin dash' }] });
      if (!c) return;
      const rs = it.map(x => x.rot), r0 = Math.min(...rs) * 0.7, r1 = Math.max(...rs) * 1.4, ms = it.map(x => x.m);
      const curva = []; for (let i = 0; i <= 60; i++) { const r = r0 * Math.pow(r1 / r0, i / 60); curva.push([r, w / r]); }
      const ymin = Math.min(...ms, 0) - 0.01, ymax = Math.max(...ms, w / r0 > 0.2 ? 0.2 : w / r0) + 0.01;
      const nS = c.getOption().series.length;
      c.setOption({ xAxis: { type: 'log', min: r0, max: r1, logBase: 10, axisLabel: { formatter: v => nf(v, v < 10 ? 1 : 0) } }, yAxis: { min: ymin, max: Math.min(ymax, 0.25) },
        series: Array(nS).fill({}).concat([{ type: 'line', data: curva, symbol: 'none', silent: true, lineStyle: { color: G.C.roja, type: 'dashed', width: 1.4 }, areaStyle: { color: G.C.baja, opacity: 0.05, origin: 'start' } }]) });
      mekko('#sp-mekko', grupo(g).filter(x => x.K > 0).sort((a, b) => b.K - a.K), w, { periodo: per });
    };
    pintaMapa('unidades');
    onSeg('sp-g', pintaMapa);

    // ---- 4 · probabilidad
    G.histograma('#sp-dens', MC.hist, { umbral: 0 });
    const ssF = S.serie.meses.filter(x => x.spread != null && x.sigma_tot != null && enHor(x.ym));
    abanico('#sp-fan', ssF, G.F.mes);
    const ex = MC.excedencia;
    G.lineas('#sp-exc', { x: ex.x.map(v => nf(v, 1)), series: [{ n: 'P(EVA < x)', d: ex.p, color: G.C.s[0], area: true }] },
      { unidad: 'p', min: 0, max: 1, umbral: MC.p_eva_neg, umbralTxt: 'P(EVA < 0) ' + pc(MC.p_eva_neg), medida: 'Probabilidad acumulada del EVA de los próximos 12 meses', periodo: 'eje x en M USD',
        tip: i => G.tTip('EVA debajo de ' + mu(ex.x[i]), [['Probabilidad', pc(ex.p[i])]], 'Curva de excedencia: lee cualquier umbral. EVA en riesgo ' + mu(MC.ear) + '; CVaR ' + mus(MC.cvar) + '.') });
  }

  return { vSpread, drillFoto };
})();
