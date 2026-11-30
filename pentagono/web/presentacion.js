/* Tablero de la Dirección · la presentación «Situación y propuesta» dentro de la app (26/11/2026).
   Así la Dirección tiene una sola dirección para todo: entra al Tablero y desde el menú Síntesis abre la presentación.
   La presentación es static/presentacion/situacion_propuesta.html (lee las cifras en vivo de la app).
   Registro: window.RUTAS_EXTRA y window.MENU_EXTRA. */
(function () {
  const RUTA = '/static/presentacion/situacion_propuesta.html';
  function vista(app, ctx) {
    app.innerHTML = `
      <div class="kicker">Síntesis · la presentación</div>
      <h1>Situación y propuesta</h1>
      <p class="baj">La presentación a la Dirección, con las cifras en vivo de la app: situación, estados contables y cinco miradas, propuesta, presupuesto y caja, y cómo se sigue. Flechas para avanzar; F para pantalla completa.</p>
      <p class="nota"><a href="${RUTA}" target="_blank" rel="noopener"><b>Abrir en pantalla completa ↗</b></a></p>
      <iframe src="${RUTA}" title="Situación y propuesta" style="width:100%;height:calc(100vh - 230px);min-height:560px;border:1px solid #D9D5CE;background:#fff" allowfullscreen></iframe>`;
  }
  function vista2(app) {
    const R2 = '/static/presentacion/plataforma.html';
    app.innerHTML = `
      <div class="kicker">Síntesis · la plataforma</div>
      <h1>La plataforma de la Dirección</h1>
      <p class="baj">Qué es, cómo está organizada y los resultados concretos que encontró, con un botón para ir a cada pantalla.</p>
      <p class="nota"><a href="${R2}" target="_blank" rel="noopener"><b>Abrir en pantalla completa ↗</b></a></p>
      <iframe src="${R2}" title="La plataforma de la Dirección" style="width:100%;height:calc(100vh - 230px);min-height:560px;border:1px solid #D9D5CE;background:#fff" allowfullscreen></iframe>`;
  }
  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['presentacion', 'Presentación a la Dirección', (app, ctx) => vista(app, ctx)],
    ['plataforma', 'La plataforma de la Dirección', app => vista2(app)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['', 'La tesis', [['plataforma', 'La plataforma: qué es y qué encontró'], ['presentacion', 'Presentación: situación y propuesta']]]);
})();
