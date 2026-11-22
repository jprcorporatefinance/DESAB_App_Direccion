/* Costo de ventas por kardex frente al contable: resumen histórico, apertura rubro → tipo → subtipo → producto → artículo →
   ventas, el kardex de cada producto (cada compra, venta y ajuste con su promedio) y las fichas de factura, compra y asiento. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, seg, toast } = UI;
  const M = x => x == null ? null : x * 1e6;                 // el resumen viene en M USD; los gráficos esperan USD
  const usd = x => f.usd(x), pct = x => x == null ? "–" : f.P(x, 1), n0 = x => f.N(x, 0), n2 = x => f.N(x, 2);
  const NOMBRE = { rubro: "Rubro", tipo: "Familia", subtipo: "Subfamilia", producto: "Producto", articulo: "Artículo" };
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const aviso = (t, c = "info") => el(`<div class="aviso ${c}">${t}</div>`);
  let RES = null, EJ = null;

  async function resumen(refrescar) { if (!RES || refrescar) RES = await api("/api/costo/resumen"); return RES; }

  // ---------------------------------------------------------------- fichas
  async function fichaCompra(id) {
    const v = ventana();
    v.innerHTML = '<div class="cargando">Leyendo la compra en la base…</div>';
    try {
      const r = await api(`/api/costo/compra?id=${id}`); const c = r.cabecera || {};
      v.innerHTML = "";
      v.append(el(`<div><h3 style="margin:0 40px 4px 0">${esc(c.tipo || "")} ${esc(c.letra || "")} ${String(c.pv || 0).padStart(4, "0")}-${String(c.nro || 0).padStart(8, "0")} · ${esc(c.proveedor || "")}</h3>
        <p class="t2" style="margin:0">Compra del ${f.fecha(c.fecha)}${c.vence ? " · vence " + f.fecha(c.vence) : ""} · ${c.cyo ? "liquidación de cuenta y orden" : "compra propia"} · total ${usd(c.total_usd)} (${n0(c.total_ars)} pesos, TC ${n2(c.tc)}) · cargó el usuario ${esc(c.usuario || "")}</p></div>`));
      v.append(tabla([{ t: "#", k: "renglon" }, { t: "Artículo", k: "articulo" }, { t: "Descripción", k: "descripcion", x: 1 }, { t: "Cantidad", k: "cantidad", fmt: n2 }, { t: "Precio USD", k: "precio_usd", fmt: n2 }, { t: "Precio pesos", k: "precio_ars", fmt: n2 }, { t: "Neto USD", k: "neto_usd", fmt: n2 }, { t: "Neto pesos", k: "neto_ars", fmt: n2 }], r.renglones || []));
      if ((r.asientos || []).length) { const p = el(`<p class="t2">Asientos que generó: ${r.asientos.map(a => `<a style="cursor:pointer;color:var(--accent-2)" data-a="${a.idasiento}">N.º ${a.nro} del ${f.fecha(a.fecha)}</a>`).join(" · ")}</p>`); p.querySelectorAll("a").forEach(a => a.onclick = () => UI.drill.ficha("asiento", a.dataset.a)); v.append(p); }
    } catch (e) { v.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
  }
  function ventana() {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); };
    const k = e => { if (e.key === "Escape") cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    return velo.querySelector(".dr-cuerpo");
  }
  const abrirOperacion = x => {
    if (!x.idtr) return toast("Movimiento calculado: no tiene comprobante (inventario inicial o regularización).");
    if (x.clase === "venta") return UI.drill.ficha("factura", x.idtr);
    if (x.clase === "compra") return fichaCompra(x.idtr);
    toast("Orden de producción N.º " + x.idtr + ": el detalle de materias primas está en el kardex de cada materia prima (MP).");
  };

  // ---------------------------------------------------------------- kardex de un producto
  async function kardex(cont, clave, ej, titulo) {
    cont.innerHTML = '<div class="cargando">Armando el kardex…</div>';
    const r = await api(`/api/costo/kardex?clave=${encodeURIComponent(clave)}${ej ? "&ej=" + ej : ""}`);
    cont.innerHTML = "";
    const ini = r.inicial;
    cont.append(el(`<div class="t2" style="margin:2px 0 8px">Kardex <b>${esc(r.producto || clave)}</b> (${esc(clave)}) · ${r.articulos.length} artículo(s): ${esc(r.articulos.slice(0, 6).join(" · "))}${r.articulos.length > 6 ? "…" : ""}${ini ? ` · saldo al inicio: ${n2(ini.stock)} unidades a ${n2(ini.promedio)} USD = ${usd(ini.valor)}` : ""}</div>`));
    const g = grafDiv(); cont.append(g);
    const xs = r.filas.map(x => x.fecha);
    G.lineas(g, { x: xs, unidad: "u", series: [{ n: "Costo promedio (USD por unidad)", d: r.filas.map(x => x.promedio) }, { n: "Precio de cada compra", d: r.filas.map(x => x.precio), punteada: true }], xFmt: v => f.fecha(v),
      nota: j => { const x = r.filas[j]; return `${x.linea} · ${x.tipo || ""} · ${x.contraparte || ""} · stock después ${n2(x.stock)}`; } });
    cont.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Movimiento", k: "linea", x: 1 }, { t: "Comprob.", k: "tipo" }, { t: "Proveedor / origen", k: "contraparte", x: 1 }, { t: "Artículo", k: "articulo", x: 1 }, { t: "Cond.", k: "condicion" },
      { t: "Entra", k: "entrada", fmt: n2 }, { t: "Precio", k: "precio", fmt: n2 }, { t: "Valor que entra", k: "valor_entrada", fmt: n0 }, { t: "Sale", k: "salida", fmt: n2 }, { t: "Costo imputado", k: "costo", fmt: n0 },
      { t: "Ajuste al costo", k: "ajuste", fmt: n0, signo: 1 }, { t: "Stock", k: "stock", fmt: n2 }, { t: "Valor del stock", k: "valor_stock", fmt: n0 }, { t: "Promedio", k: "promedio", fmt: n2 }],
      r.filas.slice().reverse(), { alto: 520, clic: abrirOperacion }));
    cont.append(el(`<p class="dr-ayuda">Cada fila es una operación del ERP, en orden. El promedio cambia sólo con las compras (y la producción de la planta); las ventas salen al promedio del momento. Tocá una compra o una venta para ver el comprobante.${r.recortado ? " Se muestran las últimas 4.000 operaciones." : ""}</p>`));
  }

  // ---------------------------------------------------------------- explorador
  function explorador(cont, ej0) {
    const pila = [{ nivel: "rubro", f: {}, titulo: "Todos los rubros" }];
    let ej = ej0;
    async function pintar() {
      const s = pila[pila.length - 1];
      cont.innerHTML = '<div class="cargando">Abriendo…</div>';
      const migas = pila.map((p, i) => i < pila.length - 1 ? `<a data-i="${i}">${esc(p.titulo)}</a>` : `<b>${esc(p.titulo)}</b>`).join(" › ");
      const cab = el(`<div><div class="dr-migas">${migas}</div><div class="dr-cab"><div><h3></h3><div class="dr-res"></div></div><div class="acc-ej"></div></div></div>`);
      const ejs = (RES.filas || []).map(x => [String(x.ej), "EJ" + String(x.ej).slice(2)]);
      cab.querySelector(".acc-ej").append(seg(ejs.slice(-8), String(ej), v => { ej = +v; pintar(); }));
      cab.querySelectorAll(".dr-migas a").forEach(a => a.onclick = () => { pila.length = +a.dataset.i + 1; pintar(); });
      try {
        if (s.nivel === "kardex") { cont.innerHTML = ""; cont.append(cab); cab.querySelector("h3").textContent = s.titulo; const c = el("<div></div>"); cont.append(c); await kardex(c, s.clave, ej, s.titulo); return; }
        if (s.nivel === "operaciones") {
          const r = await api(`/api/costo/operaciones?ej=${ej}&art=${s.art}`);
          cont.innerHTML = ""; cont.append(cab); cab.querySelector("h3").textContent = s.titulo;
          cab.querySelector(".dr-res").innerHTML = `<span>EJ${String(ej).slice(2)} · ${r.n} renglones de venta</span><span>Venta <b>${usd(r.venta)}</b></span><span>Costo kardex <b>${usd(r.costo)}</b> (${pct(1 - r.costo / r.venta)} de margen)</span><span>Costo del sistema ${usd(r.costo_erp)} (${pct(1 - r.costo_erp / r.venta)})</span>`;
          const b = el(`<button class="btn chico pri" style="margin:4px 0 10px">Ver el kardex del producto (cómo se formó el costo)</button>`);
          b.onclick = () => { pila.push({ nivel: "kardex", clave: r.clave, titulo: "Kardex · " + s.titulo }); pintar(); }; cont.append(b);
          cont.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Comprobante", k: "comprobante" }, { t: "Cliente", k: "cliente", x: 1 }, { t: "Condición", k: "condicion" }, { t: "Cantidad", k: "cant", fmt: n2 },
            { t: "Precio", k: "precio", fmt: n2 }, { t: "Venta USD", k: "venta", fmt: n0 }, { t: "Costo unit. kardex", k: "costo_unit", fmt: n2 }, { t: "Costo kardex", k: "costo", fmt: n0 },
            { t: "Costo del sistema", k: "costo_erp", fmt: n0 }, { t: "Margen kardex", k: "margen", fmt: n0, signo: 1 }], r.filas.slice().reverse(), { alto: 520, clic: x => UI.drill.ficha("factura", x.idtr) }));
          cont.append(el(`<p class="dr-ayuda">Costo unitario del kardex = promedio ponderado del producto al momento de la venta. Tocá una venta para ver la factura con todos sus renglones y asientos.</p>`));
          return;
        }
        const q = Object.entries(s.f).map(([k, v]) => `&${k}=${encodeURIComponent(v)}`).join("");
        const r = await api(`/api/costo/nivel?ej=${ej}&nivel=${s.nivel}${q}`);
        cont.innerHTML = ""; cont.append(cab);
        cab.querySelector("h3").textContent = `${s.titulo} · por ${NOMBRE[s.nivel].toLowerCase()}`;
        cab.querySelector(".dr-res").innerHTML = `<span>EJ${String(ej).slice(2)}</span><span>Venta <b>${usd(r.ventas)}</b></span><span>Costo kardex <b>${usd(r.costo)}</b> · margen ${pct(r.margen_pct)}</span><span>Costo del sistema ${usd(r.costo_erp)} · margen ${pct(1 - r.costo_erp / r.ventas)}</span>`;
        const top = r.items.slice(0, 18);
        const g = grafDiv(); cont.append(g);
        G.barras(g, { cats: top.map(x => x.n), unidad: "M", horizontal: true, series: [{ n: "Venta", d: top.map(x => x.ventas) }, { n: "Costo kardex", d: top.map(x => x.costo) }, { n: "Costo del sistema", d: top.map(x => x.costo_erp) }],
          nota: j => `Margen kardex ${pct(top[j].margen_pct)} · del sistema ${pct(top[j].margen_erp_pct)} · ${n0(top[j].ops)} comprobantes. Tocá para abrir.`, alClic: i => abrir(top[i]), extra: { grid: { left: 200 } } });
        g.style.height = Math.max(260, 26 * top.length + 60) + "px";
        const abrir = x => { const nx = { titulo: x.n };
          if (r.siguiente === "operaciones") Object.assign(nx, { nivel: "operaciones", art: x.art });
          else Object.assign(nx, { nivel: r.siguiente, f: { ...s.f, [s.nivel]: x.n } });
          pila.push(nx); pintar(); };
        cont.append(tabla([{ t: NOMBRE[s.nivel], k: "n", x: 1 }, { t: "Venta", k: "ventas", fmt: usd }, { t: "Costo kardex", k: "costo", fmt: usd }, { t: "Margen kardex", k: "margen", fmt: usd, signo: 1 }, { t: "% kardex", k: "margen_pct", fmt: pct },
          { t: "Costo del sistema", k: "costo_erp", fmt: usd }, { t: "% sistema", k: "margen_erp_pct", fmt: pct }, { t: "Cantidad", k: "cant", fmt: n0 }, { t: "Comprobantes", k: "ops", fmt: n0 }], r.items, { clic: abrir, barras: ["ventas"], alto: 460 }));
      } catch (e) { cont.innerHTML = ""; cont.append(cab); cont.append(aviso(esc(e.message), "err")); }
    }
    pintar();
    return { ej: v => { ej = v; pila.length = 1; pintar(); } };
  }

  // ---------------------------------------------------------------- líneas de ajuste y contable
  async function abrirLinea(ej, nombre) {
    const v = ventana(); v.innerHTML = '<div class="cargando">Buscando las operaciones…</div>';
    const r = await api(`/api/costo/linea?ej=${ej}&linea=${encodeURIComponent(nombre)}`);
    v.innerHTML = `<h3 style="margin:0 40px 6px 0">${esc(nombre)} · EJ${String(ej).slice(2)} · ${usd(r.total)}</h3><p class="t2">${EXPLICA[nombre] || ""}</p>`;
    v.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Comprob.", k: "tipo" }, { t: "Producto", k: "producto", x: 1 }, { t: "Artículo", k: "articulo", x: 1 }, { t: "Origen", k: "contraparte", x: 1 }, { t: "Cantidad", k: "cant", fmt: n2 }, { t: "Importe al costo", k: "importe", fmt: n0, signo: 1 }],
      r.filas, { alto: 560, clic: abrirOperacion }));
  }
  const EXPLICA = {
    "Ajuste por venta anticipada": "Se vendió antes de que llegara la factura del proveedor: la venta salió al promedio vigente y, cuando llegó la compra, la diferencia con el precio real se imputó acá.",
    "Diferencia en devoluciones a proveedor": "Las devoluciones y notas de crédito con cantidad salen al promedio; la diferencia con el importe de la nota va acá.",
    "Ajuste de precio de compra (al costo)": "Notas de crédito o débito de compra sin cantidad, cuando ya no quedaba stock al que imputarlas.",
    "Mermas y ajustes de stock": "Roturas y diferencias de inventario cargadas en el ERP (AS+, AS−, AJ+, AJ−), valuadas al promedio.",
    "Devoluciones de clientes": "Notas de crédito de venta con cantidad: la mercadería vuelve al stock al promedio del momento.",
    "Costo de ventas": "Cantidad facturada × costo promedio del producto en la fecha de la factura.",
  };
  async function abrirContable(ej) {
    const v = ventana(); v.innerHTML = '<div class="cargando">Leyendo la contabilidad…</div>';
    const r = await api(`/api/costo/contable?ej=${ej}`);
    v.innerHTML = `<h3 style="margin:0 40px 6px 0">Costo contable de insumos · EJ${String(ej).slice(2)} · ${usd(r.total)}</h3><p class="t2">Cuentas de costo (510101 a 510104, 510112 y 510910), USD según el importe en dólares de cada renglón del asiento. Tocá una cuenta para ver sus asientos.</p>`;
    v.append(tabla([{ t: "Cuenta", k: "n", x: 1 }, { t: "USD", k: "usd", fmt: n0, signo: 1 }], r.items, { clic: async x => {
      const w = ventana(); w.innerHTML = '<div class="cargando">Leyendo asientos…</div>';
      const a = await api(`/api/costo/contable?ej=${ej}&cuenta=${x.cuenta}`);
      w.innerHTML = `<h3 style="margin:0 40px 6px 0">${esc(x.n)} · EJ${String(ej).slice(2)}</h3><p class="t2">${a.n} renglones${a.limite ? " (los 1.500 más grandes)" : ""} · ${usd(a.total)}. Tocá un renglón para ver el asiento completo y su comprobante.</p>`;
      w.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Asiento", k: "nro" }, { t: "Cuenta", k: "cuenta", x: 1 }, { t: "Concepto", k: "concepto", x: 1 }, { t: "USD", k: "usd", fmt: n0, signo: 1 }, { t: "Pesos", k: "ars", fmt: n0, signo: 1 }, { t: "Usuario", k: "usuario" }],
        a.filas, { alto: 560, clic: y => UI.drill.ficha("asiento", y.idasiento) })); } }));
  }

  // ================================================================ pantalla principal
  UI.vista({ id: "costo-kardex", grupo: "Análisis", modulo: "costo", titulo: "Costo de ventas por kardex", sub: "Costo promedio ponderado operación por operación frente al costo contable, de EJ13 a hoy", icono: "tabla", filtros: [],
    render: async root => {
      const R = await resumen();
      const fs = R.filas.filter(x => !x.abierto); const ult = fs[fs.length - 1];
      try { const q = +sessionStorage.getItem("costo.ej"); if (q) { EJ = q; sessionStorage.removeItem("costo.ej"); } } catch (_) {}
      EJ = EJ || ult.ej;
      const sel = R.filas.find(x => x.ej === EJ) || ult;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: `Venta neta contable EJ${String(sel.ej).slice(2)}`, v: usd(M(sel.ventas_contables + (sel.granos ? sel.granos.venta : 0))), s: sel.granos ? `insumos ${usd(M(sel.ventas_contables))} + granos ${usd(M(sel.granos.venta))}` : "sólo insumos (granos: recalcular)" },
        { l: "Venta de insumos con kardex", v: usd(M(sel.ventas_kardex)), s: `contable ${usd(M(sel.ventas_contables))}` },
        { l: "Costo por kardex", v: usd(M(sel.costo_kardex)), s: `margen ${pct(sel.margen_kardex)}` },
        { l: "Costo contable", v: usd(M(sel.costo_contable)), s: `margen ${pct(sel.margen_contable)}` },
        { l: "Diferencia kardex − contable", v: usd(M(sel.diferencia)), s: sel.diferencia > 0 ? "el kardex da más costo" : "el kardex da menos costo", tono: Math.abs(sel.diferencia) > 2 ? "neg" : "" },
        { l: "Costo que graba el sistema", v: usd(M(sel.costo_sistema)), s: `margen ${pct(sel.margen_sistema)} (costo de lista)` },
        { l: "Stock al cierre", v: usd(M(sel.stock_kardex_ajustado)), s: `contable ${usd(M(sel.inventario_contable_usd))} · sistema ${usd(M(sel.stock_sistema))}` }]));
      const bot = el(`<div style="display:flex;gap:8px;align-items:center;margin:0 0 10px"><span class="t2" style="font-size:12px">Datos del ERP hasta ${f.fecha(R.hasta)} · ${n0(R.eventos)} operaciones en el kardex${R.estado.corriendo ? " · recalculando: " + esc(R.estado.paso) : ""}${R.estado.error ? " · error: " + esc(R.estado.error) : ""}</span></div>`);
      const btn = el('<button class="btn chico">Recalcular desde el ERP</button>');
      btn.onclick = async () => { btn.disabled = true; try { await api("/api/costo/recalcular", { method: "POST", body: {} }); toast("Leyendo el ERP y recalculando (2 a 4 minutos)…");
        const esp = async () => { const e = (await api("/api/costo/estado")).estado; if (e.corriendo) return setTimeout(esp, 3000); RES = null; toast(e.error ? "Error: " + e.error : "Kardex recalculado"); UI.rutear(); }; setTimeout(esp, 3000); } catch (e) { toast(e.message); btn.disabled = false; } };
      bot.append(btn); root.append(bot);

      // venta y costo por rubro; combustibles abierto en sus familias; granos por el costo contable (no tienen kardex)
      {
        const mg = (v, c) => v ? 1 - c / v : null, vt = sel.ventas_kardex, G_ = sel.granos;
        const fr = (n, v, ck, cs, o = {}) => ({ n, v: M(v), pv: null, ck: M(ck), mk: mg(v, ck), cs: M(cs), ms: mg(v, cs), ...o });
        const filas = [];
        sel.rubros.forEach(r => { filas.push(fr(r.n, r.ventas, r.costo, r.costo_erp));
          if (r.n === "COMBUSTIBLES") r.tipos.forEach(t => filas.push(fr("↳ " + t.n, t.ventas, t.costo, t.costo_erp, { sub: 1 }))); });
        const resto = sel.costo_kardex - sel.rubros.reduce((a, r) => a + r.costo, 0);
        filas.push({ n: "Ajustes de compras, mermas y diferencias", v: null, ck: M(resto), cs: null });
        filas.push(fr("Insumos (con kardex)", vt, sel.costo_kardex, sel.costo_sistema, { cc: M(sel.costo_contable), mc: sel.margen_contable, tot: 1 }));
        let vtot = sel.ventas_contables, ctot = sel.costo_kardex, cctot = sel.costo_contable;
        if (G_) { filas.push({ n: "Granos (costo contable, sin kardex)", v: M(G_.venta), ck: null, cc: M(G_.costo), mc: mg(G_.venta, G_.costo), cs: null }); vtot += G_.venta; ctot += G_.costo; cctot += G_.costo; }
        filas.push({ n: G_ ? "Total de la venta" : "Total insumos", v: M(vtot), ck: M(ctot), mk: mg(vtot, ctot), cc: M(cctot), mc: mg(vtot, cctot), cs: null, tot: 1 });
        filas.forEach(x => { if (x.v) x.pv = x.v / M(vtot); });
        const caja = card(`EJ${String(sel.ej).slice(2)}: de dónde sale la venta y cuánto cuesta cada rubro`,
          `Venta ${G_ ? "neta" : "de insumos"}, costo por kardex, costo contable y costo que graba el sistema. Los márgenes son sobre la venta de cada fila (1 − costo ÷ venta). ${G_ ? "Los granos no tienen kardex: van por el costo contable (cuenta 510201)." : "Los granos aparecen después de recalcular desde el ERP."}`,
          tabla([{ t: "Rubro / familia", k: "n", x: 1 }, { t: "Venta", k: "v", fmt: usd }, { t: "% de la venta", k: "pv", fmt: pct }, { t: "Costo kardex", k: "ck", fmt: usd }, { t: "Margen kardex", k: "mk", fmt: pct },
            { t: "Costo contable", k: "cc", fmt: usd }, { t: "Margen contable", k: "mc", fmt: pct }, { t: "Costo del sistema", k: "cs", fmt: usd }, { t: "Margen del sistema", k: "ms", fmt: pct }], filas, { tot: x => !!x.tot }));
        root.append(caja);
      }

      // historia
      const g1 = grafDiv(), g2 = grafDiv();
      const cats = R.filas.map(x => "EJ" + String(x.ej).slice(2) + (x.abierto ? "*" : ""));
      root.append(fila(card("Margen de insumos: tres maneras de medir el costo", "Kardex (promedio ponderado de lo comprado), contable (asientos) y el costo de lista que graba el sistema en cada factura. Tocá un año para verlo abajo.", g1),
        card("Costo de ventas: kardex contra contable", "M USD por ejercicio. El % sobre cada barra es el margen sobre ventas que deja ese costo (1 − costo ÷ venta). La diferencia entre las barras es lo que cambia el resultado si el costo se determina por las operaciones.", g2)));
      G.lineas(g1, { x: cats, unidad: "%", series: [{ n: "Kardex", d: R.filas.map(x => x.margen_kardex) }, { n: "Contable", d: R.filas.map(x => x.margen_contable) }, { n: "Costo del sistema", d: R.filas.map(x => x.margen_sistema), punteada: true }],
        alClic: i => { EJ = R.filas[i].ej; UI.rutear(); } });
      G.barras(g2, { cats, unidad: "M", series: [{ n: "Costo kardex (% = margen sobre ventas)", d: R.filas.map(x => M(x.costo_kardex)), etiq: R.filas.map(x => x.margen_kardex == null ? "" : pct(x.margen_kardex)) },
          { n: "Costo contable (% = margen sobre ventas)", d: R.filas.map(x => M(x.costo_contable)), etiq: R.filas.map(x => x.margen_contable == null ? "" : pct(x.margen_contable)) }],
        nota: j => `Margen kardex ${pct(R.filas[j].margen_kardex)} · margen contable ${pct(R.filas[j].margen_contable)} · diferencia de costo ${usd(M(R.filas[j].diferencia))}`, alClic: i => { EJ = R.filas[i].ej; UI.rutear(); } });

      // tabla histórica
      const filasT = R.filas.map(x => ({ ...x, n: "EJ" + String(x.ej).slice(2) + (x.abierto ? " (abierto)" : ""), v: M(x.ventas_kardex), cc: M(x.costo_contable), ck: M(x.costo_kardex), d: M(x.diferencia),
        cv: M(x.lineas["Costo de ventas"] + x.lineas["Devoluciones de clientes"]), aj: M(x.lineas["Ajuste por venta anticipada"] + x.lineas["Diferencia en devoluciones a proveedor"] + x.lineas["Ajuste de precio de compra (al costo)"] + (x.lineas["Residuos al vaciar el stock"] || 0)),
        me: M(x.lineas["Mermas y ajustes de stock"]), sk: M(x.stock_kardex_ajustado), ic: M(x.inventario_contable_usd), ss: M(x.stock_sistema), rg: M(x.regularizado_ej) }));
      root.append(card("Estado comparado por ejercicio", "Costo kardex = costo de lo vendido + ajustes de compras + mermas. Tocá un año para abrirlo.", tabla([
        { t: "Ejercicio", k: "n" }, { t: "Venta", k: "v", fmt: usd }, { t: "Costo contable", k: "cc", fmt: usd }, { t: "Margen contable", k: "margen_contable", fmt: pct },
        { t: "Costo kardex", k: "ck", fmt: usd }, { t: "de lo vendido", k: "cv", fmt: usd }, { t: "ajustes de compras", k: "aj", fmt: usd, signo: 1 }, { t: "mermas", k: "me", fmt: usd },
        { t: "Margen kardex", k: "margen_kardex", fmt: pct }, { t: "Diferencia", k: "d", fmt: usd, signo: 1 }, { t: "Margen del sistema", k: "margen_sistema", fmt: pct },
        { t: "Stock kardex", k: "sk", fmt: usd }, { t: "Inventario contable", k: "ic", fmt: usd }, { t: "Stock del sistema", k: "ss", fmt: usd }, { t: "Vendido sin compra en el código", k: "rg", fmt: usd }],
        filasT, { clic: x => { EJ = x.ej; UI.rutear(); }, tot: x => x.ej === EJ })));

      // composición del año elegido
      const lin = Object.entries(sel.lineas).filter(([, v]) => Math.abs(v) > 0.0005);
      const g3 = grafDiv();
      const cajaL = card(`EJ${String(sel.ej).slice(2)}: de qué se compone el costo por kardex`, "Tocá una barra para ver las operaciones que la forman.", g3, { acc: '<button class="btn chico" id="verContable">Ver el costo contable por cuenta</button>' });
      g3.style.height = "400px";
      G.cascada(g3, [...lin.map(([n, v]) => ({ n, v: M(v), nota: EXPLICA[n] || "" })), { n: "Costo por kardex", v: M(sel.costo_kardex), total: true }], { unidad: "M", alClic: (i, p) => { if (!p.total) abrirLinea(sel.ej, p.n); }, extra: { grid: { left: 60, bottom: 110 }, xAxis: { axisLabel: { rotate: 28, width: 170, overflow: "truncate" } } } });
      root.append(cajaL);
      cajaL.querySelector("#verContable").onclick = () => abrirContable(sel.ej);

      // explorador
      const cx = el("<div></div>");
      root.append(card("Apertura del costo: rubro → familia → subfamilia → producto → artículo → ventas → kardex", "Venta, costo por kardex y costo del sistema de cada nivel. Tocá una barra o una fila para bajar; en el último nivel cada venta abre su factura y el kardex muestra cómo se formó el costo.", cx));
      explorador(cx, sel.ej);

      // calidad del dato y método
      const cq = el('<div class="cargando">Revisando…</div>');
      root.append(card("Cómo se calcula y qué excepciones tiene", "Reglas del kardex y los casos en que los datos del ERP obligan a una decisión.", cq));
      try {
        const c = await api("/api/costo/calidad"); cq.className = "";
        cq.innerHTML = `<ul class="t2" style="line-height:1.6;margin:0 0 10px">
          <li><b>Unidad de cálculo:</b> producto y unidad de medida, para toda la empresa (un mismo producto en distintos envases comparte kardex, porque las cantidades vienen en litros o kilos). Las transferencias entre depósitos no cambian el costo.</li>
          <li><b>Compras:</b> facturas, notas de crédito y débito por artículo, y liquidaciones de cuenta y orden (la compra de lo que se vendió por cuenta del proveedor). Arranca el 1/7/2012 con el stock y el costo del primer cierre mensual del sistema.</li>
          <li><b>Graneles:</b> urea, fosfatos y demás materias primas de distintos proveedores comparten silo: un kardex por materia prima (${Object.keys(c.agrupaciones).length} grupos).</li>
          <li><b>Planta de mezclas:</b> cada orden consume sus materias primas al promedio y el producto entra con ese costo. Las órdenes se escalan a lo vendido en el año (la planta fabrica contra pedido) y se descuenta lo rechazado.</li>
          <li><b>Alfalfa:</b> se compra pura y se vende peleteada; los kilos puros se llevan a vendibles con el rendimiento de cada variedad (${Object.entries(c.rendimientos).map(([k, v]) => `${esc(k.replace("ALF ", ""))} ${n2(v)}`).join(", ")}).</li>
          <li><b>Vendido sin compra en el mismo código:</b> si un producto queda negativo dos cierres seguidos, se vendió algo que se compró con otro código; el faltante se regulariza sin tocar el costo y el stock se informa neto de esas partidas.</li></ul>`;
        cq.append(el("<h4 style='margin:6px 0'>Productos con stock negativo hoy (vendidos sin compra registrada suficiente)</h4>"));
        cq.append(tabla([{ t: "Clave", k: "clave" }, { t: "Producto", k: "producto", x: 1 }, { t: "Rubro", k: "rubro" }, { t: "Unidades", k: "stock", fmt: n0 }, { t: "Valor", k: "valor", fmt: usd }], c.negativos, { alto: 300, clic: x => { const v = ventana(); kardex(v, x.clave, null, x.producto); } }));
      } catch (e) { cq.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
    } });
  // ---------------------------------------------------------------- control cruzado
  const SEM = { verde: "#2E7D32", amarillo: "#EF6C00", rojo: "#C62828", gris: "#9AA0A6" };
  const punto = c => `<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${SEM[c] || SEM.gris};margin-right:6px;vertical-align:middle"></span>${c === "gris" ? "abierto" : c}`;
  UI.vista({ id: "costo-control", grupo: "Análisis", modulo: "costo", titulo: "Control cruzado del costo", sub: "Kardex corregido frente al contable y al sistema: brecha explicada, correcciones aplicadas y lo que falta verificar", icono: "tabla", filtros: [],
    render: async root => {
      const r = await api("/api/costo/control");
      const ce = r.ejercicios.filter(x => !x.abierto), u = ce[ce.length - 1], tol = r.tolerancias;
      const enVerde = ce.filter(x => x.ej >= 2017 && x.semaforo === "verde").length, desde = ce.filter(x => x.ej >= 2017).length;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: `Brecha de costo EJ${String(u.ej).slice(2)}`, v: pct(u.brecha_comparable_pct != null ? u.brecha_comparable_pct : u.brecha_pct), s: `kardex ${usd(M(u.costo_kardex))} − contable ${usd(M(u.costo_contable))} = ${usd(M(u.brecha))}; sin las bonificaciones de planes (${usd(M(u.bonif_planes || 0))}), que la contabilidad lleva a ingresos`, tono: u.semaforo === "rojo" ? "neg" : "" },
        { l: "Ejercicios dentro de ±2 %", v: `${enVerde} de ${desde}`, s: `EJ17 en adelante · amarillo hasta ±${pct(tol.amarillo)}` },
        { l: `Costo del sistema EJ${String(u.ej).slice(2)}`, v: pct(u.brecha_sistema_pct), s: `${usd(M(u.costo_sistema))}: el costo de lista que graba el ERP, sobre el kardex` },
        { l: `Stock kardex al 30/6/${u.ej}`, v: usd(M(u.stock_kardex)), s: `con salida en el último año ${usd(M(u.stock_con_salida))} · sin salida ${usd(M(u.stock_sin_salida))}` },
        { l: "Inventario contable", v: usd(M(u.inventario_contable)), s: `físico del sistema al promedio del kardex ${usd(M(u.fisico_sistema_valuado))}` },
        { l: "Claves que coinciden en cantidad", v: pct(u.claves_que_coinciden), s: "kardex contra el físico propio del sistema (±2 %)" }]));
      root.append(aviso(`<b>Cómo leerlo.</b> El costo contable sale por diferencia de inventario (existencia inicial + compras − existencia final) y se pasa a dólares al oficial de cada asiento; el kardex valúa cada venta al promedio ponderado de lo comprado, en dólares de cada operación. Como en los dos <i>costo = compras − variación de stock</i>, la brecha se abre en dos: <b>por compras</b> (reexpresión por inflación pasada al oficial, diferencias de cambio, compras que una base registra y la otra no) y <b>por stock</b> (diferencias físicas que el recuento contable absorbe, stock que el kardex no ve salir, valuación del inventario). Semáforo: verde hasta ±${pct(tol.verde)} del costo contable, amarillo hasta ±${pct(tol.amarillo)}.`));

      const cats = r.ejercicios.map(x => "EJ" + String(x.ej).slice(2) + (x.abierto ? "*" : ""));
      const g1 = grafDiv(), g2 = grafDiv();
      root.append(fila(card("Costo de ventas de insumos: tres bases", "M USD por ejercicio. Kardex corregido, contable (asientos de costo) y costo de lista que graba el sistema en cada factura.", g1),
        card("Brecha kardex − contable, abierta", "M USD. Barras: parte explicada por compras y por variación de stock; la suma es la brecha del año.", g2)));
      G.lineas(g1, { x: cats, unidad: "M", series: [{ n: "Kardex corregido", d: r.ejercicios.map(x => M(x.costo_kardex)) }, { n: "Contable", d: r.ejercicios.map(x => M(x.costo_contable)) }, { n: "Sistema (costo de lista)", d: r.ejercicios.map(x => M(x.costo_sistema)), punteada: true }] });
      G.barras(g2, { cats, apilado: true, unidad: "M", series: [{ n: "Por compras", d: r.ejercicios.map(x => x.brecha_compras == null ? null : M(x.brecha_compras)) }, { n: "Por variación de stock", d: r.ejercicios.map(x => x.brecha_stock == null ? null : M(x.brecha_stock)) }] });

      root.append(card("Conciliación por ejercicio", "Compras de cada base = costo + stock final − stock inicial (en el kardex, sin lo regularizado). Brecha = diferencia de compras − diferencia de variación de stock.", tabla([
        { t: "Ejercicio", k: "n" }, { t: "Semáforo", k: "sem", html: 1 }, { t: "Costo kardex", k: "ck", fmt: usd }, { t: "Costo contable", k: "cc", fmt: usd }, { t: "Brecha", k: "b", fmt: usd, signo: 1 }, { t: "% del contable", k: "brecha_pct", fmt: pct },
        { t: "Bonificaciones de planes (en la contabilidad, ingreso)", k: "bp", fmt: usd, signo: 1 }, { t: "Brecha comparable %", k: "brecha_comparable_pct", fmt: pct },
        { t: "por compras", k: "bc", fmt: usd, signo: 1 }, { t: "por stock", k: "bs", fmt: usd, signo: 1 }, { t: "Costo del sistema", k: "cs", fmt: usd },
        { t: "Stock kardex", k: "sk", fmt: usd }, { t: "sin salida 12 meses", k: "ss", fmt: usd }, { t: "Inventario contable", k: "ic", fmt: usd }, { t: "Físico del sistema (valuado)", k: "fs", fmt: usd }, { t: "Claves que coinciden", k: "claves_que_coinciden", fmt: pct }],
        r.ejercicios.map(x => ({ ...x, n: "EJ" + String(x.ej).slice(2) + (x.abierto ? " (abierto)" : ""), sem: punto(x.semaforo), ck: M(x.costo_kardex), cc: M(x.costo_contable), b: M(x.brecha), bp: M(x.bonif_planes || 0), bc: x.brecha_compras == null ? null : M(x.brecha_compras),
          bs: x.brecha_stock == null ? null : M(x.brecha_stock), cs: M(x.costo_sistema), sk: M(x.stock_kardex), ss: M(x.stock_sin_salida), ic: M(x.inventario_contable), fs: x.fisico_sistema_valuado == null ? null : M(x.fisico_sistema_valuado) })))));

      const g3 = grafDiv();
      root.append(card("Stock al cierre: kardex, contable y sistema", "M USD al 30/6 de cada ejercicio. El kardex se abre en lo que tuvo salida en el último año y lo que no (a verificar con un recuento).", g3));
      G.barras(g3, { cats, unidad: "M", series: [{ n: "Kardex con salida en 12 meses", d: r.ejercicios.map(x => M(x.stock_con_salida)) }, { n: "Kardex sin salida", d: r.ejercicios.map(x => M(x.stock_sin_salida)) }], apilado: true,
        ref: { n: "Inventario contable", d: r.ejercicios.map(x => M(x.inventario_contable)) } });

      if (r.antes_despues) {
        const ad = r.antes_despues.map(x => ({ n: "EJ" + String(x.ej).slice(2), ca: M(x.costo_antes), cd: M(x.costo_despues), dc: M(x.costo_despues - x.costo_antes), sa: M(x.stock_antes), sd: M(x.stock_despues), ds: M(x.stock_despues - x.stock_antes) }));
        root.append(card("Qué cambiaron las correcciones", "Kardex antes (v1) y después (v2) de corregir los datos, en M USD.", tabla([{ t: "Ejercicio", k: "n" }, { t: "Costo antes", k: "ca", fmt: usd }, { t: "Costo después", k: "cd", fmt: usd }, { t: "Cambio", k: "dc", fmt: usd, signo: 1 },
          { t: "Stock antes", k: "sa", fmt: usd }, { t: "Stock después", k: "sd", fmt: usd }, { t: "Cambio", k: "ds", fmt: usd, signo: 1 }], ad)));
      }
      root.append(card("Correcciones aplicadas a los datos del ERP", "Cada corrección queda marcada en el libro del kardex y se puede auditar operación por operación.", tabla([
        { t: "Corrección", k: "n", x: 1 }, { t: "Casos", k: "casos", fmt: n0 }, { t: "Renglones", k: "renglones", fmt: n0 }, { t: "Valor", k: "v", fmt: usd }, { t: "Qué hace", k: "que", x: 1 }],
        r.correcciones.map(x => ({ ...x, v: M(x.valor) })).concat((r.reglas_claves || []).map(x => ({ n: x.regla.replace("v2: ", "Agrupación: "), casos: x.claves, renglones: x.articulos, v: null, que: "artículos llevados a un mismo kardex (casos = kardex, renglones = artículos)" }))))));

      const abrirK = x => { const v = ventana(); kardex(v, x.clave, null, x.producto); };
      root.append(card(`Stock sin salida en el último año al 30/6/${r.ultimo_cierre}`, `${n0(r.nunca_salio.n)} claves nunca tuvieron salida (${usd(M(r.nunca_salio.valor))}). Es lo primero que hay que contar. Tocá una fila para ver su kardex.`,
        tabla([{ t: "Clave", k: "clave" }, { t: "Producto", k: "producto", x: 1 }, { t: "Rubro", k: "rubro" }, { t: "Unidades", k: "stock", fmt: n0 }, { t: "Valor", k: "valor", fmt: usd }, { t: "Última salida", k: "ult_salida", fmt: f.fecha }, { t: "Última entrada", k: "ult_entrada", fmt: f.fecha }], r.sin_salida, { alto: 340, clic: abrirK })));
      root.append(card("Stock con más de un año de cobertura", "Tiene salida, pero el stock alcanza para más de 365 días del costo vendido en los últimos 12 meses.",
        tabla([{ t: "Clave", k: "clave" }, { t: "Producto", k: "producto", x: 1 }, { t: "Rubro", k: "rubro" }, { t: "Valor", k: "valor", fmt: usd }, { t: "Días de cobertura", k: "dias", fmt: n0 }, { t: "Última salida", k: "ult_salida", fmt: f.fecha }], r.cobertura_larga, { alto: 300, clic: abrirK })));
      root.append(card("Lo que el kardex no puede resolver solo", "Necesita un dato que hoy no está en el ERP.", el(`<ul class="t2" style="line-height:1.6;margin:0">${r.pendientes.map(t => `<li>${esc(t)}</li>`).join("")}</ul>`)));
    } });
})();
