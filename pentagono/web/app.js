/* Tablero de la Dirección · DESAB · El Pentágono del Valor
   Flujograma de navegación: cierre del mes → pentágono → ROIC repetible / no repetible → presupuesto y palancas → caja diaria →
   estados RT 54 → tablero tradicional → bienes de uso → organización. Todo número baja hasta el comprobante. */
(function () {
  const F = G.F, $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const S = { serie: null, cierre: null, mes: null, hor: 'serie', uni: 'cons', cache: {} };
  const guardar = (k, v, ses) => { try { (ses ? sessionStorage : localStorage).setItem('pent-' + k, v); } catch (e) { } };
  const leer = (k, ses) => { try { return (ses ? sessionStorage : localStorage).getItem('pent-' + k); } catch (e) { return null; } };
  // horizonte de los gráficos de series: toda la historia, el ejercicio en curso, el anterior y el actual, o tres años
  const UNIS = [['cons', 'Consolidado'], ['ins', 'Insumos'], ['comb', 'Combustibles'], ['gra', 'Granos'], ['serv', 'Servicios']];
  const HOR = [['serie', 'Toda la serie'], ['ej', 'Ejercicio en curso'], ['dos', 'Ejercicio anterior y actual'], ['m36', 'Últimos 36 meses']];
  const ej = ym => +ym.slice(0, 4) + (+ym.slice(5, 7) >= 7 ? 1 : 0);
  const mesesEJ = e => Array.from({ length: 12 }, (_, i) => `${e - 1 + (i >= 6)}-${String((i + 6) % 12 + 1).padStart(2, '0')}`);
  const sumaMes = (ym, n) => { let y = +ym.slice(0, 4), m = +ym.slice(5, 7) + n; while (m > 12) { m -= 12; y++; } while (m < 1) { m += 12; y--; } return `${y}-${String(m).padStart(2, '0')}`; };

  const desdeHor = () => S.hor === 'ej' ? `${ej(S.mes) - 1}-07` : S.hor === 'dos' ? `${ej(S.mes) - 2}-07` : S.hor === 'm36' ? sumaMes(S.mes, -35) : (S.desde12 || '0000-00');
  const horTxt = () => S.hor === 'ej' ? `${F.ej(ej(S.mes))}, julio a ${F.mes(S.mes)}` : S.hor === 'dos' ? `${F.ej(ej(S.mes) - 1)} y ${F.ej(ej(S.mes))} a ${F.mes(S.mes)}` : S.hor === 'm36' ? `36 meses a ${F.mes(S.mes)}` : `toda la serie a ${F.mes(S.mes)}`;
  const enHor = ym => ym >= desdeHor() && ym <= S.mes;
  /* graf.js recorta solo al horizonte cualquier serie mensual (eje aaaa-mm) que no sea una proyección, y rotula el período con horTxt() */
  G.hor = { desde: () => S.mes && S.hor !== 'serie' ? desdeHor() : '0000-00', hasta: () => S.mes || '9999-99', txt: () => S.mes ? horTxt() : '', ultimo: () => S.serie && S.serie.ultimo, activo: true };

  async function api(url, opt) {
    // si la conexión se corta (servidor reiniciándose, VPN que parpadea), se reintenta dos veces antes de mostrar el error
    let r;
    for (let i = 0; ; i++) {
      try { r = await fetch(url, Object.assign({ credentials: 'same-origin' }, opt || {})); break; }
      catch (e) { if (i >= 2 || (opt && opt.method && opt.method !== 'GET')) throw new Error('No se pudo conectar con la plataforma (' + e.message + '). Probá de nuevo en unos segundos.'); await new Promise(z => setTimeout(z, 2500 * (i + 1))); }
    }
    const t = await r.text();
    let j; try { j = JSON.parse(t); } catch (e) { throw new Error(r.status === 401 || r.redirected ? 'Sesión vencida: volvé a ingresar a la plataforma.' : 'Respuesta inválida del servidor.'); }
    if (!r.ok || j.error) throw new Error(j.error || ('Error ' + r.status));
    return j;
  }
  const cache = (k, f) => S.cache[k] || (S.cache[k] = f().catch(e => { delete S.cache[k]; throw e; }));
  const fila = ym => S.serie.meses.find(f => f.ym === ym);
  const fAnt = (ym, n = 12) => fila(sumaMes(ym, -n));

  // ------------------------------------------------------------------ piezas de página
  const graf = (id, t, sub, fuente, clase = '', ley = '') => `<div class="graf"><h3>${t}</h3>${sub ? `<p class="sub">${sub}</p>` : ''}${ley ? `<div class="leyenda">${ley}</div>` : ''}<div class="lienzo ${clase}" id="${id}"></div>${fuente ? `<div class="fuente">${fuente}</div>` : ''}</div>`;
  const ley = items => items.map(([t, c, k]) => `<span><i class="${k || ''}" style="background:${c}"></i>${t}</span>`).join('');
  const kpi = (l, v, s, sem, clic, tip) => `<div class="kpi ${clic ? 'clic' : ''}" ${clic ? `data-ir="${clic}"` : ''} ${tip ? `title="${esc(tip)}"` : ''}><div class="kl">${sem ? `<span class="sem ${sem}"></span>` : ''}${l}</div><div class="kv">${v}</div><div class="ks">${s || ''}</div></div>`;
  const encab = (sobre, tit, baj) => `<div class="sobre">${sobre}</div><h1 class="tit">${tit}</h1>${baj ? `<p class="bajada">${baj}</p>` : ''}`;
  const seg = (id, ops, act) => `<span class="seg" id="${id}">${ops.map(([v, t]) => `<button data-v="${v}" class="${v === act ? 'act' : ''}">${t}</button>`).join('')}</span>`;
  const onSeg = (id, fn) => $$('#' + id + ' button').forEach(b => b.onclick = () => { $$('#' + id + ' button').forEach(x => x.classList.toggle('act', x === b)); fn(b.dataset.v); });
  const error = (el, e) => { el.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message || e)}</div>`; };
  const ligar = root => $$('[data-ir]', root).forEach(x => x.onclick = () => location.hash = x.dataset.ir);
  const FUENTE = 'Fuente: métricas mensuales de Clarion (desab_bi), método de Rentabilidad vigente desde el 09/11/2026 y «El Pentágono del Valor».';

  // ------------------------------------------------------------------ panel de drill (niveles apilados con migas)
  const D = {
    pila: [],
    abrir(titulo, render, nuevo = true) {
      if (nuevo) this.pila = [];
      this.pila.push({ titulo, render });
      $('#drill').classList.add('abierto'); $('#velo').classList.add('abierto'); $('#drill').setAttribute('aria-hidden', 'false');
      this.pintar();
    },
    sumar(titulo, render) { this.abrir(titulo, render, false); },
    ir(i) { this.pila = this.pila.slice(0, i + 1); this.pintar(); },
    cerrar() { $('#drill').classList.remove('abierto'); $('#velo').classList.remove('abierto'); $('#drill').setAttribute('aria-hidden', 'true'); this.pila = []; },
    async pintar() {
      const n = this.pila.length - 1, c = $('#drill-cuerpo');
      $('#migas').innerHTML = this.pila.map((p, i) => i < n ? `<a data-i="${i}">${esc(p.titulo)}</a> ›` : `<span class="yo">${esc(p.titulo)}</span>`).join(' ');
      $$('#migas a').forEach(a => a.onclick = () => this.ir(+a.dataset.i));
      c.innerHTML = '<div class="cargando" style="padding:40px 0;font-size:15px">Leyendo…</div>';
      try { await this.pila[n].render(c); } catch (e) { error(c, e); }
      c.scrollTop = 0;
    }
  };
  $('#drill-x').onclick = () => D.cerrar(); $('#velo').onclick = () => D.cerrar();
  document.addEventListener('keydown', e => { if (e.key === 'Escape') D.cerrar(); });

  // niveles comunes ---------------------------------------------------
  function nivelComprobante(id, tipo = 'asiento') {
    return async c => {
      const d = await api(`/api/drill/operacion?tipo=${tipo}&id=${id}`);
      const cab = d.cabecera || {};
      const dl = o => `<dl>${Object.entries(o).filter(([k, v]) => v != null && v !== '' && v !== 0 && typeof v !== 'object').map(([k, v]) => `<dt>${esc(k)}</dt><dd>${typeof v === 'number' ? F.n(v) : esc(v)}</dd>`).join('')}</dl>`;
      const tabla = rr => !rr || !rr.length ? '' : `<div class="tabla-env" style="max-height:360px"><table class="t"><thead><tr>${Object.keys(rr[0]).map(k => `<th>${esc(k)}</th>`).join('')}</tr></thead><tbody>${rr.map(r => `<tr>${Object.values(r).map(v => `<td class="${typeof v === 'number' ? 'n' : 'izq'}">${typeof v === 'number' ? (Math.abs(v) > 999 ? F.n(v) : v) : esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
      const o = d.origen || {};
      c.innerHTML = `<div class="ficha"><h3>${tipo === 'asiento' ? 'Asiento ' + esc(cab.nro || id) : 'Comprobante ' + esc(cab.comprobante || id)}</h3>
        <p class="nota">${esc(cab.concepto || '')} · ${esc(cab.fecha || '')}</p>${dl(cab)}<h4>Renglones</h4>${tabla(d.renglones)}
        ${o.tipo ? `<h4 style="margin-top:16px">Origen: ${esc(o.tipo)}</h4>${dl(o.cabecera || {})}${tabla(o.renglones)}` : ''}</div>`;
    };
  }
  function nivelAsientos(cta, desde, hasta, titulo) {
    return async c => {
      const d = await api(`/api/pentagono/asientos?cuenta=${encodeURIComponent(cta)}&desde=${desde}&hasta=${hasta}`);
      let filtro = null;
      const pinta = () => {
        const ff = filtro ? d.filas.filter(f => f.contraparte === filtro) : d.filas;
        $('#as-t', c).innerHTML = `<table class="t"><thead><tr><th>Fecha</th><th>Asiento</th><th>Concepto</th><th>Contraparte</th><th>Comprobante</th><th>USD</th><th>$</th></tr></thead><tbody>${ff.slice(0, 600).map(f => `<tr class="clic" data-id="${f.idasiento}"><td>${f.fecha}</td><td>${f.nro}</td><td class="izq">${esc((f.concepto || '').slice(0, 48))}</td><td class="izq">${esc(f.contraparte.slice(0, 32))}</td><td class="izq">${esc([f.tipo_cbte, f.nro_cbte].filter(Boolean).join(' '))}</td><td class="${F.signo(f.usd)}">${F.usd(f.usd)}</td><td>${F.ars(f.ars)}</td></tr>`).join('')}</tbody></table>`;
        $$('#as-t tr.clic', c).forEach(r => r.onclick = () => D.sumar('Asiento', nivelComprobante(r.dataset.id)));
        $('#as-f', c).innerHTML = filtro ? `<span class="chip">${esc(filtro)}<button>×</button></span>` : '';
        if (filtro) $('#as-f button', c).onclick = () => { filtro = null; pinta(); };
      };
      const top = d.por_contraparte.slice(0, 15);
      c.innerHTML = `<h3>${esc(titulo || 'Cuenta ' + cta)}</h3><p class="nota">${F.mes(desde)}${desde !== hasta ? ' a ' + F.mes(hasta) : ''} · ${d.n} renglones${d.limite ? ' (los 2.000 mayores)' : ''} · total USD ${F.usd(d.total_usd)}. Tocá una contraparte para filtrar y un renglón para ver el asiento y su comprobante.</p>
        ${graf('as-g', 'Por cliente o proveedor', 'USD del período', '', 'bajo')}<div id="as-f" class="ctrl"></div><div class="tabla-env" id="as-t"></div>`;
      G.barras('#as-g', { cats: top.map(x => x.n.slice(0, 34)), series: [{ n: 'USD', d: top.map(x => x.usd / 1e6), colores: top.map(x => x.usd >= 0 ? G.C.real : G.C.baja), tips: top.map(x => G.tTip(x.n, [['USD', F.usd(x.usd)], ['$', F.ars(x.ars)], ['Renglones', x.k]], x.tipo ? 'Contraparte: ' + x.tipo : '')) }] },
        { horizontal: true, etiq: 190, alClic: j => { filtro = top[j].n; pinta(); } });
      $('#as-g', c).style.height = Math.max(200, top.length * 22 + 40) + 'px'; echarts.getInstanceByDom($('#as-g', c)).resize();
      pinta();
    };
  }
  function nivelCausa(causa, desde, hasta) {
    return async c => {
      const d = await api(`/api/pentagono/causa?causa=${encodeURIComponent(causa)}&desde=${desde}&hasta=${hasta}`);
      const ff = d.filas.filter(f => !f.saldo).slice(0, 30), sal = d.filas.filter(f => f.saldo).slice(0, 30);
      c.innerHTML = `<h3>${esc(causa)}</h3><p class="lead">${esc(d.explica)}</p><p class="nota">${F.mes(desde)}${desde !== hasta ? ' a ' + F.mes(hasta) : ''}. ${esc(d.aviso)}</p>
        ${ff.length ? graf('ca-g', 'Cuentas contables que la forman', 'USD del período · tocá una cuenta para ver sus asientos', '', 'alto') : ''}
        ${sal.length ? graf('ca-s', 'Saldos al cierre del período', 'USD', '', 'alto') : ''}<div id="ca-sub"></div><div id="ca-uni"></div>`;
      const pinta = (id, xs) => {
        G.barras('#' + id, { cats: xs.map(x => (x.cuenta || '').slice(0, 40)), series: [{ n: 'USD', d: xs.map(x => x.usd / 1e6), colores: xs.map(x => x.usd >= 0 ? G.C.sube : G.C.baja), tips: xs.map(x => G.tTip(x.cuenta, [['Cuenta', x.cta], ['Concepto', x.concepto], ['USD', F.usd(x.usd)], ['$', F.ars(x.ars)], ['Renglones', x.n]])) }] },
          { horizontal: true, etiq: 230, alClic: j => D.sumar(xs[j].cuenta, nivelAsientos(xs[j].cta, desde, hasta, xs[j].cuenta)) });
        $('#' + id, c).style.height = Math.max(220, xs.length * 22 + 40) + 'px'; echarts.getInstanceByDom($('#' + id, c)).resize();
      };
      if (ff.length) pinta('ca-g', ff); if (sal.length) pinta('ca-s', sal);
      // subtotales de la causa y margen del ROIC por unidad de negocio (pedido del 30/11/2026): ROIC = margen NOPAT × rotación
      const st = d.subtotales, per = F.mes(desde) + (desde !== hasta ? ' a ' + F.mes(hasta) : '');
      if (st && $('#ca-sub', c)) {
        const v = (st.filas.find(x => x.n === 'Venta') || {}).usd || 0, fila = (n, x, b, nota) => `<tr${b ? ' style="font-weight:700;border-top:1px solid var(--tinta)"' : ''}><td class="izq">${n}</td><td class="n">${F.mu(x / 1e6)}</td><td class="n">${v ? F.p(x / v) : '–'}</td><td class="izq nota">${nota || ''}</td></tr>`;
        const g = k => (st.filas.find(x => x.n === k) || {}).usd || 0;
        $('#ca-sub', c).innerHTML = `<h4 style="margin-top:18px">Subtotales de la causa · ${per}</h4>
          <div class="tabla-env"><table class="t"><thead><tr><th>Concepto</th><th>M USD</th><th>% de la venta</th><th></th></tr></thead><tbody>
          ${fila('Venta', g('Venta'))}${fila('Costo', g('Costo'))}${fila('Margen bruto', st.margen_bruto, true)}${fila('Otros ingresos', g('Otros ingresos'), false, 'recuperos, comisiones, bonificaciones')}${fila('Gastos y otros', g('Gastos y otros'))}
          ${fila('Resultado de la causa', st.resultado, true, 'antes de impuestos')}${fila('NOPAT', st.nopat, true, 'resultado × (1 − ' + F.p(st.t) + ')')}</tbody></table></div>
          <p class="nota">${st.base_usd ? `<b>Margen NOPAT de la causa = ${F.mu(st.nopat / 1e6)} ÷ ${F.mu(st.base_usd / 1e6)} = ${F.p(st.margen_nopat)}</b> de la ${st.base_margen === 'venta' ? 'venta' : 'venta y los otros ingresos (la causa vive de ellos)'}.` : '<b>Sin venta propia:</b> esta causa es un costo de toda la empresa; su peso sobre la venta está en la tabla por unidad.'} ${esc(st.regla)}</p>
          ${st.tablero != null ? `<p class="nota">Conciliación: el Tablero mide esta causa en ${F.mu(st.tablero / 1e6)} antes de impuestos (serie mensual de métricas); las cuentas del mayor suman ${F.mu(st.resultado / 1e6)}. ${Math.abs(st.resultado - st.tablero) > 1000 ? `<b>Diferencia ${F.mu((st.resultado - st.tablero) / 1e6)}.</b> ${st.explica_dif ? esc(st.explica_dif) : 'Por conciliar.'} La tabla por unidad usa la medida del Tablero.` : 'Coinciden.'}</p>` : ''}`;
      }
      if ($('#ca-uni', c)) {
        try {
          const N = await cache('neg:' + hasta, () => api('/api/pentagono/negocios?mes=' + hasta)), W = N.ventana || {}, U = (W.m12 || {}).unidades || {};
          const ks = UNIS.slice(1).map(x => x[0]).filter(k => U[k]); if (!ks.length) return;
          const t1 = N.t != null ? N.t : 0.35, tot = k => ks.reduce((a, u) => a + (U[u][k] || 0), 0);
          const fu = (nom, x, b) => { const mg = x.ventas ? x.nopat / x.ventas : null, cz = (x.causas || {})[causa];
            return `<tr${b ? ' style="font-weight:700;border-top:1px solid var(--tinta)"' : ''}><td class="izq">${nom}</td><td class="n">${F.mu(x.ventas)}</td><td class="n">${F.mu(x.nopat)}</td><td class="n">${mg != null ? F.p(mg) : '–'}</td><td class="n">${x.K ? F.x(x.ventas / x.K) : '–'}</td><td class="n">${x.K ? F.p(x.nopat / x.K) : '–'}</td><td class="n">${cz != null ? F.mu(cz * (1 - t1)) : '–'}</td><td class="n">${cz != null && x.ventas ? F.p(cz * (1 - t1) / x.ventas) : '–'}</td></tr>`; };
          const T0 = { ventas: tot('ventas'), nopat: tot('nopat'), K: tot('K'), causas: { [causa]: ks.reduce((a, u) => a + ((U[u].causas || {})[causa] || 0), 0) } };
          $('#ca-uni', c).innerHTML = `<h4 style="margin-top:18px">Margen del ROIC por unidad de negocio · 12 meses a ${F.mes(W.ym || hasta)}</h4>
            <div class="tabla-env"><table class="t"><thead><tr><th>Unidad</th><th>Venta</th><th>NOPAT</th><th>Margen NOPAT</th><th>Rotación</th><th>ROIC</th><th>NOPAT de esta causa</th><th>Margen de esta causa</th></tr></thead><tbody>
            ${ks.map(k => fu(UNIS.find(x => x[0] === k)[1], U[k])).join('')}${fu('Empresa', T0, true)}</tbody></table></div>
            <p class="nota">M USD. ROIC = margen NOPAT (NOPAT ÷ venta) × rotación (venta ÷ capital). NOPAT = resultado operativo × (1 − ${F.p(t1)}), total con lo no repetible. Servicios cobra ingresos fuera de la venta de bienes: su margen y su rotación se leen sobre esos ingresos. Las causas de la empresa (como la financiación de proveedores) se reparten entre unidades con el método del Tablero; por eso el total puede diferir del pentágono por redondeo.</p>`;
        } catch (e) { $('#ca-uni', c).innerHTML = `<p class="nota">No se pudo leer la apertura por unidad: ${esc(e.message)}</p>`; }
      }
    };
  }
  /* explorador de la plataforma: centros de costo → sucursal → cuenta → operaciones → comprobante */
  function nivelExplorador(grupos, desde, hasta, gcc, entidad, por) {
    return async c => {
      const q = new URLSearchParams({ grupos: grupos.join('|'), fuente: 'real', desde, hasta }); if (gcc) q.set('gcc', gcc); if (entidad) q.set('entidad', entidad); if (por && !gcc && !entidad) q.set('por', por);
      const d = await api('/api/drill/nivel?' + q);
      const it = d.items.slice().sort((a, b) => Math.abs(b.v) - Math.abs(a.v)).slice(0, 40);
      c.innerHTML = `<h3>${esc(d.titulo)}</h3><p class="nota">${esc(grupos.join(' · '))} · ${F.mes(desde)}${desde !== hasta ? ' a ' + F.mes(hasta) : ''} · total USD ${F.usd(d.total)}${d.pct_total != null ? ' (' + F.p(d.pct_total) + ' de la venta)' : ''}</p>${graf('ex-g', '', 'USD · tocá una barra para abrir', '', 'alto')}`;
      G.barras('#ex-g', { cats: it.map(x => String(x.n).slice(0, 40)), series: [{ n: 'USD', d: it.map(x => x.v / 1e6), colores: it.map(x => x.v >= 0 ? G.C.sube : G.C.baja), tips: it.map(x => G.tTip(x.n, [['USD', F.usd(x.v)], ...(x.pct != null ? [['% de la venta', F.p(x.pct)]] : []), ...(x.partes || []).slice(0, 8).map(p => [p.n, F.usd(p.v)])])) }] },
        { horizontal: true, etiq: 230, alClic: j => {
          const x = it[j];
          if (d.por === 'grupo') D.sumar(x.n, nivelExplorador([x.clave], desde, hasta));
          else if (x.abre === 'entidad') D.sumar(x.n, nivelExplorador(grupos, desde, hasta, x.clave));
          else if (x.abre === 'clave') D.sumar(x.n, nivelExplorador(grupos, desde, hasta, gcc, x.clave));
          else if (x.abre === 'operaciones') D.sumar(x.n, nivelOperaciones(entidad, x.cuenta, x.rubro, desde, hasta, x.n));
        } });
      $('#ex-g', c).style.height = Math.max(220, it.length * 22 + 40) + 'px'; echarts.getInstanceByDom($('#ex-g', c)).resize();
    };
  }
  function nivelOperaciones(entidad, cuenta, rubro, desde, hasta, titulo) {
    return async c => {
      const q = new URLSearchParams({ entidad, desde, hasta, fuente: 'real' }); if (cuenta) q.set('cuenta', cuenta); if (rubro) q.set('rubro', rubro);
      const d = await api('/api/drill/operaciones?' + q);
      const ff = d.filas || [];
      const fact = d.tipo === 'facturas';
      c.innerHTML = `<h3>${esc(titulo)}</h3><p class="nota">${ff.length} operaciones · ${entidad}</p><div class="tabla-env"><table class="t"><thead><tr>${fact ? '<th>Fecha</th><th>Comprobante</th><th>Cliente</th><th>USD</th><th>Costo</th><th>Margen</th>' : '<th>Fecha</th><th>Asiento</th><th>Concepto</th><th>Contraparte</th><th>USD</th>'}</tr></thead><tbody>${ff.slice(0, 600).map(f => fact ?
        `<tr class="clic" data-t="factura" data-id="${f.idtr}"><td>${esc(f.fecha || '')}</td><td class="izq">${esc(f.comprobante || '')}</td><td class="izq">${esc((f.cliente || '').slice(0, 34))}</td><td>${F.usd(f.usd)}</td><td>${F.usd(f.costo)}</td><td class="${F.signo(f.margen)}">${F.usd(f.margen)}</td></tr>` :
        `<tr class="clic" data-t="asiento" data-id="${f.idasiento}"><td>${esc(f.fecha || '')}</td><td>${esc(f.nro || '')}</td><td class="izq">${esc((f.concepto || '').slice(0, 46))}</td><td class="izq">${esc((f.contraparte || '').slice(0, 30))}</td><td class="${F.signo(f.usd)}">${F.usd(f.usd)}</td></tr>`).join('')}</tbody></table></div>`;
      $$('tr.clic', c).forEach(r => r.onclick = () => D.sumar(r.dataset.t === 'factura' ? 'Factura' : 'Asiento', nivelComprobante(r.dataset.id, r.dataset.t)));
    };
  }

  /* ------------------------------------------------------------------ drill genérico por categorías (27/11/2026)
     Un nivel = una categoría: barras horizontales + tabla; cada renglón abre el nivel siguiente (sig) hasta los asientos y el comprobante.
     spec = { titulo, nota, sub, unidad ('M' millones USD · 'p' % · 'pp' puntos · 'usd'), serie, col0, periodo,
              cargar: async () => [{ n, v, color, tip, nota, sig: () => ({ titulo, nivel }) }], cols: [[título, fn(item) → html]], pie: html } */
  let nlN = 0;
  function nivelLista(spec) {
    return async c => {
      const it = ((await spec.cargar()) || []).filter(x => x && x.v != null && isFinite(x.v));
      const id = 'nl-' + (++nlN), u = spec.unidad || 'M', fu = G.fmtU(u), abre = it.some(x => x.sig);
      const cols = spec.cols || [];
      c.innerHTML = `<h3>${esc(spec.titulo)}</h3>${spec.nota ? `<p class="nota">${spec.nota}</p>` : ''}
        ${it.length ? graf(id, '', spec.sub || (abre ? 'Tocá una barra o un renglón para abrir la categoría siguiente' : ''), '', 'alto') : '<div class="aviso">Sin datos para este período.</div>'}
        ${it.length ? `<div class="tabla-env" style="max-height:420px"><table class="t"><thead><tr><th class="izq">${esc(spec.col0 || 'Categoría')}</th><th>${esc(spec.serie || 'Valor')}</th>${cols.map(k => `<th>${esc(k[0])}</th>`).join('')}</tr></thead><tbody>
          ${it.map((x, j) => `<tr class="${x.sig ? 'clic' : ''}" data-j="${j}"><td class="izq">${esc(x.n)}${x.sig ? ' ›' : ''}</td><td class="${F.signo(x.v)}">${fu(x.v)}</td>${cols.map(k => `<td>${k[1](x) == null ? '' : k[1](x)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>` : ''}${spec.pie || ''}`;
      if (!it.length) return;
      const abrir = j => { const x = it[j]; const sg = x && x.sig && x.sig(); if (sg) D.sumar(sg.titulo || x.n, sg.nivel); };
      G.barras('#' + id, { cats: it.map(x => String(x.n).slice(0, 44)), series: [{ n: spec.serie || 'Valor', d: it.map(x => x.v), colores: it.map(x => x.color || (x.v >= 0 ? G.C.sube : G.C.baja)),
        tips: it.map(x => x.tip || G.tTip(esc(x.n), [[spec.serie || 'Valor', fu(x.v)]], (x.nota || '') + (x.sig ? ' Tocá para abrir.' : ''))) }] },
        { horizontal: true, etiq: 230, unidad: u, periodo: spec.periodo || '', alClic: abrir });
      $('#' + id, c).style.height = Math.max(160, it.length * 24 + 50) + 'px'; echarts.getInstanceByDom($('#' + id, c)).resize();
      $$('tr.clic', c).forEach(r => r.onclick = () => abrir(+r.dataset.j));
    };
  }
  /* ROIC de 12 meses a un mes → repetible / no repetible → causas de cada uno → cuentas → asientos → comprobante (las mismas causas de #/roic) */
  function nivelRoic(ym) {
    const f = fila(ym);
    if (!f || !f.causas12 || !f.K_p) return nivelLista({ titulo: 'ROIC de ' + F.mesL(ym), cargar: async () => [] });
    const T = S.serie.t, K = f.K_p, desde = sumaMes(ym, -11), per = '12 meses a ' + F.mesL(ym);
    const pp = v => (v || 0) * (1 - T) / K;
    const causas = (lista, grupo) => nivelLista({ titulo: grupo + ' · ' + per, serie: 'Puntos de ROIC', unidad: 'pp', col0: 'Causa', periodo: per,
      nota: `Cada causa = su resultado de 12 meses × (1 − ${F.p(T)}) ÷ capital promedio ${F.mu(K)}. ${grupo === 'Repetible' ? 'Depende de la gestión de DESAB.' : 'La puso la macro: no se repite.'} Tocá una causa para ver sus cuentas contables.`,
      cols: [['Resultado antes de impuesto', x => F.mu(x.m)], ['% de la venta', x => F.p(x.m / f.ventas)]],
      cargar: async () => lista.map(k => ({ n: k, v: pp(f.causas12[k]), m: f.causas12[k] || 0,
        tip: G.tTip(esc(k), [['Resultado antes de impuesto', F.mu(f.causas12[k])], ['Aporte al ROIC', F.pp(pp(f.causas12[k]))]], esc((S.serie.explica || {})[k] || '') + ' Tocá para ver las cuentas.'),
        sig: () => ({ titulo: k, nivel: nivelCausa(k, desde, ym) }) })) });
    const rep = S.serie.rep.reduce((a, k) => a + pp(f.causas12[k]), 0), nor = S.serie.norep.reduce((a, k) => a + pp(f.causas12[k]), 0);
    return nivelLista({ titulo: 'ROIC ' + F.p(f.roic) + ' · ' + per, serie: 'Puntos de ROIC', unidad: 'pp', col0: 'Parte', periodo: per,
      nota: `ROIC = NOPAT de 12 meses ÷ capital promedio de 12 meses (${F.mu(K)}). Se abre en lo repetible (depende de DESAB) y lo no repetible (lo puso la macro); cada uno, en sus causas.`,
      cargar: async () => [
        { n: 'Repetible', v: rep, color: G.C.s[0], nota: esc(S.serie.rep.join(' · ')) + '.', sig: () => ({ titulo: 'Repetible', nivel: causas(S.serie.rep, 'Repetible') }) },
        { n: 'No repetible', v: nor, color: G.C.s[3], nota: esc(S.serie.norep.join(' · ')) + '.', sig: () => ({ titulo: 'No repetible', nivel: causas(S.serie.norep, 'No repetible') }) }] });
  }
  /* para graf.js: un gráfico con { drill: (i, serie, punto) => ({ titulo, nivel }) } abre el panel en esa categoría */
  G.abrirDrill = (titulo, nivel) => D.abrir(titulo, nivel);

  // ------------------------------------------------------------------ palancas del ROIC repetible (método del 19/11/2026)
  async function vPalancas(app) {
    const R = await cache('palancas:' + S.mes, () => api('/api/pentagono/palancas?mes=' + S.mes));
    const h = R.hoy, E = R.ejercicios, rb = R.ref_buenos, P = R.plan, sens = R.sensibilidad;
    const CAU = Object.keys(h.margen), PLZ = ['credito', 'stock', 'bienes_uso', 'caja'];
    const CORTO = { 'Margen insumos a reposición': 'Margen de insumos', 'Margen granos': 'Margen de granos', 'Servicios y bonificaciones': 'Servicios y bonificaciones', 'Estructura (TC real de EJ26)': 'Estructura', 'Financiación de proveedores': 'Financiación de proveedores' };
    const PN = { credito: 'Crédito al cliente', stock: 'Stock', bienes_uso: 'Bienes de uso', caja: 'Caja operativa' };
    const nom = k => CORTO[k] || PN[k] || k;
    const colC = { 'Margen insumos a reposición': G.C.s[0], 'Margen granos': '#8FA6B8', 'Servicios y bonificaciones': G.C.s[1], 'Estructura (TC real de EJ26)': G.C.ant, 'Financiación de proveedores': G.C.sube };
    const colP = { credito: G.C.s[0], stock: G.C.s[1], bienes_uso: '#8FA6B8', caja: '#D5D9DE' };
    const ejL = e => 'EJ' + String(e).slice(2);
    const hoyL = '12m ' + F.mes(R.ref), per = '12 meses a ' + F.mesL(R.ref);
    const filas = E.concat([h]), cats = E.map(e => ejL(e.ej)).concat([hoyL]);
    const rango = f => f === h ? [sumaMes(R.ref, -11), R.ref] : [`${f.ej - 1}-07`, `${f.ej}-06`];
    const lblF = f => f === h ? per : F.ej(f.ej);
    const buenos = R.buenos.map(ejL).join(' y ') || 'ninguno';
    const FU = 'Fuente: serie del pentágono (réplica del ERP) y cheques de clientes no vencidos de la réplica. Método de palancas del 19/11/2026.';
    app.innerHTML = `${encab('Rentabilidad · ' + per, 'Palancas del ROIC repetible', 'Por qué algunos ejercicios crearon valor sin la macro, qué palancas lo explicaron y cuánto vale repetirlas. ROIC repetible = margen repetible × rotación del capital. El capital incluye los cheques de clientes no vencidos: hasta EJ21 eran el crédito al productor y no figuraban en deudores.')}
      ${provisorio()}
      <div class="kpis k6">
        ${kpi('ROIC repetible', F.p(h.roic_rep), 'WACC ' + F.p(h.wacc) + ' · spread ' + F.pp(h.spread), h.spread >= 0 ? 'ok' : 'no', '', 'NOPAT repetible ÷ capital económico (12 meses)')}
        ${kpi('Margen repetible', F.p2(h.margen_rep), rb ? 'ejercicios buenos ' + F.p2(rb.margen_rep) : '', rb && h.margen_rep >= rb.margen_rep ? 'ok' : 'av', '', '(1 − t) × Σ causas repetibles ÷ ventas')}
        ${kpi('Días de capital', F.d(h.dias_K), rb ? 'ejercicios buenos ' + F.d(rb.dias_K) : '', rb && h.dias_K <= rb.dias_K ? 'ok' : 'no', '', 'capital económico ÷ ventas × 365')}
        ${kpi('Crédito al cliente', F.d(h.dias.credito), rb ? 'ejercicios buenos ' + F.d(rb.dias.credito) : '', rb && h.dias.credito <= rb.dias.credito ? 'ok' : 'no', '', '(deudores + cheques no vencidos) ÷ ventas × 365')}
        ${kpi('Días que igualan el WACC', F.d(sens.dias_equilibrio), F.n(h.dias_K - sens.dias_equilibrio) + ' días menos que hoy', '', '', 'margen repetible × 365 ÷ WACC')}
        ${kpi('EVA repetible', F.mu(h.eva_rep), 'meta EJ28 ' + F.mu(P.EJ28.eva_rep), h.eva_rep >= 0 ? 'ok' : 'no', '', 'NOPAT repetible − WACC × capital económico')}
      </div>
      <p class="lead" style="margin-top:14px">Sólo <b>${buenos}</b> tuvieron ROIC repetible sobre el WACC.${rb ? ` Hoy el margen repetible (${F.p2(h.margen_rep)}) ${h.margen_rep >= rb.margen_rep * 0.97 ? 'ya es' : 'está debajo de'} el de esos ejercicios (${F.p2(rb.margen_rep)}); en capital hay ${F.d(h.dias_K)} de ventas inmovilizadas contra ${F.d(rb.dias_K)}, y el crédito al cliente es de ${F.d(h.dias.credito)} contra ${F.d(rb.dias.credito)}.` : ''} Un punto de margen vale lo que ${F.n(sens.dias_equivalentes_a_un_punto)} días de capital.</p>
      <div class="rejilla r2" style="margin-top:14px">
        ${graf('pl-roic', 'ROIC repetible contra WACC', 'Capital económico (con cheques) y contable; cierre de cada ejercicio y 12 meses al mes elegido', FU, 'alto', ley([['ROIC repetible, capital económico', G.C.real, 'lin'], ['ROIC repetible, capital contable', G.C.ant, 'lin dash'], ['WACC', G.C.roja, 'lin dash']]))}
        ${graf('pl-brecha', 'De hoy a los ejercicios buenos', 'Aporte de cada palanca al ROIC repetible, contra el promedio de ' + buenos + '; atribución exacta', FU, 'alto')}
      </div>
      <div class="regla-roja"></div><div class="sobre">Margen × rotación</div><h2 class="tit2" style="margin-top:0">De qué está hecho el ROIC repetible</h2>
      <div class="rejilla r2">
        ${graf('pl-margen', 'Margen repetible por causa', '% de las ventas, antes de impuesto; tocá una barra para abrir la causa hasta el comprobante', FU, 'alto')}
        ${graf('pl-dias', 'Días de capital', 'Días de ventas inmovilizados en cada componente del capital económico', FU, 'alto')}
      </div>
      <div class="regla-roja"></div><div class="sobre">Metas</div><h2 class="tit2" style="margin-top:0">Repetir lo que ya se hizo: EJ27 y EJ28</h2>
      <p class="lead">El margen total va al cuartil favorable de la historia EJ14–EJ26, sin contar con granos por encima de su mediana. Crédito y stock van al plazo que DESAB logró en uno de cada cuatro ejercicios. EJ27 cierra la mitad del camino y EJ28 todo, con las ventas de ${per} (${F.mu(h.ventas)}). ΔEVA = ΔNOPAT − WACC (${F.p(h.wacc)}) × Δcapital.</p>
      <div class="tabla-env" id="pl-metas"></div>
      <div class="rejilla r2" style="margin-top:14px">
        ${graf('pl-eva', 'EVA repetible: hoy → meta EJ28', 'M USD por año; cada palanca llevada a su meta', FU, 'alto')}
        <div class="tabla-env" id="pl-plan"></div>
      </div>
      <p class="nota" style="margin-top:10px"><a href="/api/pentagono/palancas/documento?mes=${S.mes}" target="_blank" rel="noopener">Abrir el documento del método (para imprimir o pasar a PDF) →</a></p>`;

    // ROIC repetible contra WACC
    G.lineas('#pl-roic', { x: cats, series: [{ n: 'ROIC repetible', d: filas.map(f => f.roic_rep), color: G.C.real }, { n: 'Contable', d: filas.map(f => f.roic_rep_contable), color: G.C.ant, punteada: true, ancho: 1.6, sinEtiqueta: true },
      { n: 'WACC', d: filas.map(f => f.wacc), color: G.C.roja, punteada: true, ancho: 1.6, sinEtiqueta: true }] },
      { unidad: 'p', medida: 'ROIC repetible y WACC', periodo: cats[0] + ' a ' + hoyL,
        tip: i => { const f = filas[i]; return G.tTip(lblF(f), [['ROIC repetible (capital económico)', F.p(f.roic_rep)], ['= margen repetible', F.p2(f.margen_rep)], ['× rotación', F.x(f.rotacion)], ['ROIC repetible (capital contable)', F.p(f.roic_rep_contable)], ['WACC', F.p(f.wacc)], ['Spread', F.pp(f.spread)], ['Capital económico', F.mu(f.Ke)], ['  de eso, cheques', F.mu(f.cheques)], ['EVA repetible', F.mu(f.eva_rep)]]); } });

    // puente hoy → ejercicios buenos
    const gap = R.brecha;
    const pasosB = CAU.concat(PLZ).filter(k => Math.abs(gap[k]) > 0.0005), nMg = pasosB.filter(k => CAU.includes(k)).length;
    const sM = CAU.reduce((a, k) => a + gap[k], 0), sK = PLZ.reduce((a, k) => a + gap[k], 0);
    const llavesBrecha = [nMg && { desde: 1, hasta: nMg, texto: 'Margen ' + F.pp(sM), sub: Math.abs(sM) < 0.005 ? 'se compensa' : sM > 0 ? 'falta margen' : 'sobra margen' },
      pasosB.length > nMg && { desde: nMg + 1, hasta: pasosB.length, texto: 'Capital ' + F.pp(sK), sub: sK > 0 ? 'acá está la brecha' : 'el capital no es el problema' }].filter(Boolean);
    if (rb) G.cascada('#pl-brecha', [{ n: 'Hoy', v: h.roic_rep, total: true, color: G.C.real, tip: G.tTip('ROIC repetible · ' + per, [['ROIC', F.p(h.roic_rep)]]) }]
      .concat(pasosB.map(k => {
        const esM = CAU.includes(k), hv = esM ? h.margen[k] : h.dias[k], bv = esM ? rb.margen[k] : rb.dias[k];
        return { n: nom(k), v: gap[k], tip: G.tTip(nom(k), [['Hoy', esM ? F.p2(hv) : F.d(hv)], ['Ejercicios buenos', esM ? F.p2(bv) : F.d(bv)], ['Aporte al ROIC', F.pp(gap[k])]],
          esM ? '(1 − t) × Δ(causa ÷ ventas) × rotación media' : 'margen medio × (−365 × Δdías ÷ (días₀ × días₁))') };
      }))
      .concat([{ n: 'Ejercicios buenos', v: rb.roic_rep, total: true, color: G.C.sube, tip: G.tTip('ROIC repetible · promedio de ' + buenos, [['ROIC', F.p(rb.roic_rep)], ['Margen', F.p2(rb.margen_rep)], ['Rotación', F.x(rb.rotacion)]]) }]),
      { unidad: 'p', medida: 'ROIC repetible: hoy → ' + buenos, periodo: per, rot: 30, llave: llavesBrecha });

    // margen por causa y días de capital
    G.barras('#pl-margen', { cats, series: CAU.map(k => ({ n: nom(k), d: filas.map(f => f.margen[k]), apilado: true, color: colC[k],
      tips: filas.map(f => G.tTip(nom(k) + ' · ' + lblF(f), [['Resultado (antes de impuesto)', F.mu(f.causas[k])], ['÷ ventas', F.mu(f.ventas)], ['= % de las ventas', F.p2(f.margen[k])], ['Margen repetible total (después de imp.)', F.p2(f.margen_rep)]], 'Tocá para abrir la causa hasta el comprobante.')) })) },
      { unidad: 'p', ancho: 26, medida: 'Margen repetible por causa', periodo: cats[0] + ' a ' + hoyL, lineas: [{ n: 'Margen repetible antes de impuesto', d: filas.map(f => CAU.reduce((a, k) => a + f.margen[k], 0)), color: G.C.roja, punteada: true }],
        alClic: (j, si) => { if (si < CAU.length) { const [d, hh] = rango(filas[j]); D.abrir(CAU[si] + ' · ' + lblF(filas[j]), nivelCausa(CAU[si], d, hh)); } } });
    G.barras('#pl-dias', { cats, series: PLZ.map(p => ({ n: PN[p], d: filas.map(f => f.dias[p]), apilado: true, color: colP[p],
      tips: filas.map(f => G.tTip(PN[p] + ' · ' + lblF(f), [['Días de ventas', F.d(f.dias[p])], ['Días de capital (total)', F.d(f.dias_K)], ['Rotación = 365 ÷ días', F.x(f.rotacion)], p === 'credito' ? ['  de eso, cheques no vencidos', F.mu(f.cheques)] : ['Ventas', F.mu(f.ventas)], ['Stock en días de CMV', F.d(f.stock_cmv)]])) })) },
      { unidad: 'd', ancho: 26, medida: 'Días de capital por componente', periodo: cats[0] + ' a ' + hoyL });

    // metas
    const V = R.valor.filter(v => v.tipo === 'margen' || v.mueve);
    const fv = v => v.tipo === 'margen' ? F.p2 : F.d;
    const meta27 = v => v.tipo === 'margen' ? P.EJ27.margen[v.palanca] : P.EJ27.dias[v.palanca];
    $('#pl-metas').innerHTML = `<table class="t"><thead><tr><th>Palanca</th><th>Área que la mueve</th><th>Hoy</th><th>Meta EJ27</th><th>Meta EJ28</th><th>ΔNOPAT</th><th>ΔCapital</th><th>ΔEVA</th><th>Responsable</th></tr></thead><tbody>
      ${V.map(v => `<tr><td class="izq">${esc(v.nombre)}</td><td class="izq">${esc(v.area)}</td><td>${fv(v)(v.hoy)}</td><td>${fv(v)(meta27(v))}</td><td><b>${fv(v)(v.meta)}</b></td><td class="${F.signo(v.d_nopat)}">${F.m(v.d_nopat)}</td><td>${F.m(v.d_Ke)}</td><td class="${F.signo(v.d_eva)}">${F.m(v.d_eva)}</td><td class="izq">Cliente</td></tr>`).join('')}
      <tr class="tot"><td class="izq" colspan="5">Total (M USD por año; capital en M USD)</td><td>${F.m(V.reduce((a, v) => a + v.d_nopat, 0))}</td><td>${F.m(V.reduce((a, v) => a + v.d_Ke, 0))}</td><td class="${F.signo(P.EJ28.eva_rep - h.eva_rep)}">${F.m(P.EJ28.eva_rep - h.eva_rep)}</td><td></td></tr></tbody></table>`;
    const pasosE = V.filter(v => Math.abs(v.d_eva) > 0.005), nE = pasosE.filter(v => v.tipo === 'margen').length;
    const eM = pasosE.filter(v => v.tipo === 'margen').reduce((a, v) => a + v.d_eva, 0), eK = pasosE.filter(v => v.tipo === 'plazo').reduce((a, v) => a + v.d_eva, 0), kLib = -pasosE.reduce((a, v) => a + v.d_Ke, 0);
    const llavesEva = [nE && { desde: 1, hasta: nE, texto: 'Margen ' + F.mu(eM), sub: 'sostenerlo sin granos' }, pasosE.length > nE && { desde: nE + 1, hasta: pasosE.length, texto: 'Capital ' + F.mu(eK), sub: 'libera ' + F.mu(kLib) }].filter(Boolean);
    G.cascada('#pl-eva', [{ n: 'Hoy', v: h.eva_rep, total: true, color: h.eva_rep >= 0 ? G.C.sube : G.C.baja, tip: G.tTip('EVA repetible · ' + per, [['NOPAT repetible', F.mu(h.nopat_rep)], ['− WACC × capital', F.mu(h.wacc * h.Ke)], ['= EVA', F.mu(h.eva_rep)]]) }]
      .concat(pasosE.map(v => ({ n: (n => n.charAt(0).toUpperCase() + n.slice(1))(v.nombre.replace('Días de ', '')), v: v.d_eva, tip: G.tTip(v.nombre, [['Hoy', fv(v)(v.hoy)], ['Meta EJ28', fv(v)(v.meta)], ['ΔNOPAT', F.mu(v.d_nopat)], ['ΔCapital', F.mu(v.d_Ke)], ['ΔEVA = ΔNOPAT − WACC × ΔCapital', F.mu(v.d_eva)]], esc(v.area)) })))
      .concat([{ n: 'Meta EJ28', v: P.EJ28.eva_rep, total: true, color: P.EJ28.eva_rep >= 0 ? G.C.sube : G.C.baja, tip: G.tTip('EVA repetible · meta EJ28', [['NOPAT repetible', F.mu(P.EJ28.nopat_rep)], ['− WACC × capital', F.mu(P.EJ28.wacc * P.EJ28.Ke)], ['= EVA', F.mu(P.EJ28.eva_rep)]]) }]),
      { unidad: 'M', medida: 'EVA repetible: hoy → meta EJ28', periodo: per + ' → EJ28', rot: 30, llave: llavesEva });
    const ind = [['Margen repetible (después de impuesto)', 'margen_rep', F.p2], ['Días de capital', 'dias_K', F.d], ['Rotación (veces por año)', 'rotacion', F.x], ['Capital económico', 'Ke', F.mu],
      ['NOPAT repetible (por año)', 'nopat_rep', F.mu], ['ROIC repetible', 'roic_rep', F.p], ['WACC (el de ' + F.mes(R.ref) + ')', 'wacc', F.p], ['Spread', 'spread', F.pp], ['EVA repetible (por año)', 'eva_rep', F.mu]];
    $('#pl-plan').innerHTML = `<table class="t"><thead><tr><th>Indicador</th><th title="${per}">Hoy</th><th>${R.buenos.map(ejL).join('–')}</th><th>EJ27</th><th>EJ28</th></tr></thead><tbody>
      ${ind.map(([n, k, fm]) => `<tr><td class="izq">${n}</td><td>${fm(h[k])}</td><td>${rb && rb[k] != null ? fm(rb[k]) : '–'}</td><td>${fm(P.EJ27[k])}</td><td><b>${fm(P.EJ28[k])}</b></td></tr>`).join('')}</tbody></table>`;
  }

  // ------------------------------------------------------------------ navegación
  const RUTAS = [
    ['', 'Portada', vMapa],
    ['plan', 'Plan de valor', app => window.PV.vPlan(app)], ['plan-unidades', 'Unidades de negocio', app => window.PV.vUnidades(app)],
    ['plan-presupuesto', 'Presupuesto óptimo EJ27', app => window.PV.vPresupuesto(app)], ['plan-caja', 'Caja multiescala', app => window.PV.vCaja(app)],
    ['plan-valor', 'Valor y solvencia', app => window.PV.vValor(app)], ['plan-eva', 'EVA positivo', app => window.PV.vEva(app)],
    ['trilema', 'Trilema & Simulador', app => window.T.vTrilema(app)],
    ['flujos', 'Flujos (FCFF · FCFE · FCFD)', app => window.T.vFlujos(app)],
    ['merton', 'Merton & Solvencia', app => window.T.vMerton(app)],
    ['spread', 'Spread y EVA', app => window.SP.vSpread(app, { S, fila, api, cache, enHor, horTxt, desdeHor, ej, sumaMes, D, nivelLista, nivelRoic, nivelCausa, nivelAsientos, nivelComprobante })], ['pentagono', 'Pentágono', vPentagono], ['roic', 'ROIC repetible', vRoic], ['negocios', 'ROIC por negocio', vNegocios], ['palancas', 'Palancas del ROIC', vPalancas],
    ['resultados', 'Resultados', vResultados], ['presupuesto', 'Presupuesto', vPresupuesto],
    ['caja', 'Caja diaria', vCaja],
    ['cierre', 'Cierre del mes', vCierre], ['eecc', 'Estados RT 54', vEecc],
    ['tradicional', 'Tablero tradicional', vTradicional], ['bienes', 'Bienes de uso', vBienes],
    ['organizacion', 'Gobierno y Organización', vOrganizacion],
    ['manual', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual')],
    ['manual-macro', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-macro')],
    ['manual-balance', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-balance')],
    ['manual-remedicion', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-remedicion')],
    ['manual-cobertura', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-cobertura')],
    ['manual-granos', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-granos')],
    ['manual-capital', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-capital')],
    ['manual-roic', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-roic')],
    ['manual-dinamica', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-dinamica')],
    ['manual-historia', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-historia')],
    ['manual-riesgo', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-riesgo')],
    ['manual-otras', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-otras')],
    ['manual-tablero', 'Manual de la Dirección', app => window.MD.vista(app, { S, api, cache, D, nivelAsientos, nivelComprobante }, 'manual-tablero')]
  ];
  /* Navegación única (24/11): el relato de una consultoría — qué pasó, por qué, qué prevemos, qué prescribimos —
     más control y cierre, gobierno y el manual. Las rutas «m/<id>» son pantallas de la plataforma dentro del Tablero
     (marco con ?embed=1, estilo editorial). Sin duplicados: cada artefacto aparece una sola vez. */
  const M = id => 'm/' + id;
  const GRUPOS = [
    { id: '', tit: 'Síntesis', n: '', baj: 'La respuesta primero: los siete indicadores que sigue la Dirección, la tesis del mes y los cinco vértices del valor.', secs: [
      { t: 'Los siete indicadores', items: [['sintesis', 'Rentabilidad, liquidez, solvencia y riesgo']] },
      { t: 'La tesis', items: [['', 'Portada: la tesis del mes'], ['pentagono', 'Pentágono · 5 vértices']] }] },
    /* Reorganización del 02/12/2026 (aprobada por JPR): cada pantalla en un solo lugar; los capítulos del manual sólo en «Manual».
       Las pantallas de módulos aparecen también acá para fijar su orden; su MENU_EXTRA apunta a la misma sección. */
    /* Agrupación del 03/12/2026 (aprobada por JPR): «Qué pasó» en cinco preguntas. hub: el menú muestra una entrada por pregunta y
       las pantallas de cada pregunta son «miradas» que se eligen con el selector de arriba de la pantalla (t = nombre corto, q = pregunta). */
    { id: 'g-paso', tit: 'Qué pasó', n: '1', hub: true, baj: 'La historia medida en cinco preguntas: valor, margen, capital y caja, equilibrio y valuación. Cada pregunta abre sus miradas con el selector de arriba.', secs: [
      { t: 'Rentabilidad y valor', q: '¿Creamos valor?', items: [['roic', 'ROIC, WACC y EVA: cascada y serie'], ['spread', 'Spread y EVA: margen × rotación']] },
      { t: 'Margen y resultado', q: '¿Cuánto ganamos y con qué margen?', items: [['resultados', 'Resultados'], ['tradicional', 'Tablero tradicional'], [M('valor-historia'), 'Margen: precio, costo y volumen'], [M('costo-kardex'), 'Costo de ventas por kardex']] },
      { t: 'Capital y flujos', q: '¿Cuánto capital usamos y cuánta caja generó?', items: [['capital-empleado', 'Capital empleado: usos y fuentes'], ['flujos', 'FCFF · FCFE · FCFD'], ['bienes', 'Bienes de uso'], [M('estados'), 'Estados de gestión']] },
      { t: 'Equilibrio y obligaciones', q: '¿Cubrimos las obligaciones?', items: [['equilibrio-obligaciones', 'Equilibrio contra obligaciones: la serie'], [M('punto-equilibrio'), 'Punto de equilibrio de un mes, por familia']] },
      { t: 'Valuación', q: '¿Cuánto vale DESAB?', items: [['plan-valor', 'APV y valor (oficial)'], [M('valuacion-cfroi'), 'Valor por CFROI (Madden)']] }] },
    { id: 'g-porque', tit: 'Por qué pasó', n: '2', baj: 'Las causas, abiertas hasta la mínima unidad: valor, negocio, territorio, centro de costo, cliente, proveedor y mercado.', secs: [
      { t: 'Valor', items: [['formacion-valor', 'Cómo se forma el valor: ROE contra Ke'], ['crecimiento-valor', 'Crecimiento y valor'], ['porque-roic', 'Por qué cambia el ROIC'], ['plan-eva', 'Causas del ROIC y EVA'], ['costo-capital', 'Costo de capital: qué tasa y por qué rinde poco']] },
      { t: 'Negocios y entidades', items: [['negocios', 'ROIC por negocio'], ['plan-unidades', 'Unidades de negocio'], [M('costo-entidades'), 'Margen por entidad'], [M('analisis'), 'Análisis por entidad'], [M('informe-personal'), 'Estructura y personal']] },
      { t: 'Territorio', items: [['territorio', 'Valor por región y localidad'], ['mapa', 'Mapa por zonas'], ['mapa-plazas', 'Mapa de plazas y clientes'], [M('campanas-plazas'), 'Plazas, clima y suelo'], [M('zonas-comerciales'), 'Zonas y vendedores']] },
      { t: 'Centros de costo', items: [[M('centros'), 'Centros de costo'], [M('centros-negocios'), 'Negocios especiales'], [M('centros-flota'), 'Flota y bienes'], [M('centros-fletes'), 'Fletes propios'], [M('centros-granos'), 'Costos de granos'], [M('centros-plan'), 'Plan de cuentas por centro'], [M('centros-contable'), 'Centros contables']] },
      { t: 'Clientes y comercial', items: [[M('clientes'), 'Clientes'], [M('clientes-flujo'), 'Nuevos y perdidos'], [M('campanas-clientes'), 'Por qué se van'], [M('vendedores'), 'Vendedores'], [M('vendedor-ficha'), 'Ficha del vendedor'], [M('campanas'), 'Ventas por campaña'], [M('campanas-productos'), 'Precio, cantidad, productos'], [M('valor-precio'), 'Precio y elasticidades'], [M('valor-cobranza'), 'Cobranza contra condición'], [M('campanas-deudores'), 'Central de Deudores']] },
      { t: 'Proveedores y stock', items: [[M('valor-proveedores'), 'Concentración y margen'], [M('valor-bonificaciones'), 'Bonificaciones'], [M('costo-nc'), 'NC y planes de proveedores'], [M('costo-stock'), 'Stock valuado y rotación'], ['pagos-proveedores', '¿Se pagó bien o se pagó mal?']] },
      { t: 'Granos', items: [[M('granos'), 'Mercado de granos'], [M('granos/posiciones'), 'Posiciones'], [M('granos/coberturas'), 'Coberturas'], [M('granos/canje'), 'Canje y cosecha'], [M('informe-granos'), 'Informe de granos']] },
      { t: 'Mercado y macro', items: [[M('mercado-tablero'), 'Tablero de la campaña'], [M('mercado-indicadores'), 'Indicadores'], [M('mercado-granos'), 'Insumo-producto'], [M('mercado-competencia'), 'Competencia'], [M('campanas-contexto'), 'Cosecha y mercados']] }] },
    { id: 'g-prevemos', tit: 'Qué prevemos', n: '3', baj: 'El presupuesto, la proyección integrada y la caja día por día, con su riesgo y la deuda que soporta.', secs: [
      { t: 'Presupuesto', items: [['plan-presupuesto', 'Presupuesto EJ27 contra real'], ['vivo-presupuesto', 'Presupuesto vivo: editar y versiones'], ['presupuesto', 'Presupuesto del Tablero'], [M('ppto-org'), 'Por organigrama'], [M('presupuesto/pyg'), 'Resultados por partida'], [M('presupuesto/estados'), 'Estados presupuestados'], [M('presupuesto/entidades'), 'Por entidad'], [M('presupuesto/supuestos'), 'Supuestos'], [M('presupuesto/riesgo'), 'Riesgo del presupuesto'], [M('presupuesto/versiones'), 'Versiones']] },
      { t: 'Motor de proyección', items: [] },
      { t: 'Caja', items: [['caja', 'Caja diaria'], ['plan-caja', 'Caja multiescala'], ['vivo-caja', 'Cash flow vivo: escenarios y sensibilidad'], ['vivo-flujo', 'Flujo de bancos día por día'], ['caja-unidades', 'Caja por unidad: ¿financiar 9,1 M?'], ['cobertura-vencimientos', '¿Alcanzan los fondos? Vencimiento a vencimiento'], ['posicion-oficial', 'Posición financiera oficial'], [M('teso-proyeccion'), 'Proyección de tesorería · NO VALIDADA'], [M('teso-planificador'), 'Planificador de caja · NO VALIDADO']] },
      { t: 'Riesgo, solvencia y deuda', items: [['trilema', 'Trilema y simulador'], ['merton', 'Merton y solvencia'], ['limites-deuda', '¿Cuánto le prestan los bancos?'], [M('equilibrio'), 'Equilibrio financiero']] }] },
    { id: 'g-prescribimos', tit: 'Qué prescribimos', n: '4', baj: 'El plan de valor: palancas con responsable, financiamiento, caja liberada y decisiones para el Directorio.', secs: [
      { t: 'Plan de valor', items: [['plan', 'Portada del plan'], ['agregar-valor', 'Cómo DESAB agrega valor'], ['palancas', 'Palancas del ROIC'], [M('presupuesto/reglas'), 'Reglas de decisión']] },
      { t: 'Financiamiento y posición', items: [['financiamiento-cero', 'Financiar la necesidad a 0 %'], ['modelo-posicion', 'Modelo de posición financiera'], ['posicion-optima', 'Posición financiera óptima']] },
      { t: 'Ejecución', items: [[M('consejo'), 'Consejo CFO'], [M('imp-optimizador'), 'Optimizador impositivo'], [M('plan-semana'), 'Plan de la semana'], [M('plan-manuales'), 'Manuales y Gantt'], [M('consultoria'), 'Entregables']] }] },
    { id: 'g-control', tit: 'Control y cierre', n: '5', baj: 'Plan contra real, cierre contable RT 54, impuestos, tesorería y bancos.', secs: [
      { t: 'Plan contra real', items: [['seguimiento', 'Plan óptimo contra real, día por día'], [M('metas'), 'Metas: plan contra real'], [M('control'), 'Control del presupuesto'], [M('teso-metas'), 'Caja: plan contra real'], [M('teso-real'), 'Proyectado contra real']] },
      { t: 'Cierre contable', items: [['cierre', 'Estado del cierre'], ['eecc', 'Estados RT 54'], ['proceso', 'Proceso de cierre'], ['proceso-pos', 'Posiciones a pagar'], ['proceso-dif', 'Diferencias y qué hacer'], ['proceso-ctl', 'Controles cruzados'], ['proceso-con', 'Consistencia contable'], ['proceso-asi', 'Asientos propuestos'], ['proceso-dev', 'Devengamientos'], ['proceso-bas', 'Bases y drill-down'], ['proceso-eecc', 'Serie RT 54 mensual y trimestral'], [M('cierre-puente'), 'Puente gestión–contabilidad'], [M('cierre-cotejo'), 'Cotejo con libros'], [M('costo-cierre'), 'Cierre del costo'], [M('costo-historia'), 'Kardex contra contable'], [M('costo-control'), 'Control cruzado del costo']] },
      { t: 'Impuestos', items: [['proceso-iibb', 'Ingresos Brutos y tasas'], ['proceso-age', 'Agentes de retención'], ['proceso-iva', 'IVA'], ['proceso-gan', 'Ganancias'], ['proceso-sel', 'Sellos'], ['proceso-prov', 'Impuestos provinciales'], ['proceso-ded', 'Deducciones ARCA'], ['proceso-arc', 'Presentaciones'], [M('imp-agenda'), 'Vencimientos']] },
      { t: 'Reporting', items: [[M('reporting'), 'Informe del cierre'], [M('reporting/contabilidad'), 'Contabilidad'], [M('reporting/caja'), 'Caja y bancos'], [M('reporting/sucursales'), 'Sucursales y negocios'], [M('reporting/gestion'), 'Indicadores de gestión'], [M('reporting/operaciones'), 'Operaciones']] },
      { t: 'Tesorería y bancos', items: [[M('teso-posicion'), 'Posición del día'], [M('teso-cfo'), 'Posición de caja (CFO)'], [M('teso-directo'), 'Cash flow directo'], [M('teso-sucursales'), 'Caja por sucursal'], [M('teso-planificacion'), 'Planificación de pagos'], [M('teso-conciliacion'), 'Conciliación de la proyección'], [M('bancos-posicion'), 'Posición bancaria'], [M('bancos-movimientos'), 'Movimientos'], [M('bancos-conciliacion'), 'Conciliación bancaria'], [M('bancos-config'), 'Conexión bancaria']] },
      { t: 'Calidad de las cifras', items: [['verificador', 'Verificador de cifras y lecciones']] }] },
    { id: 'g-gobierno', tit: 'Gobierno', n: '6', baj: 'Organización, responsables, accesos y reconversión.', secs: [
      { t: 'Organización', items: [['organizacion', 'Gobierno y organización'], [M('org-mapa'), 'Organigrama'], [M('org-esquema'), 'Organigrama en esquema'], [M('org-manual'), 'Manual de organización'], [M('org-autorizaciones'), 'Autorizaciones'], [M('org-presupuesto'), 'Presupuesto por responsable'], [M('org-remuneraciones'), 'Costo laboral'], [M('org-fal'), 'FAL y estructura'], [M('org-mipuesto'), 'Mi puesto']] },
      { t: 'Reconversión y herramientas', items: [[M('excelencia'), 'Excelencia y reconversión'], [M('plan-relevamiento'), 'Relevamiento de procesos'], [M('cotizador'), 'Cotizador'], [M('usuarios'), 'Usuarios y accesos']] }] },
    { id: 'g-manual', tit: 'Manual', n: '', baj: 'Cómo se navega la app y el manual de la Dirección: cómo la macro entra en el balance, el resultado y el valor.', secs: [
      { t: 'Cómo se navega', items: [['flujograma', 'Flujograma de la app'], ['glosario-escalas', 'Glosario de escalas (V-, Merton, BRE)']] },
      { t: 'Manual de la Dirección', items: [['manual', 'Portada'], ['manual-macro', '1 · Variables macro'], ['manual-balance', '2 · Balance y monedas'], ['manual-remedicion', '3 · Remedición en pesos'], ['manual-cobertura', '4 · Cobertura'], ['manual-granos', '5 · Granos y canje'], ['manual-capital', '6 · Capital, IVA y bienes de uso'], ['manual-roic', '7 · ROIC, WACC, Ke y RONIC'], ['manual-dinamica', '8 · Dinámica del EVA'], ['manual-historia', '9 · Historia'], ['manual-riesgo', '10 · Riesgo'], ['manual-otras', '11 · Otras variables'], ['manual-tablero', '12 · Tablero de fórmulas']] }] }
  ];
  // mapa de la región (MapLibre; plazas, mercado, clientes, proveedores, zonas)
  if (window.MAPA && !RUTAS.some(x => x[0] === 'mapa-plazas')) RUTAS.push(['mapa-plazas', 'Mapa de plazas y clientes', app => window.MAPA.vista(app, { S, api, cache, D })]);
  // proceso de cierre contable e impositivo (app de cierre 8795 por el proxy /cierre-app, un solo ingreso)
  if (window.CA) window.CA.RUTAS.forEach(([id, t, pest]) => { if (!RUTAS.some(x => x[0] === id)) RUTAS.push([id, t, app => window.CA.vista(app, { S }, pest)]); });
  /* rutas que traen otros módulos (mapa, proceso de cierre): cada script se registra en window.RUTAS_EXTRA = [[id, título, fn(app, ctx)]] */
  (window.RUTAS_EXTRA || []).forEach(([id, t, fn]) => { if (!RUTAS.some(x => x[0] === id)) RUTAS.push([id, t, app => fn(app, { S, api, cache, D, F, encab, kpi, graf, esc, nivelAsientos, nivelComprobante, nivelCausa, nivelLista, nivelRoic, desdeHor, horTxt, enHor, ej, sumaMes, fila })]); });
  /* contexto del Tablero para los módulos que actúan en todas las pantallas (p. ej. «Preguntale al mellizo») */
  window.TABLERO = { ctx: { S, api, cache, D, F, encab, kpi, graf, esc, desdeHor, horTxt, enHor, ej, sumaMes, fila, nivelAsientos, nivelComprobante, nivelCausa, nivelLista, nivelRoic } };
  if (window.MELLIZO) window.MELLIZO.boton(window.TABLERO.ctx);
  (window.MENU_EXTRA || []).forEach(([gid, sec, items]) => { const g = GRUPOS.find(x => x.id === gid); if (!g) return; let s = g.secs.find(x => x.t === sec); if (!s) { s = { t: sec, items: [] }; g.secs.push(s); } items.forEach(it => { if (!s.items.some(y => y[0] === it[0])) s.items.push(it); }); });
  // índice ruta → grupo, sección y título (la primera aparición manda: así el menú marca dónde vive cada pantalla)
  const DONDE = {};
  GRUPOS.forEach(g => g.secs.forEach(s => s.items.forEach(([r, t]) => { if (!(r in DONDE)) DONDE[r] = { g, s, t }; })));
  // links viejos que hoy son una mirada dentro de otra pantalla: el menú los marca en su pregunta (03/12/2026)
  const ALIAS = { 'liquidez-roic': 'roic' };
  Object.entries(ALIAS).forEach(([v, n]) => { if (DONDE[n]) DONDE[v] = Object.assign({}, DONDE[n], { t: tituloAlias(v) }); });
  function tituloAlias(v) { return { 'liquidez-roic': '¿Más líquido y menos rentable?' }[v] || v; }
  // pantallas cuyo módulo todavía no está cargado (p. ej. el mapa): se esconden del menú en vez de dar error
  GRUPOS.forEach(g => g.secs.forEach(s => { s.items = s.items.filter(([r]) => r.startsWith('m/') || RUTAS.some(x => x[0] === r)); }));
  GRUPOS.forEach(g => { g.secs = g.secs.filter(s => s.items.length); });
  window.TABLERO.grupos = GRUPOS; window.TABLERO.rutas = RUTAS;   // el flujograma de la app se dibuja desde este registro
  const tituloDe =r => (DONDE[r] && DONDE[r].t) || (RUTAS.find(x => x[0] === r) || [])[1] || r;
  const primera = g => g.secs[0].items[0][0];
  $('#nav').innerHTML = GRUPOS.map(g => `<a href="#/${primera(g)}" data-g="${g.id}" aria-haspopup="true">${g.n ? `<span class="nv-n">${g.n}</span>` : ''}${g.tit}</a>`).join('') +
    `<span class="nv-sp"></span><button type="button" class="nv-buscar" id="nv-buscar" title="Buscar en todo el Tablero (tecla / o Ctrl+K)"><span class="nv-lupa">⌕</span><span class="nv-ph">Buscar en el Tablero…</span><kbd>/</kbd></button>`;
  // menú desplegable por secciones (mega-menú): al pasar el mouse o al tocar un grupo
  const mega = document.createElement('div'); mega.id = 'mega'; mega.className = 'mega'; mega.setAttribute('role', 'menu');
  $('#nav').after(mega);
  let megaG = null, megaT = null;
  const abrirMega = gid => {
    const g = GRUPOS.find(x => x.id === gid); if (!g) return; megaG = gid; clearTimeout(megaT);
    const r = location.hash.replace(/^#\/?/, '').split('?')[0];
    mega.innerHTML = `<div class="mega-in"><div class="mega-cab"><div class="mega-t">${g.n ? g.n + ' · ' : ''}${g.tit}</div><p>${g.baj}</p></div>
      <div class="mega-cols">${g.hub ? g.secs.map(s => `<div class="mega-sec mega-hub"><div class="mega-st">${s.t}</div><a href="#/${s.items[0][0]}" class="mega-q ${s.items.some(([sr]) => sr === r) ? 'act' : ''}">${s.q || s.t}</a>${s.items.length > 1 ? `<span class="mega-mir">${s.items.length} miradas: ${s.items.map(([, st]) => esc(st)).join(' · ')}</span>` : ''}</div>`).join('')
        : g.secs.map(s => `<div class="mega-sec"><div class="mega-st">${s.t}</div>${s.items.map(([sr, st]) => `<a href="#/${sr}" class="${sr === r ? 'act' : ''}">${st}</a>`).join('')}</div>`).join('')}</div></div>`;
    mega.classList.add('on'); $$('#nav a').forEach(a => a.classList.toggle('abierto', a.dataset.g === gid));
  };
  const cerrarMega = ya => { clearTimeout(megaT); megaT = setTimeout(() => { mega.classList.remove('on'); megaG = null; $$('#nav a').forEach(a => a.classList.remove('abierto')); }, ya ? 0 : 180); };
  $$('#nav a[data-g]').forEach(a => {
    a.addEventListener('mouseenter', () => { if (matchMedia('(hover:hover)').matches) { clearTimeout(megaT); megaT = setTimeout(() => abrirMega(a.dataset.g), megaG ? 0 : 160); } });
    a.addEventListener('mouseleave', () => cerrarMega());
    a.addEventListener('click', e => { if (!matchMedia('(hover:hover)').matches && megaG !== a.dataset.g) { e.preventDefault(); abrirMega(a.dataset.g); } else cerrarMega(true); });
  });
  window.addEventListener('hashchange', () => cerrarMega(true));
  mega.addEventListener('mouseenter', () => clearTimeout(megaT));
  mega.addEventListener('mouseleave', () => cerrarMega());
  mega.addEventListener('click', e => { if (e.target.closest('a')) cerrarMega(true); });
  // ---- buscador inteligente (tecla / o Ctrl+K): busca mientras se escribe en el nombre de cada pantalla, en su lugar del menú y en lo
  // que trae adentro (títulos de gráficos, encabezados y bajadas: pentagono/web/indice_busqueda.json, que arma pentagono/indice_busqueda.py).
  // Entiende sinónimos (caja → liquidez, tesorería…), tolera un error de tipeo y aprende lo que ve en cada pantalla que se abre.
  const sinTilde = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const SIN = [['caja', 'liquidez', 'tesoreria', 'flujo', 'cash', 'efectivo', 'banco', 'bancos', 'saldo'], ['deuda', 'pasivo', 'prestamo', 'prestamos', 'financiacion', 'apalancamiento'],
    ['rentabilidad', 'roic', 'margen', 'rendimiento', 'retorno'], ['ganancia', 'resultado', 'utilidad', 'nopat', 'ebit', 'ebitda'], ['wacc', 'costo de capital', 'tasa', 'ke', 'kd'],
    ['valor', 'eva', 'apv', 'valuacion', 'cfroi', 'spread'], ['impuesto', 'impuestos', 'iibb', 'ingresos brutos', 'iva', 'ganancias', 'sellos', 'arca', 'afip', 'percepciones', 'retenciones'],
    ['cliente', 'clientes', 'deudores', 'cobranza', 'cobro', 'cartera', 'mora'], ['proveedor', 'proveedores', 'corteva', 'pagos', 'compras', 'bonificaciones', 'rebates'],
    ['stock', 'inventario', 'kardex', 'mercaderia', 'deposito'], ['quiebra', 'solvencia', 'merton', 'altman', 'default', 'riesgo'],
    ['dolar', 'devaluacion', 'cobertura', 'cambio', 'futuro', 'posicion', 'pesos', 'remedicion'], ['granos', 'cereal', 'soja', 'maiz', 'trigo', 'girasol', 'canje', 'cosecha', 'acopio'],
    ['presupuesto', 'plan', 'meta', 'metas', 'proyeccion', 'pronostico', 'escenario', 'escenarios'], ['cierre', 'contable', 'balance', 'rt 54', 'asientos', 'estados', 'eecc'],
    ['personal', 'sueldos', 'organigrama', 'estructura', 'puestos', 'remuneraciones'], ['mapa', 'zona', 'zonas', 'plaza', 'plazas', 'region', 'sucursal', 'sucursales'],
    ['capital', 'capital de trabajo', 'rotacion', 'ciclo', 'dias'], ['mellizo', 'cfo', 'agentes', 'gemelo', 'preguntas', 'consultas'], ['combustible', 'combustibles', 'gasoil', 'energia']]
    .map(g => g.map(sinTilde));
  const sinonimos = w => { const o = new Set(); SIN.forEach(g => { if (g.some(x => x === w || (w.length >= 4 && x.startsWith(w)))) g.forEach(x => x !== w && o.add(x)); }); return [...o]; };
  const lev1 = (a, b) => { if (Math.abs(a.length - b.length) > 1) return false; let i = 0, j = 0, e = 0;
    while (i < a.length && j < b.length) { if (a[i] === b[j]) { i++; j++; continue; } if (++e > 1) return false; if (a.length > b.length) i++; else if (b.length > a.length) j++; else { i++; j++; } }
    return e + (a.length - i) + (b.length - j) <= 1; };
  const APR = 'tablero-busqueda-aprende';
  const aprendido = (() => { try { return JSON.parse(localStorage.getItem(APR) || '{}'); } catch (e) { return {}; } })();
  let INDICE = {};
  fetch('/pentagono/web/indice_busqueda.json?v=' + Date.now().toString().slice(0, 7)).then(r => r.ok ? r.json() : {}).then(d => { INDICE = (d && d.rutas) || {}; }).catch(() => {});
  const TODAS = []; GRUPOS.forEach(g => g.secs.forEach(s => s.items.forEach(([r, t]) => { if (!TODAS.some(x => x.r === r)) TODAS.push({ r, t, d: `${g.n ? g.n + ' · ' : ''}${g.tit} › ${s.t}` }); })));
  const contenido = r => [...new Set([...((INDICE[r] || {}).c || []), ...(aprendido[r] || [])])];
  const pal = s => s.split(/[^a-z0-9ñ]+/).filter(Boolean);
  function buscar(q) {
    const toks = sinTilde(q).split(/[\s,.;:]+/).filter(x => x.length > 1);
    if (!toks.length) return TODAS.filter(x => ['', 'pentagono', 'spread', 'roic', 'caja', 'plan', 'porque-roic', 'modelo-posicion'].includes(x.r)).map(x => ({ x, s: 0 }));
    const out = [];
    TODAS.forEach(x => {
      const tit = sinTilde(x.t), lug = sinTilde(x.d), cont = contenido(x.r), contN = cont.map(sinTilde);
      const wT = pal(tit), wL = pal(lug);
      let total = 0, donde = null, ok = true;
      for (const t of toks) {
        const vari = [[t, 1], ...sinonimos(t).map(v => [v, 0.6])];
        let mejor = 0, frase = null;
        for (const [v, f] of vari) {
          const multi = v.includes(' ');
          const enT = multi ? tit.includes(v) : wT.some(w => w.startsWith(v)), enL = multi ? lug.includes(v) : wL.some(w => w.startsWith(v));
          let sc = enT ? 10 : enL ? 5 : 0;
          if (!sc) { const k = contN.findIndex(c => multi ? c.includes(v) : pal(c).some(w => w.startsWith(v))); if (k >= 0) { sc = 3; if (!frase) frase = cont[k]; } }
          if (!sc && v.length >= 5 && f === 1) { if (wT.some(w => lev1(w, v))) sc = 5; else { const k = contN.findIndex(c => pal(c).some(w => lev1(w, v))); if (k >= 0) { sc = 1.5; frase = frase || cont[k]; } } }
          if (sc * f > mejor) mejor = sc * f;
        }
        if (!mejor) { ok = false; break; }
        total += mejor; if (frase && !donde) donde = frase;
      }
      if (!ok) return;
      if (tit.startsWith(toks[0])) total += 3;
      out.push({ x, s: total, donde: total < 10 * toks.length ? donde : null });
    });
    return out.sort((a, b) => b.s - a.s).slice(0, 12);
  }
  const marcar = (txt, q) => { let h = esc(txt); sinTilde(q).split(/\s+/).filter(x => x.length > 1).forEach(t => {
    const n = sinTilde(h), i = n.indexOf(t); if (i >= 0) h = h.slice(0, i) + '<u>' + h.slice(i, i + t.length) + '</u>' + h.slice(i + t.length); }); return h; };
  const caja = document.createElement('div'); caja.className = 'nv-bus';
  caja.innerHTML = `<div class="nv-bus-in"><input type="search" id="nv-q" placeholder="Buscar en todo el Tablero: un tema, un gráfico, una cifra (caja, Corteva, quiebra, IIBB…)" autocomplete="off" aria-label="Buscar en todo el Tablero" role="combobox" aria-controls="nv-res"><div id="nv-res" role="listbox"></div><p class="nv-ayuda">↑ ↓ para elegir · Enter para abrir · Esc para cerrar · busca también dentro de cada pantalla y entiende sinónimos</p></div>`;
  document.body.append(caja);
  let selI = 0;
  function pintarRes(q) {
    const res = buscar(q); selI = 0;
    $('#nv-res').innerHTML = res.map(({ x, donde }, i) => `<a href="#/${x.r}" class="${i ? '' : 'sel'}" role="option" data-i="${i}"><span class="nv-r1"><b>${marcar(x.t, q)}</b><span>${esc(x.d)}</span></span>${donde ? `<span class="nv-r2">en: «${marcar(donde.length > 110 ? donde.slice(0, 107) + '…' : donde, q)}»</span>` : ''}</a>`).join('')
      || `<p class="nota">No hay ninguna pantalla con «${esc(q)}». Probá con otra palabra: el buscador entiende sinónimos (por ejemplo, liquidez → caja).</p>`;
  }
  const mover = d => { const as = $$('#nv-res a'); if (!as.length) return; selI = (selI + d + as.length) % as.length; as.forEach((a, i) => a.classList.toggle('sel', i === selI)); as[selI].scrollIntoView({ block: 'nearest' }); };
  const cerrarBuscador = () => caja.classList.remove('on');
  function abrirBuscador(txt) { caja.classList.add('on'); const q = $('#nv-q'); q.value = txt || ''; pintarRes(q.value); setTimeout(() => q.focus(), 10); }
  $('#nv-buscar').onclick = () => abrirBuscador();
  caja.addEventListener('click', e => { if (e.target === caja || e.target.closest('a')) cerrarBuscador(); });
  caja.addEventListener('input', e => pintarRes(e.target.value));
  caja.addEventListener('mousemove', e => { const a = e.target.closest('#nv-res a'); if (a && +a.dataset.i !== selI) { selI = +a.dataset.i; $$('#nv-res a').forEach((b, i) => b.classList.toggle('sel', i === selI)); } });
  caja.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); mover(1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); mover(-1); }
    else if (e.key === 'Enter') { const a = $$('#nv-res a')[selI]; if (a) { location.hash = a.getAttribute('href'); cerrarBuscador(); } }
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { cerrarMega(true); cerrarBuscador(); }
    const escribiendo = /input|textarea|select/i.test(e.target.tagName || '') || e.target.isContentEditable;
    if (!escribiendo && (e.key === '/' || ((e.ctrlKey || e.metaKey) && (e.key || '').toLowerCase() === 'k'))) { e.preventDefault(); abrirBuscador(); }
  });
  // aprende: al abrir una pantalla guarda sus títulos (gráficos, secciones, bajadas) para encontrarla después por lo que muestra
  window.addEventListener('hashchange', () => { const r = location.hash.replace(/^#\/?/, '').split('?')[0]; setTimeout(() => {
    try { const vis = [...document.querySelectorAll('#app h1, #app h2, #app h3, #app .bajada, #app .sub, #app .sobre')].map(e => e.textContent.replace(/\s+/g, ' ').trim()).filter(t => t.length > 3 && t.length < 240);
      if (!vis.length) return; aprendido[r] = [...new Set([...(aprendido[r] || []), ...vis])].slice(-80); localStorage.setItem(APR, JSON.stringify(aprendido)); } catch (e) { } }, 3500); });
  function pintarSubnav(r) {
    const w = DONDE[r] || DONDE[''];
    const g = w.g;
    $$('#nav a[data-g]').forEach(a => a.classList.toggle('act', a.dataset.g === g.id));
    const sn = $('#subnav'); if (!sn) return;
    // las otras secciones del grupo como pestañas y, debajo, las pantallas de esta sección
    const secs = g.secs.length > 1 ? `<span class="sn-secs">${g.secs.map(s => `<a href="#/${s.items[0][0]}" class="sn-sec ${s === w.s ? 'act' : ''}">${s.t}</a>`).join('')}</span>` : '';
    if (g.hub) {
      const qs = `<span class="sn-secs">${g.secs.map(s => `<a href="#/${s.items[0][0]}" class="sn-sec ${s === w.s ? 'act' : ''}" title="${esc(s.q || s.t)}">${s.t}</a>`).join('')}</span>`;
      const act = w.s.items.some(([sr]) => sr === r) ? r : w.s.items[0][0];
      sn.innerHTML = `${qs}<span class="sn-items sn-mirada"><span class="sn-q">${esc(w.s.q || w.s.t)}</span>${w.s.items.length > 1 ? `<span class="sn-ml">Mirada</span><span class="seg sn-seg">${w.s.items.map(([sr, st]) => `<a href="#/${sr}" class="${sr === act ? 'act' : ''}">${st}</a>`).join('')}</span>` : ''}</span>`;
      sn.classList.add('on'); return;
    }
    sn.innerHTML = `${secs}<span class="sn-items">${w.s.items.map(([sr, st]) => `<a href="#/${sr}" class="${sr === r ? 'act' : ''}">${st}</a>`).join('')}</span>`;
    sn.classList.add('on');
  }
  /* Pantalla de la plataforma dentro del Tablero: marco que crece con el contenido y comparte el mes elegido */
  async function vModulo(app, id) {
    const w = DONDE[M(id)];
    app.innerHTML = `${encab(w ? `${w.g.n ? w.g.n + ' · ' : ''}${w.g.tit} · ${w.s.t}` : 'Plataforma', esc(w ? w.t : id), '')}
      <div class="mod-marco"><iframe id="mod-if" title="${esc(w ? w.t : id)}" src="/?embed=1&mes=${encodeURIComponent(S.mes || '')}&hor=${S.hor}&desde=${desdeHor()}&hasta=${S.mes || ''}&uni=${S.uni || 'cons'}#/${id}"></iframe></div>
      <p class="nota mod-pie">Pantalla operativa de la plataforma, con las mismas fuentes que el Tablero. <a href="/?solo=1#/${id}" target="_blank" rel="noopener">Abrir sola ↗</a></p>`;
  }
  window.addEventListener('message', e => {
    if (e.origin !== location.origin || !e.data || e.data.desab !== 'embed') return;
    const f = $('#mod-if'); if (!f || e.source !== f.contentWindow) return;
    if (e.data.altura) f.style.height = Math.max(480, e.data.altura + 8) + 'px';
    const v = e.data.vista; if (v && ('#/m/' + v) !== location.hash && DONDE[M(v)]) { history.replaceState(null, '', '#/m/' + v); pintarSubnav(M(v)); }
  });
  /* ------------------------------------------------------------------ franjas de contexto: horizonte y unidad de negocio (27/11/2026)
     Proyecciones: el horizonte no aplica. Unidad: lo que representa en la venta, el capital y el EVA repetible del consolidado (12 meses a S.mes,
     /api/pentagono/negocios; existe desde EJ23). Pantallas de la empresa entera: se avisa que no se abren por unidad (no se inventan repartos). */
  const PROYECTA = new Set(['plan', 'plan-presupuesto', 'plan-caja', 'vivo-presupuesto', 'vivo-caja', 'vivo-flujo', 'trilema', 'merton', 'caja', 'presupuesto', 'agregar-valor']);
  const CON_UNI = new Set(['spread', 'negocios', 'plan-unidades', 'porque-roic', 'manual-dinamica', 'manual-historia']);
  const SIN_MES = new Set(['capital-empleado', 'formacion-valor', 'crecimiento-valor', 'costo-capital', 'seguimiento', 'territorio', 'limites-deuda', 'posicion-oficial',
    'financiamiento-cero', 'caja-unidades', 'modelo-posicion', 'posicion-optima', 'plan-valor', 'plan-eva', 'plan-unidades', 'agregar-valor', 'flujos', 'logic-lm', 'neurosimbolica', 'mapa', 'organizacion']);
  /* pantallas cuyas figuras propias son de DESAB entera pero que se leen por unidad: arriba, el bloque de la unidad elegida (UNI.bloque) */
  const BLOQUE_UNI = new Set(['', 'sintesis', 'pentagono', 'roic', 'liquidez-roic', 'resultados', 'tradicional', 'capital-empleado', 'flujos', 'formacion-valor', 'crecimiento-valor',
    'costo-capital', 'plan-eva', 'palancas', 'plan', 'plan-valor', 'agregar-valor', 'seguimiento', 'pagos-proveedores', 'territorio', 'mapa', 'mapa-plazas']);
  // el sello se repone cuando una pantalla dibuja figuras después de abrir (pestañas, clics)
  if (window.MutationObserver && window.UNI) { let tS = 0; new MutationObserver(() => { clearTimeout(tS); tS = setTimeout(() => window.UNI.sellar($('#app'), S), 250); }).observe($('#app'), { childList: true, subtree: true }); }
  const SIN_UNI = r => /^(caja|plan-caja|vivo-caja|vivo-flujo|posicion-optima|modelo-posicion|eecc|cierre|proceso|bienes|organizacion|flujos|merton|trilema|manual|m\/(teso|bancos|cierre|estados|reporting|imp|org|usuarios))/.test(r);
  async function franjas(app, r, yo) {
    const notas = [];
    if (PROYECTA.has(r) || r.startsWith('m/teso-proyeccion') || r.startsWith('m/teso-planificador')) notas.push(`<span class="fr-h">El horizonte no aplica: esta pantalla proyecta desde ${F.mesL(S.mes)}.</span>`);
    // pantallas que todavía no se abren por mes: muestran su última medición; si el mes elegido es otro, se avisa (04/12/2026)
    const pres = S.serie && (S.serie.ultimo_presentable || S.serie.ultimo);
    if (SIN_MES.has(r) && S.mes && pres && S.mes !== pres) notas.push(`<span class="fr-u"><b>Esta pantalla no se abre por mes:</b> muestra su última medición (a ${F.mesL(pres)} o la fecha que indica cada figura), no ${F.mesL(S.mes)}.</span>`);
    const u = S.uni || 'cons';
    if (u !== 'cons' && SIN_UNI(r) && !CON_UNI.has(r)) notas.push(`<span class="fr-u"><b>Esta pantalla es consolidada:</b> es de la empresa entera y no se abre por unidad. Cada figura lleva el sello «Esta figura es consolidada».</span>`);
    if (r && !r.startsWith('manual') && S.mes) {
      try {
        const N = await cache('neg:' + S.mes, () => api('/api/pentagono/negocios?mes=' + S.mes));
        const U = ((N.ventana || {}).m12 || {}).unidades || {};
        const tot = k => Object.values(U).reduce((a, x) => a + (x[k] || 0), 0), vt = tot('ventas') - ((U.serv || {}).ventas || 0), kt = tot('K'), et = tot('eva_rep');
        if (!Object.keys(U).length || S.mes < '2023-06') notas.push(`<span class="fr-u">Por unidad, la medición empieza en EJ23.</span>`);
        else if (u === 'cons') notas.push(`<span class="fr-u"><b>Consolidado</b>, 12 meses a ${F.mes(S.mes)}: ${UNIS.slice(1).filter(([k]) => U[k]).map(([k, t]) => `${t} ${k === 'serv' ? 'ingresos ' + F.mu(U[k].ventas) + ' (fuera de la venta)' : F.p(U[k].ventas / vt) + ' de la venta'} · ${F.p(U[k].K / kt)} del capital · EVA rep. ${F.mu(U[k].eva_rep)}`).join(' — ')} · EVA repetible ${F.mu(et)}.</span>`);
        else if (U[u]) notas.push(`<span class="fr-u"><b>${UNIS.find(x => x[0] === u)[1]}</b>, 12 meses a ${F.mes(S.mes)}: ${u === 'serv' ? 'ingresos ' + F.mu(U[u].ventas) + ' (fuera de la venta)' : F.p(U[u].ventas / vt) + ' de la venta'} · ${F.p(U[u].K / kt)} del capital · EVA repetible ${F.mu(U[u].eva_rep)} de ${F.mu(et)} consolidado.${CON_UNI.has(r) ? ' Las figuras sin corte por unidad llevan el sello «Esta figura es consolidada».' : SIN_UNI(r) ? '' : BLOQUE_UNI.has(r) ? ' Arriba, el bloque de la unidad; las figuras propias de esta pantalla son de DESAB entera y llevan el sello «Esta figura es consolidada».' : ' Las figuras de esta pantalla no tienen corte por unidad: llevan el sello «Esta figura es consolidada».'}</span>`);
      } catch (e) { }
    }
    if (!notas.length || $('#app') !== app || (yo !== undefined && yo !== NAV)) return;   // otra pantalla ya ocupó el lugar
    const d = document.createElement('div'); d.className = 'franja-ctx'; d.innerHTML = notas.join('');
    const ref = app.querySelector('.aviso-mes'); if (ref) ref.after(d); else app.prepend(d);
  }
  // navegación: cada pantalla lleva su número; si mientras carga se abre otra, la vieja no escribe ni sus errores ni sus franjas (30/11/2026)
  let NAV = 0;
  async function ruta() {
    const yo = ++NAV;
    const r = (location.hash.replace(/^#\/?/, '').split('?')[0]) || '';
    const esMod = r.startsWith('m/');
    const def = esMod ? [r, tituloDe(r), app => vModulo(app, r.slice(2))] : (RUTAS.find(x => x[0] === r) || RUTAS[0]);
    pintarSubnav(DONDE[def[0]] ? def[0] : '');
    document.title = `${def[0] ? tituloDe(def[0]) + ' · ' : ''}DESAB · Dirección y Valor`;
    const app = $('#app'); app.dataset.ruta = def[0];
    app.innerHTML = '<div class="cargando">Leyendo…</div>';
    // una pantalla que termina de cargar después de que se eligió otra escribe sobre elementos que ya no están: ese error no es de la pantalla nueva
    try { await def[2](app); if (yo === NAV) ligar(app); } catch (e) { if (yo === NAV) { console.error(e); error(app, e); } }
    // controles globales (04/12/2026): la unidad elegida abre su bloque propio arriba y toda figura sin corte lleva el sello de consolidada
    if (yo === NAV && window.UNI && (S.uni || 'cons') !== 'cons') {
      if (BLOQUE_UNI.has(def[0])) { try { await window.UNI.bloque(app, { S, api, cache }); } catch (e) { console.warn('bloque unidad', e); } }
      if (yo === NAV) window.UNI.sellar(app, S);
    }
    if (yo === NAV && $('#app') === app) franjas(app, def[0], yo).then(() => { }, e => console.warn('franja', e));
    // mes viejo elegido: todo el tablero se lee «a ese mes» y lo posterior queda vacío; se avisa y se ofrece volver
    const ultM = S.serie && S.serie.ultimo;
    if (ultM && S.mes && S.mes < sumaMes(ultM, -12) && $('#app') === app && !app.querySelector('.aviso-mes')) {
      app.insertAdjacentHTML('afterbegin', `<div class="aviso aviso-mes"><b>Estás mirando ${F.mesL(S.mes)}.</b> Todo el tablero muestra la información conocida a ese mes: los meses y ejercicios posteriores aparecen vacíos. <button class="btn-mes" type="button">Volver a ${F.mesL(ultM)}</button></div>`);
      app.querySelector('.btn-mes').onclick = () => { S.res = null; S.mes = ultM; $('#mes').value = ultM; pill(); ruta(); };
    }
    window.scrollTo(0, 0);
  }
  window.addEventListener('hashchange', ruta);

  function estadoMes(ym) {
    const m = (S.cierre && S.cierre.meses || []).find(x => x.mes === ym);
    if (m) return m.estado;
    const fs = S.serie && S.serie.meses.find(x => x.ym === ym); if (fs && fs.estado_mes) return fs.estado_mes;
    return S.cierre && S.cierre.cerrado_hasta && ym <= S.cierre.cerrado_hasta ? 'cerrado' : 'abierto';
  }
  const ESTADO_TXT = { cerrado: 'Mes cerrado', cerrado_calendario: 'Cerrado por calendario, sin firma', en_cierre: 'En cierre', abierto: 'Mes abierto' };
  function provisorio(ym) {
    ym = ym || S.mes; const e = estadoMes(ym); if (e === 'cerrado') return '';
    const m = (S.cierre.meses || []).find(x => x.mes === ym) || {};
    if (e === 'cerrado_calendario') return `<div class="aviso"><b>${F.mesL(ym)}: cerrado por calendario, sin firma.</b> <span class="det">Están cargados el costo, los granos, las provisiones, la diferencia de cambio y los sueldos; faltan ${m.formal ? 'la firma del director' : 'la firma de Administración y la del director'}${m.resumen && m.resumen.controles ? ` y ${m.resumen.controles - m.resumen.controles_ok} de ${m.resumen.controles} controles` : ''}.</span> <a href="#/cierre">Ver el cierre →</a></div>`;
    const pend = (m.pasos || []).filter(p => ['kardex', 'provisiones', 'dif_cambio', 'balances', 'granos_dev'].includes(p.id) && p.estado !== 'ok').map(p => p.resumen).slice(0, 3);
    return `<div class="aviso"><b>${F.mesL(ym)}: ${ESTADO_TXT[e].toLowerCase()}. Cifras provisorias.</b> <span class="det">${pend.length ? 'Pendiente del cierre: ' + pend.map(esc).join(' · ') : 'La app de cierre todavía no lo dio por cerrado.'}</span> <a href="#/cierre">Ver el cierre →</a></div>`;
  }
  function pill() {
    guardar('mes', S.mes, true);
    const e = estadoMes(S.mes), p = $('#pill');
    p.className = 'cierre-pill ' + e; p.querySelector('b').textContent = ESTADO_TXT[e] + ' · ' + F.mes(S.mes);
    p.onclick = () => location.hash = '#/cierre';
  }

  async function iniciar() {
    try {
      const [s, c] = await Promise.all([api('/api/pentagono/serie'), api('/api/pentagono/cierre').catch(() => ({ meses: [] }))]);
      S.serie = s; S.cierre = c;
      if (s.aviso_datos) document.body.insertAdjacentHTML('afterbegin', `<div class="aviso" style="border-left:4px solid #B3261E;margin:0"><b style="color:#B3261E">Datos de origen no encontrados.</b> ${esc(s.aviso_datos)}</div>`);
      // primera medición válida: doce meses después del primer capital (antes el promedio de 12 meses está incompleto y el ROIC explota)
      const k0 = (s.meses.find(f => f.K_p != null) || s.meses[0]).ym; S.desde12 = sumaMes(k0, 12);
      const meses = s.meses.filter(f => f.roic != null && f.ym >= S.desde12).map(f => f.ym).reverse();
      const mGuard = leer('mes', true), pres = s.ultimo_presentable || s.ultimo; S.mes = meses.includes(mGuard) && mGuard <= pres ? mGuard : pres;   // al abrir, nunca un mes en cierre (revisión 30/11, punto 1)
      const hGuard = leer('hor'); if (HOR.some(h => h[0] === hGuard)) S.hor = hGuard;
      const uGuard = leer('uni'); if (UNIS.some(u => u[0] === uGuard)) S.uni = uGuard;
      if ($('#uni')) { $('#uni').innerHTML = UNIS.map(([v, t]) => `<option value="${v}">${t}</option>`).join(''); $('#uni').value = S.uni; $('#uni').onchange = () => { S.uni = $('#uni').value; guardar('uni', S.uni); ruta(); }; }
      $('#mes').innerHTML = meses.map(m => `<option value="${m}">${F.mesL(m)}</option>`).join('');
      $('#mes').value = S.mes;
      $('#mes').onchange = () => { S.mes = $('#mes').value; pill(); ruta(); };
      $('#hor').innerHTML = HOR.map(([v, t]) => `<option value="${v}">${t}</option>`).join('');
      $('#hor').value = S.hor;
      $('#hor').onchange = () => { S.hor = $('#hor').value; guardar('hor', S.hor); ruta(); };
      pill(); ruta();
    } catch (e) { error($('#app'), e); }
  }

  // ================================================================== 0 · MAPA (5-3-1 y flujograma)
  async function vMapa(app) {
    const f = fila(S.mes), a = fAnt(S.mes), N = S.serie.narrativa, A = S.serie.alertas, MC = S.serie.montecarlo;
    const est = estadoMes(S.mes);
    const al = k => (A.find(x => x.indicador.startsWith(k)) || {}).activa ? 'no' : 'ok';
    const pres = S.serie.ultimo_presentable || S.serie.ultimo, ultimoMes = S.mes === pres, avance = S.mes > pres;
    // revisión del 30/11/2026 (punto 1): un mes en cierre es avance: sin titular, sin decisión y con la brecha contra el mes presentable
    const fp = fila(pres), brecha = avance && fp ? `EVA de 12 meses ${F.mu(f.eva)} contra ${F.mu(fp.eva)} a ${F.mesL(pres)} (${F.mu(f.eva - fp.eva)}); spread ${F.pp(f.spread)} contra ${F.pp(fp.spread)}.` : '';
    const faltan = ((S.cierre.meses || []).find(x => x.mes === S.mes) || {}).faltan || [];
    const pOf = ultimoMes ? MC.p_eva_neg : null;
    app.innerHTML = `
      ${avance ? encab('Avance · ' + F.mesL(S.mes) + ' · 12 meses móviles', 'Avance de ' + F.mesL(S.mes) + ': cifras en cierre, sin titular ni decisión',
          'El titular y la decisión salen de ' + F.mesL(pres) + ', el último mes cerrado. ' + brecha)
        : encab('Informe para el Directorio · ' + F.mesL(S.mes) + ' · 12 meses móviles', ultimoMes ? esc(N.titular) : 'El valor a ' + F.mesL(S.mes),
        ultimoMes ? esc(N.porque) + ' ' + esc(N.accion) : 'Pentágono del valor con doce meses móviles terminados en ' + F.mesL(S.mes) + '.')}
      ${avance ? `<div class="aviso avance-aviso"><b>${F.mesL(S.mes)}: en cierre.</b> <span class="det">${faltan.length ? 'Falta cargar en Clarion: ' + faltan.map(esc).join(', ') + '. ' : ''}Mientras falten esos asientos, el margen y el EVA del mes no son comparables con los meses cerrados. No se decide sobre un mes en cierre.</span> <button class="btn-mes" type="button" id="ir-pres">Ir a ${F.mesL(pres)}</button></div>` : provisorio()}<div id="tri-portada"></div><div class="${avance ? 'avance' : ''}"><div class="kpis">
        ${kpi('① Spread ROIC − WACC', F.pp(f.spread), `ROIC ${F.p(f.roic)} (repetible ${F.p(f.roic_rep)}) · WACC ${F.p(f.wacc)}${f.K_bruto != null ? ` · capital empleado ${F.mu(f.K_p)} (bruto anterior ${F.mu(f.K_bruto)}, WACC bruto ${F.p(f.wacc_bruto)})` : ''}`, al('①'), '#/pentagono', 'Ec. 1.2 y 15.1: NOPAT de 12 meses ÷ capital empleado promedio de 12 meses − WACC del patrimonio y la deuda con costo. Capital empleado = usos = fuentes (proveedores, deudas del giro y préstamos a tasa 0 restan); desde el 30/11/2026.')}
        ${kpi('② EVA Momentum', F.pv(f.momentum), `EVA 12 m ${F.mu(f.eva)} · hace un año ${F.mu(a && a.eva)}`, al('②'), '#/pentagono', 'Ec. 4.1: (EVA − EVA de hace 12 meses) ÷ ventas de hace 12 meses, en % de esas ventas')}
        ${kpi('③ Ciclo sin plazo gratuito', F.d(f.ccev_libre != null ? f.ccev_libre : f.ccev), `Con todo el plazo de proveedores ${F.d(f.ccev)} · cobro ${F.d(f.d_cobro)} · stock ${F.d(f.d_inv)} · proveedores ${F.d(f.d_prov)} (${F.p(f.prov_gratis)} sin costo)`, al('③'), '#/pentagono', 'Ec. 7.2, días de venta: cobro + (stock − proveedores sin costo) × CMV ÷ ventas. El crédito de proveedores con interés es deuda, no ciclo. Sector: 69 días (libro, distribuidores mayoristas).')}
        ${kpi('④ RONIC (3 años)', F.p(f.ronic3), `Repetible ${F.p(f.ronic_rep3)} contra WACC ${F.p(f.wacc)}`, al('④'), '#/pentagono', 'Ec. 5.3: ΔNOPAT ÷ ΔCapital en 36 meses')}
        ${pOf != null ? kpi('⑤ P(EVA < 0)', F.p(pOf), `Monte Carlo de 10.000 escenarios de los próximos 12 meses · referencia histórica Φ(−spread ÷ σ) ${F.p(f.p_eva_neg)} · calificación de valor ${MC.calificacion} (distancia al EVA cero; no es calificación crediticia)`, al('⑤'), '#/pentagono', 'Cifra oficial: Monte Carlo de 10.000 iteraciones, semilla 2026 (Tabla 9.1)')
          : kpi('⑤ P(EVA < 0) · histórica', F.p(f.p_eva_neg), `Referencia histórica Φ(−spread ÷ σ). El Monte Carlo oficial se calcula sobre ${F.mesL(pres)}: ${F.p(MC.p_eva_neg)}`, f.p_eva_neg > .5 ? 'no' : 'ok', '#/pentagono', 'Ec. 9.1')}
      </div></div>
      <div class="rejilla r3" style="margin-top:22px">
        ${graf('m-radar', 'El pentágono', 'Puntaje de cada vértice (0 a 1, Ec. 11.3). Índice del pentágono ' + F.x(f.ip) + ' (neutral 0,25)', '', '', ley([['Hoy', G.C.s[0]], ['Hace 12 meses', G.C.ant]]))}
        ${graf('m-eva', 'Evolución del EVA', 'M USD, doce meses móviles · total y repetible · ' + horTxt(), FUENTE, '', ley([['EVA', G.C.real, 'lin'], ['EVA repetible', G.C.s[0], 'lin']]))}
        ${graf('m-deva', 'Por qué cambió el EVA', 'M USD, 12 meses contra los 12 anteriores, en cuatro tramos', 'ΔEVA = (r₁ − r₀)·K₀ + (r₁ − WACC₁)·ΔK − ΔWACC·K₀ + Δ no repetible; r = ROIC repetible')}
      </div>
      <div class="narr" style="margin-top:22px">
        <div>${ultimoMes ? `<div class="decision">${esc(N.decision)}</div>` : `<p class="nota"><b>Sin decisión para el Directorio en este mes.</b> La decisión se pide sobre ${F.mesL(pres)}, el último mes cerrado.</p>`}
          <p class="nota" style="margin-top:8px">Regla 5-3-1 del libro: cinco indicadores, tres gráficos y una decisión. Todo lo demás está un nivel abajo, en el mapa.</p></div>
        <table class="alertas"><tbody>${A.map(x => `<tr><td><span class="sem ${x.activa ? 'no' : 'ok'}"></span> ${esc(x.indicador)}</td><td>${esc(x.alerta)}</td><td class="nota">${esc(x.umbral)}</td><td class="nota">${esc(x.responde)}</td></tr>`).join('')}</tbody></table>
      </div>
      <div class="regla-roja"></div>
      <div class="sobre">Mapa del tablero</div><h2 class="tit2" style="margin-top:0">De la máxima agregación al comprobante</h2>
      <p class="lead">Cada cuadro abre su tablero; en cada tablero, cada barra, punto o escalón abre sus causas, sus cuentas, sus asientos y el comprobante de origen.</p>
      <div class="flujo" id="flujo"></div>`;
    if (window.T && $('#tri-portada')) T.bandaPortada($('#tri-portada'));
    // radar
    const P = f.puntajes || [0, 0, 0, 0, 0], Pa = (a && a.puntajes) || null;
    G.radar('#m-radar', { ejes: ['① Spread', '② Momentum', '③ Ciclo', '④ RONIC', '⑤ Probabilidad'], series: [{ n: F.mes(S.mes), d: P }].concat(Pa ? [{ n: F.mes(a.ym), d: Pa }] : []) },
      { nota: 'L(x) = 1 ÷ (1 + e^−x) sobre escalas fijas: spread/4 pp, momentum/1,5 %, −(ciclo − 69)/30 días, (RONIC − WACC)/6 pp. El vértice más corto es la prioridad.' });
    const serie = S.serie.meses.filter(x => x.eva != null && enHor(x.ym));
    G.lineas('#m-eva', { x: serie.map(x => x.ym), series: [{ n: 'EVA', d: serie.map(x => x.eva), color: G.C.real }, { n: 'EVA repetible', d: serie.map(x => x.eva_rep), color: G.C.s[0] }] },
      { xFmt: F.mes, cero: true, alClic: i => { S.mes = serie[i].ym; $('#mes').value = S.mes; pill(); location.hash = '#/roic'; },
        tip: i => { const x = serie[i]; return G.tTip(F.mesL(x.ym) + ' · 12 meses', [['NOPAT', F.mu(x.nopat)], ['Capital promedio', F.mu(x.K_p)], ['WACC', F.p(x.wacc)], ['Cargo por capital', F.mu(x.wacc * x.K_p)], ['EVA', F.mu(x.eva)], ['EVA repetible', F.mu(x.eva_rep)]], 'EVA = NOPAT − WACC × capital promedio (Ec. 1.1). Tocá para abrir el ROIC de ese mes.'); } });
    // revisión del 30/11/2026 (punto 4): cuatro tramos que suman la variación del EVA al dólar.
    // r = NOPAT repetible ÷ capital; ΔEVA = (r₁ − r₀)·K₀ + (r₁ − WACC₁)·ΔK − ΔWACC·K₀ + ΔNOPAT no repetible
    if (a) {
      const nr = x => x.nopat - x.nopat_rep, r0 = a.nopat_rep / a.K_p, r1 = f.nopat_rep / f.K_p, dK = f.K_p - a.K_p;
      const t1 = (r1 - r0) * a.K_p, t2 = (r1 - f.wacc) * dK, t3 = -(f.wacc - a.wacc) * a.K_p, t4 = nr(f) - nr(a);
      G.cascada('#m-deva', [
        { n: 'EVA ' + F.mes(a.ym), v: a.eva, total: true, tip: G.tTip('EVA de los 12 meses a ' + F.mesL(a.ym), [['NOPAT', F.mu(a.nopat)], ['WACC × capital', F.mu(a.wacc * a.K_p)], ['EVA', F.mu(a.eva)]]) },
        { n: 'Margen del capital existente', v: t1, tip: G.tTip('Rendimiento repetible del capital que ya estaba', [['ROIC repetible antes', F.p(r0)], ['ROIC repetible hoy', F.p(r1)], ['Capital de hace 12 meses', F.mu(a.K_p)], ['(r₁ − r₀) × K₀', F.mu(t1)]], 'Erosión o mejora del margen sobre el capital existente.') },
        { n: 'Capital nuevo', v: t2, tip: G.tTip('Capital agregado en 12 meses', [['Δ capital', F.mu(dK)], ['Rinde (ROIC repetible hoy)', F.p(r1)], ['Cuesta (WACC hoy)', F.p(f.wacc)], ['(r₁ − WACC₁) × ΔK', F.mu(t2)]], 'Sólo el capital agregado; la erosión del margen del capital existente va en el tramo anterior.') },
        { n: 'Cambio del WACC', v: t3, tip: G.tTip('Costo del capital', [['WACC antes', F.p(a.wacc)], ['WACC hoy', F.p(f.wacc)], ['−ΔWACC × K₀', F.mu(t3)]], 'No lo explica la operación.') },
        { n: 'No repetible', v: t4, tip: G.tTip('Resultados macro y de cierre', [['Antes', F.mu(nr(a))], ['Hoy', F.mu(nr(f))], ['Δ', F.mu(t4)]], 'Tenencia de stock, remedición e intereses en pesos, licuación y provisión de rebates, después de impuestos.') },
        { n: 'EVA ' + F.mes(f.ym), v: f.eva, total: true, tip: G.tTip('Control', [['Suma de los tramos', F.mu(a.eva + t1 + t2 + t3 + t4)], ['EVA', F.mu(f.eva)]]) }
      ], { unidad: 'M', alClic: () => location.hash = '#/pentagono' });
    }
    if ($('#ir-pres')) $('#ir-pres').onclick = () => { S.mes = pres; $('#mes').value = pres; pill(); ruta(); };
    // flujograma
    const c = (S.cierre.meses || []).find(x => x.mes === S.mes) || {};
    const nodos = [
      ['cierre', '1', 'Cierre del mes', 'Contable e impositivo: pasos, controles cruzados, asientos y presentaciones.', `<b>${ESTADO_TXT[est]}</b>${c.resumen && c.resumen.controles ? ` ${c.resumen.controles_ok}/${c.resumen.controles} controles` : ''}`],
      ['pentagono', '2', 'Pentágono del valor', 'Spread, momentum, ciclo, RONIC y probabilidad de EVA negativo, con sus alertas.', `<b>${F.pp(f.spread)}</b> spread · IP ${F.x(f.ip)}`],
      ['roic', '3', 'ROIC repetible y no repetible', 'Qué depende de DESAB y qué puso la macro, causa por causa hasta el asiento.', `<b>${F.p(f.roic_rep)}</b> repetible · ${F.p(f.roic_norep)} macro`],
      ['resultados', '4', 'Resultados y presupuesto', 'Margen bruto, contribución, EBITDA y neto: real contra presupuesto y entre los años que elijas; palancas del valor.', `<b>${F.mu(f.ventas)}</b> ventas 12 m`],
      ['caja', '5', 'Caja diaria', 'Flujo de fondos directo día por día, por concepto, con su apertura.', `<b>${F.mes(S.mes)}</b> día por día`],
      ['eecc', '6', 'Estados contables RT 54', 'Mes, trimestre y ejercicio contra el mismo período del año anterior reexpresado.', '<b>RT 54</b> formato DESAB'],
      ['tradicional', '7', 'Tablero tradicional', 'Los indicadores que la Dirección ya mira, con comparación de períodos iguales.', '<b>Mes</b> contra mismo mes'],
      ['bienes', '8', 'Bienes de uso', 'Amortización mensual por bien, sucursal y responsable; asiento para exportar.', '<b>Asiento</b> del mes'],
      ['organizacion', '9', 'Organización', 'Organigrama, puestos, funciones y objetivos de cada responsable.', '<b>Quién</b> responde cada alerta']
    ];
    $('#flujo').innerHTML = nodos.map(([r, n, t, p, v]) => `<div class="nodo" data-ir="#/${r}" id="n-${r}"><span class="nn">${n}</span><h4>${t}</h4><p>${p}</p><div class="nv">${v}</div><span class="cam">Abrir →</span></div>`).join('') + '<svg class="flechas" id="flechas"></svg>';
    requestAnimationFrame(() => flechas(['cierre', 'pentagono', 'roic', 'resultados', 'caja', 'eecc', 'tradicional', 'bienes', 'organizacion']));
  }
  function flechas(ids) {
    const svg = $('#flechas'); if (!svg) return; const caja = $('#flujo').getBoundingClientRect();
    const r = id => { const b = $('#n-' + id).getBoundingClientRect(); return { x: b.left - caja.left, y: b.top - caja.top, w: b.width, h: b.height }; };
    let s = '<defs><marker id="pt" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#121212"/></marker></defs>';
    for (let i = 0; i < ids.length - 1; i++) {
      const a = r(ids[i]), b = r(ids[i + 1]);
      if (Math.abs(a.y - b.y) < 5) s += `<line x1="${a.x + a.w}" y1="${a.y + a.h / 2}" x2="${b.x - 4}" y2="${b.y + b.h / 2}" stroke="#121212" stroke-width="1.2" marker-end="url(#pt)"/>`;
      else { const x1 = a.x + a.w / 2, y1 = a.y + a.h, x2 = b.x + b.w / 2, y2 = b.y - 4, ym = (y1 + y2) / 2; s += `<path d="M${x1},${y1} L${x1},${ym} L${x2},${ym} L${x2},${y2}" fill="none" stroke="#121212" stroke-width="1.2" stroke-dasharray="3 3" marker-end="url(#pt)"/>`; }
    }
    svg.innerHTML = s;
  }
  window.addEventListener('resize', () => { if ($('#flechas')) flechas(['cierre', 'pentagono', 'roic', 'resultados', 'caja', 'eecc', 'tradicional', 'bienes', 'organizacion']); });

  // ================================================================== 1 · CIERRE DEL MES
  async function vCierre(app) {
    const C = S.cierre, meses = (C.meses || []).slice().reverse();
    let sel = meses.find(m => m.mes === S.mes) || meses[0];
    app.innerHTML = `${encab('Cierre contable e impositivo', 'Estado del cierre de cada mes', 'Lo informa la app de cierre: los pasos en el orden de dependencias, los controles cruzados, los asientos propuestos y las obligaciones del mes. Un mes sólo es «cerrado» cuando no quedan alertas ni controles pendientes, o cuando se firma el cierre formal.')}
      <div class="mescierre">${meses.map(m => `<div class="mc ${m.estado} ${m === sel ? 'act' : ''}" data-m="${m.mes}"><div style="font-family:var(--serif);font-weight:700">${F.mesL(m.mes)}</div><div class="e">${ESTADO_TXT[m.estado]}</div><div class="nota">${m.resumen && m.resumen.controles ? `${m.resumen.controles_ok}/${m.resumen.controles} controles · ${m.resumen.alertas} alertas` : (m.nota || 'Sin corrida')}</div></div>`).join('')}</div>
      <div id="c-det"></div><p class="nota">${esc(C.regla || '')} Calendario contable: el mes se da por cerrado alrededor del día ${C.dia_cierre || 21} del mes siguiente (último cerrado por calendario: ${F.mesL(C.calendario || '')}).</p>`;
    const pinta = m => {
      const r = m.resumen || {};
      const pasos = m.pasos || [];
      $('#c-det').innerHTML = !pasos.length ? `<div class="aviso">${esc(m.nota || 'La app de cierre todavía no corrió este mes.')} Abrí la app de cierre para correrlo.</div>` : `
        <div class="kpis k6">${kpi('Estado', ESTADO_TXT[m.estado], m.fin ? 'Corrida ' + m.fin.replace('T', ' ') : '', m.estado === 'cerrado' ? 'ok' : m.estado === 'en_cierre' ? 'av' : 'no')}
          ${kpi('Pasos', `${r.ok}/${r.pasos}`, `${r.alertas} con alerta · ${r.errores} con error`)}${kpi('Controles cruzados', `${r.controles_ok}/${r.controles}`, 'que cuadran')}
          ${kpi('Asientos propuestos', F.n(r.asientos), 'para cargar en Clarion')}${kpi('Obligaciones', F.n(r.pagos), 'a pagar')}${kpi('Archivos', F.n(r.archivos), 'para ARCA, ARBA, API y COMARB')}</div>
        <div class="regla-roja"></div><h2 class="tit2" style="margin-top:0">Pasos del cierre</h2><p class="nota">Verde: cuadra. Ámbar: alerta para resolver. Rojo: error. Tocá un paso para ver sus controles.</p>
        <div class="etapas">${pasos.map((p, i) => `<div class="paso ${p.estado}" data-i="${i}"><b>${esc(p.id.replace(/_/g, ' '))}</b>${esc((p.resumen || '').slice(0, 120))}${p.controles ? `<div class="nota">${p.controles_ok}/${p.controles} controles</div>` : ''}</div>`).join('')}</div>
        ${(m.posiciones || []).length ? `<div class="regla-roja"></div>${graf('c-pos', 'Lo que hay que pagar este mes', 'Pesos, por impuesto', 'Fuente: app de cierre contable e impositivo', 'alto')}` : ''}`;
      $$('.paso', app).forEach(x => x.onclick = () => { const p = pasos[+x.dataset.i]; D.abrir(p.id.replace(/_/g, ' '), async c => {
        c.innerHTML = `<h3>${esc(p.id.replace(/_/g, ' '))}</h3><p class="lead">${esc(p.resumen || '')}</p>${p.fallan.length ? `<h4>Controles que no cuadran</h4><div class="tabla-env"><table class="t"><thead><tr><th>Control</th><th>Lado A</th><th>Lado B</th><th>Diferencia</th></tr></thead><tbody>${p.fallan.map(k => `<tr><td class="izq">${esc(k.nombre)}</td><td>${esc(k.ea || '')} ${F.n(k.a)}</td><td>${esc(k.eb || '')} ${F.n(k.b)}</td><td class="neg">${F.n(k.dif)}</td></tr>`).join('')}</tbody></table></div>` : '<p>Todos sus controles cuadran.</p>'}
          <p class="nota">El detalle, los asientos y los archivos están en la app de cierre: <a href="${esc(C.app)}" target="_blank">${esc(C.app)}</a></p>`; }); });
      if ((m.posiciones || []).length) { const ps = m.posiciones.filter(x => x.a_pagar).sort((a, b) => b.a_pagar - a.a_pagar); G.barras('#c-pos', { cats: ps.map(x => x.impuesto), series: [{ n: 'A pagar', d: ps.map(x => x.a_pagar), color: G.C.real }] }, { horizontal: true, unidad: 'ars', etiq: 260 }); $('#c-pos').style.height = Math.max(220, ps.length * 24 + 40) + 'px'; echarts.getInstanceByDom($('#c-pos')).resize(); }
    };
    $$('.mc', app).forEach(x => x.onclick = () => { $$('.mc', app).forEach(y => y.classList.toggle('act', y === x)); pinta(meses.find(m => m.mes === x.dataset.m)); });
    if (sel) pinta(sel);
  }

  // ================================================================== 2 · PENTÁGONO
  async function vPentagono(app) {
    const f = fila(S.mes), MC = S.serie.montecarlo;
    // con más de dos años de horizonte, un punto por ejercicio (cierre de junio y el mes elegido): se lee mejor; el detalle mensual queda a un clic
    let vista = S.serie.meses.filter(x => x.roic != null && enHor(x.ym)).length > 24 ? 'anual' : 'mes';
    app.innerHTML = `${encab('El Pentágono del Valor · ' + F.mesL(S.mes), 'Cinco indicadores, un solo sistema', 'Spread, momentum, ciclo, RONIC y probabilidad de EVA negativo, calculados todos los meses sobre doce meses móviles (Ec. 15.1). El capital es el promedio de los doce meses: nunca un mes por doce.')}
      <div class="ctrl">Ver ${seg('p-v', [['mes', 'Mes a mes'], ['anual', 'Un punto por ejercicio']], vista)}<span class="nota">Horizonte: ${horTxt()} (se cambia arriba, en «Ver»). Tocá cualquier punto para abrir el ROIC de ese mes y sus causas.</span></div>
      <div id="p-cuerpo"></div>`;
    const pintar = () => {
      const ss = S.serie.meses.filter(x => x.roic != null && enHor(x.ym) && (vista !== 'anual' || x.ym.slice(5) === '06' || x.ym === S.mes));
      const xs = ss.map(x => x.ym), xf = vista === 'anual' ? (ym => ym.slice(5) === '06' ? 'EJ' + ym.slice(2, 4) : F.mes(ym)) : F.mes;
      const abrir = i => { S.mes = xs[i]; $('#mes').value = S.mes; pill(); location.hash = '#/roic'; };
      $('#p-cuerpo').innerHTML = `
        <div class="regla-roja"></div><div class="sobre">① Vértice</div><h2 class="tit2" style="margin-top:0">Spread ROIC − WACC: ${F.pp(f.spread)}</h2>
        <p class="lead">El ROIC de los doce meses es ${F.p(f.roic)}: ${F.p(f.roic_rep)} repetible y ${F.p(f.roic_norep)} de rentas macro. El WACC de todas las fuentes es ${F.p(f.wacc)}. Margen mínimo exigido a la venta: ${F.p(f.m_min)} contra un margen NOPAT de ${F.p(f.margen_nopat)} (Ec. 1.3).</p>
        <div class="rejilla r21">${graf('p-cinta', 'Cuánto falta para crear valor', vista === 'anual' ? 'ROIC contra WACC; verde: ROIC sobre el WACC; rojo: debajo. Rótulos: los seis saltos mayores y la causa que más movió el ROIC contra el ejercicio anterior (el resto, en el globo)' : 'ROIC contra WACC; verde: ROIC sobre el WACC; rojo: debajo. Los rótulos marcan los cinco saltos mayores y su causa: lo que el mes nuevo dejó distinto del mismo mes del año anterior', FUENTE, 'alto', ley([['ROIC (12 meses)', G.C.real, 'lin'], ['ROIC repetible', G.C.s[0], 'lin'], ['WACC', G.C.roja, 'lin dash'], ['ROIC sobre el WACC (EVA positivo)', G.C.sube, 'area'], ['ROIC debajo del WACC (EVA negativo)', G.C.baja, 'area']]))}
          ${graf('p-foto', 'La foto del mes', 'Del ROIC al spread: el costo de cada fuente (peso × tasa), pp', 'Ke = Rf + βL·(1 − R²)·ERP + EMBI · proveedores con interés a la tasa medida de sus planes', 'alto')}</div>
        <div class="regla-roja"></div><div class="sobre">② Vértice</div><h2 class="tit2" style="margin-top:0">EVA Momentum: ${F.pv(f.momentum)}</h2>
        <p class="lead">Calidad ${F.pp(f.mom_calidad)} (capital nuevo contra el WACC) y prestado ${F.pp(f.mom_prestado)} (cambio del WACC). Productividad ${F.pp(f.mom_productividad)} y crecimiento rentable ${F.pp(f.mom_crecimiento)} (Stewart, Ec. 4.2). Aceleración ${F.pp(f.aceleracion)}.</p>
        <div class="rejilla r21">${graf('p-mom', 'Momentum de calidad y prestado', '% de las ventas de hace 12 meses (Ec. 4.4)', FUENTE, 'alto', ley([['Calidad', G.C.s[0]], ['Prestado', G.C.s[3]], ['Momentum', G.C.real, 'lin']]))}
          ${graf('p-cuad', 'Dónde está DESAB', 'Margen de EVA contra momentum, un punto por ejercicio (Tabla 4.1)', '', 'alto')}</div>
        <div class="regla-roja"></div><div class="sobre">③ Vértice</div><h2 class="tit2" style="margin-top:0">Ciclo de conversión: ${F.d(f.ccev)} de venta</h2>
        <p class="lead">Stock ${F.d(f.d_inv)} (USD ${F.m(f.inventario_p)}) + crédito a clientes ${F.d(f.d_cobro)} (cuenta corriente y cheques por vencer, USD ${F.m(f.credito_clientes_p)}) − proveedores ${F.d(f.d_prov)} (USD ${F.m(f.proveedores_ef_p)}) = CCE ${F.d(f.cce)}; en días de venta ${F.d(f.ccev)}. Capital de trabajo neto operativo: USD ${F.m(f.credito_clientes_p + f.inventario_p - f.proveedores_ef_p)}, que al WACC cuesta ${F.mu((f.credito_clientes_p + f.inventario_p - f.proveedores_ef_p) * f.wacc)} por año. Ninguno de los tres plazos es negativo: proveedores se resta porque es la parte del ciclo que financia el proveedor. Un día de cobro inmoviliza ${F.mu(f.ventas / 365)}; su costo es ${F.mu(f.wacc * f.ventas / 365)} de EVA por año (Ec. 7.3).</p>
        ${graf('p-ciclo', 'El ciclo de conversión de efectivo', 'De la compra al cobro, contra el plazo que da el proveedor · 12 meses a ' + F.mesL(S.mes), FUENTE, 'alto')}
        <div class="rejilla r2" style="margin-top:14px">${graf('p-ktno', 'Capital de trabajo neto operativo', 'Deudores + inventario − proveedores, saldos promedio de 12 meses a ' + F.mesL(S.mes), 'KTNO = deudores + inventario − proveedores · costo anual = KTNO × WACC', 'alto')}
          ${graf('p-ktno-ev', 'El capital de trabajo en el tiempo', 'Saldos promedio de 12 meses · ' + horTxt(), FUENTE, 'alto')}</div>
        <div class="rejilla r21" style="margin-top:14px">${graf('p-dias', 'Los tres plazos', 'Días, saldos promedio de 12 meses (Ec. 7.1)', FUENTE, 'alto', ley([['Cobro', G.C.s[0], 'lin'], ['Stock', G.C.s[2], 'lin'], ['Proveedores', G.C.s[3], 'lin'], ['Ciclo (días de venta)', G.C.real, 'lin']]))}
          ${graf('p-cce', 'Del ciclo en días de costo al ciclo en días de venta', 'Días · ' + F.mesL(S.mes), 'CCEv = cobro + (stock − proveedores) × CMV ÷ ventas', 'alto')}</div>
        <div class="regla-roja"></div><div class="sobre">④ Vértice</div><h2 class="tit2" style="margin-top:0">RONIC de tres años: ${F.p(f.ronic3)}</h2>
        <p class="lead">Lo que rinde cada dólar nuevo de capital (Ec. 5.3). Con RONIC debajo del WACC, crecer resta valor. El libro pide el de tres años, nunca el anual solo.</p>
        <div class="rejilla r2">${graf('p-ronic', 'RONIC contra WACC', 'Tres años móviles; total y repetible', FUENTE, 'alto', ley([['RONIC', G.C.real, 'lin'], ['RONIC repetible', G.C.s[0], 'lin'], ['WACC', G.C.roja, 'lin']]))}
          ${graf('p-ip', 'Índice del pentágono', 'IP (Ec. 11.3) y coherencia; neutral 0,25', '', 'alto', ley([['Índice', G.C.real, 'lin'], ['Coherencia', G.C.s[1], 'lin']]))}</div>
        <div class="regla-roja"></div><div class="sobre">⑤ Vértice</div><h2 class="tit2" style="margin-top:0">Probabilidad de EVA negativo: ${S.mes === (S.serie.ultimo_presentable || S.serie.ultimo) ? F.p(MC.p_eva_neg) + ' (Monte Carlo, cifra oficial)' : F.p(f.p_eva_neg) + ' (referencia histórica)'}</h2>
        <p class="lead">La cifra oficial es la del Monte Carlo, calculada sobre el último mes cerrado (${F.mesL(MC.mes || S.serie.ultimo)}). La analítica Φ(−spread ÷ σ), ${F.p(f.p_eva_neg)}, queda como referencia histórica para comparar meses, con σ de las variaciones de doce meses y el error de medición (Ec. 9.1 y 2.8). Monte Carlo de los próximos doce meses: ${F.p(MC.p_eva_neg)}; EVA esperado ${F.mu(MC.media)}, P5 ${F.mu(MC.p5)}, P95 ${F.mu(MC.p95)}, EVA en riesgo ${F.mu(MC.ear)}, CVaR ${F.mu(MC.cvar)}. Calificación de valor <b>${MC.calificacion}</b> (distancia al EVA cero ${F.x(MC.dez)}).</p>
        <div class="rejilla r3">${graf('p-prob', 'La probabilidad en el tiempo', 'Analítica, 12 meses móviles', '', '', ley([['P(EVA<0)', G.C.real, 'lin']]))}
          ${graf('p-hist', 'Monte Carlo: los 10.000 EVA posibles', 'M USD, próximos 12 meses; en rojo, destrucción de valor', 'Semilla 2026 · correlaciones por Cholesky (Tabla 9.1)')}
          ${graf('p-torn', 'Qué mueve el riesgo', 'Cuánto baja el desvío del EVA al fijar cada motor (M USD)', '')}</div>`;
      // ① cinta, con la causa de cada movimiento: aporte de cada causa al ROIC = causa de 12 meses × (1 − t) ÷ capital promedio.
      // En la vista anual se rotula cada ejercicio contra el anterior; mes a mes, sólo los cinco saltos mayores (un mes nuevo entra y sale el
      // mismo mes del año anterior: ahí está la estacionalidad).
      const CAU = { 'Margen insumos a reposición': 'margen de insumos', 'Margen granos': 'granos', 'Servicios y bonificaciones': 'bonificaciones y servicios',
        'Estructura (TC real de EJ26)': 'estructura', 'Financiación de proveedores': 'financiación de proveedores', 'Tenencia de stock': 'tenencia de stock',
        'Remedición en pesos': 'remedición en pesos', 'Intereses en pesos': 'intereses en pesos', 'Licuación de estructura': 'licuación de estructura', 'Provisión de rebates al cierre': 'provisión de rebates' };
      const MACRO = new Set(['Tenencia de stock', 'Remedición en pesos', 'Intereses en pesos', 'Licuación de estructura', 'Provisión de rebates al cierre']);
      const tImp = S.serie.t != null ? S.serie.t : 0.35;
      const aporte = x => Object.fromEntries(Object.entries(x.causas12 || {}).map(([k, v]) => [k, v * (1 - tImp) / x.K_p]));
      const mov = ss.map((x, i) => {
        if (!i || !x.causas12 || !ss[i - 1].causas12) return null;
        const a1 = aporte(x), a0 = aporte(ss[i - 1]);
        const d = Object.keys(a1).map(k => ({ k, v: a1[k] - (a0[k] || 0) })).sort((p, q) => Math.abs(q.v) - Math.abs(p.v));
        return { d, dr: x.roic - ss[i - 1].roic, top: d[0] };
      });
      // sólo los saltos mayores llevan rótulo (seis por ejercicio, cinco mes a mes) y siempre el último punto; el resto está en el globo
      const conRot = new Set(mov.map((m, i) => [m ? Math.abs(m.dr) : 0, i]).filter(p => p[0] > 0.004).sort((p, q) => q[0] - p[0])
        .slice(0, vista === 'anual' ? 6 : 5).map(p => p[1]).concat(mov[ss.length - 1] ? [ss.length - 1] : []));
      const NEGC = '#9B2335';
      const rotulos = { type: 'line', data: ss.map((x, i) => conRot.has(i) ? x.roic : null), symbol: 'circle', symbolSize: 4, showSymbol: true, connectNulls: false, silent: true,
        lineStyle: { opacity: 0 }, itemStyle: { color: G.C.real }, z: 6,
        label: { show: true, fontSize: 10, lineHeight: 12, distance: 6,
          position: undefined,
          formatter: p => { const m = mov[p.dataIndex]; if (!m) return ''; const t = m.top;
            return `{${t.v >= 0 ? 'up' : 'dn'}|${t.v >= 0 ? '▲' : '▼'} ${CAU[t.k] || t.k} ${G.corto('pp')(t.v)} pp}${MACRO.has(t.k) ? ' {mc|· macro}' : ''}`; },
          rich: { up: { color: G.C.s[0], fontSize: 10, fontWeight: 600 }, dn: { color: NEGC, fontSize: 10, fontWeight: 600 }, mc: { color: '#8A857C', fontSize: 9, fontStyle: 'italic' } } },
        labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' } };
      rotulos.data = rotulos.data.map((v, i) => v == null ? null : { value: v, label: { position: (mov[i] && mov[i].dr < 0) ? 'bottom' : 'top' } });
      const porQue = i => { const m = mov[i]; if (!m) return [];
        const ant = vista === 'anual' ? xf(ss[i - 1].ym) : F.mes(ss[i - 1].ym);
        return [['Cambio contra ' + ant, F.pp(m.dr)]].concat(m.d.slice(0, 4).filter(c => Math.abs(c.v) >= 0.0005).map(c => ['  ' + (CAU[c.k] || c.k) + (MACRO.has(c.k) ? ' (macro)' : ''), F.pp(c.v)])); };
      G.cinta('#p-cinta', { x: xs, a: { n: 'ROIC', d: ss.map(x => x.roic) }, b: { n: 'WACC', d: ss.map(x => x.wacc) } }, { xFmt: xf, alClic: abrir,
        extra: [{ type: 'line', name: 'ROIC repetible', data: ss.map(x => x.roic_rep), symbol: 'none', lineStyle: { width: 1.6, color: G.C.s[0] },
          endLabel: { show: true, formatter: p => p.value == null ? '' : 'ROIC repetible ' + G.corto('p')(p.value), color: G.C.s[0], fontSize: 10.5, fontWeight: 600 } }, rotulos],
        tip: i => { const x = ss[i]; return G.tTip(xf(x.ym) + ' · 12 meses', [['ROIC', F.p(x.roic)], ['  repetible', F.p(x.roic_rep)], ['  no repetible', F.p(x.roic_norep)], ['WACC', F.p(x.wacc)], ['Spread', F.pp(x.spread)], ['NOPAT', F.mu(x.nopat)], ['Capital promedio', F.mu(x.K_p)]].concat(porQue(i)),
          'ROIC = NOPAT de 12 meses ÷ capital promedio de 12 meses. Aporte de cada causa = causa × (1 − t) ÷ capital.' + (vista === 'anual' ? '' : ' Mes a mes, el ROIC de 12 meses cambia por lo que el mes nuevo dejó distinto del mismo mes del año anterior: así se cancela la estacionalidad.') + ' Tocá para abrir sus causas.'); } });
      // ① foto: ROIC − aportes WACC = spread
      const wd = S.serie.wacc_detalle[S.mes] || {};
      const ap = Object.entries(wd.aporte || {}).filter(([k, v]) => v);
      G.cascada('#p-foto', [{ n: 'ROIC', v: f.roic, total: true, tip: G.tTip('ROIC de 12 meses', [['Repetible', F.p(f.roic_rep)], ['No repetible', F.p(f.roic_norep)]]) }]
        .concat(ap.map(([k, v]) => ({ n: k, v: -v, tip: G.tTip(k, [['Peso', F.p((wd.pesos || {})[k])], ['Aporte al WACC', F.p2(v)]], k === 'Patrimonio neto' ? `Ke ${F.p(wd.ke)} = Rf ${F.p(wd.rf)} + β·(1−R²)·ERP + EMBI ${F.p(wd.embi)}` : k === 'Bancos' ? `Kd ${F.p(wd.kd)} × (1 − 35 %)` : `Tasa implícita medida ${wd.i_prov != null ? F.p(wd.i_prov) : ''} × (1 − 35 %)`) })))
        .concat([{ n: 'Spread', v: f.spread, total: true, color: f.spread >= 0 ? G.C.sube : G.C.baja }]), { unidad: 'p', ancho: 70, medida: 'ROIC − costo de cada fuente = spread', periodo: '12 meses a ' + F.mes(S.mes),
          drill: p => { const a = p && window.SP && window.SP.drillFoto && window.SP.drillFoto({ S, api, cache, nivelLista, nivelRoic, nivelCausa, nivelAsientos, nivelComprobante, sumaMes }, S.mes, wd, f); return a ? a(p.n === 'Patrimonio neto' ? 'Prima de mercado' : p.n) : null; },
          llave: ap.length ? { desde: 1, hasta: ap.length, texto: 'WACC ' + F.p(f.wacc), sub: 'lo que cuesta todo el capital' } : null });
      // ② momentum
      G.barras('#p-mom', { cats: xs.map(xf), series: [{ n: 'Calidad', d: ss.map(x => x.mom_calidad), apilado: true, color: G.C.s[0] }, { n: 'Prestado', d: ss.map(x => x.mom_prestado), apilado: true, color: G.C.s[3] }] },
        { unidad: 'p', lineas: [{ n: 'Momentum', d: ss.map(x => x.momentum), color: G.C.real }], alClic: abrir,
          nota: 'Calidad = (RONIC − WACC)·ΔCI ÷ ventas t−12; prestado = −ΔWACC·CI t−12 ÷ ventas t−12. La suma explica el momentum (Ec. 4.3).' });
      const jun = S.serie.meses.filter(x => (x.ym.slice(5) === '06' || x.ym === S.mes) && x.ym >= (S.desde12 || '')).filter(x => x.ym <= S.mes && x.momentum != null);
      G.dispersion('#p-cuad', { puntos: jun.map((x, i) => { const hoy = x.ym === S.mes, ult3 = i >= jun.length - 4;
          return { x: x.margen_eva, y: x.momentum, n: hoy ? F.mes(x.ym) : 'EJ' + x.ym.slice(2, 4), r: hoy ? 15 : ult3 ? 11 : 8, color: hoy ? G.C.roja : ult3 ? G.C.s[0] : G.C.ant, op: hoy || ult3 ? 1 : .55,
            tip: G.tTip(hoy ? F.mesL(x.ym) + ' (12 meses)' : F.ej(ej(x.ym)), [['Margen de EVA = EVA ÷ ventas', F.p(x.margen_eva)], ['Momentum = ΔEVA ÷ ventas del año anterior', F.pv(x.momentum)], ['EVA', F.mu(x.eva)]], (x.margen_eva >= 0 ? (x.momentum >= 0 ? 'Margen de EVA positivo y momentum positivo.' : 'En erosión: crea valor pero cada vez menos.') : (x.momentum >= 0 ? 'Margen de EVA negativo y momentum positivo.' : 'Margen de EVA negativo y momentum negativo.'))) }; }) },
        { ux: 'p', uy: 'p', xt: 'Margen de EVA (EVA ÷ ventas)', yt: 'Momentum (ΔEVA ÷ ventas de hace 12 meses, %)', etiquetas: true, rotular: jun.length, trayectoria: 3, medida: 'Un punto por ejercicio (cierre de junio) y el mes elegido', periodo: jun.length ? 'EJ' + jun[0].ym.slice(2, 4) + ' a ' + F.mes(jun[jun.length - 1].ym) : '',
          leyenda: [{ n: 'Ejercicios anteriores', c: G.C.ant }, { n: 'Últimos tres ejercicios', c: G.C.s[0] }, { n: F.mes(S.mes) + ' (12 meses)', c: G.C.roja }, { n: 'Recorrido reciente', c: G.C.tinta, k: 'lin dash' }],
          cuadrantes: { x0: 0, y0: 0, textos: ['EVA − · momentum +', 'EVA + · momentum +', 'EVA − · momentum −', 'EVA + · momentum −'] } });
      // ③ días
      G.lineas('#p-dias', { x: xs, series: [{ n: 'Cobro', d: ss.map(x => x.d_cobro), color: G.C.s[0] }, { n: 'Stock', d: ss.map(x => x.d_inv), color: G.C.s[2] }, { n: 'Proveedores', d: ss.map(x => x.d_prov), color: G.C.s[3] }, { n: 'Ciclo (días de venta)', d: ss.map(x => x.ccev), color: G.C.real, ancho: 2.8 }] },
        { unidad: 'd', xFmt: xf, umbral: S.serie.cce_sector, umbralTxt: 'Sector 69', alClic: abrir });
      const ktno = (f.credito_clientes_p + f.inventario_p - f.proveedores_ef_p) * 1e6;
      G.ciclo('#p-ciclo', { stock: f.d_inv, cobro: f.d_cobro, prov: f.d_prov, inv: f.inventario_p * 1e6, deu: f.credito_clientes_p * 1e6, pro: f.proveedores_ef_p * 1e6, wacc: f.wacc, periodo: '12 meses a ' + F.mes(S.mes) });
      G.cascada('#p-ktno', [{ n: 'Crédito a clientes', v: f.credito_clientes_p, color: G.C.s[0], tip: G.tTip('Crédito a clientes', [['Saldo promedio', F.mu(f.credito_clientes_p)], ['Días de cobro', F.d(f.d_cobro)]], 'Cuenta corriente más cheques de clientes por vencer (en cartera, endosados o descontados): comparable entre períodos.') },
        { n: 'Inventario', v: f.inventario_p, color: '#5B86B0', tip: G.tTip('Inventario', [['Saldo promedio', F.mu(f.inventario_p)], ['Días de stock', F.d(f.d_inv)]]) },
        { n: 'Proveedores', v: -f.proveedores_ef_p, color: G.C.ant, tip: G.tTip('Proveedores', [['Saldo promedio', F.mu(f.proveedores_ef_p)], ['Días de pago', F.d(f.d_prov)]], 'Se resta: es la parte del ciclo que financia el proveedor.') },
        { n: 'KTNO', v: ktno / 1e6, total: true, color: ktno >= 0 ? G.C.baja : G.C.sube, tip: G.tTip('Capital de trabajo neto operativo', [['KTNO', F.mu(ktno / 1e6)], ['Costo anual al WACC ' + F.p(f.wacc), F.mu(ktno / 1e6 * f.wacc)], ['Un día de cobro', F.mu(f.ventas / 365)]], 'KTNO positivo: lo financia DESAB con su capital.') }],
        { unidad: 'M', medida: 'Crédito a clientes + inventario − proveedores (con cheques endosados)', periodo: 'promedio de 12 meses a ' + F.mes(S.mes),
          llave: { desde: 0, hasta: 1, texto: 'Operación ' + F.mu(f.credito_clientes_p + f.inventario_p), sub: 'lo que inmoviliza el ciclo' } });
      const sk = ss.filter(x => x.credito_clientes_p != null);
      G.lineas('#p-ktno-ev', { x: sk.map(x => x.ym), series: [{ n: 'Crédito a clientes', d: sk.map(x => x.credito_clientes_p), color: G.C.s[0] }, { n: 'Inventario', d: sk.map(x => x.inventario_p), color: '#5B86B0' },
        { n: 'Proveedores', d: sk.map(x => x.proveedores_ef_p), color: G.C.ant }, { n: 'KTNO', d: sk.map(x => x.credito_clientes_p + x.inventario_p - x.proveedores_ef_p), color: G.C.real, ancho: 2.8 },
        { n: 'KTNO positivo: el ciclo lo financia DESAB', d: sk.map(x => Math.max(x.credito_clientes_p + x.inventario_p - x.proveedores_ef_p, 0)), color: G.C.baja, soloArea: true },
        { n: 'KTNO negativo: el proveedor financia todo el ciclo', d: sk.map(x => Math.min(x.credito_clientes_p + x.inventario_p - x.proveedores_ef_p, 0)), color: G.C.sube, soloArea: true }] },
        { unidad: 'M', xFmt: xf, cero: true, alClic: abrir, tip: i => { const x = sk[i]; const k = x.credito_clientes_p + x.inventario_p - x.proveedores_ef_p; return G.tTip(xf(x.ym) + ' · 12 meses', [['Crédito a clientes', F.mu(x.credito_clientes_p)], ['Inventario', F.mu(x.inventario_p)], ['Proveedores', F.mu(x.proveedores_ef_p)], ['KTNO', F.mu(k)], ['Costo anual al WACC', F.mu(k * x.wacc)], ['CCE', F.d(x.cce)]], 'KTNO = crédito a clientes + inventario − proveedores (los cheques endosados están en los dos lados).'); } });
      G.cascada('#p-cce', [{ n: 'Cobro', v: f.d_cobro, total: true, color: G.C.s[0] }, { n: 'Stock', v: f.d_inv }, { n: 'Proveedores', v: -f.d_prov }, { n: 'CCE', v: f.cce, total: true },
        { n: 'Ajuste a días de venta', v: f.ccev - f.cce }, { n: 'CCEv', v: f.ccev, total: true }], { unidad: 'd', nota: 'Saldos promedio de 12 meses sobre ventas y CMV de 12 meses.' });
      // ④ RONIC
      G.lineas('#p-ronic', { x: xs, series: [{ n: 'RONIC', d: ss.map(x => x.ronic3), color: G.C.real }, { n: 'RONIC repetible', d: ss.map(x => x.ronic_rep3), color: G.C.s[0] }, { n: 'WACC', d: ss.map(x => x.wacc), color: G.C.roja, punteada: true }] },
        { unidad: 'p', xFmt: xf, cero: true, min: -0.6, max: 0.6, alClic: abrir, tip: i => { const x = ss[i]; return G.tTip(xf(x.ym), [['RONIC 3 años', F.p(x.ronic3)], ['RONIC repetible', F.p(x.ronic_rep3)], ['WACC', F.p(x.wacc)]], 'RONIC = ΔNOPAT ÷ ΔCapital a 36 meses; vacío cuando el capital cambió menos de 5 % (§5.9). Eje acotado a ±60 %: cuando el capital casi no cambia, el cociente explota.'); } });
      G.lineas('#p-ip', { x: xs, series: [{ n: 'Índice', d: ss.map(x => x.ip), color: G.C.real }, { n: 'Coherencia', d: ss.map(x => x.coherencia), color: G.C.s[1] }] }, { unidad: 'x', xFmt: xf, umbral: .25, umbralTxt: 'Neutral 0,25', min: 0, max: 1, drill: i => ss[i] && { titulo: 'ROIC de ' + F.mesL(ss[i].ym), nivel: nivelRoic(ss[i].ym) } });
      // ⑤
      G.lineas('#p-prob', { x: xs, series: [{ n: 'P(EVA<0)', d: ss.map(x => x.p_eva_neg), color: G.C.real, area: true }] }, { unidad: 'p', xFmt: xf, umbral: .5, umbralTxt: 'Alerta 50 %', min: 0, max: 1, drill: i => ss[i] && { titulo: 'ROIC de ' + F.mesL(ss[i].ym), nivel: nivelRoic(ss[i].ym) } });
      G.histograma('#p-hist', MC.hist, { umbral: 0 });
      const ct = Object.entries(MC.contribucion).sort((a, b) => b[1] - a[1]);
      G.barras('#p-torn', { cats: ct.map(x => x[0]), series: [{ n: 'Contribución', d: ct.map(x => x[1]), color: G.C.s[0], tips: ct.map(x => { const s = MC.supuestos.find(y => y.motor === x[0]) || {}; return G.tTip(x[0], [['Media', x[0].includes('días') ? F.d(s.media) : F.p(s.media)], ['Desvío', x[0].includes('días') ? F.d(s.desvio) : F.p(s.desvio)], ['Distribución', s.dist], ['Baja del desvío del EVA', F.mu(x[1])]], MC.correlaciones); }) }] }, { horizontal: true, etiq: 150 });
    };
    pintar();
    onSeg('p-v', v => { vista = v; pintar(); });
  }

  // ================================================================== 3 · ROIC REPETIBLE Y NO REPETIBLE
  async function vRoic(app) {
    const s = S.serie, f = fila(S.mes), REP = s.rep, NOREP = s.norep, T = s.t;
    const colRep = [G.C.s[0], G.C.s[2], G.C.s[1], '#5A6E7A', '#7FA6C4'], colNo = [G.C.s[3], G.C.s[6], G.C.s[5], G.C.s[4]];
    const mesesHor = S.serie.meses.filter(x => x.mes && x.mes.causas && enHor(x.ym)).length;
    let agr = mesesHor > 24 ? 'anual' : 'mensual', tUni = 'usd';
    let vista = 'uni', uMed = 'inf';                  // 30/11/2026: el gráfico abre por unidad de negocio            // con mucha historia se lee por ejercicio; el detalle mensual queda a un clic
    let modo = /[?&]p=serie/.test(location.hash) ? 'serie' : '12m', ejSel = ej(S.mes) - (S.mes.slice(5) === '06' ? 0 : 1), uni = 'usd';
    const ejs = s.ejercicios.map(x => x.ej);
    // apertura por negocio (pentagono/negocios.py): Σ partes = causa de la empresa al centavo
    let NEG = null; try { NEG = await cache('neg:' + S.mes, () => api('/api/pentagono/negocios?mes=' + S.mes)); } catch (e) { NEG = null; }
    const K_MG = 'Margen insumos a reposición', K_GR = 'Margen granos', K_SB = 'Servicios y bonificaciones';
    const abierto = (modo, ejSel) => {           // {unidades} de la ventana elegida, o null si no hay apertura
      if (!NEG) return null;
      if (modo === '12m') return NEG.ventana && NEG.ventana.ym === S.mes ? NEG.ventana.m12 : null;
      if (modo === 'mes') return NEG.ventana && NEG.ventana.ym === S.mes ? NEG.ventana.mes : null;
      const e = (NEG.ejercicios || {})[String(ejSel)]; return e ? e.m12 : null;
    };
    // líneas del repetible: el margen se abre por negocio y servicios en sus tres orígenes
    const lineasRep = (causas, w, ventas) => {
      if (!w) return REP.map(k => ({ k, n: k, v: causas[k] || 0 }));
      const U = w.unidades, r = x => x.raiz;
      const bon = Object.values(U).reduce((a, x) => a + r(x).bonificaciones, 0), sc = U.serv ? r(U.serv).servicios_cobrados : 0;
      const part = x => x.ventas / ventas;
      return [
        { k: K_MG, n: 'Margen insumos', v: U.ins.causas[K_MG], cuota: part(U.ins), ventaU: U.ins.ventas, neg: 'Insumos agrícolas: fitosanitarios, fertilizantes, semillas y varios' },
        { k: K_MG, n: 'Margen combustibles', v: U.comb.causas[K_MG], cuota: part(U.comb), ventaU: U.comb.ventas, neg: 'Combustibles: gasoil y lubricantes de las estaciones y plantas' },
        { k: K_GR, n: 'Margen granos', v: causas[K_GR] || 0, cuota: part(U.gra), ventaU: U.gra.ventas, neg: 'Granos: compraventa y consignación con su logística' },
        { k: K_SB, n: 'Bonificaciones de proveedores', v: bon, que: 'Rebates de proveedores (fitosanitarios y semillas). Dependen del volumen comprado y de la negociación anual; no son venta.' },
        { k: K_SB, n: 'Servicios cobrados', v: sc, cuota: sc / ventas, ventaU: sc, fuera: true, neg: 'Servicios: fletes cobrados al cliente, DESAT, drones y asesoramiento',
          que: 'Ingresos por servicios. La empresa no los cuenta en la venta: la cifra es su tamaño contra la venta total. Su propia estructura (DESAT, fletes) va en Estructura.' },
        { k: K_SB, n: 'Otros recuperos', v: (causas[K_SB] || 0) - bon - sc, que: 'Otros ingresos de las plazas y de la planta CPyD (recuperos de gastos y diferencias). Se reparten a insumos por su venta.' }
      ].concat(REP.filter(k => ![K_MG, K_GR, K_SB].includes(k)).map(k => ({ k, n: k, v: causas[k] || 0 })));
    };
    app.innerHTML = `${encab('Rentabilidad · ' + F.mesL(S.mes), 'ROIC repetible y no repetible', 'El repetible es lo que depende de DESAB: margen a costo de reposición, granos, servicios y bonificaciones, estructura al tipo de cambio real de hoy y la financiación de proveedores. El no repetible es lo que puso la macro: tenencia de stock, remedición en pesos, intereses en pesos y licuación de la estructura. Cada causa abre sus cuentas, sus asientos, el cliente o proveedor y el comprobante.')}
      ${provisorio()}
      <div class="ctrl">Período ${seg('r-m', [['12m', '12 meses a ' + F.mes(S.mes)], ['mes', 'Sólo ' + F.mes(S.mes)], ['ej', 'Ejercicio'], ['serie', 'Serie histórica']], modo)}
        <select id="r-ej" style="display:none">${ejs.map(e => `<option value="${e}" ${e === ejSel ? 'selected' : ''}>${F.ej(e)}</option>`).join('')}</select>
        <span id="r-uw">&nbsp;&nbsp;Unidad del gráfico ${seg('r-u', [['usd', 'Millones de USD'], ['pp', 'Puntos de ROIC']], uni)}</span></div>
      <div id="r-kpi"></div>
      <div id="r-serie" style="margin-top:14px;display:none"></div>
      <div id="r-cblk0" style="margin-top:14px">${graf('r-casc', 'Del ROIC repetible al spread', 'Cada escalón es una causa; tocá para abrirla hasta el comprobante', FUENTE, 'xalto')}</div>
      <div class="rejilla r12" id="r-rej" style="margin-top:14px">
        <div id="r-expl"></div>
        <div id="r-como" class="nota" style="padding:4px 14px 12px;border-top:1px solid var(--tinta);font-size:13.5px;line-height:1.6"></div>
      </div>
      <p class="nota" style="margin-top:10px"><a href="#/negocios"><b>Abrir por negocio</b> — Insumos, Combustibles, Granos y Servicios: cada causa en margen × rotación, su causa raíz y qué modificar sin subir precios →</a></p>
      <div class="regla-roja"></div><div class="sobre">Causas del resultado · ${horTxt()}</div>
      <div class="ctrl">Gráfico ${seg('r-vista', [['uni', 'Por unidad de negocio'], ['causa', 'Por causa']], vista)}</div>
      <div id="r-ublk">
        <h2 class="tit2" style="margin-top:6px">El ROIC de cada unidad de negocio y cuánto pesa en el de DESAB</h2>
        <div class="ctrl">Medir ${seg('r-um', [['inf', 'Influencia: margen × peso en la venta'], ['roic', 'ROIC de cada unidad']], uMed)}<span class="nota">Tocá una barra: abajo se abren las causas de esa unidad en ese período.</span></div>
        <p class="lead" id="r-ulead"></p>
        ${graf('r-uni', '', '', 'Fuente: Rentabilidad por negocio del Tablero (pentagono/negocios), 12 meses a junio de cada ejercicio y a ' + F.mes(S.mes) + '. Repetible: color lleno; no repetible (macro): el mismo color, claro.', 'xalto')}
        <div id="r-udet"></div>
      </div>
      <div id="r-cblk">
      <h2 class="tit2" style="margin-top:0" id="r-ctit">Las causas de cada ejercicio</h2>
      <div class="ctrl">Ver ${seg('r-agr', [['anual', 'Por ejercicio'], ['mensual', 'Mes a mes']], agr)} &nbsp; Tabla en ${seg('r-tu', [['usd', 'M USD'], ['pv', '% de la venta']], tUni)}<span class="nota">El horizonte se cambia arriba, en «Ver». Tocá una barra o una celda para abrir esa causa hasta el comprobante.</span></div>
      <p class="lead" id="r-clead"></p>
      ${graf('r-mes', '', '', FUENTE, 'xalto', ley(REP.map((n, i) => [n, colRep[i]]).concat(NOREP.map((n, i) => [n, colNo[i]])).concat([['EVA', G.C.real, 'lin']])))}
      </div>
      <div class="tabla-env" id="r-tab" style="margin-top:10px"></div>
      <div class="regla-roja"></div><div class="sobre">Venta, resultado y caja</div><h2 class="tit2" style="margin-top:0" id="r-vnc-t">La venta, el NOPAT y la caja disponible</h2>
      <p class="lead" id="r-vnc-l"></p>
      ${graf('r-vnc', 'Venta contra NOPAT y caja disponible', '', 'Fuente: venta y NOPAT del Tablero (mismo cálculo que la tabla de arriba); caja disponible = bancos y efectivo + cuenta comitente al cierre de cada período (capital empleado).', 'alto')}
      ${graf('r-mc', 'Margen de contribución contra gastos fijos', '% de la venta por ejercicio · la contribución tiene que cubrir los gastos fijos; la diferencia, más la financiación de proveedores, es el resultado repetible antes de impuesto', 'Fuente: mayor de Clarion por cuenta (gastos variables y fijos) y EVA oficial (margen bruto a reposición, servicios y bonificaciones). Gastos fijos a tipo de cambio real de EJ26.', 'alto')}
      <div class="regla-roja"></div><div class="sobre">Toda la historia</div><h2 class="tit2" style="margin-top:0">Quince ejercicios: cuánto fue mérito y cuánto macro</h2>
      ${graf('r-hist', '', 'ROIC por ejercicio, pp; contra el WACC de todas las fuentes', 'Fuente: Rentabilidad (roic_descompuesto.json), método del 09/11/2026', 'alto', ley([['Repetible', G.C.s[0]], ['No repetible', G.C.s[3]], ['WACC', G.C.roja, 'lin']]))}`;
    // Serie histórica (03/12/2026, pedido de JPR): el mismo lugar muestra la historia ROIC contra WACC (verde crea valor, rojo destruye)
    // con la caja disponible en el eje secundario proporcional; es el gráfico de «¿Más líquido y menos rentable?» (liquidez_roic.js)
    const pintaSerie = () => {
      const enSerie = modo === 'serie';
      ['#r-kpi', '#r-cblk0', '#r-rej'].forEach(q => { const e = $(q); if (e) e.style.display = enSerie ? 'none' : ''; });
      $('#r-serie').style.display = enSerie ? '' : 'none';
      if (!enSerie) return false;
      $('#r-ej').style.display = 'none'; $('#r-uw').style.display = 'none';
      if (window.LiquidezRoic) window.LiquidezRoic.grafico($('#r-serie'), { S, api, cache, D, F, esc, nivelRoic, desdeHor, horTxt },
        { titulo: 'El ROIC contra el WACC y la caja disponible, ' + (S.hor === 'serie' ? 'toda la historia' : horTxt()) });
      else $('#r-serie').innerHTML = '<p class="nota">El gráfico de la serie no está cargado.</p>';
      return true;
    };
    const pinta = () => {
      if (pintaSerie()) return;
      $('#r-ej').style.display = modo === 'ej' ? '' : 'none';
      let causas, K, wacc, desde, hasta, tit, porcentaje = true, ventas;
      if (modo === '12m') { causas = f.causas12; K = f.K_p; wacc = f.wacc; desde = sumaMes(S.mes, -11); hasta = S.mes; tit = '12 meses a ' + F.mesL(S.mes); ventas = f.ventas; }
      else if (modo === 'mes') { causas = f.mes.causas; K = f.mes.K; wacc = f.wacc; desde = hasta = S.mes; tit = F.mesL(S.mes); porcentaje = false; ventas = f.mes.ventas; }
      else {
        const e = s.ejercicios.find(x => x.ej === ejSel); const fj = fila(`${ejSel}-06`);
        causas = Object.fromEntries(Object.entries(Object.assign({}, e.rep, e.norep)).map(([k, v]) => [k, v * e.K / (1 - T)])); K = e.K; wacc = e.wacc; desde = `${ejSel - 1}-07`; hasta = `${ejSel}-06`; tit = F.ej(ejSel); ventas = e.ventas;
      }
      const conv = v => porcentaje ? v * (1 - T) / K : v * (1 - T);
      const u = porcentaje ? 'p' : 'M', fu = porcentaje ? F.p : F.mu;
      const rep = REP.reduce((a, k) => a + conv(causas[k] || 0), 0), nor = NOREP.reduce((a, k) => a + conv(causas[k] || 0), 0);
      const cargo = porcentaje ? wacc : wacc * K / 12;
      const tipC = k => G.tTip(k, [['Resultado (antes de impuesto)', F.mu(causas[k])], [porcentaje ? 'Aporte al ROIC' : 'Aporte al NOPAT', fu(conv(causas[k] || 0))], ['% de la venta', F.p((causas[k] || 0) / ventas)]], esc(s.explica[k] || '') + ' Tocá para ver las cuentas.');
      const LR = lineasRep(causas, abierto(modo, ejSel), ventas);
      const tipL = L => L.n === L.k ? tipC(L.k) : G.tTip(L.n, [['Resultado (antes de impuesto)', F.mu(L.v)], [porcentaje ? 'Aporte al ROIC' : 'Aporte al NOPAT', fu(conv(L.v))]]
          .concat(L.cuota != null ? [[L.fuera ? 'Tamaño contra la venta total' : 'Participación en la venta', F.p(L.cuota)], [L.fuera ? 'Ingresos' : 'Venta del negocio', F.mu(L.ventaU)], ['Margen sobre lo propio', F.p(L.v / L.ventaU)]] : [['% de la venta total', F.p(L.v / ventas)]])
          .concat([['Parte de', L.k]]), esc((L.neg ? L.neg + '. ' : '') + (L.que || s.explica[L.k] || '')) + ' Tocá para ver las cuentas de la causa.');
      // el gráfico: todas las barras en UNA unidad. USD = NOPAT del período (causa × (1 − t)); puntos = ese NOPAT ÷ capital promedio.
      // 12 meses y ejercicio: flujo de 12 meses ÷ capital promedio de 12 meses = rendimiento anual, igual que el WACC anual.
      const enPP = porcentaje && uni === 'pp', anual = modo !== 'mes';
      const gv = v => enPP ? v * (1 - T) / K : v * (1 - T);                      // causa (antes de impuesto) → unidad del gráfico
      const gu = enPP ? 'pp' : 'M', gf = enPP ? F.pp : F.mu;
      const gRep = LR.reduce((a, L) => a + gv(L.v), 0), gNor = NOREP.reduce((a, k) => a + gv(causas[k] || 0), 0);
      const gCargo = enPP ? wacc : wacc * K * (anual ? 1 : 1 / 12);
      const corto2 = n => n.replace(' (TC real de EJ26)', '').replace('Estructura', 'Gastos de estructura');
      const nomL = L => corto2(L.n);
      const pesos = LR.filter(L => L.cuota != null).map(L => `${L.n.replace('Margen ', '')} <b>${F.p(L.cuota)}</b>${L.fuera ? ' (fuera de la venta)' : ''}`).join(' · ');
      const pasos = LR.map(L => ({ n: nomL(L), v: gv(L.v), k: L.k, tip: tipL(L) }))
        .concat([{ n: enPP ? 'ROIC repetible' : 'NOPAT repetible', v: gRep, total: true, color: G.C.s[0] }])
        .concat(NOREP.map(k => ({ n: k, v: gv(causas[k] || 0), k, tip: tipC(k) })))
        .concat([{ n: enPP ? 'ROIC' : 'NOPAT', v: gRep + gNor, total: true },
          { n: enPP ? 'WACC' : 'Costo del capital', v: -gCargo, tip: G.tTip('Costo del capital', [['WACC anual', F.p(wacc)], ['Capital promedio', F.mu(K)], [enPP ? 'En puntos de ROIC' : anual ? 'WACC × capital (12 meses)' : 'WACC × capital ÷ 12 (un mes)', gf(gCargo)]]) },
          { n: enPP ? 'Spread' : anual ? 'EVA' : 'EVA del mes', v: gRep + gNor - gCargo, total: true, color: gRep + gNor - gCargo >= 0 ? G.C.sube : G.C.baja }]);
      const gtit = $('#r-casc').closest('.graf');
      gtit.querySelector('h3').textContent = enPP ? 'Del ROIC repetible al spread, en puntos de ROIC' : (anual ? 'Del NOPAT repetible al EVA, en millones de USD' : 'Del NOPAT del mes al EVA del mes, en millones de USD');
      gtit.querySelector('.sub').textContent = (enPP ? 'Cada barra = NOPAT de la causa ÷ capital promedio (' + F.mu(K) + '); se suman de izquierda a derecha' : 'Cada barra = resultado de la causa después del impuesto (NOPAT); se suman de izquierda a derecha') + '. Tocá una barra para abrirla hasta el comprobante.';
      let pz = gtit.querySelector('.pesos'); if (!pz) { pz = document.createElement('p'); pz.className = 'pesos nota'; pz.style.cssText = 'margin:2px 0 6px;color:#1F4E79'; gtit.querySelector('.sub').after(pz); }
      pz.innerHTML = pesos ? `Peso de cada negocio en la venta total (${F.mu(ventas)}): ${pesos}. Es contexto, no una barra.` : '';
      $('#r-uw').style.display = porcentaje ? '' : 'none';
      const ej_ = LR.find(L => L.cuota != null) || LR[0], est_ = causas['Estructura (TC real de EJ26)'] || 0;
      const sumaPos = LR.filter(L => L.v > 0).reduce((a, L) => a + L.v, 0);
      const mpp = v => F.pp(v * (1 - T) / K).replace('+', '');
      $('#r-como').innerHTML = `<b>Cómo se lee.</b> Todas las barras están en la misma unidad, ${enPP ? '<b>puntos de ROIC</b>' : '<b>millones de USD de NOPAT</b>'}, y se suman de izquierda a derecha: las verdes suman, las rojas restan y las negras son los subtotales. ` +
        `<b>Ejemplo:</b> ${esc(corto2(ej_.n).toLowerCase())} dejó ${F.mu(ej_.v)} antes de impuesto; × (1 − 35 %) = ${F.mu(ej_.v * (1 - T))} de NOPAT${porcentaje ? `; ÷ capital promedio ${F.mu(K)} = ${mpp(ej_.v)} de ROIC` : ''}. ` +
        `<b>Gastos de estructura</b> (${F.mu(-est_)}: personal, plazas, administración, sistemas y amortizaciones, al tipo de cambio real de EJ26) es lo que cuesta operar: se resta de lo que dejan los márgenes, los servicios y las bonificaciones (${F.mu(sumaPos)} entre todos). ` +
        `Lo que queda es el ${enPP ? 'ROIC' : 'NOPAT'} repetible${porcentaje ? ` (${F.mu(rep * K)} ÷ ${F.mu(K)} = ${F.p(rep)})` : ''}. ` +
        (anual ? `<b>Unidad de tiempo:</b> los flujos son de 12 meses y el capital es su promedio de 12 meses, así que el ROIC es <b>anual</b>, la misma unidad que el WACC anual (${F.p(wacc)}); el costo del capital ${enPP ? 'resta ' + F.p(wacc) : 'es WACC × capital = ' + F.mu(wacc * K)}. Lo que sobra o falta es el ${enPP ? 'spread' : 'EVA'}.`
               : `<b>Unidad de tiempo:</b> sólo el mes, sin anualizar: el flujo es de un mes y se le resta un doceavo del costo anual del capital (WACC ${F.p(wacc)} × ${F.mu(K)} ÷ 12 = ${F.mu(wacc * K / 12)}).`) +
        (LR.some(L => L.cuota != null) ? ` Arriba del gráfico, en azul, el peso de cada negocio en la venta total (${F.mu(ventas)}), para ver cuánto representa y cuánto influye.` : '');
      // un mes: además del NOPAT, el ROIC anualizado (NOPAT del mes × 12 ÷ capital del mes) contra el WACC anual, y su spread (30/11/2026)
      const mesAn = !porcentaje && K ? `<div class="kpis" style="margin-top:8px">${kpi('ROIC anualizado', F.p((rep + nor) * 12 / K), 'NOPAT del mes × 12 ÷ capital ' + F.mu(K))}${kpi('ROIC repetible anualizado', F.p(rep * 12 / K), 'NOPAT repetible × 12 ÷ capital')}${kpi('WACC anual', F.p(wacc), 'la misma vara')}${kpi('Spread anualizado', F.pp((rep + nor) * 12 / K - wacc), 'ROIC anualizado − WACC', (rep + nor) * 12 / K >= wacc ? 'ok' : 'no')}${kpi('Spread repetible anualizado', F.pp(rep * 12 / K - wacc), 'sin la macro', rep * 12 / K >= wacc ? 'ok' : 'no')}</div><p class="nota">Un mes × 12 exagera la estacionalidad (campaña, cierres con provisiones): para decidir, mirar los 12 meses.</p>` : '';
      $('#r-kpi').innerHTML = `<div class="kpis">${kpi(porcentaje ? 'ROIC' : 'NOPAT', fu(rep + nor), tit)}${kpi(porcentaje ? 'Repetible' : 'NOPAT repetible', fu(rep), 'depende de DESAB')}${kpi(porcentaje ? 'No repetible' : 'NOPAT de rentas', fu(nor), 'puso la macro')}${kpi('WACC', F.p(wacc), 'todas las fuentes')}${kpi(porcentaje ? 'Spread repetible' : 'EVA repetible', porcentaje ? F.pp(rep - wacc) : F.mu(rep - cargo), porcentaje ? 'EVA repetible: sin la macro' : 'del mes', (rep - cargo) >= 0 ? 'ok' : 'no')}</div>${mesAn}`;
      $('#r-expl').innerHTML = `<p class="lead" style="margin-top:6px"><b>${tit}.</b> ${porcentaje ? `De cada 100 dólares de capital, DESAB genera ${F.n(rep * 100 * 10) / 10 === 0 ? '0' : (rep * 100).toFixed(1).replace('.', ',')} por su operación repetible y ${(nor * 100).toFixed(1).replace('.', ',')} por la macro. El capital cuesta ${(wacc * 100).toFixed(1).replace('.', ',')}.` : `En el mes, la operación repetible dejó ${F.mu(rep)} de NOPAT y la macro ${F.mu(nor)}; el capital costó ${F.mu(cargo)}.`}</p>
        <p class="nota">Capital ${porcentaje ? 'promedio' : 'del mes'} ${F.mu(K)}: deudores + inventario + bienes de uso + un mes de estructura. NOPAT = (resultado + interés implícito de proveedores) × (1 − 35 %). ${modo === 'ej' ? 'Cifras oficiales de Rentabilidad.' : 'Conciliado al centavo con el anual oficial.'}</p>
        <table class="alertas"><thead><tr><th style="text-align:left;font-size:11px">Causa</th><th style="text-align:right;font-size:11px">Resultado</th><th style="text-align:right;font-size:11px">${porcentaje ? 'ROIC' : 'NOPAT'}</th><th style="text-align:right;font-size:11px" title="Venta del negocio ÷ venta total de DESAB; en servicios, sus ingresos contra la venta total">Peso en la venta</th></tr></thead><tbody>${LR.map(L => [L, true]).concat(NOREP.map(k => [{ k, n: k, v: causas[k] || 0 }, false])).map(([L, rp]) => `<tr class="clic" data-k="${esc(L.k)}" style="cursor:pointer"><td>${'<span class="sem" style="background:' + (rp ? G.C.s[0] : G.C.s[3]) + '"></span>'} ${esc(L.n)}</td><td class="${F.signo(L.v)}" style="text-align:right">${F.mu(L.v)}</td><td style="text-align:right">${fu(conv(L.v))}</td><td style="text-align:right;color:#1F4E79;font-style:italic">${L.cuota != null ? F.p(L.cuota) : ''}</td></tr>`).join('')}</tbody></table>
        ${LR.length > REP.length ? `<p class="nota">El margen se abre por negocio y «Servicios y bonificaciones» en sus tres orígenes (Rentabilidad por negocio; la suma da la causa de la empresa al centavo). En azul, el peso de cada negocio en la venta total (${F.mu(ventas)}): mide su representatividad e influencia. Los servicios no se cuentan en la venta; su cifra es su tamaño contra ella.</p>` : '<p class="nota">La apertura por negocio (insumos, combustibles, granos y servicios) existe desde julio de 2022, cuando empieza la venta por factura en el ERP; antes se ve la causa entera.</p>'}`;
      $$('#r-expl tr.clic').forEach(r => r.onclick = () => D.abrir(r.dataset.k, nivelCausa(r.dataset.k, desde, hasta)));
      G.cascada('#r-casc', pasos, { unidad: gu, rot: 35, medida: enPP ? 'NOPAT de cada causa ÷ capital promedio' : 'NOPAT de cada causa', periodo: tit + (anual ? ' (anual)' : ' (un mes)'),
        alClic: p => p.k ? D.abrir(p.k + ' · ' + tit, nivelCausa(p.k, desde, hasta)) : (p.total && fila(hasta) && fila(hasta).causas12 ? D.abrir('ROIC · ' + tit, nivelRoic(hasta)) : null),
        llave: [{ desde: 0, hasta: LR.length - 1, texto: 'Repetible ' + gf(gRep), sub: 'depende de DESAB' }, { desde: LR.length + 1, hasta: LR.length + NOREP.length, texto: 'Macro ' + gf(gNor), sub: 'no se repite' }] });
    };
    // mes a mes: último ejercicio cerrado + ejercicio en curso
    // causas por ejercicio (suma de los meses) o mes a mes, dentro del horizonte elegido
    const pintaCausas = () => {
      // las causas son del mes (no de 12 meses móviles): con «toda la serie» valen desde el primer mes con datos
      const fm = S.serie.meses.filter(x => x.mes && x.mes.causas && x.ym <= S.mes && (S.hor === 'serie' || enHor(x.ym)));
      let G0;
      if (agr === 'anual') {
        const por = {};
        fm.forEach(x => { const e = ej(x.ym); (por[e] = por[e] || []).push(x); });
        G0 = Object.keys(por).sort().map(e => { const xs = por[e], d = xs[0].ym, h = xs[xs.length - 1].ym, parcial = xs.length < 12;
          const sum = f => xs.reduce((a, x) => a + (f(x) || 0), 0), causas = {};
          REP.concat(NOREP).forEach(k => causas[k] = sum(x => x.mes.causas[k]));
          return { t: 'EJ' + String(e).slice(2) + (parcial ? '*' : ''), lbl: F.ej(+e) + (parcial ? ` · ${F.mes(d)} a ${F.mes(h)} (${xs.length} meses)` : ''), d, h, causas,
            nopat: sum(x => x.mes.nopat), nopat_rep: sum(x => x.mes.nopat_rep), cargo: sum(x => x.mes.cargo), eva: sum(x => x.mes.eva), ventas: sum(x => x.mes.ventas), parcial,
            K: sum(x => x.mes.K) / xs.length, n: xs.length };
        });
        while (G0.length > 1 && G0[0].parcial) G0.shift();          // ejercicio inicial incompleto: fuera
      } else {
        G0 = fm.map(x => ({ t: F.mes(x.ym), lbl: F.mesL(x.ym), d: x.ym, h: x.ym, causas: x.mes.causas, nopat: x.mes.nopat, nopat_rep: x.mes.nopat_rep, cargo: x.mes.cargo, eva: x.mes.eva, ventas: x.mes.ventas, K: x.mes.K, n: 1 }));
      }
      const anual = agr === 'anual', hayParcial = G0.some(g => g.parcial);
      $('#r-ctit').textContent = anual ? 'Las causas de cada ejercicio' : 'Las causas de cada mes';
      $('#r-clead').innerHTML = (anual ? 'Resultado de cada ejercicio por causa (suma de sus meses), en M USD.' : 'Resultado de cada mes por causa, en M USD, sin anualizar.') +
        ' Azules: lo repetible, depende de DESAB. Grises: lo que puso la macro. La línea es el EVA del ' + (anual ? 'ejercicio' : 'mes') + ' (NOPAT − WACC × capital).' +
        (hayParcial ? ' <b>*</b> Ejercicio en curso: sólo los meses transcurridos.' : '');
      const sub = (anual ? 'M USD por ejercicio' : 'M USD por mes') + ' · ' + horTxt();
      const subEl = $('#r-mes').closest('.graf').querySelector('.sub'); if (subEl) subEl.textContent = sub; else $('#r-mes').insertAdjacentHTML('beforebegin', `<p class="sub">${sub}</p>`);
      const series = REP.map((k, i) => ({ n: k, d: G0.map(g => g.causas[k]), apilado: true, color: colRep[i] })).concat(NOREP.map((k, i) => ({ n: k, d: G0.map(g => g.causas[k]), apilado: true, color: colNo[i] })));
      series.forEach(sr => sr.tips = G0.map(g => G.tTip(sr.n + ' · ' + g.lbl, [['Resultado de la causa', F.mu(g.causas[sr.n])], ['NOPAT', F.mu(g.nopat)], ['  repetible', F.mu(g.nopat_rep)], ['Cargo por capital', F.mu(g.cargo)], ['EVA', F.mu(g.eva)]], esc(s.explica[sr.n] || '') + ' Tocá para abrirla hasta el comprobante.')));
      const n = G0.length, ancho = n <= 8 ? 46 : n <= 16 ? 30 : n <= 30 ? 16 : 8;
      G.barras('#r-mes', { cats: G0.map(g => g.t), series }, { unidad: 'M', ancho, medida: 'Resultado por causa y EVA', periodo: G0.length ? (G0[0].t.replace('*', '') + ' a ' + G0[n - 1].t.replace('*', '') + ' (' + n + (anual ? ' ejercicios' : ' meses') + ')') : '',
        lineas: [{ n: anual ? 'EVA del ejercicio' : 'EVA del mes', d: G0.map(g => g.eva), color: G.C.real }],
        alClic: (j, si) => { if (si < series.length) { const k = series[si].n, g = G0[j]; D.abrir(k + ' · ' + g.lbl, nivelCausa(k, g.d, g.h)); } } });
      const tot = f => G0.reduce((a, g) => a + (f(g) || 0), 0), vTot = tot(g => g.ventas);
      const pv = tUni === 'pv';
      const cel = (v, vent) => pv ? (vent ? F.p(v / vent) : '–') : F.m(v);          // celda en M USD o en % de la venta de esa columna
      const sumK = (g, ks) => ks.reduce((a, k) => a + (g.causas[k] || 0), 0);
      const kE = 'Estructura (TC real de EJ26)';
      $('#r-tab').innerHTML = `<table class="t"><thead><tr><th>Causa (${pv ? '% de la venta' : 'M USD'})</th>${G0.map(g => `<th title="${esc(g.lbl)}">${g.t}</th>`).join('')}<th>Total</th></tr></thead><tbody>
        <tr class="grupo" style="background:#F2EFE8"><td>Venta (M USD)</td>${G0.map(g => `<td>${F.m(g.ventas)}</td>`).join('')}<td>${F.m(vTot)}</td></tr>
        <tr><td style="font-style:italic">Variación de la venta</td>${G0.map((g, j) => `<td class="${j ? F.signo(g.ventas - G0[j - 1].ventas) : ''}" style="font-style:italic">${j && G0[j - 1].ventas && !g.parcial && !G0[j - 1].parcial ? F.p(g.ventas / G0[j - 1].ventas - 1) : ''}</td>`).join('')}<td></td></tr>
        <tr class="grupo"><td>NOPAT (M USD)</td>${G0.map(g => `<td class="${F.signo(g.nopat)}">${F.m(g.nopat)}</td>`).join('')}<td>${F.m(tot(g => g.nopat))}</td></tr>
        <tr><td style="font-style:italic">NOPAT ÷ venta</td>${G0.map(g => `<td style="font-style:italic">${g.ventas ? F.p(g.nopat / g.ventas) : '–'}</td>`).join('')}<td style="font-style:italic">${vTot ? F.p(tot(g => g.nopat) / vTot) : '–'}</td></tr>
        <tr class="grupo"><td title="Bancos y efectivo + cuenta comitente, saldo al cierre de la columna">Caja disponible al cierre (M USD)</td>${G0.map(g => `<td>${CJ(g.h) != null ? F.m(CJ(g.h)) : '–'}</td>`).join('')}<td>${G0.length && CJ(G0[G0.length - 1].h) != null ? F.m(CJ(G0[G0.length - 1].h)) : '–'}</td></tr>
        <tr><td style="font-style:italic" title="Caja al cierre ÷ venta anual (en las columnas de un mes, la venta del mes × 12)">Caja ÷ venta anual</td>${G0.map(g => `<td style="font-style:italic">${CJ(g.h) != null && g.ventas ? F.p(CJ(g.h) / (g.ventas * 12 / (g.n || 1))) : '–'}</td>`).join('')}<td></td></tr>
        ${anual && EVAR ? `<tr class="grupo"><td title="Margen bruto a reposición (insumos y granos) + servicios y bonificaciones − gastos variables (fletes, IIBB, logística, bonificaciones otorgadas, impuestos y tasas, comisiones, incobrables, sellos, combustibles). Antes de impuesto.">Margen de contribución (M USD)</td>${G0.map(g => `<td>${EV(g) ? F.m(EV(g).contribucion) : '–'}</td>`).join('')}<td></td></tr>
        <tr><td style="font-style:italic">Contribución ÷ venta</td>${G0.map(g => `<td style="font-style:italic">${EV(g) ? F.p(EV(g).margen_contribucion) : '–'}</td>`).join('')}<td></td></tr>
        <tr><td style="font-style:italic">Gastos variables ÷ venta</td>${G0.map(g => `<td style="font-style:italic">${EV(g) ? F.p(EV(g).variables_pct) : '–'}</td>`).join('')}<td></td></tr>
        <tr><td style="font-style:italic" title="Estructura a tipo de cambio real de EJ26 menos los gastos variables">Gastos fijos ÷ venta</td>${G0.map(g => `<td style="font-style:italic">${EV(g) ? F.p(EV(g).fijos_pct) : '–'}</td>`).join('')}<td></td></tr>` : ''}
        <tr><td style="font-style:italic">Estructura ÷ venta</td>${G0.map(g => `<td style="font-style:italic">${g.ventas ? F.p(-(g.causas[kE] || 0) / g.ventas) : '–'}</td>`).join('')}<td style="font-style:italic">${F.p(-tot(g => g.causas[kE]) / vTot)}</td></tr>
        ${[['Repetible', REP], ['No repetible', NOREP]].map(([gr, ks]) => `<tr class="grupo"><td>${gr}</td>${G0.map(g => `<td>${cel(sumK(g, ks), g.ventas)}</td>`).join('')}<td>${cel(tot(g => sumK(g, ks)), vTot)}</td></tr>` +
          ks.map(k => `<tr><td>${esc(k)}</td>${G0.map((g, j) => `<td class="clic ${F.signo(g.causas[k])}" data-k="${esc(k)}" data-j="${j}" style="cursor:pointer">${cel(g.causas[k], g.ventas)}</td>`).join('')}<td>${cel(tot(g => g.causas[k]), vTot)}</td></tr>`).join('')).join('')}
        ${(() => {   // del resultado al EVA (30/11/2026): impuesto, NOPAT, capital, ROIC, WACC y cargo por capital
          const res = g => sumK(g, REP) + sumK(g, NOREP), an = g => 12 / (g.n || 1), Ktot = G0.reduce((a, g) => a + (g.K || 0) * (g.n || 1), 0) / Math.max(G0.reduce((a, g) => a + (g.n || 1), 0), 1);
          const fl = (nom, f, ft, cls, nota) => `<tr class="${cls || ''}"><td${nota ? ` title="${nota}"` : ''}>${nom}</td>${G0.map(g => `<td>${f(g)}</td>`).join('')}<td>${ft}</td></tr>`;
          const nTot = tot(g => g.nopat), cTot = tot(g => g.cargo), meses = G0.reduce((a, g) => a + (g.n || 1), 0);
          return `<tr class="grupo"><td>Del resultado al EVA</td>${G0.map(() => '<td></td>').join('')}<td></td></tr>` +
            fl('Resultado antes de impuesto', g => cel(res(g), g.ventas), cel(tot(res), vTot)) +
            fl('Impuesto (35 %)', g => cel(-res(g) * T, g.ventas), cel(-tot(res) * T, vTot)) +
            fl('<b>NOPAT</b>', g => `<b>${cel(g.nopat, g.ventas)}</b>`, `<b>${cel(nTot, vTot)}</b>`, '', 'NOPAT = resultado × (1 − 35 %)') +
            fl('  NOPAT repetible', g => cel(g.nopat_rep, g.ventas), cel(tot(g => g.nopat_rep), vTot)) +
            fl('<b>Capital promedio</b> (M USD)', g => `<b>${F.m(g.K)}</b>`, `<b>${F.m(Ktot)}</b>`, '', 'Deudores + inventario + bienes de uso + un mes de estructura; promedio de los meses de la columna') +
            fl('Rotación (venta ÷ capital, anual)', g => g.K ? F.x(g.ventas * an(g) / g.K) : '–', Ktot ? F.x(vTot * 12 / meses / Ktot) : '–') +
            fl('Margen NOPAT (NOPAT ÷ venta)', g => g.ventas ? F.p(g.nopat / g.ventas) : '–', vTot ? F.p(nTot / vTot) : '–') +
            fl('<b>ROIC</b> (anual)', g => `<b>${g.K ? F.p(g.nopat * an(g) / g.K) : '–'}</b>`, `<b>${Ktot ? F.p(nTot * 12 / meses / Ktot) : '–'}</b>`, '', 'ROIC = margen NOPAT × rotación = NOPAT anualizado ÷ capital promedio') +
            fl('WACC (anual)', g => g.K ? F.p(g.cargo * an(g) / g.K) : '–', Ktot ? F.p(cTot * 12 / meses / Ktot) : '–') +
            fl('Cargo por capital (WACC × capital)', g => cel(-g.cargo, g.ventas), cel(-cTot, vTot));
        })()}
        <tr class="tot"><td>EVA ${anual ? 'del ejercicio' : 'del mes'}</td>${G0.map(g => `<td class="${F.signo(g.eva)}">${cel(g.eva, g.ventas)}</td>`).join('')}<td>${cel(tot(g => g.eva), vTot)}</td></tr></tbody></table>
        <p class="nota" style="margin-top:6px">${pv ? 'Cada causa dividida por la venta de su columna: se comparan ejercicios de distinto tamaño.' : 'Causas antes de impuesto, en M USD.'} EVA = NOPAT − cargo por capital; ROIC = margen NOPAT × rotación.${hayParcial ? ' En el ejercicio en curso, ROIC, rotación y WACC se anualizan con los meses transcurridos.' : ''} La estructura sobre la venta muestra si el gasto acompaña o no a la venta. <a href="#/porque-roic"><b>Por qué cambia el ROIC repetible de un ejercicio a otro →</b></a></p>`;
      $$('#r-tab td.clic').forEach(td => td.onclick = () => { const g = G0[+td.dataset.j]; D.abrir(td.dataset.k + ' · ' + g.lbl, nivelCausa(td.dataset.k, g.d, g.h)); });
      dibVNC(G0, anual);
      dibMC();
    };
    // ---------------- venta contra NOPAT y caja disponible (pedido de JPR del 02/12/2026): mismo horizonte y agrupación que la tabla
    let CAJA = null, EVAR = null;
    const EV = g => { if (!EVAR) return null; const m = /^EJ(\d{2})(\*?)$/.exec(g.t); return m && !m[2] ? EVAR[2000 + +m[1]] || null : null; };
    const CJ = ym => CAJA && CAJA[ym] ? CAJA[ym].caja : null;
    const dibMC = () => {
      const el = $('#r-mc'); if (!el || !EVAR) return;
      const S = Object.values(EVAR).filter(x => x.ej >= 2013).sort((a, b) => a.ej - b.ej); if (!S.length) return;
      const cs = getComputedStyle(document.documentElement), v = n => cs.getPropertyValue(n).trim();
      const ch0 = echarts.getInstanceByDom(el); if (ch0) ch0.dispose();
      const ch = echarts.init(el, null, { renderer: 'svg' });
      const p = a => a.map(x => +(x * 100).toFixed(2)), u = S[S.length - 1], n = S.length;
      const gEl = el.closest('.graf'), sb = gEl && gEl.querySelector('.sub');
      if (sb) sb.textContent = `% de la venta, EJ${String(S[0].ej).slice(2)} a EJ${String(u.ej).slice(2)} · último ejercicio: contribución ${F.p(u.margen_contribucion)}, variables ${F.p(u.variables_pct)}, fijos ${F.p(u.fijos_pct)} · la línea de puntos es la contribución del ejercicio anterior`;
      const ant = S.map((x, i) => i ? +(S[i - 1].margen_contribucion * 100).toFixed(2) : null);
      ch.setOption({
        animation: false, grid: { left: 48, right: 24, top: 36, bottom: 30 },
        legend: { top: 0, left: 0, itemWidth: 14, textStyle: { fontSize: 11.5, color: v('--tinta') } },
        tooltip: { trigger: 'axis', formatter: ps => { const x = S[ps[0].dataIndex];
          return `<b>EJ${String(x.ej).slice(2)}</b> · venta ${F.mu(x.ventas)}<br>Contribución ${F.mu(x.contribucion)} = ${F.p(x.margen_contribucion)}<br>&nbsp; margen insumos ${F.mu(x.margen_insumos)} + granos ${F.mu(x.margen_granos)} + servicios y bonif. ${F.mu(x.servicios_bonif)} − variables ${F.mu(x.variables)}<br>Gastos fijos ${F.mu(x.fijos)} = ${F.p(x.fijos_pct)}<br>Contribución − fijos + financiación de proveedores ${F.mu(x.financiacion_proveedores)} = ${F.mu(x.repetible_antes_imp)} antes de impuesto`; } },
        xAxis: { type: 'category', data: S.map(x => 'EJ' + String(x.ej).slice(2)), axisTick: { show: false }, axisLabel: { fontSize: 10.5, color: v('--gris') }, axisLine: { lineStyle: { color: v('--gris2') } } },
        yAxis: { type: 'value', axisLabel: { fontSize: 10.5, color: v('--gris'), formatter: '{value} %' }, splitLine: { lineStyle: { color: v('--grilla') } } },
        series: [
          { name: 'Margen de contribución', type: 'line', data: p(S.map(x => x.margen_contribucion)), symbolSize: 6, lineStyle: { width: 2.6, color: v('--c1') }, itemStyle: { color: v('--c1') } },
          { name: 'Gastos fijos', type: 'line', data: p(S.map(x => x.fijos_pct)), symbolSize: 5, lineStyle: { width: 2, color: v('--baja') }, itemStyle: { color: v('--baja') } },
          { name: 'Gastos variables', type: 'line', data: p(S.map(x => x.variables_pct)), symbolSize: 4, lineStyle: { width: 1.6, color: v('--c4') }, itemStyle: { color: v('--c4') } },
          { name: 'Contribución del ejercicio anterior', type: 'line', data: ant, symbol: 'none', lineStyle: { width: 1.2, type: 'dotted', color: v('--c1'), opacity: 0.6 }, itemStyle: { color: v('--c1') } }
        ]
      });
    };
    const dibVNC = (G0, anual) => {
      const el = $('#r-vnc'); if (!el || !G0.length) return;
      const cs = getComputedStyle(document.documentElement), v = n => cs.getPropertyValue(n).trim();
      const cats = G0.map(g => g.t), an = g => 12 / (g.n || 1);
      const compl = G0.filter(g => !g.parcial), a = compl[0] || G0[0], b = compl[compl.length - 1] || G0[G0.length - 1], ca = CJ(a.h), cb = CJ(b.h);
      const enCurso = G0.find(g => g.parcial);
      const unidad = anual ? 'ejercicio' : 'mes';
      $('#r-vnc-t').textContent = `De ${a.t.replace('*', '')} a ${b.t.replace('*', '')} la venta ${b.ventas >= a.ventas ? 'creció' : 'cayó'} ${F.p(Math.abs(b.ventas / a.ventas - 1))}; el NOPAT ${b.nopat >= a.nopat ? 'subió' : 'bajó'} de ${F.mu(a.nopat)} a ${F.mu(b.nopat)}${ca != null && cb != null ? ` y la caja pasó de ${F.mu(ca)} a ${F.mu(cb)}` : ''}`;
      const mx = (compl.length ? compl : G0).reduce((p, g) => g.nopat / (g.ventas || 1) > p.nopat / (p.ventas || 1) ? g : p, (compl.length ? compl : G0)[0]);
      $('#r-vnc-l').innerHTML = `Las barras son la venta de cada ${unidad}; las líneas, el NOPAT (lo que dejó la operación después de impuestos) y la caja disponible al cierre. Las tres series comparten el eje del tiempo para ver cómo se mueven juntas. El mejor margen NOPAT del período fue ${esc(mx.t.replace('*', ''))}: ${F.p(mx.nopat / (mx.ventas || 1))} de la venta.${enCurso ? ` <b>${esc(enCurso.t)}</b> es el ejercicio en curso (${enCurso.n} meses): su barra va más clara y no entra en la comparación.` : ''}`;
      const gEl = el.closest('.graf'), sb = gEl && gEl.querySelector('.sub');
      if (sb) sb.textContent = `M USD por ${unidad} · barras: venta (eje izquierdo) · líneas: NOPAT y caja disponible al cierre (eje derecho) · ${horTxt()}`;
      const ch0 = echarts.getInstanceByDom(el); if (ch0) ch0.dispose();
      if (gEl) gEl.querySelectorAll('.etq-lectura').forEach(q => q.remove());
      const ch = echarts.init(el, null, { renderer: 'svg' });
      const r2 = x => x == null ? null : +x.toFixed(2);
      ch.setOption({
        animation: false, etq: { lectura: false }, grid: { left: 56, right: 56, top: 38, bottom: 34 },
        legend: { top: 0, left: 0, itemWidth: 14, textStyle: { fontSize: 11.5, color: v('--tinta') } },
        tooltip: { trigger: 'axis', formatter: ps => { const g = G0[ps[0].dataIndex], c = CJ(g.h);
          return `<b>${esc(g.lbl)}</b>${g.parcial ? ' · en curso, ' + g.n + ' meses' : ''}<br>Venta ${F.mu(g.ventas)}<br>NOPAT ${F.mu(g.nopat)} = ${F.p(g.nopat / (g.ventas || 1))} de la venta<br>Caja disponible al cierre ${c != null ? F.mu(c) + ' = ' + F.p(c / (g.ventas * an(g) || 1)) + ' de la venta anual' : 'sin dato'}`; } },
        xAxis: { type: 'category', data: cats, axisTick: { show: false }, axisLabel: { fontSize: 10.5, color: v('--gris') }, axisLine: { lineStyle: { color: v('--gris2') } } },
        yAxis: [{ type: 'value', name: 'venta', nameTextStyle: { fontSize: 10.5, color: v('--gris'), align: 'left' }, axisLabel: { fontSize: 10.5, color: v('--gris') }, splitLine: { lineStyle: { color: v('--grilla') } } },
                { type: 'value', name: 'NOPAT y caja', nameTextStyle: { fontSize: 10.5, color: v('--gris'), align: 'right' }, axisLabel: { fontSize: 10.5, color: v('--gris') }, splitLine: { show: false } }],
        series: [
          { name: 'Venta', type: 'bar', data: G0.map(g => ({ value: r2(g.ventas), itemStyle: { color: v('--c7'), opacity: g.parcial ? 0.4 : 1 } })), barWidth: G0.length > 24 ? '70%' : '55%', itemStyle: { color: v('--c7') } },
          { name: 'NOPAT', type: 'line', yAxisIndex: 1, data: G0.map(g => r2(g.nopat)), symbolSize: 6, lineStyle: { width: 2.4, color: v('--c1') }, itemStyle: { color: v('--c1') },
            markLine: { silent: true, symbol: 'none', data: [{ yAxis: 0 }], lineStyle: { color: v('--tinta'), width: 1, type: 'solid' }, label: { show: false } } },
          { name: 'Caja disponible', type: 'line', yAxisIndex: 1, data: G0.map(g => r2(CJ(g.h))), symbolSize: 5, lineStyle: { width: 2, color: v('--c3') }, itemStyle: { color: v('--c3') } }
        ]
      });
    };
    // ---------------- ROIC por unidad de negocio (30/11/2026): ROIC de cada unidad e influencia ponderada por la venta, repetible y no repetible
    const UCOL = { ins: ['#006BA2', '#9CC3DE'], comb: ['#3EBCD2', '#B2E2EB'], gra: ['#379A8B', '#A9D3CB'], serv: ['#5A6E7A', '#BCC5CB'] };
    const UNOM = { ins: 'Insumos', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios' }, UK = ['ins', 'comb', 'gra', 'serv'];
    const columnasU = () => {
      if (!NEG) return [];
      const cols = Object.keys(NEG.ejercicios || {}).sort().map(e => ({ t: 'EJ' + e.slice(2), lbl: F.ej(+e) + ' (jul a jun)', d: (+e - 1) + '-07', h: e + '-06', w: NEG.ejercicios[e] }));
      const V = NEG.ventana;
      if (V && V.m12 && !cols.some(c => c.h === V.ym)) cols.push({ t: '12 m a ' + F.mes(V.ym), lbl: '12 meses a ' + F.mesL(V.ym), d: sumaMes(V.ym, -11), h: V.ym, w: { m12: V.m12, wacc: V.wacc, K_emp: V.K_emp } });
      return cols.filter(c => c.w && c.w.m12 && c.w.m12.unidades);
    };
    const pintaUnidades = () => {
      const C0 = columnasU();
      if (!C0.length) { $('#r-ulead').textContent = 'La apertura por unidad de negocio empieza en EJ23 y no está disponible para este mes.'; return; }
      const vb = c => UK.filter(k => k !== 'serv').reduce((a, k) => a + ((c.w.m12.unidades[k] || {}).ventas || 0), 0);   // venta de bienes de la empresa
      const inf = uMed === 'inf';
      const val = (c, k, parte) => { const x = c.w.m12.unidades[k]; if (!x) return null;
        const n = parte === 'rep' ? x.nopat_rep : x.nopat - x.nopat_rep;
        return inf ? n / vb(c) : (x.K ? n / x.K : null); };
      const series = [];
      UK.forEach(k => ['rep', 'nor'].forEach((pt, i) => series.push({ n: UNOM[k] + (pt === 'rep' ? ' · repetible' : ' · no repetible'), u: k, pt, apilado: true, pila: inf ? 'a' : k, color: UCOL[k][i],
        d: C0.map(c => val(c, k, pt)),
        tips: C0.map(c => { const x = c.w.m12.unidades[k] || {}, v = vb(c), peso = x.ventas / v;
          return G.tTip(UNOM[k] + ' · ' + c.lbl, [['ROIC de la unidad', F.p(x.roic)], ['  repetible', F.p(x.roic_rep)], ['  no repetible', F.p(x.roic_norep)], ['Margen NOPAT (NOPAT ÷ venta)', F.p(x.margen)], ['Rotación (venta ÷ capital)', F.x(x.rotacion)],
            ['Peso en la venta', F.p(peso) + (k === 'serv' ? ' (ingresos, fuera de la venta)' : '')], ['Influencia en el margen de DESAB', F.pp(x.nopat / v)], ['NOPAT', F.mu(x.nopat)], ['Capital', F.mu(x.K)], ['EVA', F.mu(x.eva)]],
            'Influencia = margen NOPAT × peso en la venta = NOPAT ÷ venta de DESAB. Tocá para abrir las causas.'); }) })));
      const lin = inf ? [{ n: 'Margen NOPAT de DESAB', d: C0.map(c => UK.reduce((a, k) => a + ((c.w.m12.unidades[k] || {}).nopat || 0), 0) / vb(c)), color: G.C.tinta }]
        : [{ n: 'WACC', d: C0.map(c => c.w.wacc), color: G.C.roja, punteada: true }];
      $('#r-ulead').innerHTML = inf
        ? '<b>Influencia de cada unidad en el margen NOPAT de DESAB</b> = su margen NOPAT × su peso en la venta (= su NOPAT ÷ la venta de DESAB). Las barras suman el margen de la empresa (la línea). Así se ve cuánto mueve cada unidad, no sólo cuánto rinde.'
        : '<b>ROIC de cada unidad</b> = NOPAT ÷ capital = margen NOPAT × rotación, contra el WACC (línea roja). Una unidad con poco capital (Granos, Combustibles) tiene ROIC extremos con montos chicos: para decidir, mirar también la influencia y el EVA en dólares.';
      G.barras('#r-uni', { cats: C0.map(c => c.t), series }, { unidad: 'p', ancho: inf ? 54 : 18, etiquetas: false, lineas: lin,
        medida: inf ? 'NOPAT de cada unidad ÷ venta de DESAB' : 'NOPAT ÷ capital de cada unidad', periodo: C0[0].t + ' a ' + C0[C0.length - 1].t,
        alClic: (j, si) => { if (si < series.length) detalleUnidad(series[si].u, C0[j]); } });
      detalleUnidad(UK[0], C0[C0.length - 1], true);
    };
    const detalleUnidad = (k, c, inicial) => {
      const x = c.w.m12.unidades[k]; if (!x) return;
      const vb = UK.filter(u => u !== 'serv').reduce((a, u) => a + ((c.w.m12.unidades[u] || {}).ventas || 0), 0);
      const det = $('#r-udet'); if (!det) return;
      const cz = REP.concat(NOREP).filter(q => Math.abs(x.causas[q] || 0) > 0.0005);
      const r = x.raiz || {};
      det.innerHTML = `<div style="border-top:2px solid ${UCOL[k][0]};margin-top:14px;padding-top:10px">
        <div class="sobre" style="color:${UCOL[k][0]}">${esc(UNOM[k])} · ${esc(c.lbl)}</div>
        <h3 style="margin:2px 0 8px">ROIC ${F.p(x.roic)}: margen ${F.p(x.margen)} × rotación ${F.x(x.rotacion)} · EVA ${F.mu(x.eva)}</h3>
        <div class="kpis k6">${kpi('Venta', F.mu(x.ventas), (k === 'serv' ? 'ingresos, fuera de la venta' : F.p(x.ventas / vb) + ' de la venta de DESAB'))}${kpi('NOPAT', F.mu(x.nopat), 'repetible ' + F.mu(x.nopat_rep))}
          ${kpi('Margen NOPAT', F.p(x.margen), 'repetible ' + F.p(x.margen_rep))}${kpi('Capital', F.mu(x.K), 'rotación ' + F.x(x.rotacion))}${kpi('ROIC', F.p(x.roic), 'repetible ' + F.p(x.roic_rep) + ' · WACC ' + F.p(c.w.wacc))}
          ${kpi('Influencia en el margen', F.pp(x.nopat / vb), 'NOPAT ÷ venta de DESAB')}</div>
        <div class="rejilla r2" style="margin-top:10px">
          ${graf('r-ucasc', 'Las causas de ' + UNOM[k], 'NOPAT de cada causa, M USD · tocá una causa para abrir sus cuentas (de toda la empresa)', '', 'alto')}
          <div><h4>De qué está hecho el capital</h4><div class="tabla-env"><table class="t"><thead><tr><th>Componente</th><th>M USD</th><th>Días de venta</th></tr></thead><tbody>
            ${Object.entries(x.capital).map(([q, v]) => `<tr><td class="izq">${{ deudores: 'Deudores', inventario: 'Inventario', bienes_uso: 'Bienes de uso', caja_op: 'Un mes de estructura', pasivos_operativos: 'Proveedores y otros del giro (neto)' }[q] || q}</td><td class="n">${F.mu(v)}</td><td class="n">${x.dias && x.dias[q] != null ? F.d(x.dias[q]) : '–'}</td></tr>`).join('')}
            <tr class="tot"><td class="izq">Capital</td><td class="n">${F.mu(x.K)}</td><td class="n">${F.d(x.K / x.ventas * 365)}</td></tr></tbody></table></div>
            <h4 style="margin-top:12px">Del ERP (montos de la ventana)</h4><div class="tabla-env"><table class="t"><tbody>
            ${[['Venta', r.venta_erp], ['Costo de lo vendido', r.costo_erp], ['Logística de granos (dentro del margen)', r.logistica_granos ? -r.logistica_granos : null], ['Gasto variable', r.variable ? -r.variable : null], ['Fijo propio', r.fijo_propio ? -r.fijo_propio : null], ['Áreas centrales', r.fijo_central ? -r.fijo_central : null], ['Amortizaciones', r.amortizaciones ? -r.amortizaciones : null], ['Bonificaciones de proveedores', r.bonificaciones || null], ['Servicios cobrados', r.servicios_cobrados || null], ['Recupero de fletes', r.recupero_fletes || null], ['Otros recuperos', r.otros_recuperos || null]]
              .filter(z => z[1] != null && Math.abs(z[1]) > 0.0005).map(z => `<tr><td class="izq">${z[0]}</td><td class="n">${F.mu(z[1])}</td></tr>`).join('')}</tbody></table></div></div>
        </div></div>`;
      const pasos = cz.map(q => ({ n: q.replace(' (TC real de EJ26)', '').replace(' a reposición', ''), k: q, v: x.causas[q] * (1 - T),
        tip: G.tTip(q + ' · ' + UNOM[k], [['Resultado', F.mu(x.causas[q])], ['NOPAT', F.mu(x.causas[q] * (1 - T))], ['% de la venta de la unidad', x.ventas ? F.p(x.causas[q] * (1 - T) / x.ventas) : '–']], esc(s.explica[q] || '') + ' Tocá para ver sus cuentas.') }));
      pasos.push({ n: 'NOPAT', v: x.nopat, total: true });
      G.cascada('#r-ucasc', pasos, { unidad: 'M', rot: 30, alClic: p => p.k ? D.abrir(p.k + ' · ' + c.lbl, nivelCausa(p.k, c.d, c.h)) : null });
      if (!inicial) det.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };
    const ponVista = () => { $('#r-ublk').style.display = vista === 'uni' ? '' : 'none'; $('#r-mes').closest('.graf').style.display = vista === 'uni' ? 'none' : '';
      $('#r-ctit').textContent = vista === 'uni' ? 'Las causas de cada ejercicio (tabla)' : (agr === 'anual' ? 'Las causas de cada ejercicio' : 'Las causas de cada mes'); };
    pintaCausas();
    api('/api/pentagono/caja-historia').then(r => { CAJA = (r && r.meses) || {}; pintaCausas(); }).catch(() => { CAJA = {}; });
    api('/api/pentagono/estructura-variable').then(r => { EVAR = {}; ((r && r.serie) || []).forEach(x => EVAR[x.ej] = x); pintaCausas(); }).catch(() => { EVAR = {}; });
    pintaUnidades(); ponVista();
    onSeg('r-vista', v => { vista = v; ponVista(); if (v === 'causa') pintaCausas(); else pintaUnidades(); });
    onSeg('r-um', v => { uMed = v; pintaUnidades(); });
    onSeg('r-agr', v => { agr = v; pintaCausas(); ponVista(); });
    onSeg('r-tu', v => { tUni = v; pintaCausas(); });
    const E = s.ejercicios.filter(x => x.ej >= 2013);
    G.barras('#r-hist', { cats: E.map(x => 'EJ' + String(x.ej).slice(2)), series: [{ n: 'Repetible', d: E.map(x => x.roic_rep), apilado: true, color: G.C.s[0] }, { n: 'No repetible', d: E.map(x => x.roic_norep), apilado: true, color: G.C.s[3] }] },
      { unidad: 'p', lineas: [{ n: 'WACC', d: E.map(x => x.wacc), color: G.C.roja, punteada: true }], alClic: j => { ejSel = E[j].ej; modo = 'ej'; $('#r-ej').value = ejSel; $$('#r-m button').forEach(b => b.classList.toggle('act', b.dataset.v === 'ej')); pinta(); window.scrollTo({ top: 0, behavior: 'smooth' }); } });
    pinta();
    onSeg('r-m', v => { modo = v; pinta(); });
    onSeg('r-u', v => { uni = v; pinta(); });
    $('#r-ej').onchange = () => { ejSel = +$('#r-ej').value; pinta(); };
  }

  // ================================================================== 3b · ROIC POR NEGOCIO: CAUSA → MARGEN × ROTACIÓN → CAUSA RAÍZ → PALANCAS
  async function vNegocios(app) {
    const R = await cache('neg:' + S.mes, () => api('/api/pentagono/negocios?mes=' + S.mes));
    const T = R.t, REP = R.rep, NOREP = R.norep, UN = R.unidades.map(u => u.id), UNOM = Object.fromEntries(R.unidades.map(u => [u.id, u.nombre]));
    const RUB = R.rubros.map(r => r.id), RNOM = Object.fromEntries(R.rubros.map(r => [r.id, r.nombre]));
    const COLU = { ins: G.C.s[0], comb: '#B07A2A', gra: G.C.s[2], serv: G.C.s[3] };
    const CK = { 'Margen insumos a reposición': 'Margen a reposición', 'Margen granos': 'Margen granos', 'Servicios y bonificaciones': 'Servicios y bonificaciones', 'Estructura (TC real de EJ26)': 'Estructura', 'Financiación de proveedores': 'Financiación de proveedores' };
    const cn = k => CK[k] || k;
    const DN = { deudores: 'Crédito a clientes', inventario: 'Stock', bienes_uso: 'Bienes de uso', caja_op: 'Caja operativa' };
    const ejs = Object.keys(R.ejercicios).map(Number).sort();
    let modo = '12m', ejSel = ejs[ejs.length - 1], uSel = (S.uni && S.uni !== 'cons') ? S.uni : (leer('neg-u') || 'ins'), vista = 'emp', puntos = 'unidades';
    const FU = 'Fuente: pentágono (serie.json) repartido por negocio con la foto de lo real del ERP (resultados por familia, deudores por plaza, cuadro de bienes de uso). Σ negocios = DESAB, causa por causa.';
    const per = () => modo === 'ej' ? F.ej(ejSel) : modo === 'mes' ? F.mesL(R.mes) : '12 meses a ' + F.mesL(R.mes);
    const datos = () => {
      if (modo === 'ej') { const e = R.ejercicios[ejSel]; return { W: e.m12, wacc: e.wacc, plazas: e.plazas, rango: [`${ejSel - 1}-07`, `${ejSel}-06`], emp: e }; }
      const v = R.ventana;
      return { W: modo === 'mes' ? v.mes : v.m12, W12: v.m12, wacc: v.wacc, plazas: v.plazas, rango: modo === 'mes' ? [v.ym, v.ym] : [sumaMes(v.ym, -11), v.ym], emp: v };
    };
    app.innerHTML = `${encab('Rentabilidad · ' + F.mesL(R.mes), 'ROIC por negocio: de la causa a la raíz', 'El ROIC repetible y el no repetible de DESAB, abiertos en sus cuatro negocios —Insumos agrícolas, Combustibles, Granos y Servicios—. Cada causa se abre en margen y rotación y baja a su causa raíz (rubro, plaza, área, días). Al final, qué modificar para crear valor sin subir los precios de venta.')}
      ${provisorio()}
      <div class="ctrl">Período ${seg('n-m', [['12m', '12 meses a ' + F.mes(R.mes)], ['mes', 'Sólo ' + F.mes(R.mes)], ['ej', 'Ejercicio']], modo)}
        <select id="n-ej" style="display:none">${ejs.map(e => `<option value="${e}" ${e === ejSel ? 'selected' : ''}>${F.ej(e)}</option>`).join('')}</select>
        <a class="nota" href="#/roic" style="margin-left:auto">← ROIC repetible de DESAB</a></div>
      <div id="n-kpi"></div>
      <div class="rejilla r12" style="margin-top:14px"><div id="n-lead"></div>
        ${graf('n-casc', 'Del ROIC repetible al spread, negocio por negocio', 'Aporte de cada negocio al ROIC de DESAB (pp); tocá un escalón para abrir ese negocio', FU, 'xalto')}</div>
      <div class="regla-roja"></div><div class="sobre">1 · Causas por negocio</div><h2 class="tit2" style="margin-top:0">Cada causa del ROIC, en cada negocio</h2>
      <div class="ctrl">Ver ${seg('n-v', [['emp', 'Aporte al ROIC de DESAB (pp)'], ['propio', 'ROIC de cada negocio'], ['musd', 'M USD antes de impuesto']], vista)}<span class="nota">Verde: EVA positivo; rojo: EVA negativo. Tocá una celda para ver las cuentas y los asientos de la causa.</span></div>
      <div class="tabla-env" id="n-mat"></div>
      <div class="regla-roja"></div><div class="sobre">2 · Margen × rotación</div><h2 class="tit2" style="margin-top:0">ROIC = margen × rotación, contra la curva del WACC</h2>
      <p class="lead" id="n-mr-lead"></p>
      <div class="rejilla r2">${graf('n-iso', 'Dónde está cada negocio', 'Margen repetible (NOPAT ÷ ventas) contra rotación (ventas ÷ capital), escala logarítmica. Arriba de la curva el ROIC repetible supera al WACC.', FU, 'xalto')}
        <div style="min-width:0"><div class="ctrl">Puntos ${seg('n-pt', [['unidades', 'Negocios'], ['rubros', 'Rubros de insumos'], ['plazas', 'Plazas']], puntos)}</div><div class="tabla-env" id="n-mrt"></div></div></div>
      <div class="regla-roja"></div><div class="sobre">3 · Causa raíz</div><h2 class="tit2" style="margin-top:0" id="n-u-tit">El negocio por dentro</h2>
      <div class="ctrl">Negocio ${seg('n-u', R.unidades.map(u => [u.id, u.nombre]), uSel)}</div>
      <p class="lead" id="n-u-lead"></p>
      <div class="rejilla r2">${graf('n-um', 'Margen: cada causa en % de la venta', 'Antes de impuesto; termina en el margen repetible y su rotación', FU, 'alto')}${graf('n-ud', 'Rotación: días de venta inmovilizados', 'Hoy contra el cuartil favorable de la propia historia (12 meses móviles desde jun-23)', FU, 'alto', ley([['Hoy', G.C.real], ['Meta: lo que el negocio ya logró', '#fff', 'cont']]))}</div>
      <h3 style="margin-top:18px">Árbol de causas: del ROIC a la causa fundamental</h3>
      <p class="nota">Cada rama dice cuánto ROIC repetible del negocio falta (o sobra) contra lo que el propio negocio ya logró en uno de cada cuatro períodos. La rama más larga es la causa fundamental.</p>
      <div id="n-arbol" class="arbol"></div>
      <div id="n-raiz"></div>
      <div class="regla-roja"></div><div class="sobre">4 · Crear valor sin subir precios</div><h2 class="tit2" style="margin-top:0">Qué modificar para agregar valor</h2>
      <p class="lead">Restricción de la Dirección: <b>el precio de venta no se toca</b> (perderíamos mercado). Todas las palancas actúan sobre el costo de compra, la mezcla, las bonificaciones, el gasto, el volumen con la misma estructura y el capital. Base: 12 meses a ${F.mesL(R.mes)}${modo === 'ej' ? '' : ''}. Mové las palancas: el ROIC repetible y el EVA se recalculan por negocio.</p>
      <div class="palancas" id="n-pal"></div>
      <div class="rejilla r2">${graf('n-pg', 'ROIC repetible de DESAB con las palancas', 'pp; cada escalón es una palanca (efecto acumulado, en el orden de la lista)', 'Supuestos: cada palanca actúa sobre la base de 12 meses sin efectos cruzados de mercado; el precio de venta queda fijo.', 'alto')}<div class="tabla-env" id="n-pu"></div></div>
      <h3 style="margin-top:18px">Alternativas, ordenadas por el valor que crean</h3><div class="tabla-env" id="n-alt"></div>
      <div class="regla-roja"></div><div class="sobre">5 · Historia</div><h2 class="tit2" style="margin-top:0">ROIC repetible de cada negocio, 12 meses móviles</h2>
      ${graf('n-h', '', 'pp; contra el WACC de DESAB. En Granos el capital es mínimo y el ROIC exagera: mirar también su EVA.', FU, 'alto')}
      ${graf('n-he', 'EVA repetible por negocio', 'M USD de 12 meses móviles', FU, 'alto')}
      <details class="nota" style="margin-top:14px"><summary>Método y supuestos</summary><pre style="white-space:pre-wrap;font-size:12px">${esc(R.metodo)}</pre></details>`;

    const pct = v => v == null ? '–' : F.p(v);
    const celda = (v, fm, esc0) => `<td class="${v == null ? '' : v >= 0 ? 'pos' : 'neg'}" style="background:${v == null || !isFinite(v) ? 'transparent' : v >= 0 ? `rgba(43,138,62,${Math.min(.32, Math.abs(v) * esc0)})` : `rgba(200,16,46,${Math.min(.32, Math.abs(v) * esc0)})`}">${fm(v)}</td>`;

    const pinta = () => {
      $('#n-ej').style.display = modo === 'ej' ? '' : 'none';
      const { W, wacc, plazas, rango, emp } = datos(), U = W.unidades;
      const KE = UN.reduce((a, u) => a + U[u].K, 0), n12 = modo === 'mes' ? 12 : 1;
      const apE = (x) => x * (1 - T) * n12 / KE;                            // aporte al ROIC de DESAB
      const repE = UN.reduce((a, u) => a + apE(U[u].rep), 0), norE = UN.reduce((a, u) => a + apE(U[u].norep), 0);
      // KPIs
      $('#n-kpi').innerHTML = `<div class="kpis">${UN.map(u => { const x = U[u];
        return kpi(UNOM[u], pct(x.roic_rep), `no repetible ${pct(x.roic_norep)} · spread ${F.pp(x.roic_rep - wacc)} · EVA rep ${F.mu(x.eva_rep)}`, x.roic_rep >= wacc ? 'ok' : 'no', '', 'ROIC repetible del negocio = NOPAT repetible ÷ su capital. Capital ' + F.mu(x.K)); }).join('')}
        ${kpi('DESAB', pct(repE), `no repetible ${pct(norE)} · WACC ${pct(wacc)} · spread ${F.pp(repE - wacc)}`, repE >= wacc ? 'ok' : 'no')}</div>`;
      // lectura
      const orden = UN.slice().sort((a, b) => U[b].eva_rep - U[a].eva_rep);
      const crea = orden.filter(u => U[u].eva_rep >= 0), dest = orden.filter(u => U[u].eva_rep < 0);
      $('#n-lead').innerHTML = `<p class="lead" style="margin-top:6px"><b>${per()}.</b> De los ${F.p(repE).replace(' %', '')} puntos de ROIC repetible de DESAB, ${UN.map(u => `<b>${UNOM[u]}</b> aporta ${F.pp(apE(U[u].rep))}`).join(', ')}. ${crea.length ? 'Crean valor repetible: ' + crea.map(u => UNOM[u] + ' (' + F.mu(U[u].eva_rep) + ')').join(', ') + '.' : 'Ningún negocio crea valor repetible.'} ${dest.length ? 'Con EVA negativo: ' + dest.map(u => UNOM[u] + ' (' + F.mu(U[u].eva_rep) + ')').join(', ') + '.' : ''}</p>
        <table class="alertas"><tbody>${UN.map(u => `<tr class="clic" data-u="${u}" style="cursor:pointer"><td><span class="sem" style="background:${COLU[u]}"></span> ${UNOM[u]}</td><td style="text-align:right">${F.mu(U[u].ventas)}</td><td style="text-align:right">capital ${F.mu(U[u].K)}</td><td style="text-align:right" class="${F.signo(U[u].eva_rep)}">EVA rep ${F.mu(U[u].eva_rep)}</td></tr>`).join('')}</tbody></table>
        <p class="nota">Ventas de cada negocio en USD; Servicios con sus ingresos (DESAB no los cuenta en ventas). Capital = deudores + stock + bienes de uso + un mes de estructura, repartido por negocio. NOPAT a la tasa de 35 %.</p>`;
      $$('#n-lead tr.clic').forEach(r => r.onclick = () => elegirU(r.dataset.u));
      // cascada
      const CORTO = { ins: 'Insumos', comb: 'Combustibles', gra: 'Granos', serv: 'Servicios' };
      const pasos = UN.map(u => ({ n: CORTO[u], v: apE(U[u].rep), u, tip: G.tTip(UNOM[u] + ' · repetible', [['NOPAT repetible', F.mu(U[u].nopat_rep)], ['÷ capital de DESAB', F.mu(KE)], ['= aporte al ROIC', F.pp(apE(U[u].rep))], ['ROIC repetible propio', pct(U[u].roic_rep)]], 'Tocá para abrir el negocio.') }))
        .concat([{ n: 'ROIC repetible', v: repE, total: true }])
        .concat(UN.map(u => ({ n: CORTO[u] + ' ', v: apE(U[u].norep), u, tip: G.tTip(UNOM[u] + ' · no repetible', NOREP.map(k => [k, F.pp(apE(U[u].causas[k]))])) })))
        .concat([{ n: 'ROIC', v: repE + norE, total: true }, { n: 'WACC', v: -wacc }, { n: 'Spread', v: repE + norE - wacc, total: true }]);
      G.cascada('#n-casc', pasos, { unidad: 'p', rot: 35, alClic: p => p.u && elegirU(p.u, true),
        llave: [{ desde: 0, hasta: UN.length - 1, texto: 'Repetible ' + F.p(repE), sub: 'depende de DESAB' }, { desde: UN.length + 1, hasta: 2 * UN.length, texto: 'Macro ' + F.p(norE), sub: 'no se repite' }] });
      // matriz causa × negocio
      const val = (u, k) => vista === 'emp' ? apE(U[u].causas[k]) : vista === 'propio' ? U[u].causas[k] * (1 - T) * n12 / U[u].K : U[u].causas[k];
      const valE = k => vista === 'musd' ? UN.reduce((a, u) => a + U[u].causas[k], 0) : UN.reduce((a, u) => a + apE(U[u].causas[k]), 0);
      const fm = vista === 'musd' ? F.m : F.pp, e0 = vista === 'musd' ? .05 : vista === 'propio' ? .6 : 4;
      const tot = (u, ks) => vista === 'musd' ? ks.reduce((a, k) => a + U[u].causas[k], 0) : ks.reduce((a, k) => a + val(u, k), 0);
      $('#n-mat').innerHTML = `<table class="t"><thead><tr><th>Causa</th>${UN.map(u => `<th>${UNOM[u]}</th>`).join('')}<th>DESAB</th></tr></thead><tbody>
        ${[['Repetible', REP], ['No repetible', NOREP]].map(([g, ks]) => `<tr class="grupo"><td>${g}</td>${UN.map(u => `<td>${fm(tot(u, ks))}</td>`).join('')}<td>${fm(ks.reduce((a, k) => a + valE(k), 0))}</td></tr>` +
          ks.map(k => `<tr><td class="izq" title="${esc(R.explica[k] || '')}">${esc(k)}</td>${UN.map(u => celda(val(u, k), fm, e0).replace('<td class="', `<td data-k="${esc(k)}" data-u="${u}" class="clic `)).join('')}${celda(valE(k), fm, e0)}</tr>`).join('')).join('')}
        ${vista !== 'musd' ? `<tr class="tot"><td>WACC</td>${UN.map(u => `<td>${vista === 'propio' ? F.p(wacc) : F.pp(-wacc * U[u].K / KE)}</td>`).join('')}<td>${F.pp(-wacc)}</td></tr>
        <tr class="tot"><td>Spread repetible</td>${UN.map(u => celda(vista === 'propio' ? U[u].roic_rep - wacc : apE(U[u].rep) - wacc * U[u].K / KE, F.pp, e0)).join('')}${celda(repE - wacc, F.pp, e0)}</tr>` : ''}</tbody></table>
        <p class="nota">${vista === 'emp' ? 'Aporte = resultado de la causa en el negocio × (1 − t) ÷ capital de DESAB: la fila suma el ROIC de DESAB. El WACC de cada negocio es su capital ÷ el de DESAB × WACC.' : vista === 'propio' ? 'ROIC propio = resultado de la causa × (1 − t) ÷ capital del negocio.' : 'Resultado de cada causa antes de impuesto, en millones de USD.'}</p>`;
      $$('#n-mat td[data-k]').forEach(td => td.onclick = () => D.abrir(td.dataset.k + ' · ' + UNOM[td.dataset.u] + ' · ' + per(), nivelCausa(td.dataset.k, rango[0], rango[1])));
      pintaMR(W, wacc, plazas); pintaU(W, wacc, plazas); pintaPal(); pintaHist();
    };

    // ---- margen × rotación
    const pintaMR = (W, wacc, plazas) => {
      const U = W.unidades;
      let P;
      if (puntos === 'rubros') P = RUB.map(r => ({ n: RNOM[r], x: W.rubros[r].rotacion, y: W.rubros[r].margen_rep, K: W.rubros[r].K, roic: W.rubros[r].roic_rep, eva: W.rubros[r].eva_rep, color: G.C.s[0], d: W.rubros[r].dias }));
      else if (puntos === 'plazas') P = (plazas || []).filter(p => p.rotacion > 0 && p.ventas > 0.2).map(p => ({ n: p.plaza, x: p.rotacion, y: p.margen_rep, K: p.K, roic: p.roic_rep, eva: p.eva_rep, color: G.C.s[0], d: { deudores: p.dias_cobro } }));
      else P = UN.map(u => ({ n: UNOM[u], x: U[u].rotacion, y: U[u].margen_rep, K: U[u].K, roic: U[u].roic_rep, eva: U[u].eva_rep, color: COLU[u], d: U[u].dias, u }));
      P = P.filter(p => p.x > 0 && p.y != null && isFinite(p.x));
      const xs = P.map(p => p.x), ys = P.map(p => p.y);
      const xmin = Math.max(0.2, Math.min(...xs) / 1.6), xmax = Math.max(...xs) * 1.6;
      const ymin = Math.max(Math.min(0, ...ys), -0.06) - 0.01, ymax = Math.max(...ys, wacc / Math.min(...xs) * 1.15) + 0.008;
      P.forEach(p => { p.yp = p.y; if (p.y < ymin) { p.yp = ymin + 0.002; p.fuera = true; } });
      const curva = []; for (let i = 0; i <= 60; i++) { const x = xmin * Math.pow(xmax / xmin, i / 60), y = wacc / x; if (y <= ymax * 1.05) curva.push([x, y]); }
      const Kmax = Math.max(...P.map(p => p.K));
      const c = G.montar('#n-iso');
      c.setOption({ animation: false, grid: { left: 8, right: 60, top: 18, bottom: 40, containLabel: true },
        xAxis: { type: 'log', min: xmin, max: xmax, name: 'rotación (veces por año)', nameLocation: 'middle', nameGap: 26, nameTextStyle: { color: G.C.gris, fontSize: 11 }, axisLabel: { color: G.C.gris, fontSize: 11, formatter: v => F.x(v) }, splitLine: { lineStyle: { color: G.C.grilla } } },
        yAxis: { type: 'value', min: ymin, max: ymax, position: 'right', axisLabel: { color: G.C.gris, fontSize: 11, formatter: v => F.p(v) }, splitLine: { lineStyle: { color: G.C.grilla } } },
        tooltip: { trigger: 'item', confine: true, backgroundColor: '#fff', borderColor: G.C.tinta, borderWidth: 1, extraCssText: 'border-radius:0;max-width:340px;white-space:normal',
          formatter: x => x.data && x.data.p ? G.tTip(x.data.p.n, [['Margen repetible', F.p2 ? F.p2(x.data.p.y) : F.p(x.data.p.y)], ['× rotación', F.x(x.data.p.x)], ['= ROIC repetible', pct(x.data.p.roic)], ['Margen que iguala el WACC', F.p(wacc / x.data.p.x)], ['Capital', F.mu(x.data.p.K)], ['EVA repetible', F.mu(x.data.p.eva)], ...(x.data.p.d && x.data.p.d.deudores != null ? [['Días de crédito', F.d(x.data.p.d.deudores)]] : [])],
            x.data.p.y >= wacc / x.data.p.x ? 'Sobre la curva: crea valor repetible.' : `Debajo de la curva: le faltan ${F.pp(wacc / x.data.p.x - x.data.p.y)} de margen o ${F.x(wacc / x.data.p.y - x.data.p.x)} de rotación.`) : 'ROIC = WACC (' + F.p(wacc) + ')' },
        series: [{ type: 'line', data: curva, showSymbol: false, lineStyle: { color: G.C.roja, type: 'dashed', width: 1.4 }, areaStyle: { color: 'rgba(200,16,46,.05)', origin: 'start' }, z: 1, silent: false },
          { type: 'scatter', z: 4, data: P.map(p => ({ value: [p.x, p.yp], p, symbolSize: 10 + 34 * Math.sqrt(Math.max(p.K, 0) / Kmax), itemStyle: { color: p.color, opacity: .85, borderColor: '#fff', borderWidth: 1.5 },
            label: { show: true, position: 'right', fontSize: 11, color: G.C.tinta, formatter: x => x.data.p.n + (x.data.p.fuera ? ' (' + F.p(x.data.p.y) + ', fuera de escala)' : '') } })), labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' } },
          { type: 'line', data: [], markLine: { silent: true, symbol: 'none', lineStyle: { color: G.C.tinta, width: 1 }, label: { show: false }, data: [{ yAxis: 0 }] } }] });
      c.on('click', x => x.data && x.data.p && x.data.p.u && elegirU(x.data.p.u, true));
      G.marco(c.getDom(), { items: [{ n: 'ROIC = WACC', c: G.C.roja, k: 'lin dash' }], medida: 'Margen repetible contra rotación; el tamaño es el capital', unidad: 'p', periodo: per() });
      const filas = puntos === 'unidades' ? UN.map(u => [UNOM[u], U[u]]) : puntos === 'rubros' ? RUB.map(r => [RNOM[r], W.rubros[r]]) : (plazas || []).filter(p => p.ventas > 0.2).map(p => [p.plaza, Object.assign({}, p, { dias: { deudores: p.dias_cobro } })]);
      $('#n-mrt').innerHTML = `<table class="t"><thead><tr><th>${puntos === 'plazas' ? 'Plaza' : puntos === 'rubros' ? 'Rubro' : 'Negocio'}</th><th title="NOPAT repetible ÷ ventas">Margen rep.</th><th title="ventas ÷ capital">Rotación</th><th>ROIC rep.</th><th title="WACC ÷ rotación">Margen que iguala el WACC</th><th>Días de crédito</th>${puntos !== 'plazas' ? '<th>Días de stock</th><th>Días de bienes de uso</th>' : ''}<th>EVA rep.</th></tr></thead><tbody>
        ${filas.map(([nm, x]) => `<tr><td class="izq">${esc(nm)}</td><td>${F.p(x.margen_rep)}</td><td>${F.x(x.rotacion)}</td><td class="${x.roic_rep >= wacc ? 'pos' : 'neg'}">${pct(x.roic_rep)}</td><td>${x.rotacion ? F.p(wacc / x.rotacion) : '–'}</td><td>${F.d(x.dias && x.dias.deudores)}</td>${puntos !== 'plazas' ? `<td>${F.d(x.dias.inventario)}</td><td>${F.d(x.dias.bienes_uso)}</td>` : ''}<td class="${F.signo(x.eva_rep)}">${F.mu(x.eva_rep)}</td></tr>`).join('')}</tbody></table>
        ${puntos === 'plazas' ? '<p class="nota">Cada plaza con su margen contable, su gasto fijo propio y sus deudores; tenencia, bonificaciones, estructura central, stock y bienes de uso de Insumos por su venta o su costo. Σ plazas = Insumos.</p>' : ''}`;
      const ins = U.ins;
      $('#n-mr-lead').innerHTML = `El ROIC repetible de un negocio es su margen (NOPAT ÷ ventas) por su rotación (ventas ÷ capital). Con el WACC de ${F.p(wacc)}, Insumos necesita ${F.p(wacc / ins.rotacion)} de margen con su rotación de ${F.x(ins.rotacion)} y tiene ${F.p(ins.margen_rep)}; Combustibles y Granos rotan mucho más, pero su margen repetible ${['comb', 'gra'].every(u => U[u].margen_rep < 0) ? 'es negativo: queda debajo de la estructura que consumen' : 'es chico'}.`;
    };

    // ---- negocio por dentro: margen, días, árbol y raíz
    const meta = u => R.metas[u];
    // brecha de cada rama contra el cuartil favorable propio, medida en EVA anual (USD): margen → Δmargen × ventas;
    // días → WACC × capital que se libera. Así se comparan margen y rotación con cualquier signo del margen.
    const gapsDe = (x, m, wacc) => {
      const va = x.ventas * (modo === 'mes' ? 12 : 1), g = [];
      REP.forEach(k => { if (k === 'Financiación de proveedores' || m.margen_causa[k] == null || x.margen_causa[k] == null) return; if (Math.abs(x.causas[k]) < 1e-6 && Math.abs(m.margen_causa[k]) < 1e-6) return;
        const dm = m.margen_causa[k] - x.margen_causa[k];
        g.push({ tipo: 'margen', k, hoy: x.margen_causa[k], meta: m.margen_causa[k], eva: dm * va, pp: dm * x.rotacion }); });
      Object.keys(DN).forEach(k => { if (m.dias[k] == null || x.dias[k] == null) return; const dK = (x.dias[k] - m.dias[k]) / 365 * va;
        g.push({ tipo: 'dias', k, hoy: x.dias[k], meta: m.dias[k], eva: wacc * dK, dK, pp: x.K - dK > 0 ? x.nopat_rep * (modo === 'mes' ? 12 : 1) / (x.K - dK) - x.roic_rep : 0 }); });
      return g.sort((a, b) => b.eva - a.eva);
    };
    const pintaU = (W, wacc, plazas) => {
      const u = uSel, x = W.unidades[u], m = meta(u), rz = x.raiz;
      $('#n-u-tit').textContent = UNOM[u] + ' por dentro';
      // margen por causa
      const ks = REP.filter(k => Math.abs(x.causas[k]) > 1e-6);
      G.cascada('#n-um', ks.map(k => ({ n: cn(k), v: x.causas[k] / x.ventas, k, tip: G.tTip(cn(k), [['Resultado', F.mu(x.causas[k])], ['% de la venta', F.p(x.causas[k] / x.ventas)], ['Cuartil favorable propio', m.margen_causa[k] != null ? F.p(m.margen_causa[k] / (1 - T)) : '–']], esc(R.explica[k] || '')) }))
        .concat([{ n: 'Margen rep. antes de imp.', v: x.rep / x.ventas, total: true, color: x.rep >= 0 ? G.C.s[0] : G.C.baja }, { n: 'Impuesto', v: -x.rep / x.ventas * T }, { n: 'Margen repetible', v: x.margen_rep, total: true, color: x.margen_rep >= 0 ? G.C.sube : G.C.baja, tip: G.tTip('Margen repetible', [['NOPAT ÷ ventas', F.p(x.margen_rep)], ['× rotación', F.x(x.rotacion)], ['= ROIC repetible', pct(x.roic_rep)]]) }]),
        { unidad: 'p', rot: 30, alClic: p => p.k && D.abrir(p.k, nivelCausa(p.k, datos().rango[0], datos().rango[1])) });
      // días
      const dk = Object.keys(DN);
      G.barras('#n-ud', { cats: dk.map(k => DN[k]), series: [{ n: 'Hoy', d: dk.map(k => x.dias[k]), tipo: 'real', tips: dk.map(k => G.tTip(DN[k], [['Hoy', F.d(x.dias[k])], ['Meta (cuartil favorable)', F.d(m.dias[k])], ['Capital', F.mu(x.capital[k])], ['Un día de venta', F.mu(x.ventas / 365 * (modo === 'mes' ? 12 : 1))]])) }, { n: 'Meta', d: dk.map(k => m.dias[k]), tipo: 'ppto' }] }, { unidad: 'd', ancho: 34 });
      // árbol
      const gaps = gapsDe(x, m, wacc), raiz = gaps[0];
      const txt = g => raizTxt(u, g, x, W, plazas, wacc);
      const fila = g => `<li class="${g === raiz && g.eva > 0.005 ? 'fund' : ''}"><span class="ar-n">${g.tipo === 'margen' ? cn(g.k) : DN[g.k]}</span>
        <span class="ar-v">hoy ${g.tipo === 'margen' ? F.p(g.hoy / (1 - T)) : F.d(g.hoy)} · meta ${g.tipo === 'margen' ? F.p(g.meta / (1 - T)) : F.d(g.meta)}</span>
        <span class="ar-g ${g.eva > 0 ? 'neg' : 'pos'}" title="${g.tipo === 'margen' ? 'Δmargen × ventas' : 'WACC × capital que se libera (' + F.mu(g.dK) + ')'}">${g.eva > 0.005 ? 'vale ' + F.mu(g.eva) + ' de EVA' + (g.tipo === 'margen' || x.margen_rep > 0 ? ' · ' + F.pp(g.pp) + ' de ROIC' : '') : g.eva < -0.005 ? 'mejor que la meta' : 'en la meta'}</span>
        <div class="ar-t">${txt(g)}</div></li>`;
      $('#n-arbol').innerHTML = `<div class="ar-raiz"><b>ROIC repetible ${pct(x.roic_rep)}</b> = margen ${F.p(x.margen_rep)} × rotación ${F.x(x.rotacion)} · WACC ${F.p(wacc)} · spread ${F.pp(x.roic_rep - wacc)}</div>
        <div class="ar-ramas"><div><h4>Margen (${F.p(x.margen_rep)})</h4><ul>${gaps.filter(g => g.tipo === 'margen').map(fila).join('')}${x.causas['Financiación de proveedores'] ? `<li><span class="ar-n">Financiación de proveedores</span><span class="ar-v">${F.p(x.causas['Financiación de proveedores'] / x.ventas)} de la venta</span><div class="ar-t">El interés que el proveedor cobra dentro del precio se suma al NOPAT y se cobra en el WACC: no mueve el ROIC. Se mejora pagando contado cuando la tasa implícita supera la del banco.</div></li>` : ''}</ul></div>
        <div><h4>Rotación (${F.x(x.rotacion)} · ${F.d(Object.values(x.dias).reduce((a, b) => a + (b || 0), 0))} de capital)</h4><ul>${gaps.filter(g => g.tipo === 'dias').map(fila).join('')}</ul></div></div>
        ${raiz && raiz.eva > 0.005 && x.eva_rep * (modo === 'mes' ? 12 : 1) + gaps.filter(g => g.eva > 0).reduce((a, g) => a + g.eva, 0) >= 0 ? `<p class="lead" style="margin-top:10px"><b>Causa fundamental de ${UNOM[u]}:</b> ${raiz.tipo === 'margen' ? cn(raiz.k).toLowerCase() : DN[raiz.k].toLowerCase()} (vale ${F.mu(raiz.eva)} de EVA por año) — ${txt(raiz)}</p>` : ''}
        ${(() => {
          const ef = modo === 'mes' ? 12 : 1, evaA = x.eva_rep * ef, cierre = gaps.filter(g => g.eva > 0).reduce((a, g) => a + g.eva, 0);
          if (evaA + cierre >= 0) return '';
          const falta = -(evaA + cierre), pre = falta / (1 - T);
          const comp = [['gasto variable (fletes, IIBB, comisiones)', rz.variable], ['fijo propio', rz.fijo_propio], ['estructura central asignada', rz.fijo_central], ['amortizaciones', rz.amortizaciones]].map(z => [z[0], z[1] * ef]).sort((a, b) => b[1] - a[1]);
          const est = comp.reduce((a, z) => a + z[1], 0);
          return `<p class="lead" style="margin-top:10px"><b>Causa fundamental de ${UNOM[u]}: la estructura no está a escala del margen.</b> Aun repitiendo su mejor historia le faltan ${F.mu(falta)} de NOPAT por año (${F.mu(pre)} antes de impuesto) para cubrir el WACC: ${F.p(pre / Math.max(est, 1e-9))} de su estructura de ${F.mu(est)} (${comp.map(z => `${z[0]} ${F.mu(z[1])}`).join(', ')}). ${u === 'serv' ? `El origen está en los fletes: se pagan ${F.mu(rz.variable * ef)} para cobrar ${F.mu(rz.servicios_cobrados * ef)}.` : u === 'comb' ? `Con un margen contable de ${F.p((rz.venta_erp + rz.costo_erp) / rz.venta_erp)}, cada punto de volumen con la misma estructura vale más que cualquier ajuste de capital.` : u === 'gra' ? `La comisión deja ${F.p(x.causas['Margen granos'] / x.ventas)} de la venta: sólo con más toneladas sobre la misma estructura (canje con clientes de insumos) o compartiendo la estructura con Insumos se cubre.` : ''} Sin subir precios: menos estructura, más volumen sobre la estructura que ya está, o compartirla con otro negocio.</p>`;
        })()}`;
      $('#n-u-lead').innerHTML = `${esc(R.unidades.find(z => z.id === u).que)}. ${per()}: ventas ${F.mu(x.ventas)}, capital ${F.mu(x.K)}, NOPAT repetible ${F.mu(x.nopat_rep)} y no repetible ${F.mu(x.nopat - x.nopat_rep)}. ROIC repetible ${pct(x.roic_rep)} contra WACC ${F.p(wacc)}: EVA repetible ${F.mu(x.eva_rep)}.`;
      // tablas de raíz
      const est = [['Gasto variable (fletes, IIBB, comisiones)', rz.variable], ['Fijo propio (plazas / negocio)', rz.fijo_propio], ['Estructura central asignada', rz.fijo_central], ['Amortizaciones', rz.amortizaciones]];
      let h = `<div class="rejilla r2" style="margin-top:14px"><div><h4>De qué está hecha la estructura de ${UNOM[u]}</h4><table class="t"><thead><tr><th>Concepto</th><th>M USD</th><th>% de la venta</th></tr></thead><tbody>
        ${est.map(([n, v]) => `<tr><td class="izq">${n}</td><td>${F.m(v)}</td><td>${F.p(v / x.ventas)}</td></tr>`).join('')}<tr class="tot"><td>Estructura del negocio</td><td>${F.m(-x.causas['Estructura (TC real de EJ26)'])}</td><td>${F.p(-x.causas['Estructura (TC real de EJ26)'] / x.ventas)}</td></tr></tbody></table>
        ${u !== 'gra' ? '' : `<p class="nota">Logística de granos (fletes, secada, comisiones) dentro del margen: ${F.mu(rz.logistica_granos)}. Margen bruto del ERP ${F.mu(rz.venta_erp + rz.costo_erp)} − logística = margen granos.</p>`}
        ${u === 'serv' ? `<p class="nota">Servicios cobrados ${F.mu(rz.servicios_cobrados)} contra fletes y gastos variables pagados ${F.mu(rz.variable)}.</p>` : ''}</div>`;
      if (u === 'ins') {
        h += `<div><h4>Rubros de insumos</h4><div class="tabla-env"><table class="t"><thead><tr><th>Rubro</th><th>Ventas</th><th>Margen a reposición</th><th>Margen rep.</th><th>ROIC rep.</th><th>Días crédito</th><th>Días stock</th></tr></thead><tbody>
          ${RUB.map(r => { const z = W.rubros[r]; return `<tr><td class="izq">${RNOM[r]}</td><td>${F.mu(z.ventas)}</td><td>${F.p(z.causas['Margen insumos a reposición'] / z.ventas)}</td><td>${F.p(z.margen_rep)}</td><td class="${z.roic_rep >= wacc ? 'pos' : 'neg'}">${pct(z.roic_rep)}</td><td>${F.d(z.dias.deudores)}</td><td>${F.d(z.dias.inventario)}</td></tr>`; }).join('')}</tbody></table></div></div>`;
      } else h += '<div></div>';
      h += '</div>';
      if (u === 'ins' && plazas && plazas.length) {
        const pl = plazas.filter(p => p.ventas > 0.05);
        h += `<h4 style="margin-top:16px">Plazas: EVA de Insumos por plaza</h4><div class="tabla-env"><table class="t"><thead><tr><th>Plaza</th><th>Ventas</th><th>Margen contable</th><th>Fijo propio</th><th>Estructura asignada</th><th>Capital</th><th>Días de crédito</th><th>Margen rep.</th><th>Rotación</th><th>ROIC rep.</th><th>EVA rep.</th></tr></thead><tbody>
          ${pl.map(p => `<tr><td class="izq">${esc(p.plaza)}</td><td>${F.mu(p.ventas)}</td><td>${F.p(p.margen_contable_pct)}</td><td>${F.m(p.fijo_propio)}</td><td>${F.m(p.estructura_asignada)}</td><td>${F.m(p.K)}</td><td class="${p.dias_cobro > m.dias.deudores ? 'neg' : 'pos'}">${F.d(p.dias_cobro)}</td><td>${F.p(p.margen_rep)}</td><td>${F.x(p.rotacion)}</td><td class="${p.roic_rep >= wacc ? 'pos' : 'neg'}">${pct(p.roic_rep)}</td><td class="${F.signo(p.eva_rep)}">${F.mu(p.eva_rep)}</td></tr>`).join('')}</tbody></table></div>
          <p class="nota">Días de crédito en rojo: por encima de la meta de Insumos (${F.d(m.dias.deudores)}).</p>`;
      }
      const ar = (datos().emp.areas || []).slice().sort((a, b) => b.usd - a.usd);
      if (ar.length && modo !== 'ej') h += `<details style="margin-top:10px"><summary class="nota">Áreas centrales y criterio de reparto (DESAB, ${per()})</summary><table class="t" style="max-width:640px"><thead><tr><th>Área</th><th>Se reparte por</th><th>M USD</th></tr></thead><tbody>${ar.map(a => `<tr><td class="izq">${esc(a.area)}</td><td class="izq">${esc(a.criterio)}</td><td>${F.m(a.usd)}</td></tr>`).join('')}</tbody></table></details>`;
      $('#n-raiz').innerHTML = h;
    };
    // texto de causa raíz para cada rama
    const raizTxt = (u, g, x, W, plazas, wacc) => {
      const rz = x.raiz, v = x.ventas;
      if (g.tipo === 'margen') {
        if (g.k === 'Margen insumos a reposición') {
          if (u === 'ins') { const rs = RUB.map(r => [RNOM[r], W.rubros[r].causas[g.k] / W.rubros[r].ventas, W.rubros[r].ventas / v]).sort((a, b) => b[1] - a[1]);
            return `Con el precio fijo, el margen lo deciden el costo de compra (${F.p(-rz.costo_erp / rz.venta_erp)} de la venta) y la mezcla: ${rs.map(r => `${r[0]} ${F.p(r[1])} (${F.p(r[2])} de la venta)`).join(', ')}. Pasar un punto de la venta de ${rs[rs.length - 1][0].toLowerCase()} a ${rs[0][0].toLowerCase()} deja ${F.mu(v * 0.01 * (rs[0][1] - rs[rs.length - 1][1]))} más de margen por año, al mismo precio.`; }
          return `Margen contable ${F.p((rz.venta_erp + rz.costo_erp) / rz.venta_erp)} sobre el precio de surtidor: lo decide el costo del proveedor de combustible y la mezcla gasoil / lubricantes.`;
        }
        if (g.k === 'Margen granos') return `Venta ${F.mu(rz.venta_erp)} − costo ${F.mu(-rz.costo_erp)} − logística ${F.mu(rz.logistica_granos)} (fletes, secada, comisiones) = ${F.mu(x.causas[g.k])}: ${F.p(x.causas[g.k] / v)} de la venta. La comisión es chica; el negocio vive del volumen y del costo logístico por tonelada.`;
        if (g.k === 'Servicios y bonificaciones') return u === 'serv' ? `Ingresos por servicios ${F.mu(rz.servicios_cobrados)}; sus fletes y gastos variables pagados son ${F.mu(rz.variable)} (${F.p(rz.variable / Math.max(rz.servicios_cobrados, 1e-9))} de lo cobrado).` :
          (() => { const H = R.historia.filter(h => h.u[u] && h.u[u].bonif != null), mx = H.reduce((a, h) => h.u[u].bonif > (a ? a.u[u].bonif : -1) ? h : a, null);
            return `Bonificaciones de proveedores ${F.mu(rz.bonificaciones)} (${F.p(rz.bonificaciones / Math.max((W.rubros.fito || {}).ventas + (W.rubros.sem || {}).ventas, 1e-9))} de la venta de fitosanitarios y semillas) y otros recuperos ${F.mu(rz.otros_recuperos)}.${mx && mx.u[u].bonif > rz.bonificaciones * 1.15 ? ` En los 12 meses a ${F.mesL(mx.ym)} las bonificaciones fueron ${F.mu(mx.u[u].bonif)}: se perdieron ${F.mu(mx.u[u].bonif - rz.bonificaciones)} por año. Es plata del proveedor, no del cliente: se recupera cumpliendo los tramos de volumen, concentrando compras y negociando el plan comercial anual.` : ' Dependen de cumplir los tramos de volumen y de concentrar compras.'}`; })();
        if (g.k === 'Estructura (TC real de EJ26)') { const it = [['variable', rz.variable], ['fijo propio', rz.fijo_propio], ['central asignada', rz.fijo_central], ['amortizaciones', rz.amortizaciones]].sort((a, b) => b[1] - a[1]);
          return `Estructura ${F.p(-x.causas[g.k] / v)} de la venta: ${it.map(z => `${z[0]} ${F.mu(z[1])}`).join(', ')}. El mayor componente es el gasto ${it[0][0]}.`; }
      } else {
        if (g.k === 'deudores') { const pl = u === 'ins' && plazas ? plazas.filter(p => p.ventas > 0.5).sort((a, b) => b.dias_cobro - a.dias_cobro).slice(0, 3) : [];
          return `${F.d(g.hoy)} de venta financiados al cliente (${F.mu(x.capital.deudores)}). Cada día menos libera ${F.mu(x.ventas / 365 * (modo === 'mes' ? 12 : 1))}.${pl.length ? ' Plazas con más días: ' + pl.map(p => `${p.plaza} ${F.d(p.dias_cobro)}`).join(', ') + '.' : ''}`; }
        if (g.k === 'inventario') return `${F.d(g.hoy)} de venta en stock (${F.mu(x.capital.inventario)}). Se baja con compras más cerca de la campaña, stock en consignación del proveedor y entrega directa de fábrica a campo.`;
        if (g.k === 'bienes_uso') return `${F.mu(x.capital.bienes_uso)} de bienes de uso${u === 'comb' ? ' (plantas y camiones de combustible)' : u === 'ins' ? ' (planta de fertilizantes CPyD y centros de distribución)' : ''}. Lo que no rota se vende, se alquila o se tercieriza.`;
        if (g.k === 'caja_op') return `Un mes de estructura como caja operativa (${F.mu(x.capital.caja_op)}): baja sola si baja la estructura.`;
      }
      return '';
    };

    // ---- palancas sin subir precios
    const PAL = [
      { id: 'compras', c: 'Costo de compra', t: 'Costo de compra de insumos y combustibles', mn: 0, mx: 5, st: .25, v: 1, f: v => '−' + String(v).replace('.', ',') + ' %', u: ['ins', 'comb'], area: 'Compras · Dirección comercial',
        que: 'Negociar por volumen anual, concentrar proveedores, comprar en origen y pagar contado cuando el descuento supera la tasa del banco.', raiz: 'Margen a reposición' },
      { id: 'mix', c: 'Mezcla', t: 'Mezcla de insumos hacia el rubro de mayor margen', mn: 0, mx: 10, st: .5, v: 2, f: v => v + ' pp de la venta', u: ['ins'], area: 'Gerencia comercial · vendedores',
        que: 'Metas y comisiones por margen, no por venta; paquetes técnicos que suman el rubro de mayor margen al de menor margen. El precio de cada producto no cambia.', raiz: 'Margen a reposición (mezcla)' },
      { id: 'bonif', c: 'Bonificaciones', t: 'Bonificaciones de proveedores (cumplir tramos)', mn: 0, mx: 2, st: .1, v: .5, f: v => '+' + String(v).replace('.', ',') + ' pp de fito y semillas', u: ['ins'], area: 'Compras · Marketing',
        que: 'Seguimiento mensual de los tramos de rebate de cada proveedor y concentración de la compra para alcanzarlos.', raiz: 'Servicios y bonificaciones' },
      { id: 'variable', c: 'Gasto variable', t: 'Gasto variable: fletes, comisiones e IIBB', mn: 0, mx: 25, st: 1, v: 5, f: v => '−' + v + ' %', u: ['ins', 'comb', 'gra', 'serv'], area: 'Logística · Impuestos',
        que: 'Consolidar cargas y rutas, flete de retorno con granos, licitar transportistas; revisar la base de Ingresos Brutos por jurisdicción (Convenio Multilateral).', raiz: 'Estructura (variable)' },
      { id: 'serv', c: 'Fletes de servicios', t: 'Servicios: costo del flete al nivel de lo cobrado', mn: 0, mx: 100, st: 5, v: 50, f: v => v + ' % de la brecha', u: ['serv'], area: 'Logística · DESAT',
        que: 'Hoy los fletes que se pagan superan a los que se cobran. Programar la entrega con el flete de la compra, usar la flota propia en las rutas densas y no prestar fletes sueltos de un solo cliente.', raiz: 'Servicios (fletes pagados)' },
      { id: 'fijo', c: 'Estructura fija', t: 'Estructura fija: propia y central', mn: 0, mx: 25, st: 1, v: 5, f: v => '−' + v + ' %', u: ['ins', 'comb', 'gra', 'serv'], area: 'Dirección · RRHH',
        que: 'Llevar cada plaza al gasto por dólar vendido de la mejor; automatizar el cierre y la administración; compartir estructura entre plazas cercanas.', raiz: 'Estructura (fija)' },
      { id: 'volumen', c: 'Volumen', t: 'Volumen con la misma estructura (Combustibles y Granos)', mn: 0, mx: 30, st: 1, v: 10, f: v => '+' + v + ' %', u: ['comb', 'gra'], area: 'Gerencia comercial',
        que: 'Vender combustible y comprar granos a los mismos clientes de insumos (canje, cuenta única): más volumen con la estructura que ya está, sin bajar precios.', raiz: 'Estructura ÷ ventas' },
      { id: 'cobro', c: 'Crédito', t: 'Días de crédito al cliente hacia la meta', mn: 0, mx: 100, st: 5, v: 50, f: v => v + ' % de la brecha', u: ['ins', 'comb', 'gra', 'serv'], area: 'Créditos y cobranzas · comercial',
        que: 'Plazo según la calificación del cliente, canje y cesión de cheques en vez de cuenta corriente, cobranza a la cosecha sin prórrogas automáticas.', raiz: 'Rotación: crédito' },
      { id: 'stock', c: 'Stock', t: 'Días de stock hacia la meta', mn: 0, mx: 100, st: 5, v: 50, f: v => v + ' % de la brecha', u: ['ins', 'comb'], area: 'Compras · Logística',
        que: 'Comprar más cerca de la campaña, stock en consignación del proveedor y entrega directa de fábrica a campo.', raiz: 'Rotación: stock' },
      { id: 'bu', c: 'Bienes de uso', t: 'Bienes de uso ociosos: vender o alquilar', mn: 0, mx: 30, st: 1, v: 0, f: v => '−' + v + ' %', u: ['ins', 'comb', 'gra', 'serv'], area: 'Dirección · Administración',
        que: 'Relevar uso de rodados, plantas y depósitos; vender o alquilar lo que no rota.', raiz: 'Rotación: bienes de uso' }
    ];
    $('#n-pal').innerHTML = PAL.map(p => `<div class="palanca"><label>${p.t}<b id="np-v-${p.id}">${p.f(p.v)}</b></label><input type="range" id="np-${p.id}" min="${p.mn}" max="${p.mx}" step="${p.st}" value="${p.v}"><div class="ef" id="np-e-${p.id}"></div></div>`).join('');
    const efecto = (p, v, W, wacc) => {           // ΔNOPAT y ΔK anuales por negocio (M USD)
      const U = W.unidades, out = {};
      UN.forEach(u => out[u] = { dN: 0, dK: 0 });
      if (!v) return out;
      p.u.forEach(u => {
        const x = U[u], rz = x.raiz, m = meta(u), o = out[u], vd = x.ventas / 365;
        if (p.id === 'compras') o.dN = v / 100 * -rz.costo_erp * (1 - T);
        if (p.id === 'mix') { const ms = RUB.map(r => W.rubros[r].causas['Margen insumos a reposición'] / W.rubros[r].ventas); o.dN = v / 100 * x.ventas * (Math.max(...ms) - Math.min(...ms)) * (1 - T); }
        if (p.id === 'bonif') o.dN = v / 100 * (W.rubros.fito.ventas + W.rubros.sem.ventas) * (1 - T);
        if (p.id === 'variable') o.dN = v / 100 * (u === 'gra' ? rz.logistica_granos : rz.variable) * (1 - T);
        if (p.id === 'serv') o.dN = v / 100 * Math.max(rz.variable - rz.servicios_cobrados, 0) * (1 - T);
        if (p.id === 'fijo') o.dN = v / 100 * (rz.fijo_propio + rz.fijo_central) * (1 - T);
        if (p.id === 'volumen') { const contrib = (u === 'gra' ? x.causas['Margen granos'] : x.causas['Margen insumos a reposición'] - rz.variable); o.dN = v / 100 * contrib * (1 - T); o.dK = v / 100 * (x.capital.deudores + x.capital.inventario); }
        if (p.id === 'cobro' && m.dias.deudores != null) o.dK = -Math.max(x.dias.deudores - m.dias.deudores, 0) * v / 100 * vd;
        if (p.id === 'stock' && m.dias.inventario != null) o.dK = -Math.max(x.dias.inventario - m.dias.inventario, 0) * v / 100 * vd;
        if (p.id === 'bu') o.dK = -v / 100 * x.capital.bienes_uso;
      });
      return out;
    };
    const pintaPal = () => {
      const v0 = R.ventana, W = modo === 'ej' ? R.ejercicios[ejSel].m12 : v0.m12, wacc = modo === 'ej' ? R.ejercicios[ejSel].wacc : v0.wacc, U = W.unidades;
      const vals = Object.fromEntries(PAL.map(p => [p.id, +$('#np-' + p.id).value]));
      const base = Object.fromEntries(UN.map(u => [u, { N: U[u].nopat_rep, K: U[u].K }]));
      const acum = JSON.parse(JSON.stringify(base));
      const roicE = a => UN.reduce((s, u) => s + a[u].N, 0) / UN.reduce((s, u) => s + a[u].K, 0);
      const r0 = roicE(base), pasos = [{ n: 'Hoy', v: r0, total: true, color: G.C.s[0], tip: G.tTip('ROIC repetible de DESAB', [['12 meses', pct(r0)]]) }], alt = [];
      PAL.forEach(p => {
        $('#np-v-' + p.id).textContent = p.f(vals[p.id]);
        const e = efecto(p, vals[p.id], W, wacc), ra = roicE(acum);
        let dN = 0, dK = 0; UN.forEach(u => { acum[u].N += e[u].dN; acum[u].K += e[u].dK; dN += e[u].dN; dK += e[u].dK; });
        const d = roicE(acum) - ra, dE = dN - wacc * dK;
        $('#np-e-' + p.id).textContent = vals[p.id] ? `${F.mu(dE)} de EVA · ${F.pp(d)} de ROIC` : 'sin mover';
        if (Math.abs(d) > 1e-5) pasos.push({ n: p.c, v: d, tip: G.tTip(p.t, [['ΔNOPAT', F.mu(dN)], ['ΔCapital', F.mu(dK)], ['ΔEVA = ΔNOPAT − WACC × ΔK', F.mu(dE)], ['ΔROIC repetible', F.pp(d)]], esc(p.que)) });
        alt.push({ p, dN, dK, dE, d, e });
      });
      const r1 = roicE(acum);
      pasos.push({ n: 'Con palancas', v: r1, total: true, color: r1 >= wacc ? G.C.sube : G.C.baja }, { n: 'WACC', v: -wacc }, { n: 'Spread', v: r1 - wacc, total: true, color: r1 - wacc >= 0 ? G.C.sube : G.C.baja });
      G.cascada('#n-pg', pasos, { unidad: 'p', rot: 35 });
      $('#n-pu').innerHTML = `<table class="t"><thead><tr><th>Negocio</th><th>ROIC rep. hoy</th><th>Con palancas</th><th>Spread</th><th>EVA rep. hoy</th><th>Con palancas</th><th>Capital liberado</th></tr></thead><tbody>
        ${UN.map(u => { const a = acum[u], b = base[u], r = a.N / a.K, e0 = b.N - wacc * b.K, e1 = a.N - wacc * a.K; return `<tr><td class="izq">${UNOM[u]}</td><td>${pct(b.N / b.K)}</td><td class="${r >= wacc ? 'pos' : 'neg'}"><b>${pct(r)}</b></td><td>${F.pp(r - wacc)}</td><td class="${F.signo(e0)}">${F.mu(e0)}</td><td class="${F.signo(e1)}"><b>${F.mu(e1)}</b></td><td>${F.mu(b.K - a.K)}</td></tr>`; }).join('')}
        <tr class="tot"><td>DESAB</td><td>${pct(r0)}</td><td class="${r1 >= wacc ? 'pos' : 'neg'}"><b>${pct(r1)}</b></td><td>${F.pp(r1 - wacc)}</td>${(() => { const N0 = UN.reduce((s, u) => s + base[u].N, 0), K0 = UN.reduce((s, u) => s + base[u].K, 0), N1 = UN.reduce((s, u) => s + acum[u].N, 0), K1 = UN.reduce((s, u) => s + acum[u].K, 0); return `<td>${F.mu(N0 - wacc * K0)}</td><td><b>${F.mu(N1 - wacc * K1)}</b></td><td>${F.mu(K0 - K1)}</td>`; })()}</tr></tbody></table>
        <p class="nota">EVA repetible anual = NOPAT repetible − WACC (${F.p(wacc)}) × capital. Base: ${modo === 'ej' ? F.ej(ejSel) : '12 meses a ' + F.mesL(R.mes)}.</p>`;
      const A = alt.filter(a => Math.abs(a.dE) > 1e-4).sort((a, b) => b.dE - a.dE);
      $('#n-alt').innerHTML = `<table class="t"><thead><tr><th>#</th><th>Alternativa</th><th>Qué modificar</th><th>Causa raíz que ataca</th><th>Negocios</th><th>ΔNOPAT</th><th>ΔCapital</th><th>ΔEVA anual</th><th>ΔROIC rep.</th><th>Quién la mueve</th></tr></thead><tbody>
        ${A.map((a, i) => `<tr><td>${i + 1}</td><td class="izq"><b>${a.p.t}</b><div class="chico">${a.p.f(vals[a.p.id])}</div></td><td class="izq" style="max-width:360px">${esc(a.p.que)}</td><td class="izq">${a.p.raiz}</td><td class="izq">${a.p.u.filter(u => Math.abs(a.e[u].dN) + Math.abs(a.e[u].dK) > 1e-6).map(u => UNOM[u]).join(', ')}</td><td>${F.m(a.dN)}</td><td>${F.m(a.dK)}</td><td class="${F.signo(a.dE)}"><b>${F.m(a.dE)}</b></td><td>${F.pp(a.d)}</td><td class="izq">${a.p.area}</td></tr>`).join('')}
        <tr class="tot"><td></td><td colspan="4">Total (M USD por año)</td><td>${F.m(A.reduce((s, a) => s + a.dN, 0))}</td><td>${F.m(A.reduce((s, a) => s + a.dK, 0))}</td><td>${F.m(A.reduce((s, a) => s + a.dE, 0))}</td><td>${F.pp(r1 - r0)}</td><td></td></tr></tbody></table>
        <p class="nota">Ninguna palanca toca el precio de venta. Las de capital (crédito, stock, bienes de uso) no cambian el NOPAT pero bajan el cargo por capital; las metas de días son el cuartil favorable de la historia de cada negocio. La financiación de proveedores no figura: mueve el WACC, no el ROIC.</p>`;
    };
    PAL.forEach(p => $('#np-' + p.id).oninput = pintaPal);

    // ---- historia
    const pintaHist = () => {
      const H = R.historia, x = H.map(h => h.ym);
      G.lineas('#n-h', { x, series: UN.map(u => ({ n: UNOM[u], d: H.map(h => h.u[u].roic_rep == null ? null : Math.max(-1, Math.min(1, h.u[u].roic_rep))), color: COLU[u] })).concat([{ n: 'WACC', d: H.map(h => h.wacc), color: G.C.roja, punteada: true, ancho: 1.4 }]) },
        { unidad: 'p', xFmt: F.mes, cero: true, drill: i => H[i] && { titulo: 'ROIC de ' + F.mesL(H[i].ym), nivel: nivelRoic(H[i].ym) }, tip: i => G.tTip('12 meses a ' + F.mesL(H[i].ym), UN.map(u => [UNOM[u], pct(H[i].u[u].roic_rep) + ' · EVA ' + F.mu(H[i].u[u].eva_rep)]).concat([['DESAB repetible', pct(H[i].roic_rep_emp)], ['WACC', pct(H[i].wacc)]]), 'ROIC acotado a ±100 % en el gráfico.') });
      G.barras('#n-he', { cats: x.map(F.mes), series: UN.map(u => ({ n: UNOM[u], d: H.map(h => h.u[u].eva_rep), apilado: true, color: COLU[u] })) }, { unidad: 'M', ancho: 16, lineas: [{ n: 'DESAB', d: H.map(h => UN.reduce((a, u) => a + h.u[u].eva_rep, 0)), color: G.C.tinta }], drill: j => H[j] && { titulo: 'ROIC de ' + F.mesL(H[j].ym), nivel: nivelRoic(H[j].ym) } });
    };

    const elegirU = (u, ir) => { uSel = u; guardar('neg-u', u); $$('#n-u button').forEach(b => b.classList.toggle('act', b.dataset.v === u)); const { W, wacc, plazas } = datos(); pintaU(W, wacc, plazas); if (ir) $('#n-u-tit').scrollIntoView({ behavior: 'smooth' }); };
    onSeg('n-m', v => { modo = v; pinta(); });
    onSeg('n-v', v => { vista = v; pinta(); });
    onSeg('n-pt', v => { puntos = v; const { W, wacc, plazas } = datos(); pintaMR(W, wacc, plazas); });
    onSeg('n-u', v => elegirU(v));
    $('#n-ej').onchange = () => { ejSel = +$('#n-ej').value; pinta(); };
    pinta();
  }

  // ================================================================== 4 · PRESUPUESTO Y PALANCAS
  async function vPresupuesto(app) {
    const JER = ['Dirección', 'Departamento', 'División/sucursal', 'Concepto', 'Responsable', 'Cuenta'];
    let dim = 'Departamento', filtros = {}, tipo = 'gasto', hastaMes = null, ultD = null;
    const llenarFiltro = () => { const k = $('#b-fd').value, ops = ((ultD || {}).opciones || {})[k] || [];
      $('#b-fv').innerHTML = '<option value="">Toda DESAB</option>' + ops.map(v => `<option ${filtros[k] === v ? 'selected' : ''}>${esc(v)}</option>`).join(''); };
    app.innerHTML = `${encab('Presupuesto de DESAB · EJ26 (julio 2025 – junio 2026)', 'Estimado contra real, con las clasificaciones de DESAB', 'La planilla de presupuesto de DESAB (TABLA DE PRESUPUESTO) con sus diez clasificaciones —dirección, departamento, división o sucursal, localidad, rubro, concepto, fijo o variable, responsable, tipo de bien y cuenta— contra lo real del ERP clasificado igual. Tocá una fila para bajar a la siguiente clasificación, hasta la cuenta, el asiento y el comprobante.')}
      <div class="ctrl">Ver ${seg('b-t', [['gasto', 'Gastos de estructura'], ['venta', 'Ventas']], tipo)} por <select id="b-dim"></select>
        <b style="margin-left:10px">Filtrar</b> <select id="b-fd">${['Localidad', 'División/sucursal', 'Departamento', 'Dirección', 'Responsable', 'Concepto', 'Rubro/tipo', 'Clasificación', 'Tipo de bien'].map(x => `<option>${x}</option>`).join('')}</select>
        <select id="b-fv" style="max-width:240px"><option value="">Toda DESAB</option></select><span id="b-fil"></span>
        <span class="nota" style="margin-left:auto">Notación IBCS: real sólido, presupuesto con contorno; desvío favorable verde, desfavorable rojo.</span></div>
      <div id="b-kpi"></div>
      <div class="rejilla r2" style="margin-top:14px">${graf('b-mes', 'Mes a mes', 'M USD · real contra presupuesto', '', 'alto', ley([['Real', G.C.real], ['Presupuesto', '#fff', 'cont']]))}${graf('b-var', 'Del presupuesto a lo real', 'Desvío por clasificación, M USD', '', 'alto')}</div>
      <div class="tabla-env" id="b-tab" style="margin-top:12px"></div><p class="nota" id="b-nota"></p>
      <div class="regla-roja"></div><div class="sobre">Palancas del valor</div><h2 class="tit2" style="margin-top:0">Qué mueve el EVA, y cuánto</h2>
      <p class="lead">Simulador sobre los doce meses a ${F.mesL(S.mes)}. Cada palanca se traduce en EVA con las ecuaciones del libro: margen (Ec. 1.3), días (Ec. 7.3), estructura, crecimiento con su capital (Ec. 7.2) y WACC (Ec. 3.1).</p>
      <p class="nota">Valores iniciales: un plan posible (medio punto de margen, diez días menos de cobro, cinco de stock y 5 % menos de estructura). Mové las palancas.</p><div class="palancas" id="b-pal"></div>${graf('b-pal-g', 'El EVA con las palancas', 'M USD, 12 meses', 'Supuesto: las palancas actúan sobre la base de los últimos doce meses, sin efectos cruzados', 'alto')}
      <div class="regla-roja"></div><div class="sobre">Supuestos del presupuesto de DESAB</div>${graf('b-varb', 'Tipo de cambio e inflación previstos', 'Hoja VARIABLES de la planilla', 'Fuente: TABLA DE PRESUPUESTO.xlsx (DESAB)', 'bajo')}
      <div class="regla-roja"></div><div class="sobre">Ejercicio en curso</div><h2 class="tit2" style="margin-top:0">EJ27: presupuesto por organigrama contra real</h2><div id="b-ej27"><div class="nota">Leyendo…</div></div>`;
    $('#b-dim').innerHTML = ['Dirección', 'Departamento', 'División/sucursal', 'Localidad', 'Rubro/tipo', 'Concepto', 'Clasificación', 'Responsable', 'Tipo de bien', 'Cuenta'].map(d => `<option ${d === dim ? 'selected' : ''}>${d}</option>`).join('');
    const pintar = async () => {
      const q = new URLSearchParams({ dim, filtros: JSON.stringify(filtros) });
      const d = await api('/api/pentagono/presupuesto?' + q);
      ultD = d; llenarFiltro();
      const meses = d.meses, hm = hastaMes ? meses.indexOf(hastaMes) + 1 : 12;
      const filas = d.filas.filter(x => x.tipo === tipo);
      const sgn = tipo === 'venta' ? 1 : -1;      // favorable: más venta, menos gasto
      const tot = d.totales[tipo], tR = tot.real.reduce((a, b) => a + b, 0), tP = tot.ppto.reduce((a, b) => a + b, 0);
      $('#b-fil').innerHTML = Object.entries(filtros).map(([k, v]) => `<span class="chip">${esc(k)}: ${esc(v)}<button data-k="${esc(k)}">×</button></span>`).join(' ');
      $$('#b-fil button').forEach(b => b.onclick = () => { delete filtros[b.dataset.k]; pintar(); });
      const vt = d.totales.venta, gt = d.totales.gasto, sv = a => a.reduce((x, y) => x + y, 0);
      $('#b-kpi').innerHTML = `<div class="kpis">${kpi('Ventas reales', F.mu(sv(vt.real) / 1e6), `Presupuesto ${F.mu(sv(vt.ppto) / 1e6)} · ${F.vp(sv(vt.real) / sv(vt.ppto) - 1)}`, sv(vt.real) >= sv(vt.ppto) ? 'ok' : 'no')}
        ${kpi('Gastos reales', F.mu(sv(gt.real) / 1e6), `Presupuesto ${F.mu(sv(gt.ppto) / 1e6)} · ${F.vp(sv(gt.real) / sv(gt.ppto) - 1)}`, sv(gt.real) <= sv(gt.ppto) ? 'ok' : 'no')}
        ${kpi('Desvío de ' + (tipo === 'venta' ? 'ventas' : 'gastos'), F.mu((tR - tP) / 1e6), 'real − presupuesto', (tR - tP) * sgn >= 0 ? 'ok' : 'no')}
        ${kpi('Gasto sobre venta', F.p(sv(gt.real) / sv(vt.real)), `presupuesto ${F.p(sv(gt.ppto) / sv(vt.ppto))}`)}
        ${kpi('Filtro', Object.keys(filtros).length ? Object.values(filtros).join(' · ') : 'Toda DESAB', 'por ' + dim)}</div>`;
      G.barras('#b-mes', { cats: meses.map(F.mes), series: [{ n: 'Real', d: tot.real.map(v => v / 1e6), tipo: 'real', tips: meses.map((m, i) => G.tTip(F.mesL(m), [['Real', F.mu(tot.real[i] / 1e6)], ['Presupuesto', F.mu(tot.ppto[i] / 1e6)], ['Desvío', F.mu((tot.real[i] - tot.ppto[i]) / 1e6)], ['%', F.vp(tot.real[i] / tot.ppto[i] - 1)]])) }, { n: 'Presupuesto', d: tot.ppto.map(v => v / 1e6), tipo: 'ppto' }] },
        { unidad: 'M', ancho: 26 });
      const ord = filas.map(x => ({ n: x.n, v: (x.tot_real - x.tot_ppto) / 1e6, x })).sort((a, b) => Math.abs(b.v) - Math.abs(a.v));
      const top = ord.slice(0, 8), resto = ord.slice(8).reduce((a, x) => a + x.v, 0);
      G.cascada('#b-var', [{ n: 'Presupuesto', v: tP / 1e6, total: true, color: '#8C8C8C' }].concat(top.map(x => ({ n: x.n.slice(0, 22), v: x.v, color: x.v * sgn >= 0 ? G.C.sube : G.C.baja, fil: x.n,
        tip: G.tTip(x.n, [['Real', F.mu(x.x.tot_real / 1e6)], ['Presupuesto', F.mu(x.x.tot_ppto / 1e6)], ['Desvío', F.mu(x.v)]], 'Tocá para filtrar y bajar a la siguiente clasificación.') })))
        .concat(Math.abs(resto) > 1e-6 ? [{ n: 'Resto', v: resto, color: resto * sgn >= 0 ? G.C.sube : G.C.baja }] : []).concat([{ n: 'Real', v: tR / 1e6, total: true }]),
        { unidad: 'M', rot: 35, alClic: p => p.fil && abrirFila(p.fil) });
      $('#b-tab').innerHTML = `<table class="t"><thead><tr><th>${esc(dim)}</th>${meses.map(m => `<th>${F.mes(m)}</th>`).join('')}<th>Real</th><th>Presupuesto</th><th>Desvío</th><th>%</th></tr></thead><tbody>
        ${filas.map(x => { const dv = x.tot_real - x.tot_ppto; return `<tr class="clic" data-n="${esc(x.n)}"><td>${esc(x.n)}</td>${x.real.map((v, i) => { const p = x.ppto[i], dd = (v - p) * sgn; return `<td title="Real ${F.usd(v)} · presupuesto ${F.usd(p)}" class="${Math.abs(v - p) > Math.max(Math.abs(p) * .1, 500) ? (dd >= 0 ? 'pos' : 'neg') : ''}">${F.usd(v)}</td>`; }).join('')}<td><b>${F.usd(x.tot_real)}</b></td><td>${F.usd(x.tot_ppto)}</td><td class="${dv * sgn >= 0 ? 'pos' : 'neg'}">${F.usd(dv)}</td><td>${x.tot_ppto ? F.vp(x.tot_real / x.tot_ppto - 1) : '–'}</td></tr>`; }).join('')}
        <tr class="tot"><td>Total</td>${tot.real.map(v => `<td>${F.usd(v)}</td>`).join('')}<td>${F.usd(tR)}</td><td>${F.usd(tP)}</td><td class="${(tR - tP) * sgn >= 0 ? 'pos' : 'neg'}">${F.usd(tR - tP)}</td><td>${F.vp(tR / tP - 1)}</td></tr></tbody></table>`;
      $$('#b-tab tr.clic').forEach(r => r.onclick = () => abrirFila(r.dataset.n));
      $('#b-nota').textContent = d.nota + ' ' + d.fuente + '.';
      const V = d.variables || {};
      if (V.TC) G.lineas('#b-varb', { x: meses, series: [{ n: 'Tipo de cambio previsto', d: V.TC, color: G.C.real }] }, { unidad: 'n', xFmt: F.mes, escala: true, tip: i => G.tTip(F.mesL(meses[i]), [['TC previsto', F.n(V.TC[i])], ['Inflación del mes', F.p((V['INFLACION INDICE'] || [])[i])], ['Inflación acumulada', F.p((V['ACum.inflacion'] || [])[i])], ['Variación del TC', F.p((V['Variacion TC'] || [])[i])]]) });
      function abrirFila(n) {
        if (dim === 'Cuenta') { D.abrir('Cuenta ' + n, nivelAsientos(n, meses[0], meses[11], 'Cuenta ' + n + ' · EJ26')); return; }
        filtros[dim] = n; const i = JER.indexOf(dim); dim = (i >= 0 ? JER.slice(i + 1) : ['Concepto', 'Responsable', 'Cuenta']).find(x => !(x in filtros)) || 'Cuenta'; $('#b-dim').value = dim; pintar();
      }
    };
    $('#b-dim').onchange = () => { dim = $('#b-dim').value; pintar(); };
    $('#b-fd').onchange = () => llenarFiltro();
    $('#b-fv').onchange = () => { const k = $('#b-fd').value, v = $('#b-fv').value; if (v) filtros[k] = v; else delete filtros[k]; if (dim === k) dim = k === 'Localidad' ? 'Concepto' : 'Cuenta'; $('#b-dim').value = dim; pintar(); };
    onSeg('b-t', v => { tipo = v; pintar(); });
    await pintar();
    palancas();
    ej27();
  }
  function palancas() {
    const f = fila(S.mes);
    const P = [['mg', 'Margen bruto (pp de la venta)', -3, 3, .1, 0.5, v => F.pp(v / 100)], ['cobro', 'Días de cobro', -30, 30, 1, -10, v => (v > 0 ? '+' : '') + v + ' días'],
      ['stock', 'Días de stock', -30, 30, 1, -5, v => (v > 0 ? '+' : '') + v + ' días'], ['est', 'Gastos de estructura (%)', -20, 20, 1, -5, v => (v > 0 ? '+' : '') + v + ' %'],
      ['crec', 'Crecimiento de ventas (%)', -20, 30, 1, 0, v => (v > 0 ? '+' : '') + v + ' %'], ['wacc', 'WACC (pp)', -2, 2, .1, 0, v => F.pp(v / 100)]];
    $('#b-pal').innerHTML = P.map(([k, t, mn, mx, st, v, fm]) => `<div class="palanca"><label>${t}<b id="pv-${k}">${fm(v)}</b></label><input type="range" id="pr-${k}" min="${mn}" max="${mx}" step="${st}" value="${v}"><div class="ef" id="pe-${k}"></div></div>`).join('');
    const T = S.serie.t;
    const calc = () => {
      const v = Object.fromEntries(P.map(([k]) => [k, +$('#pr-' + k).value]));
      P.forEach(([k, , , , , , fm]) => $('#pv-' + k).textContent = fm(v[k]));
      const ventas = f.ventas, cmv = f.cmv, est = -(f.causas12['Estructura (TC real de EJ26)'] || 0);
      const e1 = ventas * v.mg / 100 * (1 - T);                               // margen
      const e2 = -f.wacc * ventas / 365 * v.cobro;                            // Ec. 7.3
      const e3 = -f.wacc * cmv / 365 * v.stock;
      const e4 = -est * v.est / 100 * (1 - T);
      const e5 = f.nopat * v.crec / 100 - f.wacc * (ventas * (f.d_cobro + f.d_inv * cmv / ventas) / 365) * v.crec / 100;   // crecer: margen actual menos el capital que pide
      const e6 = -v.wacc / 100 * f.K_p;                                        // Ec. 3.1
      const pasos = [{ n: 'EVA hoy', v: f.eva, total: true }, { n: 'Margen', v: e1 }, { n: 'Cobro', v: e2 }, { n: 'Stock', v: e3 }, { n: 'Estructura', v: e4 }, { n: 'Crecimiento', v: e5 }, { n: 'WACC', v: e6 }];
      const fin = pasos.reduce((a, p) => p.total ? p.v : a + p.v, 0);
      pasos.push({ n: 'EVA con palancas', v: fin, total: true, color: fin >= 0 ? G.C.sube : G.C.baja });
      $('#pe-mg').textContent = `${F.mu(e1)} de EVA · 1 pp de margen = ${F.mu(ventas * .01 * (1 - T))}`;
      $('#pe-cobro').textContent = `${F.mu(e2)} · un día = ${F.mu(ventas / 365)} de capital`;
      $('#pe-stock').textContent = `${F.mu(e3)} · un día = ${F.mu(cmv / 365)} de capital`;
      $('#pe-est').textContent = `${F.mu(e4)} · estructura ${F.mu(est)}`;
      $('#pe-crec').textContent = `${F.mu(e5)} · con el margen y los días de hoy`;
      $('#pe-wacc').textContent = `${F.mu(e6)} · ∂EVA/∂WACC = −capital (${F.mu(f.K_p)})`;
      G.cascada('#b-pal-g', pasos, { unidad: 'M' });
    };
    P.forEach(([k]) => $('#pr-' + k).oninput = calc); calc();
  }
  async function ej27() {
    const el = $('#b-ej27'); if (!el) return;
    try {
      const [a, c] = await Promise.all([api('/api/organizacion/ppto/arbol'), api('/api/organizacion/ppto/control').catch(() => ({}))]);
      const M = a.meta, er = a.er || {}, lineas = Object.keys(er);
      const esReal = m => (M.real || []).includes(m);
      const tot = k => (er[k] || []).reduce((x, y) => x + (y || 0), 0);
      el.innerHTML = `<p class="lead">El presupuesto reformulado del ejercicio 2026/27 (versión ${esc(M.ciclo)}), construido persona por persona desde el organigrama. Hasta ${F.mesL(M.cerrado)} la columna es real; desde ahí, presupuesto. ${esc(c.aviso || '')}</p>
        ${graf('b-ej27g', 'Ventas y EBITDA del ejercicio', 'M USD por mes · real sólido, presupuesto con contorno (IBCS)', 'Fuente: Presupuesto por organigrama (presupuesto_org), foto ' + esc(M.foto || ''), 'alto')}
        <div class="tabla-env" style="margin-top:10px"><table class="t"><thead><tr><th>Línea (USD)</th>${M.meses.map(m => `<th>${F.mes(m)}<div class="chico">${esReal(m) ? 'real' : 'ppto'}</div></th>`).join('')}<th>Ejercicio</th></tr></thead><tbody>
        ${lineas.map(k => `<tr class="${/Margen|EBITDA|EBIT|Resultado/.test(k) ? 'sub' : ''}"><td>${esc(k)}</td>${er[k].map((v, i) => `<td class="${esReal(M.meses[i]) ? '' : 'chico'}">${F.usd(v)}</td>`).join('')}<td><b>${F.usd(tot(k))}</b></td></tr>`).join('')}</tbody></table></div>`;
      const V = er['Ventas'] || [], E = er['EBITDA'] || [];
      G.barras('#b-ej27g', { cats: M.meses.map(F.mes), series: [{ n: 'Ventas', d: V.map(v => v / 1e6), colores: M.meses.map(m => esReal(m) ? G.C.real : '#fff'), tips: M.meses.map((m, i) => G.tTip(F.mesL(m) + (esReal(m) ? ' · real' : ' · presupuesto'), [['Ventas', F.usd(V[i])], ['EBITDA', F.usd(E[i])]])) }] },
        { unidad: 'M', ancho: 26, lineas: [{ n: 'EBITDA', d: E.map(v => v / 1e6), color: G.C.s[0] }] });
      const ch = echarts.getInstanceByDom($('#b-ej27g')); ch.setOption({ series: [{ itemStyle: { borderColor: G.C.real, borderWidth: 1.2 } }] });
    } catch (e) { el.innerHTML = `<p class="nota">El presupuesto por organigrama de EJ27 no está disponible para este usuario (${esc(e.message)}).</p>`; }
  }

  // ================================================================== 4 · RESULTADOS: REAL CONTRA PRESUPUESTO Y ENTRE EJERCICIOS
  const PRINC = ['Ventas', 'Margen bruto', 'Contribución marginal', 'Gastos de estructura', 'EBITDA', 'Resultado neto', 'NOPAT'];
  const NOM = { 'Margen bruto': 'Utilidad bruta', 'Resultado neto': 'Utilidad neta', 'Gastos de estructura': 'Gastos de estructura' };
  const nom = l => NOM[l] || l;
  const GRUPOS_LINEA = {
    'Ventas': [['Ventas']], 'Costo de ventas': [['Costo de ventas']],
    'Margen bruto': [['Ventas', 'Costo de ventas'], 'grupo'],
    'Bonificaciones y otros ingresos': [['Bonificaciones de proveedores', 'Recuperos y servicios', 'Otros ingresos operativos'], 'grupo'],
    'Gastos variables': [['Gastos variables']],
    'Contribución marginal': [['Ventas', 'Costo de ventas', 'Bonificaciones de proveedores', 'Recuperos y servicios', 'Otros ingresos operativos', 'Gastos variables'], 'grupo'],
    'Gastos fijos': [['Sueldos y cargas', 'Gastos fijos'], 'grupo'], 'Gastos semifijos y no recurrentes': [['Gastos semifijos y no recurrentes']],
    'EBITDA': [['Ventas', 'Costo de ventas', 'Bonificaciones de proveedores', 'Recuperos y servicios', 'Otros ingresos operativos', 'Sueldos y cargas', 'Gastos fijos', 'Gastos semifijos y no recurrentes', 'Gastos variables'], 'grupo'],
    'Amortizaciones': [['Amortizaciones']],
    'EBIT': [['Ventas', 'Costo de ventas', 'Bonificaciones de proveedores', 'Recuperos y servicios', 'Otros ingresos operativos', 'Sueldos y cargas', 'Gastos fijos', 'Gastos semifijos y no recurrentes', 'Gastos variables', 'Amortizaciones'], 'grupo'],
    'Resultado neto': [['Ventas', 'Costo de ventas', 'Bonificaciones de proveedores', 'Recuperos y servicios', 'Otros ingresos operativos', 'Sueldos y cargas', 'Gastos fijos', 'Gastos semifijos y no recurrentes', 'Gastos variables', 'Amortizaciones'], 'grupo']
  };
  const COMPOS = {
    'Margen bruto': ['Ventas', 'Costo de ventas'],
    'Contribución marginal': ['Margen bruto', 'Bonificaciones y otros ingresos', 'Gastos variables'],
    'EBITDA': ['Contribución marginal', 'Gastos fijos', 'Gastos semifijos y no recurrentes'],
    'EBIT': ['EBITDA', 'Amortizaciones'],
    'Resultado neto': ['EBIT', 'Resultados financieros', 'Impuesto a las ganancias']
  };
  function abrirLinea(linea, desde, hasta, titulo) {
    titulo = titulo || (linea + ' · ' + F.mes(desde) + (desde !== hasta ? ' a ' + F.mes(hasta) : ''));
    if (hasta < '2022-07') { D.abrir(titulo, async c => { c.innerHTML = `<h3>${esc(linea)}</h3><p class="lead">Antes de julio de 2022 la serie es la del Tablero Dirección: no tiene apertura por centro de costo ni por comprobante en la foto de la plataforma. Elegí un período desde julio de 2022 para bajar hasta el asiento.</p>`; }); return; }
    if (desde < '2022-07') desde = '2022-07';
    if (linea === 'Resultados financieros') { D.abrir(titulo, nivelCausa('Remedición en pesos', desde, hasta)); return; }
    if (linea === 'Impuesto a las ganancias') { D.abrir(titulo, async c => { c.innerHTML = `<h3>${esc(linea)}</h3><p class="lead">El impuesto a las ganancias se devenga en el cierre anual; su detalle está en «Estados RT 54».</p><p><a href="#/eecc">Abrir los estados contables →</a></p>`; }); return; }
    const g = GRUPOS_LINEA[linea]; if (!g) return;
    D.abrir(titulo, nivelExplorador(g[0], desde, hasta, null, null, g[1]));
  }

  async function vResultados(app) {
    const R = await cache('resultados', () => api('/api/pentagono/resultados'));
    const L = R.lineas, IX = Object.fromEntries(R.meses.map((m, i) => [m, i]));
    const limite = S.mes <= R.hasta ? S.mes : R.hasta;
    const ejAct = ej(limite);
    const PRES = R.presupuestos.filter(p => p.meses && p.meses.length);
    const ejMax = Math.max(ejAct, ...PRES.map(p => p.ej));          // años hacia adelante: los que tienen presupuesto
    const ejs = Array.from({ length: ejMax - 2011 + 1 }, (_, i) => 2011 + i);
    const st = Object.assign({ lineas: ['Resultado neto'], anios: [ejAct - 2, ejAct - 1, ejAct].filter(e => ejs.includes(e)), modo: 'fecha', mes: limite.slice(5), pct: false,
      pres: (PRES.find(p => p.id === 'v1') || PRES.find(p => p.ej === ejAct) || {}).id || '' }, S.res || {});
    S.res = st;
    const mesesDe = e => mesesEJ(e);
    const posMes = ym => (+ym.slice(5, 7) + 5) % 12;            // julio = 0
    const corte = posMes(limite);
    const periodo = e => {                                         // meses del ejercicio e que entran en la comparación
      const mm = mesesDe(e);
      if (st.modo === 'fecha') return mm.slice(0, corte + 1).filter(m => m <= limite);
      if (st.modo === 'mes') return mm.filter(m => m.slice(5) === st.mes && m <= limite);
      return mm.filter(m => m <= limite);
    };
    const real = (l, mm) => { const a = R.real[l]; if (!a) return null; let x = 0, hay = false; mm.forEach(m => { const v = IX[m] != null ? a[IX[m]] : null; if (v != null) { x += v; hay = true; } }); return hay ? x : null; };
    const P = () => PRES.find(p => p.id === st.pres);
    // presupuesto de cada ejercicio: la versión elegida si es de ese año; si no, la primera completa de ese año
    const PE = e => { const p = P(); if (p && p.ej === e) return p; return PRES.find(x => x.ej === e && x.completo) || PRES.find(x => x.ej === e) || null; };
    const ppto = (l, mm) => { if (!mm || !mm.length) return null; const p = PE(ej(mm[0])); if (!p || !p.lineas[l]) return null; let a = 0, hay = false; mm.forEach(m => { const i = p.meses.indexOf(m); if (i >= 0) { a += p.lineas[l][i] || 0; hay = true; } }); return hay ? a : null; };
    const pmeses = e => { const p = PE(e); if (!p) return []; const mm = mesesDe(e); return st.modo === 'fecha' ? mm.slice(0, corte + 1) : st.modo === 'mes' ? mm.filter(m => m.slice(5) === st.mes) : (e === ejAct ? mm.filter(m => m <= limite) : mm); };
    const val = (l, mm, v) => st.pct ? (l === 'Ventas' ? 1 : v / (real('Ventas', mm) || NaN)) : v;
    const U = () => st.pct ? 'p' : 'M';
    const M6 = v => v == null ? null : v / 1e6;
    const lblEj = e => 'EJ' + String(e).slice(2);
    const nombrePer = () => st.modo === 'fecha' ? `julio a ${F.mes(limite).split(' ')[0]}` : st.modo === 'mes' ? ['julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre', 'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio'][(+st.mes + 5) % 12] : 'ejercicio completo';
    const colorEj = (e, i, n) => e === Math.max(...st.anios) ? G.C.real : ['#B9BBBE', '#9A9DA1', '#7E8186', '#63666B', '#4B4E53'][Math.max(0, 4 - (n - 1 - i))];

    app.innerHTML = `${encab('Resultados · ' + F.mesL(limite), 'Real contra presupuesto, y entre los ejercicios que elijas', 'Ventas, margen bruto, contribución marginal, EBITDA y resultado neto. Se compara siempre lo comparable: el mismo tramo del ejercicio (julio a la fecha), el ejercicio completo, mes a mes o un mismo mes de cada año. Toda barra abre su composición hasta el comprobante.')}
      ${provisorio(limite)}
      <div class="ctrl"><b>Líneas</b> <span class="seg" id="rs-l">${PRINC.map(l => `<button data-v="${l}" class="${st.lineas.includes(l) ? 'act' : ''}">${nom(l)}</button>`).join('')}</span>
        <span class="seg" id="rs-u"><button data-v="usd" class="${st.pct ? '' : 'act'}">USD</button><button data-v="pct" class="${st.pct ? 'act' : ''}">% de la venta</button></span></div>
      <div class="ctrl"><b>Ejercicios</b> <span class="seg" id="rs-a" style="flex-wrap:wrap">${ejs.map(e => `<button data-v="${e}" class="${st.anios.includes(e) ? 'act' : ''}">${lblEj(e)}</button>`).join('')}</span></div>
      <div class="ctrl"><b>Período</b> ${seg('rs-m', [['fecha', 'Julio a la fecha'], ['completo', 'Ejercicio completo'], ['meses', 'Mes a mes'], ['mes', 'Un mes']], st.modo)}
        <select id="rs-mes" style="display:${st.modo === 'mes' ? '' : 'none'}">${['07', '08', '09', '10', '11', '12', '01', '02', '03', '04', '05', '06'].map(m => `<option value="${m}" ${m === st.mes ? 'selected' : ''}>${['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'][+m - 1]}</option>`).join('')}</select>
        <b style="margin-left:8px">Presupuesto</b> <select id="rs-p" style="max-width:380px"><option value="">Sin presupuesto</option>${PRES.map(p => `<option value="${p.id}" ${p.id === st.pres ? 'selected' : ''}>${lblEj(p.ej)} · ${esc(p.nombre)}</option>`).join('')}</select></div>
      <div id="rs-c"></div>
      <p class="nota">${esc(R.nota)} <a href="#/presupuesto">Presupuesto de DESAB por cada clasificación →</a></p>`;

    const pintar = () => {
      const anios = st.anios.slice().sort(), ult = anios[anios.length - 1], ant = anios.length > 1 ? anios[anios.length - 2] : null;
      const conPres = anios.filter(e => PE(e)), pEj = conPres.length ? conPres[conPres.length - 1] : null, p = pEj ? PE(pEj) : null;
      const lineas = st.lineas.length ? st.lineas : ['Resultado neto'];
      const kp = PRINC.map(l => {
        const mm = periodo(ult), v = real(l, mm), va = ant ? real(l, periodo(ant)) : null, vp = PE(ult) ? ppto(l, pmeses(ult)) : null;
        const fm = x => st.pct ? F.p(val(l, mm, x)) : F.mu(M6(x));
        const sub = [va != null ? `${lblEj(ant)}: ${st.pct ? F.p(val(l, periodo(ant), va)) : F.mu(M6(va))}` : '', vp != null ? `ppto ${st.pct ? '' : F.mu(M6(vp))} · desvío ${F.mu(M6(v - vp))}` : ''].filter(Boolean).join(' · ');
        const sem = vp != null ? (v >= vp ? 'ok' : 'no') : va != null ? (v >= va ? 'ok' : 'no') : null;
        return `<div class="kpi clic" data-l="${l}" title="Tocá para abrir la composición"><div class="kl">${sem ? `<span class="sem ${sem}"></span>` : ''}${nom(l)}</div><div class="kv">${fm(v)}</div><div class="ks">${lblEj(ult)} · ${nombrePer()}${sub ? ' · ' + sub : ''}</div></div>`;
      }).join('');
      const esMeses = st.modo === 'meses';
      $('#rs-c').innerHTML = `<div class="kpis">${kp}</div>
        <div class="rejilla ${esMeses ? '' : 'r2'}" style="margin-top:16px">
          ${graf('rs-g1', esMeses ? 'Mes a mes' : 'Ejercicio contra ejercicio' + (p ? ' y contra el presupuesto' : ''), (st.pct ? '% de la venta' : 'M USD') + ' · ' + nombrePer() + ' · tocá una barra para abrirla', 'IBCS: real negro, ejercicios anteriores en grises, presupuesto con contorno', esMeses ? 'xalto' : 'alto')}
          ${esMeses ? '' : graf('rs-g2', `Por qué cambió: ${lblEj(ult)} contra ${p && pEj === ult ? 'el presupuesto' : ant ? lblEj(ant) : '—'}`, 'M USD · del resultado de partida al de llegada, línea por línea', 'Cada escalón abre su composición hasta el comprobante', 'alto')}
        </div>
        ${graf('rs-g3', 'Márgenes sobre la venta', 'Margen bruto, contribución marginal, EBITDA y resultado neto, por ejercicio · ' + nombrePer(), '', 'alto', ley([['Margen bruto', G.C.s[0]], ['Contribución marginal', G.C.s[2]], ['EBITDA', G.C.s[3]], ['Resultado neto', G.C.real]]))}
        <div class="regla-roja"></div><div class="sobre">Creación de valor · real contra presupuesto</div>
        <h2 class="tit2" style="margin-top:0">ROIC contra WACC, y el EVA que deja</h2>
        <p class="lead">ROIC = NOPAT ÷ capital promedio, anualizado (× 12 ÷ meses del período). WACC = cargo por capital ÷ capital promedio, anualizado. EVA = NOPAT − WACC × capital del período. Barra verde: el ROIC supera al WACC y el EVA del período es positivo; roja: negativo.</p>
        <div class="rejilla r2">${graf('rs-v1', 'ROIC contra WACC', '% anual · ' + nombrePer() + (esMeses ? ' · ' + lblEj(ult) + ' mes a mes' : ' · por ejercicio'), 'Real: método de la plataforma (serie del pentágono). Presupuesto: motor del presupuesto, con su propio capital y WACC.', 'alto',
          ley([['ROIC real sobre el WACC: crea valor', G.C.sube], ['ROIC real debajo del WACC (EVA negativo)', G.C.baja], ['ROIC presupuestado', '#fff', 'cont'], ['WACC real', G.C.roja, 'lin'], ['WACC presupuestado', G.C.gris, 'lin']]))}
          ${graf('rs-v2', 'EVA del período', 'M USD · ' + nombrePer() + (esMeses ? ' · ' + lblEj(ult) + ' mes a mes' : ' · por ejercicio'), 'EVA = NOPAT − cargo por capital', 'alto',
          ley([['EVA real positivo', G.C.sube], ['EVA real negativo', G.C.baja], ['EVA presupuestado', '#fff', 'cont']]))}</div>
        <div class="tabla-env" id="rs-t" style="margin-top:14px"></div>`;
      dibujarValor(anios, ult, esMeses);
      $$('#rs-c .kpi[data-l]').forEach(k => k.onclick = () => { const mm = periodo(ult); if (mm.length) abrirLinea(k.dataset.l, mm[0], mm[mm.length - 1]); });

      // gráfico 1
      if (!esMeses) {
        const cats = [], series = [];
        lineas.forEach(l => anios.forEach(e => cats.includes(lblEj(e)) || cats.push(lblEj(e))));
        lineas.forEach((l, li) => {
          series.push({ n: nom(l) + ' real', d: anios.map(e => { const mm = periodo(e); return st.pct ? val(l, mm, real(l, mm)) : M6(real(l, mm)); }),
            colores: anios.map((e, i) => lineas.length > 1 ? G.C.s[[0, 2, 3, 5, 7][li % 5]] : colorEj(e, i, anios.length)),
            tips: anios.map(e => tipLinea(l, e)) });
          if (p && pEj) series.push({ n: nom(l) + ' presupuesto', tipo: 'ppto', d: anios.map(e => PE(e) ? (st.pct ? (ppto(l, pmeses(e)) == null ? null : ppto(l, pmeses(e)) / (ppto('Ventas', pmeses(e)) || NaN)) : (ppto(l, pmeses(e)) == null ? null : M6(ppto(l, pmeses(e))))) : null),
            tips: anios.map(e => tipLinea(l, e, true)) });
        });
        G.barras('#rs-g1', { cats, series }, { unidad: U(), ancho: lineas.length > 2 ? 18 : 30, alClic: (j, si) => { const l = lineas[Math.floor(si / (p && pEj ? 2 : 1))]; const mm = periodo(anios[j]); if (mm.length) abrirLinea(l, mm[0], mm[mm.length - 1]); } });
      } else {
        const meses12 = ['jul', 'ago', 'sep', 'oct', 'nov', 'dic', 'ene', 'feb', 'mar', 'abr', 'may', 'jun'];
        const l = lineas[0], series = [];
        anios.forEach((e, i) => series.push({ n: lblEj(e), d: mesesDe(e).map(m => m <= limite ? (st.pct ? val(l, [m], real(l, [m])) : M6(real(l, [m]))) : null), color: colorEj(e, i, anios.length),
          tips: mesesDe(e).map(m => tipMes(l, m)) }));
        if (p && pEj) series.push({ n: 'Presupuesto ' + lblEj(pEj), tipo: 'ppto', d: mesesDe(pEj).map(m => { const v = ppto(l, [m]); return v == null ? null : st.pct ? v / (ppto('Ventas', [m]) || NaN) : M6(v); }), tips: mesesDe(pEj).map(m => tipMes(l, m, true)) });
        G.barras('#rs-g1', { cats: meses12, series }, { unidad: U(), ancho: 16, etiquetas: anios.length + (p ? 1 : 0) <= 2, alClic: (j, si) => { const e = anios[Math.min(si, anios.length - 1)]; const m = mesesDe(e)[j]; abrirLinea(l, m, m); } });
      }
      // gráfico 2: puente entre dos períodos (contra presupuesto si hay, si no contra el ejercicio anterior)
      if (!esMeses) {
        const contraP = !!PE(ult), mmU = periodo(ult);
        const base = (l) => contraP ? ppto(l, pmeses(ult)) : ant ? real(l, periodo(ant)) : null;
        const fin = lineas.length === 1 && COMPOS[lineas[0]] ? lineas[0] : 'Resultado neto';
        const comps = { 'Margen bruto': ['Ventas', 'Costo de ventas'], 'Contribución marginal': ['Ventas', 'Costo de ventas', 'Bonificaciones y otros ingresos', 'Gastos variables'],
          'EBITDA': ['Ventas', 'Costo de ventas', 'Bonificaciones y otros ingresos', 'Gastos variables', 'Gastos fijos', 'Gastos semifijos y no recurrentes'],
          'Resultado neto': ['Ventas', 'Costo de ventas', 'Bonificaciones y otros ingresos', 'Gastos variables', 'Gastos fijos', 'Gastos semifijos y no recurrentes', 'Amortizaciones', 'Resultados financieros', 'Impuesto a las ganancias'] }[fin];
        if (base(fin) != null) {
          const corto = { 'Costo de ventas': 'Costo', 'Bonificaciones y otros ingresos': 'Bonif. y otros', 'Gastos variables': 'Variables', 'Gastos fijos': 'Fijos', 'Gastos semifijos y no recurrentes': 'Semifijos', 'Amortizaciones': 'Amortiz.', 'Resultados financieros': 'Financieros', 'Impuesto a las ganancias': 'Ganancias' };
          const pasos = [{ n: (contraP ? 'Ppto ' : '') + (contraP ? lblEj(ult) : lblEj(ant)), v: M6(base(fin)), total: true, color: '#8C8C8C', tip: G.tTip(fin + (contraP ? ' presupuestado' : ' ' + lblEj(ant)), [['Valor', F.mu(M6(base(fin)))]]) }]
            .concat(comps.map(l => { const b = base(l); const d = b == null ? 0 : real(l, mmU) - b; return { n: corto[l] || l, v: M6(d), k: l, tip: G.tTip(l, [[lblEj(ult), F.mu(M6(real(l, mmU)))], [contraP ? 'Presupuesto' : lblEj(ant), b == null ? 'sin dato' : F.mu(M6(b))], ['Diferencia', F.mu(M6(d))]], 'Tocá para abrir la composición del ' + lblEj(ult) + '.') }; }))
            .concat([{ n: fin.replace('Resultado neto', 'Neto').replace('Contribución marginal', 'Contribución') + ' ' + lblEj(ult), v: M6(real(fin, mmU)), total: true, color: real(fin, mmU) >= base(fin) ? G.C.sube : G.C.baja }]);
          G.cascada('#rs-g2', pasos, { unidad: 'M', alClic: x => x.k && mmU.length && abrirLinea(x.k, mmU[0], mmU[mmU.length - 1]) });
        } else $('#rs-g2').innerHTML = '<p class="nota" style="padding:40px 0">Elegí dos ejercicios o un presupuesto completo del último ejercicio para ver el puente.</p>';
      }
      // gráfico 3: márgenes por ejercicio
      const mg = [['Margen bruto', G.C.s[0]], ['Contribución marginal', G.C.s[2]], ['EBITDA', G.C.s[3]], ['Resultado neto', G.C.real]];
      G.barras('#rs-g3', { cats: anios.map(lblEj), series: mg.map(([l, c]) => ({ n: l, color: c, d: anios.map(e => { const mm = periodo(e); return real(l, mm) / (real('Ventas', mm) || NaN); }),
        tips: anios.map(e => { const mm = periodo(e); return G.tTip(l + ' · ' + lblEj(e), [['Monto', F.mu(M6(real(l, mm)))], ['Ventas', F.mu(M6(real('Ventas', mm)))], ['% de la venta', F.p(real(l, mm) / real('Ventas', mm))]]); }) })) },
        { unidad: 'p', ancho: 16, alClic: (j, si) => { const mm = periodo(anios[j]); if (mm.length) abrirLinea(mg[si][0], mm[0], mm[mm.length - 1]); } });
      // tabla: estado de resultados completo
      const cols = esMeses ? mesesDe(ult).filter(m => m <= limite).map(m => ({ t: F.mes(m), mm: [m], e: ult })) : anios.map(e => ({ t: lblEj(e), mm: periodo(e), e }));
      const conP = p && pEj, pm = conP ? (esMeses ? null : pmeses(pEj)) : null;
      const fila = l => {
        const tot = ['Margen bruto', 'Contribución marginal', 'Gastos de estructura', 'EBITDA', 'EBIT', 'Resultado neto', 'NOPAT', 'EVA'].includes(l);
        const celdas = cols.map(cn => { const v = real(l, cn.mm), vt = real('Ventas', cn.mm); return `<td class="clic ${v < 0 ? 'neg' : ''}" data-l="${l}" data-d="${cn.mm[0]}" data-h="${cn.mm[cn.mm.length - 1]}" title="${esc(l)} · ${cn.t}: ${F.usd(v)} (${F.p(v / vt)} de la venta)">${F.usd(v)}${tot ? `<div class="chico">${F.p(v / vt)}</div>` : ''}</td>`; }).join('');
        let extra = '';
        if (conP && !esMeses) { const vp = ppto(l, pm), vr = real(l, periodo(pEj)); extra = `<td class="chico">${vp == null ? '–' : F.usd(vp)}</td><td class="${vp == null ? '' : vr - vp >= 0 ? 'pos' : 'neg'}">${vp == null ? '–' : F.usd(vr - vp)}</td>`; }
        else if (conP && esMeses) { const vp = mesesDe(ult).filter(m => m <= limite).reduce((a, m) => a + (ppto(l, [m]) || 0), 0); const vr = cols.reduce((a, cn) => a + real(l, cn.mm), 0); extra = `<td><b>${F.usd(vr)}</b></td><td class="chico">${F.usd(vp)}</td><td class="${vr - vp >= 0 ? 'pos' : 'neg'}">${F.usd(vr - vp)}</td>`; }
        if (!esMeses && anios.length > 1) { const a = real(l, periodo(ult)), b = real(l, periodo(anios[anios.length - 2])); extra += `<td class="${a - b >= 0 ? 'pos' : 'neg'}">${F.usd(a - b)}</td>`; }
        return `<tr class="${tot ? 'sub' : ''}"><td>${nom(l) === l ? l : nom(l) + ' (' + l.toLowerCase() + ')'}</td>${celdas}${extra}</tr>`;
      };
      const head = cols.map(cn => `<th>${cn.t}</th>`).join('') + (conP && !esMeses ? `<th>Ppto ${lblEj(pEj)}</th><th>Desvío</th>` : '') + (conP && esMeses ? '<th>Total real</th><th>Total ppto</th><th>Desvío</th>' : '') + (!esMeses && anios.length > 1 ? `<th>${lblEj(ult)} − ${lblEj(anios[anios.length - 2])}</th>` : '');
      $('#rs-t').innerHTML = `<table class="t"><thead><tr><th>Estado de resultados (USD) · ${nombrePer()}</th>${head}</tr></thead><tbody>${L.concat(['NOPAT', 'Cargo por capital', 'EVA']).map(fila).join('')}</tbody></table>`;
      $$('#rs-t td.clic').forEach(td => td.onclick = () => abrirLinea(td.dataset.l, td.dataset.d, td.dataset.h));
    };
    // NOPAT, capital, ROIC, WACC y EVA de un conjunto de meses (pv = versión de presupuesto, o nada para lo real)
    function valorDe(mm, pv) {
      if (!mm || !mm.length) return null;
      const arr = l => pv ? mm.map(m => { const i = pv.meses.indexOf(m), a = pv.lineas[l]; return i >= 0 && a ? a[i] : null; }) : mm.map(m => IX[m] != null && R.real[l] ? R.real[l][IX[m]] : null);
      const K = arr('Capital').filter(v => v != null && v !== 0); if (!K.length) return null;
      const n = K.length, Kp = K.reduce((a, v) => a + v, 0) / n, sum = l => arr(l).reduce((a, v) => a + (v || 0), 0);
      const nop = sum('NOPAT'), car = sum('Cargo por capital');
      return { nop, car, K: Kp, n, roic: nop / Kp * 12 / n, wacc: car / Kp * 12 / n, eva: nop - car };
    }
    function dibujarValor(anios, ult, esMeses) {
      const cols = esMeses ? mesesDe(ult).map(m => ({ t: F.mes(m), r: m <= limite ? valorDe([m]) : null, p: PE(ult) ? valorDe([m], PE(ult)) : null, lbl: F.mesL(m), pv: PE(ult) }))
        : anios.map(e => ({ t: lblEj(e), r: valorDe(periodo(e)), p: PE(e) ? valorDe(pmeses(e), PE(e)) : null, lbl: lblEj(e) + ' · ' + nombrePer(), pv: PE(e) }));
      const tip = (c, esP) => { const v = esP ? c.p : c.r; if (!v) return G.tTip(c.lbl, [['Sin dato', '–']]);
        return G.tTip((esP ? 'Presupuesto · ' : 'Real · ') + c.lbl, [['NOPAT', F.mu(v.nop / 1e6)], ['Capital promedio', F.mu(v.K / 1e6)], ['Meses', v.n], ['ROIC anual', F.p(v.roic)], ['WACC anual', F.p(v.wacc)], ['Spread', F.pp(v.roic - v.wacc)], ['Cargo por capital', F.mu(v.car / 1e6)], ['EVA', F.mu(v.eva / 1e6)]],
          (esP ? esc((c.pv || {}).nombre || '') + '. ' : '') + 'ROIC = NOPAT ÷ capital promedio × 12 ÷ meses; EVA = NOPAT − cargo por capital.'); };
      const cats = cols.map(c => c.t), hayP = cols.some(c => c.p);
      const verde = c => c.r && c.r.roic >= c.r.wacc ? G.C.sube : G.C.baja;
      G.barras('#rs-v1', { cats, series: [{ n: 'ROIC real', d: cols.map(c => c.r ? c.r.roic : null), colores: cols.map(verde), tips: cols.map(c => tip(c)) }]
        .concat(hayP ? [{ n: 'ROIC presupuestado', tipo: 'ppto', d: cols.map(c => c.p ? c.p.roic : null), tips: cols.map(c => tip(c, true)) }] : []) },
        { unidad: 'p', ancho: esMeses ? 16 : 30, medida: 'ROIC y WACC anuales', lineas: [{ n: 'WACC real', d: cols.map(c => c.r ? c.r.wacc : null), color: G.C.roja, punteada: true }]
          .concat(hayP ? [{ n: 'WACC presupuestado', d: cols.map(c => c.p ? c.p.wacc : null), color: G.C.gris, punteada: true }] : []) });
      G.barras('#rs-v2', { cats, series: [{ n: 'EVA real', d: cols.map(c => c.r ? c.r.eva / 1e6 : null), colores: cols.map(c => c.r && c.r.eva >= 0 ? G.C.sube : G.C.baja), tips: cols.map(c => tip(c)) }]
        .concat(hayP ? [{ n: 'EVA presupuestado', tipo: 'ppto', d: cols.map(c => c.p ? c.p.eva / 1e6 : null), tips: cols.map(c => tip(c, true)) }] : []) },
        { unidad: 'M', ancho: esMeses ? 16 : 30, medida: 'EVA = NOPAT − cargo por capital' });
    }
    function tipLinea(l, e, esP) {
      const mm = periodo(e), pm = pmeses(e);
      const v = esP ? ppto(l, pm) : real(l, mm), vt = esP ? ppto('Ventas', pm) : real('Ventas', mm);
      const filas = [[esP ? 'Presupuesto' : 'Real', F.mu(M6(v))], ['% de la venta', F.p(v / vt)]];
      (COMPOS[l] || []).forEach(c => { const x = esP ? ppto(c, pm) : real(c, mm); filas.push(['  ' + c, x == null ? '–' : F.mu(M6(x))]); });
      if (!esP) { const a = real(l, periodo(e - 1)); filas.push([lblEj(e - 1) + ' (mismo período)', F.mu(M6(a))], ['Variación', F.vp((v - a) / Math.abs(a))]); }
      return G.tTip(l + ' · ' + lblEj(e) + ' · ' + nombrePer(), filas, esP ? esc((P() || {}).nombre || '') : 'Tocá para abrir la composición hasta el comprobante.');
    }
    function tipMes(l, m, esP) {
      const v = esP ? ppto(l, [m]) : real(l, [m]), vt = esP ? ppto('Ventas', [m]) : real('Ventas', [m]);
      const filas = [[esP ? 'Presupuesto' : 'Real', v == null ? '–' : F.mu(M6(v))], ['% de la venta', v == null ? '–' : F.p(v / vt)]];
      (COMPOS[l] || []).forEach(c => { const x = esP ? ppto(c, [m]) : real(c, [m]); filas.push(['  ' + c, x == null ? '–' : F.mu(M6(x))]); });
      if (!esP) { const pv = ppto(l, [m]); if (pv != null) filas.push(['Presupuesto', F.mu(M6(pv))], ['Desvío', F.mu(M6(v - pv))]); }
      return G.tTip(l + ' · ' + F.mesL(m), filas, esP ? '' : (m > (S.cierre.cerrado_hasta || '') && estadoMes(m) !== 'cerrado' ? 'Mes no cerrado: cifra provisoria. ' : '') + 'Tocá para abrirlo.');
    }
    pintar();
    $$('#rs-l button').forEach(b => b.onclick = () => { const l = b.dataset.v; st.lineas = st.lineas.includes(l) ? st.lineas.filter(x => x !== l) : st.lineas.concat([l]); if (!st.lineas.length) st.lineas = [l]; b.classList.toggle('act', st.lineas.includes(l)); $$('#rs-l button').forEach(x => x.classList.toggle('act', st.lineas.includes(x.dataset.v))); pintar(); });
    $$('#rs-a button').forEach(b => b.onclick = () => { const e = +b.dataset.v; st.anios = st.anios.includes(e) ? st.anios.filter(x => x !== e) : st.anios.concat([e]); if (!st.anios.length) st.anios = [e]; $$('#rs-a button').forEach(x => x.classList.toggle('act', st.anios.includes(+x.dataset.v))); pintar(); });
    onSeg('rs-u', v => { st.pct = v === 'pct'; pintar(); });
    onSeg('rs-m', v => { st.modo = v; $('#rs-mes').style.display = v === 'mes' ? '' : 'none'; pintar(); });
    $('#rs-mes').onchange = () => { st.mes = $('#rs-mes').value; pintar(); };
    $('#rs-p').onchange = () => { st.pres = $('#rs-p').value; const p = P(); if (p && !st.anios.includes(p.ej) && ejs.includes(p.ej)) { st.anios.push(p.ej); $$('#rs-a button').forEach(x => x.classList.toggle('act', st.anios.includes(+x.dataset.v))); } pintar(); };
  }

  // ================================================================== 5 · CAJA DIARIA
  // ------------------------------------------------------------------ caja proyectada: comprometido + red neuronal, contra lo real (19/11/2026)
  const AGR = [['dia', 'Día'], ['semana', 'Semana'], ['mes', 'Mes'], ['trimestre', 'Trimestre'], ['anio', 'Ejercicio']];
  const AGR_FINO = { anio: 'mes', trimestre: 'mes', mes: 'dia', semana: 'dia', dia: 'dia' };
  const CORTO_G = { cobranzas: 'Cobranzas', proveedores: 'Proveedores', cheques_propios: 'Cheques propios', sueldos: 'Sueldos', impuestos: 'Impuestos', financiacion: 'Financiación', gastos_otros: 'Gastos y otros', inversiones: 'Inversiones', internos: 'Entre cuentas' };
  const COL_G = { cobranzas: G.C.s[0], proveedores: G.C.s[1], cheques_propios: '#5A6E7A', sueldos: '#8FA6B8', impuestos: G.C.ant, financiacion: G.C.sube, gastos_otros: '#B0B4B8', inversiones: '#3F5F7F', internos: '#D5D9DE' };
  async function seccionProyeccion(cont, ini) {
    const st = Object.assign({ corte: '', desde: '', hasta: '', agr: 'mes' }, ini || {});
    const id = 'pr' + Math.random().toString(36).slice(2, 7);
    const u = s => '#' + id + '-' + s;
    cont.innerHTML = `<div class="ctrl" style="flex-wrap:wrap;gap:8px 14px">
        <label>Desde <input type="date" id="${id}-d"></label><label>Hasta <input type="date" id="${id}-h"></label>
        <label>Proyectado desde el cierre de <select id="${id}-c"></select></label>
        Ver ${seg(id + '-a', AGR, st.agr)}
        <span class="seg"><button data-r="ult">Último año y proyección</button><button data-r="todo">Toda la historia</button></span></div>
      <div id="${id}-k"></div>
      <div style="margin-top:12px">
        ${graf(id + '-s', 'Saldo de caja: real contra proyectado', 'Saldo consolidado (bancos + caja + cartera) al cierre de cada período · tocá un punto para ver las causas de ese saldo', '', 'xalto', ley([['Real', G.C.real, 'lin'], ['Proyectado desde el cierre elegido', G.C.s[0], 'lin dash'], ['Lo que se estimaba un mes antes', G.C.ant, 'lin dash'], ['Regresión lineal (referencia)', '#B0B4B8', 'lin dash']]))}
      </div>
      <div id="${id}-est" style="margin-top:12px"></div>
      <div id="${id}-f" style="margin-top:12px"></div>
      <div class="rejilla r2" style="margin-top:12px">
        ${graf(id + '-dif', 'Error del pronóstico: real − estimado', 'Línea naranja: saldo real al cierre de cada mes menos lo que el pronóstico estimaba un mes antes (positivo: entró más de lo previsto). Barras azules: real menos lo proyectado desde el cierre elegido; aparecen sólo si elegís un cierre anterior arriba («Proyectado desde el cierre»).', '', 'alto')}
        ${graf(id + '-comp', 'Qué hay en lo proyectado', 'Barras: flujo neto de cada período (verde: entra más de lo que sale). Líneas: cobranzas de clientes contra pagos a proveedores, y el saldo proyectado. Pasá el cursor para ver la cobertura cobranzas ÷ pagos.', '', 'alto')}
      </div>
      <div class="tabla-env" id="${id}-t" style="margin-top:12px"></div>`;
    const pinta = async () => {
      const q = new URLSearchParams({ agr: st.agr }); if (st.corte) q.set('corte', st.corte); if (st.desde) q.set('desde', st.desde); if (st.hasta) q.set('hasta', st.hasta);
      const d = await api('/api/tesoreria/pronostico?' + q);
      st.corte = d.corte; st.desde = d.desde; st.hasta = d.hasta;
      $(u('d')).value = d.desde; $(u('h')).value = d.hasta;
      $(u('c')).innerHTML = d.cortes.slice().reverse().map(c => `<option value="${c}" ${c === d.corte ? 'selected' : ''}>${F.mesL(c.slice(0, 7))}</option>`).join('');
      const P = d.periodos, cats = P.map(p => p.n), GR = d.grupos.map(g => g.id), NG = Object.fromEntries(d.grupos.map(g => [g.id, g.n]));
      const sumG = (o) => GR.reduce((a, g) => a + ((o || {})[g] || 0), 0);
      const fut = P.filter(p => p.saldo_proy != null && p.h > d.corte);
      const ultP = P.filter(p => p.saldo_real != null).slice(-1)[0] || P[0];
      const minP = fut.reduce((a, p) => (a == null || p.saldo_proy < a.saldo_proy ? p : a), null);
      const e = d.errores || {}, er = (h, k) => e[h] && e[h][k] ? e[h][k].mae : null;
      const enH = dd => { const t = new Date(d.corte); t.setDate(t.getDate() + dd); const s = t.toISOString().slice(0, 10); const p = P.find(x => x.h >= s && x.saldo_proy != null); return p ? p.saldo_proy : null; };
      $(u('k')).innerHTML = `<div class="kpis k6">${kpi('Saldo al cierre', F.mu(d.saldo_corte / 1e6), F.mesL(d.corte.slice(0, 7)))}
        ${kpi('Proyectado a 30 días', F.mu((enH(30) || 0) / 1e6), 'comprometido + red')}${kpi('Proyectado a 90 días', F.mu((enH(90) || 0) / 1e6), '')}
        ${kpi('Proyectado a un año', F.mu((enH(365) || 0) / 1e6), F.mesL(d.fin_proy.slice(0, 7)))}
        ${kpi('Saldo más bajo proyectado', minP ? F.mu(minP.saldo_proy / 1e6) : '–', minP ? minP.n : '', minP && minP.saldo_proy < 0 ? 'no' : 'ok')}
        ${kpi('Error típico a 30 días', er('30', 'final') != null ? F.mu(er('30', 'final')) : '–', er('30', 'lineal') != null ? 'lineal ' + F.mu(er('30', 'lineal')) + ' · a 90 días ' + F.mu(er('90', 'final')) : '', er('30', 'final') <= er('30', 'lineal') ? 'ok' : 'av', '', 'Error absoluto medio del saldo a 30 días, prueba walk-forward en ' + (d.n_cortes || '') + ' cierres de mes')}</div>`;
      // saldo real contra proyectado
      const M = v => v == null ? null : v / 1e6;
      // la proyección arranca en el último saldo real: sin esto queda un hueco entre el real y el primer período proyectado
      const proyD = P.map(p => M(p.saldo_proy));
      { let iR = -1; P.forEach((p, i) => { if (p.saldo_real != null) iR = i; });
        const iP = proyD.findIndex((v, i) => v != null && i > iR);
        if (iR >= 0 && iP > iR) { for (let i = iR + 1; i < iP; i++) proyD[i] = null; proyD[iR] = M(P[iR].saldo_real); } }
      G.lineas(u('s'), { x: cats, series: [{ n: 'Real', d: P.map(p => M(p.saldo_real)), color: G.C.real }, { n: 'Proyectado', d: proyD, color: G.C.s[0], punteada: true },
        { n: 'Un mes antes', d: P.map(p => p.h <= d.ultimo_real ? M(p.saldo_est_mes_antes) : null), color: G.C.ant, punteada: true, ancho: 1.4, sinEtiqueta: true },
        { n: 'Lineal', d: P.map(p => M(p.saldo_lineal)), color: '#B0B4B8', punteada: true, ancho: 1.2, sinEtiqueta: true }] },
        { unidad: 'M', medida: 'Saldo de caja al cierre de cada período', periodo: cats[0] + ' a ' + cats[cats.length - 1],
          tip: i => { const p = P[i]; return G.tTip(p.n + ' (' + p.d + ' a ' + p.h + ')', [['Saldo real', p.saldo_real != null ? F.mu(p.saldo_real / 1e6) : 'todavía no pasó'], ['Proyectado', p.saldo_proy != null ? F.mu(p.saldo_proy / 1e6) : '–'],
            ['Diferencia real − proyectado', p.dif != null ? F.mu(p.dif / 1e6) : '–'], ['Estimado un mes antes', p.saldo_est_mes_antes != null ? F.mu(p.saldo_est_mes_antes / 1e6) : '–'], ['Lineal (referencia)', p.saldo_lineal != null ? F.mu(p.saldo_lineal / 1e6) : '–']], 'Tocá para ver las causas de este saldo.'); } });
      // ---- estacionalidad del saldo (26/11, pedido de JPR): con toda la historia mensual real desde 2014, cuánto cambia el saldo en cada
      // mes del año (en % del saldo promedio de ese año) y en cuántos años se repite el signo. Sube/baja si el cambio medio es de al menos
      // 5 % y se repite en 70 % de los años o más. Los meses marcados se sombrean en el gráfico del saldo (verde sube, rojo baja).
      const EST = await cache('caja-estac', async () => {
        const h = await api('/api/tesoreria/pronostico?' + new URLSearchParams({ agr: 'mes', desde: '2014-01-01', hasta: d.corte }));
        const R = (h.periodos || []).filter(p => p.saldo_real != null && p.saldo_ini_real != null);
        const porAnio = {}; R.forEach(p => { const y = p.k.slice(0, 4); (porAnio[y] = porAnio[y] || []).push(p.saldo_real); });
        const prom = Object.fromEntries(Object.entries(porAnio).map(([y, v]) => [y, v.reduce((a, b) => a + b, 0) / v.length]));
        const M12 = {}; R.forEach(p => { const m = p.k.slice(5, 7), base = prom[p.k.slice(0, 4)]; if (!base) return; (M12[m] = M12[m] || []).push((p.saldo_real - p.saldo_ini_real) / base); });
        const out = {};
        Object.entries(M12).forEach(([m, v]) => { const med = v.reduce((a, b) => a + b, 0) / v.length, mismo = v.filter(x => Math.sign(x) === Math.sign(med)).length / v.length;
          out[m] = { med, mismo, n: v.length, tipo: v.length >= 4 && Math.abs(med) >= 0.05 && mismo >= 0.7 ? (med > 0 ? 'sube' : 'baja') : v.length >= 4 && Math.abs(med) >= 0.03 && mismo >= 0.6 ? (med > 0 ? 'tsube' : 'tbaja') : 'neutro' }; });
        return { meses: out, desde: R.length ? R[0].k : null, hasta: R.length ? R[R.length - 1].k : null };
      });
      if (st.agr === 'mes' && EST && EST.meses) {
        const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
        const COLB = { sube: 'rgba(31,122,90,0.14)', tsube: 'rgba(31,122,90,0.06)', baja: 'rgba(200,16,46,0.12)', tbaja: 'rgba(200,16,46,0.05)' };
        const bandas = P.filter(p => COLB[(EST.meses[p.k.slice(5, 7)] || {}).tipo]).map(p => {
          const i = P.indexOf(p), t = EST.meses[p.k.slice(5, 7)].tipo;
          return { desde: P[Math.max(0, i - 1)].n, hasta: p.n, color: COLB[t], texto: t };
        });
        const ch0 = echarts.getInstanceByDom($(u('s')));
        if (ch0 && bandas.length) ch0.setOption({ series: [{ id: 'estac', type: 'line', data: [], silent: true, markArea: { silent: true, label: { show: false }, data: bandas.map(b => [{ xAxis: b.desde, itemStyle: { color: b.color } }, { xAxis: b.hasta }]) } }] });
        const orden = ['07', '08', '09', '10', '11', '12', '01', '02', '03', '04', '05', '06'].filter(m => EST.meses[m]);
        const lis = t => orden.filter(m => EST.meses[m].tipo === t).map(m => MES[+m - 1]);
        const sube = lis('sube'), baja = lis('baja'), tsube = lis('tsube'), tbaja = lis('tbaja');
        $(u('est')).innerHTML = graf(id + '-estg', 'Estacionalidad del saldo: qué mes sube y qué mes baja',
          `Cambio medio del saldo en cada mes, en % del saldo promedio de ese año, ${EST.desde ? F.mesL(EST.desde) : ''} a ${EST.hasta ? F.mesL(EST.hasta) : ''}. Verde fuerte: sube 5 % o más en 70 % de los años o más; verde claro: tendencia (3 % y 60 % de los años); lo mismo en rojo para las bajas; gris: sin patrón. ` +
          `<b>${sube.length ? 'Sube con firmeza en ' + sube.join(', ') : 'Ningún mes sube con firmeza'}${tsube.length ? ' y tiende a subir en ' + tsube.join(', ') : ''}; ${baja.length ? 'baja con firmeza en ' + baja.join(', ') : 'ningún mes baja con firmeza'}${tbaja.length ? ' y tiende a bajar en ' + tbaja.join(', ') : ''}.</b> En el gráfico de arriba esos meses van sombreados con la misma intensidad.`, '', 'medio');
        G.barras(u('estg'), { cats: orden.map(m => MES[+m - 1]), series: [{ n: 'Cambio medio del saldo', d: orden.map(m => EST.meses[m].med),
          colores: orden.map(m => ({ sube: G.C.sube, tsube: '#8CC4AE', baja: G.C.baja, tbaja: '#E8A0AC' })[EST.meses[m].tipo] || '#B4BDC2'),
          tips: orden.map(m => G.tTip(MES[+m - 1], [['Cambio medio', F.p(EST.meses[m].med)], ['Años con el mismo signo', F.p(EST.meses[m].mismo, 0) + ' de ' + EST.meses[m].n]], ({ sube: 'Sube con firmeza', tsube: 'Tiende a subir', baja: 'Baja con firmeza', tbaja: 'Tiende a bajar' })[EST.meses[m].tipo] || 'Sin patrón firme')) }] },
          { unidad: 'p', medida: 'Cambio medio del saldo del mes', periodo: 'promedio de cada mes del año', sinHor: true });
      } else if ($(u('est'))) $(u('est')).innerHTML = st.agr === 'mes' ? '' : '<p class="nota">La estacionalidad se marca en la vista por mes: elegí «Mes».</p>';
      const ch = echarts.getInstanceByDom($(u('s')));
      if (ch) ch.getZr().on('click', ev => { const pt = ch.convertFromPixel({ seriesIndex: 0 }, [ev.offsetX, ev.offsetY]); if (!pt) return; const i = Math.round(pt[0]); if (P[i]) causas(P[i]); });
      // causas del período elegido (a la derecha): cascada saldo inicial → causas → saldo final
      const cascada = (el, p, cual) => {
        const ini = cual === 'real' ? p.saldo_ini_real : p.saldo_ini_proy, fin = cual === 'real' ? p.saldo_real : p.saldo_proy;
        const fl = cual === 'real' ? p.real : Object.fromEntries(GR.map(g => [g, ((p.comprometido || {})[g] || 0) + ((p.predicho || {})[g] || 0)]));
        if (ini == null || fin == null) { $(el).innerHTML = '<p class="nota">Sin ' + (cual === 'real' ? 'datos reales' : 'proyección') + ' para este período.</p>'; return; }
        const pasos = [{ n: 'Saldo inicial', v: ini / 1e6, total: true, color: G.C.real }].concat(GR.filter(g => Math.abs(fl[g] || 0) > 1000).map(g => ({ n: CORTO_G[g] || g, v: (fl[g] || 0) / 1e6,
          tip: G.tTip(NG[g], cual === 'real' ? [['Real', F.mu((fl[g] || 0) / 1e6)]] : [['Comprometido', F.mu(((p.comprometido || {})[g] || 0) / 1e6)], ['Predicho por la red', F.mu(((p.predicho || {})[g] || 0) / 1e6)], ['Total', F.mu((fl[g] || 0) / 1e6)]]) })));
        if (cual === 'real' && p.reval && Math.abs(p.reval) > 1000) pasos.push({ n: 'Dif. de cambio', v: p.reval / 1e6, tip: G.tTip('Diferencia de cambio', [['Sobre los saldos en pesos', F.mu(p.reval / 1e6)]], 'El saldo en pesos vale menos (o más) en dólares cuando se mueve el tipo de cambio: no es flujo de caja.') });
        pasos.push({ n: 'Saldo final', v: fin / 1e6, total: true, color: fin >= 0 ? G.C.sube : G.C.baja });
        G.cascada(el, pasos, { unidad: 'M', rot: 35, medida: (cual === 'real' ? 'Real' : 'Proyectado') + ': del saldo inicial al final', periodo: p.n,
          llave: { desde: 1, hasta: pasos.length - 2, texto: 'Flujo ' + F.mu((fin - ini) / 1e6), sub: cual === 'real' ? 'lo que pasó' : 'comprometido + predicho' } });
      };
      const causas = p => {
        const pr = p.saldo_real != null ? p : ultP, pp_ = p.saldo_proy != null && p.h > d.corte ? p : (fut[0] || p);
        $(u('f')).innerHTML = `<div class="rejilla r2">${graf(id + '-cr', 'Las causas del saldo real · ' + pr.n, 'Del saldo inicial al final del período: lo que pasó', '', 'alto')}${graf(id + '-cp', 'Las causas del saldo proyectado · ' + pp_.n, 'Desde el cierre de ' + F.mesL(d.corte.slice(0, 7)) + ': comprometido + predicho', '', 'alto')}</div>
          ${st.agr !== 'dia' ? `<p class="nota"><a href="#" id="${id}-z">Abrir ${p.n} ${st.agr === 'anio' || st.agr === 'trimestre' ? 'mes por mes' : 'día por día'} →</a></p>` : ''}`;
        cascada(u('cr'), pr, 'real'); cascada(u('cp'), pp_, 'proy');
        const z = $(u('z')); if (z) z.onclick = ev => { ev.preventDefault(); D.abrir('Caja · ' + p.n, async el => { el.innerHTML = '<div></div>'; await seccionProyeccion(el.firstChild, { corte: st.corte, desde: p.d, hasta: p.h, agr: AGR_FINO[st.agr] }); }); };
      };
      causas(ultP);
      // diferencia real − proyectado
      const conDif = P.map(p => p.dif != null ? p.dif / 1e6 : null);
      // con el cierre elegido en el último mes no hay real después del cierre: esa serie queda vacía y no se muestra
      const hayDif = conDif.some(v => v != null);
      G.barras(u('dif'), { cats, series: hayDif ? [{ n: 'Real − proyectado (cierre elegido)', d: conDif, color: '#006BA2', colores: conDif.map(v => v == null ? '#fff' : '#006BA2') }] : [{ n: '', d: cats.map(() => null) }] },
        { unidad: 'M', medida: 'Diferencia de saldo', lineas: [{ n: 'Real − estimado un mes antes', d: P.map(p => p.saldo_real != null && p.saldo_est_mes_antes != null ? (p.saldo_real - p.saldo_est_mes_antes) / 1e6 : null), color: '#E07B00', ancho: 2 }] });
      // composición de lo proyectado
      const pf = P.filter(p => p.h > d.corte && Object.keys(p.predicho || {}).length);
      /* relaciones de lo proyectado (27/11, pedido de JPR): barras = flujo neto del período (verde entra más de lo que sale, rojo al revés);
         líneas = lo que entra de clientes y lo que sale a proveedores (en positivo, para compararlas) y el saldo proyectado. El tooltip da la
         cobertura cobranzas ÷ pagos a proveedores y el peso de lo ya comprometido. */
      const vg = (p, g) => (((p.comprometido || {})[g] || 0) + ((p.predicho || {})[g] || 0)) / 1e6;
      const cob = pf.map(p => vg(p, 'cobranzas')), pag = pf.map(p => -vg(p, 'proveedores') - vg(p, 'cheques_propios'));
      const neto = pf.map(p => GR.filter(g => g !== 'internos').reduce((a, g) => a + vg(p, g), 0));
      G.barras(u('comp'), { cats: pf.map(p => p.n), series: [{ n: 'Flujo neto del período', d: neto, colores: neto.map(v => v >= 0 ? G.C.sube : G.C.baja),
          tips: pf.map((p, i) => G.tTip(p.n, [['Cobranzas de clientes', F.mu(cob[i])], ['Pagos a proveedores (con cheques propios)', F.mu(pag[i])], ['Cobertura cobranzas ÷ pagos', pag[i] ? (cob[i] / pag[i]).toFixed(2).replace('.', ',') + ' veces' : '–'],
            ['Flujo neto (todas las causas)', F.mu(neto[i])], ['Ya comprometido (con documento)', F.mu(sumG(p.comprometido) / 1e6)], ['Saldo proyectado al cierre', p.saldo_proy != null ? F.mu(p.saldo_proy / 1e6) : '–']], 'Barras: lo que entra menos lo que sale. Líneas: cobranzas y pagos a proveedores, para ver cuál manda.')) }] },
        { unidad: 'M', medida: 'Flujo proyectado: neto, cobranzas y pagos a proveedores', cero: true,
          lineas: [{ n: 'Cobranzas de clientes', d: cob, color: '#006BA2' }, { n: 'Pagos a proveedores', d: pag, color: '#E07B00' }, { n: 'Saldo proyectado', d: pf.map(p => p.saldo_proy != null ? p.saldo_proy / 1e6 : null), color: '#121212', punteada: true }] });
      // tabla
      const fila = (n, f, cls) => `<tr class="${cls || ''}"><td class="izq">${n}</td>${P.map(p => { const v = f(p); return `<td class="${v == null ? '' : F.signo(v)}">${v == null ? '' : F.usd(v)}</td>`; }).join('')}</tr>`;
      $(u('t')).innerHTML = `<table class="t compacta"><thead><tr><th>USD</th>${P.map(p => `<th title="${p.d} a ${p.h}">${p.n}</th>`).join('')}</tr></thead><tbody>
        ${fila('Saldo inicial real', p => p.saldo_ini_real, 'sub')}
        <tr class="grupo"><td colspan="${P.length + 1}">Real</td></tr>${GR.map(g => fila(NG[g], p => p.real && p.real[g] != null ? p.real[g] : null)).join('')}${fila('Diferencia de cambio sobre saldos en pesos', p => p.reval)}
        <tr class="grupo"><td colspan="${P.length + 1}">Proyectado</td></tr>${fila('Comprometido: cheques propios ya emitidos', p => Object.keys(p.comprometido || {}).length ? sumG(p.comprometido) : null)}
        ${GR.map(g => fila('Predicho · ' + NG[g], p => p.predicho && p.predicho[g] != null ? p.predicho[g] : null)).join('')}
        ${fila('Saldo final real', p => p.saldo_real, 'tot')}${fila('Saldo final proyectado', p => p.saldo_proy, 'tot')}${fila('Diferencia real − proyectado', p => p.dif, 'sub')}</tbody></table>
        <p class="nota" style="margin-top:8px"><b>Cómo se proyecta.</b> Lo <b>comprometido</b> es lo que al cierre ya tiene documento y fecha: los cheques propios emitidos se debitan el día de su fecha. Lo <b>predicho</b> sale de dos redes neuronales entrenadas con ${d.n_cortes} cierres de mes desde 2011 (${d.historia[0]} a ${d.historia[1]}, día por día). La primera pronostica el <b>saldo</b>: parte del mismo tramo del año anterior (la estacionalidad de la campaña) y lo corrige con el saldo contra su nivel habitual, la tendencia, los cheques propios ya emitidos, la cartera de cheques por vencer, deudores y proveedores. La segunda reparte ese total entre las <b>causas</b> según el calendario (día de la semana y del mes, fin de mes, feriados) y la historia de cada una; se reparten el total porque cobranzas y pagos a proveedores se mueven juntos (los cheques que entran se endosan). <b>Aprende del error</b>: a cada cierre mide cuánto se equivocaron los pronósticos anteriores ya realizados y corrige una parte, y combina la red con la referencia en la proporción que mejor funcionó hasta ese cierre. Todo se probó como en la realidad: cada ejercicio se pronosticó sólo con lo que se sabía al empezarlo. <b>Qué esperar:</b> la caja de DESAB tiene muchos movimientos grandes y puntuales que nadie puede anticipar; el pronóstico acierta la tendencia y la estacionalidad, no el día exacto de un pago extraordinario.</p>
        ${erroresTabla(e)}`;
    };
    const erroresTabla = e => { const H = ['7', '30', '90', '180', '365'], K = [['final', 'Pronóstico final (red, corrección por el error y combinación)'], ['red', 'Red neuronal sola'], ['lineal', 'Regresión lineal (referencia)'], ['anio_anterior', 'Repetir el mismo tramo del año anterior'], ['sin_cambio', 'Suponer que el saldo no cambia']];
      return `<table class="t" style="max-width:780px"><thead><tr><th>Error absoluto medio del saldo (M USD), prueba fuera de muestra</th>${H.map(h => `<th>${h} días</th>`).join('')}</tr></thead><tbody>${K.map(([k, n]) => `<tr><td class="izq">${n}</td>${H.map(h => `<td>${e[h] && e[h][k] ? F.n(e[h][k].mae * 100) / 100 : '–'}</td>`).join('')}</tr>`).join('')}</tbody></table>`; };
    const recargar = () => { $(u('k')).innerHTML = '<div class="cargando">Proyectando…</div>'; pinta().catch(e => error(cont, e)); };
    onSeg(id + '-a', v => { st.agr = v; recargar(); });
    cont.querySelector('.ctrl').addEventListener('change', ev => {
      if (ev.target.id === id + '-d') st.desde = ev.target.value; else if (ev.target.id === id + '-h') st.hasta = ev.target.value;
      else if (ev.target.id === id + '-c') { st.corte = ev.target.value; st.hasta = ''; }
      recargar();
    });
    $$('button[data-r]', cont).forEach(b => b.onclick = () => { if (b.dataset.r === 'todo') { st.desde = '2010-07-01'; st.agr = 'anio'; } else { st.desde = ''; st.agr = 'mes'; } st.hasta = '';
      $$('#' + id + '-a button').forEach(x => x.classList.toggle('act', x.dataset.v === st.agr)); recargar(); });
    await pinta();
  }

  async function vCaja(app) {
    let periodo = S.mes;
    const ops = [];
    for (let i = 0; i < 6; i++) ops.push(sumaMes(S.serie.ultimo, 1 - i));
    app.innerHTML = `${encab('Tesorería', 'La caja, día por día', 'Flujo de fondos directo: cobranzas, cheques, tarjetas, granos y préstamos que entran; proveedores, productores, sueldos, impuestos y deuda que salen; y los movimientos internos entre cuentas propias. Todo en USD (las cuentas en pesos al tipo de cambio de la foto).')}
      <div class="regla-roja"></div><div class="sobre">Proyección</div><h2 class="tit2" style="margin-top:0">La caja que viene, contra la que fue</h2>
      <div id="k-proy"><div class="cargando">Proyectando…</div></div>
      <div class="regla-roja"></div><div class="sobre">Detalle</div><h2 class="tit2" style="margin-top:0">La caja diaria, concepto por concepto</h2>
      <div id="k-decision"></div>
      <div class="ctrl">Período <select id="k-p">${ops.map(m => `<option value="${m}" ${m === periodo ? 'selected' : ''}>${F.mesL(m)}</option>`).join('')}<option value="sem4">Próximas cuatro semanas</option></select><span class="nota">Tocá un concepto para ver su apertura.</span></div>
      <div id="k-c"><div class="cargando">Leyendo la caja…</div></div>`;
    const pintar = async () => {
      const q = periodo === 'sem4' ? 'semanas=4' : 'mes=' + periodo;
      const d = await cache('caja:' + q, () => api('/api/tesoreria/directo?' + q));
      const v = d.vista, fe = d.fechas, con = d.conceptos.filter(c => v.filas[c.id]);
      const suma = g => fe.map((_, i) => con.filter(c => c.grupo === g).reduce((a, c) => a + (v.filas[c.id][i] || 0), 0));
      const ing = suma('ingresos'), egr = suma('egresos');
      const tI = ing.reduce((a, b) => a + b, 0), tE = egr.reduce((a, b) => a + b, 0);
      $('#k-c').innerHTML = `<div class="kpis">${kpi('Saldo inicial', F.usd(v.saldo_inicial), F.mesL(fe[0].slice(0, 7)))}${kpi('Ingresos', F.usd(tI), 'cobranzas, granos, préstamos')}${kpi('Egresos', F.usd(tE), 'proveedores, sueldos, impuestos, deuda')}${kpi('Saldo final', F.usd(v.saldo[v.saldo.length - 1]), fe[fe.length - 1])}${kpi('Saldo mínimo', F.usd(Math.min(...v.saldo)), fe[v.saldo.indexOf(Math.min(...v.saldo))])}</div>
        <div class="rejilla r12" style="margin-top:14px">${graf('k-s0', 'El saldo', 'M USD al cierre de cada día', 'Fuente: Tesorería · flujo directo, conciliado con el mayor', 'alto')}${graf('k-g', 'Lo que entra y lo que sale', 'M USD por día · tocá un día para ver sus conceptos', '', 'alto', ley([['Ingresos', G.C.sube], ['Egresos', G.C.baja]]))}</div>
        <div class="tabla-env" id="k-t" style="margin-top:12px"></div>`;
      const c = G.barras('#k-g', { cats: fe.map(x => x.slice(8) + '/' + x.slice(5, 7)), series: [{ n: 'Ingresos', d: ing.map(x => x / 1e6), color: G.C.sube, apilado: true, pila: 'f', tips: fe.map((x, i) => tipDia(i)) }, { n: 'Egresos', d: egr.map(x => x / 1e6), color: G.C.baja, apilado: true, pila: 'f', tips: fe.map((x, i) => tipDia(i)) }] },
        { unidad: 'M', ancho: 16 });
      G.lineas('#k-s0', { x: fe, series: [{ n: 'Saldo', d: v.saldo.map(x => x / 1e6), color: G.C.real, area: true }] }, { unidad: 'M', escala: true, xFmt: x => x.slice(8) + '/' + x.slice(5, 7), tip: i => tipDia(i) });
      function tipDia(i) { const top = con.map(c => [c.n, v.filas[c.id][i] || 0]).filter(x => Math.abs(x[1]) > 1).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 8); return G.tTip(fe[i] + (d.habil && !d.habil[i] ? ' (no hábil)' : ''), [['Ingresos', F.usd(ing[i])], ['Egresos', F.usd(egr[i])], ['Saldo', F.usd(v.saldo[i])]].concat(top.map(x => [x[0], F.usd(x[1])])), 'Los ocho conceptos más grandes del día.'); }
      const dias = fe.map((x, i) => i).filter(i => !d.habil || d.habil[i]);
      $('#k-t').innerHTML = `<table class="t"><thead><tr><th>Concepto</th>${dias.map(i => `<th>${fe[i].slice(8)}/${fe[i].slice(5, 7)}</th>`).join('')}<th>Total</th></tr></thead><tbody>
        ${['ingresos', 'egresos', 'internos'].map(g => `<tr class="grupo"><td>${g[0].toUpperCase() + g.slice(1)}</td>${dias.map(() => '<td></td>').join('')}<td></td></tr>` + con.filter(c => c.grupo === g).map(c => { const t = v.filas[c.id].reduce((a, b) => a + (b || 0), 0); return Math.abs(t) < 1 && !v.filas[c.id].some(x => Math.abs(x || 0) > 1) ? '' : `<tr class="clic" data-c="${c.id}"><td>${esc(c.n)}</td>${dias.map(i => `<td class="${F.signo(v.filas[c.id][i])}">${Math.abs(v.filas[c.id][i] || 0) < 1 ? '' : F.usd(v.filas[c.id][i])}</td>`).join('')}<td><b>${F.usd(t)}</b></td></tr>`; }).join('')).join('')}
        <tr class="tot"><td>Saldo</td>${dias.map(i => `<td>${F.usd(v.saldo[i])}</td>`).join('')}<td></td></tr></tbody></table>`;
      $$('#k-t tr.clic').forEach(r => r.onclick = () => { const cc = con.find(x => x.id === r.dataset.c); D.abrir(cc.n, async el => {
        const subs = (v.subs[cc.id] || []).map(s => ({ n: s.n || s.k, t: s.v.reduce((a, b) => a + (b || 0), 0), v: s.v })).sort((a, b) => Math.abs(b.t) - Math.abs(a.t));
        el.innerHTML = `<h3>${esc(cc.n)}</h3><p class="nota">${esc(cc.grupo)} · ${subs.length} aperturas</p>${graf('k-s', 'Apertura', 'USD del período', '', 'alto')}<div class="tabla-env"><table class="t"><thead><tr><th>Apertura</th><th>Total</th>${dias.map(i => `<th>${fe[i].slice(8)}</th>`).join('')}</tr></thead><tbody>${subs.slice(0, 80).map(s => `<tr><td>${esc(s.n.slice(0, 50))}</td><td><b>${F.usd(s.t)}</b></td>${dias.map(i => `<td>${Math.abs(s.v[i] || 0) < 1 ? '' : F.usd(s.v[i])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
        const tt = subs.slice(0, 20); G.barras('#k-s', { cats: tt.map(s => s.n.slice(0, 40)), series: [{ n: 'USD', d: tt.map(s => s.t / 1e6), colores: tt.map(s => s.t >= 0 ? G.C.sube : G.C.baja) }] }, { horizontal: true, etiq: 240 });
      }); });
    };
    seccionProyeccion($('#k-proy')).catch(e => error($('#k-proy'), e));
    if (window.FLUJO_EMBED) window.FLUJO_EMBED($('#k-decision'), { encab, kpi, graf });   // flujo de bancos hasta jun-27 con su decisión (flujo_bancos.js)
    $('#k-p').onchange = () => { periodo = $('#k-p').value; $('#k-c').innerHTML = '<div class="cargando">Leyendo la caja…</div>'; pintar().catch(e => error($('#k-c'), e)); };
    await pintar();
  }

  // ================================================================== 6 · ESTADOS CONTABLES RT 54
  async function vEecc(app) {
    let alcance = 'mes';
    app.innerHTML = `${encab('Estados contables · RT 54 FACPCE', 'Mes, trimestre y ejercicio, comparados con el mismo período del año anterior', 'Con el formato de los estados de DESAB (balances 2024, 2025 y 2026 de Marcos Miretti). El estado de resultados se compara con el mismo período del año anterior reexpresado a la moneda del cierre; la situación patrimonial, con el cierre del ejercicio anterior, como pide la RT 54. Cada línea abre sus cuentas, sus asientos y el comprobante.')}
      ${provisorio()}
      <div class="ctrl">Período ${seg('e-a', [['mes', 'Mes'], ['trimestre', 'Trimestre'], ['ejercicio', 'Ejercicio a la fecha']], alcance)}<span class="nota">al ${F.mesL(S.mes)}</span><a class="btn" id="e-x" style="margin-left:auto">Exportar a Excel</a></div>
      <div id="e-c"><div class="cargando">Leyendo los estados (la app de cierre reexpresa con el índice FACPCE)…</div></div>`;
    const pintar = async () => {
      $('#e-x').href = `/api/pentagono/eecc.xlsx?h=${S.mes}&alcance=${alcance}`;
      const d = await cache(`eecc:${S.mes}:${alcance}`, () => api(`/api/pentagono/eecc?h=${S.mes}&alcance=${alcance}`));
      const fm = d.formato, ER = d.er, EA = d.er_ant || {}, ES = d.esp, EP = d.esp_ant || {};
      // escala de los gráficos según el tamaño de las cifras: en los ejercicios viejos, miles de millones de pesos de cierre redondean a cero
      const vmax = Math.max(1, ...Object.values(ER).concat(Object.values(EA)).map(v => Math.abs(+v || 0)));
      const [ESC, ESCT] = vmax >= 1e10 ? [1e9, 'Miles de millones de pesos'] : vmax >= 1e7 ? [1e6, 'Millones de pesos'] : [1e3, 'Miles de pesos'];
      const lin = (filas, cur, ant, tipo, sgnFav) => filas.map(([k, t, nota, cls]) => {
        const a = cur[k], b = ant[k]; if (a == null && b == null) return '';
        const dv = (a || 0) - (b || 0), pct = b ? dv / Math.abs(b) : null, tot = cls && cls !== 'linea';
        return `<tr class="clic ${tot ? 'sub' : ''}" data-k="${esc(k)}" data-t="${tipo}"><td>${esc(t)}${nota ? ` <span class="chico">${esc(nota)}</span>` : ''}</td><td>${F.ars(a)}</td><td>${F.ars(b)}</td><td class="${dv * sgnFav >= 0 ? 'pos' : 'neg'}">${F.ars(dv)}</td><td>${pct == null ? '–' : F.vp(pct)}</td></tr>`;
      }).join('');
      const tot = (t, a, b) => `<tr class="tot"><td>${t}</td><td>${F.ars(a)}</td><td>${F.ars(b)}</td><td>${F.ars((a || 0) - (b || 0))}</td><td>${b ? F.vp(((a || 0) - b) / Math.abs(b)) : '–'}</td></tr>`;
      const T = d.tot || {}, TA = d.tot_ant || {};
      $('#e-c').innerHTML = `<div class="kpis">${kpi('Ventas netas', F.ars(ER['Ventas netas de bienes y servicios']), 'mismo período anterior ' + F.ars(EA['Ventas netas de bienes y servicios']))}${kpi('Ganancia bruta', F.ars(ER['Ganancia bruta']), 'anterior ' + F.ars(EA['Ganancia bruta']))}${kpi('Resultado del período', F.ars(ER['Resultado del ejercicio']), 'anterior ' + F.ars(EA['Resultado del ejercicio']), (ER['Resultado del ejercicio'] || 0) >= 0 ? 'ok' : 'no')}${kpi('Patrimonio neto', F.ars(T['Patrimonio neto']), 'al ' + esc(d.col))}${kpi('Inflación del año', F.p((d.contexto || {}).inflacion_anual), esc((d.contexto || {}).fuente || ''))}</div>
        <p class="nota">${esc(d.titulo)} · ${esc(d.base_texto || '')}. Comparativo de resultados: ${esc(d.col_ant_er)} (coeficiente ${F.x(d.coef_ant_er)}). Comparativo patrimonial: ${esc(d.col_ant_esp)}.</p>
        <div class="rejilla r2" style="margin-top:12px">${graf('e-wf', 'Estado de resultados', ESCT + ' de ' + esc(d.fecha) + ' · de las ventas al resultado', '', 'alto')}${graf('e-cmp', 'Contra el mismo período del año anterior', ESCT + ' de ' + esc(d.fecha) + ' (reexpresados)', '', 'alto', ley([['Período actual', G.C.real], ['Mismo período anterior', G.C.ant]]))}</div>
        <div class="rejilla" style="margin-top:16px">
          <div><h2 class="tit2">Estado de resultados</h2><div class="tabla-env"><table class="t"><thead><tr><th></th><th>${esc(d.col)}</th><th>${esc(d.col_ant_er)}</th><th>Variación</th><th>%</th></tr></thead><tbody>${lin(fm.er, ER, EA, 'er', 1)}</tbody></table></div></div>
          <div><h2 class="tit2">Situación patrimonial</h2><div class="tabla-env"><table class="t"><thead><tr><th></th><th>${esc(d.col)}</th><th>${esc(d.col_ant_esp)}</th><th>Variación</th><th>%</th></tr></thead><tbody>
            <tr class="grupo"><td colspan="5">Activo corriente</td></tr>${lin(fm.esp_ac, ES, EP, 'esp', 1)}${tot('Total activo corriente', T['Activo corriente'], TA['Activo corriente'])}
            <tr class="grupo"><td colspan="5">Activo no corriente</td></tr>${lin(fm.esp_anc, ES, EP, 'esp', 1)}${tot('Total del activo', T['Activo'], TA['Activo'])}
            <tr class="grupo"><td colspan="5">Pasivo corriente</td></tr>${lin(fm.esp_pc, ES, EP, 'esp', -1)}${tot('Total pasivo corriente', T['Pasivo corriente'], TA['Pasivo corriente'])}
            <tr class="grupo"><td colspan="5">Pasivo no corriente</td></tr>${lin(fm.esp_pnc, ES, EP, 'esp', -1)}${tot('Total del pasivo', T['Pasivo'], TA['Pasivo'])}${tot('Patrimonio neto', T['Patrimonio neto'], TA['Patrimonio neto'])}</tbody></table></div></div></div>`;
      const corto = t => t.replace(/^- /, '').replace(/Ventas Netas de Bienes y Servicios/i, 'Ventas').replace(/Costo de Bienes Vendidos.*/i, 'Costo').replace(/Comisiones por operaciones.*/i, 'Comisiones CyO')
        .replace(/Otros Resultados p\/Ventas.*/i, 'Otros por ventas').replace(/Gastos de /i, '').replace(/Resultados Financieros.*/i, 'Financieros y RECPAM').replace(/Res p\/Part.*/i, 'Participaciones').replace(/Otros Ingresos y Egresos/i, 'Otros').replace(/Impuesto a las Ganancias/i, 'Ganancias');
      const lineasER = fm.er.filter(([k, , , cls]) => (!cls || cls === 'linea') && ER[k] != null && Math.abs(ER[k]) > 1);
      const ultER = fm.er[fm.er.length - 1];
      const pasosER = lineasER.map(([k, t], i) => ({ n: corto(t), v: ER[k] / ESC, total: i === 0, k, tip: G.tTip(t, [['Período', F.ars(ER[k])], ['Mismo período anterior', F.ars(EA[k])], ['Variación', F.ars((ER[k] || 0) - (EA[k] || 0))]], 'Tocá para ver sus cuentas.') }))
        .concat([{ n: 'Resultado', v: (ER[ultER[0]] || 0) / ESC, total: true, color: (ER[ultER[0]] || 0) >= 0 ? G.C.sube : G.C.baja, k: ultER[0], tip: G.tTip(ultER[1], [['Período', F.ars(ER[ultER[0]])], ['Mismo período anterior', F.ars(EA[ultER[0]])]]) }]);
      G.cascada('#e-wf', pasosER, { unidad: 'e', medida: 'Ventas → resultado (' + ESCT.toLowerCase() + ')', periodo: d.titulo || '', nota: ESCT, alClic: p => abrirLinea(p.k, 'er') });
      const comp = fm.er.filter(([k, , , cls]) => !cls || cls === 'linea').filter(([k]) => ER[k] || EA[k]);
      G.barras('#e-cmp', { cats: comp.map(([, t]) => t.slice(0, 30)), series: [{ n: 'Actual', d: comp.map(([k]) => (ER[k] || 0) / ESC), tipo: 'real' }, { n: 'Anterior', d: comp.map(([k]) => (EA[k] || 0) / ESC), tipo: 'ant' }] }, { horizontal: true, unidad: 'e', medida: 'Período actual contra el mismo período anterior (' + ESCT.toLowerCase() + ')', etiq: 200, alClic: j => abrirLinea(comp[j][0], 'er') });
      $$('#e-c tr.clic').forEach(r => r.onclick = () => abrirLinea(r.dataset.k, r.dataset.t));
      function abrirLinea(k, tipo) {
        const det = (tipo === 'er' ? d.det_er : d.det_esp) || {}, cc = (det[k] || []).slice().sort((a, b) => Math.abs(b.importe) - Math.abs(a.importe));
        D.abrir(k, async el => {
          el.innerHTML = `<h3>${esc(k)}</h3><p class="nota">${esc(d.titulo)} · ${cc.length} cuentas · pesos de ${esc(d.fecha)} (nominal + reexpresión).</p><div class="tabla-env"><table class="t"><thead><tr><th>Cuenta</th><th>Importe</th><th>Nominal</th><th>Reexpresión</th></tr></thead><tbody>${cc.map(x => `<tr class="clic" data-c="${esc(x.cuenta)}"><td>${esc(x.cuenta)} ${esc(x.nombre)}</td><td>${F.ars(x.importe)}</td><td>${F.ars(x.nominal)}</td><td>${F.ars(x.reexpresion)}</td></tr>`).join('')}</tbody></table></div>`;
          $$('tr.clic', el).forEach(r => r.onclick = () => D.sumar(r.dataset.c, async e2 => {
            const x = await api(`/api/pentagono/eecc/cuenta?cta=${encodeURIComponent(r.dataset.c)}&h=${S.mes}&alcance=${alcance}&tipo=${tipo}`);
            const ff = x.filas || x.asientos || [];
            e2.innerHTML = `<h3>${esc(r.dataset.c)} ${esc(x.nombre || '')}</h3><p class="nota">${ff.length} renglones${x.paginas > 1 ? ' (página 1 de ' + x.paginas + ')' : ''} · ${esc(x.explicacion || '')}</p><div class="tabla-env"><table class="t"><thead><tr><th>Fecha</th><th>Asiento</th><th>Concepto</th><th>Tercero</th><th>Nominal</th><th>Coef.</th><th>Reexpresado</th></tr></thead><tbody>${ff.map(a => `<tr class="clic" data-id="${a.idasiento || a.id || a.asiento}"><td>${esc(a.fecha || '')}</td><td>${esc(a.nro || '')}</td><td class="izq">${esc(String(a.concepto || '').slice(0, 46))}</td><td class="izq">${esc(String(a.tercero || '').slice(0, 28))}</td><td>${F.ars(a.neto)}</td><td>${F.x(a.coef)}</td><td>${F.ars(a.reexpresado)}</td></tr>`).join('')}</tbody></table></div>`;
            $$('tr.clic', e2).forEach(z => z.onclick = () => D.sumar('Asiento', nivelComprobante(z.dataset.id)));
          }));
        });
      }
    };
    onSeg('e-a', v => { alcance = v; $('#e-c').innerHTML = '<div class="cargando">Leyendo los estados…</div>'; pintar().catch(e => error($('#e-c'), e)); });
    await pintar().catch(e => error($('#e-c'), e));
  }

  // ================================================================== 7 · TABLERO TRADICIONAL (con períodos iguales)
  async function vTradicional(app) {
    const d = await cache('dir', () => api('/estados/api/direccion'));
    const M = d.m, R = d.r, i0 = M.indexOf(S.mes) >= 0 ? M.indexOf(S.mes) : M.length - 1;
    let per = 'mes';
    const L = [['V', 'Ventas netas', 'Ventas'], ['CV', 'Costo de ventas', 'Costo de ventas'], ['MB', 'Margen bruto', null], ['OI', 'Otros ingresos operativos', 'Bonificaciones de proveedores|Recuperos y servicios|Otros ingresos operativos'],
      ['GV', 'Gastos variables', 'Gastos variables'], ['GF', 'Gastos fijos', 'Sueldos y cargas|Gastos fijos'], ['GO', 'Gastos semifijos y no recurrentes', 'Gastos semifijos y no recurrentes'], ['EBITDA', 'EBITDA', null],
      ['AM', 'Amortizaciones', 'Amortizaciones'], ['EBIT', 'Resultado operativo (EBIT)', null], ['RF', 'Resultados financieros', null], ['IG', 'Impuesto a las ganancias', null], ['UN', 'Utilidad neta', null]];
    const v = (k, i) => {
      const g = x => (R[x] || [])[i] || 0;
      if (k === 'MB') return g('V') + g('CV');
      if (k === 'EBITDA') return ['V', 'CV', 'OI', 'CI', 'GV', 'GF', 'GO'].reduce((a, x) => a + g(x), 0);
      if (k === 'EBIT') return v('EBITDA', i) + g('AM');
      if (k === 'UN') return v('EBIT', i) + g('RF') + g('IG');
      return g(k);
    };
    const rango = (i, p) => { const m = M[i]; if (p === 'mes') return [i]; if (p === 'trim') { const q0 = i - ((+m.slice(5, 7) - 7 + 12) % 3); return Array.from({ length: i - q0 + 1 }, (_, j) => q0 + j); } const e0 = M.indexOf(`${ej(m) - 1}-07`); return Array.from({ length: i - e0 + 1 }, (_, j) => e0 + j); };
    const sumR = (k, ii) => ii.reduce((a, i) => a + v(k, i), 0);
    app.innerHTML = `${encab('Tablero de la Dirección · ' + F.mesL(M[i0]), 'Los números que la Dirección ya mira, comparados con iguales', 'Réplica del tablero que DESAB lleva a la Dirección (serie mensual desde 2010, miles de USD). Siempre se compara contra el mismo período del año anterior: el mes contra el mismo mes, el trimestre contra el mismo trimestre y el acumulado del ejercicio contra el mismo acumulado. En dólares no hace falta reexpresar; los estados en pesos ajustados están en «Estados RT 54».')}
      ${provisorio()}
      <div class="ctrl">Comparar ${seg('t-p', [['mes', 'Mes'], ['trim', 'Trimestre a la fecha'], ['ej', 'Ejercicio a la fecha']], per)}<span class="nota">Tocá una línea para abrirla por centro de costo, sucursal, cuenta y comprobante.</span></div>
      <div id="t-c"></div>`;
    const pintar = () => {
      const ii = rango(i0, per), jj = ii.map(i => i - 12).filter(i => i >= 0);
      const lbl = per === 'mes' ? F.mesL(M[i0]) : per === 'trim' ? 'Trimestre a ' + F.mes(M[i0]) : 'Ejercicio a ' + F.mes(M[i0]);
      const lblA = per === 'mes' ? F.mesL(M[i0 - 12]) : per === 'trim' ? 'Mismo trimestre ' + F.mes(M[i0 - 12]) : 'Mismo acumulado ' + F.mes(M[i0 - 12]);
      const filas = L.map(([k, t, g]) => ({ k, t, g, a: sumR(k, ii), b: sumR(k, jj) }));
      const vta = filas[0].a, vtb = filas[0].b;
      $('#t-c').innerHTML = `<div class="kpis">${['V', 'MB', 'EBITDA', 'EBIT', 'UN'].map(k => { const x = filas.find(y => y.k === k); return kpi(x.t, F.usd(x.a * 1e3), `${lblA}: ${F.usd(x.b * 1e3)} · ${x.b ? F.vp((x.a - x.b) / Math.abs(x.b)) : '–'}${k !== 'V' ? ' · ' + F.p(x.a / vta) + ' de la venta' : ''}`, x.a >= x.b ? 'ok' : 'no'); }).join('')}</div>
        <div class="rejilla r2" style="margin-top:14px">${graf('t-wf', 'De las ventas a la utilidad', lbl + ' · miles de USD', 'Fuente: Tablero Dirección (estados/direccion_hist.py) sobre Clarion', 'alto')}${graf('t-cmp', lbl + ' contra ' + lblA, 'Miles de USD · IBCS: real negro, año anterior gris', '', 'alto', ley([['Actual', G.C.real], ['Año anterior', G.C.ant]]))}</div>
        <div class="tabla-env" style="margin-top:12px"><table class="t"><thead><tr><th>Línea (miles de USD)</th><th>${lbl}</th><th>% venta</th><th>${lblA}</th><th>% venta</th><th>Variación</th><th>%</th></tr></thead><tbody>
          ${filas.map(x => `<tr class="${x.g ? 'clic' : 'sub'}" data-k="${x.k}"><td>${x.t}</td><td>${F.n(x.a)}</td><td>${F.p(x.a / vta)}</td><td>${F.n(x.b)}</td><td>${F.p(x.b / vtb)}</td><td class="${x.a - x.b >= 0 ? 'pos' : 'neg'}">${F.n(x.a - x.b)}</td><td>${x.b ? F.vp((x.a - x.b) / Math.abs(x.b)) : '–'}</td></tr>`).join('')}</tbody></table></div>
        <div class="rejilla r2" style="margin-top:18px">${graf('t-rub', 'Ventas por rubro', 'Miles de USD por mes · ' + horTxt(), '', 'alto', ley([['Fitosanitarios', G.C.s[0], 'lin'], ['Fertilizantes', G.C.s[2], 'lin'], ['Semillas', G.C.s[3], 'lin'], ['Varios', G.C.s[7], 'lin']]))}${graf('t-mg', 'Margen bruto y EBITDA', '% de la venta, 12 meses móviles · ' + horTxt(), '', 'alto', ley([['Margen bruto', G.C.real, 'lin'], ['EBITDA', G.C.s[0], 'lin']]))}</div>`;
      const desde = M[ii[0]], hasta = M[ii[ii.length - 1]];
      const abrir = k => { const x = L.find(y => y[0] === k); if (x && x[2]) D.abrir(x[1] + ' · ' + lbl, nivelExplorador(x[2].split('|'), desde, hasta)); };
      const wf = [{ n: 'Ventas', v: filas[0].a, total: true, k: 'V' }, { n: 'Costo', v: filas[1].a, k: 'CV' }, { n: 'Margen bruto', v: filas[2].a, total: true }, { n: 'Otros ingresos', v: filas[3].a, k: 'OI' }, { n: 'Variables', v: filas[4].a, k: 'GV' }, { n: 'Fijos', v: filas[5].a, k: 'GF' }, { n: 'Semifijos', v: filas[6].a, k: 'GO' },
        { n: 'EBITDA', v: filas[7].a, total: true }, { n: 'Amortiz.', v: filas[8].a, k: 'AM' }, { n: 'EBIT', v: filas[9].a, total: true }, { n: 'Financieros', v: filas[10].a }, { n: 'Ganancias', v: filas[11].a }, { n: 'Utilidad neta', v: filas[12].a, total: true }];
      const ant = { 'Ventas': 0, 'Costo': 1, 'Margen bruto': 2, 'Otros ingresos': 3, 'Variables': 4, 'Fijos': 5, 'Semifijos': 6, 'EBITDA': 7, 'Amortiz.': 8, 'EBIT': 9, 'Financieros': 10, 'Ganancias': 11, 'Utilidad neta': 12 };
      wf.forEach(p => p.tip = G.tTip(p.n, [[lbl, F.usd(p.v * 1e3)], ['% de la venta', F.p(p.v / vta)], [lblA, F.usd(filas[ant[p.n]].b * 1e3)]], p.k ? 'Tocá para abrirlo hasta el comprobante.' : ''));
      G.cascada('#t-wf', wf, { unidad: 'n', rot: 30, alClic: p => p.k && abrir(p.k) });
      const sel = filas.filter(x => x.k !== 'IG');
      G.barras('#t-cmp', { cats: sel.map(x => x.t), series: [{ n: 'Actual', d: sel.map(x => x.a), tipo: 'real' }, { n: 'Año anterior', d: sel.map(x => x.b), tipo: 'ant' }] }, { horizontal: true, unidad: 'n', etiq: 190, alClic: j => abrir(sel[j].k) });
      $$('#t-c tr.clic').forEach(r => r.onclick = () => abrir(r.dataset.k));
      const u24 = M.map((m, i) => i).filter(i => M[i] >= desdeHor() && i <= i0);
      G.lineas('#t-rub', { x: u24.map(i => M[i]), series: ['Fitosanitarios', 'Fertilizantes', 'Semillas', 'Varios'].map((r, j) => ({ n: r, d: u24.map(i => (R['V_' + r] || [])[i] || 0), color: [G.C.s[0], G.C.s[2], G.C.s[3], G.C.s[7]][j] })) }, { unidad: 'n', xFmt: F.mes });
      const r12 = (k, i) => { let a = 0; for (let j = i - 11; j <= i; j++) a += v(k, j); return a; };
      const u60 = M.map((m, i) => i).filter(i => M[i] >= desdeHor() && i <= i0 && i >= 11);
      G.lineas('#t-mg', { x: u60.map(i => M[i]), series: [{ n: 'Margen bruto', d: u60.map(i => r12('MB', i) / r12('V', i)), color: G.C.real }, { n: 'EBITDA', d: u60.map(i => r12('EBITDA', i) / r12('V', i)), color: G.C.s[0] }] }, { unidad: 'p', xFmt: F.mes, cero: true });
    };
    pintar();
    onSeg('t-p', p => { per = p; pintar(); });
  }

  // ================================================================== 8 · BIENES DE USO
  async function vBienes(app) {
    let mes = S.mes;
    app.innerHTML = `${encab('Bienes de uso', 'Amortización del mes y su asiento', 'Reproduce la planilla de DESAB (base Holistor): valor contable reexpresado con el índice FACPCE ÷ vida útil, con el año de alta completo; en dólares sobre el costo de adquisición. Se asigna a la sucursal y al responsable de la hoja «Base asignación» y a la cuenta de gasto de la hoja «Contabilidad»; la contrapartida es la amortización acumulada de cada tipo de bien.')}
      ${provisorio()}
      <div class="ctrl">Mes <select id="u-m">${Array.from({ length: 24 }, (_, i) => sumaMes('2025-07', i)).map(m => `<option value="${m}" ${m === mes ? 'selected' : ''}>${F.mesL(m)}</option>`).join('')}</select><a class="btn roja" id="u-x">Exportar el asiento (Excel)</a></div>
      <div id="u-c"><div class="cargando">Calculando…</div></div>`;
    const serieP = cache('bu-serie', () => api('/api/pentagono/bienes/serie?desde=2025-07&hasta=2027-06'));
    const pintar = async () => {
      $('#u-x').href = '/api/pentagono/bienes/asiento.xlsx?mes=' + mes;
      const d = await api('/api/pentagono/bienes?mes=' + mes);
      $('#u-c').innerHTML = `<div class="kpis">${kpi('Amortización del mes', F.ars(d.total_pesos), 'moneda de ' + F.mesL(mes))}${kpi('En dólares', 'USD ' + F.usd(d.total_usd), 'sobre costo de adquisición')}${kpi('Bienes que amortizan', F.n(new Set(d.filas.map(x => x.bien)).size), d.filas.length + ' asignaciones')}${kpi('Coeficiente FACPCE', F.x(d.coef), 'sobre junio 2026')}${kpi('Sin cuenta de gasto', F.n(d.sin_cuenta), F.ars(d.sin_cuenta_pesos), d.sin_cuenta ? 'av' : 'ok')}</div>
        <div class="rejilla r3" style="margin-top:14px">${graf('u-tipo', 'Por tipo de bien', 'USD del mes', '', 'alto')}${graf('u-suc', 'Por sucursal', 'USD del mes · tocá para ver sus bienes', '', 'alto')}${graf('u-ser', 'Mes a mes', 'USD · EJ26 y EJ27', 'Después de junio 2026, bienes con vida útil remanente; las altas nuevas se cargan en la planilla', 'alto')}</div>
        <div class="regla-roja"></div><h2 class="tit2" style="margin-top:0">El asiento del mes</h2><p class="nota">${esc(d.metodo)} ${d.sin_cuenta ? `Hay ${d.sin_cuenta} asignaciones con cuenta «NO TIENE»: completar la hoja Contabilidad antes de cargar.` : ''}</p>
        <div class="tabla-env"><table class="t"><thead><tr><th>Cuenta</th><th>Descripción</th><th>Debe $</th><th>Haber $</th><th>Debe USD</th><th>Haber USD</th></tr></thead><tbody>
          ${d.debe.map(x => `<tr class="clic" data-c="${esc(x.cuenta)}"><td>${esc(x.cuenta)}</td><td class="izq">${esc(x.cuenta_des)}</td><td>${F.n(x.pesos)}</td><td></td><td>${F.n(x.usd)}</td><td></td></tr>`).join('')}
          ${d.haber.map(x => `<tr><td>${esc(x.cuenta)}</td><td class="izq">${esc(x.cuenta_des)}</td><td></td><td>${F.n(x.pesos)}</td><td></td><td>${F.n(x.usd)}</td></tr>`).join('')}
          <tr class="tot"><td></td><td class="izq">Totales</td><td>${F.n(d.debe.reduce((a, x) => a + x.pesos, 0))}</td><td>${F.n(d.haber.reduce((a, x) => a + x.pesos, 0))}</td><td>${F.n(d.debe.reduce((a, x) => a + x.usd, 0))}</td><td>${F.n(d.haber.reduce((a, x) => a + x.usd, 0))}</td></tr></tbody></table></div>`;
      const bienes = filtro => D.abrir(filtro.t, async el => {
        const ff = d.filas.filter(filtro.f).sort((a, b) => b.pesos - a.pesos);
        el.innerHTML = `<h3>${esc(filtro.t)}</h3><p class="nota">${ff.length} bienes · ${F.ars(ff.reduce((a, x) => a + x.pesos, 0))} · USD ${F.usd(ff.reduce((a, x) => a + x.usd, 0))}</p><div class="tabla-env"><table class="t"><thead><tr><th>Bien</th><th>Descripción</th><th>Tipo</th><th>Sucursal</th><th>Responsable</th><th>Alta</th><th>Vida</th><th>Cuenta</th><th>$ del mes</th><th>USD</th></tr></thead><tbody>${ff.map(x => `<tr><td>${esc(x.bien)}</td><td class="izq">${esc(x.desc.slice(0, 40))}</td><td class="izq">${esc(x.tipo)}</td><td class="izq">${esc(x.sucursal)}</td><td class="izq">${esc(x.responsable)}</td><td>${x.mes_alta}/${x.anio_alta}</td><td>${x.vida}</td><td>${esc(x.cuenta)}</td><td>${F.n(x.pesos)}</td><td>${F.n(x.usd)}</td></tr>`).join('')}</tbody></table></div>`;
      });
      G.barras('#u-tipo', { cats: d.por_tipo.map(x => x.tipo), series: [{ n: 'USD', d: d.por_tipo.map(x => x.usd), color: G.C.real, tips: d.por_tipo.map(x => G.tTip(x.tipo, [['USD', F.usd(x.usd)], ['$', F.ars(x.pesos)]], 'Tocá para ver los bienes.')) }] }, { horizontal: true, unidad: 'usd', etiq: 170, alClic: j => bienes({ t: d.por_tipo[j].tipo, f: x => x.tipo === d.por_tipo[j].tipo }) });
      const ps = d.por_sucursal.slice(0, 14);
      G.barras('#u-suc', { cats: ps.map(x => x.sucursal), series: [{ n: 'USD', d: ps.map(x => x.usd), color: G.C.s[0], tips: ps.map(x => G.tTip(x.sucursal, [['USD', F.usd(x.usd)], ['$', F.ars(x.pesos)]])) }] }, { horizontal: true, unidad: 'usd', etiq: 150, alClic: j => bienes({ t: ps[j].sucursal, f: x => x.sucursal === ps[j].sucursal }) });
      $$('#u-c tr.clic').forEach(r => r.onclick = () => bienes({ t: 'Cuenta ' + r.dataset.c, f: x => x.cuenta === r.dataset.c }));
      const s = (await serieP).serie;
      G.barras('#u-ser', { cats: s.map(x => F.mes(x.mes)), series: [{ n: 'USD', d: s.map(x => x.usd), colores: s.map(x => x.mes === mes ? G.C.roja : x.mes <= '2026-06' ? G.C.real : G.C.ant), tips: s.map(x => G.tTip(F.mesL(x.mes), [['USD', F.usd(x.usd)], ['$', F.ars(x.pesos)]].concat(Object.entries(x.por_tipo).map(([k, v]) => [k, F.usd(v)])))) }] }, { unidad: 'usd', ancho: 14, alClic: j => { mes = s[j].mes; $('#u-m').value = mes; pintar(); } });
    };
    $('#u-m').onchange = () => { mes = $('#u-m').value; pintar().catch(e => error($('#u-c'), e)); };
    await pintar();
  }

  // ================================================================== 9 · ORGANIZACIÓN
  async function vOrganizacion(app) {
    const [o, m] = await Promise.all([cache('org', () => api('/api/organizacion/organigrama')), cache('man', () => api('/api/organizacion/manual'))]);
    const nodos = o.nodos || [], hijos = {};
    nodos.forEach(n => (hijos[n.padre || ''] = hijos[n.padre || ''] || []).push(n));
    const puesto = Object.fromEntries((m.puestos || []).map(p => [p.puesto, p]));
    const dot = nodos.filter(n => n.tipo === 'persona').length, vac = nodos.filter(n => n.tipo === 'vacante').length;
    const resp = S.serie.alertas.filter(a => a.activa).map(a => a.responde);
    app.innerHTML = `${encab('Organización', 'Quién hace qué, y quién responde por cada indicador', 'El organigrama vivo de la plataforma con la escala de seis niveles y el manual de puestos: misión, funciones, objetivos con su meta y frecuencia, y lo que cada puesto autoriza. Las alertas del pentágono tienen un responsable: está marcado.')}
      <div class="kpis k4">${kpi('Personas', F.n(dot), 'en el organigrama')}${kpi('Vacantes', F.n(vac), 'a cubrir', vac ? 'av' : 'ok')}${kpi('Puestos con manual', F.n((m.puestos || []).length), 'misión, funciones y objetivos')}${kpi('Alertas con dueño', F.n(resp.length), resp.join(' · ') || 'sin alertas')}</div>
      <div class="rejilla r12" style="margin-top:16px"><div><h2 class="tit2">Organigrama</h2><p class="nota">Tocá ▸ para abrir una rama y un nombre para ver su puesto.</p><div class="org" id="o-arbol"></div></div>
        <div>${graf('o-niv', 'Dotación por nivel', 'Personas', 'Fuente: organización (organigrama.json y personas)', 'alto')}<h2 class="tit2">Gobierno de los indicadores</h2>
        <table class="alertas"><tbody>${S.serie.alertas.map(a => `<tr><td><span class="sem ${a.activa ? 'no' : 'ok'}"></span> ${esc(a.indicador)}</td><td>${esc(a.alerta)}</td><td><b>${esc(a.responde)}</b></td></tr>`).join('')}</tbody></table>
        <p class="nota">Tabla 12.3 del libro: umbrales fijos y un responsable por alerta. La primera alerta activa fija la decisión que se pide al Directorio.</p></div></div>`;
    const rama = (pid, prof) => `<ul>${(hijos[pid] || []).sort((a, b) => (a.nivel || 9) - (b.nivel || 9)).map(n => { const h = (hijos[n.id] || []).length; return `<li><span class="tog" data-id="${n.id}">${h ? (prof < 2 ? '▾' : '▸') : ''}</span><span class="per ${n.tipo === 'vacante' ? 'vac' : ''}" data-id="${n.id}"><b>${esc(n.puesto || '')}</b><span>${esc(n.nombre || (n.tipo === 'vacante' ? 'Vacante' : ''))}${h ? ' · ' + (n.rama && n.rama.dot || h) : ''}</span></span>${h ? `<div class="h" data-id="${n.id}" style="display:${prof < 2 ? 'block' : 'none'}">${rama(n.id, prof + 1)}</div>` : ''}</li>`; }).join('')}</ul>`;
    $('#o-arbol').innerHTML = rama('', 0);
    $$('#o-arbol .tog').forEach(t => t.onclick = () => { const h = $(`#o-arbol .h[data-id="${t.dataset.id}"]`); if (!h) return; const ab = h.style.display !== 'none'; h.style.display = ab ? 'none' : 'block'; t.textContent = ab ? '▸' : '▾'; });
    $$('#o-arbol .per').forEach(p => p.onclick = () => {
      const n = nodos.find(x => x.id === p.dataset.id), pu = puesto[n.puesto] || {};
      D.abrir(n.puesto || n.nombre, async el => {
        el.innerHTML = `<h3>${esc(n.puesto || '')}</h3><p class="nota">${esc(n.nombre || 'Vacante')} · nivel ${esc(pu.nivel_nombre || n.nivel || '')} · ${esc([n.area, n.division, n.departamento, n.sector].filter(Boolean).join(' · '))}</p>
          ${pu.mision ? `<p class="lead"><b>Misión.</b> ${esc(pu.mision)}</p>` : ''}
          ${(pu.funciones || []).length ? `<h4>Funciones y tareas</h4><ul>${pu.funciones.map(x => `<li>${esc(typeof x === 'string' ? x : x.t || JSON.stringify(x))}</li>`).join('')}</ul>` : '<p class="nota">El manual de este puesto todavía no está cargado.</p>'}
          ${(pu.objetivos || []).length ? `<h4>Objetivos</h4><table class="t"><thead><tr><th>Indicador</th><th>Meta</th><th>Frecuencia</th></tr></thead><tbody>${pu.objetivos.map(x => `<tr><td class="izq">${esc(x.kpi)}</td><td class="izq">${esc(x.meta)}</td><td class="izq">${esc(x.frec)}</td></tr>`).join('')}</tbody></table>` : ''}
          ${pu.reporta_a ? `<p class="nota" style="margin-top:12px">Reporta a: ${esc(pu.reporta_a)}${pu.supervisa ? ' · Supervisa: ' + esc(Array.isArray(pu.supervisa) ? pu.supervisa.join(', ') : pu.supervisa) : ''}</p>` : ''}
          ${pu.autoriza ? `<h4>Autoriza</h4><p class="nota">${esc(Array.isArray(pu.autoriza) ? pu.autoriza.join(' · ') : typeof pu.autoriza === 'object' ? JSON.stringify(pu.autoriza) : pu.autoriza)}</p>` : ''}
          ${(hijos[n.id] || []).length ? `<h4>A cargo</h4><ul>${hijos[n.id].map(h => `<li>${esc(h.puesto)} · ${esc(h.nombre || 'Vacante')}</li>`).join('')}</ul>` : ''}`;
      });
    });
    const niv = {}; nodos.filter(n => n.tipo === 'persona').forEach(n => niv[n.nivel] = (niv[n.nivel] || 0) + 1);
    const ks = Object.keys(niv).sort();
    G.barras('#o-niv', { cats: ks.map(k => 'Nivel ' + k), series: [{ n: 'Personas', d: ks.map(k => niv[k]), color: G.C.real }] }, { unidad: 'n', ancho: 30 });
  }

  iniciar();
})();
