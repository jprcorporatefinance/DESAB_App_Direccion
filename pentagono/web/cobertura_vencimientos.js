/* Tablero de la Dirección · ¿Alcanzan los fondos? Vencimiento a vencimiento (30/11/2026, pedido de JPR).
   Mes por mes: caja operativa + valores que vencen + cobros de clientes contra facturas de proveedores que vencen + obligaciones del mes
   (sueldos, impuestos, honorarios y servicios sin factura de proveedor). Lo real en trazo lleno; lo proyectado, punteado.
   Datos: GET /api/pentagono/cobertura-vencimientos y /detalle (pentagono/cobertura_vencimientos.py). Sólo lectura sobre Clarion. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const COL = () => ({
    tinta: css('--tinta') || '#0D0D0D', gris: css('--gris') || '#666', grilla: css('--grilla') || '#E6E3DD',
    c1: css('--c1') || '#006BA2', c2: '#4F7AA8', c3: '#9DB4CC', c4: css('--c4') || '#758D99', c8: css('--c8') || '#5F6B73', c7: css('--c7') || '#B4BDC2',
    sube: css('--sube') || '#1F7A5A', baja: css('--baja') || '#C8102E'
  });
  const nf = (v, d = 2) => v == null || !isFinite(v) ? '–' : Number(v).toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const M = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, d) + ' M';
  const Ms = (v, d = 2) => v == null || !isFinite(v) ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, d) + ' M';
  const X = v => v == null || !isFinite(v) ? '–' : nf(v, 2) + '×';
  const K = v => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + (Math.abs(v) >= 1e6 ? nf(Math.abs(v) / 1e6, 2) + ' M' : nf(Math.abs(v) / 1e3, 1) + ' mil');
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  const MESL = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  const fm = ym => MES[+ym.slice(5, 7) - 1] + '-' + ym.slice(2, 4);
  const fmL = ym => MESL[+ym.slice(5, 7) - 1] + ' de ' + ym.slice(0, 4);
  const ymMas = (ym, k) => { let y = +ym.slice(0, 4), m = +ym.slice(5, 7) + k; while (m > 12) { y++; m -= 12; } while (m < 1) { y--; m += 12; } return y + '-' + String(m).padStart(2, '0'); };
  const diaMas = (f, n) => { const d = new Date(f + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  const fd = f => +f.slice(8, 10) + '-' + MES[+f.slice(5, 7) - 1] + '-' + f.slice(2, 4);
  const ESTADO = { real: 'Real (mes cerrado)', avance: 'Real sin cierre', en_curso: 'Mes en curso', proyectado: 'Proyectado' };
  const charts = [];
  const tip = () => ({ backgroundColor: '#fff', borderColor: COL().tinta, borderWidth: 1, extraCssText: 'border-radius:0;max-width:440px;white-space:normal;box-shadow:none', textStyle: { color: '#121212', fontSize: 12 } });

  // supuestos editables (los de JPR por defecto); se recuerdan en este navegador
  const DEF = { dias: 60, modo: 'dias', meses_caja: 1, desfase: 1, vencidos_cli: false, nuevas: true, nc: true, cer: true, corredores: false, desde: '2025-07',
    caja_ini: 'real', dia_sue: 5, dia_imp: 15, dia_otr: 10, prov_venc: false };
  let S = { ...DEF };
  try { S = { ...DEF, ...JSON.parse(localStorage.getItem('cv-supuestos') || '{}') }; } catch (e) { /* sin almacenamiento */ }
  const guardar = () => { try { localStorage.setItem('cv-supuestos', JSON.stringify(S)); } catch (e) { /* */ } };

  // componentes: id, nombre, lado, color, fuente para el globo
  const COMP = [
    ['caja', 'Caja operativa', 'F'], ['valores', 'Cheques y cupones que vencen', 'F'], ['cobros_banco', 'Cobros por transferencia y efectivo', 'F'],
    ['granos_cer', 'Cobros en granos', 'F'], ['clientes', 'Facturas abiertas cobradas', 'F'], ['vencidos_cli', 'Facturas atrasadas', 'F'],
    ['ventas_nuevas', 'Ventas del presupuesto sin factura', 'F'], ['corredores', 'Granos vendidos a cobrar', 'F'],
    ['proveedores', 'Facturas de proveedores que vencen', 'O'], ['nc_prov', 'Notas de crédito de proveedores', 'O'],
    ['compras_nuevas', 'Compras del presupuesto sin factura', 'O'], ['sue', 'Sueldos y cargas sociales', 'O'], ['imp', 'Impuestos y tasas', 'O'],
    ['otr', 'Honorarios, servicios y otros', 'O']];
  const NOM = Object.fromEntries(COMP.map(c => [c[0], c[1]]));
  const colores = () => { const c = COL(); return { ...c, caja: c.c3, valores: c.c1, cobros_banco: c.c2, granos_cer: '#7FA7C9', clientes: '#2F5F8A', vencidos_cli: '#C7D5E3', ventas_nuevas: '#A9C1DA', corredores: '#5B8DB8',
    proveedores: c.c8, nc_prov: c.c7, compras_nuevas: '#9AA3A9', sue: '#3D3D3D', imp: c.c4, otr: '#A3A3A3' }; };

  function estilos() {
    if ($('#cv-est')) return;
    const s = document.createElement('style'); s.id = 'cv-est';
    s.textContent = `
.cv{max-width:1160px}
.cv-kick{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.09em;color:var(--tinta2);display:flex;align-items:center;gap:8px;margin:0 0 6px}
.cv-kick i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.cv h1{font:400 40px/1.1 var(--serif);letter-spacing:-.02em;margin:4px 0 10px;max-width:1060px}
.cv .baj{font:italic 19px/1.45 var(--serif);color:var(--tinta2);margin:0 0 8px;max-width:960px}
.cv .firma{font:600 11.5px var(--sans);color:var(--gris);text-transform:uppercase;letter-spacing:.07em;margin:6px 0 18px}
.cv-sec{border-top:2px solid var(--tinta);margin-top:36px;padding-top:8px}
.cv-sec h2{font:400 27px/1.2 var(--serif);margin:4px 0 6px;max-width:1060px}
.cv-p{font:15px/1.55 var(--serif);max-width:960px;margin:8px 0}
.cv-p b.r{font-family:var(--sans);font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-right:6px}
.cv-cifras{display:grid;grid-template-columns:repeat(5,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:14px 0 14px}
.cv-cifra{padding:12px 14px 12px 0;min-width:0}.cv-cifra+.cv-cifra{padding-left:14px;border-left:1px solid var(--grilla)}
.cv-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.cv-cifra .v{font:400 29px/1.15 var(--serif);margin:4px 0;color:var(--c1)}.cv-cifra .v.neg{color:var(--baja)}.cv-cifra .v.pos{color:var(--sube)}
.cv-cifra .d{font-size:12.5px;color:var(--tinta2);line-height:1.4}
@media(max-width:900px){.cv-cifras{grid-template-columns:1fr 1fr}.cv h1{font-size:29px}.cv-cifra+.cv-cifra{padding-left:0;border-left:0}}
.cv-sup{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:8px 26px;border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);padding:10px 0 12px;margin:8px 0 4px}
.cv-sup label{display:flex;flex-direction:column;gap:3px;font:600 12px var(--sans);color:var(--tinta2)}
.cv-sup label.ch{flex-direction:row;align-items:flex-start;gap:7px;font-weight:500;line-height:1.35}
.cv-sup .h{font:400 11.5px var(--sans);color:var(--gris)}
.cv-sup input[type=number],.cv-sup select{font:500 14px var(--sans);padding:3px 6px;border:1px solid var(--regla);background:var(--papel);color:var(--tinta);width:120px}
.cv-sup .rest{grid-column:1/-1;font:12px var(--sans);color:var(--gris)}.cv-sup .rest a{color:var(--c1);cursor:pointer}
.cv-graf{position:relative;border-top:1px solid var(--tinta);padding-top:10px;margin:14px 0 6px}
.cv-graf:before{content:"";position:absolute;left:0;top:-1px;width:28px;height:6px;background:var(--roja)}
.cv-graf h3{font:700 15px var(--sans);margin:4px 0 2px}.cv-graf .sub{font-size:12.5px;color:var(--gris);margin:0 0 6px}
.cv-graf .fte{font-size:11.5px;color:var(--gris);margin-top:4px;line-height:1.45}
.cv-ley{display:flex;flex-wrap:wrap;gap:4px 16px;font:12px var(--sans);color:var(--tinta2);margin:2px 0 6px}
.cv-ley span{display:inline-flex;align-items:center;gap:5px}.cv-ley i{display:inline-block;width:12px;height:10px}
.cv-ley i.pt{background:none!important;border:1.5px dashed var(--tinta);height:8px}
.cv-tab{width:100%;border-collapse:collapse;font-size:13px;margin:8px 0}
.cv-tab th{text-align:left;font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--tinta2);border-bottom:1px solid var(--tinta);padding:6px 10px 6px 0;vertical-align:bottom}
.cv-tab td{border-bottom:1px solid var(--grilla);padding:6px 10px 6px 0;vertical-align:top;line-height:1.4}
.cv-tab td.n,.cv-tab th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.cv-tab tr.sel td{border-bottom-color:var(--tinta)}.cv-tab tr.cl{cursor:pointer}.cv-tab tr.cl:hover td{background:var(--tinte)}
.cv-tab tr.pr td{color:var(--tinta2);font-style:italic}.cv-tab tr.tot td{font-weight:700;border-top:1px solid var(--tinta)}
.cv-tab td .neg{color:var(--baja)}.cv-tab td .pos{color:var(--sube)}
.cv-tab .op{font-size:11.5px;color:var(--gris)}
.cv-scroll{overflow-x:auto}
.cv-drill{border-top:2px solid var(--tinta);margin-top:18px;padding-top:8px}
.cv-drill h3{font:400 24px/1.2 var(--serif);margin:2px 0 4px}
.cv-dos{display:grid;grid-template-columns:1fr 1fr;gap:28px}@media(max-width:900px){.cv-dos{grid-template-columns:1fr}}
.cv-rec{border-top:2px solid var(--tinta);border-bottom:1px solid var(--grilla);padding:10px 0;margin:12px 0;font:15px/1.55 var(--serif);max-width:980px}
.cv-rec.av{border-top-color:var(--baja)}.cv-rec b.t{display:block;font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin-bottom:4px}
.cv-mini{font-size:12px;color:var(--gris)}
.cv-docs{max-height:420px;overflow:auto;border-bottom:1px solid var(--grilla)}
.cv-docs .cv-tab{margin:0}`;
    document.head.appendChild(s);
  }

  // ---------------------------------------------------------------- cálculo con los supuestos
  function calcular(D) {
    const hoy = D.hoy, ymHoy = hoy.slice(0, 7), A = D.agregado, E = D.estructura.meses, N = D.nuevas;
    const meses = D.meses.filter(m => m.ym >= S.desde);
    const prim = ymMas(ymHoy, 1);              // primer mes entero proyectado
    const cli = {}, venc = { total: 0 };
    const add = (o, k, v) => { o[k] = (o[k] || 0) + v; };
    (S.modo === 'dias' ? D.clientes_por_emision.map(([e, v]) => [diaMas(e, S.dias), v]) : D.clientes_por_vencimiento).forEach(([f, v]) => {
      if (f < hoy) { venc.total += v; if (S.vencidos_cli) add(cli, 'v|' + prim, v); } else add(cli, 'c|' + f.slice(0, 7), v);
    });
    const vn = {};
    if (S.nuevas) N.meses.forEach(x => {
      if (S.modo === 'dias') add(vn, diaMas(x.ym + '-15', S.dias).slice(0, 7), x.facturado_cli);
      else Object.entries(N.plazo_clientes).forEach(([k, w]) => add(vn, ymMas(x.ym, +k), x.facturado_cli * w));
    });
    const filas = meses.map(m => {
      const ym = m.ym, F = {}, O = {}, op = {};
      F.caja = ym <= ymHoy ? (D.caja_real[ym] || 0) : D.un_mes_estructura * S.meses_caja;
      op.caja = ym <= ymHoy ? `caja operativa real al cierre de ${fm(ymMas(ym, -1))} (bancos y efectivo con tope en un mes de estructura)` : `${nf(S.meses_caja, 1)} × un mes de estructura (${M(D.un_mes_estructura)}, promedio de 12 meses a ${fm(D.un_mes_ym)})`;
      F.valores = (A.valores || {})[ym] || 0;
      op.valores = ym < ymHoy ? 'cheques, e-cheq y cupones de clientes que vencieron en el mes (también los endosados)' : 'cheques y cupones que hoy están en cartera, por su vencimiento';
      F.cobros_banco = (A.cobros_banco || {})[ym] || 0; op.cobros_banco = 'recibos de clientes pagados por transferencia, depósito o efectivo (real)';
      F.granos_cer = S.cer ? ((A.granos_cer || {})[ym] || 0) : 0; op.granos_cer = 'certificados de granos recibidos en pago (real)';
      F.clientes = cli['c|' + ym] || 0;
      op.clientes = S.modo === 'dias' ? `facturas abiertas hoy, cobradas a ${S.dias} días de su fecha` : 'facturas abiertas hoy, cobradas a su vencimiento';
      F.vencidos_cli = cli['v|' + ym] || 0; op.vencidos_cli = `facturas que ya pasaron ${S.modo === 'dias' ? 'los ' + S.dias + ' días' : 'su vencimiento'} sin cobrarse, supuestas cobradas en ${fm(prim)}`;
      F.ventas_nuevas = vn[ym] || 0;
      op.ventas_nuevas = `venta del presupuesto base sin factura × ${nf(N.relacion_ventas, 3)} (facturado ÷ venta del mayor, ${fm(N.meses_medidos[0])} a ${fm(N.meses_medidos[1])}), cobrada ${S.modo === 'dias' ? 'a ' + S.dias + ' días del 15 de cada mes' : 'con el plazo medido de los clientes'}`;
      F.corredores = S.corredores ? ((A.corredores || {})[ym] || 0) : 0; op.corredores = 'liquidaciones de granos pendientes de corredores y exportadores';
      O.proveedores = (A.proveedores || {})[ym] || 0;
      op.proveedores = ym < ymHoy ? 'facturas, liquidaciones y ND que vencieron en el mes (bruto)' : 'lo abierto hoy (facturado menos aplicado), por vencimiento';
      O.nc_prov = S.nc ? ((A.nc_prov || {})[ym] || 0) : 0; op.nc_prov = 'notas de crédito de proveedores por su vencimiento (restan)';
      O.compras_nuevas = S.nuevas ? (N.vto_proveedores[ym] || 0) : 0;
      op.compras_nuevas = `costo del presupuesto base sin factura × ${nf(N.relacion_compras, 3)} (facturado ÷ costo del mayor), vencido con el plazo real de las compras`;
      const dev = ymMas(ym, -S.desfase), ed = E[dev] || {};
      ['sue', 'imp', 'otr'].forEach(k => { O[k] = ed[k] || 0; op[k] = `devengado en ${fm(dev)} (${dev < ymHoy ? 'mayor' : 'presupuesto base'}), sin la parte que llega por factura de proveedor, pagado ${S.desfase} mes(es) después`; });
      const tf = Object.values(F).reduce((a, b) => a + b, 0), to = Object.values(O).reduce((a, b) => a + b, 0);
      return { ym, estado: m.estado, F, O, op, fondos: tf, oblig: to, dif: tf - to, cob: to > 0 ? tf / to : null };
    });
    return { filas, venc };
  }

  // ---------------------------------------------------------------- posición día por día: la caja de hoy, más lo que entra, menos lo que vence
  const DCOMP = { caja: 'Caja de partida', valores: 'Cheques y cupones en cartera', clientes: 'Facturas de clientes', vencidos_cli: 'Facturas atrasadas', ventas_nuevas: 'Ventas del presupuesto sin factura',
    corredores: 'Granos vendidos a cobrar', proveedores: 'Facturas de proveedores', nc_prov: 'Notas de crédito de proveedores', prov_venc: 'Proveedores ya vencidos impagos',
    compras_nuevas: 'Compras del presupuesto sin factura', sue: 'Sueldos y cargas sociales', imp: 'Impuestos y tasas', otr: 'Honorarios, servicios y otros' };
  const DEST = new Set(['ventas_nuevas', 'compras_nuevas', 'sue', 'imp', 'otr']);      // capas estimadas (presupuesto) contra comprobantes
  function diario(D) {
    const hoy = D.hoy, fin = '2027-06-30', ymHoy = hoy.slice(0, 7), prim = ymMas(ymHoy, 1), N = D.nuevas, E = D.estructura.meses, Dd = D.diario || {};
    const ev = {};                                    // fecha -> {e: {comp: usd}, s: {comp: usd}}
    const pon = (f, lado, comp, v) => { if (!v || f < hoy || f > fin) return; const o = ev[f] = ev[f] || { e: {}, s: {} }; o[lado][comp] = (o[lado][comp] || 0) + v; };
    const real = D.disponible_real;
    const caja0 = S.caja_ini === 'real' && real ? real.usd : D.un_mes_estructura * S.meses_caja;
    (Dd.valores || []).forEach(([f, v]) => pon(f, 'e', 'valores', v));
    (S.modo === 'dias' ? D.clientes_por_emision.map(([e, v]) => [diaMas(e, S.dias), v]) : D.clientes_por_vencimiento).forEach(([f, v]) => {
      if (f < hoy) { if (S.vencidos_cli) pon(prim + '-01', 'e', 'vencidos_cli', v); } else pon(f, 'e', 'clientes', v);
    });
    // lo estimado del presupuesto se factura a lo largo del mes: se reparte parejo en los días del mes (no todo el 15)
    const reparte = (ym, total, corr, lado, comp) => { const nd = new Date(Date.UTC(+ym.slice(0, 4), +ym.slice(5, 7), 0)).getUTCDate();
      for (let k = 1; k <= nd; k++) pon(diaMas(ym + '-' + String(k).padStart(2, '0'), corr), lado, comp, total / nd); };
    if (S.nuevas) N.meses.forEach(x => {
      if (S.modo === 'dias') reparte(x.ym, x.facturado_cli, S.dias, 'e', 'ventas_nuevas');
      else Object.entries(N.plazo_clientes).forEach(([k, w]) => reparte(ymMas(x.ym, +k), x.facturado_cli * w, 0, 'e', 'ventas_nuevas'));
      });
    if (S.corredores) (Dd.corredores || []).forEach(([f, v]) => pon(f, 'e', 'corredores', v));
    (Dd.proveedores || []).forEach(([f, v]) => pon(f, 's', 'proveedores', v));
    if (S.nc) (Dd.nc_prov || []).forEach(([f, v]) => pon(f, 's', 'nc_prov', v));
    if (S.prov_venc) pon(hoy, 's', 'prov_venc', D.prov_vencido_total);
    if (S.nuevas) Object.entries(N.vto_proveedores || {}).forEach(([ym, v]) => reparte(ym, v, 0, 's', 'compras_nuevas'));
    const dd = { sue: S.dia_sue, imp: S.dia_imp, otr: S.dia_otr };
    for (let ym = ymHoy; ym <= fin.slice(0, 7); ym = ymMas(ym, 1)) {
      const ed = E[ymMas(ym, -S.desfase)] || {};
      ['sue', 'imp', 'otr'].forEach(k => pon(ym + '-' + String(Math.min(28, Math.max(1, dd[k] || 1))).padStart(2, '0'), 's', k, ed[k] || 0));
    }
    const dias = []; let saldo = caja0, f = hoy, minimo = null, primerRojo = null, rojos = 0, totE = 0, totS = 0;
    while (f <= fin) {
      const o = ev[f] || { e: {}, s: {} };
      const e = Object.values(o.e).reduce((a, b) => a + b, 0), s_ = Object.values(o.s).reduce((a, b) => a + b, 0);
      const eEst = Object.entries(o.e).filter(([k]) => DEST.has(k)).reduce((a, [, v]) => a + v, 0), sEst = Object.entries(o.s).filter(([k]) => DEST.has(k)).reduce((a, [, v]) => a + v, 0);
      const ant = saldo; saldo += e - s_; totE += e; totS += s_;
      const r = { f, ant, e, s: s_, eEst, sEst, saldo, o };
      dias.push(r);
      if (!minimo || saldo < minimo.saldo) minimo = r;
      if (saldo < 0) { rojos++; if (!primerRojo) primerRojo = r; }
      f = diaMas(f, 1);
    }
    return { dias, caja0, real, minimo, primerRojo, rojos, totE, totS, fin };
  }

  const graf = (id, t, sub, fte, alto) => `<div class="cv-graf"><h3>${esc(t)}</h3><p class="sub">${esc(sub)}</p><div id="${id}" style="width:100%;height:${alto}px"></div><div class="fte">${fte}</div></div>`;
  const chart = (el, opt) => { const c = echarts.init(el, null, { renderer: 'svg' }); c.setOption({ animation: false, textStyle: { fontFamily: 'IBM Plex Sans,Helvetica Neue,Arial,sans-serif' }, ...opt }); charts.push(c); return c; };
  const proy = e => e === 'proyectado' || e === 'en_curso';

  async function vista(app, ctx) {
    estilos(); charts.splice(0).forEach(c => { try { c.dispose(); } catch (e) { /* */ } });
    app.innerHTML = '<div class="cargando">Leyendo cheques, cuentas corrientes y estructura en Clarion (la primera vez, unos 25 segundos)…</div>';
    let D;
    try { D = await ctx.api('/api/pentagono/cobertura-vencimientos'); }
    catch (e) { app.innerHTML = `<div class="aviso">No se pudo leer: ${esc(e.message || e)}</div>`; return; }
    if (D.ok === false) { app.innerHTML = `<div class="aviso">No se pudo calcular: ${esc(D.error)}</div>`; return; }
    app.innerHTML = `<div class="cv" id="cv"></div>`;
    pintar(D);
  }

  function pintar(D, mesSel) {
    charts.splice(0).forEach(c => { try { c.dispose(); } catch (e) { /* */ } });
    const R = calcular(D), F = R.filas, C = colores(), ymHoy = D.hoy.slice(0, 7), PD = diario(D);
    const reales = F.filter(x => !proy(x.estado)), pr = F.filter(x => x.estado === 'proyectado');
    const faltR = reales.filter(x => x.dif < 0), faltP = pr.filter(x => x.dif < 0);
    const peor = pr.length ? pr.reduce((a, b) => (b.dif < a.dif ? b : a)) : null;
    const sumaFaltP = faltP.reduce((a, b) => a + b.dif, 0);
    const pres = D.ultimo_presentable, ctl = D.control, N = D.nuevas;
    const cobR = reales.length ? reales.reduce((a, b) => a + b.fondos, 0) / reales.reduce((a, b) => a + b.oblig, 0) : null;
    const titular = faltP.length
      ? `De ${fm(pr[0].ym)} a ${fm(pr[pr.length - 1].ym)} los fondos quedan por debajo de los vencimientos en ${faltP.length} de ${pr.length} meses: la diferencia suma ${M(-sumaFaltP, 1)}, la mayor en ${fmL(peor.ym)} con ${M(-peor.dif, 1)}`
      : `De ${fm(pr[0].ym)} a ${fm(pr[pr.length - 1].ym)} los fondos alcanzan todos los meses con estos supuestos`;
    const bajada = `En lo real (${fm(reales[0].ym)} a ${fm(reales[reales.length - 1].ym)}) los fondos cubrieron ${X(cobR)} las obligaciones y faltaron en ${faltR.length} de ${reales.length} meses. ` +
      `Fondos = caja operativa + cheques y cupones que vencen + cobros de clientes; obligaciones = facturas de proveedores que vencen + sueldos, impuestos, honorarios y servicios.`;
    const root = $('#cv');
    root.innerHTML = `
      <div class="cv-kick"><i></i>3 · Qué prevemos · Caja</div>
      <h1>${esc(titular)}</h1>
      <p class="baj">${esc(bajada)}</p>
      <div class="firma">Equipo JPR · Clarion leído el ${esc(new Date(D.leido).toLocaleString('es-AR'))} · último mes presentable ${esc(fmL(pres))} · dólar de hoy ${nf(D.tc_hoy, 0)}</div>
      <div class="cv-cifras">
        <div class="cv-cifra"><div class="n">Cobertura real</div><div class="v">${X(cobR)}</div><div class="d">fondos ÷ obligaciones, ${fm(reales[0].ym)} a ${fm(reales[reales.length - 1].ym)}</div></div>
        <div class="cv-cifra"><div class="n">Faltante proyectado</div><div class="v ${sumaFaltP < 0 ? 'neg' : 'pos'}">${M(-sumaFaltP, 1)}</div><div class="d">suma de los meses sin cobertura, ${fm(pr[0].ym)} a ${fm(pr[pr.length - 1].ym)}</div></div>
        <div class="cv-cifra"><div class="n">Mes de menor cobertura</div><div class="v ${peor && peor.dif < 0 ? 'neg' : ''}">${peor ? fm(peor.ym) : '–'}</div><div class="d">${peor ? `${Ms(peor.dif)} · cobertura ${X(peor.cob)}` : ''}</div></div>
        <div class="cv-cifra"><div class="n">Facturas atrasadas</div><div class="v">${M(R.venc.total, 1)}</div><div class="d">de clientes, ya pasaron ${S.modo === 'dias' ? 'los ' + S.dias + ' días' : 'su vencimiento'}; ${S.vencidos_cli ? 'cuentan en ' + fm(ymMas(ymHoy, 1)) : 'no se cuentan'}</div></div>
        <div class="cv-cifra"><div class="n">Proveedores vencidos impagos</div><div class="v">${M(D.prov_vencido_total, 1)}</div><div class="d">ya están en su mes de vencimiento: no se vuelven a sumar</div></div>
      </div>

      <div class="cv-sec"><div class="cv-kick"><i></i>Supuestos</div>
        <h2>Los supuestos se cambian acá y todo se recalcula: el gráfico, las cifras y el detalle</h2>
        <div class="cv-sup">
          <label>Cobro de clientes<select id="cv-modo"><option value="dias">a N días de la factura</option><option value="vto">al vencimiento de la factura</option></select><span class="h">regla de JPR: 60 días desde la factura</span></label>
          <label>Días desde la factura<input type="number" id="cv-dias" min="0" max="365" step="5" value="${S.dias}" ${S.modo === 'vto' ? 'disabled' : ''}><span class="h">también para las ventas nuevas (desde el 15 de cada mes)</span></label>
          <label>Meses de estructura en caja<input type="number" id="cv-meses" min="0" max="6" step="0.5" value="${S.meses_caja}"><span class="h">un mes = ${M(D.un_mes_estructura)} (12 meses ÷ 12, capital empleado); sólo en la proyección</span></label>
          <label>Desfase de pago de la estructura<input type="number" id="cv-desf" min="0" max="3" step="1" value="${S.desfase}"><span class="h">meses entre el devengo y el pago (sueldos e IIBB: 1)</span></label>
          <label>Desde<select id="cv-desde"><option value="2025-07">jul-25 (EJ26 y EJ27)</option><option value="2026-07">jul-26 (EJ27)</option></select><span class="h">corte de lo real: ${fm(pres)}; proyectado desde ${fm(ymMas(ymHoy, 1))}</span></label>
          <label>Caja de partida (posición día por día)<select id="cv-cini"><option value="real">bancos y efectivo reales</option><option value="estructura">meses de estructura</option></select><span class="h">${D.disponible_real ? 'reales: ' + M(D.disponible_real.usd) + ' al cierre de ' + fm(D.disponible_real.mes) + ' (último mayor)' : 'sin dato real'}</span></label>
          <label>Día de pago de la estructura<span style="display:flex;gap:6px;align-items:center;font-weight:400">sueldos <input type="number" id="cv-dsue" min="1" max="28" value="${S.dia_sue}" style="width:52px"> impuestos <input type="number" id="cv-dimp" min="1" max="28" value="${S.dia_imp}" style="width:52px"> otros <input type="number" id="cv-dotr" min="1" max="28" value="${S.dia_otr}" style="width:52px"></span><span class="h">sólo en la posición día por día</span></label>
          <label class="ch"><input type="checkbox" id="cv-pven" ${S.prov_venc ? 'checked' : ''}><span>Pagar hoy los proveedores ya vencidos<br><span class="h">${M(D.prov_vencido_total, 1)} de facturas vencidas sin pagar; sólo en la posición día por día</span></span></label>
          <label class="ch"><input type="checkbox" id="cv-nuevas" ${S.nuevas ? 'checked' : ''}><span>Ventas y compras del presupuesto que todavía no tienen factura<br><span class="h">capa estimada; sin ella, de febrero a junio sólo quedan los documentos de hoy</span></span></label>
          <label class="ch"><input type="checkbox" id="cv-venc" ${S.vencidos_cli ? 'checked' : ''}><span>Cobrar las facturas atrasadas en ${fm(ymMas(ymHoy, 1))}<br><span class="h">${M(R.venc.total, 1)} hoy; más de 30 días vencida casi no se cobra (3 %, caja por causa)</span></span></label>
          <label class="ch"><input type="checkbox" id="cv-nc" ${S.nc ? 'checked' : ''}><span>Restar las notas de crédito de proveedores<br><span class="h">bonificaciones y devoluciones que cancelan facturas (lo real)</span></span></label>
          <label class="ch"><input type="checkbox" id="cv-cer" ${S.cer ? 'checked' : ''}><span>Contar los cobros en granos<br><span class="h">certificados recibidos en pago (lo real)</span></span></label>
          <label class="ch"><input type="checkbox" id="cv-cor" ${S.corredores ? 'checked' : ''}><span>Sumar los granos vendidos a cobrar<br><span class="h">liquidaciones pendientes de corredores; fuera de la regla de JPR</span></span></label>
          <div class="rest"><a id="cv-rest">Volver a los supuestos de JPR</a> · <a id="cv-reh">Volver a leer Clarion</a></div>
        </div>
      </div>

      <div class="cv-sec"><div class="cv-kick"><i></i>Vencimiento a vencimiento</div>
        <h2>${PD.primerRojo ? `Con la caja de hoy se paga todo hasta el ${fd(diaMas(PD.primerRojo.f, -1))}; el ${fd(PD.primerRojo.f)} vencen ${M(PD.primerRojo.s)} y la posición queda en negativo` : `Con la caja de hoy y lo que entra se paga cada vencimiento hasta el ${fd(PD.fin)}`}</h2>
        <p class="cv-p"><b class="r">Cómo leerlo</b>Arriba, la posición: la caja de partida (${M(PD.caja0)}${S.caja_ini === 'real' && PD.real ? ', bancos y efectivo al cierre de ' + fm(PD.real.mes) : ', ' + nf(S.meses_caja, 1) + ' mes(es) de estructura'}) más todo lo que entra menos todo lo que vence, día por día y arrastrando el saldo (no empieza de cero cada mes). Verde: alcanza; rojo: ese día no hay con qué pagar. Abajo, lo que entra (azul, hacia arriba) y lo que vence (gris, hacia abajo) cada día; lo claro es la capa estimada del presupuesto. Tocá un día para ver qué vence y qué entra.</p>
        <div class="cv-cifras">
          <div class="cv-cifra"><div class="n">Caja de partida</div><div class="v">${M(PD.caja0, 1)}</div><div class="d">${S.caja_ini === 'real' && PD.real ? 'bancos y efectivo al cierre de ' + fm(PD.real.mes) : nf(S.meses_caja, 1) + ' mes(es) de estructura'}</div></div>
          <div class="cv-cifra"><div class="n">Primer vencimiento sin fondos</div><div class="v ${PD.primerRojo ? 'neg' : 'pos'}">${PD.primerRojo ? fd(PD.primerRojo.f) : 'ninguno'}</div><div class="d">${PD.primerRojo ? 'saldo ' + Ms(PD.primerRojo.saldo) + ' después de pagar ' + M(PD.primerRojo.s) : 'hasta el ' + fd(PD.fin)}</div></div>
          <div class="cv-cifra"><div class="n">Posición mínima</div><div class="v ${PD.minimo.saldo < 0 ? 'neg' : 'pos'}">${Ms(PD.minimo.saldo, 1)}</div><div class="d">el ${fd(PD.minimo.f)}${PD.minimo.saldo < 0 ? ': lo que habría que tener financiado ese día' : ''}</div></div>
          <div class="cv-cifra"><div class="n">Días en rojo</div><div class="v ${PD.rojos ? 'neg' : 'pos'}">${PD.rojos}</div><div class="d">de ${PD.dias.length} días, ${fd(PD.dias[0].f)} a ${fd(PD.fin)}</div></div>
          <div class="cv-cifra"><div class="n">Posición al ${fd(PD.fin)}</div><div class="v ${PD.dias[PD.dias.length - 1].saldo < 0 ? 'neg' : 'pos'}">${Ms(PD.dias[PD.dias.length - 1].saldo, 1)}</div><div class="d">${M(PD.caja0, 1)} + entra ${M(PD.totE, 1)} − vence ${M(PD.totS, 1)}</div></div>
        </div>
        ${graf('cv-g0', 'La posición de caja, vencimiento a vencimiento', 'M USD · ' + fd(PD.dias[0].f) + ' a ' + fd(PD.fin) + ' · arriba el saldo acumulado; abajo lo que entra y lo que vence cada día', fuente(D) + ' Estructura pagada los días ' + S.dia_sue + ' (sueldos), ' + S.dia_imp + ' (impuestos) y ' + S.dia_otr + ' (otros); presupuesto sin factura repartido parejo en los días del mes.', 480)}
        <div id="cv-dia"></div>
      </div>

      <div class="cv-sec"><div class="cv-kick"><i></i>Mes por mes</div>
        <h2>${faltP.length ? `El faltante se concentra en ${faltP.slice().sort((a, b) => a.dif - b.dif).slice(0, 3).map(x => fm(x.ym)).join(', ')}` : 'Los fondos cubren las obligaciones de cada mes proyectado'}</h2>
        <p class="cv-p"><b class="r">Cómo leerlo</b>Acá cada mes empieza de cero: su caja operativa más lo que entra en el mes, contra lo que vence en el mes. En el primer gráfico el punto azul son los fondos y el círculo gris las obligaciones; la barra que los une es la diferencia: verde si sobra, roja si falta. El segundo gráfico muestra la diferencia: verde si sobra, rojo si falta, y la línea es la cobertura (fondos ÷ obligaciones; 1× es justo). Trazo lleno = real; punteado = proyectado. Tocá un mes para ver qué cheques, qué proveedores y qué obligaciones lo forman.</p>
        <div class="cv-ley"><span><i style="background:${C.c1};border-radius:50%;width:10px"></i>fondos del mes</span><span><i style="background:#fff;border:2px solid ${C.c8};border-radius:50%;width:8px;height:8px"></i>obligaciones del mes</span><span><i style="background:${C.sube};width:5px"></i>sobra</span><span><i style="background:${C.baja};width:5px"></i>falta</span><span><i class="pt"></i>proyectado</span></div>
        ${graf('cv-g1', 'Fondos contra obligaciones, mes por mes', 'M USD por mes · ' + fm(F[0].ym) + ' a ' + fm(F[F.length - 1].ym) + ' · real hasta ' + fm(pres) + ', real sin cierre hasta ' + fm(ymHoy) + ', proyectado después', fuente(D), 400)}
        ${graf('cv-g2', 'Sobrante o faltante y cobertura', 'M USD por mes (barras) y veces (línea) · fondos − obligaciones y fondos ÷ obligaciones', 'Mismo cálculo que el gráfico de arriba.', 300)}
      </div>
      <div id="cv-drill"></div>

      <div class="cv-sec"><div class="cv-kick"><i></i>La tabla</div>
        <h2>Los mismos números, para revisar uno por uno</h2>
        <div class="cv-scroll"><table class="cv-tab" id="cv-tabla"><thead><tr><th>Mes</th><th>Estado</th><th class="n">Caja op.</th><th class="n">Valores</th><th class="n">Cobros</th><th class="n">Nuevas</th><th class="n">Fondos</th><th class="n">Proveedores</th><th class="n">Estructura</th><th class="n">Obligaciones</th><th class="n">Diferencia</th><th class="n">Cobertura</th></tr></thead><tbody>
        ${F.map(x => { const cob = x.F.cobros_banco + x.F.granos_cer + x.F.clientes + x.F.vencidos_cli + x.F.corredores, est = x.O.sue + x.O.imp + x.O.otr;
          return `<tr class="cl ${proy(x.estado) ? 'pr' : ''}" data-ym="${x.ym}"><td>${fm(x.ym)}</td><td>${ESTADO[x.estado]}</td><td class="n">${M(x.F.caja)}</td><td class="n">${M(x.F.valores)}</td><td class="n">${M(cob)}</td><td class="n">${M(x.F.ventas_nuevas - x.O.compras_nuevas)}</td><td class="n"><b>${M(x.fondos)}</b></td><td class="n">${M(x.O.proveedores + x.O.nc_prov)}</td><td class="n">${M(est)}</td><td class="n"><b>${M(x.oblig)}</b></td><td class="n"><span class="${x.dif < 0 ? 'neg' : 'pos'}">${Ms(x.dif)}</span></td><td class="n">${X(x.cob)}</td></tr>`; }).join('')}
        </tbody></table></div>
        <p class="cv-mini">«Nuevas» = ventas menos compras del presupuesto que todavía no tienen factura (capa estimada). «Proveedores» ya resta las notas de crédito.</p>
      </div>

      <div class="cv-sec"><div class="cv-kick"><i></i>Cómo se mide</div>
        <h2>Todo sale de Clarion; lo único supuesto son los cuatro parámetros de arriba y el presupuesto de lo que todavía no se facturó</h2>
        <div class="cv-dos">
          <div>
            <p class="cv-p"><b class="r">Fondos</b>La caja operativa es la del capital empleado: un mes de estructura (en lo real, los bancos y el efectivo al cierre del mes anterior, con ese tope). Los cheques, e-cheq y cupones van por su vencimiento: en el pasado, todos los que vencieron (también los que se endosaron a proveedores); hacia adelante, los que hoy están en cartera. En el pasado los cobros de clientes son lo cobrado de verdad por transferencia, depósito, efectivo o granos; hacia adelante, las partidas abiertas de la cuenta corriente con la regla de cobro elegida.</p>
            <p class="cv-p"><b class="r">Obligaciones</b>Las facturas, liquidaciones y notas de débito de proveedores por su vencimiento; hacia adelante, lo abierto (lo facturado menos lo aplicado). Las obligaciones del mes son la estructura del mayor (y del presupuesto base desde el mes en curso) sin la parte que ya llega por factura de proveedor —medida cuenta por cuenta con los asientos de esas facturas— y sin lo que no es caja (incobrables, previsiones, rebajas).</p>
          </div>
          <div>
            <table class="cv-tab"><thead><tr><th>Control contra el mayor de ${fm(ctl.mes_mayor)}</th><th class="n">Detalle</th><th class="n">Mayor</th></tr></thead><tbody>
              <tr><td>Clientes abiertos (cuenta corriente)</td><td class="n">${M(D.clientes_total)}</td><td class="n">${M(ctl.clientes_mayor)}</td></tr>
              <tr><td>Proveedores abiertos (facturado − aplicado)</td><td class="n">${M(D.prov_abierto_total)}</td><td class="n">${M(ctl.proveedores_mayor)}</td></tr>
              <tr><td>Cheques y cupones en cartera que vencen desde hoy</td><td class="n">${M(D.cartera_total)}</td><td class="n">${M(ctl.cartera_mayor)}</td></tr>
            </tbody></table>
            <p class="cv-mini">Proveedores: el detalle supera al mayor por notas de crédito y anticipos sin aplicar (no se descuentan hacia adelante). Cartera: la cuenta también tiene valores vencidos sin depositar y transferencias.</p>
            <table class="cv-tab"><thead><tr><th>Capa estimada (presupuesto)</th><th class="n">Valor</th></tr></thead><tbody>
              <tr><td>Facturado a clientes ÷ venta del mayor, ${fm(N.meses_medidos[0])} a ${fm(N.meses_medidos[1])}</td><td class="n">${nf(N.relacion_ventas, 3)}</td></tr>
              <tr><td>Facturado por proveedores ÷ costo de ventas del mayor</td><td class="n">${nf(N.relacion_compras, 3)}</td></tr>
              <tr><td>Compras que vencen en el mismo mes o el siguiente</td><td class="n">${nf(((N.plazo_proveedores['0'] || 0) + (N.plazo_proveedores['1'] || 0)) * 100, 0)} %</td></tr>
              <tr><td>Parte de la estructura que llega por factura de proveedor (honorarios, servicios y otros)</td><td class="n">${nf((D.estructura.parte_categoria.otr || 0) * 100, 0)} %</td></tr>
            </tbody></table>
          </div>
        </div>
        <div class="cv-rec av"><b class="t">Regla de cobro decidida por JPR (30/11/2026): 60 días desde la factura</b>Con esa regla, ${M(R.venc.total, 1)} de facturas de clientes abiertas ya pasaron el plazo: son, sobre todo, ventas de campaña con vencimiento en mayo. El gráfico las cuenta como ya cobradas, así que no suman fondos hacia adelante. La opción «al vencimiento de la factura» queda sólo para comparar: con ella, el faltante de los meses de verano cambia de mes.</div>
      </div>`;

    // controles
    const re = () => { guardar(); pintar(D, mesSel); };
    $('#cv-modo').value = S.modo; $('#cv-desde').value = S.desde;
    $('#cv-modo').onchange = e => { S.modo = e.target.value; re(); };
    $('#cv-dias').onchange = e => { S.dias = Math.max(0, +e.target.value || 0); re(); };
    $('#cv-meses').onchange = e => { S.meses_caja = Math.max(0, +e.target.value || 0); re(); };
    $('#cv-desf').onchange = e => { S.desfase = Math.max(0, Math.round(+e.target.value || 0)); re(); };
    $('#cv-desde').onchange = e => { S.desde = e.target.value; re(); };
    $('#cv-cini').value = S.caja_ini; $('#cv-cini').onchange = e => { S.caja_ini = e.target.value; re(); };
    [['cv-dsue', 'dia_sue'], ['cv-dimp', 'dia_imp'], ['cv-dotr', 'dia_otr']].forEach(([id, k]) => { $('#' + id).onchange = e => { S[k] = Math.min(28, Math.max(1, Math.round(+e.target.value || 1))); re(); }; });
    $('#cv-pven').onchange = e => { S.prov_venc = e.target.checked; re(); };
    [['cv-nuevas', 'nuevas'], ['cv-venc', 'vencidos_cli'], ['cv-nc', 'nc'], ['cv-cer', 'cer'], ['cv-cor', 'corredores']].forEach(([id, k]) => { $('#' + id).onchange = e => { S[k] = e.target.checked; re(); }; });
    $('#cv-rest').onclick = () => { S = { ...DEF }; re(); };
    $('#cv-reh').onclick = async () => {
      $('#cv-reh').textContent = 'Leyendo Clarion…';
      try { const d2 = await fetch('/api/pentagono/cobertura-vencimientos?rehacer=1', { credentials: 'same-origin' }).then(r => r.json()); if (d2.ok === false) throw new Error(d2.error); D = d2; pintar(D, mesSel); }
      catch (e) { $('#cv-reh').textContent = 'No se pudo: ' + (e.message || e); }
    };
    document.querySelectorAll('#cv-tabla tr.cl').forEach(tr => tr.onclick = () => drill(D, F, tr.dataset.ym));

    // ---------- gráfico 1: fondos y obligaciones apilados
    const cats = F.map(x => fm(x.ym));
    const est = (x, color) => proy(x.estado) ? { color: color, opacity: 0.55, borderType: 'dashed', borderColor: color, borderWidth: 1.2 } : { color };
    const fondosIds = COMP.filter(c => c[2] === 'F').map(c => c[0]), obIds = COMP.filter(c => c[2] === 'O').map(c => c[0]);
    const usados = id => F.some(x => Math.abs((x.F[id] ?? x.O[id]) || 0) > 1);
    // en el gráfico las NC de proveedores restan dentro de la barra de proveedores (no como barra bajo cero); el globo las muestra aparte
    const val = (x, id, lado) => id === 'proveedores' ? (x.O.proveedores + x.O.nc_prov) : ((lado === 'F' ? x.F : x.O)[id] || 0);
    const serie = (id, lado) => ({
      type: 'bar', name: id === 'proveedores' && S.nc ? 'Proveedores que vencen (netos de NC)' : NOM[id], stack: lado, barMaxWidth: 16, barGap: '12%',
      data: F.map(x => ({ value: val(x, id, lado) / 1e6, itemStyle: est(x, C[id]) })), emphasis: { focus: 'none' }
    });
    const tipMes = i => {
      const x = F[i];
      const fil = (o, ids) => ids.filter(id => Math.abs(o[id] || 0) > 1).map(id => `<tr><td style="padding:1px 10px 1px 0;color:#444">${esc(NOM[id])}<div style="font-size:10.5px;color:#777;max-width:300px">${esc(x.op[id])}</div></td><td style="text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;vertical-align:top">${M(o[id])}</td></tr>`).join('');
      return `<b>${fmL(x.ym)}</b> · ${ESTADO[x.estado]}<table style="border-collapse:collapse;margin-top:4px;font-size:12px">
        <tr><td colspan=2 style="font-weight:700;padding-top:3px">Fondos</td></tr>${fil(x.F, fondosIds)}<tr><td style="border-top:1px solid #999"><b>Total fondos</b></td><td style="border-top:1px solid #999;text-align:right"><b>${M(x.fondos)}</b></td></tr>
        <tr><td colspan=2 style="font-weight:700;padding-top:6px">Obligaciones</td></tr>${fil(x.O, obIds)}<tr><td style="border-top:1px solid #999"><b>Total obligaciones</b></td><td style="border-top:1px solid #999;text-align:right"><b>${M(x.oblig)}</b></td></tr>
        <tr><td style="padding-top:5px"><b>${x.dif < 0 ? 'Faltante' : 'Sobrante'}</b> = ${M(x.fondos)} − ${M(x.oblig)}</td><td style="text-align:right;padding-top:5px;color:${x.dif < 0 ? C.baja : C.sube}"><b>${Ms(x.dif)}</b></td></tr>
        <tr><td><b>Cobertura</b> = ${M(x.fondos)} ÷ ${M(x.oblig)}</td><td style="text-align:right"><b>${X(x.cob)}</b></td></tr></table>
        <div style="font-size:11px;color:#777;margin-top:4px">Tocá para ver los comprobantes.</div>`;
    };
    const eje = { type: 'category', data: cats, axisLine: { lineStyle: { color: C.tinta } }, axisTick: { show: false }, axisLabel: { fontSize: 10.5, interval: window.innerWidth < 760 ? 1 : 0, hideOverlap: true, rotate: window.innerWidth < 760 ? 60 : 0, color: '#3D3D3D' } };
    const ejeY = f => ({ type: 'value', axisLine: { show: false }, axisTick: { show: false }, splitLine: { lineStyle: { color: C.grilla } }, axisLabel: { formatter: f, fontSize: 10.5, color: '#666' } });
    const lim = F.findIndex(x => proy(x.estado));
    const marcaProy = lim > 0 ? { silent: true, symbol: 'none', label: { show: true, formatter: 'proyectado →', position: 'insideStartTop', fontSize: 10.5, color: '#666' }, lineStyle: { color: '#999', type: 'dotted', width: 1 }, data: [{ xAxis: lim - 0.5 }] } : undefined;
    const dmax = Math.max(...F.map(x => Math.max(x.fondos, x.oblig))) / 1e6;
    const g1 = chart($('#cv-g1'), {
      grid: { left: 46, right: 14, top: 22, bottom: window.innerWidth < 760 ? 52 : 28 },
      tooltip: { ...tip(), trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0,0,0,.04)' } }, formatter: ps => tipMes(ps[0].dataIndex) },
      xAxis: eje, yAxis: { ...ejeY(v => nf(v, 0)), min: 0, max: Math.ceil(dmax / 5) * 5 },
      series: [
        { type: 'custom', name: 'Diferencia', z: 2, data: F.map((x, i) => [i, x.fondos / 1e6, x.oblig / 1e6, x.dif / 1e6]),
          renderItem: (pr, api) => {
            const i = api.value(0), a = api.coord([i, api.value(1)]), b = api.coord([i, api.value(2)]), neg = api.value(3) < 0, p = proy(F[i].estado), col = neg ? C.baja : C.sube;
            const ancho = Math.max(3, Math.min(7, api.size([1, 0])[0] * 0.16));
            const kids = [{ type: 'rect', shape: { x: a[0] - ancho / 2, y: Math.min(a[1], b[1]), width: ancho, height: Math.abs(a[1] - b[1]) },
              style: p ? { fill: 'none', stroke: col, lineWidth: 1.4, lineDash: [3, 2] } : { fill: col, opacity: 0.85 } }];
            if (api.size([1, 0])[0] > 30) kids.push({ type: 'text', style: { x: a[0] + ancho / 2 + 4, y: (a[1] + b[1]) / 2, text: (neg ? '−' : '+') + nf(Math.abs(api.value(3)), 1), fill: col, font: '700 10.5px IBM Plex Sans, Arial', textVerticalAlign: 'middle' } });
            return { type: 'group', children: kids };
          } },
        { type: 'scatter', name: 'Obligaciones', z: 3, symbolSize: 10, markLine: marcaProy, data: F.map(x => ({ value: x.oblig / 1e6, itemStyle: { color: '#fff', borderColor: C.c8, borderWidth: 2, opacity: proy(x.estado) ? 0.8 : 1 } })) },
        { type: 'scatter', name: 'Fondos', z: 4, symbolSize: 10, data: F.map(x => ({ value: x.fondos / 1e6, itemStyle: { color: C.c1, opacity: proy(x.estado) ? 0.6 : 1 } })) }]
    });
    g1.on('click', p => drill(D, F, F[p.dataIndex].ym));

    // ---------- gráfico 2: diferencia y cobertura
    const difs = F.map(x => x.dif / 1e6);
    const lr = F.map((x, i) => (!proy(x.estado) || i === lim) ? x.cob : null), lp = F.map((x, i) => proy(x.estado) || i === lim - 1 ? x.cob : null);
    const g2 = chart($('#cv-g2'), {
      grid: { left: 46, right: 46, top: 26, bottom: window.innerWidth < 760 ? 52 : 28 },
      tooltip: { ...tip(), trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(0,0,0,.04)' } }, formatter: ps => tipMes(ps[0].dataIndex) },
      xAxis: eje, yAxis: [ejeY(v => nf(v, 0)), { ...ejeY(v => nf(v, 1) + '×'), splitLine: { show: false }, min: 0 }],
      series: [
        { type: 'bar', name: 'Diferencia', barMaxWidth: 22, data: F.map((x, i) => ({ value: difs[i], itemStyle: est(x, x.dif < 0 ? C.baja : C.sube) })),
          label: { show: true, fontSize: 10, color: '#3D3D3D', formatter: p => nf(p.value, 1), position: 'top' },
          labelLayout: { hideOverlap: true },
          markLine: { silent: true, symbol: 'none', data: [{ yAxis: 0, lineStyle: { color: C.tinta, width: 1, type: 'solid' }, label: { show: false } }, ...(lim > 0 ? [{ xAxis: lim - 0.5, lineStyle: { color: '#999', type: 'dotted', width: 1 }, label: { show: false } }] : [])] } },
        { type: 'line', name: 'Cobertura real', yAxisIndex: 1, data: lr, symbol: 'circle', symbolSize: 5, connectNulls: false, lineStyle: { color: C.c1, width: 2 }, itemStyle: { color: C.c1 } },
        { type: 'line', name: 'Cobertura proyectada', yAxisIndex: 1, data: lp, symbol: 'emptyCircle', symbolSize: 5, connectNulls: false, lineStyle: { color: C.c1, width: 2, type: 'dotted' }, itemStyle: { color: C.c1 },
          markLine: { silent: true, symbol: 'none', data: [{ yAxis: 1, lineStyle: { color: C.c1, type: 'dashed', width: 1 }, label: { formatter: '1× = justo', fontSize: 10, color: C.c1, position: 'insideEndTop' } }] } }]
    });
    g2.on('click', p => drill(D, F, F[p.dataIndex].ym));

    // ---------- gráfico 0: posición vencimiento a vencimiento (saldo arrastrado) y lo que entra y vence cada día
    const DD = PD.dias, xs = DD.map(r => r.f);
    const tipDia = i => {
      const r = DD[i], fil = (o, lado) => Object.entries(o).filter(([, v]) => Math.abs(v) >= 1).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
        .map(([k, v]) => `<tr><td style="padding:1px 10px 1px 0;color:#444">${esc(DCOMP[k] || k)}${DEST.has(k) ? ' <i style="color:#888">(estimado)</i>' : ''}</td><td style="text-align:right;font-variant-numeric:tabular-nums">${lado}${K(v)}</td></tr>`).join('');
      return `<b>${fd(r.f)}</b><table style="border-collapse:collapse;margin-top:4px;font-size:12px">
        <tr><td>Posición al empezar el día</td><td style="text-align:right">${Ms(r.ant)}</td></tr>${fil(r.o.e, '+ ')}${fil(r.o.s, '− ')}
        <tr><td style="border-top:1px solid #999;padding-top:3px"><b>Posición al cerrar</b> = ${Ms(r.ant)} + ${M(r.e)} − ${M(r.s)}</td><td style="border-top:1px solid #999;text-align:right;color:${r.saldo < 0 ? C.baja : C.sube}"><b>${Ms(r.saldo)}</b></td></tr></table>
        <div style="font-size:11px;color:#777;margin-top:4px">Tocá para ver los comprobantes del día.</div>`;
    };
    const smin = Math.min(0, ...DD.map(r => r.saldo)) / 1e6, smax = Math.max(0, ...DD.map(r => r.saldo)) / 1e6;
    const fmax = Math.max(...DD.map(r => Math.max(r.e, r.s))) / 1e6;
    const g0 = chart($('#cv-g0'), {
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      grid: [{ left: 50, right: 16, top: 16, height: '56%' }, { left: 50, right: 16, top: '70%', bottom: 26 }],
      tooltip: { ...tip(), trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: '#999' } }, formatter: ps => tipDia(ps[0].dataIndex) },
      xAxis: [{ type: 'category', data: xs, gridIndex: 0, boundaryGap: true, axisLabel: { show: false }, axisTick: { show: false }, axisLine: { show: false } },
        { type: 'category', data: xs, gridIndex: 1, boundaryGap: true, axisTick: { show: false }, axisLine: { lineStyle: { color: C.tinta } },
          axisLabel: { color: '#3D3D3D', fontSize: 10.5, interval: (i, v) => v.slice(8, 10) === '01', formatter: v => MES[+v.slice(5, 7) - 1] + '-' + v.slice(2, 4) } }],
      yAxis: [{ ...ejeY(v => nf(v, 0)), gridIndex: 0, min: Math.floor(smin), max: Math.ceil(smax) },
        { ...ejeY(v => nf(v, 0)), gridIndex: 1, min: -Math.ceil(fmax), max: Math.ceil(fmax), splitNumber: 2 }],
      series: [
        { type: 'line', name: 'Alcanza', xAxisIndex: 0, yAxisIndex: 0, step: 'end', symbol: 'none', silent: true, data: DD.map(r => Math.max(r.saldo, 0) / 1e6), lineStyle: { width: 0 }, areaStyle: { color: C.sube, opacity: 0.22 } },
        { type: 'line', name: 'Posición negativa', xAxisIndex: 0, yAxisIndex: 0, step: 'end', symbol: 'none', silent: true, data: DD.map(r => Math.min(r.saldo, 0) / 1e6), lineStyle: { width: 0 }, areaStyle: { color: C.baja, opacity: 0.28 } },
        { type: 'line', name: 'Posición', xAxisIndex: 0, yAxisIndex: 0, step: 'end', symbol: 'none', data: DD.map(r => r.saldo / 1e6), lineStyle: { width: 1.6, color: C.tinta }, itemStyle: { color: C.tinta },
          markLine: { silent: true, symbol: 'none', data: [{ yAxis: 0, lineStyle: { color: C.tinta, width: 1, type: 'solid' }, label: { show: false } }] },
          markPoint: { symbol: 'circle', symbolSize: 7, data: [
            { coord: [PD.minimo.f, PD.minimo.saldo / 1e6], itemStyle: { color: PD.minimo.saldo < 0 ? C.baja : C.sube }, label: { show: true, position: PD.minimo.saldo < 0 ? 'bottom' : 'top', align: PD.minimo.f > diaMas(PD.fin, -60) ? 'right' : 'center', formatter: 'mínimo ' + Ms(PD.minimo.saldo, 1) + ' · ' + fd(PD.minimo.f), fontSize: 11, fontWeight: 700, color: PD.minimo.saldo < 0 ? C.baja : C.sube } },
            ...(PD.primerRojo && PD.primerRojo.f !== PD.minimo.f ? [{ coord: [PD.primerRojo.f, PD.primerRojo.saldo / 1e6], itemStyle: { color: C.baja }, label: { show: true, position: 'bottom', distance: 8, align: 'left', formatter: 'primer día sin fondos · ' + fd(PD.primerRojo.f), fontSize: 11, fontWeight: 700, color: C.baja } }] : [])] } },
        { type: 'bar', name: 'Entra', xAxisIndex: 1, yAxisIndex: 1, barWidth: '60%', data: DD.map(r => ({ value: r.e / 1e6, itemStyle: { color: r.eEst > r.e / 2 ? '#A9C1DA' : C.c1 } })) },
        { type: 'bar', name: 'Vence', xAxisIndex: 1, yAxisIndex: 1, barWidth: '60%', barGap: '-100%', data: DD.map(r => ({ value: -r.s / 1e6, itemStyle: { color: r.sEst > r.s / 2 ? '#B9C0C5' : C.c8 } })) }]
    });
    g0.getZr().on('click', ev => { const pt = [ev.offsetX, ev.offsetY]; if (!g0.containPixel({ gridIndex: 0 }, pt) && !g0.containPixel({ gridIndex: 1 }, pt)) return; const i = g0.convertFromPixel({ xAxisIndex: 0 }, pt[0]); if (DD[Math.round(i)]) drillDia(D, DD[Math.round(i)]); });
    requestAnimationFrame(() => charts.forEach(c => { try { c.resize(); } catch (e) { /* */ } }));
    if (!window.__cvrs) { window.__cvrs = true; window.addEventListener('resize', () => charts.forEach(c => { try { c.resize(); } catch (e) { /* */ } })); }
    drill(D, F, mesSel && F.some(x => x.ym === mesSel) ? mesSel : (F.find(x => x.ym === ymMas(ymHoy, 1)) || F[F.length - 1]).ym, true);
  }

  // ---------------------------------------------------------------- drill-down de un día de la posición
  async function drillDia(D, r) {
    const el = $('#cv-dia'); if (!el || !r) return;
    const fila = (k, v, lado) => `<tr class="${DEST.has(k) || ['caja', 'prov_venc', 'vencidos_cli'].includes(k) ? '' : 'cl'}" data-comp="${k}"><td>${esc(DCOMP[k] || k)}${DEST.has(k) ? ' <span class="cv-mini">(estimado, sin comprobantes)</span>' : ''}</td><td class="n">${lado}${K(v)}</td></tr>`;
    const ent = Object.entries(r.o.e).filter(([, v]) => Math.abs(v) >= 1), sal = Object.entries(r.o.s).filter(([, v]) => Math.abs(v) >= 1);
    el.innerHTML = `<div class="cv-drill"><div class="cv-kick"><i></i>Detalle del día</div>
      <h3>${fd(r.f)}: ${r.saldo < 0 ? 'faltan' : 'quedan'} ${M(Math.abs(r.saldo))} después de pagar lo que vence</h3>
      <p class="cv-p">Posición al empezar ${Ms(r.ant)} + entra ${M(r.e)} − vence ${M(r.s)} = <b>${Ms(r.saldo)}</b>. Tocá un renglón para ver los comprobantes.</p>
      <div class="cv-dos">
        <table class="cv-tab"><thead><tr><th>Entra</th><th class="n">USD</th></tr></thead><tbody>${ent.map(([k, v]) => fila(k, v, '')).join('') || '<tr><td colspan=2 class="cv-mini">Nada.</td></tr>'}</tbody></table>
        <table class="cv-tab"><thead><tr><th>Vence</th><th class="n">USD</th></tr></thead><tbody>${sal.map(([k, v]) => fila(k, v, '')).join('') || '<tr><td colspan=2 class="cv-mini">Nada.</td></tr>'}</tbody></table>
      </div><div id="cv-ddocs"></div></div>`;
    el.querySelectorAll('tr.cl[data-comp]').forEach(tr => tr.onclick = async () => {
      const comp = tr.dataset.comp, box = $('#cv-ddocs');
      box.innerHTML = '<p class="cargando">Buscando los comprobantes…</p>';
      const q = new URLSearchParams({ mes: r.f.slice(0, 7), dia: r.f, comp, dias: S.dias, modo: S.modo, desfase: S.desfase, vencidos: '0' });
      let R; try { R = await fetch('/api/pentagono/cobertura-vencimientos/detalle?' + q, { credentials: 'same-origin' }).then(x => x.json()); if (R.ok === false) throw new Error(R.error); }
      catch (e) { box.innerHTML = `<div class="aviso">No se pudo leer el detalle: ${esc(e.message || e)}</div>`; return; }
      box.innerHTML = `<h3 style="font:400 21px/1.2 var(--serif);margin:16px 0 4px">${esc(DCOMP[comp] || comp)} · ${fd(r.f)}: ${M(R.total)} en ${nf(R.n, 0)} comprobantes</h3><p class="cv-mini">Fuente: ${esc(R.fuente)}.</p>
        <div class="cv-docs"><table class="cv-tab"><thead><tr><th>${comp.startsWith('prov') || comp === 'nc_prov' ? 'Proveedor' : 'Cliente'}</th><th>Comprobante</th><th class="n">USD</th></tr></thead><tbody>
        ${R.documentos.map(d => `<tr><td>${esc(d[2])}</td><td><span class="op">${esc(d[3])}</span></td><td class="n">${K(d[1])}</td></tr>`).join('')}</tbody></table></div>`;
    });
    el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function fuente(D) {
    return 'Fuente: Clarion (valores, ctacte, ctacte_prov, cbtes_aplica_val, mayor), capital empleado y presupuesto base EJ27. Supuestos: cobro de clientes a ' +
      (S.modo === 'dias' ? S.dias + ' días de la factura' : 'su vencimiento') + `; caja = ${nf(S.meses_caja, 1)} mes(es) de estructura; estructura pagada ${S.desfase} mes(es) después del devengo` + (S.nuevas ? '; incluye ventas y compras del presupuesto sin factura' : '') + '.';
  }

  // ---------------------------------------------------------------- drill-down de un mes
  function drill(D, F, ym, silencioso) {
    const x = F.find(z => z.ym === ym); if (!x) return;
    const C = colores(), el = $('#cv-drill');
    document.querySelectorAll('#cv-tabla tr.cl').forEach(tr => tr.classList.toggle('sel', tr.dataset.ym === ym));
    const fila = (lado, id) => { const v = (lado === 'F' ? x.F : x.O)[id] || 0; if (Math.abs(v) < 1) return '';
      const base = lado === 'F' ? x.fondos : x.oblig;
      return `<tr class="cl" data-comp="${id}"><td><i style="display:inline-block;width:10px;height:10px;background:${C[id]};margin-right:6px"></i>${esc(NOM[id])}<div class="op">${esc(x.op[id])}</div></td><td class="n">${M(v)}</td><td class="n">${base ? nf(v / base * 100, 0) + ' %' : '–'}</td></tr>`; };
    el.innerHTML = `<div class="cv-drill"><div class="cv-kick"><i></i>Detalle · ${esc(ESTADO[x.estado])}</div>
      <h3>${esc(fmL(ym))}: ${x.dif < 0 ? 'faltan' : 'sobran'} ${M(Math.abs(x.dif))} · cobertura ${X(x.cob)}</h3>
      <p class="cv-p">${M(x.fondos)} de fondos contra ${M(x.oblig)} de obligaciones. Tocá un renglón para ver los comprobantes.</p>
      <div class="cv-dos">
        <table class="cv-tab"><thead><tr><th>Fondos</th><th class="n">M USD</th><th class="n">Parte</th></tr></thead><tbody>${COMP.filter(c => c[2] === 'F').map(c => fila('F', c[0])).join('')}<tr class="tot"><td>Total</td><td class="n">${M(x.fondos)}</td><td></td></tr></tbody></table>
        <table class="cv-tab"><thead><tr><th>Obligaciones</th><th class="n">M USD</th><th class="n">Parte</th></tr></thead><tbody>${COMP.filter(c => c[2] === 'O').map(c => fila('O', c[0])).join('')}<tr class="tot"><td>Total</td><td class="n">${M(x.oblig)}</td><td></td></tr></tbody></table>
      </div><div id="cv-docs"></div></div>`;
    el.querySelectorAll('tr[data-comp]').forEach(tr => tr.onclick = () => docs(D, x, tr.dataset.comp));
    if (!silencioso) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  async function docs(D, x, comp) {
    const el = $('#cv-docs'), ym = x.ym;
    if (comp === 'caja') { el.innerHTML = `<p class="cv-p"><b class="r">Caja operativa</b>${esc(x.op.caja)}: ${M(x.F.caja)}. Sale del capital empleado; no tiene comprobantes propios.</p>`; return; }
    if (comp === 'ventas_nuevas' || comp === 'compras_nuevas') {
      const N = D.nuevas, v = comp === 'ventas_nuevas';
      el.innerHTML = `<p class="cv-p"><b class="r">${esc(NOM[comp])}</b>No hay comprobantes: es el presupuesto base de cada mes llevado a lo que se factura y a su plazo. ${esc(x.op[comp])}.</p>
        <table class="cv-tab"><thead><tr><th>Mes del presupuesto</th><th class="n">${v ? 'Venta' : 'Costo'} del presupuesto</th><th class="n">× relación</th><th class="n">Facturado</th></tr></thead><tbody>
        ${N.meses.map(r => `<tr><td>${fm(r.ym)}</td><td class="n">${M(v ? r.ventas_ppto : r.costo_ppto)}</td><td class="n">${nf(v ? N.relacion_ventas : N.relacion_compras, 3)}</td><td class="n">${M(v ? r.facturado_cli : r.facturado_prv)}</td></tr>`).join('')}</tbody></table>
        <p class="cv-mini">${esc(N.fuente)}. Plazo de las compras (meses desde la factura → parte): ${Object.entries(N.plazo_proveedores).filter(([, w]) => w >= 0.01).map(([k, w]) => k + ': ' + nf(w * 100, 0) + ' %').join(' · ')}.</p>`;
      return;
    }
    el.innerHTML = '<p class="cargando">Buscando los comprobantes…</p>';
    const q = new URLSearchParams({ mes: ym, comp, dias: S.dias, modo: S.modo, desfase: S.desfase, vencidos: S.vencidos_cli ? '1' : '0' });
    let R;
    try { R = await fetch('/api/pentagono/cobertura-vencimientos/detalle?' + q, { credentials: 'same-origin' }).then(r => r.json()); if (R.ok === false) throw new Error(R.error); }
    catch (e) { el.innerHTML = `<div class="aviso">No se pudo leer el detalle: ${esc(e.message || e)}</div>`; return; }
    const esEst = ['sue', 'imp', 'otr'].includes(comp);
    el.innerHTML = `<h3 style="font:400 21px/1.2 var(--serif);margin:16px 0 4px">${esc(NOM[comp])} · ${esc(fmL(ym))}: ${M(R.total)} en ${nf(R.n, 0)} ${esEst ? 'cuentas' : 'comprobantes'}</h3>
      <p class="cv-mini">Fuente: ${esc(R.fuente)}. ${esc(x.op[comp])}.</p>
      <div class="cv-dos">
        <div><table class="cv-tab"><thead><tr><th>${esEst ? 'Cuenta' : comp.startsWith('prov') || comp === 'nc_prov' ? 'Proveedor' : 'Cliente'}</th><th class="n">USD</th><th class="n">Parte</th>${esEst ? '' : '<th class="n">Docs.</th>'}</tr></thead><tbody>
          ${R.por_contraparte.slice(0, 25).map(r => `<tr><td>${esc(r[0])}</td><td class="n">${K(r[1])}</td><td class="n">${R.total ? nf(r[1] / R.total * 100, 1) + ' %' : '–'}</td>${esEst ? '' : `<td class="n">${r[2]}</td>`}</tr>`).join('')}
        </tbody></table>${R.por_contraparte.length > 25 ? `<p class="cv-mini">Y ${R.por_contraparte.length - 25} más.</p>` : ''}</div>
        ${esEst ? '<div></div>' : `<div class="cv-docs"><table class="cv-tab"><thead><tr><th>Fecha</th><th>Comprobante</th><th class="n">USD</th></tr></thead><tbody>
          ${R.documentos.map(r => `<tr><td>${esc(r[0].split('-').reverse().join('/'))}</td><td>${esc(r[2])}<div class="op">${esc(r[3])}</div></td><td class="n">${K(r[1])}</td></tr>`).join('')}
        </tbody></table></div>`}
      </div>${R.n > R.documentos.length && !esEst ? `<p class="cv-mini">Se muestran los ${R.documentos.length} comprobantes más grandes de ${nf(R.n, 0)}.</p>` : ''}`;
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['cobertura-vencimientos', '¿Alcanzan los fondos? Vencimiento a vencimiento', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prevemos', 'Caja', [['cobertura-vencimientos', '¿Alcanzan los fondos? Vencimiento a vencimiento']]]);
})();
