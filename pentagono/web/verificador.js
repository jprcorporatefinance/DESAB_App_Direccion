/* Tablero de la Dirección · Verificador de cifras y lecciones del error (29/11/2026, pedido de JPR).
   Qué hicimos mal con el costo de capital y por qué; las 14 reglas de medición con su estado de hoy; y la prueba de las zonas:
   ¿el EVA negativo de las plazas grandes es la realidad o la forma de medir?
   Datos: GET /api/pentagono/verificador (verificacion/verificador.py) y /api/pentagono/costo-capital. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const AZUL = '#1F4E79', AZUL2 = '#4F7AA8', AZUL3 = '#9DB4CC', VERDE = '#2B8A3E', NEG = '#9B2335', GRIS = '#8C8C8C', TINTA = '#121212', GRILLA = '#E6E3DD', AMBAR = '#B07A1A';
  const nf = (v, d = 2) => v == null || !isFinite(v) ? '–' : Number(v).toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const sg = v => v > 0 ? '+' : v < 0 ? '−' : '';
  const P = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) * 100, d) + ' %';
  const Ms = (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v), d) + ' M';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const charts = [];
  const tip = { backgroundColor: '#fff', borderColor: TINTA, borderWidth: 1, extraCssText: 'border-radius:0;max-width:420px;white-space:normal', textStyle: { color: TINTA, fontSize: 12 } };
  const COL = { 'pasa': VERDE, 'aviso': AMBAR, 'no pasa': NEG };
  const ESC = { causa: 'Oficial: reparto por causa', bonif_costo_total: 'Prueba: bonificaciones por costo total', servicios_por_facturas: 'Prueba: servicios centrales por facturas', registro: 'Antes: donde se cargaba la nota de crédito' };
  const DIAG = { negativa: ['no crea valor con ningún criterio', NEG], positiva: ['crea valor con todos los criterios', VERDE], equilibrio: ['en equilibrio (EVA ≈ 0)', AZUL], incierta: ['incierto: depende del reparto', AMBAR] };

  function estilos() {
    if ($('#vf-est')) return;
    const s = document.createElement('style'); s.id = 'vf-est';
    s.textContent = `
.vf{max-width:1120px}
.vf-kick{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.09em;color:var(--tinta2);display:flex;align-items:center;gap:8px;margin:0 0 6px}
.vf-kick i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.vf h1{font:400 42px/1.08 var(--serif);letter-spacing:-.02em;margin:4px 0 10px;max-width:1040px}
.vf .baj{font:italic 19px/1.45 var(--serif);color:var(--tinta2);margin:0 0 8px;max-width:940px}
.vf .firma{font:600 11.5px var(--sans);color:var(--gris);text-transform:uppercase;letter-spacing:.07em;margin:6px 0 18px}
.vf-sec{border-top:2px solid var(--tinta);margin-top:40px;padding-top:8px}
.vf-sec h2{font:400 28px/1.18 var(--serif);margin:4px 0 6px;max-width:1040px}
.vf-p{font:16px/1.6 var(--serif);max-width:880px;margin:8px 0}
.vf-porque{font:15px/1.55 var(--serif);max-width:950px;margin:10px 0 6px}
.vf-porque b{font-family:var(--sans);font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-right:6px}
.vf-cifras{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:14px 0 18px}
.vf-cifra{padding:12px 16px 12px 0}.vf-cifra+.vf-cifra{padding-left:16px;border-left:1px solid var(--grilla)}
.vf-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.vf-cifra .v{font:400 32px/1.15 var(--serif);margin:4px 0}.vf-cifra .d{font-size:12.5px;color:var(--tinta2)}
@media(max-width:900px){.vf-cifras{grid-template-columns:1fr 1fr}.vf h1{font-size:30px}}
.vf-causas{counter-reset:c;list-style:none;padding:0;margin:10px 0}
.vf-causas li{counter-increment:c;display:grid;grid-template-columns:2.4em 1fr;gap:4px 12px;border-top:1px solid var(--grilla);padding:10px 0}
.vf-causas li:before{content:counter(c);font:400 28px/1 var(--serif);color:${NEG}}
.vf-causas b.t{font:600 15px var(--sans);display:block;margin-bottom:2px}.vf-causas .d{font:15px/1.5 var(--serif)}
.vf-causas .r{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:${VERDE};margin-top:4px;display:block}
.vf-tab{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
.vf-tab th{text-align:left;font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--tinta2);border-bottom:1px solid var(--tinta);padding:6px 10px 6px 0;vertical-align:bottom}
.vf-tab td{border-bottom:1px solid var(--grilla);padding:7px 10px 7px 0;vertical-align:top;line-height:1.42}.vf-tab td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.vf-est{display:inline-block;font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.05em;padding:2px 7px;border:1.5px solid currentColor;white-space:nowrap}
.vf-graf{position:relative;border-top:1px solid var(--tinta);padding-top:10px;margin:12px 0 6px}
.vf-graf:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.vf-graf h3{font:700 15px var(--sans);margin:4px 0 2px}.vf-graf .sub{font-size:12.5px;color:var(--gris);margin:0 0 6px}.vf-graf .fte{font-size:11.5px;color:var(--gris);margin-top:4px}
.vf-rec{border-top:2px solid var(--tinta);border-bottom:1px solid var(--grilla);padding:10px 0;margin:12px 0;font:15.5px/1.55 var(--serif);max-width:960px}
.vf-rec.esp{border-top-color:${VERDE}}.vf-rec.mal{border-top-color:${NEG}}
.vf-rec b.t{display:block;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-bottom:4px}
.vf-flujo{display:grid;grid-template-columns:repeat(5,1fr);border-top:1px solid var(--tinta);margin:10px 0}
.vf-flujo div{padding:10px 12px 10px 0;font:14px/1.45 var(--serif)}.vf-flujo div+div{padding-left:12px;border-left:1px solid var(--grilla)}
.vf-flujo b{display:block;font:400 24px/1 var(--serif);color:${AZUL};margin-bottom:4px}
@media(max-width:900px){.vf-flujo{grid-template-columns:1fr}.vf-flujo div+div{padding-left:0;border-left:0;border-top:1px solid var(--grilla)}}
.vf-mini{font-size:12px;color:var(--gris)}`;
    document.head.appendChild(s);
  }
  const graf = (id, t, sub, fte, alto = 360) => `<div class="vf-graf"><h3>${esc(t)}</h3><p class="sub">${esc(sub)}</p><div id="${id}" style="width:100%;height:${alto}px"></div><div class="fte">Fuente: ${esc(fte)}</div></div>`;

  async function vista(app, ctx) {
    estilos(); charts.splice(0).forEach(c => { try { c.dispose(); } catch (e) { /* */ } });
    app.innerHTML = '<div class="cargando">Corriendo las reglas de medición sobre las cifras de hoy…</div>';
    let V, CC;
    try { [V, CC] = await Promise.all([ctx.cache('verificador', () => ctx.api('/api/pentagono/verificador')), ctx.cache('costo-capital', () => ctx.api('/api/pentagono/costo-capital'))]); }
    catch (e) { app.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message || e)}</div>`; return; }
    const C = V.conteo, R = V.robustez_plazas, E = {}; CC.escenarios.forEach(x => E[x.id] = x);
    const firmes = R.plazas.filter(p => p.estado === 'negativa'), cambian = R.plazas.filter(p => p.estado === 'incierta'), positivas = R.plazas.filter(p => p.estado === 'positiva'), equil = R.plazas.filter(p => p.estado === 'equilibrio');
    const nopasa = V.resultados.filter(r => r.estado === 'no pasa');
    const peor = firmes.slice().sort((a, b) => a.escenarios.causa - b.escenarios.causa)[0];
    const RC = R.reparto_causa || {}, PC = RC.pesos_proveedor || {};
    const rango = p => { const v = ['causa', 'bonif_costo_total', 'servicios_por_facturas'].map(k => p.escenarios[k]); return [Math.min(...v), Math.max(...v)]; };
    const pied = R.plazas.find(p => p.plaza === 'Piedritas') || R.plazas[0];

    app.innerHTML = `<div class="vf">
      <div class="vf-kick"><i></i>6 · Gobierno · Control de calidad de las cifras</div>
      <h1>Antes de llegar a la Dirección, cada cifra pasa ${V.resultados.length} reglas; hoy ${C['no pasa']} no pasan, y el reparto por zona ya está corregido</h1>
      <p class="baj">El costo de capital de 17–22 % no era un error de cuenta sino de método: se comparaba el ROIC con la tasa equivocada y convivían dos juegos de parámetros. Las mismas fallas de método aparecen en el EVA por zona. Acá están las causas, las reglas que las evitan y lo que cambia al aplicarlas.</p>
      <div class="firma">Equipo JPR · ${esc(new Date(V.generado).toLocaleString('es-AR'))} · motor: verificacion/verificador.py · agente: verificador-cifras</div>
      <div class="vf-cifras">
        <div class="vf-cifra"><div class="n">Reglas que pasan</div><div class="v" style="color:${VERDE}">${C.pasa}</div><div class="d">de ${V.resultados.length} probadas sobre los datos de hoy</div></div>
        <div class="vf-cifra"><div class="n">Con aviso</div><div class="v" style="color:${AMBAR}">${C.aviso}</div><div class="d">se informan con su advertencia</div></div>
        <div class="vf-cifra"><div class="n">No pasan</div><div class="v" style="color:${NEG}">${C['no pasa']}</div><div class="d">no se informan como conclusión hasta corregir</div></div>
        <div class="vf-cifra"><div class="n">Plazas con signo incierto</div><div class="v" style="color:${NEG}">${cambian.length} de ${R.plazas.length}</div><div class="d">claramente negativo con un criterio y positivo con otro</div></div>
      </div>

      <div class="vf-sec"><div class="vf-kick"><i></i>El error del costo de capital</div>
        <h2>Cinco fallas encadenadas llevaron a una vara de 17–22 % que rechazaba cualquier inversión</h2>
        <ol class="vf-causas">
          <li><div><b class="t">Se usó la tasa de otra pregunta.</b><div class="d">El Ku (${P(E.ku.tasa)}) responde cuánto vale la empresa si toda la pagaran los dueños. El ROIC se mide sobre el capital bruto, que en un ${P(CC.pesos_ej26.prov_interes + CC.pesos_ej26.prov_sin_costo, 0)} financian los proveedores a ${P(CC.parametros.i_prov.valor, 1)} o gratis. Compararlos era cobrar ${P(E.ku.tasa, 1)} sobre plata que cuesta 0–6 %.</div><span class="r">Regla M2 · cada medida contra su tasa</span></div></li>
          <li><div><b class="t">Convivían dos juegos de parámetros.</b><div class="d">El EVA oficial usaba un Ke de ${P(CC.ke.anterior)} (βu 0,80, R² 0,30, sin βpaís ni primas); la valuación, βu 0,465, R² 0,48, βpaís 1,24 y 5 pp de primas. Cada pantalla tenía su número. Desde el 29/11 todas leen la misma tabla (parametros_capital.py).</div><span class="r">Regla M1 · una sola tabla de parámetros</span></div></li>
          <li><div><b class="t">No se ancló en lo que el mercado le cobra a DESAB.</b><div class="d">Los bancos le prestan a 5–8 % y los planes de proveedores cuestan ${P(CC.parametros.i_prov.valor, 1)}: una vara de 17 % no tenía correlato en ningún precio observado.</div><span class="r">Regla M3 · la vara dentro del rango de mercado</span></div></li>
          <li><div><b class="t">No se contrastó con el sector.</b><div class="d">El agro de EE. UU. rinde 7,28 % contra un costo de 7,27 %: un EVA chico negativo es la norma. Con una vara de 17 %, el sector entero «no serviría».</div><span class="r">Regla M8 · contrastar con el sector</span></div></li>
          <li><div><b class="t">La cifra salió sin rango ni puente.</b><div class="d">Se informó un número puntual, sin decir que con la tasa razonable el EVA repetible pasaba de −8,7 M a −1,2 M, ni cómo se llegaba de un número al otro.</div><span class="r">Reglas M9 y M12 · sensibilidad declarada y puente</span></div></li>
        </ol>
        <div class="vf-rec"><b class="t">Quién lo detectó y qué cambia</b>Lo marcaron los directores y la intuición de un dueño (8 %), no nuestros controles. Desde hoy el verificador corre sobre cada cifra antes de emitirla. El agente verificador-cifras audita textos, láminas y planillas con las mismas reglas, y rechaza lo que no tenga traza, tasa correcta y rango.</div>
      </div>

      <div class="vf-sec"><div class="vf-kick"><i></i>Las reglas de medición, hoy</div>
        <h2>${nopasa.length ? `${nopasa.length === 1 ? 'Una regla no pasa' : nopasa.length + ' reglas no pasan'} hoy: ${nopasa.map(r => esc((r.nombre || r.id).toLowerCase())).join('; ')}` : 'Todas las reglas probadas pasan hoy'}</h2>
        <table class="vf-tab"><thead><tr><th></th><th>Regla</th><th>Estado</th><th>Evidencia con los datos de hoy</th><th>Error que evita</th></tr></thead><tbody>
          ${V.resultados.map(r => `<tr><td>${esc(r.id)}</td><td><b>${esc(r.nombre || '')}</b><div class="vf-mini">${esc(r.exige || '')}</div></td><td><span class="vf-est" style="color:${COL[r.estado]}">${esc(r.estado)}</span></td><td>${esc(r.evidencia)}</td><td class="vf-mini">${esc(r.error_que_evita || '')}</td></tr>`).join('')}
          ${V.reglas.filter(r => !V.resultados.some(x => x.id === r.id)).map(r => `<tr><td>${esc(r.id)}</td><td><b>${esc(r.nombre)}</b><div class="vf-mini">${esc(r.exige)}</div></td><td><span class="vf-est" style="color:${AZUL}">la aplica el agente</span></td><td class="vf-mini">${esc(r.como_se_prueba)}</td><td class="vf-mini">${esc(r.error_que_evita)}</td></tr>`).join('')}
        </tbody></table>
      </div>

      <div class="vf-sec"><div class="vf-kick"><i></i>Las zonas: ¿medición o realidad?</div>
        <h2>Corregido el reparto, Piedritas pasa de ${Ms(pied.escenarios.registro)} a ${Ms(pied.escenarios.causa)}${pied.estado === 'equilibrio' ? ' y queda en equilibrio' : ''}; ${peor ? esc(peor.plaza) + ' no crea valor con ningún criterio (' + Ms(peor.escenarios.causa) + ')' : 'ninguna plaza pierde con todos los criterios'}, y ${cambian.length ? cambian.length + (cambian.length > 1 ? ' plazas quedan inciertas' : ' plaza queda incierta') : 'ninguna queda incierta'}</h2>
        <p class="vf-porque"><b>Por qué este gráfico</b>Cada fila es una plaza y cada punto su EVA de EJ${String(R.ej).slice(2)} con un criterio de reparto razonable: mismo EBIT total, mismo capital y tasa única de ${P(R.tasa)}. La franja gris clara es ±${P(R.tolerancia_eq, 1)} de la venta de la plaza; adentro, el EVA es cero a los fines prácticos, porque el reparto lo mueve más que eso. El círculo hueco es cómo se medía antes. El rombo verde es la contribución: lo que deja la plaza antes de la estructura central, con su propio capital.</p>
        ${graf('vf-g-rob', 'EVA de cada plaza según el criterio de reparto', 'M USD · EJ' + String(R.ej).slice(2) + ' · tasa ' + P(R.tasa) + ' · plazas de insumos ordenadas por venta', 'verificacion/verificador.py sobre rentabilidad.plazas_meses (reparto por causa desde 29/11/2026) y el mayor de Clarion (4.1.06.01 por proveedor)', 440)}
        <div class="vf-rec mal"><b class="t">Lo que corregimos el 29/11</b>Las bonificaciones de proveedores se cargaban a la sucursal donde entra la nota de crédito: iban de ${P(Math.min(...R.plazas.map(p => p.bonif_registrada)), 1)} a ${P(Math.max(...R.plazas.map(p => p.bonif_registrada)), 1)} de la venta. Ahora cada plaza lleva la parte de lo que vendió de cada proveedor que las paga: Corteva pone el ${P(PC.CORTEVA || 0, 0)} y BASF el ${P(PC.BASF || 0, 0)}. Por eso quedan entre ${P(Math.min(...R.plazas.map(p => p.bonif_causa)), 1)} y ${P(Math.max(...R.plazas.map(p => p.bonif_causa)), 1)}: la plaza que más Corteva vende recibe más rebate. Dirección y Tesorería, que se repartían por margen y por venta, pasan a la cantidad de facturas. El crédito de Villa Dolores no era un error: la Planta de fertilizantes gana ${Ms(((R.creditos || {}).planta_fertilizantes || 0) / 1e6)} y ese margen vuelve a quien vende fertilizante. El EVA total no cambia (${Ms(R.eva_total_registro)} antes y ${Ms(R.eva_total)} ahora, con la tasa única): sólo cambia qué plaza lleva cada parte.</div>
        <table class="vf-tab"><thead><tr><th>Plaza</th><th class="n">Ventas</th><th class="n">Bonif. antes</th><th class="n">Bonif. ahora</th><th class="n">Estructura central</th><th class="n">Margen de la planta incluido</th><th class="n">Gastos directos</th><th class="n">Días de cobro</th><th class="n">EVA antes</th><th class="n">EVA ahora</th><th class="n">Rango</th><th class="n">Contribución</th><th>Diagnóstico</th></tr></thead><tbody>
          ${R.plazas.map(p => { const [lo, hi] = rango(p), D = DIAG[p.estado] || ['', GRIS]; return `<tr><td>${esc(p.plaza)}</td><td class="n">${nf(p.ventas / 1e6, 1)} M</td><td class="n">${P(p.bonif_registrada, 1)}</td><td class="n">${P(p.bonif_causa, 1)}</td><td class="n">${P(p.central_criterio, 1)}</td><td class="n">${P(p.creditos_centrales, 1)}</td><td class="n">${P(p.gastos_directos, 1)}</td><td class="n">${nf(p.dias_cobro, 0)}</td><td class="n">${Ms(p.escenarios.registro)}</td><td class="n"><b>${Ms(p.escenarios.causa)}</b></td><td class="n vf-mini">${Ms(lo)} a ${Ms(hi)}</td><td class="n">${Ms(p.contribucion)}</td>
            <td style="color:${D[1]};font-weight:600">${D[0]}</td></tr>`; }).join('')}
        </tbody></table>
        <div class="vf-rec esp"><b class="t">Lo que es real</b>Las plazas, juntas, cubren sus gastos directos y su propio capital: la contribución total es ${Ms(R.contribucion_total)}. Lo que lleva el total a ${Ms(R.eva_total)} es la estructura central y los bienes de uso centrales. ${equil.length ? `${equil.map(p => esc(p.plaza)).join(', ')} está${equil.length > 1 ? 'n' : ''} en equilibrio: EVA ≈ 0, como el sector agro (ROIC 7,28 % contra 7,27 %). ` : ''}${firmes.length ? `No crea${firmes.length > 1 ? 'n' : ''} valor con ningún criterio: ${firmes.map(p => `${esc(p.plaza)} (${Ms(p.escenarios.causa)}; gastos directos ${P(-p.gastos_directos, 1)} de la venta; cobro a ${nf(p.dias_cobro, 0)} días)`).join(', ')}. ` : ''}${peor ? `La que importa es ${esc(peor.plaza)}: pierde con cualquier criterio y su problema está en sus gastos directos, no en el reparto. ` : ''}${positivas.length ? `${positivas.map(p => esc(p.plaza)).join(', ')} crea${positivas.length > 1 ? 'n' : ''} valor con todos los criterios.` : ''}</div>
      </div>

      <div class="vf-sec"><div class="vf-kick"><i></i>Cómo trabaja el verificador</div>
        <h2>Ningún número sale sin traza, tasa correcta, suma al total y rango declarado</h2>
        <div class="vf-flujo">
          <div><b>1</b>Se reproduce la cifra contra su fuente (Clarion, estados firmados, extractos) al centavo.</div>
          <div><b>2</b>El motor de reglas corre M1–M9 sobre los datos de la app: parámetros, tasa, mercado, doble conteo, sumas, reparto, sector, sensibilidad.</div>
          <div><b>3</b>El agente <i>verificador-cifras</i> audita el texto o la planilla cifra por cifra con las ${V.resultados.length} reglas.</div>
          <div><b>4</b>Dictamen: aprobada, aprobada con advertencias o rechazada, con qué corregir y de dónde sale cada número.</div>
          <div><b>5</b>Las planillas que llegan (cierre, conciliaciones) vuelven con cada error, su causa y la regla para que no se repita.</div>
        </div>
      </div>
    </div>`;

    // gráfico de robustez: franja de equilibrio, rango de los criterios razonables, puntos por criterio, «antes» hueco y contribución
    const pl = R.plazas, keys = Object.keys(ESC), prueba = keys.filter(k => k !== 'registro');
    const colores = { causa: AZUL, bonif_costo_total: AZUL3, servicios_por_facturas: AZUL2, registro: GRIS };
    const c = echarts.init($('#vf-g-rob'), null, { renderer: 'svg' }); charts.push(c);
    const barra = (lo, hi, i, api, est) => { const a = api.coord([lo, i]), b = api.coord([hi, i]); return { type: 'line', shape: { x1: a[0], y1: a[1], x2: b[0], y2: b[1] }, style: est }; };
    c.setOption({ animation: false, grid: { left: 130, right: 30, top: 58, bottom: 40 }, legend: { top: 0, left: 0, textStyle: { fontSize: 11.5 }, itemWidth: 12 },
      tooltip: { ...tip, trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: ps => { const p = pl[ps[0].dataIndex], D = DIAG[p.estado] || ['']; return `<b>${esc(p.plaza)}</b> · ${esc(D[0])}` + keys.map(k => `<br>${esc(ESC[k])}: ${Ms(p.escenarios[k])}`).join('') + `<br>Contribución: ${Ms(p.contribucion)}<div style="margin-top:4px;color:#444">equilibrio: ±${Ms(p.tolerancia)} · bonificaciones ${P(p.bonif_registrada, 1)} antes, ${P(p.bonif_causa, 1)} ahora</div>`; } },
      yAxis: { type: 'category', inverse: true, data: pl.map(p => p.plaza), axisTick: { show: false }, axisLine: { lineStyle: { color: TINTA } }, axisLabel: { fontSize: 12, color: TINTA } },
      xAxis: { type: 'value', axisLine: { show: false }, splitLine: { lineStyle: { color: GRILLA } }, axisLabel: { formatter: v => nf(v, 1) + ' M', fontSize: 11 } },
      series: [
        { type: 'custom', silent: true, renderItem: (pr, api) => barra(-api.value(1), api.value(1), api.value(0), api, { stroke: '#EDEBE6', lineWidth: 18 }),
          data: pl.map((p, i) => [i, p.tolerancia]), encode: { x: 1, y: 0 }, tooltip: { show: false }, z: 0 },
        { type: 'custom', silent: true, renderItem: (pr, api) => barra(api.value(1), api.value(2), api.value(0), api, { stroke: '#9E9E9E', lineWidth: 5, opacity: 0.55 }),
          data: pl.map((p, i) => { const v = prueba.map(k => p.escenarios[k]); return [i, Math.min(...v), Math.max(...v)]; }), encode: { x: [1, 2], y: 0 }, tooltip: { show: false }, z: 1 },
        ...keys.map(k => ({ type: 'scatter', name: ESC[k], symbol: k === 'registro' ? 'emptyCircle' : 'circle', symbolSize: k === 'causa' ? 12 : 10,
          itemStyle: k === 'registro' ? { color: GRIS, borderWidth: 1.5 } : { color: colores[k] }, data: pl.map(p => p.escenarios[k]), z: k === 'causa' ? 5 : 3 })),
        { type: 'scatter', name: 'Contribución', symbol: 'diamond', symbolSize: 11, itemStyle: { color: VERDE }, data: pl.map(p => p.contribucion), z: 4,
          markLine: { silent: true, symbol: 'none', lineStyle: { color: TINTA, width: 1 }, label: { show: false }, data: [{ xAxis: 0 }] } }] });
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['verificador', 'Control de calidad de las cifras', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-control', 'Calidad de las cifras', [['verificador', 'Verificador de cifras y lecciones']]]);
})();
