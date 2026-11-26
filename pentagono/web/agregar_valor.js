/* Tablero de la Dirección · «Cómo DESAB agrega valor» dentro de la app (26/11/2026).
   La página es static/presentacion/agregar_valor.html (plan_valor/agregar_valor.py la arma y la cadena del Pentágono la regenera):
   ocho palancas con su razonamiento y riesgo, presupuesto EJ27 resaltado, cash flow base → propuesta, puente de valor, lo real y
   el detalle hasta cada factura. Registro: window.RUTAS_EXTRA y window.MENU_EXTRA (grupo 4 · Qué prescribimos). */
(function () {
  const RUTA = '/static/presentacion/agregar_valor.html';
  function vista(app, ctx) {
    app.innerHTML = `
      <div class="kicker">4 · Qué prescribimos · Plan de valor</div>
      <h1>Cómo DESAB agrega valor</h1>
      <p class="baj">Las ocho palancas con su acción, su razonamiento y su riesgo; dónde tocan el presupuesto EJ27; el cash flow que compone la diferencia entre seguir así y la propuesta; el puente de valor; lo real y cada operación que lo justifica.</p>
      <p class="nota"><a href="${RUTA}" target="_blank" rel="noopener"><b>Abrir en pantalla completa ↗</b></a> · <a href="#/plan-presupuesto">Presupuesto EJ27 contra real</a> · <a href="#/plan-caja">Caja multiescala</a> · <a href="#/plan-eva">Causas del ROIC y EVA</a></p>
      <iframe id="av-if" src="${RUTA}?v=${Date.now()}" title="Cómo DESAB agrega valor" style="width:100%;height:calc(100vh - 230px);min-height:640px;border:1px solid #D9D5CE;background:#fff"></iframe>`;
  }
  (window.RUTAS_EXTRA = window.RUTAS_EXTRA || []).push(['agregar-valor', 'Cómo DESAB agrega valor', (app, ctx) => vista(app, ctx)]);
  (window.MENU_EXTRA = window.MENU_EXTRA || []).push(['g-prescribimos', 'Plan de valor', [['agregar-valor', 'Cómo DESAB agrega valor']]]);
})();
