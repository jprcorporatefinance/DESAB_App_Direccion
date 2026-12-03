/* Tablero de la Dirección · Proceso de cierre contable e impositivo (la app DESAB_cierre dentro del Pentágono)
   La app de cierre se sirve por el proxy de la plataforma (/cierre-app/, módulo cierre_app/): un solo ingreso, la clave de la
   app de cierre queda en el servidor. La app se ve en un iframe con ?embed=1 y trae su propio menú (Hoy · Cierre contable ·
   Cierre impositivo, desde el 03/12/2026): acá sólo quedan tres accesos (el proceso, el calendario de vencimientos y los
   estados RT 54). Las rutas #/proceso-<pestaña> siguen valiendo: abren esa herramienta dentro de la pantalla nueva.

   Uso desde app.js:
     window.CA.RUTAS  → [[id, título, pestaña], …]   (rutas para el menú: #/<id>)
     window.CA.vista(app, ctx, pestaña)                (ctx opcional: { S } del tablero, para el mes elegido)            */
(function () {
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const PREF = '/cierre-app';

  // pestañas del proceso: [pestaña de la app de cierre, título, grupo]; «eecc» es la página de estados RT 54 de la app
  const PESTANAS = [
    ['tar', 'Esquema y tareas', 'Proceso'], ['pos', 'Posiciones a pagar', 'Proceso'], ['dif', 'Diferencias y qué hacer', 'Proceso'],
    ['ctl', 'Controles cruzados', 'Proceso'], ['con', 'Consistencia contable', 'Proceso'], ['asi', 'Asientos propuestos', 'Proceso'],
    ['dev', 'Devengamientos', 'Proceso'], ['arc', 'Presentaciones', 'Proceso'],
    ['iibb', 'IIBB', 'Impuestos'], ['age', 'Agentes de retención', 'Impuestos'], ['iva', 'IVA', 'Impuestos'], ['gan', 'Ganancias', 'Impuestos'],
    ['sel', 'Sellos', 'Impuestos'], ['prov', 'Impuestos provinciales', 'Impuestos'], ['ded', 'Deducciones ARCA', 'Impuestos'], ['bas', 'Bases y drill-down', 'Impuestos'],
    ['eecc', 'Estados RT 54 · serie', 'Estados']
  ];
  const idDe = p => p === 'tar' ? 'proceso' : 'proceso-' + p;
  const RUTAS = PESTANAS.map(([p, t]) => [idDe(p), t === 'Esquema y tareas' ? 'Proceso de cierre' : 'Cierre · ' + t, p]);
  const deId = id => (PESTANAS.find(x => idDe(x[0]) === id) || PESTANAS[0])[0];

  const CSS = `
.ca-menu{display:flex;flex-wrap:wrap;align-items:flex-end;gap:0;border-bottom:1px solid var(--tinta,#121212);margin:6px 0 0}
.ca-menu .gr{font-size:10.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--gris,#666);padding:0 10px 9px 0}
.ca-menu .sep{flex:0 0 1px;height:22px;background:var(--regla,#d6d6d6);margin:0 14px 7px}
.ca-menu a{font-size:13.5px;color:var(--tinta2,#333);padding:7px 10px 8px;border-bottom:3px solid transparent;margin-bottom:-1px;text-decoration:none!important;white-space:nowrap}
.ca-menu a:hover{color:var(--tinta,#121212)}
.ca-menu a.act{color:var(--tinta,#121212);border-bottom-color:var(--tinta,#121212);font-weight:600}
.ca-menu a.cruce{color:var(--c1,#006BA2)}
.ca-marco{display:block;width:100%;border:0;height:max(680px,calc(100vh - 56px));margin:0;background:#fff}
.ca-pie{display:flex;flex-wrap:wrap;gap:6px 18px;justify-content:space-between;font-size:11.5px;color:var(--gris,#666);border-top:1px solid var(--regla,#d6d6d6);padding:8px 0 0;margin-top:4px}
.ca-aviso{border-top:1px solid var(--tinta,#121212);border-bottom:1px solid var(--tinta,#121212);padding:12px 0;margin:18px 0;font-family:var(--serif,Georgia,serif);font-size:16px;line-height:1.55;max-width:860px}
.ca-aviso code{font-family:var(--mono,monospace);font-size:12.5px;color:var(--tinta2,#333)}
@media (max-width:700px){.ca-menu .sep{display:none}.ca-menu .gr{width:100%;padding:8px 0 2px}.ca-menu a{padding:6px 8px}}`;
  function estilo() {
    if (document.getElementById('ca-estilo')) return;
    const s = document.createElement('style'); s.id = 'ca-estilo'; s.textContent = CSS; document.head.appendChild(s);
  }

  // titular que afirma: el estado del último mes corrido según el tablero (S.cierre), si está a mano
  function titular(ctx) {
    const C = ctx && ctx.S && ctx.S.cierre, meses = ((C && C.meses) || []).filter(m => m.resumen && m.resumen.controles);
    const m = meses.length ? meses[meses.length - 1] : null;
    if (!m) return ['Cada impuesto se controla contra Clarion antes de cerrar el mes',
      'Los pasos van en el orden de sus dependencias: valuación, agente de retención, IVA, IIBB y tasas, y recién después el cierre y los estados RT 54.'];
    const r = m.resumen, mes = (window.G && G.F && G.F.mesL) ? G.F.mesL(m.mes) : m.mes;
    const tit = r.alertas ? `El cierre de ${mes} tiene ${r.alertas} ${r.alertas === 1 ? 'paso' : 'pasos'} con alerta por resolver`
      : `El cierre de ${mes} cuadra en ${r.controles_ok} de ${r.controles} controles cruzados`;
    return [tit, `Última corrida de la app de cierre: ${r.ok} de ${r.pasos} pasos sin observaciones, ${r.asientos || 0} asientos propuestos para cargar en Clarion y ${r.archivos || 0} archivos para ARCA, ARBA, API y COMARB (${mes}).`];
  }

  // accesos del sub-menú: el resto de las herramientas se abre desde las estaciones de la app
  const ACCESOS = [['tar', 'Cierre del mes'], ['eecc', 'Estados RT 54 · serie']];
  const grupo = p => p === 'eecc' ? 'eecc' : 'tar';
  function menu(act) {
    let h = '<span class="gr">App de cierre</span>';
    ACCESOS.forEach(([p, t]) => { h += `<a href="#/${idDe(p)}" data-p="${p}" class="${p === grupo(act) ? 'act' : ''}">${esc(t)}</a>`; });
    return h + '<span class="sep"></span><span class="gr">Tablero</span><a class="cruce" href="#/cierre">Estado del cierre por mes</a><a class="cruce" href="#/eecc">Estados RT 54 · mes, trimestre, ejercicio</a>';
  }

  const src = (p, mes) => p === 'eecc' ? `${PREF}/eecc?embed=1` : `${PREF}/?embed=1${mes ? '&mes=' + encodeURIComponent(mes) : ''}#${p}`;

  // el iframe avisa qué pestaña quedó abierta (p. ej. una tarea que lleva a «Deducciones ARCA»): se marca en el sub-menú y en la URL
  let marcar = null;
  window.addEventListener('message', e => {
    if (e.origin !== location.origin || !e.data || !e.data.cierreApp || !marcar) return;
    marcar(e.data.cierreApp.tab, true);
  });

  async function vista(app, ctx, pestana) {
    estilo();
    const p = PESTANAS.some(x => x[0] === pestana) ? pestana : deId(pestana || '');
    const [tit, baj] = titular(ctx);
    app.innerHTML = `<div class="sobre" title="${esc(tit + '. ' + baj)}">Cierre &amp; RT 54 · proceso contable e impositivo</div>
      <nav class="ca-menu" id="ca-menu" aria-label="Pestañas del proceso de cierre">${menu(p)}</nav><div id="ca-cuerpo"><div class="cargando">Abriendo la app de cierre…</div></div>`;
    const cuerpo = app.querySelector('#ca-cuerpo');
    let salud = null;
    try { salud = await fetch('/api/cierre/app-salud', { credentials: 'same-origin' }).then(r => r.json()); } catch (e) { salud = { corre: false, aviso: 'No se pudo consultar la app de cierre: ' + e.message }; }
    if (salud && salud.ok === false) { cuerpo.innerHTML = `<div class="ca-aviso">${esc(salud.error || 'Tu usuario no tiene acceso al cierre contable.')}</div>`; return; }
    if (!salud || !salud.corre) {
      cuerpo.innerHTML = `<div class="ca-aviso"><b>La app de cierre no está corriendo.</b> ${esc((salud && salud.aviso) || '')}<br><code>${esc((salud && salud.url) || '')}</code></div>
        <p class="lead">Mientras tanto, el estado de los cierres ya corridos sigue en <a href="#/cierre">Estado del cierre por mes</a>. Los estados RT 54 también se calculan en la app de cierre: vuelven cuando esté corriendo.</p>`;
      return;
    }
    const mes = ctx && ctx.mes;   // sólo si el tablero lo pide explícitamente; si no, la app propone el último mes a cerrar
    let actual = p;
    cuerpo.innerHTML = `<iframe class="ca-marco" id="ca-marco" title="Proceso de cierre contable e impositivo" src="${src(p, mes)}"></iframe>
      <div class="ca-pie"><span>Fuente: app de cierre contable e impositivo sobre la réplica de Clarion (sólo lectura). Los asientos son propuestas: se cargan a mano en Clarion.</span><a href="${PREF}/${p === 'eecc' ? 'eecc' : '#' + p}" target="_blank" rel="noopener">Abrir en pantalla completa</a></div>`;
    const marco = cuerpo.querySelector('#ca-marco'), pie = cuerpo.querySelector('.ca-pie a');
    // el iframe ocupa la pantalla debajo de la cabecera fija del tablero (la app de cierre tiene su propio scroll y su panel lateral)
    const alto = () => { if (!document.body.contains(marco)) return window.removeEventListener('resize', alto);
      const mh = document.querySelector('.masthead'), top = mh && getComputedStyle(mh).position === 'sticky' ? mh.offsetHeight : 0;
      marco.style.height = Math.max(560, window.innerHeight - top - 34) + 'px'; };
    alto(); window.addEventListener('resize', alto);
    marcar = (q, desdeHijo) => {
      if (!document.body.contains(marco) || !PESTANAS.some(x => x[0] === q)) return;
      actual = q;
      app.querySelectorAll('#ca-menu a[data-p]').forEach(a => a.classList.toggle('act', a.dataset.p === grupo(q)));
      pie.href = q === 'eecc' ? `${PREF}/eecc` : `${PREF}/#${q}`;
      try { history.replaceState(null, '', '#/' + idDe(q)); } catch (e) { }
    };
    // cambiar de pestaña dentro de la app de cierre = cambiar el #hash del iframe (no se recarga); «eecc» es otra página
    app.querySelector('#ca-menu').addEventListener('click', e => {
      const a = e.target.closest('a[data-p]'); if (!a) return;
      const q = a.dataset.p; e.preventDefault();
      const otraPag = (q === 'eecc') !== (actual === 'eecc');
      if (otraPag) marco.src = src(q, mes);
      else if (q !== 'eecc') { try { marco.contentWindow.location.hash = q; } catch (x) { marco.src = src(q, mes); } }
      marcar(q);
    });
  }

  window.CA = { RUTAS, PESTANAS, vista, idDe };
})();
