/* Qué prescribimos · Óptimo integrado (#/optimo-integrado), 04/12/2026.
   Una sola decisión para crear valor, tener la liquidez necesaria, cuidar la solvencia y administrar el riesgo: palancas operativas,
   línea, descubierto, pesos a dólares, cobertura con futuro y su garantía, elegidos juntos en un programa lineal estocástico.
   Datos: /api/pentagono/optimo-integrado (pentagono/optimo_integrado.py). Gráficos con G.* */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const fm = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + (Math.abs(v) < 5000 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, 2) + ' M');
  const fs = v => v == null || !isFinite(v) ? '–' : (v > 0.5 ? '+' : v < -0.5 ? '−' : '') + (Math.abs(v) < 5000 ? nf(Math.abs(v) / 1e3, 1) + ' mil' : nf(Math.abs(v) / 1e6, 2) + ' M');
  const fp = (v, d = 0) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %';
  const fecha = s => { if (!s) return '–'; const d = String(s).slice(0, 10).split('-'); return d[2] + '/' + d[1] + '/' + d[0]; };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  function estilos() {
    if ($('#oi-estilos')) return;
    const s = document.createElement('style'); s.id = 'oi-estilos';
    s.textContent = `.oi-f{font-family:var(--mono,ui-monospace,Consolas,monospace);font-size:13px;line-height:1.7;white-space:pre-wrap;background:#FBFAF7;border-top:2px solid var(--tinta);border-bottom:1px solid var(--grilla);padding:12px 16px;margin:10px 0}
.oi-dec{border-left:4px solid var(--roja,#E3120B);padding:10px 16px;background:#FBFAF7;font-size:15px;line-height:1.55;margin:12px 0}
.oi-ctrl{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;font-size:13px;margin:10px 0 4px}
.oi-ctrl label{display:flex;gap:6px;align-items:center}.oi-ctrl select{font:inherit;padding:3px 6px;border:1px solid var(--regla);background:#fff}
.oi-ctrl button{font:600 12.5px var(--sans);padding:5px 12px;border:1px solid var(--tinta);background:#fff;cursor:pointer}
.oi-t{width:100%;border-collapse:collapse;font-size:13px;margin:6px 0}.oi-t th{text-align:right;font-weight:600;border-bottom:1px solid var(--tinta);padding:4px 6px}
.oi-t th.izq,.oi-t td.izq{text-align:left}.oi-t td{text-align:right;padding:4px 6px;border-bottom:1px solid var(--grilla);font-variant-numeric:tabular-nums;white-space:nowrap}
.oi-t td.izq{white-space:normal}.oi-t tr.sel td{background:#FDF1EF}.oi-ok{color:#2B8A3E;font-weight:600}.oi-no{color:#C8102E;font-weight:600}
.oi-nota{font-size:12.5px;color:var(--tinta2);line-height:1.55}`;
    document.head.appendChild(s);
  }

  async function vista(app, ctx) {
    estilos();
    const { encab, kpi, graf, api } = ctx;
    app.innerHTML = encab('Qué prescribimos · Óptimo integrado', 'Una sola decisión para valor, liquidez, solvencia y riesgo',
      'Las palancas de cobro y stock, la línea, el descubierto, los pesos que pasan a dólares y la cobertura con dólar futuro se eligen juntas. El programa maximiza el EVA esperado menos el riesgo de la cola, con la caja mínima, la deuda y el Z″ como límites. Además dice cuánto valor cuesta cada límite.') +
      `<div class="oi-ctrl">
        <label><span class="po-l">Aversión al riesgo λ</span><select id="oi-l"><option value="0">0 · sólo el promedio</option><option value="1">1</option><option value="3" selected>3 · la de la casa</option><option value="6">6</option></select></label>
        <label><span class="po-l">Caja bajo la mínima</span><select id="oi-a"><option value="0.5">50 % · escenario central</option><option value="0.1" selected>10 % · prudente</option><option value="0.05">5 %</option></select></label>
        <label><span class="po-l">Z″ exigido</span><select id="oi-z"><option value="" selected>4,35 · nunca en zona crítica</option><option value="cierre">no empeorar el cierre</option><option value="5.85">5,85 · zona segura</option></select></label>
        <button id="oi-go">Recalcular</button></div>
      <div id="oi-c"><p class="cargando">Resolviendo el programa…</p></div>`;
    let O;
    async function cargar(q) {
      const c = $('#oi-c'); c.style.opacity = .5;
      try { O = await api('/api/pentagono/optimo-integrado' + (q || '')); } catch (e) { c.innerHTML = `<div class="aviso">No se pudo resolver: ${esc(e.message)}</div>`; c.style.opacity = 1; return; }
      if (!O || O.error) { c.innerHTML = `<div class="aviso">${esc((O || {}).error || 'Sin datos')}</div>`; c.style.opacity = 1; return; }
      pintar(O); c.style.opacity = 1;
    }
    $('#oi-go').onclick = () => {
      const p = new URLSearchParams({ lambda: $('#oi-l').value, alfa: $('#oi-a').value, rehacer: '1' });
      const z = $('#oi-z').value;
      if (z === 'cierre' && O) p.set('zmeta', String(O.entradas.z_cierre)); else if (z) p.set('zmeta', z);
      cargar('?' + p.toString());
    };

    function pintar(O) {
      const V = O.valor, Dc = O.decision, S = O.solvencia, L = O.liquidez, R = O.riesgo, SP = O.precios_sombra, E = O.entradas, P = O.parametros;
      const usadas = Dc.palancas.filter(p => p.uso > 0.005);
      const cub = Dc.a_cubrir_maximo > 0 ? Dc.cobertura_futuro / Dc.a_cubrir_maximo : 0;
      const sinZ = S.holgura_meta_faltante > 1e-6;
      $('#oi-c').innerHTML = `
        ${O.oficial === false ? '<div class="aviso">Prueba con otros parámetros: no reemplaza la corrida oficial del día.</div>' : ''}<div class="oi-dec"><b>La decisión de hoy (${fecha(O.ultimo_real)}, hasta el ${fecha(O.horizonte)}):</b>
          ejecutar ${usadas.length} palancas, que liberan ${fm(usadas.reduce((a, p) => a + p.caja_a_junio, 0))} de caja a junio y suman ${fm(V.eva_palancas)} de EVA;
          pasar a dólares invertidos ${fm(Dc.pesos_a_dolares)} de pesos que sobran; cubrir con dólar futuro ${fm(Dc.cobertura_futuro)} (${fp(cub)} de lo que queda en pesos), con ${fm(Dc.garantia)} de garantía;
          y usar la línea en dólares hasta ${fm(Dc.linea.pico)}${Dc.linea.dia_pico ? ' (pico el ' + fecha(Dc.linea.dia_pico) + ')' : ''}, ${Dc.descubierto.pico > 1 ? 'con descubierto ' + fm(Dc.descubierto.pico) : 'sin descubierto'}.
          ${sinZ ? `<br><span class="oi-no">El Z″ pedido no se alcanza: faltan ${nf(S.holgura_meta_faltante, 2)} puntos, unos ${fm(S.deuda_a_bajar_para_la_meta)} menos de deuda en el pico.</span>` : ''}</div>
        <div class="kpis k4">${[
          kpi('Valor neto esperado a junio', fs(V.neto_esperado), 'EVA de las palancas − costo de la línea + resultado cambiario esperado'),
          kpi('Peor 5 % cambiario (CVaR)', fs(R.cvar5), `posición en pesos ${fm(Dc.posicion_pesos)} a 90 días; λ = ${nf(R.lambda, 0)}`, R.cvar5 < -500000 ? 'no' : 'ok'),
          kpi('Caja: probabilidad de quedar bajo la mínima', fp(L.prob_max_un_dia, 0), `el peor día; mínima ${fm(L.caja_minima)}; z = ${nf(L.z_alfa, 2)}`, L.prob_max_un_dia > (P.alfa_liquidez + 0.005) ? 'no' : 'ok'),
          kpi('Z″ esperado con la decisión', nf(S.z_esperado, 2), `cierre ${E.balance_mes} ${nf(S.z_cierre, 2)} · peor escenario ${nf(S.z_peor_escenario, 2)} · exacto ${nf(S.z_esperado_exacto, 2)}`, S.z_peor_escenario < 4.35 ? 'no' : S.z_esperado < 5.85 ? 'av' : 'ok'),
          kpi('Deuda / EBITDA en el pico', S.deuda_ebitda_pico == null ? '–' : nf(S.deuda_ebitda_pico, 2) + '×', `tope 3,1× (FIX) · deuda nueva hasta ${fm(S.tope_por_ebitda)}`),
          kpi('Línea en dólares', fm(Dc.linea.pico), `${Dc.linea.dias_uso} días · costo ${fm(Dc.linea.costo)} hasta junio`),
          kpi('Cobertura con dólar futuro', fm(Dc.cobertura_futuro), `de ${fm(Dc.a_cubrir_maximo)} · garantía ${fm(Dc.garantia)}`),
          kpi('EVA de las palancas', fs(V.eva_palancas), `${usadas.length} palancas · hasta el ${fecha(O.horizonte)}`)].join('')}</div>

        <h2 class="sec">La fórmula</h2>
        <p>Una sola cuenta junta lo que antes resolvían cinco pantallas por separado: la posición óptima, la posición oficial, el equilibrio, la neurosimbólica y el valor con solvencia. Todas usan los mismos escenarios y los mismos parámetros.</p>
        <div class="oi-f">máx   Σ (EVAₖ − costoₖ)·xₖ  −  Σ (kd·Lₜ + rd·Dₜ)/365  +  E[Rₛ]  +  λ·CVaR₅%(Rₛ)          ← valor menos riesgo
s. a. cajaₜ + Σ xₖ·liberaₖ,ₜ + Lₜ + Dₜ − g·H  ≥  caja mínima + z·σₜ     cada día       ← liquidez
      Lₜ + Dₜ ≤ pico ≤ 3,1·EBITDA − deuda bancaria ;  Lₜ ≤ tope del Director AyF          ← capacidad de deuda
      Z″(pico, ΔPN esperado) ≥ Z″ exigido ;  Z″(pico, ΔPNₛ) ≥ 4,35 en cada escenario         ← solvencia
      Rₛ = P·r₀ₛ + Y·(r_USD − r₀ₛ − c) + H·(r_cubₛ − r₀ₛ)                                    ← riesgo cambiario</div>
        <table class="oi-t"><thead><tr><th class="izq">Término</th><th class="izq">Qué es</th><th>Hoy</th></tr></thead><tbody>
          <tr><td class="izq">xₖ</td><td class="izq">Cuánto de cada palanca (cobro y stock por unidad, Corteva en término, rebates, tasa 0, tarjeta agro, renovar deuda): de 0 a 1</td><td>${E.palancas} palancas</td></tr>
          <tr><td class="izq">Lₜ, Dₜ</td><td class="izq">Línea en dólares (kd) y descubierto (rd), día por día</td><td>${fp(E.kd, 2)} · ${fp(E.rd, 2)}</td></tr>
          <tr><td class="izq">σₜ, z</td><td class="izq">Error medido del pronóstico del saldo y la prudencia exigida: con α = ${fp(P.alfa_liquidez)}, z = ${nf(L.z_alfa, 2)}</td><td>${E.dias} días</td></tr>
          <tr><td class="izq">P, Y, H</td><td class="izq">Posición neta en pesos del balance; pesos de caja que pasan a dólares; monto cubierto con futuro A3 (garantía g = 8 %)</td><td>${fm(E.posicion_pesos)}</td></tr>
          <tr><td class="izq">r₀ₛ</td><td class="izq">Resultado en dólares de un peso fijo a 90 días en cada escenario de devaluación (modelo de la posición óptima)</td><td>devaluación ${fp(E.devaluacion_3m, 1)} · salto ${fp(E.prob_salto)}</td></tr>
          <tr><td class="izq">CVaR₅%</td><td class="izq">Promedio del 5 % de escenarios peores (Rockafellar–Uryasev); λ dice cuánto pesa frente al promedio</td><td>λ = ${nf(R.lambda, 0)} · ${nf(R.escenarios, 0)} escenarios</td></tr>
          <tr><td class="izq">Z″</td><td class="izq">Altman para emergentes con el balance del cierre (${E.balance_mes}): la deuda nueva lo baja ${nf(E.dz_por_millon_deuda, 3)} por millón; el patrimonio lo sube ${nf(E.dz_por_millon_pn, 3)} por millón</td><td>${nf(E.z_cierre, 2)}</td></tr>
          <tr><td class="izq">EBITDA, deuda</td><td class="izq">De los límites de deuda (${esc(E.limites_mes || '')}): la deuda nueva no puede llevar la relación arriba de 3,1 veces</td><td>${fm(E.ebitda_12m)} · ${fm(E.deuda_bancaria)}</td></tr>
        </tbody></table>

        <h2 class="sec">Cuánto cuesta cada límite</h2>
        <p>Los precios sombra son la relación entre valor, liquidez, solvencia y riesgo, medida: dicen cuánto EVA (ajustado por riesgo, hasta junio) se gana si un límite se afloja una unidad. Un precio cero quiere decir que ese límite hoy no aprieta.</p>
        <table class="oi-t"><thead><tr><th class="izq">Límite</th><th>Precio sombra</th><th class="izq">Lectura</th></tr></thead><tbody>
          <tr><td class="izq">Caja mínima (${fm(L.caja_minima)})</td><td>${nf(SP.liquidez_por_usd_de_caja_minima * 100, 1)} centavos por dólar</td><td class="izq">Cada dólar más de caja mínima exigida cuesta eso hasta junio, en línea y palancas. Aprieta ${SP.liquidez_dias_activos} días.</td></tr>
          <tr><td class="izq">Tope de la línea (${fm(E.tope_linea)})</td><td>${nf((SP.linea_por_usd_de_tope || 0) * 100, 1)} centavos</td><td class="izq">${(SP.linea_por_usd_de_tope || 0) > 1e-4 ? 'El tope aprieta: más línea crearía valor.' : 'No aprieta: el pico queda debajo del tope.'}</td></tr>
          <tr><td class="izq">Deuda ≤ 3,1 × EBITDA</td><td>${nf((SP.deuda_por_usd_de_tope || 0) * 100, 1)} centavos</td><td class="izq">${(SP.deuda_por_usd_de_tope || 0) > 1e-4 ? 'La capacidad de deuda aprieta.' : `No aprieta: el pico usa ${nf(S.deuda_ebitda_pico, 2)} veces el EBITDA.`}</td></tr>
          <tr><td class="izq">Z″ exigido (${nf(S.z_meta, 2)})</td><td>${SP.solvencia_por_punto_z_meta == null ? '–' : fm(SP.solvencia_por_punto_z_meta) + ' por punto'}</td><td class="izq">${sinZ ? `No se alcanza: faltan ${nf(S.holgura_meta_faltante, 2)} puntos.` : (SP.solvencia_por_punto_z_meta || 0) > 1 ? 'Aprieta: pedir menos Z″ liberaría valor.' : 'No aprieta con la decisión de hoy.'}</td></tr>
          <tr><td class="izq">Z″ ≥ 4,35 en cada escenario</td><td>${fm(SP.solvencia_escenarios_por_punto_z_piso)}</td><td class="izq">Ni en el peor escenario cambiario el Z″ entra en zona crítica (peor: ${nf(S.z_peor_escenario, 2)}).</td></tr>
        </tbody></table>

        ${graf('oi-caja', 'La caja día por día con la decisión', `USD · mínima ${fm(L.caja_minima)} y la exigencia con el error del pronóstico (P(caja < mínima) ≤ ${fp(P.alfa_liquidez)})`, 'Fuente: caja oficial (multiescala + renovación medida), palancas de la caja por unidad, línea y garantía elegidas por el programa.', 'alto')}

        <h2 class="sec">La decisión, palanca por palanca</h2>
        <table class="oi-t"><thead><tr><th class="izq">Palanca</th><th class="izq">Responsable</th><th>Uso</th><th>Caja a junio</th><th>EVA a junio</th><th>Costo</th></tr></thead><tbody>
          ${Dc.palancas.map(p => `<tr class="${p.uso > 0.005 ? 'sel' : ''}"><td class="izq">${esc(p.nombre)}${p.supuesto ? ' <span class="oi-nota">(supuesto)</span>' : ''}</td><td class="izq">${esc(p.responsable || '')}</td><td>${fp(p.uso)}</td><td>${fm(p.caja_a_junio)}</td><td>${fs(p.eva_horizonte)}</td><td>${fm(p.costo)}</td></tr>`).join('')}
          <tr><td class="izq">Pesos de caja que pasan a dólares invertidos a 48 h</td><td class="izq">Tesorería</td><td>${fp(Dc.pesos_que_sobran ? Dc.pesos_a_dolares / Dc.pesos_que_sobran : 0)}</td><td>${fm(Dc.pesos_a_dolares)}</td><td colspan="2" class="izq">sobre ${fm(Dc.pesos_que_sobran)} que exceden el pico de 15 días</td></tr>
          <tr><td class="izq">Cobertura de la posición en pesos con dólar futuro A3</td><td class="izq">Tesorería con la Dirección</td><td>${fp(cub)}</td><td>−${fm(Dc.garantia)}</td><td colspan="2" class="izq">${fm(Dc.cobertura_futuro)} cubiertos; la garantía sale de la caja mientras dure</td></tr>
        </tbody></table>

        <h2 class="sec">La frontera: qué cambia si cambia lo que se exige</h2>
        <table class="oi-t"><thead><tr><th class="izq">Caso</th><th>Valor esperado</th><th>Peor 5 %</th><th>Ajustado por riesgo</th><th>Línea pico</th><th>Cobertura</th><th>Z″ esperado</th><th class="izq">Solvencia</th></tr></thead><tbody>
          <tr class="sel"><td class="izq"><b>Hoy (λ = ${nf(R.lambda, 0)}, α = ${fp(P.alfa_liquidez)})</b></td><td>${fs(V.neto_esperado)}</td><td>${fs(R.cvar5)}</td><td>${fs(V.neto_ajustado_por_riesgo)}</td><td>${fm(Dc.linea.pico)}</td><td>${fm(Dc.cobertura_futuro)}</td><td>${nf(S.z_esperado, 2)}</td><td class="izq">${sinZ ? '<span class="oi-no">no alcanza</span>' : '<span class="oi-ok">cumple</span>'}</td></tr>
          ${(O.frontera || []).map(f => f.error ? `<tr><td class="izq">${esc(f.caso)}</td><td colspan="7" class="izq">${esc(f.error)}</td></tr>` : `<tr><td class="izq">${esc(f.caso)}</td><td>${fs(f.neto_esperado)}</td><td>${fs(f.cvar5)}</td><td>${fs(f.neto_ajustado)}</td><td>${fm(f.linea_pico)}</td><td>${fm(f.cobertura)}</td><td>${nf(f.z_esperado, 2)}</td><td class="izq">${f.falta_z > 1e-6 ? `<span class="oi-no">faltan ${nf(f.falta_z, 2)} puntos (${fm(f.deuda_a_bajar)} menos de deuda)</span>` : '<span class="oi-ok">cumple</span>'}</td></tr>`).join('')}
        </tbody></table>
        <p class="oi-nota">Cómo se lee: sin aversión al riesgo (λ = 0) el programa no cubre y gana un poco más en promedio, pero el peor 5 % pasa a ${fs(((O.frontera || []).find(f => /λ = 0/.test(f.caso)) || {}).cvar5)}. Pedir más liquidez sube el pico de la línea. Ningún plan dentro de estas palancas lleva el Z″ a zona segura: para eso hace falta bajar deuda o capital, no sólo ordenar la caja.</p>

        <h2 class="sec">Lo que este programa todavía no hace</h2>
        <ul class="oi-nota">
          <li>El Z″ es el del último cierre con las decisiones encima, no un balance proyectado completo a junio.</li>
          <li>El riesgo cambiario es el de la posición en pesos de hoy a 90 días; se vuelve a decidir todos los días.</li>
          <li>Los dividendos quedan en cero por la regla «sólo con EVA positivo» (EVA de 12 meses ${fs(E.eva_12m)}).</li>
          <li>El techo de Donaldson se informa en Valor y solvencia, pero no restringe: en sus escenarios de recesión DESAB ya da insolvente.</li>
          <li>Las variables del productor (retenciones, alquiler, margen bruto, grano sin vender, tasa del crédito, Brasil y China) ya se miden desde el 04/12/2026 (Manual, capítulo 11), pero todavía no entran como factores de riesgo: el único riesgo que simula el programa es el cambiario.</li>
        </ul>
        <p class="oi-nota">Fuente: pentagono/optimo_integrado.py (HiGHS, ${nf(O.segundos, 1)} s); corrida ${fecha(O.generado)} ${String(O.generado || '').slice(11, 16)}. Parámetros en pentagono/parametros_caja.py y tesoreria/posicion_optima.py.</p>`;
      // caja día por día
      const base = L.saldo || [], dias = L.dias || base.map((_, i) => String(i));
      if (window.G && base.length) {
        G.lineas('#oi-caja', { x: dias, series: [
          { n: 'Caja con la decisión', d: base.map(v => v / 1e6), color: G.C.real },
          { n: 'Exigida (mínima + z·σ)', d: (L.exigido || []).map(v => v / 1e6), color: G.C.ant, punteada: true, sinEtiqueta: true },
          { n: 'Caja mínima', d: base.map(() => L.caja_minima / 1e6), color: G.C.roja, punteada: true, sinEtiqueta: true }] },
          { unidad: 'M', etiquetas: false, xFmt: fecha });
      }
    }
    cargar();
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['optimo-integrado', 'Óptimo integrado: valor, liquidez, solvencia y riesgo', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Plan de valor', [['optimo-integrado', 'Óptimo integrado: valor, liquidez, solvencia y riesgo']]]);
})();
