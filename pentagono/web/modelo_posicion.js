/* Tablero de la Dirección · Modelo de posición financiera.
   El ROIC se abre en dos partes y cada una tiene su flujograma:
   · Lo que NO se repite (la macro): variables → seis miradas del dólar → escenarios con su probabilidad → reglas de calce del
     balance → decisión de cobertura → resultado a 90 días y ROIC no repetible. Palancas: escenario (la app dice su probabilidad),
     caja a dólares, cobertura con futuro y «Maximizar la posición» (resultado esperado − λ × pérdida del peor 5 %, λ = 3).
   · Lo que SÍ se repite (el negocio): causas del NOPAT y partes del capital → ROIC repetible → EVA, y la misma cuenta por unidad
     de negocio con qué le falta a cada una. Palancas: bonificaciones de proveedores y días de crédito de insumos.
   Abajo, la cascada del margen al EVA y el detalle de cada paso del pronóstico.
   Datos: /api/tesoreria/modelo-posicion (tesoreria/modelo_posicion.py). Registro: window.RUTAS_EXTRA y MENU_EXTRA. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const VERDE = '#2B8A3E', NEG = '#9B2335', AZUL = '#1F4E79', AZUL2 = '#7FA7CF', GRIS = '#8C8C8C', LINEA = '#BDB8AE';
  const nf = (v, d = 0) => v == null || !isFinite(v) ? '–' : v.toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const sg = v => v > 0 ? '+' : v < 0 ? '−' : '';
  const fx = {
    p: (v, d = 1) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v * 100), d) + ' %',
    ps: (v, d = 1) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v * 100), d) + ' %',
    pp: (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v * 100), d) + ' pp',
    m: (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v) / 1e6, d) + ' M',      // de USD a M
    ms: (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v) / 1e6, d) + ' M',
    M: (v, d = 2) => v == null || !isFinite(v) ? '–' : (v < 0 ? '−' : '') + nf(Math.abs(v), d) + ' M',             // ya en M
    Ms: (v, d = 2) => v == null || !isFinite(v) ? '–' : sg(v) + nf(Math.abs(v), d) + ' M',
    tc: v => '$ ' + nf(v, 0),
    cj: v => v == null || !isFinite(v) ? '–' : Math.abs(v) >= 95000 ? sg(v) + nf(Math.abs(v) / 1e6, 2) + ' M' : sg(v) + nf(Math.abs(v) / 1e3, 1) + ' mil' };   // caja: mil si es chico
  const FNOM = { modelo: 'Modelo entrenado', paridad_tasas: 'Paridad de tasas', paridad_inflacion: 'Paridad de inflaciones', momento: 'Momento', futuro_A3: 'Dólar futuro A3', REM: 'REM (consultoras)' };
  const FEXP = { modelo: 'regresión con las 9 variables de la macro', paridad_tasas: 'lo que pagan los pesos contra los dólares', paridad_inflacion: 'inflación de acá contra la de EE. UU.',
    momento: 'la tendencia de los últimos meses', futuro_A3: 'lo que cobra el mercado por fijar el dólar', REM: 'lo que esperan las consultoras (BCRA)' };
  const CORTO = { 'Margen insumos a reposición': 'Margen de insumos', 'Margen granos': 'Margen de granos', 'Servicios y bonificaciones': 'Servicios y bonificaciones',
    'Estructura (TC real de EJ26)': 'Estructura', 'Financiación de proveedores': 'Financiación de proveedores', 'Tenencia de stock': 'Tenencia de stock',
    'Remedición en pesos': 'Remedición en pesos', 'Intereses en pesos': 'Intereses y colocaciones', 'Licuación de estructura': 'Licuación de estructura',
    'Provisión de rebates al cierre': 'Provisión de rebates' };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const tip = (t, filas, nota) => encodeURIComponent(`<b>${esc(t)}</b><table style="margin-top:4px;font-size:12px">${filas.filter(Boolean).map(([a, b]) => `<tr><td style="padding:1px 10px 1px 0;color:#555">${esc(a)}</td><td style="text-align:right;font-weight:600">${esc(b)}</td></tr>`).join('')}</table>${nota ? `<div style="margin-top:6px;color:#444;max-width:330px">${esc(nota)}</div>` : ''}`);
  const LAMBDA = 3;

  function estilos() {
    if ($('#mp-estilos')) return;
    const s = document.createElement('style'); s.id = 'mp-estilos';
    s.textContent = `
.mp-etq{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--tinta2);margin:0 0 6px;display:flex;align-items:center;gap:8px}
.mp-etq i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.mp-sec{border-top:2px solid var(--tinta);margin-top:30px;padding-top:8px}
.mp-sec h2{font:400 27px/1.2 var(--serif);margin:2px 0 6px;max-width:1000px}
.mp-sec .baj{font:italic 15px/1.5 var(--serif);color:var(--tinta2);margin:0 0 12px;max-width:1000px}
.mp-cifras{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:16px 0 10px}
.mp-cifra{padding:12px 18px 12px 0}.mp-cifra+.mp-cifra{padding-left:18px;border-left:1px solid var(--grilla)}
.mp-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.mp-cifra .v{font:400 32px/1.15 var(--serif);color:${AZUL};margin:4px 0}.mp-cifra .v .esp{color:${VERDE}}
.mp-cifra .d{font-size:12.5px;color:var(--tinta2)}
@media(max-width:900px){.mp-cifras{grid-template-columns:1fr 1fr}.mp-cifra:nth-child(3){padding-left:0;border-left:0}}
.mp-ver{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;margin:14px 0 4px}
.mp-l{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--gris)}
.mp-seg{display:inline-flex;border:1px solid var(--tinta)}.mp-seg button{border:0;background:var(--papel);padding:6px 14px;font:600 12px var(--sans);cursor:pointer;color:var(--tinta)}
.mp-seg button+button{border-left:1px solid var(--tinta)}.mp-seg button.on{background:var(--tinta);color:#fff}
.mp-seg button[disabled]{cursor:default;color:var(--gris)}.mp-seg button[disabled].on{background:#5A5A5A;color:#fff}
.mp-btn{border:1px solid ${VERDE};background:var(--papel);color:${VERDE};padding:6px 14px;font:700 12px var(--sans);cursor:pointer}
.mp-btn:hover{background:${VERDE};color:#fff}
.mp-pal{display:grid;grid-template-columns:1.35fr 1fr 1fr auto;gap:18px 28px;align-items:end;border-top:1px solid var(--grilla);border-bottom:1px solid var(--grilla);padding:12px 0;margin:6px 0 14px}
.mp-pal.b{grid-template-columns:1fr 1fr auto}
@media(max-width:1000px){.mp-pal,.mp-pal.b{grid-template-columns:1fr}}
.mp-pal .q{font:600 13px var(--sans);margin-bottom:6px}
.mp-pal input[type=range]{width:100%;accent-color:${AZUL}}
.mp-pal .r{font-size:12.5px;color:var(--tinta2);line-height:1.45;margin-top:4px}.mp-pal .r b{color:var(--tinta)}
.mp-chips{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:6px}
.mp-chip{border:1px solid var(--grilla);background:var(--papel);padding:3px 9px;font:500 11.5px var(--sans);cursor:pointer;color:var(--tinta2)}
.mp-chip.on{border-color:var(--tinta);color:var(--tinta);font-weight:700}
.mp-scroll{overflow-x:auto;padding-bottom:4px}
.fl{position:relative;display:grid;gap:0 40px;padding:4px 0 6px;min-width:1180px}
.fl.a{grid-template-columns:1.2fr 1fr 1.1fr 1.15fr 1.05fr 1fr}
.fl.b{grid-template-columns:1.45fr .95fr 1fr 1.1fr}
.fl-col{display:flex;flex-direction:column;gap:8px;min-width:0;position:relative;z-index:1}
.fl-col.centro{justify-content:space-around}
.fl-h{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--tinta);border-top:1px solid var(--tinta);padding-top:7px;margin-bottom:2px;min-height:52px}
.fl-h .k{font:400 19px/1 var(--serif);color:var(--gris);margin-right:6px;letter-spacing:0}
.fl-h small{display:block;font:italic 400 12.5px/1.35 var(--serif);text-transform:none;letter-spacing:0;color:var(--gris);margin-top:3px}
.fl-sub{font:600 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris);margin-top:6px}
.fl-n{background:var(--papel);border-top:1px solid var(--grilla);padding:6px 0 7px;transition:opacity .15s;cursor:default}
.fl-n .t{font:600 12.5px/1.3 var(--sans);color:var(--tinta)}
.fl-n .v{font:400 25px/1.15 var(--serif);color:${AZUL};font-variant-numeric:tabular-nums;margin:2px 0}
.fl-n .v.neg{color:${NEG}}.fl-n .v.esp{color:${VERDE}}.fl-n .v.tin{color:var(--tinta)}
.fl-n .d{font-size:12px;line-height:1.45;color:var(--tinta2)}
.fl-n .x{font-size:11.5px;line-height:1.4;color:var(--gris);margin-top:2px}
.fl-n.clave{border-top:2px solid var(--tinta)}
.fl-r{display:grid;grid-template-columns:1fr auto 58px;gap:8px;align-items:center;font-size:12px;padding:2.5px 0;color:var(--tinta)}
.fl-r .n2{color:var(--gris);font-size:11px}.fl-r .val{font-variant-numeric:tabular-nums;text-align:right;font-weight:600}
.fl-r .val.neg{color:${NEG}}.fl-r .val.esp{color:${VERDE}}
.fl-bar{height:6px;background:#F0EEE9;position:relative}.fl-bar i{position:absolute;top:0;bottom:0}
.fl-bar.div:after{content:"";position:absolute;left:50%;top:-2px;bottom:-2px;border-left:1px solid #9A968E}
.fl-par{display:grid;grid-template-columns:46px 1fr 62px;gap:6px;align-items:center;font-size:11.5px;color:var(--gris);margin:3px 0}
.fl-par .val{text-align:right;color:var(--tinta);font-weight:600;font-variant-numeric:tabular-nums}
.fl-ok{font:700 12px var(--sans);margin-top:3px}.fl-ok.no{color:${NEG}}.fl-ok.si{color:var(--tinta)}.fl-ok.esp{color:${VERDE}}
.fl svg.fl-lin{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:0;overflow:visible}
.fl svg.fl-lin path{fill:none;transition:opacity .15s,stroke .15s}
.fl svg.fl-lin text{font:600 10.5px var(--sans);fill:${GRIS}}
.fl.foco .fl-n{opacity:.28}.fl.foco .fl-n.on{opacity:1}
.fl.foco svg.fl-lin path,.fl.foco svg.fl-lin text{opacity:.1}.fl.foco svg.fl-lin path.on{opacity:1;stroke:var(--tinta)}
.fl-hist{display:block;width:100%;height:58px;margin:4px 0 2px}
.mp-lee{display:grid;grid-template-columns:1fr 1fr;gap:0 34px;margin:14px 0 4px}
.mp-lee>div{border-top:1px solid var(--tinta);padding-top:8px;font:15px/1.6 var(--serif);color:var(--tinta)}
.mp-lee>div.esp{border-top-color:${VERDE}}
.mp-lee h4{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;margin:0 0 4px;color:var(--tinta2)}
.mp-lee>div.esp h4{color:${VERDE}}
@media(max-width:900px){.mp-lee{grid-template-columns:1fr}}
.mp-leer{border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);padding:10px 0;margin:12px 0;font:15px/1.6 var(--serif);max-width:1000px;color:var(--tinta)}
.mp-t{border-collapse:collapse;font-size:12.5px;width:100%;margin:8px 0}
.mp-t th{font:600 11px var(--sans);text-align:right;padding:7px 10px;border-bottom:1px solid var(--tinta);vertical-align:bottom}
.mp-t th:first-child,.mp-t td:first-child{text-align:left}
.mp-t td{padding:6px 10px;text-align:right;border-bottom:1px solid #ECE8DF;font-variant-numeric:tabular-nums;vertical-align:top}
.mp-t td.neg{color:${NEG}}.mp-t td.esp{color:${VERDE};font-weight:600}.mp-t td.txt{text-align:left;color:var(--tinta2);line-height:1.45}
.mp-t tr.tot td{font-weight:700;border-bottom:1px solid var(--tinta)}.mp-t tr.grupo td{font:700 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris);padding-top:12px}
.mp-t td .sub{display:block;font-size:11px;color:var(--gris);font-weight:400}
.mp-t .rb{display:inline-block;width:70px;height:6px;background:#F0EEE9;position:relative;vertical-align:middle;margin-left:6px}
.mp-t .rb i{position:absolute;top:0;bottom:0}.mp-t .rb b{position:absolute;top:-3px;bottom:-3px;border-left:1.5px solid var(--tinta)}
.mp-graf-t{font:700 13px var(--sans);margin:12px 0 2px}
.mp-graf{height:290px}.mp-graf.mp-alta{height:400px}
.mp-dos{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px}.mp-dos>div{min-width:0}@media(max-width:1000px){.mp-dos{grid-template-columns:minmax(0,1fr)}}
.mp-sec,.mp-pal>div{min-width:0}.mp-graf{max-width:100%}
.mp-det{margin:10px 0}.mp-det>summary{cursor:pointer;font:700 13.5px var(--sans);padding:8px 0;border-bottom:1px solid var(--grilla)}
.fl.b2{grid-template-columns:1.45fr .95fr 1fr 1.1fr;row-gap:22px;align-items:stretch}
.fl-cel{display:flex;flex-direction:column;gap:8px;min-width:0;position:relative;z-index:1}
.fl-cel.mid{justify-content:center}
.fl-eq{display:flex;align-items:flex-end;gap:8px;margin:6px 0 2px;font:400 16px var(--serif);color:var(--gris)}
.fl-eq span{display:flex;flex-direction:column;align-items:center;font:500 10.5px var(--sans);color:var(--gris);text-transform:uppercase;letter-spacing:.04em}
.fl-eq span b{font:400 19px var(--serif);color:var(--tinta);text-transform:none;letter-spacing:0}
.mp-nota-eq{font:14px/1.55 var(--serif);color:var(--tinta2);max-width:1000px;margin:2px 0 6px}
.mp-eq{border-collapse:collapse;width:100%;min-width:1100px;font-size:13px;margin:6px 0 4px}
.mp-eq th{font:600 11px var(--sans);text-align:right;padding:6px 8px;border-bottom:1px solid var(--tinta);vertical-align:bottom;color:var(--tinta)}
.mp-eq th small{display:block;font:italic 400 11.5px var(--serif);color:var(--gris);letter-spacing:0}
.mp-eq td{padding:8px;text-align:right;border-bottom:1px solid #ECE8DF;font-variant-numeric:tabular-nums;vertical-align:top}
.mp-eq td b{font:400 19px/1.1 var(--serif);color:#1F4E79}.mp-eq td.neg b{color:#9B2335}.mp-eq td.esp b{color:#2B8A3E}
.mp-eq td .h{display:block;font-size:11px;color:var(--gris)}
.mp-eq td.op{color:var(--gris);font:400 15px var(--serif);padding:8px 2px;white-space:nowrap}
.mp-eq td.u{text-align:left;font:600 13px var(--sans);white-space:nowrap}.mp-eq td.vt{color:var(--tinta2)}
.mp-eq tr.sub td{border-bottom-color:#F3F1EC;padding-top:4px;padding-bottom:4px}.mp-eq tr.sub td b{font-size:15px}.mp-eq tr.sub td.u{font-weight:400;color:var(--tinta2)}
.mp-eq tr.tot td{border-top:1px solid var(--tinta);border-bottom:2px solid var(--tinta)}.mp-eq tr.tot td.u{font-weight:700}
.mp-abre{border:0;background:none;color:#1F4E79;font:600 11px var(--sans);cursor:pointer;padding:0 0 0 8px}
.mp-mr{width:100%;height:auto;display:block;font-family:var(--sans)}
.mp-mr text{font-size:11px;fill:#6B6B6B}.mp-mr text.ax{font-size:11.5px;fill:#333;font-weight:600}.mp-mr text.lb{font-size:12.5px;fill:var(--tinta);font-weight:600}
.mp-mr text.cv{fill:#2B8A3E;font-weight:700;font-size:12px}.mp-mr text.cv2{fill:#2B8A3E;font-size:11.5px;font-style:italic}.mp-mr text.cv3{fill:#9B2335;font-size:11.5px;font-style:italic}
.mp-cas-w{display:grid;grid-template-columns:minmax(120px,200px) 1fr;gap:0 10px;align-items:start}
.mp-cas-n{padding-top:16px}.mp-cas-n div{height:26px;display:flex;align-items:center;font:500 12px/1.15 var(--sans);color:var(--tinta);cursor:pointer}
.mp-cas-n div.tot{font-weight:700;cursor:default}
.mp-cas{width:100%;height:auto;display:block;font-family:var(--sans)}.mp-cas text.ej{font-size:10px;fill:#8C8C8C}
.mp-cas text.nn{font-size:12px;fill:var(--tinta)}.mp-cas text.nt{font-size:12px;fill:var(--tinta);font-weight:700}
.mp-cas text.vv{font-size:11.5px;fill:var(--tinta);font-weight:600}.mp-cas text.vt{font-size:12.5px;fill:var(--tinta);font-weight:700}
.mp-cas g[data-v]{cursor:pointer}.mp-cas g[data-v]:hover rect.b{opacity:.75}
.mp-como{border-top:1px solid var(--tinta);padding-top:8px;font:14.5px/1.55 var(--serif);color:var(--tinta)}
.mp-como h4{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.08em;margin:0 0 4px;color:var(--tinta2)}
.mp-como p{margin:0 0 8px}.mp-como p.ul{color:var(--tinta2);border-top:1px solid var(--grilla);padding-top:8px}
.mp-emp-h,.mp-emp>summary{display:grid;grid-template-columns:minmax(170px,1.4fr) 110px minmax(90px,1fr) 130px 150px;gap:6px 16px;align-items:center}
.mp-emp-h{font:600 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris);border-bottom:1px solid var(--tinta);padding:20px 0 6px}
.mp-emp{border-bottom:1px solid #ECE8DF}.mp-emp>summary{list-style:none;cursor:pointer;padding:9px 0}.mp-emp>summary::-webkit-details-marker{display:none}
.mp-emp>summary:hover{background:#FAF9F6}
.mp-emp .nm{font:600 13.5px var(--sans);color:var(--tinta)}.mp-emp .nm .hp{display:block;font:400 11.5px var(--sans);color:var(--gris);margin:1px 0 0 14px}
.mp-emp .nm:before{content:"▸";display:inline-block;width:14px;color:var(--gris);font-size:11px;transition:transform .15s}
.mp-emp[open] .nm:before{transform:rotate(90deg)}
.mp-emp .em{font:400 22px/1 var(--serif);text-align:right;font-variant-numeric:tabular-nums}.mp-emp .em.mas{color:${AZUL}}.mp-emp .em.men{color:${AZUL2}}
.mp-emp .em small,.mp-emp .ds small{display:block;font:400 10.5px var(--sans);color:var(--gris);margin-top:3px}
.mp-emp .ds{font:600 13px var(--sans);text-align:right;font-variant-numeric:tabular-nums}.mp-emp .ds.neg{color:${NEG}}.mp-emp .ds.esp{color:${VERDE}}
.mp-emp .qg{font:500 12px var(--sans);color:var(--tinta2)}
.mp-emp .bd .fl-bar{display:block;width:100%;height:8px}
.mp-emp .cu{padding:2px 0 12px 14px;max-width:880px;font:14.5px/1.6 var(--serif);color:var(--tinta)}.mp-emp .cu p{margin:0 0 7px}
.mp-emp .cu p.op{font:12.5px/1.6 var(--sans);color:var(--tinta2);border-left:2px solid var(--grilla);padding-left:10px}
.mp-emp.flash{background:#F3F6FA;transition:background 1.2s}
@media(max-width:760px){.mp-emp-h{display:none}.mp-emp>summary{grid-template-columns:1fr auto}.mp-emp .bd,.mp-emp .qg{display:none}.mp-emp .ds{grid-column:2}
 .mp-cas-w{grid-template-columns:1fr}.mp-cas-n{display:none}}
.dr-miga-l{font-size:12.5px;color:var(--tinta2);margin:4px 0 10px}.dr-miga-l a{color:#1F4E79}
.dr-niv{margin:0 0 14px}.dr-tit{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:baseline;margin-bottom:5px;font-size:13px}.dr-tit span{color:var(--tinta2)}
.dr-v1{font:600 10.5px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.dr-vis button{padding:3px 10px;font-size:11px}
.dr-bar{display:flex;height:46px;gap:2px}
.dr-seg{position:relative;color:#fff;overflow:hidden;padding:5px 7px;font-size:11px;line-height:1.25;cursor:default;transition:opacity .15s;min-width:2px}
.dr-seg.abre{cursor:pointer}.dr-seg.abre:hover{opacity:.85}
.dr-seg span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.dr-seg b{font:600 13px var(--sans)}
.dr-bar:has(.sel) .dr-seg:not(.sel){opacity:.35}.dr-seg.sel{outline:2px solid var(--tinta);outline-offset:1px}
.dr-t{max-width:760px}.dr-t a{color:#1F4E79;text-decoration:none}
.fl.c{grid-template-columns:1.25fr 1.2fr .8fr .8fr;row-gap:12px}
.mp-linea{border-top:2px solid #2B8A3E;border-bottom:1px solid var(--grilla);padding:10px 0 11px;margin:6px 0 14px;font:16px/1.6 var(--serif);max-width:1100px}
.mp-linea .k{font:700 12px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:#2B8A3E;margin-right:4px}
.mp-linea .n{color:#2B8A3E;font-weight:700}
.cj-g{width:100%;height:auto;display:block;font-family:var(--sans)}
.cj-g text{font-size:11px;fill:#6B6B6B}.cj-g text.sel{fill:var(--tinta);font-weight:700}.cj-g text.mn{fill:#9B2335;font-weight:600}.cj-g text.rl{font-size:10.5px;fill:#333}
.cj-g .cj-mes{cursor:pointer}.cj-g .cj-mes:hover{fill:#F7F5F0}
.cj-t{border-collapse:collapse;font-size:12.5px;min-width:100%;margin:6px 0}
.cj-t th{font:600 12px var(--sans);text-align:right;padding:6px 10px;border-bottom:1px solid var(--tinta);white-space:nowrap;vertical-align:bottom}
.cj-t th small{display:block;font:italic 400 11px var(--serif);color:var(--gris);text-transform:none}
.cj-t th.ir{cursor:pointer;color:#1F4E79}.cj-t th.ir:hover{text-decoration:underline}
.cj-t th.c,.cj-t td.c{text-align:left;position:sticky;left:0;background:var(--papel);z-index:1;min-width:290px;max-width:330px}
.cj-t td{padding:6px 10px;text-align:right;border-bottom:1px solid #ECE8DF;font-variant-numeric:tabular-nums;white-space:nowrap}
.cj-t td.c{white-space:normal}
.cj-t .tot{border-left:1px solid var(--tinta);font-weight:700}
.cj-t td.neg{color:#9B2335}.cj-t td.cero{color:#C2BEB6}.cj-t td.esp{color:#2B8A3E}
.cj-t tr.sal td{font-weight:700;border-top:1px solid var(--tinta)}.cj-t tr.sal td.bajo,.cj-t td.bajo{color:#9B2335}
.cj-t tr.neto td{font-weight:700;border-top:1px solid var(--tinta)}
.cj-t tr.min td{color:var(--tinta2);font-size:12px}
.cj-t tr.prop td{background:rgba(43,138,62,.05)}.cj-t tr.prop td.c{color:#2B8A3E;font-weight:600;background:var(--papel)}.cj-t .pr{color:#2B8A3E}
.cj-t tr.esc td.c{font-style:italic}
.cj-t tr.subf td{font-size:11.5px;color:var(--tinta2);border-bottom-color:#F3F1EC}.cj-t .sub{padding-left:22px;display:inline-block}
.cj-t .h{display:block;font-size:10.5px;color:var(--gris);font-weight:400}
.cj-ab{border:0;background:none;color:#1F4E79;cursor:pointer;font-size:11px;padding:0 6px 0 0}
.mp-tip{position:fixed;z-index:50;max-width:360px;background:var(--papel);border:1px solid var(--tinta);box-shadow:0 4px 18px rgba(0,0,0,.14);padding:10px 12px;font:12.5px/1.45 var(--sans);pointer-events:none;display:none}
.mp-tip b{font-family:var(--serif);font-size:14px}
`;
    document.head.appendChild(s);
  }

  // ======================================================================= motor financiero (la macro y la cobertura)
  function motorFin(D) {
    const hg = D.al_horizonte.histograma, tot = hg.n.reduce((a, b) => a + b, 0);
    const pts = [];                                                      // 10 puntos uniformes por tramo del histograma
    hg.n.forEach((n, i) => { const a = hg.bordes[i], b = hg.bordes[i + 1]; for (let j = 0; j < 10; j++) pts.push([a + (b - a) * (j + 0.5) / 10, n / tot / 10]); });
    const pMayor = x => pts.reduce((s, [d, p]) => s + (d >= x ? p : 0), 0);
    const cuantil = q => { let c = 0; for (const [d, p] of pts) { c += p; if (c >= q) return d; } return pts[pts.length - 1][0]; };
    const pr = D.reglas[2].propuesta, pos = D.posicion.pesos, cajaP = pr.caja_a_dolares, Prest = pos - cajaP;
    const fs = D.mercado.futuro_al_horizonte ? D.mercado.futuro_al_horizonte / D.mercado.spot : 1.05;
    const com1 = pr.comision || 0, gar1 = pr.garantia || 0, opt = (D.optimizacion.optimo || {}).esperado_usd || 0, k = 365 / D.dias;
    const dv = d => 1 - 1 / (1 + d);                                     // lo que pierde en dólares un peso cuando el dólar sube d
    function fin(a, h) {
      const hf = h * Prest;
      // resultado en USD a 90 días: pesos que quedan sin cubrir + dólar futuro + caja (en pesos o en dólares invertidos)
      const r = d => -(Prest - hf) * dv(d) + hf * (1 - fs) / (1 + d) - h * com1 - (1 - a) * cajaP * dv(d) + a * opt;
      const rr = pts.map(([d, p]) => [r(d), p]).sort((x, y) => x[0] - y[0]);
      let c = 0, s = 0; for (const [v, p] of rr) { const t = Math.min(p, 0.05 - c); if (t <= 0) break; s += v * t; c += t; }
      const E = pts.reduce((s2, [d, p]) => s2 + r(d) * p, 0), cola = s / 0.05;
      return { a, h, r, E, cola, obj: E + LAMBDA * Math.min(cola, 0), m: a * cajaP, hf, sinCubrir: Prest - hf + (1 - a) * cajaP,
        cubierto: a * cajaP + hf, comision: h * com1, garantia: h * gar1, remAnual: (E - a * opt) * k / 1e6, cajaAnual: a * opt * k / 1e6 };
    }
    function maximizar() {
      let best = null;
      for (let i = 0; i <= 20; i++) for (let j = 0; j <= 20; j++) { const f = fin(i / 20, j / 20); if (!best || f.obj > best.obj + 1e-9) best = f; }
      return best;
    }
    return { pMayor, cuantil, fin, maximizar, pos, cajaP, Prest, fs, k, pts };
  }

  // ======================================================================= motor del negocio (ROIC repetible por unidad)
  function motorNeg(D) {
    const N = D.negocio, t = D.roic.t, w = D.roic.wacc;
    const bon0 = N.bonificaciones / N.ventas_insumos;
    const ORDEN = ['ins', 'comb', 'gra', 'serv'].filter(k => N.unidades[k]);
    const causas = Object.keys(D.roic.hoy.causas_rep), partes = ['deudores', 'inventario', 'bienes_uso', 'caja_op'];
    function calc(bon, dd) {
      const dBon = (bon - bon0) * N.ventas_insumos, U = {};
      ORDEN.forEach(id => {
        const u = N.unidades[id], c = { ...u.causas_rep }, cap = { ...u.capital };
        if (id === 'ins') { c['Servicios y bonificaciones'] += dBon; cap.deudores = Math.max(0, cap.deudores - dd * u.ventas / 365); }
        const antes = causas.reduce((s, x) => s + (c[x] || 0), 0), K = partes.reduce((s, x) => s + (cap[x] || 0), 0), nop = antes * (1 - t);
        U[id] = { id, n: u.n, ventas: u.ventas, c, cap, antes, nopat: nop, K, roic: nop / K, eva: nop - w * K,
          dias: Object.fromEntries(partes.map(x => [x, (cap[x] || 0) / u.ventas * 365])) };
      });
      const T = { c: {}, cap: {}, ventas: 0, antes: 0, nopat: 0, K: 0 };
      causas.forEach(x => T.c[x] = ORDEN.reduce((s, id) => s + (U[id].c[x] || 0), 0));
      partes.forEach(x => T.cap[x] = ORDEN.reduce((s, id) => s + (U[id].cap[x] || 0), 0));
      ORDEN.forEach(id => { T.ventas += U[id].ventas; T.antes += U[id].antes; T.nopat += U[id].nopat; T.K += U[id].K; });
      T.ventas = D.roic.ventas || T.ventas;   // venta de la empresa (los servicios cobrados no son venta en el total oficial)
      T.roic = T.nopat / T.K; T.eva = T.nopat - w * T.K; T.margen = T.antes / T.ventas; T.rot = T.ventas / T.K;
      T.dias = Object.fromEntries(partes.map(x => [x, T.cap[x] / T.ventas * 365])); T.diasTot = T.K / T.ventas * 365;
      return { U, T, bon, dd, dBon };
    }
    return { calc, bon0, ORDEN, causas, partes, t, w, meta: N.meta_bonif, insDias: N.unidades.ins ? N.unidades.ins.dias.deudores : 0, CAPN: N.capital_nombres };
  }

  // ======================================================================= flujogramas: cajas en HTML + líneas medidas
  const col = (k, tit, sub, html, cls = '') => `<div class="fl-col ${cls}"><div class="fl-h"><span class="k">${k}</span>${tit}<small>${sub}</small></div>${html}</div>`;
  const nodo = (id, html, cls = '', t = '') => `<div class="fl-n ${cls}" data-id="${id}"${t ? ` data-tip="${t}"` : ''}>${html}</div>`;
  const barra = (v, max, c) => `<span class="fl-bar"><i style="left:0;width:${Math.min(100, Math.abs(v) / max * 100)}%;background:${c}"></i></span>`;
  const barraDiv = (v, max, c) => { const w = Math.min(50, Math.abs(v) / max * 50); return `<span class="fl-bar div"><i style="${v >= 0 ? 'left:50%' : `left:${50 - w}%`};width:${w}%;background:${c}"></i></span>`; };

  function conectar(cont, aristas) {
    let svg = cont.querySelector(':scope > svg.fl-lin');
    if (!svg) { svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('class', 'fl-lin'); cont.prepend(svg); }
    const R0 = cont.getBoundingClientRect(); if (!R0.width) return;
    const caja = id => { const e = cont.querySelector(`[data-id="${id}"]`); if (!e) return null; const r = e.getBoundingClientRect(); return { l: r.left - R0.left, r: r.right - R0.left, t: r.top - R0.top, b: r.bottom - R0.top }; };
    svg.setAttribute('viewBox', `0 0 ${R0.width} ${R0.height}`);
    svg.innerHTML = `<defs><marker id="fl-m-${cont.id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,1.5 L8,5 L0,8.5" fill="none" stroke="${GRIS}" stroke-width="1.3"/></marker></defs>` +
      (() => {
        // varias flechas que llegan (o salen) de la misma caja se reparten a lo alto, en el orden de la otra punta
        const L = aristas.map(([de, a, o = {}]) => ({ de, a, o, A: caja(de), B: caja(a) })).filter(e => e.A && e.B);
        const reparte = (clave, punta, otra, campo) => {
          const g = {}; L.forEach(e => (g[e[clave]] = g[e[clave]] || []).push(e));
          Object.values(g).forEach(gr => { if (gr.length < 2) return; gr.sort((p, q) => (p[otra].t + p[otra].b) - (q[otra].t + q[otra].b));
            gr.forEach((e, i) => { const R = e[punta], h = Math.min(R.b - R.t, 26 * gr.length); e[campo] = (R.t + R.b) / 2 - h / 2 + h * (i + 0.5) / gr.length; }); });
        };
        reparte('a', 'B', 'A', 'yB'); reparte('de', 'A', 'B', 'yA');
        return L;
      })().map(({ de, a, o, A, B, yA, yB }) => {
        const x1 = A.r + 3, y1 = yA != null ? yA : (A.t + A.b) / 2, x2 = B.l - 4, y2 = yB != null ? yB : (B.t + B.b) / 2, mx = (x1 + x2) / 2;
        return `<path class="${o.cl || ''}" data-de="${de}" data-a="${a}" d="M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}" stroke="${o.c || LINEA}" stroke-width="${o.w || 1}"${o.da ? ` stroke-dasharray="${o.da}"` : ''} marker-end="url(#fl-m-${cont.id})"/>` +
          (o.lab ? `<text x="${mx}" y="${Math.min(y1, y2) + Math.abs(y2 - y1) / 2 - 5}" text-anchor="middle">${esc(o.lab)}</text>` : '');
      }).join('');
  }
  function interaccion(cont) {
    const tp = $('#mp-tip');
    const limpiar = () => { cont.classList.remove('foco'); $$('.on', cont).forEach(x => x.classList.remove('on')); tp.style.display = 'none'; };
    cont.onmouseover = e => {
      const n = e.target.closest('[data-id]'); if (!n || !cont.contains(n)) { limpiar(); return; }
      const id = n.dataset.id; $$('.on', cont).forEach(x => x.classList.remove('on')); cont.classList.add('foco'); n.classList.add('on');
      $$('svg.fl-lin path[data-de]', cont).forEach(p => {
        if (p.dataset.de === id || p.dataset.a === id) { p.classList.add('on'); const o = cont.querySelector(`[data-id="${p.dataset.de === id ? p.dataset.a : p.dataset.de}"]`); if (o) o.classList.add('on'); }
      });
      const t = e.target.closest('[data-tip]');
      if (t && cont.contains(t)) { tp.innerHTML = decodeURIComponent(t.dataset.tip); tp.style.display = 'block'; } else tp.style.display = 'none';
    };
    cont.onmousemove = e => { tp.style.left = Math.min(e.clientX + 14, window.innerWidth - 380) + 'px'; tp.style.top = Math.min(e.clientY + 14, window.innerHeight - 160) + 'px'; };
    cont.onmouseleave = limpiar;
  }

  function tipSimple(cont) {
    const tp = $('#mp-tip');
    cont.onmouseover = e => { const t = e.target.closest('[data-tip]'); if (t && cont.contains(t)) { tp.innerHTML = decodeURIComponent(t.getAttribute('data-tip')); tp.style.display = 'block'; } else tp.style.display = 'none'; };
    cont.onmousemove = e => { tp.style.left = Math.min(e.clientX + 14, window.innerWidth - 380) + 'px'; tp.style.top = Math.min(e.clientY + 14, window.innerHeight - 160) + 'px'; };
    cont.onmouseleave = () => { tp.style.display = 'none'; };
  }

  // ---------------------------------------------------------------- qué empuja al dólar: helpers y sección explicada
  const vfmtV = (v, x) => x == null ? '–' : v.id === 'eleccion_6m' ? (x >= 0.999 ? 'sí' : x <= 0.001 ? 'no' : fx.p(x, 0) + ' de los meses')
    : v.id === 'embi_k' ? nf(x * 1000) + ' pb' : v.id === 'd_embi3_k' ? (x > 0 ? '+' : x < 0 ? '−' : '') + nf(Math.abs(x) * 1000) + ' pb'
    : v.id === 'desalineo_tcr' ? fx.ps(x, 1) : fx.p(x, 1);
  const perEnt = MM => MM && MM.entrenamiento ? `${MM.entrenamiento.desde.slice(0, 4)}–${MM.entrenamiento.hasta.slice(0, 4)}` : 'histórico';
  // USD con signo, en mil o M
  const usdTxt = (v, sig = true) => { const a = Math.abs(v), t = a >= 95000 ? nf(a / 1e6, 2) + ' M' : nf(a / 1e3, 0) + ' mil'; return (sig ? (v < 0 ? '−' : v > 0 ? '+' : '') : '') + 'USD ' + t; };
  // lo que pierde (o gana) DESAB por cada punto de devaluación: pesos sin cubrir × (1 − 1/1,01); en ROIC, después de impuesto sobre el capital
  function unPunto(D, F) {
    const expo = F ? F.sinCubrir : D.posicion.pesos, usd = expo * (1 - 1 / 1.01);
    return { expo, usd, roic: usd / 1e6 * (1 - D.roic.t) / D.roic.K };
  }
  const QUE = {
    brecha: ['La distancia entre el dólar libre y el oficial.', 'Cuando es grande, el mercado ya paga un dólar más caro y el oficial termina acercándose.'],
    embi_k: ['Lo que paga Argentina por encima de los bonos de EE. UU.', 'El modelo lo lee junto con su cambio: un riesgo país alto pero quieto suele llegar después de que el dólar ya saltó. Lo que empuja es que suba (la fila del cambio), no el nivel.'],
    d_embi3_k: ['Cuánto subió o bajó el riesgo país en los últimos 3 meses.', 'Si sube, salen capitales, se compran dólares y el peso se debilita.'],
    tasa_real: ['La tasa en pesos menos la inflación de 12 meses.', 'En la historia, las tasas reales altas aparecieron como defensa ante corridas: el modelo las lee como señal de tensión, no como ancla.'],
    inflacion: ['La inflación del mes.', 'El dólar acompaña a los precios: con más inflación hace falta más devaluación para que el peso no se encarezca.'],
    desalineo_tcr: ['El tipo de cambio real contra su promedio de 5 años. Negativo = peso caro (atraso).', 'Un peso caro abarata importar y encarece exportar; tarde o temprano se corrige con devaluación.'],
    emae_yoy: ['La actividad económica contra un año atrás.', 'Con la economía cayendo entran menos dólares y se piden menos pesos.'],
    eleccion_6m: ['Si hay una elección nacional en los próximos 6 meses.', 'Antes de votar, empresas y familias se cubren comprando dólares.'],
    dev_pasada3: ['Cuánto subió el dólar en los últimos 3 meses.', 'Si ya subió mucho, parte del ajuste está hecho y el modelo espera algo menos.']
  };
  const ART = { brecha: 'la', embi_k: 'el', d_embi3_k: 'el', tasa_real: 'la', inflacion: 'la', desalineo_tcr: 'el', emae_yoy: 'la', eleccion_6m: 'la', dev_pasada3: 'la' };
  const conArt = (v, may) => { const t = `${ART[v.id] || 'la'} ${v.n.charAt(0).toLowerCase() + v.n.slice(1)}`.replace('(emae)', '(EMAE)').replace('(tcr)', '(TCR)'); return may ? t.charAt(0).toUpperCase() + t.slice(1) : t; };
  function empujes(D, F, S) {
    const MM = D.modelo_macro || {}, V = [...D.variables].sort((a, b) => (b.aporte || 0) - (a.aporte || 0)), un = unPunto(D, F);
    const suma = V.reduce((s, v) => s + (v.aporte || 0), 0), per = perEnt(MM), maxV = Math.max(...V.map(z => Math.abs(z.aporte)), 0.01);
    // cascada horizontal: trimestre normal → empujes → lo que ve el modelo
    const pasos = [{ n: `Trimestre normal (${per})`, a: 0, b: MM.base, tot: true }];
    let acc = MM.base; V.forEach(v => { pasos.push({ n: v.n, a: acc, b: acc + v.aporte, v, id: v.id }); acc += v.aporte; });
    pasos.push({ n: 'Lo que ve el modelo', a: 0, b: MM.modelo_3m, tot: true, fin: true });
    const xs = pasos.flatMap(p => [p.a, p.b]), lo = Math.min(0, ...xs), hi = Math.max(...xs) * 1.12, LB = 200, W = 430, h = 26;
    const X = x => LB + (x - lo) / (hi - lo) * W;
    const svg = `<svg class="mp-cas" viewBox="0 0 ${LB + W + 60} ${pasos.length * h + 20}" role="img" aria-label="Cascada de la devaluación a 3 meses">
      ${[0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3].filter(t => t <= hi).map(t => `<line x1="${X(t)}" x2="${X(t)}" y1="14" y2="${pasos.length * h + 14}" stroke="${t === 0 ? '#9A968E' : '#ECE8DF'}"/><text x="${X(t)}" y="10" text-anchor="middle" class="ej">${nf(t * 100)} %</text>`).join('')}
      ${pasos.map((p, i) => { const y = 16 + i * h, a = Math.min(p.a, p.b), w = Math.max(Math.abs(p.b - p.a) / (hi - lo) * W, 1.5);
        const c = p.tot ? (p.fin ? AZUL : '#5A5A5A') : (p.b >= p.a ? AZUL : AZUL2);
        const op = p.tot ? (p.fin ? `${fx.p(MM.base, 1)} ${suma < 0 ? '−' : '+'} ${nf(Math.abs(suma) * 100, 1)} pp = ${fx.p(MM.modelo_3m, 1)}` : `Devaluación a 3 meses que espera el modelo con todas las variables en su promedio ${per}`)
          : `${nf(p.v.coef, 3)} × (${vfmtV(p.v, p.v.valor)} − ${vfmtV(p.v, p.v.prom)}) = ${fx.pp(p.v.aporte, 1)}`;
        return `<g ${p.id ? `data-v="${p.id}"` : ''} data-tip="${tip(p.n, [['Cuenta', op]].concat(p.v ? [['A DESAB, si se da', `${usdTxt(-p.v.aporte * 100 * un.usd)} · ${fx.pp(-p.v.aporte * 100 * un.roic, 2)} de ROIC`]] : []), p.v ? 'Tocá para ver qué significa.' : '')}">
          <rect x="0" y="${y - 3}" width="${LB + W + 60}" height="${h}" fill="transparent"/>
          <text x="0" y="${y + 13}" class="${p.tot ? 'nt' : 'nn'}">${esc(p.n)}</text>
          <rect class="b" x="${X(a)}" y="${y + 2}" width="${w}" height="${h - 10}" fill="${c}"/>
          ${!p.fin ? `<line x1="${X(p.b)}" x2="${X(p.b)}" y1="${y + h - 8}" y2="${y + h + 2}" stroke="#9A968E" stroke-dasharray="2 2"/>` : ''}
          <text x="${X(Math.max(p.a, p.b)) + 6}" y="${y + 13}" class="${p.tot ? 'vt' : 'vv'}">${p.tot ? fx.p(p.b, 1) : fx.pp(p.v.aporte, 1)}</text></g>`; }).join('')}</svg>`;
    const comb = D.devaluacion.media_3m_combinada;
    const filas = V.map(v => {
      const pos = v.aporte > 0, usd = -v.aporte * 100 * un.usd, roic = -v.aporte * 100 * un.roic, arriba = v.valor > v.prom, Q = QUE[v.id] || ['', ''];
      const lee = `Hoy ${vfmtV(v, v.valor)} contra ${vfmtV(v, v.prom)} de promedio: ${Math.abs(v.aporte) < 0.002 ? 'casi lo normal, no mueve' : `${arriba ? 'más alto' : 'más bajo'} que lo normal, por eso ${pos ? 'suma' : 'resta'} ${nf(Math.abs(v.aporte) * 100, 1)} pp`}.`;
      return `<details class="mp-emp" data-v="${v.id}"><summary>
          <span class="nm">${esc(v.n)}<span class="hp">hoy ${vfmtV(v, v.valor)} · promedio ${vfmtV(v, v.prom)}</span></span>
          <span class="em ${pos ? 'mas' : 'men'}">${fx.pp(v.aporte, 1)}<small>de devaluación</small></span>
          <span class="bd">${barraDiv(v.aporte, maxV, pos ? AZUL : AZUL2)}</span>
          <span class="ds ${usd < 0 ? 'neg' : 'esp'}">${usdTxt(usd)}<small>${fx.pp(roic, 2)} de ROIC</small></span>
          <span class="qg">${pos ? 'A favor de los dólares' : 'A favor de los pesos'}</span></summary>
        <div class="cu"><p><b>Qué mide.</b> ${Q[0]} <b>Por qué mueve al dólar.</b> ${Q[1]}</p><p>${lee}</p>
          <p class="op">Cuenta: ${nf(v.coef, 3)} (cuánto movió el dólar, en ${per}, cada unidad de esta variable) × (${vfmtV(v, v.valor)} − ${vfmtV(v, v.prom)}) = <b>${fx.pp(v.aporte, 1)}</b> de devaluación a 3 meses.<br>
          A DESAB, si ese empuje se da: USD ${fx.m(un.expo)} en pesos sin cubrir × ${nf(Math.abs(v.aporte) * 100, 1)} % ≈ <b>${usdTxt(usd)}</b>; después del impuesto (${fx.p(D.roic.t, 0)}) y sobre USD ${fx.M(D.roic.K, 1)} de capital empleado = <b>${fx.pp(roic, 2)}</b> de ROIC.</p>
          <p>${pos ? '<b>Ganás</b> con dólares: caja en USD, futuro comprado, deudas en pesos. <b>Perdés</b> con pesos: cheques, cuentas a cobrar y caja en pesos valen menos dólares.' : '<b>Ganás</b> con pesos invertidos a tasa: rinden más de lo que sube el dólar. <b>Perdés</b> si te pasaste a dólares antes de tiempo o pagaste caro el futuro.'}</p></div></details>`; }).join('');
    const sumUsd = -suma * 100 * un.usd, sumRoic = -suma * 100 * un.roic;
    return `<div class="mp-dos"><div>
        <div class="mp-graf-t">De un trimestre normal a lo que ve el modelo</div>
        <div class="x" style="font-size:12px;color:var(--gris);margin-bottom:4px">Devaluación del peso a 3 meses, % · al ${D.hoy.split('-').reverse().join('/')}</div>
        ${svg}
        <div class="x" style="font-size:11.5px;color:var(--gris);margin-top:4px">Fuente: Equipo JPR con BCRA, INDEC, EMBI y dólar BNA; regresión de ${MM.entrenamiento ? MM.entrenamiento.meses : ''} meses (${per}). Pasá el mouse por una barra para ver la cuenta; tocala para abrir la variable.</div></div>
      <div class="mp-como"><h4>Cómo leerlo</h4>
        <p><b>Son puntos de devaluación del peso, no de ROIC.</b> «${fx.pp(V[0].aporte, 1)}» en ${esc(conArt(V[0]))} quiere decir que, por esa variable, el modelo espera que el dólar suba ${nf(V[0].aporte * 100, 1)} puntos más en 3 meses que en un trimestre normal.</p>
        <p><b>Positivo (azul oscuro):</b> empuja el dólar hacia arriba. Gana quien tiene dólares; pierde quien tiene pesos. <b>Negativo (azul claro):</b> lo frena. Ahí conviene estar en pesos a tasa.</p>
        <p><b>Para DESAB, 1 punto de devaluación</b> = USD ${fx.m(un.expo)} en pesos sin cubrir × 1 % ≈ <b>${usdTxt(un.usd, false)}</b>, o <b>${nf(un.roic * 100, 3)} pp de ROIC</b>. Todos los empujes juntos (${fx.pp(suma, 1)}) valen ${usdTxt(sumUsd)} y ${fx.pp(sumRoic, 2)} de ROIC${S && S.modo !== 'hoy' ? ', con la cobertura elegida' : ''}.</p>
        <p class="ul">El modelo ve ${fx.p(MM.modelo_3m, 1)}, pero es una de seis miradas y pesa ${fx.p(MM.peso, 0)}: con el dólar futuro, el REM y las paridades, el pronóstico combinado es <b>${fx.p(comb, 1)}</b>.</p></div></div>
      <div class="mp-emp-h"><span>Variable · tocá para abrir</span><span style="text-align:right">Empuje a 3 meses</span><span></span><span style="text-align:right">A DESAB, si se da</span><span>Juega</span></div>${filas}`;
  }

  // ---------------------------------------------------------------- flujograma A: la macro y la cobertura
  function flujoA(D, MF, F, F0, dev, S) {
    const Dv = D.devaluacion, AH = D.al_horizonte, R1 = D.reglas[0], R2 = D.reglas[1], RP = D.reparto, pr = D.reglas[2].propuesta;
    const V = [...D.variables].sort((a, b) => Math.abs(b.aporte || 0) - Math.abs(a.aporte || 0)), maxA = Math.max(...V.map(v => Math.abs(v.aporte || 0)), 0.01);
    const MM = D.modelo_macro || {}, suma = V.reduce((s, v) => s + (v.aporte || 0), 0), un = unPunto(D, F);
    const c1 = col('1', 'Qué empuja al dólar', 'Puntos de devaluación del peso a 3 meses contra un trimestre normal. No son puntos de ROIC',
      nodo('vars', V.map(v => `<div class="fl-r" data-tip="${tip(v.n, [['Hoy', vfmtV(v, v.valor)], ['Promedio ' + perEnt(MM), vfmtV(v, v.prom)], ['Empuje a 3 meses', `${nf(v.coef, 3)} × (hoy − promedio) = ${fx.pp(v.aporte, 1)}`], ['A DESAB, si se da', `${usdTxt(-v.aporte * 100 * un.usd)} · ${fx.pp(-v.aporte * 100 * un.roic, 2)} de ROIC`]], (v.aporte || 0) > 0 ? 'Empuja a más devaluación: juega a favor de los dólares y en contra de los pesos.' : 'Empuja a menos devaluación: juega a favor de los pesos.')}">
        <span>${esc(v.n)} <span class="n2">${vfmtV(v, v.valor)}</span></span><span class="val">${fx.pp(v.aporte, 1)}</span>${barraDiv(v.aporte || 0, maxA, (v.aporte || 0) > 0 ? AZUL : AZUL2)}</div>`).join('') +
        `<div class="x" style="margin-top:6px">Trimestre normal ${fx.p(MM.base, 1)} ${suma < 0 ? '−' : '+'} ${nf(Math.abs(suma) * 100, 1)} pp = <b>${fx.p(MM.modelo_3m, 1)}</b> que ve el modelo. Azul oscuro: empuja a más devaluación; claro: a menos. Cada punto le cuesta a DESAB ${usdTxt(un.usd, false)}.</div>`));
    const FU = [...D.fuentes].sort((a, b) => b.peso - a.peso), maxP = Math.max(...FU.map(f => f.peso));
    const c2 = col('2', 'Seis miradas del dólar', 'Cada una pesa según cuánto acertó en 113 meses de prueba',
      FU.map(f => nodo('f_' + f.id, `<div class="fl-r" style="grid-template-columns:1fr auto 52px"><span><b style="font-weight:600">${FNOM[f.id]}</b></span><span class="val">${fx.p(f.dev3, 1)}</span>${barra(f.peso, maxP, f.id === 'modelo' ? AZUL2 : AZUL)}</div>
        <div class="x">${FEXP[f.id]} · pesa ${fx.p(f.peso, 0)}</div>`, '', tip(FNOM[f.id], [['Devaluación a 3 meses', fx.p(f.dev3, 1)], ['Peso (inversa del error)', fx.p(f.peso, 1)], ['Aporta', fx.p(f.dev3, 1) + ' × ' + nf(f.peso, 3) + ' = ' + fx.p(f.dev3 * f.peso, 2)]], FEXP[f.id] + '.'))).join(''));
    // distribución de escenarios, con el escenario elegido
    const hg = AH.histograma, mx = Math.max(...hg.n), nb = hg.n.length, x0 = hg.bordes[0], x1 = hg.bordes[nb], X = v => (v - x0) / (x1 - x0) * 240;
    const hist = `<svg class="fl-hist" viewBox="0 0 240 58" preserveAspectRatio="none">${hg.n.map((n, i) => { const a = X(hg.bordes[i]), b = X(hg.bordes[i + 1]), h = n / mx * 50;
      return `<rect x="${a + 0.4}" y="${54 - h}" width="${Math.max(b - a - 0.8, 0.5)}" height="${h}" fill="${(hg.bordes[i] + hg.bordes[i + 1]) / 2 >= dev ? NEG : AZUL2}" opacity="${(hg.bordes[i] + hg.bordes[i + 1]) / 2 >= dev ? 0.75 : 1}"/>`; }).join('')}
      <line x1="${X(dev)}" x2="${X(dev)}" y1="0" y2="56" stroke="#121212" stroke-width="1.5"/><line x1="0" x2="240" y1="54.5" y2="54.5" stroke="#9A968E" stroke-width="0.6"/></svg>`;
    const pM = MF.pMayor(dev);
    const c3 = col('3', 'Qué puede pasar al ' + D.hasta.split('-').reverse().join('/'), `Cuánto puede subir el dólar en los próximos ${D.dias} días`,
      nodo('pron', `<div class="t">Pronóstico combinado</div><div class="v">${fx.p(Dv.media_3m_combinada, 1)}</div><div class="x">a 3 meses = Σ mirada × peso</div>`, 'clave',
        tip('Pronóstico combinado', FU.map(f => [FNOM[f.id], fx.p(f.dev3, 1) + ' × ' + nf(f.peso, 2)]).concat([['Total', fx.p(Dv.media_3m_combinada, 2)]]))) +
      nodo('salto', `<div class="t">Riesgo de un salto de más de ${fx.p(Dv.umbral_salto, 0)}</div><div class="v neg">${fx.p(Dv.prob_salto_3m, 0)}</div><div class="x">contra ${fx.p(Dv.prob_salto_historica_3m, 0)} en la historia: lo suben la brecha, el riesgo país y el calendario electoral</div>`, '',
        tip('Riesgo de salto', [['Hoy', fx.p(Dv.prob_salto_3m, 1)], ['Promedio histórico', fx.p(Dv.prob_salto_historica_3m, 1)]], 'Probabilidad logística de una devaluación de más de ' + fx.p(Dv.umbral_salto, 0) + ' en 3 meses.')) +
      nodo('dist', `<div class="t">20.000 escenarios</div>${hist}
        <div class="d">Lo más probable: <b>${fx.ps(AH.mediana, 1)}</b>. El promedio da <b>${fx.ps(AH.esperada, 1)}</b> porque lo tira para arriba el riesgo de salto.</div>
        <div class="d" style="margin-top:4px">Escenario elegido: <b>${fx.ps(dev, 0)}</b> (dólar ${fx.tc(D.mercado.spot * (1 + dev))}). <b>${fx.p(pM, 0)}</b> de chance de que suba eso o más.</div>`, '',
        tip('Escenarios a ' + D.dias + ' días', [['Mediana', fx.ps(AH.mediana, 1)], ['Promedio', fx.ps(AH.esperada, 1)], ['1 de cada 4 (p75)', fx.ps(AH.p75, 1)], ['1 de cada 20 (p95)', fx.ps(AH.p95, 1)], ['Elegido', fx.ps(dev, 0) + ' · P(≥) ' + fx.p(pM, 0)]],
          'Errores reales del pronóstico en la historia, con más peso a lo reciente y a los saltos cuando el riesgo está alto. En rojo oscuro, los escenarios iguales o peores que el elegido.')));
    const par = (n, v, max, c) => `<div class="fl-par"><span>${n}</span>${barra(v, max, c)}<span class="val">${fx.m(v)}</span></div>`;
    // cada control dice qué pregunta, por qué importa y qué da; las barras comparan lo que respalda con lo que hay que respaldar
    const regla = (id, tit, porque, lCubre, lDebe, cubre, debe, ok, txt, cls) => nodo(id, `<div class="t">${tit}</div><div class="x" style="margin:2px 0 5px">${porque}</div>${par(lCubre, cubre, Math.max(cubre, debe), AZUL)}${par(lDebe, debe, Math.max(cubre, debe), GRIS)}<div class="fl-ok ${cls || (ok ? 'si' : 'no')}">${ok ? '✓' : '✗'} ${txt}</div>`, '',
      tip(tit, [[lCubre, 'USD ' + fx.m(cubre)], [lDebe, 'USD ' + fx.m(debe)], ['Diferencia', fx.ms(cubre - debe)]], porque));
    const ok3 = F.cubierto >= 0.95 * MF.pos, pct3 = F.cubierto / MF.pos;
    const c4 = col('4', 'El balance: ¿qué pasa si el dólar sube?', 'Cada deuda en dólares tiene que tener algo que valga dólares para pagarla, y lo que está en pesos tiene que estar protegido',
      regla('r1', 'Lo que debemos en dólares, ¿lo respalda algo que valga dólares?',
        `Si el dólar sube, la deuda con proveedores y bancos sube. La respaldan lo que los clientes nos deben en dólares (USD ${fx.m(R1.activo.detalle ? R1.activo.detalle.cuentas_a_cobrar : 0)}) y la mercadería, que se vende a precio en dólares (USD ${fx.m(R1.activo.detalle ? R1.activo.detalle.mercaderia : 0)}). Lo que no alcance se paga con pesos que valen menos.`,
        'vale dólares', 'debemos', R1.activo.usd, Math.abs(R1.pasivo.usd), R1.cumple, R1.cumple ? `sí: sobran USD ${fx.m(R1.holgura)}` : `no: faltan USD ${fx.m(-R1.holgura)}`) +
      regla('r2', 'La deuda con bancos en dólares, ¿la respalda la mercadería?',
        'La mercadería se vende a precio en dólares: si el dólar sube, sube su valor junto con la deuda. Sin ese respaldo, un salto agranda la deuda sin agrandar nada con qué pagarla.',
        'mercadería', 'deuda', R2.activo.usd, Math.abs(R2.pasivo.usd), R2.cumple, R2.cumple ? `sí: sobran USD ${fx.m(R2.holgura)}` : `no: faltan USD ${fx.m(-R2.holgura)}`) +
      regla('r3', 'Los pesos que nos sobran, ¿están protegidos de la devaluación?',
        `Tenemos USD ${fx.m(MF.pos)} más en pesos que deudas en pesos: cada punto que sube el dólar se los come. Se protegen pasando la caja que sobra a dólares y fijando con dólar futuro el valor de cheques y créditos.`,
        'protegido', 'en pesos', F.cubierto, MF.pos, ok3, ok3 ? `sí: protegido el ${fx.p(pct3, 0)}${pct3 < 0.995 ? '; cubrir el resto costaría más de lo que protege' : ''}` : `no: quedan USD ${fx.m(F.sinCubrir)} sin proteger`, ok3 && S.modo !== 'hoy' ? 'esp' : null));
    const dif = (v, o) => Math.abs(v - o) > 1000 ? `<div class="x">óptimo: ${fx.m(o)}</div>` : '';
    const c5 = col('5', 'La decisión', 'Qué hacer con cada peso',
      nodo('d_res', `<div class="t">Quedan en pesos: la quincena más cargada de pagos</div><div class="v tin">${fx.m(RP.reservado_pesos_pico_15d_usd)}</div><div class="x">sueldos, cargas, impuestos y gastos, en un fondo de dinero (rescate en el día)${F.h > 0 ? '; su devaluación la cubre el futuro' : ''}</div>`, '',
        tip('Pesos para 15 días', [['Pico de 15 días de pagos en pesos', 'USD ' + fx.m(RP.reservado_pesos_pico_15d_usd)]], 'No se pasan a dólares porque se pagan en pesos.')) +
      nodo('d_usd', `<div class="t">Caja que sobra, a dólares invertidos</div><div class="v ${F.a > 0 ? 'esp' : 'tin'}">${fx.m(F.m)}</div><div class="x">de ${fx.m(MF.cajaP)} en pesos que no hacen falta · a 48 h</div>${dif(F.m, F0.m)}`, '',
        tip('Caja a dólares', [['Caja en pesos que sobra', 'USD ' + fx.m(MF.cajaP)], ['Pasa a dólares', fx.p(F.a, 0) + ' = USD ' + fx.m(F.m)], ['Rinde neto en 90 días', 'USD ' + nf(F.a * (D.optimizacion.optimo.esperado_usd || 0))]])) +
      nodo('d_fut', `<div class="t">Cheques y créditos en pesos, con dólar futuro</div><div class="v ${F.h > 0 ? 'esp' : 'tin'}">${fx.m(F.hf)}</div><div class="x">de ${fx.m(MF.Prest)} · A3 hasta el cobro · comisión ${fx.m(F.comision, 3)} · garantía ${fx.m(F.garantia)}</div>${dif(F.hf, F0.hf)}`, '',
        tip('Cobertura con dólar futuro', [['Pesos que no son caja', 'USD ' + fx.m(MF.Prest)], ['Cubierto', fx.p(F.h, 0) + ' = USD ' + fx.m(F.hf)], ['Futuro ÷ spot', nf(MF.fs, 4)], ['Comisión', 'USD ' + nf(F.comision)], ['Garantía', 'USD ' + nf(F.garantia)]],
          'Se fija hoy el dólar al que se van a convertir esos pesos cuando se cobren.')) +
      nodo('d_col', `<div class="t">Colchón líquido</div><div class="v tin">${fx.m(RP.colchon_liquido_por_error_de_proyeccion_usd)}</div><div class="x">por el error de la proyección de caja: tiene que poder rescatarse en el día</div>`, '',
        tip('Colchón líquido', [['Monto', 'USD ' + fx.m(RP.colchon_liquido_por_error_de_proyeccion_usd)]], 'Es una condición sobre dónde se pone la caja, no plata adicional.')));
    const cRes = v => v < -1000 ? 'neg' : v > 1000 ? 'esp' : 'tin';
    const SC = MF.fin(0, 0), rEsc = F.r(dev), rEsc0 = SC.r(dev);
    const RO = D.roic, nrHoy = RO.hoy.no_repetible;
    const c6 = col('6', `Qué deja, a ${D.dias} días`, 'Resultado en dólares de la posición en pesos y de la caja',
      nodo('res_esc', `<div class="t">Si el dólar sube ${fx.ps(dev, 0)}</div><div class="v ${cRes(rEsc)}">${fx.ms(rEsc)}</div><div class="x">sin hacer nada: ${fx.ms(rEsc0)}</div>`, '',
        tip('Escenario elegido', [['Devaluación', fx.ps(dev, 1)], ['Pesos sin cubrir', '−' + fx.m(F.sinCubrir) + ' × (1 − 1 ÷ (1 + d))'], ['Futuro', fx.m(F.hf) + ' × (1 − F/S) ÷ (1 + d)'], ['Resultado', 'USD ' + nf(rEsc)], ['Sin hacer nada', 'USD ' + nf(rEsc0)]])) +
      nodo('res_e', `<div class="t">En promedio</div><div class="v ${cRes(F.E)}">${fx.ms(F.E)}</div><div class="x">sin hacer nada: ${fx.ms(SC.E)}</div>`, '',
        tip('Resultado esperado', [['Promedio de 20.000 escenarios', 'USD ' + nf(F.E)], ['Sin hacer nada', 'USD ' + nf(SC.E)]])) +
      nodo('res_cola', `<div class="t">En el peor 5 %</div><div class="v ${cRes(F.cola)}">${fx.ms(F.cola)}</div><div class="x">promedio de los 1.000 escenarios más malos (suba del dólar de más de ${fx.p(MF.cuantil(0.95), 0)}) · sin hacer nada: ${fx.ms(SC.cola)}</div>`, '',
        tip('Peor 5 % de los escenarios', [['Promedio del peor 5 %', 'USD ' + nf(F.cola)], ['Sin hacer nada', 'USD ' + nf(SC.cola)]], 'Es lo que se pierde en una devaluación brusca.')) +
      nodo('res_roic', `<div class="t">ROIC no repetible</div><div class="v ${S.nr < 0 ? 'neg' : 'esp'}">${fx.p(S.nr, 2)}</div><div class="x">${S.modo === 'hoy' ? 'medido en los 12 meses a ' + D.hoy.slice(0, 7) : `esperado en 12 meses con esta posición (medido: ${fx.p(nrHoy, 2)})`}</div>`, 'clave',
        tip('ROIC no repetible', Object.entries(S.norep).map(([c, v]) => [CORTO[c] || c, fx.Ms(v) + ' → ' + fx.pp(v * (1 - RO.t) / S.K, 2)]).concat([['Total', fx.p(S.nr, 2)]]), 'Cada renta: M USD antes de impuesto × (1 − t) ÷ capital.')));
    const html = `<div class="fl a" id="mp-flA">${c1}${c2}${c3}${c4}${c5}${c6}</div>`;
    const ar = [['vars', 'f_modelo', { c: LINEA }]];
    FU.forEach(f => ar.push(['f_' + f.id, 'pron', { w: 0.8 + f.peso * 9, c: '#C9D6E3' }]));
    ar.push(['dist', 'r3', { da: '4 3', lab: 'acá pega la devaluación' }], ['r3', 'd_usd'], ['r3', 'd_fut'], ['d_usd', 'res_e'], ['d_fut', 'res_esc'], ['d_fut', 'res_cola'], ['d_res', 'res_e', { da: '2 3' }]);
    return { html, ar };
  }

  // ---------------------------------------------------------------- flujograma B: del negocio al EVA, con el WACC abierto
  function flujoB(D, MN, B, B0) {
    const T = B.T, T0 = B0.T, w = MN.w, t = MN.t, EXP = D.negocio.explica, W = D.negocio.wacc || {};
    const cambia = (a, b) => Math.abs(a - b) > 1e-6;
    const maxC = Math.max(...MN.causas.map(c => Math.abs(T.c[c])));
    const causa = (c, i) => nodo('c_' + i, `<div class="fl-r" style="grid-template-columns:1fr auto 64px"><span><b style="font-weight:600">${CORTO[c] || c}</b></span>
        <span class="val ${cambia(T.c[c], T0.c[c]) ? 'esp' : T.c[c] < 0 ? 'neg' : ''}">${fx.Ms(T.c[c])}</span>${barraDiv(T.c[c], maxC, T.c[c] < 0 ? NEG : cambia(T.c[c], T0.c[c]) ? VERDE : AZUL)}</div>
        <div class="x">${fx.p(T.c[c] / T.ventas, 1)} de la venta${cambia(T.c[c], T0.c[c]) ? ` · hoy ${fx.Ms(T0.c[c])}` : ''}</div>`, '',
      tip(CORTO[c] || c, MN.ORDEN.map(id => [B.U[id].n, fx.Ms(B.U[id].c[c] || 0)]).concat([['Total antes de impuesto', fx.Ms(T.c[c])], ['% de la venta', fx.p(T.c[c] / T.ventas, 2)]]), EXP[c]));
    const maxK = Math.max(...MN.partes.map(p => T.cap[p]));
    const parte = p => nodo('k_' + p, `<div class="fl-r" style="grid-template-columns:1fr auto 64px"><span><b style="font-weight:600">${MN.CAPN[p]}</b></span>
        <span class="val ${cambia(T.cap[p], T0.cap[p]) ? 'esp' : ''}">${fx.M(T.cap[p])}</span>${barra(T.cap[p], maxK, cambia(T.cap[p], T0.cap[p]) ? VERDE : AZUL)}</div><div class="x">${nf(T.dias[p])} días de venta${cambia(T.cap[p], T0.cap[p]) ? ` · hoy ${nf(T0.dias[p])}` : ''}</div>`, '',
      tip(MN.CAPN[p], MN.ORDEN.map(id => [B.U[id].n, fx.M(B.U[id].cap[p] || 0) + ' · ' + nf(B.U[id].dias[p]) + ' días']).concat([['Total', fx.M(T.cap[p]) + ' = ' + nf(T.dias[p], 1) + ' días × ' + nf(T.ventas / 365, 3) + ' M por día']]), 'Abrilo hasta el detalle en «De qué está hecho el capital», más abajo.'));
    const FW = ['Patrimonio neto', 'Bancos', 'Proveedores con interés', 'Proveedores sin costo'];
    const pe = W.pesos || {}, ap = W.aporte || {}, maxW = Math.max(...FW.map(k => pe[k] || 0), 0.01);
    const bpr = (W.ke || 0) - (W.rf || 0) - (W.embi || 0);
    const costo = { 'Patrimonio neto': W.ke, 'Bancos': (W.kd || 0) * (1 - t), 'Proveedores con interés': (W.i_prov || 0) * (1 - t), 'Proveedores sin costo': 0 };
    const expW = {
      'Patrimonio neto': `Ke ${fx.p(W.ke, 1)} = libre de riesgo ${fx.p(W.rf, 1)} + β × prima ${fx.p(bpr, 1)} + riesgo país ${fx.p(W.embi, 1)}`,
      'Bancos': `tasa ${fx.p(W.kd, 2)} × (1 − ${fx.p(t, 0)}) = ${fx.p(costo['Bancos'], 2)}`,
      'Proveedores con interés': `interés implícito ${fx.p(W.i_prov, 2)} × (1 − ${fx.p(t, 0)}) = ${fx.p(costo['Proveedores con interés'], 2)}`,
      'Proveedores sin costo': 'cuenta corriente sin interés: cuesta 0' };
    const fuente = (k, i) => nodo('w_' + i, `<div class="fl-r" style="grid-template-columns:1fr auto 64px"><span><b style="font-weight:600">${k}</b></span><span class="val">${fx.p(pe[k], 0)}</span>${barra(pe[k] || 0, maxW, AZUL2)}</div>
        <div class="x">${expW[k]} · aporta <b style="color:var(--tinta)">${fx.p(ap[k], 2)}</b></div>`, '',
      tip(k, [['Peso en la financiación', fx.p(pe[k], 1) + (W.fuentes_M ? ' = ' + fx.M(W.fuentes_M[k]) : '')], ['Costo después de impuesto', fx.p(costo[k], 2)], ['Aporte al WACC', fx.p(pe[k], 1) + ' × ' + fx.p(costo[k], 2) + ' = ' + fx.p(ap[k], 2)]],
        k === 'Patrimonio neto' ? 'β apalancada = β de la industria × (1 + (1 − t) × deuda/patrimonio); el riesgo país es el EMBI promedio de seis meses.' : ''));
    const sp = T.roic - w, sp0 = T0.roic - w;
    const cmp = (n, v, c) => `<div class="fl-par" style="grid-template-columns:70px 1fr 54px"><span>${n}</span>${barra(Math.max(v, 0), Math.max(T.roic, w, 0.01), c)}<span class="val">${fx.p(v, 2)}</span></div>`;
    const faltaN = (w * T.K - T.nopat) / (1 - t), faltaD = T.nopat > 0 ? (T.K - T.nopat / w) / (T.ventas / 365) : null;
    const H = (k, tit, sub, c) => `<div class="fl-h" style="grid-column:${c};grid-row:1"><span class="k">${k}</span>${tit}<small>${sub}</small></div>`;
    const html = `<div class="fl b2" id="mp-flB">
      ${H('1', 'Las piezas', 'Lo que deja el negocio, lo que hay que financiar y quién lo financia', 1)}
      ${H('2', 'Lo que deja, usa y cuesta', 'Después de impuesto', 2)}
      ${H('3', 'ROIC repetible', 'Lo que rinde cada dólar de capital', 3)}
      ${H('4', 'ROIC contra WACC', 'ROIC contra WACC: el spread del negocio', 4)}
      <div class="fl-cel" style="grid-column:1;grid-row:2"><div class="fl-sub">NOPAT repetible · M USD antes de impuesto, 12 meses</div>${MN.causas.map(causa).join('')}</div>
      <div class="fl-cel mid" style="grid-column:2;grid-row:2">${nodo('nopat', `<div class="t">NOPAT repetible</div><div class="v ${T.nopat < 0 ? 'neg' : cambia(T.nopat, T0.nopat) ? 'esp' : ''}">${fx.M(T.nopat)}</div>
        <div class="x">${fx.Ms(T.antes)} antes de impuesto × (1 − ${fx.p(t, 0)})</div><div class="x"><b style="color:var(--tinta)">Margen ${fx.p(T.margen, 2)}</b>: deja ${nf(T.margen * 100, 2)} de cada 100 de venta${cambia(T.nopat, T0.nopat) ? ` · hoy ${fx.M(T0.nopat)}` : ''}</div>`, 'clave',
        tip('NOPAT repetible', MN.causas.map(c => [CORTO[c] || c, fx.Ms(T.c[c])]).concat([['Antes de impuesto', fx.Ms(T.antes)], ['× (1 − t)', fx.M(T.nopat)], ['Margen = antes de impuesto ÷ venta', fx.M(T.antes) + ' ÷ ' + fx.M(T.ventas, 1) + ' = ' + fx.p(T.margen, 2)]])))}</div>
      <div class="fl-cel" style="grid-column:1;grid-row:3"><div class="fl-sub">Capital empleado · promedio de 12 meses</div>${MN.partes.map(parte).join('')}</div>
      <div class="fl-cel mid" style="grid-column:2;grid-row:3">${nodo('cap', `<div class="t">Capital empleado</div><div class="v">${fx.M(T.K)}</div>
        <div class="x">${nf(T.diasTot)} días de venta</div><div class="x"><b style="color:var(--tinta)">Rotación ${nf(T.rot, 2)} veces</b>: cada dólar de capital vende ${nf(T.rot, 2)} dólares por año (= 365 ÷ ${nf(T.diasTot)} días)${cambia(T.K, T0.K) ? ` · hoy ${fx.M(T0.K)}` : ''}</div>`, 'clave',
        tip('Capital empleado', MN.partes.map(p => [MN.CAPN[p], fx.M(T.cap[p])]).concat([['Total', fx.M(T.K)], ['Rotación = venta ÷ capital', fx.M(T.ventas, 1) + ' ÷ ' + fx.M(T.K, 1) + ' = ' + nf(T.rot, 2)], ['= 365 ÷ días', '365 ÷ ' + nf(T.diasTot, 1) + ' = ' + nf(365 / T.diasTot, 2)]])))}</div>
      <div class="fl-cel" style="grid-column:1;grid-row:4"><div class="fl-sub">Quién financia el capital · peso y costo</div>${FW.map(fuente).join('')}</div>
      <div class="fl-cel mid" style="grid-column:2;grid-row:4">${nodo('wacc', `<div class="t">Costo del capital (WACC)</div><div class="v tin">${fx.p(w, 2)}</div>
        <div class="x">= Σ peso × costo de cada fuente${W.revisado ? ' · revisado ' + W.revisado : ''}</div><div class="x">${fx.p((pe['Proveedores con interés'] || 0) + (pe['Proveedores sin costo'] || 0), 0)} lo ponen los proveedores, mucho a tasa cero: por eso es bajo</div>`, 'clave',
        tip('WACC', FW.map(k => [k, fx.p(pe[k], 1) + ' × ' + fx.p(costo[k], 2) + ' = ' + fx.p(ap[k], 2)]).concat([['Total', fx.p(w, 2)]]), 'Costo efectivo de todas las fuentes. Para valuar la empresa se usa otra tasa (el costo de oportunidad, Ku).'))}</div>
      <div class="fl-cel mid" style="grid-column:3;grid-row:2/4">${nodo('roic', `<div class="t">NOPAT ÷ capital</div><div class="v ${T.roic < w ? 'neg' : cambia(T.roic, T0.roic) ? 'esp' : ''}" style="font-size:36px">${fx.p(T.roic, 2)}</div>
        <div class="fl-eq"><span><b>${fx.p(T.margen, 2)}</b>margen</span>×<span><b>${nf(T.rot, 2)}</b>rotación</span>×<span><b>${nf(1 - t, 2)}</b>1 − impuesto</span></div>${cambia(T.roic, T0.roic) ? `<div class="x">hoy ${fx.p(T0.roic, 2)}</div>` : ''}`, 'clave',
        tip('ROIC repetible', [['NOPAT ÷ capital', fx.M(T.nopat) + ' ÷ ' + fx.M(T.K) + ' = ' + fx.p(T.roic, 2)], ['Margen × rotación × (1 − t)', fx.p(T.margen, 2) + ' × ' + nf(T.rot, 2) + ' × ' + nf(1 - t, 2) + ' = ' + fx.p(T.margen * T.rot * (1 - t), 2)], ['Hoy', fx.p(T0.roic, 2)]]))}</div>
      <div class="fl-cel mid" style="grid-column:4;grid-row:2/5">
        ${nodo('spread', `<div class="t">ROIC − WACC</div><div class="v ${sp < 0 ? 'neg' : 'esp'}" style="font-size:36px">${fx.pp(sp, 2)}</div>${cmp('ROIC rep.', T.roic, sp < 0 ? NEG : VERDE)}${cmp('WACC', w, GRIS)}${cambia(sp, sp0) ? `<div class="x">hoy ${fx.pp(sp0, 2)}</div>` : ''}`, 'clave',
          tip('Diferencial', [['ROIC repetible', fx.p(T.roic, 2)], ['WACC', fx.p(w, 2)], ['Diferencia', fx.pp(sp, 2)]]))}
        ${nodo('eva', `<div class="t">EVA repetible = diferencia × capital</div><div class="v ${T.eva < 0 ? 'neg' : 'esp'}" style="font-size:32px">${fx.Ms(T.eva)}</div><div class="x">${fx.pp(sp, 2)} × ${fx.M(T.K, 1)} · por año${cambia(T.eva, T0.eva) ? ` · hoy ${fx.Ms(T0.eva)}` : ''}</div>`, '',
          tip('EVA repetible', [['(ROIC − WACC) × capital', fx.pp(sp, 2) + ' × ' + fx.M(T.K) + ' = ' + fx.Ms(T.eva)]]))}
        ${nodo('falta', T.eva >= 0 ? `<div class="t">Crea valor</div><div class="d">Sobran ${fx.M(-faltaN)} antes de impuesto sobre el costo del capital. A cuidar: margen, bonificaciones y días de cobro.</div>`
          : `<div class="t">Para cubrir el capital falta</div><div class="v neg">${fx.M(faltaN)}</div><div class="x">de NOPAT antes de impuesto por año${faltaD != null && faltaD < T.dias.deudores ? `, o financiar ${nf(faltaD)} días menos de venta (hoy ${nf(T.diasTot)})` : ''}</div>`, '',
          tip('Qué falta', [['NOPAT que pide el capital', fx.p(w, 2) + ' × ' + fx.M(T.K) + ' = ' + fx.M(w * T.K)], ['NOPAT que hay', fx.M(T.nopat)], ['Falta antes de impuesto', fx.M(faltaN)], faltaD != null ? ['O días menos de capital', nf(faltaD, 1)] : null]))}</div>
    </div>`;
    const ar = MN.causas.map((c, i) => ['c_' + i, 'nopat', { w: 0.8 + Math.abs(T.c[c]) / maxC * 2.5, c: T.c[c] < 0 ? '#D9B8BE' : '#C9D6E3' }])
      .concat(MN.partes.map(p => ['k_' + p, 'cap', { w: 0.8 + T.cap[p] / maxK * 2.5, c: '#C9D6E3' }]))
      .concat(FW.map((k, i) => ['w_' + i, 'wacc', { w: 0.8 + (pe[k] || 0) / maxW * 2.5, c: '#D5D2CB' }]))
      .concat([['nopat', 'roic'], ['cap', 'roic'], ['roic', 'spread'], ['wacc', 'spread', { da: '4 3' }]]);
    return { html, ar };
  }

  // ---------------------------------------------------------------- margen × rotación por unidad (con apertura de insumos)
  function subUnidades(D, MN, B, B0, por) {
    const L = por === 'plaza' ? D.negocio.plazas : Object.values(D.negocio.rubros || {});
    const u0 = B0.U.ins, u = B.U.ins; if (!u0 || !L || !L.length) return [];
    const sRep = L.reduce((s, x) => s + x.rep, 0), sK = L.reduce((s, x) => s + Object.values(x.capital).reduce((a, b) => a + b, 0), 0), vU = u0.ventas;
    return L.map(x => {
      const k0 = Object.values(x.capital).reduce((a, b) => a + b, 0) * u0.K / sK, a0 = x.rep * u0.antes / sRep;
      const antes = a0 + B.dBon * x.ventas / vU, K = k0 - (u0.K - u.K) * x.ventas / vU;
      const r = antes * (1 - MN.t) / K, r0 = a0 * (1 - MN.t) / k0;
      return { n: x.n, ventas: x.ventas, antes, K, roic: r, eva: antes * (1 - MN.t) - MN.w * K, h: { antes: a0, K: k0, roic: r0, eva: a0 * (1 - MN.t) - MN.w * k0 } };
    }).sort((a, b) => b.ventas - a.ventas);
  }
  function ecuacion(D, MN, B, B0, abre) {
    const w = MN.w, t = MN.t;
    const fil = (n, x, h, cls = '', extra = '') => {
      const m = x.antes / x.ventas, r = x.ventas / x.K, m0 = h.antes / x.ventas, r0 = x.ventas / h.K, sp = x.roic - w, sp0 = h.roic - w;
      const c = (v, v0, f, neg) => `<td class="${Math.abs(v - v0) > 1e-6 ? 'esp' : neg ? 'neg' : ''}"><b>${f(v)}</b>${Math.abs(v - v0) > 1e-6 ? `<span class="h">hoy ${f(v0)}</span>` : ''}</td>`;
      return `<tr class="${cls}"><td class="u">${n}${extra}</td><td class="vt">${fx.M(x.ventas, 1)}</td>${c(m, m0, v => fx.p(v, 2), m < 0)}<td class="op">×</td>${c(r, r0, v => nf(v, 2), false)}<td class="op">× ${nf(1 - t, 2)} =</td>${c(x.roic, h.roic, v => fx.p(v, 1), x.roic < w)}
        <td class="op">−</td><td>${fx.p(w, 2)}</td><td class="op">=</td>${c(sp, sp0, v => fx.pp(v, 1), sp < 0)}<td class="op">×</td>${c(x.K, h.K, v => fx.M(v, 1), false)}<td class="op">=</td>${c(x.eva, h.eva, v => fx.Ms(v, 2), x.eva < 0)}</tr>`;
    };
    const U = MN.ORDEN.map(id => fil(B.U[id].n + (id === 'ins' ? '' : ''), B.U[id], B0.U[id], id === 'ins' ? 'ins' : '',
      id === 'ins' ? ` <button class="mp-abre" data-por="${abre === 'rubro' ? '' : 'rubro'}">${abre === 'rubro' ? '▾' : '▸'} por rubro</button><button class="mp-abre" data-por="${abre === 'plaza' ? '' : 'plaza'}">${abre === 'plaza' ? '▾' : '▸'} por plaza</button>` : ''));
    const sub = abre ? subUnidades(D, MN, B, B0, abre).map(x => fil('&nbsp;&nbsp;&nbsp;' + esc(x.n), x, x.h, 'sub')).join('') : '';
    U.splice(1, 0, sub);
    return `<table class="mp-eq"><thead><tr><th></th><th>Venta</th><th>Margen<small>NOPAT antes de imp. ÷ venta</small></th><th></th><th>Rotación<small>venta ÷ capital (veces/año)</small></th><th></th><th>ROIC repetible</th><th></th><th>WACC</th><th></th><th>Diferencia</th><th></th><th>Capital</th><th></th><th>EVA repetible</th></tr></thead>
      <tbody>${U.join('')}${fil('Total DESAB', B.T, B0.T, 'tot')}</tbody></table>`;
  }

  // ---------------------------------------------------------------- mapa margen × rotación con la curva del WACC
  function mapaMR(D, MN, B, B0) {
    const w = MN.w, t = MN.t, Wd = 1000, Hd = 360, L = 70, Rm = 20, Tp = 16, Bt = 40;
    const P = MN.ORDEN.map(id => ({ id, n: B.U[id].n, x: B.U[id].ventas / B.U[id].K, y: B.U[id].antes / B.U[id].ventas, x0: B0.U[id].ventas / B0.U[id].K, y0: B0.U[id].antes / B0.U[id].ventas, K: B.U[id].K, roic: B.U[id].roic, roic0: B0.U[id].roic }));
    P.push({ id: 'tot', n: 'Total DESAB', x: B.T.rot, y: B.T.margen, x0: B0.T.rot, y0: B0.T.margen, K: B.T.K, roic: B.T.roic, roic0: B0.T.roic, tot: true });
    const lx0 = Math.log(0.8), lx1 = Math.log(80);
    const ys = P.flatMap(p => [p.y, p.y0]), y0 = Math.min(-0.02, Math.floor(Math.min(...ys) * 50) / 50), y1 = Math.max(0.08, Math.ceil(Math.max(...ys) * 50) / 50);
    const X = r => L + (Math.log(Math.max(r, 0.8)) - lx0) / (lx1 - lx0) * (Wd - L - Rm), Y = m => Tp + (y1 - m) / (y1 - y0) * (Hd - Tp - Bt);
    let g = '';
    for (let m = Math.ceil(y0 * 50) / 50; m <= y1 + 1e-9; m += 0.02) g += `<line x1="${L}" x2="${Wd - Rm}" y1="${Y(m)}" y2="${Y(m)}" stroke="${Math.abs(m) < 1e-9 ? '#6B6B6B' : '#ECE8DF'}" stroke-width="${Math.abs(m) < 1e-9 ? 1 : 0.8}"/><text x="${L - 8}" y="${Y(m) + 4}" text-anchor="end">${fx.p(m, 0)}</text>`;
    [1, 2, 5, 10, 20, 50].forEach(r => g += `<line x1="${X(r)}" x2="${X(r)}" y1="${Tp}" y2="${Hd - Bt}" stroke="#F3F1EC"/><text x="${X(r)}" y="${Hd - Bt + 16}" text-anchor="middle">${r}</text>`);
    g += `<text x="${(L + Wd - Rm) / 2}" y="${Hd - 6}" text-anchor="middle" class="ax">Rotación: veces por año que el capital vuelve en ventas (escala logarítmica)</text><text x="14" y="${(Tp + Hd - Bt) / 2}" transform="rotate(-90 14 ${(Tp + Hd - Bt) / 2})" text-anchor="middle" class="ax">Margen repetible antes de impuesto</text>`;
    // curva ROIC = WACC: margen = WACC ÷ ((1 − t) × rotación)
    let d = ''; for (let i = 0; i <= 80; i++) { const r = Math.exp(lx0 + (lx1 - lx0) * i / 80), m = w / ((1 - t) * r); if (m <= y1) d += (d ? 'L' : 'M') + X(r).toFixed(1) + ',' + Y(m).toFixed(1); }
    g += `<path d="${d}" fill="none" stroke="${VERDE}" stroke-width="1.6" stroke-dasharray="6 4"/><text x="${X(1.15)}" y="${Y(w / ((1 - t) * 1.15)) - 8}" class="cv">ROIC = WACC (${fx.p(w, 2)})</text>
      <text x="${X(30)}" y="${Y(w / ((1 - t) * 30)) - 30}" class="cv2">arriba de la curva crea valor</text><text x="${X(30)}" y="${Y(w / ((1 - t) * 30)) + 22}" class="cv3">abajo, EVA negativo</text>`;
    const R = k => 5 + Math.sqrt(k) * 2.4;
    P.forEach(p => {
      const mov = Math.abs(p.x - p.x0) > 1e-6 || Math.abs(p.y - p.y0) > 1e-6;
      const tp = tip(p.n, [['Margen', fx.p(p.y, 2) + (mov ? ' (hoy ' + fx.p(p.y0, 2) + ')' : '')], ['Rotación', nf(p.x, 2) + (mov ? ' (hoy ' + nf(p.x0, 2) + ')' : '')], ['ROIC = margen × rotación × (1 − t)', fx.p(p.y, 2) + ' × ' + nf(p.x, 2) + ' × ' + nf(1 - t, 2) + ' = ' + fx.p(p.roic, 2)], ['Capital (tamaño del círculo)', fx.M(p.K)]]);
      if (mov) g += `<circle cx="${X(p.x0)}" cy="${Y(p.y0)}" r="${R(p.K)}" fill="none" stroke="#9A968E" stroke-dasharray="3 2"/><line x1="${X(p.x0)}" y1="${Y(p.y0)}" x2="${X(p.x)}" y2="${Y(p.y)}" stroke="${VERDE}" stroke-width="1.4" marker-end="url(#mp-mr-fl)"/>`;
      const c = p.tot ? '#121212' : p.roic >= w ? VERDE : p.roic >= 0 ? AZUL : NEG;
      g += `<g data-tip="${tp}" style="cursor:default"><circle cx="${X(p.x)}" cy="${Y(p.y)}" r="${R(p.K)}" fill="${c}" fill-opacity="${p.tot ? 0.08 : 0.16}" stroke="${c}" stroke-width="${p.tot ? 1.6 : 1.2}"/>
        <text x="${X(p.x) + R(p.K) + 6}" y="${Y(p.y) + 4}" class="lb">${esc(p.n)} · ${fx.p(p.roic, 1)}</text></g>`;
    });
    return `<svg class="mp-mr" viewBox="0 0 ${Wd} ${Hd}"><defs><marker id="mp-mr-fl" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,1 L9,5 L0,9" fill="none" stroke="${VERDE}" stroke-width="1.5"/></marker></defs>${g}</svg>`;
  }

  // ---------------------------------------------------------------- capital empleado: drill-down hasta el detalle
  function arbolCapital(D, MN, B) {
    const T = B.T, N = D.negocio;
    const escala = (L, total, f) => { const s = L.reduce((a, x) => a + f(x), 0) || 1; return L.map(x => ({ ...x, v: f(x) * total / s })); };
    const hijosUnidad = (p, id) => {
      const u = B.U[id], v = u.cap[p] || 0; if (id !== 'ins' || v < 1e-6) return null;
      const vistas = {};
      const RB = Object.values(N.rubros || {}); if (RB.length) vistas['Por rubro'] = escala(RB, v, x => x.capital[p] || 0).map(x => ({ n: x.n, v: x.v, ventas: x.ventas }));
      if ((N.plazas || []).length) vistas['Por plaza'] = escala(N.plazas, v, x => x.capital[p] || 0).map(x => ({ n: x.n, v: x.v, ventas: x.ventas })).sort((a, b) => b.v - a.v);
      return vistas;
    };
    const partes = MN.partes.map(p => {
      const vistas = { 'Por unidad de negocio': MN.ORDEN.map(id => ({ n: B.U[id].n, v: B.U[id].cap[p] || 0, ventas: B.U[id].ventas, vistas: hijosUnidad(p, id) })) };
      if (p === 'bienes_uso' && N.bienes_uso && (N.bienes_uso.detalle || []).length) {
        const det = N.bienes_uso.detalle, tot = N.bienes_uso.total_usd || det.reduce((a, x) => a + x.usd, 0);
        vistas['Por bien (registro)'] = escala(det, T.cap[p], x => x.usd).map(x => ({ n: `${x.tipo} · ${x.sucursal}`, v: x.v, nota: `registro: USD ${nf(x.usd)}` })).sort((a, b) => b.v - a.v);
        vistas['Por bien (registro)'].nota = `El registro suma USD ${fx.m(tot)} a valor de libros; el capital usa el promedio de 12 meses (${fx.M(T.cap[p])}) y se reparte en la misma proporción.`;
      }
      return { n: MN.CAPN[p], v: T.cap[p], ventas: T.ventas, vistas };
    });
    return { n: 'Capital empleado', v: T.K, ventas: T.ventas, vistas: { 'Por parte': partes } };
  }
  function drill(arbol, ruta) {
    // ruta: [[vista, índice], ...]
    let nodo = arbol; const niveles = [{ nodo, vista: null, i: null }];
    for (const [vista, i] of ruta) {
      const h = nodo.vistas && nodo.vistas[vista]; if (!h) break;
      niveles[niveles.length - 1].vista = vista; if (i == null || !h[i]) break;
      niveles[niveles.length - 1].i = i; nodo = h[i]; niveles.push({ nodo, vista: null, i: null });
    }
    const tonos = ['#1F4E79', '#3D6A96', '#5E87B1', '#86A8CA', '#AFC6DE', '#5B7FA6', '#2E5C88', '#7194BB', '#9AB6D4', '#C3D5E8', '#4A759F'];
    const barraN = (n, k, vista, sel) => {
      const L = n.vistas[vista], tot = L.reduce((a, x) => a + Math.max(x.v, 0), 0) || 1;
      return `<div class="dr-bar">${L.map((x, j) => { const pc = Math.max(x.v, 0) / tot * 100;
        return `<div class="dr-seg ${sel === j ? 'sel' : ''} ${x.vistas ? 'abre' : ''}" data-k="${k}" data-v="${esc(vista)}" data-j="${j}" style="width:${pc}%;background:${tonos[j % tonos.length]}" data-tip="${tip(x.n, [['M USD', fx.M(x.v)], ['% del nivel', fx.p(x.v / tot, 1)], x.ventas ? ['Días de su venta', nf(x.v / x.ventas * 365)] : null], x.vistas ? 'Clic para abrir.' : x.nota || '')}">${pc > 7 ? `<span>${esc(x.n.length > 22 ? x.n.slice(0, 21) + '…' : x.n)}</span><b>${fx.M(x.v, 1)}</b>` : ''}</div>`; }).join('')}</div>`;
    };
    let html = '';
    niveles.forEach((lv, k) => {
      const n = lv.nodo; if (!n.vistas) return;
      const vistas = Object.keys(n.vistas), vista = lv.vista || vistas[0];
      html += `<div class="dr-niv"><div class="dr-tit"><b>${esc(n.n)}</b> <span>${fx.M(n.v)}${n.ventas ? ' · ' + nf(n.v / n.ventas * 365) + ' días de venta' : ''}</span>
        ${vistas.length > 1 ? `<span class="mp-seg dr-vis">${vistas.map(v => `<button data-k="${k}" data-v="${esc(v)}" class="${v === vista ? 'on' : ''}">${esc(v)}</button>`).join('')}</span>` : `<span class="dr-v1">${esc(vista)}</span>`}</div>
        ${barraN(n, k, vista, lv.vista === vista ? lv.i : null)}${n.vistas[vista].nota ? `<div class="x">${esc(n.vistas[vista].nota)}</div>` : ''}</div>`;
    });
    // tabla del último nivel abierto
    const ult = niveles[niveles.length - 1].nodo.vistas ? niveles[niveles.length - 1] : niveles[niveles.length - 2];
    const vU = ult.vista || Object.keys(ult.nodo.vistas)[0], LU = ult.nodo.vistas[vU], tU = LU.reduce((a, x) => a + x.v, 0) || 1;
    html += `<table class="mp-t dr-t"><thead><tr><th>${esc(ult.nodo.n)} · ${esc(vU.toLowerCase())}</th><th>M USD</th><th>% del nivel</th><th>Días de su venta</th></tr></thead><tbody>${LU.map((x, j) => `<tr><td>${x.vistas ? `<a href="#" class="dr-ir" data-k="${niveles.indexOf(ult)}" data-v="${esc(vU)}" data-j="${j}">${esc(x.n)} ›</a>` : esc(x.n)}</td><td>${fx.M(x.v)}</td><td>${fx.p(x.v / tU, 1)}</td><td>${x.ventas ? nf(x.v / x.ventas * 365) : '·'}</td></tr>`).join('')}
      <tr class="tot"><td>Total</td><td>${fx.M(tU)}</td><td>100 %</td><td>${ult.nodo.ventas ? nf(tU / ult.nodo.ventas * 365) : '·'}</td></tr></tbody></table>`;
    const miga = niveles.length < 2 ? '' : niveles.map((lv, k) => k < niveles.length - 1 ? `<a href="#" class="dr-miga" data-k="${k}">${esc(lv.nodo.n)}</a>` : `<b>${esc(lv.nodo.n)}</b>`).join(' › ');
    return `<div class="dr-miga-l">${miga}</div>${html}`;
  }

  // ---------------------------------------------------------------- matriz por unidad de negocio
  function matriz(D, MN, B, B0) {
    const U = MN.ORDEN.map(id => B.U[id]), T = B.T, w = MN.w, t = MN.t;
    const celda = (v, v0, fmt, neg = true) => `<td class="${Math.abs(v - v0) > 1e-6 ? 'esp' : neg && v < -1e-9 ? 'neg' : ''}">${Math.abs(v) < 5e-4 ? '·' : fmt(v)}</td>`;
    const rb = r => { const lo = -0.4, hi = 0.15, X = v => (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) * 100;
      return `<span class="rb"><i style="left:${Math.min(X(0), X(r))}%;width:${Math.abs(X(r) - X(0))}%;background:${r < w ? NEG : VERDE}"></i><b style="left:${X(w)}%"></b></span>`; };
    const hacer = u => {
      const falta = (w * u.K - u.nopat) / (1 - t);
      if (u.roic >= w) return `Crea valor: sobran ${fx.M(-falta)}. Cuidar margen y días de cobro.`;
      if (u.nopat <= 0) return `El margen (${fx.M(u.antes - (u.c['Estructura (TC real de EJ26)'] || 0))}) queda debajo de la estructura que lleva (${fx.M(-(u.c['Estructura (TC real de EJ26)'] || 0))}). Necesita ${fx.M(falta)} más de margen por año, o achicar su estructura.`;
      const dias = (u.K - u.nopat / w) / (u.ventas / 365);
      return `Le faltan ${fx.M(falta)} antes de impuesto${dias < u.dias.deudores ? `, o cobrar ${nf(dias)} días antes (hoy ${nf(u.dias.deudores)} días de crédito)` : ''}.${u.id === 'ins' && B.bon < MN.meta - 1e-9 ? ` Las bonificaciones en ${fx.p(MN.meta, 1)} de la venta suman ${fx.M((MN.meta - B.bon) * D.negocio.ventas_insumos)}.` : ''}`;
    };
    const fila = (n, f, cl = '') => `<tr class="${cl}"><td>${n}</td>${U.map(u => f(u, B0.U[u.id])).join('')}${f(T, B0.T, true)}</tr>`;
    return `<table class="mp-t mp-uni"><thead><tr><th>M USD, 12 meses a ${D.hoy.slice(0, 7)}</th>${U.map(u => `<th>${u.n}</th>`).join('')}<th>Total</th></tr></thead><tbody>
      ${fila('Ventas', u => `<td>${fx.M(u.ventas, 1)}</td>`)}
      <tr class="grupo"><td colspan="${U.length + 2}">Lo que deja (antes de impuesto)</td></tr>
      ${MN.causas.map(c => fila(CORTO[c] || c, (u, u0, tot) => celda(u.c[c] || 0, (u0.c || {})[c] || 0, fx.Ms))).join('')}
      ${fila('NOPAT repetible (después de impuesto)', (u, u0) => celda(u.nopat, u0.nopat, fx.Ms), 'tot')}
      <tr class="grupo"><td colspan="${U.length + 2}">Lo que usa (capital empleado)</td></tr>
      ${MN.partes.map(p => fila(MN.CAPN[p], (u, u0) => `<td class="${Math.abs((u.cap[p] || 0) - (u0.cap[p] || 0)) > 1e-6 ? 'esp' : ''}">${(u.cap[p] || 0) < 5e-4 ? '·' : fx.M(u.cap[p])}<span class="sub">${nf(u.dias[p])} días</span></td>`)).join('')}
      ${fila('Capital empleado', (u, u0) => celda(u.K, u0.K, v => fx.M(v), false), 'tot')}
      <tr class="grupo"><td colspan="${U.length + 2}">Resultado</td></tr>
      ${fila('ROIC repetible <span style="color:var(--gris);font-weight:400">(raya: WACC ' + fx.p(w, 2) + ')</span>', (u, u0) => `<td class="${Math.abs(u.roic - u0.roic) > 1e-6 ? 'esp' : u.roic < w ? 'neg' : ''}">${fx.p(u.roic, 1)}${rb(u.roic)}</td>`)}
      ${fila('EVA repetible', (u, u0) => celda(u.eva, u0.eva, fx.Ms), 'tot')}
      <tr><td><b>Qué hacer</b></td>${U.map(u => `<td class="txt">${hacer(u)}</td>`).join('')}<td class="txt">${hacer(Object.assign({ id: 'tot' }, T))}</td></tr>
    </tbody></table>`;
  }

  // ======================================================================= la caja: hoy y con la propuesta (meses → semanas → días)
  const MESN = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  const DIAN = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'];
  const fecha = d => { const [y, m, dd] = d.split('-'); return `${+dd}/${+m}`; };
  // palancas que valen para «la propuesta»: las del usuario si movió algo; si está en «hoy», las de la propuesta
  const CAL_PROP = 30;   // corrimiento máximo de pagos a proveedores de la propuesta (días)
  function palancasProp(S, OPT, MN) { return S.modo === 'hoy' ? { a: OPT.a, h: OPT.h, bon: MN.meta, dd: 0, cal: CAL_PROP, nombre: 'Con la propuesta' } : { a: S.a, h: S.h, bon: S.bon, dd: S.dd, cal: S.cal, nombre: S.modo === 'prop' ? 'Con la propuesta' : 'Con tu escenario' }; }

  function motorCaja(D, MF, MN) {
    const C = D.caja, n = C.dias.length, ix = d => C.dias.indexOf(d);
    const iHoy = Math.max(0, C.dias.findIndex(d => d >= D.hoy)), iFin = (() => { const k = C.dias.findIndex(d => d >= D.hasta); return k < 0 ? n - 1 : k; })();
    const lineal = (tot, i0, i1) => { const v = new Array(n).fill(0); const m = Math.max(1, i1 - i0 + 1); for (let i = i0; i <= i1 && i < n; i++) v[i] = tot / m; return v; };
    const punto = (tot, i) => { const v = new Array(n).fill(0); if (i >= 0 && i < n) v[i] = tot; return v; };
    const suma = (...L) => L.reduce((a, b) => a.map((x, i) => x + b[i]), new Array(n).fill(0));
    const dv = d => 1 - 1 / (1 + d);
    const insV = D.negocio.ventas_insumos, insU = (D.negocio.unidades.ins || {}).ventas || 0;
    const opt = (D.optimizacion.optimo || {}).esperado_usd || 0, costo = (D.optimizacion.optimo || {}).costo_usd || 0;
    const pr = D.reglas[2].propuesta;
    // filas que dependen del escenario y de las palancas
    function extra(P, dev) {
      const F = MF.fin(P.a, P.h), R = [];
      R.push({ id: 'esc', n: `Devaluación del escenario (${fx.ps(dev, 0)}) sobre los pesos`, grupo: 'escenario', v: lineal(-(F.sinCubrir + (P.h > 0 ? 0 : 0)) * dv(dev), iHoy, iFin),
        nota: `USD ${fx.m(F.sinCubrir)} en pesos sin cubrir × (1 − 1 ÷ (1 + ${fx.p(dev, 0)})), a medida que sube el dólar hasta el ${fecha(D.hasta)}` });
      if (P.a > 0) R.push({ id: 'p_usd', n: 'Caja a dólares invertidos: rendimiento menos costo', grupo: 'prop', v: suma(punto(-costo * P.a, iHoy), lineal((opt + costo) * P.a, iHoy, iFin)),
        nota: `sale el costo de moverse (USD ${nf(costo * P.a)}) y entra el rendimiento de los T-bills (USD ${nf((opt + costo) * P.a)} en ${D.dias} días)` });
      if (P.h > 0) {
        R.push({ id: 'p_fut', n: 'Dólar futuro A3: lo que paga o cobra el mercado', grupo: 'prop', v: suma(lineal(F.hf * (1 - MF.fs / (1 + dev)), iHoy, iFin), punto(-F.comision, iHoy)),
          nota: `USD ${fx.m(F.hf)} × (1 − futuro ÷ dólar del escenario) = ${fx.cj(F.hf * (1 - MF.fs / (1 + dev)))}, liquidado día a día; comisión USD ${nf(F.comision)}` });
        R.push({ id: 'p_gar', n: 'Garantía en A3 (sale hoy, vuelve al vencimiento)', grupo: 'prop', v: suma(punto(-F.garantia, iHoy), punto(F.garantia, iFin)), nota: `USD ${nf(F.garantia)} inmovilizados hasta el ${fecha(D.hasta)}` });
      }
      if (P.bon > MN.bon0 + 1e-9) {
        const iB = Math.max(iHoy, C.dias.findIndex(d => d >= (D.hoy.slice(0, 7) < '2026-12' ? '2026-12-01' : D.hoy)));
        R.push({ id: 'p_bon', n: `Bonificaciones a ${fx.p(P.bon, 1)} de la venta de insumos`, grupo: 'prop', v: lineal((P.bon - MN.bon0) * insV * 1e6 / 365 * (n - 1 - iB + 1), iB, n - 1),
          nota: `${fx.M((P.bon - MN.bon0) * insV)} por año más, como notas de crédito que bajan los pagos a proveedores, parejo desde diciembre (supuesto)` });
      }
      if (P.dd > 0) R.push({ id: 'p_dd', n: `Cobrar insumos ${nf(P.dd)} días antes`, grupo: 'prop', v: lineal(P.dd * insU * 1e6 / 365, iHoy, n - 1), nota: `${nf(P.dd)} días × ${fx.M(insU / 365, 3)} de venta por día = ${fx.M(P.dd * insU / 365)} que entran antes, parejo en el período` });
      return R;
    }
    // calendario de proveedores: las transferencias a proveedores de los días en que la caja queda bajo la mínima se corren hasta
    // `cal` días; cada día se paga primero lo que vence y después, por orden de vencimiento, lo que entra sin bajar de la mínima.
    // Los cheques propios ya emitidos no se tocan. Lo que vence después del último día queda pendiente (marzo).
    const tasaProv = (D.negocio.wacc || {}).i_prov || 0.055;
    function calendario(neto, cal) {
      const fil = C.filas.find(f => f.id === 'prov'), tr = (fil ? fil.sub : []).filter(x => x.id === 'prov_corteva' || x.id === 'prov_otros');
      const pago = new Array(n).fill(0); tr.forEach(x => x.v.forEach((v, i) => { if (v < 0) pago[i] += -v; }));
      const out = new Array(n).fill(0), cola = []; let sal = C.saldo_inicial, costo = 0, tarde = 0, maxD = 0, corrido = 0;
      for (let i = 0; i < n; i++) {
        sal += neto[i];
        if (i < iHoy) continue;
        if (pago[i] > 0) { sal += pago[i]; out[i] += pago[i]; cola.push({ m: pago[i], o: i, lim: i + cal }); }
        cola.sort((a, b) => a.lim - b.lim);
        for (const c of cola) {
          if (c.m <= 0) continue;
          const pagar = c.lim <= i ? c.m : Math.min(c.m, Math.max(0, sal - C.minima)); if (pagar <= 0) continue;
          sal -= pagar; out[i] -= pagar; c.m -= pagar;
          if (i > c.o) { costo += pagar * (i - c.o) * tasaProv / 365; tarde += pagar; maxD = Math.max(maxD, i - c.o); }
        }
      }
      const pend = cola.reduce((a, c) => a + c.m, 0);
      cola.forEach(c => { if (c.m > 0) costo += c.m * (c.lim - c.o) * tasaProv / 365; });
      corrido = tarde + pend;
      return { v: out, costo, corrido, pend, maxD, tasa: tasaProv, cal };
    }
    function armar(P, dev) {
      const base = C.filas.map(f => ({ ...f, grupo: 'base' }));
      const R = base.concat(extra(P, dev));
      let neto = suma(...R.map(r => r.v)), cal = null;
      if (P.cal > 0) {
        cal = calendario(neto, P.cal);
        R.push({ id: 'p_cal', n: `Calendario de proveedores: pagos corridos hasta ${P.cal} días`, grupo: 'prop', v: cal.v,
          nota: `transferencias a proveedores de los días bajo la caja mínima: se corren USD ${fx.m(cal.corrido)}${cal.pend > 500 ? ` (${fx.m(cal.pend)} pasan a marzo)` : ''}; interés implícito ${fx.p(cal.tasa, 1)} anual: USD ${nf(cal.costo)}` });
        neto = suma(neto, cal.v);
      }
      const saldo = []; let s = C.saldo_inicial; neto.forEach(x => { s += x; saldo.push(s); });
      return { filas: R, neto, saldo, cal };
    }
    return { C, n, iHoy, iFin, armar };
  }

  function columnasCaja(C, nivel) {
    const D = C.dias, cols = [];
    if (nivel.tipo === 'meses') {
      const ms = [...new Set(D.map(d => d.slice(0, 7)))];
      ms.forEach(m => cols.push({ lbl: MESN[+m.slice(5) - 1].replace(/^./, c => c.toUpperCase()), sub: m.slice(0, 4), idx: D.map((d, i) => d.startsWith(m) ? i : -1).filter(i => i >= 0), ir: { tipo: 'semanas', mes: m } }));
    } else if (nivel.tipo === 'semanas') {
      const idx = D.map((d, i) => d.startsWith(nivel.mes) ? i : -1).filter(i => i >= 0);
      let cur = [];
      idx.forEach(i => { const wd = new Date(D[i] + 'T12:00:00').getDay(); if (cur.length && wd === 1) { cols.push(cur); cur = []; } cur.push(i); });
      if (cur.length) cols.push(cur);
      cols.forEach((c, k) => cols[k] = { lbl: `${fecha(D[c[0]])} al ${fecha(D[c[c.length - 1]])}`, sub: 'semana', idx: c, ir: { tipo: 'dias', mes: nivel.mes, idx: c } });
    } else {
      nivel.idx.forEach(i => cols.push({ lbl: `${DIAN[new Date(D[i] + 'T12:00:00').getDay()]} ${fecha(D[i])}`, sub: '', idx: [i] }));
    }
    return cols;
  }

  function tablaCaja(D, MC, A, B, nivel, vista, abiertos) {
    const C = MC.C, cols = columnasCaja(C, nivel), ur = C.ultimo_real;
    const todos = cols.flatMap(c => c.idx), tot = { lbl: nivel.tipo === 'meses' ? 'Total' : nivel.tipo === 'semanas' ? 'Mes' : 'Semana', sub: '', idx: todos };
    const CC = cols.concat([tot]);
    const S = (v, c) => c.idx.reduce((s, i) => s + v[i], 0);
    const est = c => c.idx.every(i => C.dias[i] <= ur) ? 'real' : c.idx.every(i => C.dias[i] > ur) ? 'proyectado' : 'real + proyectado';
    const ini = c => c.idx[0] > 0 ? null : C.saldo_inicial;
    const sIni = (X, c) => c.idx[0] > 0 ? X.saldo[c.idx[0] - 1] : C.saldo_inicial, sFin = (X, c) => X.saldo[c.idx[c.idx.length - 1]];
    const minimo = (X, c) => Math.min(...c.idx.map(i => X.saldo[i]));
    const val = (v, cls = '') => `<td class="${cls} ${Math.abs(v) < 500 ? 'cero' : v < 0 ? 'neg' : ''}">${Math.abs(v) < 500 ? '·' : fx.cj(v)}</td>`;
    const X = vista === 'hoy' ? A : B;
    const filaV = (n, f, cls = '', t = '') => `<tr class="${cls}"><td class="c"${t ? ` data-tip="${t}"` : ''}>${n}</td>${CC.map((c, k) => f(c, k === CC.length - 1)).join('')}</tr>`;
    let h = `<table class="cj-t"><thead><tr><th class="c">M USD</th>${CC.map((c, k) => `<th class="${k === CC.length - 1 ? 'tot' : ''} ${c.ir ? 'ir' : ''}" ${c.ir ? `data-cjir='${JSON.stringify(c.ir)}'` : ''}>${esc(c.lbl)}${c.ir ? ' ›' : ''}<small>${k === CC.length - 1 ? '' : est(c)}</small></th>`).join('')}</tr></thead><tbody>`;
    h += vista === 'dif' ? filaV('Diferencia en el saldo al empezar', c => val(sIni(B, c) - sIni(A, c)), 'sal') : filaV('Saldo al empezar', c => `<td class="sal">${fx.M(sIni(X, c) / 1e6)}</td>`, 'sal');
    const filasMostrar = vista === 'dif' ? B.filas.filter(r => r.grupo !== 'base') : X.filas;
    filasMostrar.forEach(r => {
      let v = r.v;
      if (vista === 'dif' && r.id === 'esc') { const a = A.filas.find(x => x.id === 'esc'); v = r.v.map((x, i) => x - a.v[i]); }
      const abierto = abiertos.has(r.id);
      const nom = r.grupo === 'prop' ? `<span class="pr">●</span> ${esc(r.n)}` : r.sub ? `<button class="cj-ab" data-f="${r.id}">${abierto ? '▾' : '▸'}</button>${esc(r.n)}` : esc(r.n);
      h += filaV(nom + (vista === 'dif' && r.id === 'esc' ? ' <span class="h">(diferencia)</span>' : ''), (c, t) => val(S(v, c) / 1e6 * 1e6, t ? 'tot' : ''), r.grupo === 'prop' ? 'prop' : r.grupo === 'escenario' ? 'esc' : '', r.nota ? tip(r.n, [], r.nota) : '');
      if (abierto && r.sub && vista !== 'dif') r.sub.forEach(s => { h += filaV(`<span class="sub">${esc(s.n)}</span>`, (c, t) => val(S(s.v, c), t ? 'tot' : ''), 'subf'); });
    });
    const neto = vista === 'dif' ? B.neto.map((x, i) => x - A.neto[i]) : X.neto;
    h += filaV(vista === 'dif' ? 'Cambio en el flujo' : 'Flujo del período', (c, t) => val(S(neto, c), t ? 'tot' : ''), 'neto');
    if (vista === 'dif') h += filaV('Cambio en el saldo al final', c => { const v = sFin(B, c) - sFin(A, c); return val(v); }, 'sal');
    else {
      h += filaV('Saldo al terminar', c => `<td class="sal ${sFin(X, c) < C.minima ? 'bajo' : ''}">${fx.M(sFin(X, c) / 1e6)}${vista === 'prop' && Math.abs(sFin(B, c) - sFin(A, c)) > 500 ? `<span class="h">hoy ${fx.M(sFin(A, c) / 1e6)}</span>` : ''}</td>`, 'sal');
      h += filaV('Punto más bajo del período', c => `<td class="${minimo(X, c) < C.minima ? 'bajo' : ''}">${fx.M(minimo(X, c) / 1e6)}</td>`, 'min');
      h += filaV(`Contra la caja mínima (${fx.M(C.minima / 1e6)})`, c => { const v = minimo(X, c) - C.minima; return `<td class="${v < 0 ? 'neg' : 'esp'}">${v < 0 ? 'faltan ' + fx.M(-v / 1e6) : 'sobran ' + fx.M(v / 1e6)}</td>`; }, 'min');
    }
    return h + '</tbody></table>';
  }

  function graficoCaja(D, MC, A, B, nivel, nombreB) {
    const C = MC.C, n = C.dias.length, Wd = 1000, Hd = 250, L = 56, Rm = 120, Tp = 18, Bt = 30;
    const vals = A.saldo.concat(B.saldo, [C.minima, 0]), y0 = Math.min(...vals), y1 = Math.max(...vals);
    const lo = Math.floor(y0 / 5e5) * 5e5, hi = Math.ceil(y1 / 5e5) * 5e5;
    const X = i => L + i / (n - 1) * (Wd - L - Rm), Y = v => Tp + (hi - v) / (hi - lo) * (Hd - Tp - Bt);
    let g = '';
    for (let v = lo; v <= hi + 1; v += 5e5) g += `<line x1="${L}" x2="${Wd - Rm}" y1="${Y(v)}" y2="${Y(v)}" stroke="${Math.abs(v) < 1 ? '#6B6B6B' : '#ECE8DF'}"/><text x="${L - 6}" y="${Y(v) + 4}" text-anchor="end">${fx.M(v / 1e6, 1)}</text>`;
    // meses como bandas clicables
    const ms = [...new Set(C.dias.map(d => d.slice(0, 7)))];
    ms.forEach(m => { const ii = C.dias.map((d, i) => d.startsWith(m) ? i : -1).filter(i => i >= 0), a = X(ii[0]), b = X(ii[ii.length - 1]);
      const sel = nivel.mes === m; g += `<rect class="cj-mes" data-mes="${m}" x="${a}" y="${Tp}" width="${b - a}" height="${Hd - Tp - Bt}" fill="${sel ? '#F3F1EC' : 'transparent'}"/><text x="${(a + b) / 2}" y="${Hd - 10}" text-anchor="middle" class="${sel ? 'sel' : ''}">${MESN[+m.slice(5) - 1]}</text>`; });
    const iu = C.dias.findIndex(d => d > C.ultimo_real);
    if (iu > 0) g += `<line x1="${X(iu)}" x2="${X(iu)}" y1="${Tp}" y2="${Hd - Bt}" stroke="#121212" stroke-dasharray="2 3"/><text x="${X(iu) + 4}" y="${Tp + 10}" class="rl">real ◂ ▸ proyectado</text>`;
    g += `<line x1="${L}" x2="${Wd - Rm}" y1="${Y(C.minima)}" y2="${Y(C.minima)}" stroke="${NEG}" stroke-dasharray="5 4"/><text x="${Wd - Rm + 6}" y="${Y(C.minima) + 4}" class="mn">caja mínima ${fx.M(C.minima / 1e6, 2)}</text>`;
    const linea = (S, c, w, da) => `<path d="${S.map((v, i) => (i ? 'L' : 'M') + X(i).toFixed(1) + ',' + Y(v).toFixed(1)).join('')}" fill="none" stroke="${c}" stroke-width="${w}"${da ? ` stroke-dasharray="${da}"` : ''}/>`;
    g += linea(A.saldo, AZUL, 1.8) + linea(B.saldo, VERDE, 2.2);
    const fin = (S, c, t, dy) => `<text x="${X(n - 1) + 6}" y="${Y(S[n - 1]) + 4 + dy}" style="fill:${c};font-weight:700">${t} ${fx.M(S[n - 1] / 1e6, 2)}</text>`;
    const dy = Math.abs(Y(A.saldo[n - 1]) - Y(B.saldo[n - 1])) < 14 ? 8 : 0;
    g += fin(A.saldo, AZUL, 'Hoy', A.saldo[n - 1] > B.saldo[n - 1] ? -dy : dy) + fin(B.saldo, VERDE, nombreB.replace('Con ', '').replace('la ', ''), B.saldo[n - 1] >= A.saldo[n - 1] ? -dy : dy);
    const im = S => S.reduce((b, v, i) => v < S[b] ? i : b, MC.iHoy);
    [[A.saldo, AZUL], [B.saldo, VERDE]].forEach(([S, c]) => { const i = im(S); g += `<circle cx="${X(i)}" cy="${Y(S[i])}" r="3.5" fill="${c}"/><text x="${X(i)}" y="${Y(S[i]) + 16}" text-anchor="middle" style="fill:${c};font-weight:600">mín. ${fx.M(S[i] / 1e6, 2)} el ${fecha(C.dias[i])}</text>`; });
    return `<svg class="cj-g" viewBox="0 0 ${Wd} ${Hd}">${g}</svg>`;
  }

  // ---------------------------------------------------------------- infografía: de cada propuesta a la caja y al ROIC
  function flujoProp(D, MF, MN, MC, A, B, P) {
    const K = D.roic.K, t = D.roic.t, k = MF.k, F0 = MF.fin(0, 0), Fa = MF.fin(P.a, 0), Fh = MF.fin(P.a, P.h);
    const pp = dE => dE * k / 1e6 * (1 - t) / K;
    const cajaDe = ids => B.filas.filter(r => ids.includes(r.id)).reduce((s, r) => s + r.v.reduce((a, b) => a + b, 0), 0);
    const escD = (() => { const a = A.filas.find(r => r.id === 'esc'), b = B.filas.find(r => r.id === 'esc'); return b.v.reduce((s, x) => s + x, 0) - a.v.reduce((s, x) => s + x, 0); })();
    const pr = D.reglas[2].propuesta, cajaP = MF.cajaP;
    const filas = [];
    if (P.a > 0) filas.push({ id: 'usd', q: `Pasar USD ${fx.m(P.a * cajaP)} de la caja en pesos a dólares invertidos`, cuando: 'esta semana · T-bills u ON cortas, a 48 h',
      mec: 'Los pesos que no hacen falta en 15 días dejan de perder con la suba del dólar y pasan a rendir en dólares.',
      caja: cajaDe(['p_usd']) + (escD * (P.a * cajaP) / Math.max(F0.sinCubrir - Fh.sinCubrir, 1)), cajaT: 'rendimiento menos costo, más la devaluación que ya no resta',
      roic: pp(Fa.E - F0.E), roicT: 'no repetible: menos remedición y más intereses' });
    if (P.h > 0) filas.push({ id: 'fut', q: `Cubrir USD ${fx.m(Fh.hf)} de cheques y créditos en pesos con dólar futuro`, cuando: `ahora · A3, vencimiento ${fecha(D.hasta)} · garantía ${fx.m(Fh.garantia)}`,
      mec: 'Se fija hoy el dólar al que se van a convertir esos pesos cuando se cobren: si el dólar salta, el futuro paga la diferencia.',
      caja: cajaDe(['p_fut', 'p_gar']) + escD * (Fh.hf) / Math.max(F0.sinCubrir - Fh.sinCubrir, 1), cajaT: 'liquidación del futuro y la devaluación que ya no resta (la garantía vuelve)',
      roic: pp(Fh.E - Fa.E), roicT: `no repetible: corta el peor caso de ${fx.m(-F0.cola)} a ${fx.m(-Fh.cola)}` });
    if (P.bon > MN.bon0 + 1e-9) filas.push({ id: 'bon', q: `Llevar las bonificaciones de ${fx.p(MN.bon0, 1)} a ${fx.p(P.bon, 1)} de la venta de insumos`, cuando: 'en la negociación de la campaña con cada proveedor',
      mec: 'Más notas de crédito de los proveedores por el mismo volumen: bajan los pagos y sube el margen.',
      caja: cajaDe(['p_bon']), cajaT: 'menos pagos a proveedores desde diciembre',
      roic: (P.bon - MN.bon0) * D.negocio.ventas_insumos * (1 - t) / K, roicT: `repetible: +${fx.M((P.bon - MN.bon0) * D.negocio.ventas_insumos)} por año antes de impuesto` });
    if (P.dd > 0) { const B0 = MN.calc(MN.bon0, 0), B1 = MN.calc(MN.bon0, P.dd);
      filas.push({ id: 'dd', q: `Cobrar los insumos ${nf(P.dd)} días antes`, cuando: 'política de crédito de la próxima campaña',
        mec: 'Menos crédito a clientes: el mismo negocio con menos capital.', caja: cajaDe(['p_dd']), cajaT: 'capital que se libera y entra a la caja',
        roic: B1.T.roic - B0.T.roic, roicT: `repetible: el capital baja ${fx.M(B0.T.K - B1.T.K)}` }); }
    if (P.cal > 0 && B.cal) { const c = B.cal;
      filas.push({ id: 'cal', q: `Correr hasta ${P.cal} días los pagos a proveedores cuando la caja está bajo la mínima`, cuando: 'desde esta semana · transferencias a Corteva y al resto; los cheques ya emitidos no se tocan',
        mec: 'Cada día se paga primero lo que vence; lo demás, cuando la caja tiene lugar sobre la mínima. Se usa el plazo de los proveedores en vez de quedarse sin caja.',
        caja: c.v.reduce((a, b) => a + b, 0), cajaT: `se corren ${fx.m(c.corrido)}${c.pend > 500 ? `; ${fx.m(c.pend)} pasan a marzo` : ''}`,
        roic: -c.costo * (1 - t) / K / 1e6, roicT: `interés implícito ${fx.p(c.tasa, 1)} anual: USD ${nf(c.costo)}` }); }
    if (!filas.length) return { html: '<p class="nota">Con estas palancas no hay propuestas: movelas o tocá «Con la propuesta».</p>', ar: [] };
    const H = (c, k2, tit, sub) => `<div class="fl-h" style="grid-column:${c};grid-row:1"><span class="k">${k2}</span>${tit}<small>${sub}</small></div>`;
    let html = `<div class="fl c" id="mp-flP">${H(1, '1', 'Qué hacer', 'La acción, cuánto y cuándo')}${H(2, '2', 'Cómo funciona', 'El mecanismo, en una línea')}${H(3, '3', 'En la caja', 'Hasta fin de febrero, en el escenario elegido')}${H(4, '4', 'En el ROIC', 'Puntos por año')}`;
    filas.forEach((f, i) => {
      const r = i + 2;
      html += `<div class="fl-cel" style="grid-column:1;grid-row:${r}">${nodo('q_' + f.id, `<div class="t" style="font-size:14px">${f.q}</div><div class="x">${f.cuando}</div>`, 'clave')}</div>
        <div class="fl-cel mid" style="grid-column:2;grid-row:${r}">${nodo('m_' + f.id, `<div class="d">${f.mec}</div>`)}</div>
        <div class="fl-cel mid" style="grid-column:3;grid-row:${r}">${nodo('c_' + f.id, `<div class="v ${f.caja < -500 ? 'neg' : 'esp'}">${fx.cj(f.caja)}</div><div class="x">${f.cajaT}</div>`)}</div>
        <div class="fl-cel mid" style="grid-column:4;grid-row:${r}">${nodo('r_' + f.id, `<div class="v ${f.roic < 0 ? 'neg' : 'esp'}">${fx.pp(f.roic, 2)}</div><div class="x">${f.roicT}</div>`)}</div>`;
    });
    html += '</div>';
    const ar = filas.flatMap(f => [['q_' + f.id, 'm_' + f.id], ['m_' + f.id, 'c_' + f.id], ['c_' + f.id, 'r_' + f.id]]);
    return { html, ar };
  }

  // ---------------------------------------------------------------- la línea: qué hacer para llegar al ROIC
  function lineaPropuestas(D, MF, MN, P, roicT, eva, cal) {
    const F = MF.fin(P.a, P.h), L = [];
    if (P.a > 0) L.push(`pasar <b>USD ${fx.m(P.a * MF.cajaP)}</b> de la caja en pesos a dólares invertidos esta semana`);
    if (P.h > 0) L.push(`cubrir <b>USD ${fx.m(F.hf)}</b> de cheques y créditos en pesos con dólar futuro de A3 al ${fecha(D.hasta)}`);
    if (P.bon > MN.bon0 + 1e-9) L.push(`negociar bonificaciones de <b>${fx.p(P.bon, 1)}</b> de la venta de insumos (hoy ${fx.p(MN.bon0, 1)}: ${fx.Ms((P.bon - MN.bon0) * D.negocio.ventas_insumos)} por año)`);
    if (P.dd > 0) L.push(`cobrar los insumos <b>${nf(P.dd)} días antes</b>`);
    if (P.cal > 0 && cal) L.push(`correr hasta <b>${P.cal} días</b> los pagos a proveedores de las semanas en que la caja está bajo la mínima (USD ${fx.m(cal.corrido)}; interés ${fx.cj(cal.costo).replace('+', '')})`);
    if (!L.length) return '';
    return `<div class="mp-linea"><span class="k">Para llegar a un ROIC de ${fx.p(roicT, 1)} y un EVA de ${fx.Ms(eva, 1)}:</span> ${L.map((x, i) => `<span class="n">${'①②③④'[i]}</span> ${x}`).join('; ')}.</div>`;
  }

  // ======================================================================= página
  function pagina(D, ctx, MF, OPT) {
    const { encab } = ctx, SC0 = MF.fin(0, 0);
    const RO = D.roic, H = RO.hoy, P = RO.propuesta, pos = D.posicion.pesos, pr = D.reglas[2].propuesta;
    const titular = `DESAB está calzada en dólares; lo que falta es cubrir los pesos y que el negocio pague su capital`;
    const bajada = `La macro le sacó ${fx.pp(-H.no_repetible, 1).replace('+', '')} de ROIC en 12 meses porque tiene USD ${fx.m(pos)} en pesos sin cubrir. El negocio deja ${fx.p(H.repetible, 2)}, menos que su costo de capital (${fx.p(RO.wacc, 2)}). Cubrir los pesos y llevar las bonificaciones a la meta pone el EVA en ${fx.M(P.eva, 1)} por año (12 meses a ${D.hoy.slice(0, 7)}).`;
    const cifra = (n, v, d) => `<div class="mp-cifra"><div class="n">${n}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;
    const cifras = `<div class="mp-cifras">
      ${cifra('Pesos sin cubrir', 'USD ' + fx.m(pos), `cada 10 % de suba del dólar resta ${fx.m(pos * (1 - 1 / 1.1))}`)}
      ${cifra('Chance de un salto', fx.p(D.devaluacion.prob_salto_3m, 0), `de más de ${fx.p(D.devaluacion.umbral_salto, 0)} en 3 meses · ${fx.p(D.devaluacion.prob_salto_historica_3m, 0)} en la historia`)}
      ${cifra('ROIC · hoy → propuesta', `${fx.p(H.total, 1)} → <span class="esp">${fx.p(P.total, 1)}</span>`, `WACC ${fx.p(RO.wacc, 2)}`)}
      ${cifra('EVA · hoy → propuesta', `${fx.Ms(H.eva, 1)} → <span class="esp">${fx.Ms(P.eva, 1)}</span>`, 'M USD por año')}</div>`;
    const ver = `<div class="mp-ver"><span class="mp-l">Ver</span><span class="mp-seg" id="mp-modo"><button data-v="hoy">Hoy</button><button data-v="prop">Con la propuesta</button><button data-v="manual" disabled>Tu escenario</button></span>
      <span class="nota" style="font-size:12.5px">Con las palancas de cada parte probás otras posiciones; los números de toda la página se recalculan.</span></div>`;

    const secA = `<section class="mp-sec">${'<div class="mp-etq"><i></i>Lo que no se repite · la macro y cómo nos cubrimos</div>'}
      <h2>Los pesos sin cubrir son el único flanco: cubrirlos baja la pérdida de un salto de ${fx.m(-SC0.cola)} a ${fx.m(-OPT.cola)}</h2>
      <p class="baj">De izquierda a derecha: qué empuja al dólar, cómo se pronostica, qué puede pasar y con qué probabilidad, dónde pega en el balance, qué hacemos y qué deja. Pasá el mouse por una caja para ver de dónde viene y la cuenta.</p>
      <div class="mp-pal">
        <div><div class="q">¿Qué pasa si el dólar sube…? <span class="nota">(en ${D.dias} días, al ${D.hasta.split('-').reverse().join('/')})</span></div><div class="mp-chips" id="mp-chips"></div>
          <input type="range" id="mp-dev" min="-10" max="60" step="1"><div class="r" id="mp-dev-r"></div></div>
        <div><div class="q">Caja que sobra, a dólares</div><input type="range" id="mp-a" min="0" max="100" step="5"><div class="r" id="mp-a-r"></div></div>
        <div><div class="q">Cheques y créditos en pesos, cubiertos con futuro</div><input type="range" id="mp-h" min="0" max="100" step="5"><div class="r" id="mp-h-r"></div></div>
        <div><button class="mp-btn" id="mp-max">Maximizar la posición</button><div class="r" style="max-width:190px">Busca la mezcla con el mejor resultado esperado castigando ${LAMBDA} veces la pérdida del peor 5 %.</div></div>
      </div>
      <div class="mp-scroll"><div id="mp-flA-w"></div></div>
      <div class="mp-lee" id="mp-leeA"></div></section>`;

    const secE = `<section class="mp-sec"><div class="mp-etq"><i></i>Qué empuja al dólar, explicado</div><h2 id="mp-h2E"></h2>
      <p class="baj" id="mp-bajE"></p><div id="mp-emp"></div></section>`;

    const secB = `<section class="mp-sec"><div class="mp-etq"><i></i>Lo que se repite · el negocio, unidad por unidad</div>
      <h2 id="mp-h2B"></h2>
      <p class="baj">El ROIC repetible es lo que el negocio deja (NOPAT) sobre lo que usa (capital empleado). A la izquierda, de qué se compone cada uno; a la derecha, si alcanza para pagar el capital. Abajo, la misma cuenta por unidad de negocio y qué le falta a cada una.</p>
      <div class="mp-pal b">
        <div><div class="q">Bonificaciones de proveedores <span class="nota">(% de la venta de insumos)</span></div><input type="range" id="mp-bon" min="2" max="8" step="0.1"><div class="r" id="mp-bon-r"></div></div>
        <div><div class="q">Días de crédito a clientes de insumos</div><input type="range" id="mp-dd" step="1"><div class="r" id="mp-dd-r"></div></div>
        <div><button class="mp-btn" id="mp-meta">Llevar a la meta</button><div class="r" style="max-width:190px">Bonificaciones en ${fx.p(D.negocio.meta_bonif, 1)} de la venta de insumos (plan del 25/11).</div></div>
      </div>
      <div class="mp-graf-t">Margen × rotación, por unidad de negocio · 12 meses a ${D.hoy.slice(0, 7)}</div>
      <p class="mp-nota-eq">El ROIC repetible es <b>margen × rotación × (1 − impuesto)</b>. El <b>margen</b> es lo que deja cada 100 de venta. La <b>rotación</b> es cuántas veces por año el capital vuelve en ventas: venta ÷ capital, o 365 ÷ los días de venta que hay que financiar. Granos rota muchas veces con poco capital; insumos rota menos de dos veces porque financia el crédito de la campaña. En verde, lo que cambia con la propuesta o con tus palancas; abajo, en gris, el valor de hoy.</p>
      <div class="mp-scroll" id="mp-eq"></div>
      <div class="mp-graf-t" style="margin-top:22px">El mapa: dónde está cada unidad contra el costo del capital</div><div id="mp-mr"></div>
      <div class="x" style="font-size:12px;color:var(--gris)">Cada círculo es una unidad (tamaño = capital). La curva verde marca las combinaciones de margen y rotación que dan un ROIC igual al WACC: para crear valor, o se sube el margen o se gira más rápido el capital. Las flechas van de hoy a la propuesta.</div>
      <div class="mp-graf-t" style="margin-top:26px">Del negocio al EVA: el ROIC contra el costo del capital</div>
      <div class="mp-scroll"><div id="mp-flB-w"></div></div>
      <div class="mp-graf-t" style="margin-top:26px">De qué está hecho el capital empleado</div>
      <div class="x" style="font-size:12px;color:var(--gris);margin-bottom:6px">Promedio de 12 meses. Tocá una barra para abrirla: parte → unidad de negocio → rubro o plaza; los bienes de uso, hasta cada bien del registro.</div>
      <div id="mp-drill"></div>
      <details class="mp-det"><summary>Las causas por unidad y qué le falta a cada una</summary><div class="mp-scroll" id="mp-uni"></div></details>
      <div class="mp-lee" id="mp-leeB"></div></section>`;

    const secC = `<section class="mp-sec"><div class="mp-etq"><i></i>Del margen al EVA</div><h2 id="mp-h2C"></h2>
      <p class="baj">Las dos partes juntas: primero lo que deja el negocio, después lo que suma o resta la macro, y contra el costo del capital. Puntos de ROIC después de impuesto.</p>
      <div id="mp-linea"></div><div class="mp-graf-t" id="mp-g6-t"></div><div id="mp-g6" class="mp-graf mp-alta"></div><div class="mp-leer" id="mp-leeC"></div></section>`;

    const secD = `<section class="mp-sec"><div class="mp-etq"><i></i>La caja · hoy y con la propuesta</div><h2 id="mp-h2D"></h2>
      <p class="baj">Lo que pasó este mes y lo que viene hasta fin de febrero: real del mayor de Clarion hasta el ${fecha(D.caja.ultimo_real)}, proyectado después. Cada propuesta entra como una fila propia, en verde. Tocá un mes (en el gráfico o en la tabla) para abrirlo en semanas, y una semana para verla día por día.</p>
      <div class="mp-cifras" id="mp-cjc"></div>
      <div class="mp-pal b" style="grid-template-columns:1fr"><div><div class="q">Calendario de proveedores: ¿hasta cuántos días se pueden correr los pagos cuando la caja está bajo la mínima?</div>
        <div class="mp-chips" id="mp-cal">${[0, 15, 30, 45, 60].map(d => `<button class="mp-chip" data-d="${d}">${d ? d + ' días' : 'No correr'}</button>`).join('')}</div><div class="r" id="mp-cal-r"></div></div></div>
      <div class="mp-graf-t">Saldo de caja, día por día · M USD · azul: hoy; verde: con la propuesta</div><div id="mp-cjg"></div>
      <div class="mp-graf-t" style="margin-top:24px">Cómo cada propuesta llega a la caja y al ROIC</div><div class="mp-scroll"><div id="mp-flP-w"></div></div>
      <div class="mp-ver" style="margin-top:24px"><span class="mp-l">Ver</span><span class="mp-seg" id="mp-cjv"><button data-v="hoy">Hoy</button><button data-v="prop">Con la propuesta</button><button data-v="dif">Lo que cambia</button></span><span class="dr-miga-l" id="mp-cjm" style="margin:0"></span></div>
      <div class="mp-scroll" id="mp-cjt"></div>
      <div class="mp-lee" id="mp-leeD"></div></section>`;

    const FU = [...D.fuentes].sort((a, b) => b.peso - a.peso), AH = D.al_horizonte, Dv = D.devaluacion, AL = D.alternativas;
    const det = `<section class="mp-sec"><div class="mp-etq"><i></i>El detalle</div><h2>Cómo llega el modelo a cada número</h2>
      <details class="mp-det"><summary>Las seis miradas del dólar y su peso</summary>
        <div class="mp-graf-t">Devaluación esperada a 3 meses, por mirada · % · al ${D.hoy}</div><div id="mp-g1" class="mp-graf"></div>
        <div class="mp-leer">La barra es lo que espera cada mirada. La combinación da <b>${fx.p(Dv.media_3m_combinada, 1)}</b> = Σ mirada × peso. El modelo entrenado es el más pesimista (${fx.p(FU.find(f => f.id === 'modelo').dev3, 1)}) y pesa ${fx.p(FU.find(f => f.id === 'modelo').peso, 0)} porque es el que más erró en la prueba.</div></details>
      <details class="mp-det"><summary>Los escenarios y qué rinde cada lugar para la plata</summary>
        <div class="mp-dos"><div><div class="mp-graf-t">Devaluación al ${D.hasta.split('-').reverse().join('/')} · cantidad de escenarios</div><div id="mp-g2" class="mp-graf"></div></div>
          <div><div class="mp-graf-t">Qué rinde un dólar en cada lugar al ${D.hasta.split('-').reverse().join('/')} · %</div><div id="mp-g3" class="mp-graf"></div></div></div>
        <div class="mp-leer">La mayoría de los escenarios cae entre ${fx.ps(AH.p25, 0)} y ${fx.ps(AH.p75, 0)}, pero la cola llega a ${fx.ps(AH.p95, 0)} (dólar ${fx.tc(AH.tc_p95)}). Los pesos ganan poco en el promedio y pierden mucho en la cola; los dólares invertidos ganan ${fx.p(AL.find(a => a.instrumento === 'dolares_invertidos').esperado, 1)} sin cola.</div></details>
      <details class="mp-det"><summary>La posición en pesos a lo largo del año</summary>
        <div class="mp-graf-t">Posición neta en pesos del balance · M USD · fechas de cierre</div><div id="mp-g4" class="mp-graf"></div>
        <div class="mp-leer">Estar <b>largo en pesos</b> es tener más pesos que deudas en pesos: si el dólar sube, se pierde. Estar <b>corto</b> es lo contrario. DESAB pasa de corta en marzo (deudas en pesos de la campaña) a larga en junio (entran los cheques de la cosecha).</div></details></section>`;

    return encab('Qué prevemos · Caja', titular, bajada) + `<p style="font:600 13px var(--sans);margin:6px 0"><a href="#/caja-unidades">Caja por unidad: necesidad revisada, plan y real contra estimado →</a></p>` + cifras + ver + secA + secE + secB + secC + secD + det +
      `<p class="nota" style="margin-top:14px">Fuente: balance de Clarion al ${D.hoy}; mercado (BCRA, A3, REM, FRED); pronóstico y optimización de <a href="#/posicion-optima">Posición financiera óptima</a>; ROIC por causa y unidad de <a href="#/porque-roic">Por qué cambia el ROIC</a>. Supuestos de la propuesta: ${esc(RO.supuestos_propuesta.bonificaciones)} ${esc(RO.supuestos_propuesta.remedicion)} ${esc(RO.supuestos_propuesta.caja)} ${esc(RO.supuestos_propuesta.resto)} Calculado ${D.generado.replace('T', ' ')}. Equipo JPR.</p>`;
  }

  // ---------------------------------------------------------------- textos «qué estás viendo»
  function leeA(D, MF, F, S) {
    const SC = MF.fin(0, 0), FO = MF.fin(1, 1), RO = D.roic, H = RO.hoy, pr = D.reglas[2].propuesta, RP = D.reparto;
    const hoy = `DESAB tiene <b>USD ${fx.m(MF.pos)}</b> más en pesos que deudas en pesos: cheques de terceros, cuentas a cobrar, créditos fiscales y caja. Lo que se debe en dólares (proveedores y bancos) está respaldado por lo que nos deben los clientes en dólares y por la mercadería. Los pesos, en cambio, no están cubiertos. En los próximos ${D.dias} días se pierden en promedio <b>${fx.m(-SC.E)}</b>, y <b>${fx.m(-SC.cola)}</b> si hay un salto (peor 5 %). En los últimos 12 meses la macro restó <b>${nf(-H.no_repetible * 100, 2)} pp</b> de ROIC; la remedición de esos pesos, ${nf(-H.causas_norep['Remedición en pesos'].pp * 100, 2)} pp.`;
    const prop = `La caja en pesos que sobra (<b>${fx.m(MF.cajaP)}</b>) pasa a dólares invertidos. Los <b>${fx.m(MF.Prest)}</b> que no son caja (cheques y créditos, incluidos los ${fx.m(RP.reservado_pesos_pico_15d_usd)} para 15 días de pagos) se cubren con dólar futuro hasta que se cobran. Cubrir casi no cambia el promedio (${fx.ms(FO.E)} contra ${fx.ms(SC.E)}), porque el futuro ya cobra la suba esperada. Lo que hace es <b>cortar la cola</b>: el peor 5 % pasa de ${fx.ms(SC.cola)} a ${fx.ms(FO.cola)}. La remedición deja de ser una apuesta y el ROIC no repetible esperado pasa a <b>${fx.p(RO.propuesta.no_repetible, 2)}</b>.`;
    const tu = S.modo === 'manual' ? `<div style="grid-column:1/-1;border-top:1px solid var(--grilla)"><h4>Tu escenario</h4>Con ${fx.p(F.a, 0)} de la caja a dólares y ${fx.p(F.h, 0)} de los pesos cubiertos quedan <b>${fx.m(F.sinCubrir)}</b> sin cubrir: promedio ${fx.ms(F.E)}, peor 5 % ${fx.ms(F.cola)}. El óptimo da ${fx.ms(MF.maximizar().E)} y ${fx.ms(MF.maximizar().cola)}.</div>` : '';
    return `<div><h4>Qué estás viendo · hoy</h4>${hoy}</div><div class="esp"><h4>Con la propuesta</h4>${prop}</div>${tu}`;
  }
  function leeB(D, MN, B, B0, BP) {
    const T = B0.T, w = MN.w, U = B0.U, E = 'Estructura (TC real de EJ26)';
    const pierden = MN.ORDEN.filter(id => U[id].nopat < 0).map(id => U[id].n.toLowerCase());
    const hoy = `El negocio deja <b>${fx.M(T.antes)}</b> antes de impuesto sobre <b>USD ${fx.M(T.K, 1)}</b> de capital: ROIC repetible <b>${fx.p(T.roic, 2)}</b>, debajo del WACC (${fx.p(w, 2)}). El margen de insumos (${fx.M(T.c['Margen insumos a reposición'])}) y las bonificaciones y servicios (${fx.M(T.c['Servicios y bonificaciones'])}) quedan por debajo de la estructura (${fx.M(-T.c[E])}, ${fx.p(-T.c[E] / T.ventas, 1)} de la venta). El capital está casi todo en crédito a clientes: <b>${nf(T.dias.deudores)} días de venta</b>. Insumos rinde ${fx.p(U.ins.roic, 1)}; ${pierden.join(' y ')} pierden${pierden.length ? ' plata con la estructura que llevan' : ''}.`;
    const P = BP.T, dias10 = 10 * (D.negocio.ventas_insumos_unidad || 0) / 365;
    const prop = `Con las bonificaciones en <b>${fx.p(MN.meta, 1)}</b> de la venta de insumos (hoy ${fx.p(MN.bon0, 1)}) el NOPAT antes de impuesto sube <b>${fx.Ms(BP.dBon)}</b> y el ROIC repetible pasa a <b>${fx.p(P.roic, 2)}</b>, arriba del WACC: EVA repetible ${fx.Ms(P.eva)}. Es la palanca más grande y no pide capital. La segunda es cobrar antes: cada 10 días menos de crédito en insumos libera <b>${fx.M(dias10)}</b> de capital. Granos y servicios necesitan margen o menos estructura: el capital que usan es chico.`;
    return `<div><h4>Qué estás viendo · hoy</h4>${hoy}</div><div class="esp"><h4>Con la propuesta</h4>${prop}</div>`;
  }

  // ======================================================================= vista y estado
  async function vista(app, ctx) {
    estilos();
    const { api } = ctx;
    app.innerHTML = `<div class="cargando">Armando el modelo (balance de hoy, 20.000 escenarios y ROIC por unidad)…</div>`;
    let D;
    try { D = await api('/api/tesoreria/modelo-posicion'); if (D.ok === false) throw new Error(D.error); }
    catch (e) { app.innerHTML = `<p class="nota">No se pudo armar el modelo: ${esc(e.message || e)}</p>`; return; }
    const MF = motorFin(D), MN = motorNeg(D), OPT = MF.maximizar();
    const B0 = MN.calc(MN.bon0, 0), BP = MN.calc(MN.meta, 0);
    const S = { modo: 'hoy', dev: Math.round((D.al_horizonte.mediana || 0.05) * 100) / 100, a: 0, h: 0, bon: MN.bon0, dd: 0, cal: 0 };
    app.innerHTML = `<div id="mp-cuerpo">${pagina(D, ctx, MF, OPT)}</div><div class="mp-tip" id="mp-tip"></div>`;
    const AH = D.al_horizonte;
    const PRE = [['Lo más probable', AH.mediana], ['El promedio', AH.esperada], ['1 de cada 4', MF.cuantil(0.75)], ['1 de cada 10', MF.cuantil(0.90)], ['1 de cada 20', MF.cuantil(0.95)]];
    $('#mp-chips').innerHTML = PRE.map(([n, v], i) => `<button class="mp-chip" data-i="${i}">${n}: ${fx.ps(v, 0)}</button>`).join('');
    const dd = $('#mp-dd'); dd.min = Math.max(0, Math.round(MN.insDias - 90)); dd.max = Math.round(MN.insDias);

    function modoDe() {
      if (S.a === 0 && S.h === 0 && Math.abs(S.bon - MN.bon0) < 1e-6 && S.dd === 0 && S.cal === 0) return 'hoy';
      if (Math.abs(S.a - OPT.a) < 1e-6 && Math.abs(S.h - OPT.h) < 1e-6 && Math.abs(S.bon - MN.meta) < 1e-6 && S.dd === 0 && S.cal === CAL_PROP) return 'prop';
      return 'manual';
    }
    let tRes;
    S.abre = null; S.ruta = [];
    const MC = motorCaja(D, MF, MN);
    S.cn = { tipo: 'meses' }; S.cv = 'prop'; S.cab = new Set();
    function pintarCaja() {
      const P = palancasProp(S, OPT, MN), A = MC.armar({ a: 0, h: 0, bon: MN.bon0, dd: 0 }, S.dev), Bc = MC.armar(P, S.dev), C = MC.C;
      $$('#mp-cjv button').forEach(b => { b.classList.toggle('on', b.dataset.v === S.cv); if (b.dataset.v === 'prop') b.textContent = P.nombre; });
      const desde = MC.iHoy, bajo = X => X.saldo.slice(desde).filter(v => v < C.minima).length, minI = X => X.saldo.reduce((b, v, i) => i >= desde && v < X.saldo[b] ? i : b, desde);
      const ia = minI(A), ib = minI(Bc), nf_ = C.dias.length - 1, sr = (() => { const k = C.dias.indexOf(C.ultimo_real); return k >= 0 ? A.saldo[k] : C.saldo_inicial; })();
      const cifraC = (n, v, d) => `<div class="mp-cifra"><div class="n">${n}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;
      $('#mp-cjc').innerHTML = cifraC('Saldo real al ' + fecha(C.ultimo_real), fx.M(sr / 1e6), 'bancos, caja, fondos y comitentes, sin cheques en cartera')
        + cifraC('Punto más bajo', `${fx.cj(A.saldo[ia]).replace('+', '')} → <span class="esp">${fx.cj(Bc.saldo[ib]).replace('+', '')}</span>`, `hoy el ${fecha(C.dias[ia])}; ${P.nombre.toLowerCase()} el ${fecha(C.dias[ib])}`)
        + cifraC('Lo que más falta contra la mínima', `${fx.M(Math.max(0, C.minima - A.saldo[ia]) / 1e6)} → <span class="esp">${fx.M(Math.max(0, C.minima - Bc.saldo[ib]) / 1e6)}</span>`, `mínima ${fx.M(C.minima / 1e6)} · días debajo ${bajo(A)} → ${bajo(Bc)} de ${C.dias.length - desde}`)
        + cifraC('Saldo al ' + fecha(C.dias[nf_]), `${fx.M(A.saldo[nf_] / 1e6)} → <span class="esp">${fx.M(Bc.saldo[nf_] / 1e6)}</span>`, `${fx.ms(Bc.saldo[nf_] - A.saldo[nf_])} con ${P.nombre.toLowerCase().replace('con ', '')} en el escenario ${fx.ps(S.dev, 0)}`);
      $('#mp-h2D').textContent = bajo(A) > 0 ? `La caja está debajo de la mínima y toca ${fx.M(A.saldo[ia] / 1e6)} el ${fecha(C.dias[ia])}; ${P.nombre.toLowerCase()} el faltante máximo baja de ${fx.M(Math.max(0, C.minima - A.saldo[ia]) / 1e6)} a ${fx.M(Math.max(0, C.minima - Bc.saldo[ib]) / 1e6)}`
        : `La caja se mantiene sobre la mínima; ${P.nombre.toLowerCase()} termina febrero con ${fx.Ms((Bc.saldo[nf_] - A.saldo[nf_]) / 1e6)}`;
      $('#mp-cjg').innerHTML = graficoCaja(D, MC, A, Bc, S.cn, P.nombre);
      $$('#mp-cjg .cj-mes').forEach(r => r.onclick = () => { S.cn = { tipo: 'semanas', mes: r.dataset.mes }; pintarCaja(); });
      $$('#mp-cal .mp-chip').forEach(b => b.classList.toggle('on', +b.dataset.d === P.cal));
      $('#mp-cal-r').innerHTML = Bc.cal ? `${P.nombre}: se corren <b>USD ${fx.m(Bc.cal.corrido)}</b> de transferencias a proveedores (el más largo, ${Bc.cal.maxD} días)${Bc.cal.pend > 500 ? `; <b>${fx.m(Bc.cal.pend)}</b> pasan a marzo` : ''}. Interés implícito al ${fx.p(Bc.cal.tasa, 1)} anual: USD ${nf(Bc.cal.costo)}. Días bajo la mínima: ${bajo(A)} → ${bajo(Bc)}.` : 'Sin correr pagos: la proyección paga a cada proveedor en la fecha prevista.';
      const fp = flujoProp(D, MF, MN, MC, A, Bc, P); $('#mp-flP-w').innerHTML = fp.html;
      const fl = $('#mp-flP'); if (fl) { conectar(fl, fp.ar); interaccion(fl); }
      $('#mp-cjt').innerHTML = tablaCaja(D, MC, A, Bc, S.cn, S.cv, S.cab); tipSimple($('#mp-cjt'));
      $$('#mp-cjt th.ir').forEach(th => th.onclick = () => { S.cn = JSON.parse(th.dataset.cjir); pintarCaja(); });
      $$('#mp-cjt .cj-ab').forEach(b => b.onclick = () => { S.cab.has(b.dataset.f) ? S.cab.delete(b.dataset.f) : S.cab.add(b.dataset.f); pintarCaja(); });
      const mig = [['Noviembre a febrero', { tipo: 'meses' }]];
      if (S.cn.mes) mig.push([MESN[+S.cn.mes.slice(5) - 1], { tipo: 'semanas', mes: S.cn.mes }]);
      if (S.cn.tipo === 'dias') mig.push([`semana del ${fecha(C.dias[S.cn.idx[0]])}`, S.cn]);
      $('#mp-cjm').innerHTML = mig.map(([n, v], i) => i < mig.length - 1 ? `<a href="#" data-cjn='${JSON.stringify(v)}'>${esc(n)}</a>` : `<b>${esc(n)}</b>`).join(' › ');
      $$('#mp-cjm a').forEach(a => a.onclick = ev => { ev.preventDefault(); S.cn = JSON.parse(a.dataset.cjn); pintarCaja(); });
      const sumF = (X, id) => { const r = X.filas.find(f => f.id === id); return r ? r.v.slice(desde).reduce((a, b) => a + b, 0) : 0; };
      $('#mp-leeD').innerHTML = `<div><h4>Qué estás viendo · hoy</h4>Desde hoy hasta el ${fecha(C.dias[nf_])} entran ${fx.m(sumF(A, 'cobros'))} de clientes y salen ${fx.m(-sumF(A, 'prov'))} a proveedores, ${fx.m(-sumF(A, 'personal'))} de sueldos y cargas y ${fx.m(-sumF(A, 'imp'))} de impuestos. El saldo baja hasta ${fx.M(A.saldo[ia] / 1e6)} el ${fecha(C.dias[ia])}, ${A.saldo[ia] < C.minima ? `${fx.M((C.minima - A.saldo[ia]) / 1e6)} debajo de la caja mínima` : 'sobre la caja mínima'}. Si el dólar sube ${fx.ps(S.dev, 0)}, los pesos sin cubrir restan ${fx.cj(-sumF(A, 'esc')).replace('+', '')}.</div>
        <div class="esp"><h4>${P.nombre}</h4>${Bc.filas.filter(f => f.grupo === 'prop').map(f => `<b>${esc(f.n)}</b>: ${fx.cj(f.v.reduce((a, b) => a + b, 0))} (${esc(f.nota)})`).join('. ')}. La devaluación ahora resta ${fx.cj(-sumF(Bc, 'esc')).replace('+', '')}. Al ${fecha(C.dias[nf_])} la caja tiene ${fx.Ms((Bc.saldo[nf_] - A.saldo[nf_]) / 1e6)} más que hoy y ${bajo(Bc) < bajo(A) ? `pasa ${bajo(A) - bajo(Bc)} días menos debajo de la mínima` : `sigue debajo de la mínima todos los días, porque el saldo ya empieza debajo (${fx.M(sr / 1e6)} contra ${fx.M(C.minima / 1e6)}); lo que más falta baja de ${fx.M(Math.max(0, C.minima - A.saldo[ia]) / 1e6)} a ${fx.M(Math.max(0, C.minima - Bc.saldo[ib]) / 1e6)}, y eso es lo que queda por cubrir con cobranza o crédito`}.</div>`;
    }
    function pintarDrill(B) {
      const cont = $('#mp-drill'), A = arbolCapital(D, MN, B);
      cont.innerHTML = drill(A, S.ruta); tipSimple(cont);
      const ir = (k, v, j) => { S.ruta = S.ruta.slice(0, k).concat([[v, j]]); pintarDrill(B); };
      $$('.dr-seg.abre', cont).forEach(e => e.onclick = () => ir(+e.dataset.k, e.dataset.v, +e.dataset.j));
      $$('.dr-ir', cont).forEach(e => e.onclick = ev => { ev.preventDefault(); ir(+e.dataset.k, e.dataset.v, +e.dataset.j); });
      $$('.dr-vis button', cont).forEach(e => e.onclick = () => ir(+e.dataset.k, e.dataset.v, null));
      $$('.dr-miga', cont).forEach(e => e.onclick = ev => { ev.preventDefault(); S.ruta = S.ruta.slice(0, +e.dataset.k); pintarDrill(B); });
    }
    function actualizar(conGraficos = true) {
      S.modo = modoDe();
      $$('#mp-modo button').forEach(b => b.classList.toggle('on', b.dataset.v === S.modo));
      const F = MF.fin(S.a, S.h), B = MN.calc(S.bon, S.dd);
      // ROIC no repetible: medido (hoy) o esperado con la posición elegida
      const Hn = D.roic.hoy.causas_norep, norep = {};
      Object.keys(Hn).forEach(c => norep[c] = Hn[c].musd);
      if (S.modo !== 'hoy') { norep['Remedición en pesos'] = F.remAnual; norep['Intereses en pesos'] = Hn['Intereses en pesos'].musd + F.cajaAnual; }
      S.norep = norep; S.K = B.T.K; S.nr = Object.values(norep).reduce((s, v) => s + v, 0) * (1 - D.roic.t) / B.T.K;
      // palancas
      $('#mp-dev').value = Math.round(S.dev * 100);
      $$('#mp-chips .mp-chip').forEach(c => c.classList.toggle('on', Math.abs(PRE[+c.dataset.i][1] - S.dev) < 0.006));
      $('#mp-dev-r').innerHTML = `El dólar sube <b>${fx.ps(S.dev, 0)}</b>, a ${fx.tc(D.mercado.spot * (1 + S.dev))}. Según el modelo, la probabilidad de que suba eso o más es <b>${fx.p(MF.pMayor(S.dev), 0)}</b>.`;
      $('#mp-a').value = Math.round(S.a * 100); $('#mp-a-r').innerHTML = `<b>${fx.p(S.a, 0)}</b> = USD ${fx.m(F.m)} de ${fx.m(MF.cajaP)} · óptimo ${fx.p(OPT.a, 0)}`;
      $('#mp-h').value = Math.round(S.h * 100); $('#mp-h-r').innerHTML = `<b>${fx.p(S.h, 0)}</b> = USD ${fx.m(F.hf)} de ${fx.m(MF.Prest)} · óptimo ${fx.p(OPT.h, 0)}`;
      $('#mp-bon').value = (S.bon * 100).toFixed(1); $('#mp-bon-r').innerHTML = `<b>${fx.p(S.bon, 1)}</b> = ${fx.M(S.bon * D.negocio.ventas_insumos)} por año · hoy ${fx.p(MN.bon0, 1)} · meta ${fx.p(MN.meta, 1)}`;
      dd.value = Math.round(MN.insDias - S.dd); $('#mp-dd-r').innerHTML = `<b>${nf(MN.insDias - S.dd)} días</b> · hoy ${nf(MN.insDias)}${S.dd > 0 ? ` · libera ${fx.M(B0.U.ins.K - B.U.ins.K)} de capital` : ''}`;
      // flujogramas
      const A = flujoA(D, MF, F, OPT, S.dev, S); $('#mp-flA-w').innerHTML = A.html;
      const Bf = flujoB(D, MN, B, B0); $('#mp-flB-w').innerHTML = Bf.html;
      $('#mp-eq').innerHTML = ecuacion(D, MN, B, B0, S.abre);
      $$('#mp-eq .mp-abre').forEach(b => b.onclick = () => { S.abre = b.dataset.por || null; actualizar(false); });
      $('#mp-mr').innerHTML = mapaMR(D, MN, B, B0); tipSimple($('#mp-mr')); tipSimple($('#mp-eq'));
      pintarDrill(B);
      const dib = () => { const a = $('#mp-flA'), b = $('#mp-flB'); if (a) conectar(a, A.ar); if (b) conectar(b, Bf.ar); };
      dib(); interaccion($('#mp-flA')); interaccion($('#mp-flB'));
      window.removeEventListener('resize', window.__mpRes || (() => {})); window.__mpRes = () => { clearTimeout(tRes); tRes = setTimeout(dib, 120); }; window.addEventListener('resize', window.__mpRes);
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(dib);
      $('#mp-uni').innerHTML = matriz(D, MN, B, B0);
      $('#mp-leeA').innerHTML = leeA(D, MF, F, S);
      pintarEmpujes(F);
      $('#mp-leeB').innerHTML = leeB(D, MN, B, B0, BP);
      const T = B.T;
      $('#mp-h2B').textContent = T.roic >= MN.w ? `Con ${fx.p(S.bon, 1)} de bonificaciones el negocio rinde ${fx.p(T.roic, 1)} y paga su capital` : `El negocio rinde ${fx.p(T.roic, 1)}, debajo del costo de su capital: la estructura absorbe el margen y el capital está en crédito a clientes`;
      const roicT = T.roic + S.nr, eva = (roicT - MN.w) * T.K;
      $('#mp-h2C').textContent = eva >= 0 ? `${S.modo === 'prop' ? 'Con la propuesta' : 'Así'}, el ROIC llega a ${fx.p(roicT, 1)} y el EVA da ${fx.Ms(eva, 1)} por año` : `${S.modo === 'hoy' ? 'Hoy' : 'Así'}, el ROIC es ${fx.p(roicT, 1)} y el EVA da ${fx.Ms(eva, 1)} por año`;
      $('#mp-g6-t').textContent = `Del margen al EVA · puntos de ROIC, 12 meses a ${D.hoy.slice(0, 7)} · ${S.modo === 'hoy' ? 'hoy (medido)' : S.modo === 'prop' ? 'con la propuesta' : 'tu escenario'}`;
      $('#mp-leeC').innerHTML = `El negocio deja <b>${fx.p(T.roic, 2)}</b>${S.modo === 'hoy' ? '' : ` (hoy ${fx.p(B0.T.roic, 2)})`}. La macro ${S.nr < 0 ? 'resta' : 'suma'} <b>${fx.pp(S.nr, 2)}</b>${S.modo === 'hoy' ? ', casi todo por remedición de los pesos sin cubrir' : ' con la posición elegida (remedición esperada y rendimiento de la caja; tenencia, licuación y provisión quedan como en los 12 meses)'}. Contra el WACC de ${fx.p(MN.w, 2)}, el EVA es <b>USD ${fx.Ms(eva, 2)}</b> = (${fx.p(roicT, 2)} − ${fx.p(MN.w, 2)}) × ${fx.M(T.K, 1)}. Verde: lo que cambia contra hoy.`;
      { const Pp = palancasProp(S, OPT, MN), Bp = MN.calc(Pp.bon, Pp.dd), Fp = MF.fin(Pp.a, Pp.h), Hn2 = D.roic.hoy.causas_norep, nr2 = {};
        Object.keys(Hn2).forEach(c => nr2[c] = Hn2[c].musd); nr2['Remedición en pesos'] = Fp.remAnual; nr2['Intereses en pesos'] = Hn2['Intereses en pesos'].musd + Fp.cajaAnual;
        const rT = Bp.T.roic + Object.values(nr2).reduce((s2, v) => s2 + v, 0) * (1 - D.roic.t) / Bp.T.K;
        const calP = Pp.cal > 0 ? MC.armar(Pp, S.dev).cal : null, rT2 = rT - (calP ? calP.costo / 1e6 * (1 - D.roic.t) / Bp.T.K : 0);
        $('#mp-linea').innerHTML = lineaPropuestas(D, MF, MN, Pp, rT2, (rT2 - MN.w) * Bp.T.K, calP); }
      pintarCaja();
      if (conGraficos) cascada(D, MN, B, B0, S);
    }
    function pintarEmpujes(F) {
      const V = [...D.variables].sort((a, b) => b.aporte - a.aporte), mas = V[0], men = V[V.length - 1], un = unPunto(D, F), MM = D.modelo_macro || {};
      $('#mp-h2E').textContent = `${conArt(mas, true)} empuja el dólar ${nf(mas.aporte * 100, 1)} puntos hacia arriba y ${conArt(men)} lo frena ${nf(-men.aporte * 100, 1)}; a DESAB cada punto le cuesta ${usdTxt(un.usd, false)}`;
      $('#mp-bajE').textContent = `Las cifras son puntos de devaluación del peso a 3 meses contra un trimestre normal, no puntos de ROIC. Un trimestre normal (${perEnt(MM)}) trae ${fx.p(MM.base, 1)}; con las variables de hoy el modelo ve ${fx.p(MM.modelo_3m, 1)}. En DESAB, el punto de devaluación vale ${nf(un.roic * 100, 3)} pp de ROIC, porque tiene USD ${fx.m(un.expo)} en pesos sin cubrir.`;
      const box = $('#mp-emp'); box.innerHTML = empujes(D, F, S); tipSimple(box);
      box.querySelectorAll('[data-v]').forEach(g => { if (g.classList.contains('mp-emp')) return; g.onclick = () => {
        const d = box.querySelector(`details.mp-emp[data-v="${g.dataset.v}"]`); if (!d) return; d.open = true; d.scrollIntoView({ behavior: 'smooth', block: 'center' });
        d.classList.add('flash'); setTimeout(() => d.classList.remove('flash'), 1400); }; });
    }
    function cascada(D, MN, B, B0, S) {
      const G = window.G; if (!G) return;
      const T = B.T, K = T.K, t = MN.t, H = D.roic.hoy.causas_norep, pasos = [];
      MN.causas.forEach(c => { const v = T.c[c] * (1 - t) / K, v0 = B0.T.c[c] * (1 - t) / B0.T.K, ch = Math.abs(v - v0) > 1e-6;
        pasos.push({ n: CORTO[c] || c, v, color: ch ? VERDE : v < 0 ? NEG : AZUL2, tip: G.tTip(CORTO[c] || c, [['Antes de impuesto', fx.Ms(T.c[c])], ['Cuenta', nf(T.c[c], 2) + ' × (1 − ' + fx.p(t, 0) + ') ÷ ' + nf(K, 1) + ' = ' + fx.pp(v, 2)], ch ? ['Hoy', fx.pp(v0, 2)] : null].filter(Boolean)) }); });
      pasos.push({ n: 'Repetible', v: T.roic, total: true, color: AZUL });
      Object.keys(H).forEach(c => { const v = S.norep[c] * (1 - t) / K, ch = Math.abs(S.norep[c] - H[c].musd) > 1e-6;
        pasos.push({ n: CORTO[c] || c, v, color: ch ? VERDE : v < 0 ? NEG : AZUL2, tip: G.tTip(CORTO[c] || c, [['Antes de impuesto', fx.Ms(S.norep[c])], ['Cuenta', nf(S.norep[c], 2) + ' × (1 − ' + fx.p(t, 0) + ') ÷ ' + nf(K, 1) + ' = ' + fx.pp(v, 2)], ch ? ['Medido en 12 meses', fx.Ms(H[c].musd)] : null].filter(Boolean)) }); });
      const roicT = T.roic + S.nr;
      pasos.push({ n: 'ROIC', v: roicT, total: true, color: AZUL });
      pasos.push({ n: 'Costo del capital (WACC)', v: -MN.w, color: GRIS, tip: G.tTip('WACC', [['Costo efectivo del capital', fx.p(MN.w, 2)]]) });
      pasos.push({ n: 'ROIC − WACC', v: roicT - MN.w, total: true, color: roicT - MN.w >= 0 ? VERDE : NEG,
        tip: G.tTip('ROIC − WACC', [['Cuenta', fx.p(roicT, 2) + ' − ' + fx.p(MN.w, 2) + ' = ' + fx.pp(roicT - MN.w, 2)], ['EVA', fx.pp(roicT - MN.w, 2) + ' × USD ' + nf(K, 1) + ' M = USD ' + fx.Ms((roicT - MN.w) * K, 2)]]) });
      G.cascada('#mp-g6', pasos, { unidad: 'p', rot: 35 });
    }
    // eventos
    $$('#mp-modo button').forEach(b => b.onclick = () => {
      if (b.dataset.v === 'hoy') Object.assign(S, { a: 0, h: 0, bon: MN.bon0, dd: 0, cal: 0 });
      if (b.dataset.v === 'prop') Object.assign(S, { a: OPT.a, h: OPT.h, bon: MN.meta, dd: 0, cal: CAL_PROP });
      actualizar();
    });
    $$('#mp-chips .mp-chip').forEach(c => c.onclick = () => { S.dev = PRE[+c.dataset.i][1]; actualizar(false); });
    const desliz = (id, f) => { const e = $(id); e.oninput = () => { f(+e.value); actualizar(false); }; e.onchange = () => actualizar(true); };
    desliz('#mp-dev', v => S.dev = v / 100);
    desliz('#mp-a', v => S.a = v / 100);
    desliz('#mp-h', v => S.h = v / 100);
    desliz('#mp-bon', v => S.bon = v / 100);
    desliz('#mp-dd', v => S.dd = Math.max(0, MN.insDias - v));
    $$('#mp-cjv button').forEach(b => b.onclick = () => { S.cv = b.dataset.v; pintarCaja(); });
    $$('#mp-cal .mp-chip').forEach(b => b.onclick = () => { S.cal = +b.dataset.d; actualizar(false); });
    $('#mp-max').onclick = () => { S.a = OPT.a; S.h = OPT.h; actualizar(); };
    $('#mp-meta').onclick = () => { S.bon = MN.meta; actualizar(); };
    actualizar();
    graficos(D);
    $$('details.mp-det').forEach(d => d.addEventListener('toggle', () => { if (d.open) window.dispatchEvent(new Event('resize')); }));
  }

  function graficos(D) {
    const G = window.G; if (!G) return;
    const FU = [...D.fuentes].sort((a, b) => b.peso - a.peso);
    G.barras('#mp-g1', { cats: FU.map(f => FNOM[f.id] + ' · peso ' + fx.p(f.peso, 0)), series: [{ n: 'Devaluación a 3 meses', d: FU.map(f => f.dev3),
      colores: FU.map(f => f.id === 'modelo' ? AZUL2 : AZUL), tips: FU.map(f => G.tTip(FNOM[f.id], [['Devaluación a 3 meses', fx.p(f.dev3, 1)], ['Peso', fx.p(f.peso, 1)], ['Aporta a la combinación', fx.p(f.dev3, 1) + ' × ' + nf(f.peso, 3) + ' = ' + fx.p(f.dev3 * f.peso, 2)]])) }] },
      { unidad: 'p', horizontal: true, etiq: 220, medida: 'Devaluación a 3 meses', periodo: '' });
    const hg = D.al_horizonte.histograma, tot = hg.n.reduce((a, b) => a + b, 0);
    const cats = hg.n.map((_, i) => (hg.bordes[i] + hg.bordes[i + 1]) / 2);
    G.barras('#mp-g2', { cats: cats.map(v => fx.p(v, 0)), series: [{ n: 'Escenarios', d: hg.n, colores: cats.map(v => v > D.devaluacion.umbral_salto ? NEG : AZUL),
      tips: hg.n.map((n, i) => G.tTip('Devaluación entre ' + fx.p(hg.bordes[i]) + ' y ' + fx.p(hg.bordes[i + 1]), [['Escenarios', nf(n) + ' de ' + nf(tot)], ['Probabilidad', fx.p(n / tot)], ['Dólar', fx.tc(D.mercado.spot * (1 + hg.bordes[i])) + ' a ' + fx.tc(D.mercado.spot * (1 + hg.bordes[i + 1]))]])) }] },
      { unidad: 'n', medida: 'Escenarios (rojo oscuro: salto de más de ' + fx.p(D.devaluacion.umbral_salto, 0) + ')', periodo: '', ancho: 14 });
    const NOMA = { dolares_invertidos: 'USD invertidos', dolares_en_cuenta: 'USD en cuenta', pesos_plazo_fijo: '$ plazo fijo', dolar_sintetico: 'Dólar sintético', pesos_fci_dinero: '$ fondo de dinero', pesos_en_cuenta: '$ en cuenta' };
    const AL = D.alternativas;
    G.barras('#mp-g3', { cats: AL.map(a => NOMA[a.instrumento] || a.instrumento), series: [
      { n: 'Promedio', d: AL.map(a => a.esperado), colores: AL.map(a => a.esperado < 0 ? NEG : AZUL), tips: AL.map(a => G.tTip(NOMA[a.instrumento], [['Promedio de 20.000 escenarios', fx.p(a.esperado, 2)], ['Probabilidad de perder', fx.p(a.prob_perder_vs_cero, 0)]])) },
      { n: 'Peor 5 %', d: AL.map(a => a.cvar5), color: AZUL2, tips: AL.map(a => G.tTip(NOMA[a.instrumento], [['Promedio del peor 5 %', fx.p(a.cvar5, 1)]])) }] },
      { unidad: 'p', horizontal: true, etiq: 120, medida: 'Resultado en USD al horizonte', periodo: '' });
    const HP = D.historia_posicion || [];
    if (HP.length) G.barras('#mp-g4', { cats: HP.map(h => h.fecha.split('-').reverse().join('/')), series: [{ n: 'Posición neta en pesos', d: HP.map(h => h.pesos_neta / 1e6),
      colores: HP.map(h => h.pesos_neta > 0 ? NEG : AZUL), tips: HP.map(h => G.tTip(h.fecha, [['Posición neta en pesos', 'USD ' + fx.m(h.pesos_neta)], ['Lectura', h.pesos_neta > 0 ? 'larga en pesos: la suba del dólar resta' : 'corta en pesos: la suba del dólar suma']])) }] },
      { unidad: 'M', medida: 'Posición neta en pesos (rojo oscuro: larga; azul: corta)', periodo: '' });
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['modelo-posicion', 'Modelo de posición financiera', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Financiamiento y posición', [['modelo-posicion', 'Modelo de posición financiera']]]);
})();
