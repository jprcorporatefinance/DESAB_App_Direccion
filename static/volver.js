/* Ida y vuelta entre la app y la presentación a la Dirección en cuatro etapas (static/presentacion/etapas.html).
   Si se llegó a la app desde una lámina, un botón flotante vuelve a esa misma lámina; si no, las pantallas que tienen
   lámina muestran «Ver en la presentación». La presentación anterior (directorio.html) usa el mismo mecanismo de vuelta. */
"use strict";
(function () {
  const PRES = "/static/presentacion/etapas.html";
  const LAMINA = { direccion: "herramienta", consultoria: "encargo", estados: "foto", "costo-kardex": "foto", "cierre-puente": "foto", "cierre-estados": "foto",
    rentabilidad: "historia", "rentabilidad-unidades": "capital", "mercado-mapa": "mapa", clientes: "mapa", vendedores: "mapa", "vendedor-ficha": "mapa", "zonas-comerciales": "mapa",
    causas: "causas", "camino-wacc": "palancas", "punto-equilibrio": "eva-cero", "punto-equilibrio": "estructura", "informe-personal": "estructura", equilibrio: "fragil", "bancos-posicion": "fragil",
    "granos/canje": "plazo", cotizador: "plazo", "teso-proyeccion": "modelos", "presupuesto/riesgo": "montecarlo", "valuacion-apv": "riesgopais", "mercado-indicadores": "riesgopais",
    "valuacion-cfroi": "valor", agentes: "ruta", "org-presupuesto": "ruta", "org-autorizaciones": "ruta",
    presupuesto: "presupuesto", "presupuesto/supuestos": "presupuesto", "presupuesto/pyg": "presupuesto", "presupuesto/reglas": "decisiones", "presupuesto/versiones": "ciclo",
    "teso-posicion": "caja", "teso-directo": "caja", "teso-cfo": "caja", "teso-planificador": "caja",
    metas: "metas", "teso-metas": "metas", control: "metas", reporting: "ciclo" };
  // colores de la identidad JPR (verde bosque y bronce), iguales en tema claro y oscuro
  const css = `#pres-volver{position:fixed;right:18px;bottom:18px;z-index:9000;display:flex;align-items:stretch;border-radius:3px;overflow:hidden;
    box-shadow:0 10px 28px rgba(13,50,41,.28);font:600 13.5px/1.2 "Source Serif 4",Georgia,serif}
    #pres-volver a,#pres-volver button{border:0;background:#14463A;color:#FBF9F4;padding:11px 16px;text-decoration:none;cursor:pointer;display:flex;align-items:center;gap:10px}
    #pres-volver a:hover{background:#1F6A54}#pres-volver button{padding:11px 12px;border-left:1px solid rgba(251,249,244,.18)}
    #pres-volver b{font:500 11px/1 "IBM Plex Mono",ui-monospace,monospace;color:#C79A5E;letter-spacing:.06em}
    #pres-volver.sec a{background:#FBF9F4;color:#14463A;border:1px solid #14463A}#pres-volver.sec a:hover{background:#D9E5DE}#pres-volver.sec b{color:#9A6E3A}
    #pres-volver small{display:block;font-weight:400;opacity:.78;font-size:11.5px;margin-top:3px}`;
  const st = document.createElement("style"); st.textContent = css; document.head.append(st);
  function pintar() {
    document.getElementById("pres-volver")?.remove();
    let v = null;
    try { v = JSON.parse(sessionStorage.getItem("desab_volver_presentacion") || "null"); } catch (_) { }
    const vista = location.hash.slice(2);
    const d = document.createElement("div"); d.id = "pres-volver";
    if (v && v.url) {
      d.innerHTML = `<a href="${v.url}"><b>◀</b><span>Volver a la presentación<small>${(v.titulo || "").replace(/[<>&]/g, "")}</small></span></a><button title="Ocultar">✕</button>`;
      d.querySelector("button").onclick = () => { try { sessionStorage.removeItem("desab_volver_presentacion"); } catch (_) { } d.remove(); };
    } else if (LAMINA[vista]) {
      d.className = "sec";
      d.innerHTML = `<a href="${PRES}#${LAMINA[vista]}" title="Abrir la lámina de la presentación a la Dirección que usa esta pantalla"><b>▶</b>Ver en la presentación</a>`;
    } else return;
    document.body.append(d);
  }
  addEventListener("hashchange", pintar);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", pintar); else pintar();
})();
