/* Tablero de la Dirección · El Pentágono del Valor: la presentación para el Directorio (pentagono/) dentro de la plataforma. */
"use strict";
(function () {
  const { el } = UI;
  UI.vista({ id: "pentagono", grupo: "Dirección y gobierno", modulo: "pentagono", titulo: "Tablero de la Dirección · Pentágono del Valor", icono: "doc",
    sub: "Cierre del mes, pentágono, ROIC repetible, presupuesto, caja, RT 54, bienes de uso y organización: del total al comprobante",
    render: async root => {
      root.append(el(`<div style="display:grid;gap:8px"><div class="nota" style="font-size:12.5px;color:var(--text-2)">Presentación para el Directorio. <a href="/pentagono/" target="_blank" rel="noopener">Abrir en una pestaña nueva (recomendado)</a></div>
        <iframe src="/pentagono/" title="Tablero de la Dirección" style="width:100%;height:calc(100vh - 150px);min-height:640px;border:1px solid var(--line);border-radius:12px;background:#fff"></iframe></div>`));
    } });
})();
