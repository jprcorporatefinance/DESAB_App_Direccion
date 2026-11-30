/* Estados financieros y Tablero Dirección: la página completa (resultados, flujos, patrimonio, ROIC y la réplica del
   tablero que Desab lleva a la Dirección) dentro de la plataforma, con el mismo ingreso. */
"use strict";
(function () {
  const { el } = UI;
  UI.vista({ id: "estados", grupo: "Estados financieros", modulo: "estados", titulo: "Estados y Tablero Dirección", icono: "doc",
    sub: "Resultados, flujos, patrimonio, ROIC y el tablero de Dirección mes a mes desde 2010",
    render: async root => {
      root.append(el(`<div style="display:grid;gap:8px"><div class="nota" style="font-size:12.5px;color:var(--text-2)">La pestaña «Tablero Dirección» replica el panel que Desab lleva a la Dirección. Los datos se renuevan con «Actualizar todo». <a href="/estados/" target="_blank" rel="noopener">Abrir en una pestaña nueva</a></div>
        <iframe src="/estados/${document.documentElement.classList.contains('embed') ? '?embed=1' : ''}" title="Estados financieros y Tablero Dirección" style="width:100%;height:calc(100vh - 150px);min-height:640px;border:1px solid var(--line);border-radius:12px;background:var(--surface)"></iframe></div>`));
    } });
})();
