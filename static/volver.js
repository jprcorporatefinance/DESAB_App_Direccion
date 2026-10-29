/* Ida y vuelta entre la app y la presentación a la Dirección (static/presentacion/directorio.html).
   Si se llegó a la app desde una lámina, un botón flotante vuelve a esa misma lámina; si no, las pantallas que tienen
   lámina muestran «Ver en la presentación». */
"use strict";
(function () {
  const PRES = "/static/presentacion/directorio.html";
  const LAMINA = { direccion: "portada", rentabilidad: "roic", "valuacion-apv": "plan5", "valuacion-cfroi": "plan5", causas: "causas",
    equilibrio: "tablero", "ppto-org": "presupuesto", "costo-kardex": "margen", analisis: "estructura", estados: "cintas", "cierre-puente": "cierre",
    "cierre-estados": "cierre", "teso-posicion": "caja", "teso-planificador": "caja", "bancos-posicion": "caja", granos: "macro", clientes: "capital",
    presupuesto: "estructura", "org-esquema": "presupuesto", "mercado-tablero": "entorno", "mercado-indicadores": "entorno", "mercado-granos": "macro",
    "mercado-mapa": "zonas", "mercado-competencia": "zonas", vendedores: "vendedores", "vendedor-ficha": "vendedores", "clientes-flujo": "clientes", "zonas-comerciales": "zonas" };
  const css = `#pres-volver{position:fixed;right:18px;bottom:18px;z-index:9000;display:flex;gap:2px;align-items:stretch;border-radius:12px;overflow:hidden;
    box-shadow:0 8px 28px rgba(15,23,42,.22);font:600 13px/1.2 Inter,system-ui,sans-serif}
    #pres-volver a,#pres-volver button{border:0;background:var(--accent,#1d4ed8);color:#fff;padding:10px 14px;text-decoration:none;cursor:pointer;display:flex;align-items:center;gap:8px}
    #pres-volver a:hover{filter:brightness(1.08)}#pres-volver button{padding:10px 11px;opacity:.85}
    #pres-volver.sec a,#pres-volver.sec button{background:var(--surface,#fff);color:var(--accent,#1d4ed8);border:1px solid var(--line-2,#d2d8e4)}
    #pres-volver small{display:block;font-weight:500;opacity:.8;font-size:11.5px;margin-top:2px}`;
  const st = document.createElement("style"); st.textContent = css; document.head.append(st);
  function pintar() {
    document.getElementById("pres-volver")?.remove();
    let v = null;
    try { v = JSON.parse(sessionStorage.getItem("desab_volver_presentacion") || "null"); } catch (_) { }
    const vista = location.hash.slice(2);
    const d = document.createElement("div"); d.id = "pres-volver";
    if (v && v.url) {
      d.innerHTML = `<a href="${v.url}">◀ <span>Volver a la presentación<small>${(v.titulo || "").replace(/[<>&]/g, "")}</small></span></a><button title="Ocultar">✕</button>`;
      d.querySelector("button").onclick = () => { try { sessionStorage.removeItem("desab_volver_presentacion"); } catch (_) { } d.remove(); };
    } else if (LAMINA[vista]) {
      d.className = "sec";
      d.innerHTML = `<a href="${PRES}#${LAMINA[vista]}" title="Abrir la lámina de la presentación a la Dirección que usa esta pantalla">▶ Ver en la presentación</a>`;
    } else return;
    document.body.append(d);
  }
  addEventListener("hashchange", pintar);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", pintar); else pintar();
})();
