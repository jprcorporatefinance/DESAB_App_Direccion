/* Tablero de la Dirección · Glosario de escalas y Z″ único (revisión del Finance Council del 30/11/2026, punto 4).
   Tres escalas que comparten letras: valor (V-, Monte Carlo del EVA), crédito (PD de Merton) y Altman (BRE del Z″).
   Datos: GET /api/pentagono/glosario-escalas (glosario_escalas.py); si la ruta todavía no está (servidor sin reiniciar), la copia
   publicada /pentagono/web/glosario_escalas.json. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const VERDE = '#2B8A3E', NEG = '#9B2335', AMBAR = '#B07A1A', AZUL = '#1F4E79';
  const nf = (v, d = 2) => v == null || !isFinite(v) ? '–' : Number(v).toLocaleString('es-AR', { maximumFractionDigits: d, minimumFractionDigits: d });
  const P = (v, d = 1) => v == null || !isFinite(v) ? '–' : nf(v * 100, d) + ' %';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const EJ = e => 'EJ' + String(e).slice(2);
  const ZONA = { segura: VERDE, gris: AMBAR, 'crítica': NEG };

  function estilos() {
    if ($('#ge-est')) return;
    const s = document.createElement('style'); s.id = 'ge-est';
    s.textContent = `
.ge{max-width:1120px}
.ge-kick{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.09em;color:var(--tinta2);display:flex;align-items:center;gap:8px;margin:0 0 6px}
.ge-kick i{display:inline-block;width:22px;height:9px;background:var(--roja)}
.ge h1{font:400 42px/1.08 var(--serif);letter-spacing:-.02em;margin:4px 0 10px;max-width:1040px}
.ge .baj{font:italic 19px/1.45 var(--serif);color:var(--tinta2);margin:0 0 8px;max-width:940px}
.ge .firma{font:600 11.5px var(--sans);color:var(--gris);text-transform:uppercase;letter-spacing:.07em;margin:6px 0 18px}
.ge-sec{border-top:2px solid var(--tinta);margin-top:40px;padding-top:8px}
.ge-sec h2{font:400 28px/1.18 var(--serif);margin:4px 0 6px;max-width:1040px}
.ge-p{font:16px/1.6 var(--serif);max-width:880px;margin:8px 0}
.ge-cifras{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--tinta);border-bottom:1px solid var(--grilla);margin:14px 0 18px}
.ge-cifra{padding:12px 16px 12px 0}.ge-cifra+.ge-cifra{padding-left:16px;border-left:1px solid var(--grilla)}
.ge-cifra .n{font:600 11px var(--sans);text-transform:uppercase;letter-spacing:.07em;color:var(--gris)}
.ge-cifra .v{font:400 32px/1.15 var(--serif);margin:4px 0}.ge-cifra .d{font-size:12.5px;color:var(--tinta2)}
.ge-tres{display:grid;grid-template-columns:repeat(3,1fr);gap:0 24px;margin-top:10px}
.ge-esc{border-top:1px solid var(--tinta);padding-top:8px}
.ge-esc h3{font:400 22px/1.2 var(--serif);margin:2px 0 4px}
.ge-esc .q{font:italic 15px/1.45 var(--serif);color:var(--tinta2);margin:0 0 8px}
.ge-esc .l{font:600 10.5px var(--sans);text-transform:uppercase;letter-spacing:.08em;color:var(--gris);margin:10px 0 2px}
.ge-esc p{font:14px/1.5 var(--serif);margin:0}
.ge-t{border-collapse:collapse;width:100%;font:13px var(--sans);margin-top:8px}
.ge-t th{font:600 10.5px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:var(--gris);text-align:left;border-bottom:1px solid var(--tinta);padding:4px 6px}
.ge-t td{border-bottom:1px solid var(--grilla);padding:4px 6px;font-variant-numeric:tabular-nums}
.ge-t td.r,.ge-t th.r{text-align:right}
.ge-t tr.hoy td{background:#EEF3F8;font-weight:700}
.ge-regla{font:17px/1.5 var(--serif);border-left:3px solid var(--roja);padding:6px 0 6px 14px;margin:14px 0;max-width:900px}
.ge-ok{color:${VERDE};font-weight:700}.ge-no{color:${NEG};font-weight:700}
.ge-fuente{font:12px/1.5 var(--sans);color:var(--gris);margin-top:8px;max-width:1000px}
@media(max-width:900px){.ge-tres{grid-template-columns:1fr}.ge-cifras{grid-template-columns:1fr 1fr}.ge h1{font-size:30px}}`;
    document.head.appendChild(s);
  }

  async function datos(ctx) {
    try { return await ctx.api('/api/pentagono/glosario-escalas'); }
    catch (e) { const r = await fetch('/pentagono/web/glosario_escalas.json', { cache: 'no-store' }); if (!r.ok) throw e; return r.json(); }
  }

  function tablaCortes(e) {
    const g = (e.hoy || {}).grado;
    if (e.id === 'valor') return `<table class="ge-t"><tr><th>Grado</th><th>Regla (DEZ, desvíos)</th></tr>${e.cortes.map(c => `<tr class="${c.grado === g ? 'hoy' : ''}"><td>${esc(c.grado)}</td><td>${esc(c.regla)}</td></tr>`).join('')}</table>`;
    if (e.id === 'merton') return `<table class="ge-t"><tr><th>Grado</th><th class="r">PD a 1 año hasta</th></tr>${e.cortes.map(c => `<tr class="${c.grado === g ? 'hoy' : ''}"><td>${esc(c.grado)}</td><td class="r">${c.pd_hasta == null ? 'más' : P(c.pd_hasta, 2)}</td></tr>`).join('')}</table>`;
    return `<table class="ge-t"><tr><th>Grado (BRE)</th><th class="r">Mediana de Z″</th></tr>${e.cortes.map(c => `<tr class="${c.grado === g ? 'hoy' : ''}"><td>${esc(c.grado)}</td><td class="r">${nf(c.z_mediana)}</td></tr>`).join('')}</table>`;
  }

  async function vista(app, ctx) {
    estilos();
    app.innerHTML = '<div class="cargando">Leyendo las tres escalas y el control del Z″…</div>';
    let G;
    try { G = await datos(ctx); } catch (e) { app.innerHTML = `<div class="aviso">No se pudo leer el glosario: ${esc(e.message || e)}</div>`; return; }
    const E = {}; G.escalas.forEach(x => E[x.id] = x);
    const v = E.valor.hoy || {}, m = E.merton.hoy || {}, b = E.bre.hoy || {};
    const A = G.altman || {}, C = G.control_z2 || {};
    const ejs = Object.keys(C.referencia || {});
    app.innerHTML = `<div class="ge">
      <div class="ge-kick"><i></i>6 · Gobierno · Control de calidad · Glosario de escalas</div>
      <h1>Tres escalas, tres preguntas: hoy DESAB es ${esc(v.grado)} en valor, ${esc(m.grado)} en crédito (Merton agro) y ${esc(b.grado)} en Altman</h1>
      <p class="baj">Las tres usan letras parecidas y no miden lo mismo. La escala de valor pregunta si se crea valor; la de Merton, si se puede pagar; la de Altman, si el balance se parece al de las empresas que quebraron. Por eso una letra nunca va sola.</p>
      <div class="firma">Equipo JPR · glosario v${esc(G.version)} · ${esc(new Date(G.generado).toLocaleString('es-AR'))} · ${esc(A.etiqueta || '')}</div>
      <div class="ge-cifras">
        <div class="ge-cifra"><div class="n">Valor · Monte Carlo</div><div class="v">${esc(v.grado)}</div><div class="d">spread esperado a ${nf(v.valor)} desvíos del cero; P(EVA&lt;0) ${P((v.extra || {})['P(EVA<0)'])}</div></div>
        <div class="ge-cifra"><div class="n">Crédito · Merton agro</div><div class="v">${esc(m.grado)}</div><div class="d">PD a un año ${P(m.valor, 2)}; lente bancaria ${esc((m.extra || {})['Merton bancario'])}</div></div>
        <div class="ge-cifra"><div class="n">Altman · BRE</div><div class="v">${esc(b.grado)}</div><div class="d">Z″ ${esc(b.unidad)} ${nf(b.valor)}, zona <b style="color:${ZONA[b.zona] || 'inherit'}">${esc(b.zona)}</b></div></div>
        <div class="ge-cifra"><div class="n">Z″ en todas las salidas</div><div class="v" style="color:${C.ok ? VERDE : NEG}">${C.ok ? 'iguales' : 'distintos'}</div><div class="d">${(C.salidas || []).length} salidas, ${ejs.map(EJ).join('–') || 's/d'}; diferencia máxima ${nf(C.dif_max, 6)}</div></div>
      </div>
      <p class="ge-regla"><b>Regla de escritura.</b> ${esc(G.regla)}${(G.choques_de_letras_hoy || []).length ? ` Hoy importa: ${esc(G.choques_de_letras_hoy.join('; '))}.` : ''}</p>

      <div class="ge-sec"><h2>Qué mide cada escala y dónde está DESAB</h2>
        <div class="ge-tres">${G.escalas.map(e => `<div class="ge-esc">
          <h3>${esc(e.nombre)}</h3><p class="q">${esc(e.pregunta)}</p>
          <div class="l">Se escribe</div><p>«${esc(e.escribir_como)}»</p>
          <div class="l">Mide</div><p>${esc(e.mide)}</p>
          <div class="l">No mide</div><p>${esc(e.no_mide)}</p>
          ${tablaCortes(e)}
          ${e.zonas ? `<div class="l">Zonas del Z″ (con constante)</div><p>segura ${esc(e.zonas.segura)} · gris ${esc(e.zonas.gris)} · crítica ${esc(e.zonas.critica)}. Sin la constante los cortes son ${nf(e.zonas.sin_constante.segura)} y ${nf(e.zonas.sin_constante.critica)}: nunca se mezclan.</p>` : ''}
          <div class="ge-fuente">Código: ${esc(e.modulo)} · ${esc(e.fuente)}<br>Hoy: ${esc((e.hoy || {}).fuente || '')}</div></div>`).join('')}</div>
        ${(G.verificacion_cortes || []).length ? `<p class="ge-p ge-no">Cortes del glosario distintos del código: ${esc(G.verificacion_cortes.join('; '))}</p>` : '<p class="ge-fuente">Los cortes de esta página se comparan con los del código cada vez que se regenera: hoy son iguales.</p>'}
      </div>

      <div class="ge-sec"><h2>Un solo Z″: la misma fórmula, el mismo balance y el mismo EBIT en todas las pantallas</h2>
        <p class="ge-p">Antes convivían ocho cálculos que daban entre 4,52 y 5,14 para EJ26: tres EBIT distintos y dos definiciones del capital de trabajo. Desde ${esc(A.etiqueta || '')} todos los módulos llaman a <i>altman.py</i>. El capital de trabajo es el activo corriente del plan de cuentas (1.1) menos el pasivo: bienes de uso, inversiones (1.2.05) y créditos no corrientes (1.2.06) quedan afuera, como pide Altman.</p>
        <p class="ge-fuente">${esc(A.formula || '')}</p>
        <table class="ge-t" style="margin-top:12px"><tr><th>Salida</th>${ejs.map(e => `<th class="r">${EJ(e)}</th>`).join('')}<th class="r">Diferencia</th><th>Estado</th></tr>
          <tr style="font-weight:700"><td>altman.py (cálculo de referencia)</td>${ejs.map(e => `<td class="r">${nf(C.referencia[e], 4)}</td>`).join('')}<td></td><td></td></tr>
          ${(C.salidas || []).map(s => `<tr title="${esc(s.origen)}"><td>${esc(s.salida)}</td>${ejs.map(e => `<td class="r">${s.valores[e] == null ? '' : nf(s.valores[e], s.decimales == null ? 4 : Math.min(s.decimales, 4))}</td>`).join('')}<td class="r">${nf(Math.max(0, ...Object.values(s.dif || {})), 6)}</td><td class="${s.ok ? 'ge-ok' : 'ge-no'}">${s.ok ? 'igual' : 'distinto'}</td></tr>`).join('')}
        </table>
        <p class="ge-fuente">Diferencia 0 a la precisión publicada: las salidas sin redondeo deben coincidir hasta el sexto decimal; el Trilema publica dos decimales y se compara con el cálculo redondeado. El control corre en el verificador de cifras (regla M15). Pasá el cursor por cada fila para ver de dónde sale.</p>
      </div>
    </div>`;
  }

  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['glosario-escalas', 'Glosario de escalas y Z″ único', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-gobierno', 'Control de calidad', [['glosario-escalas', 'Glosario de escalas (V-, Merton, BRE)']]]);
})();
