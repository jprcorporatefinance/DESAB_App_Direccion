/* Comercial: Clientes (cartera y Pareto, ficha, costos, Nosis) y Cotizador, con el mismo ingreso de la plataforma.
   El vendedor (usuario con número de vendedor) ve sólo el cotizador con su cartera. */
"use strict";
(function () {
  const { el } = UI;
  // dentro del Tablero (html.embed) la subaplicación va sin cabecera ni recuadro, con la gramática del Tablero y a su altura (01/12/2026)
  const EMB = document.documentElement.classList.contains("embed");
  const marco = (src, titulo, nota) => root => {
    const s = EMB ? src + "?embed=1" : src;
    const est = EMB ? "width:100%;height:900px;border:0;display:block;background:#FFFFFF"
                    : "width:100%;height:calc(100vh - 150px);min-height:640px;border:1px solid var(--line);border-radius:12px;background:var(--surface)";
    root.append(el(`<div style="display:grid;gap:8px"><div class="nota" style="font-size:12.5px;color:var(--text-2)">${nota} <a href="${src}" target="_blank" rel="noopener">Abrir en una pestaña nueva</a></div>
      <iframe class="subapp" src="${s}" title="${titulo}" style="${est}"></iframe></div>`));
  };
  const vendedor = !!(UI.yo && UI.yo.vendedor);
  UI.vista({ id: "cotizador", grupo: "Comercial", modulo: "cotizador", titulo: "Cotizador", icono: "etiqueta",
    sub: vendedor ? "Tu cartera, precios por componente y presupuestos con código" : "Precio por componentes, descuento máximo por plazo y presupuesto numerado",
    render: async root => marco("/cotizador/", "Cotizador", vendedor ? "Ves sólo los clientes de tu cartera y tus presupuestos." : "Elegí un vendedor para ver su cartera, o cotizá a cualquier cliente.")(root) });
  if (!vendedor) UI.vista({ id: "clientes", grupo: "Comercial", modulo: "clientes", titulo: "Clientes", icono: "gente",
    sub: "Cartera y Pareto por EVA, ficha integral, costos y precios, Nosis",
    render: async root => marco("/clientes/", "Clientes", "Los análisis se renuevan con «Actualizar todo» (o con «fresco» en cada pantalla).")(root) });
})();
