/* Gestión del costo por kardex (v4, noviembre 2026): margen por entidad, notas de crédito y planes de proveedores, stock valuado
   y rotación, y cierre mensual del costo. Implementa la «Propuesta de automatización del costo» presentada a la Dirección. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, toast } = UI;
  const usd = x => f.usd(x), pct = x => x == null ? "–" : f.P(x, 1), n0 = x => f.N(x, 0), n2 = x => f.N(x, 2);
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const aviso = (t, c = "info") => el(`<div class="aviso ${c}">${t}</div>`);
  const SEM = { verde: "#2E7D32", amarillo: "#EF6C00", rojo: "#C62828", gris: "#9AA0A6" };
  const punto = c => `<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${SEM[c] || SEM.gris};margin-right:6px;vertical-align:middle"></span>`;
  const ventana = () => {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); };
    const k = e => { if (e.key === "Escape") cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    const c = velo.querySelector(".dr-cuerpo"); c.cerrar = cerrar; return c;
  };
  const recalcularKardex = async (soloCalculo) => {
    await api("/api/costo/recalcular" + (soloCalculo ? "?solo_calculo=1" : ""), { method: "POST", body: {} });
    toast(soloCalculo ? "Recalculando el kardex con los cambios (1 a 2 minutos)…" : "Leyendo el ERP y recalculando (2 a 4 minutos)…");
    const esp = async () => { const e = (await api("/api/costo/estado")).estado; if (e.corriendo) return setTimeout(esp, 3000); toast(e.error ? "Error: " + e.error : "Kardex recalculado"); UI.rutear(); };
    setTimeout(esp, 3000);
  };
  const selector = (opts, val, onch, ancho = 220) => {
    const s = el(`<select style="max-width:${ancho}px">${opts.map(o => `<option value="${esc(o.v)}"${o.v === val ? " selected" : ""}>${esc(o.t)}</option>`).join("")}</select>`);
    s.onchange = () => onch(s.value); return s;
  };

  // ================================================================ margen por entidad
  const EST = { dim: "sucursal", desde: (UI.embed && UI.embed.desde("dia")) || "", hasta: (UI.embed && UI.embed.desde("dia") && UI.embed.hasta("dia")) || "", rubro: "", compania: "", sucursal: "" };
  UI.vista({ id: "costo-entidades", grupo: "Rentabilidad y valor", modulo: "costo", titulo: "Margen por entidad (kardex)", despues: "costo-kardex",
    sub: "Venta, costo por kardex y margen por sucursal, cliente, vendedor, zona, compañía, producto, condición, campaña y mes, con las notas de crédito tardías devueltas a las ventas que las originaron", icono: "grafico", filtros: [],
    render: async root => {
      const qs = new URLSearchParams(Object.entries(EST).filter(([, v]) => v)).toString();
      const r = await api("/api/costo/entidades?" + qs);
      EST.desde = r.desde; EST.hasta = r.hasta;
      const t = r.total;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Venta", v: usd(t.ventas), s: `${f.fecha(r.desde)} a ${f.fecha(r.hasta)}` },
        { l: "Costo por kardex", v: usd(t.costo), s: "promedio ponderado al momento de cada venta" },
        { l: "Notas de crédito tardías devueltas", v: usd(t.ajuste_nc), s: "bonificaciones y diferencias de precio que llegaron después de la venta", tono: t.ajuste_nc < 0 ? "pos" : "" },
        { l: "Margen", v: usd(t.margen), s: `${pct(t.ventas ? t.margen / t.ventas : null)} sobre la venta` },
        { l: "Margen con el costo del sistema", v: pct(t.ventas ? 1 - t.costo_erp / t.ventas : null), s: "costo de lista que graba el ERP en cada factura" }]));
      // controles
      const bar = el(`<div class="card" style="display:flex;flex-wrap:wrap;gap:10px;align-items:end;padding:10px 12px"></div>`);
      const lab = (t, x) => { const d = el(`<label class="t2" style="display:flex;flex-direction:column;gap:3px;font-size:12px">${esc(t)}</label>`); d.append(x); return d; };
      bar.append(lab("Ver por", selector(Object.entries(r.dims).map(([v, t]) => ({ v, t })), EST.dim, v => { EST.dim = v; UI.rutear(); })));
      const d1 = el(`<input type="date" value="${r.desde}">`), d2 = el(`<input type="date" value="${r.hasta}">`);
      bar.append(lab("Desde", d1), lab("Hasta", d2));
      const opt = (arr, t) => [{ v: "", t }].concat(arr.map(x => ({ v: x, t: x })));
      bar.append(lab("Rubro", selector(opt(r.filtros.rubro, "Todos"), EST.rubro, v => { EST.rubro = v; UI.rutear(); }, 180)));
      bar.append(lab("Compañía", selector(opt(r.filtros.compania, "Todas"), EST.compania, v => { EST.compania = v; UI.rutear(); }, 200)));
      bar.append(lab("Sucursal", selector(opt(r.filtros.sucursal, "Todas"), EST.sucursal, v => { EST.sucursal = v; UI.rutear(); }, 200)));
      const ap = el('<button class="btn chico">Aplicar fechas</button>'); ap.onclick = () => { EST.desde = d1.value; EST.hasta = d2.value; UI.rutear(); };
      const lim = el('<button class="btn chico sec">Quitar filtros</button>'); lim.onclick = () => { Object.assign(EST, { desde: "", hasta: "", rubro: "", compania: "", sucursal: "" }); UI.rutear(); };
      bar.append(ap, lim); root.append(bar);
      const filt = [EST.rubro && "rubro " + EST.rubro, EST.compania && "compañía " + EST.compania, EST.sucursal && "sucursal " + EST.sucursal].filter(Boolean);
      if (filt.length) root.append(aviso(`Filtrado por ${esc(filt.join(" · "))}.`));
      // gráficos
      const top = r.items.slice(0, 15);
      const g1 = grafDiv(), g2 = grafDiv();
      root.append(fila(card(`Margen por ${r.nombre.toLowerCase()}: las 15 de más venta`, "USD. El % sobre cada barra es el margen sobre la venta de esa entidad. Tocá una barra para abrirla por producto.", g1),
        card("Margen sobre la venta, mes a mes", "Con el costo por kardex y las notas de crédito tardías devueltas a su mes de venta.", g2)));
      G.barras(g1, { cats: top.map(x => x.n.length > 22 ? x.n.slice(0, 21) + "…" : x.n), unidad: "M", series: [{ n: "Margen", d: top.map(x => x.margen), etiq: top.map(x => pct(x.margen_pct)) }],
        alClic: i => abrir(top[i]), extra: { xAxis: { axisLabel: { rotate: 30 } }, grid: { bottom: 90 } } });
      G.lineas(g2, { x: r.evolucion.map(x => x.mes), unidad: "%", series: [{ n: "Margen kardex", d: r.evolucion.map(x => x.margen_pct) }] });
      // tabla
      function abrir(x) {
        if (["rubro", "compania", "sucursal"].includes(EST.dim)) { EST[EST.dim] = x.n; EST.dim = "producto"; UI.rutear(); }
        else if (EST.dim === "cliente" && x.id) UI.drill && UI.drill.ficha ? UI.drill.ficha("cliente", x.id) : toast("Cliente " + x.id);
        else toast("Elegí rubro, compañía o sucursal para bajar a producto.");
      }
      const filas = r.items.slice();
      if (r.resto) filas.push({ n: `Resto (${n0(r.resto.n)} más)`, ventas: r.resto.ventas, margen: r.resto.margen });
      filas.push({ n: "Total", ventas: t.ventas, costo: t.costo, ajuste_nc: t.ajuste_nc, margen: t.margen, margen_pct: t.ventas ? t.margen / t.ventas : null, part: 1, tot: 1 });
      root.append(card(`Detalle por ${r.nombre.toLowerCase()}`, "Margen = venta − costo por kardex − notas de crédito tardías que le corresponden. Tocá una fila para bajar.", tabla([
        { t: r.nombre, k: "n", x: 1 }, { t: "Venta", k: "ventas", fmt: usd }, { t: "% de la venta", k: "part", fmt: pct }, { t: "Costo kardex", k: "costo", fmt: usd },
        { t: "NC tardías", k: "ajuste_nc", fmt: usd, signo: 1 }, { t: "Margen", k: "margen", fmt: usd, signo: 1 }, { t: "Margen %", k: "margen_pct", fmt: pct },
        { t: "Margen % con costo del sistema", k: "margen_sistema_pct", fmt: pct }, { t: "% del margen", k: "part_margen", fmt: pct }, { t: "Operaciones", k: "ops", fmt: n0 }],
        filas, { alto: 560, clic: x => { if (!x.tot) abrir(x); }, tot: x => !!x.tot })));
      root.append(el(`<p class="dr-ayuda">Ajustes del período que no se asignan a una entidad (mermas, compras que cubren ventas anticipadas, diferencias en devoluciones): ${usd(r.otros_ajustes)}. Notas de crédito sin ventas en su ventana de compras: ${usd(r.nc_sin_ventas)}. El costo de cada venta es el promedio ponderado del producto para toda la empresa; el margen por sucursal no incluye todavía el flete de traslado.</p>`));
    } });

  // ================================================================ notas de crédito y planes de proveedores
  const ENC = { desde: (UI.embed && UI.embed.desde("dia")) || "", hasta: (UI.embed && UI.embed.desde("dia") && UI.embed.hasta("dia")) || "", grupo: "" };
  function formPlan(p, alGuardar) {
    const v = ventana();
    const x = p || { nombre: "", idprov: "", proveedor: "", desde: "", hasta: "", filtro: "", usd_unidad: 0, pct: 0, aplicar: 1, gracia: 120, notas: "" };
    const campo = (k, t, tipo = "text", ayuda = "") => `<label class="t2" style="display:flex;flex-direction:column;gap:3px;font-size:12px;margin:0 0 8px">${esc(t)}<input data-k="${k}" type="${tipo}" value="${esc(x[k] == null ? "" : String(x[k]))}" ${tipo === "number" ? 'step="any"' : ""}>${ayuda ? `<span style="font-size:11px">${esc(ayuda)}</span>` : ""}</label>`;
    v.innerHTML = `<h3 style="margin:0 40px 8px 0">${p ? "Editar" : "Nuevo"} plan de proveedor</h3>
      <p class="t2" style="margin:0 0 10px">La bonificación del plan se estima sobre cada compra alcanzada. Con «estimar al comprar», entra al costo el día de la compra y la nota del proveedor ajusta sólo la diferencia; al vencer el plan (hasta + días de gracia) lo no cobrado se revierte.</p>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:0 14px">
      ${campo("nombre", "Nombre del plan", "text", "por ejemplo: Panzer 1.º semestre 2026, Corteva rebate semillas 26/27")}
      ${campo("proveedor", "Proveedor (parte del nombre)", "text", "o el código en el campo de al lado")}
      ${campo("idprov", "Código de proveedor (opcional)", "number")}
      ${campo("filtro", "Artículos alcanzados (palabras, separadas por coma)", "text", "vacío = todo lo comprado a ese proveedor")}
      ${campo("desde", "Compras desde", "date")}${campo("hasta", "Compras hasta", "date")}
      ${campo("usd_unidad", "Bonificación en USD por unidad (litro, kilo, bolsa)", "number")}${campo("pct", "o en % sobre la compra", "number")}
      ${campo("gracia", "Días de gracia para recibir la nota", "number")}
      <label class="t2" style="display:flex;gap:6px;align-items:center;font-size:12px;margin:18px 0 8px"><input data-k="aplicar" type="checkbox" ${+x.aplicar ? "checked" : ""}> Estimar al comprar (recomendado)</label>
      </div>${campo("notas", "Notas")}`;
    const b = el('<button class="btn">Guardar</button>');
    b.onclick = async () => {
      const o = { ...(p ? { id: p.id } : {}) };
      v.querySelectorAll("[data-k]").forEach(i => { o[i.dataset.k] = i.type === "checkbox" ? (i.checked ? 1 : 0) : i.value; });
      try { await api("/api/costo/planes/guardar", { method: "POST", body: o }); toast("Plan guardado. Recalculá el kardex para aplicarlo."); v.cerrar(); alGuardar && alGuardar(); } catch (e) { toast(e.message); }
    };
    v.append(b);
    if (p) { const d = el('<button class="btn sec" style="margin-left:8px">Borrar</button>'); d.onclick = async () => { if (!confirm("¿Borrar el plan?")) return; await api("/api/costo/planes/borrar", { method: "POST", body: { id: p.id } }); v.cerrar(); alGuardar && alGuardar(); }; v.append(d); }
  }
  function formNC(x, grupos, alGuardar) {
    const v = ventana();
    v.innerHTML = `<h3 style="margin:0 40px 6px 0">${esc(x.comprobante)} · ${esc(x.proveedor)}</h3>
      <p class="t2" style="margin:0 0 8px">${f.fecha(x.fecha)} · ${usd(x.usd)} · «${esc(x.descr)}»</p>
      <p class="t2" style="margin:0 0 10px">Clasificación actual: <b>${esc(x.grupo_n)}</b>${x.art ? ` · artículo ${x.art} ${esc(x.articulo)}` : ""}${x.factura ? " · factura referida encontrada" : (x.fc_ref ? ` · menciona la factura ${x.fc_ref} (no encontrada con artículo)` : "")}${x.manual ? " · clasificada a mano" : ""}</p>`;
    const sel = el(`<select>${Object.entries(grupos).map(([k, n]) => `<option value="${k}"${k === x.grupo ? " selected" : ""}>${esc(n)}</option>`).join("")}<option value="auto">Volver a la clasificación automática</option></select>`);
    const art = el(`<input type="number" placeholder="código de artículo (opcional)" value="${x.art || ""}" style="width:200px">`);
    const b = el('<button class="btn">Guardar</button>');
    b.onclick = async () => { try { await api("/api/costo/nc/clasificar", { method: "POST", body: { idtr: x.idtr, ren: x.ren, grupo: sel.value, art: art.value } }); toast("Guardado. Tocá «Aplicar cambios al kardex» cuando termines."); v.cerrar(); alGuardar && alGuardar(); } catch (e) { toast(e.message); } };
    const w = el('<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"></div>'); w.append(sel, art, b); v.append(w);
    v.append(el(`<p class="dr-ayuda">Con un artículo, la nota se imputa entera a ese artículo. Sin artículo: si menciona una factura de compra se reparte entre sus renglones; si no, entre lo comprado al proveedor en el último año (los planes, entre las compras del plan).</p>`));
  }
  UI.vista({ id: "costo-nc", grupo: "Compras, stock y proveedores", modulo: "costo", titulo: "Notas de crédito y planes de proveedores",
    sub: "Clasificación de las notas de proveedores sin artículo, imputación al artículo, planes con bonificación estimada al comprar y control de lo cobrado", icono: "etiqueta", filtros: [],
    render: async root => {
      const qs = new URLSearchParams(Object.entries(ENC).filter(([, v]) => v)).toString();
      const [r, pl] = await Promise.all([api("/api/costo/nc?" + qs), api("/api/costo/planes")]);
      if (r.aviso) root.append(aviso(esc(r.aviso), "warn"));
      const R = Object.fromEntries((r.resumen || []).map(x => [x.grupo, x]));
      const imp = ["precio", "plan", "canje", "anula"].reduce((a, k) => a + (R[k] ? R[k].usd : 0), 0);
      const tot = (r.resumen || []).reduce((a, x) => a + x.usd, 0);
      const P = pl.planes || [];
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Notas sin artículo del período", v: usd(tot), s: `${f.fecha(r.desde)} a ${f.fecha(r.hasta)} · negativo = crédito` },
        { l: "Imputadas al kardex", v: usd(imp), s: "precio, planes, canje y anulaciones" },
        { l: "Fuera del kardex", v: usd(R.no_inv ? R.no_inv.usd : 0), s: "impuestos, intereses, cambio, redondeos" },
        { l: "Sin clasificar", v: R.sin ? n0(R.sin.renglones) : "0", s: R.sin ? usd(R.sin.usd) + " que no entran al costo" : "", tono: R.sin && R.sin.renglones ? "neg" : "" },
        { l: "Planes cargados", v: n0(P.length), s: `a cobrar ${usd(P.reduce((a, x) => a + (x.a_cobrar || 0), 0))}` }]));
      const bar = el(`<div style="display:flex;gap:8px;align-items:end;flex-wrap:wrap;margin:0 0 10px"></div>`);
      const d1 = el(`<input type="date" value="${r.desde || ""}">`), d2 = el(`<input type="date" value="${r.hasta || ""}">`);
      const ap = el('<button class="btn chico sec">Aplicar fechas</button>'); ap.onclick = () => { ENC.desde = d1.value; ENC.hasta = d2.value; UI.rutear(); };
      const rk = el('<button class="btn chico">Aplicar cambios al kardex</button>'); rk.onclick = () => recalcularKardex(true);
      const re = el('<button class="btn chico sec">Leer el ERP de nuevo</button>'); re.onclick = () => recalcularKardex(false);
      bar.append(d1, d2, ap, rk, re); root.append(bar);

      root.append(card("Cómo vienen las notas de proveedores sin artículo", "Tocá un grupo para ver sus notas. La regla de carga es imputar toda nota al artículo; mientras tanto, la plataforma las clasifica por la descripción.",
        tabla([{ t: "Grupo", k: "n", x: 1 }, { t: "Renglones", k: "renglones", fmt: n0 }, { t: "USD", k: "usd", fmt: usd, signo: 1 }, { t: "Tratamiento", k: "trat", x: 1 }],
          (r.resumen || []).map(x => ({ ...x, trat: { precio: "al artículo indicado, a la factura referida o a lo comprado al proveedor", plan: "a las compras del plan (o del último año)", canje: "como precio, marcado como canje", anula: "devuelve las unidades de la factura anulada", no_inv: "fuera del kardex", sin: "no entra hasta que se clasifique" }[x.grupo] })),
          { clic: x => { ENC.grupo = ENC.grupo === x.grupo ? "" : x.grupo; UI.rutear(); }, tot: x => x.grupo === ENC.grupo })));

      const cPl = card("Planes de proveedores", "Bonificación estimada sobre las compras del plan contra lo recibido en notas de crédito. Tocá un plan para editarlo.", tabla([
        { t: "Plan", k: "nombre", x: 1 }, { t: "Proveedor", k: "prov", x: 1 }, { t: "Compras desde", k: "desde", fmt: f.fecha }, { t: "hasta", k: "hasta", fmt: f.fecha },
        { t: "Compras alcanzadas", k: "compras_usd", fmt: usd }, { t: "Unidades", k: "unidades", fmt: n0 }, { t: "Estimado", k: "estimado", fmt: usd }, { t: "Recibido", k: "recibido", fmt: usd },
        { t: "Diferencia", k: "diferencia", fmt: usd, signo: 1 }, { t: "A cobrar", k: "a_cobrar", fmt: usd }, { t: "Estima al comprar", k: "ap" }, { t: "Vence", k: "cierre", fmt: f.fecha }],
        P.map(x => ({ ...x, prov: x.proveedor || ("código " + x.idprov), ap: +x.aplicar ? "sí" : "no" })), { clic: x => formPlan(x, () => UI.rutear()) }), { acc: '<button class="btn chico pri" data-nuevo-plan>Nuevo plan</button>' });
      cPl.querySelector("[data-nuevo-plan]").onclick = () => formPlan(null, () => UI.rutear());
      if (!P.length) cPl.querySelector(".cuerpo").prepend(aviso("Todavía no hay planes cargados. Cargá los planes vigentes de la campaña (Corteva, Basf, Inzira…) con el contrato de cada proveedor: desde ese momento la bonificación entra al costo al comprar y la plataforma controla lo cobrado."));
      root.append(cPl);

      root.append(card(`Notas${ENC.grupo ? ": " + esc(r.grupos[ENC.grupo]) : ""} (las 1.500 de mayor importe)`, "Tocá una nota para corregir su clasificación o indicar el artículo.", tabla([
        { t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Comprobante", k: "comprobante" }, { t: "Proveedor", k: "proveedor", x: 1 }, { t: "Descripción", k: "descr", x: 1 },
        { t: "USD", k: "usd", fmt: usd, signo: 1 }, { t: "Grupo", k: "grupo_n" }, { t: "Artículo", k: "articulo", x: 1 }, { t: "Factura", k: "fac" }, { t: "Manual", k: "man" }],
        r.filas.map(x => ({ ...x, fac: x.factura ? "encontrada" : (x.fc_ref ? "no encontrada" : ""), man: x.manual ? "sí" : "" })), { alto: 520, clic: x => formNC(x, r.grupos, () => UI.rutear()) })));

      if ((r.reparto || []).length) {
        root.append(card("Cómo se repartieron en el kardex", "USD por ejercicio. «Al stock» bajó el promedio de lo que seguía sin vender; «al costo» fue al costo de ventas del mes en que llegó la nota (en el margen por entidad vuelve a las ventas que la originaron).", tabla([
          { t: "Ejercicio", k: "e" }, { t: "Origen", k: "origen", x: 1 }, { t: "Ajustes", k: "n", fmt: n0 }, { t: "Al stock", k: "al_stock", fmt: usd, signo: 1 }, { t: "Al costo", k: "al_costo", fmt: usd, signo: 1 }],
          r.reparto.slice().sort((a, b) => b.ej - a.ej).map(x => ({ ...x, e: "EJ" + String(x.ej).slice(2) })), { alto: 360 })));
      }
    } });

  // ================================================================ stock valuado y rotación
  const verKardex = async x => {
    const v = ventana(); v.innerHTML = '<div class="cargando">Armando el kardex…</div>';
    try {
      const k = await api(`/api/costo/kardex?clave=${encodeURIComponent(x.clave)}`);
      v.innerHTML = `<h3 style="margin:0 40px 6px 0">Kardex · ${esc(k.producto || x.clave)} (${esc(x.clave)})</h3><p class="t2" style="margin:0 0 8px">${esc(k.articulos.slice(0, 6).join(" · "))}</p>`;
      v.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Movimiento", k: "linea", x: 1 }, { t: "Comprob.", k: "tipo" }, { t: "Origen", k: "contraparte", x: 1 }, { t: "Entra", k: "entrada", fmt: n2 },
        { t: "Sale", k: "salida", fmt: n2 }, { t: "Ajuste al costo", k: "ajuste", fmt: n0, signo: 1 }, { t: "Stock", k: "stock", fmt: n2 }, { t: "Valor del stock", k: "valor_stock", fmt: n0 }, { t: "Promedio", k: "promedio", fmt: n2 }],
        k.filas.slice().reverse(), { alto: 560 }));
    } catch (e) { v.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
  };
  UI.vista({ id: "costo-stock", grupo: "Compras, stock y proveedores", modulo: "costo", titulo: "Stock valuado y rotación",
    sub: "Stock al costo promedio del kardex todos los días, días de inventario, mercadería sin salida y riesgo de fin de campaña", icono: "caja", filtros: [],
    render: async root => {
      const r = await api("/api/costo/stock");
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Stock valuado al costo", v: usd(r.valor), s: `al ${f.fecha(r.hasta)} · promedio ponderado del kardex` },
        { l: "Días de inventario", v: r.dias == null ? "–" : n0(r.dias), s: `costo de lo vendido en 12 meses ${usd(r.cmv12)}` },
        { l: "Sin salida en 12 meses", v: usd(r.sin_salida), s: "capital inmovilizado a verificar con recuento", tono: r.sin_salida > 0 ? "neg" : "" },
        { l: "Más de un año de cobertura", v: usd(r.cobertura_larga), s: "tiene salida, pero alcanza para más de 365 días" },
        { l: "Semillas en riesgo de fin de campaña", v: usd(r.semillas_riesgo), s: "más de 120 días de cobertura o sin salida" },
        { l: "Existencias negativas", v: n0(r.negativos.n), s: usd(r.negativos.valor) + " vendidas sin compra suficiente" }]));
      const g1 = grafDiv(), g2 = grafDiv();
      root.append(fila(card("Stock valuado, mes a mes", "USD al cierre de cada mes, al costo promedio del kardex.", g1), card("Días de inventario", "Stock al cierre ÷ costo de lo vendido en los 12 meses anteriores × 365.", g2)));
      G.barras(g1, { cats: r.serie.map(x => x.mes), unidad: "M", series: [{ n: "Stock valuado", d: r.serie.map(x => x.valor) }] });
      G.lineas(g2, { x: r.serie.map(x => x.mes), unidad: "u", series: [{ n: "Días de inventario", d: r.serie.map(x => x.dias) }] });
      root.append(card("Por rubro", "Capital de trabajo en mercadería y su rotación.", tabla([{ t: "Rubro", k: "n", x: 1 }, { t: "Stock", k: "valor", fmt: usd }, { t: "Costo vendido 12 meses", k: "cmv12", fmt: usd },
        { t: "Días de inventario", k: "dias", fmt: n0 }, { t: "Sin salida 12 meses", k: "sin_salida", fmt: usd }, { t: "Productos", k: "claves", fmt: n0 }], r.rubros)));
      const cols = [{ t: "Clave", k: "clave" }, { t: "Producto", k: "producto", x: 1 }, { t: "Rubro", k: "rubro" }, { t: "Unidades", k: "stock", fmt: n0 }, { t: "Promedio", k: "promedio", fmt: n2 },
        { t: "Valor", k: "valor", fmt: usd }, { t: "Días de cobertura", k: "dias", fmt: n0 }, { t: "Última salida", k: "ult_salida", fmt: f.fecha }, { t: "Última entrada", k: "ult_entrada", fmt: f.fecha }];
      root.append(fila(card("Semillas en riesgo de fin de campaña", "Lo que no se vende en la campaña queda fuera de temporada: decidir precio, devolución al proveedor o canje antes del cierre.", tabla(cols, r.lista_semillas, { alto: 340, clic: verKardex })),
        card("Sin salida en el último año", "Contar y dar de baja lo que no exista (AJ− con motivo); reclamar al proveedor lo que admita devolución.", tabla(cols, r.lista_sin_salida, { alto: 340, clic: verKardex }))));
      root.append(card("Más de un año de cobertura", "Tiene salida pero el stock alcanza para más de 365 días: frenar compras de esos productos.", tabla(cols, r.lista_larga, { alto: 320, clic: verKardex })));
      root.append(card("Los 80 productos de mayor stock", "", tabla(cols, r.top, { alto: 420, clic: verKardex })));
      root.append(el(`<p class="dr-ayuda">${esc(r.nota)}</p>`));
    } });

  // ================================================================ cierre mensual del costo
  let MES = "";
  UI.vista({ id: "costo-cierre", grupo: "Cierre contable y reporting", modulo: "costo", titulo: "Cierre mensual del costo",
    sub: "Costo del mes ya calculado por el kardex: controles con semáforo, pendientes, notas de proveedores, integraciones de planta y congelamiento del mes", icono: "check", filtros: [],
    render: async root => {
      const r = await api("/api/costo/cierre" + (MES ? "?mes=" + MES : ""));
      MES = r.mes;
      const bar = el(`<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:0 0 10px"></div>`);
      bar.append(el('<span class="t2">Mes</span>'), selector(r.meses.map(m => ({ v: m, t: m })), r.mes, v => { MES = v; UI.rutear(); }, 140));
      const cg = el(`<button class="btn chico pri">${r.congelado ? "Volver a congelar el mes" : "Congelar el mes"}</button>`);
      cg.onclick = async () => { const n = prompt(`Congelar ${r.mes}: guarda la venta, el costo y el margen de este mes. Los ajustes posteriores se van a mostrar aparte. Nota (opcional):`, ""); if (n === null) return;
        try { await api("/api/costo/cierre/congelar", { method: "POST", body: { mes: r.mes, notas: n } }); toast("Mes congelado"); UI.rutear(); } catch (e) { toast(e.message); } };
      const rk = el('<button class="btn chico">Leer el ERP y recalcular</button>'); rk.onclick = () => recalcularKardex(false);
      bar.append(cg, rk); root.append(bar);
      if (r.congelado) root.append(aviso(`Mes congelado el ${f.fecha(r.congelado.fecha)} por ${esc(r.congelado.usuario || "")}: costo ${usd(r.congelado.costo)}, margen ${usd(r.congelado.margen)}. ${r.despues_del_cierre && Math.abs(r.despues_del_cierre.costo) > 1 ? `Desde entonces el costo del mes cambió ${usd(r.despues_del_cierre.costo)} (datos cargados después del cierre).` : "Sin cambios desde el cierre."}`, "ok"));
      root.insertAdjacentHTML("beforeend", kpis([
        { l: `Venta de insumos ${r.mes}`, v: usd(r.ventas), s: "facturas, notas de crédito y débito" },
        { l: "Costo por kardex", v: usd(r.costo), s: `de lo vendido ${usd(r.costo_ventas)} + ajustes ${usd(r.costo - r.costo_ventas)}` },
        { l: "Margen", v: usd(r.margen), s: pct(r.margen_pct) + " sobre la venta" },
        { l: "Costo que graba el sistema", v: usd(r.costo_erp), s: "costo de lista en cada factura" },
        { l: "Ajustes de compras de meses anteriores", v: usd(r.ajustes_previos), s: "notas de crédito llegadas este mes por mercadería ya vendida" },
        { l: "Stock al cierre", v: usd(r.stock), s: "al costo promedio" }]));
      root.append(card("Controles del cierre", "Reemplazan a la planilla: cada uno se calcula solo. Rojo = resolver antes de congelar el mes.", tabla([
        { t: "", k: "sem", html: 1 }, { t: "Control", k: "n", x: 1 }, { t: "Resultado", k: "res" }, { t: "Detalle", k: "detalle", x: 1 }],
        r.controles.map(x => ({ ...x, sem: punto(x.estado), res: x.valor == null ? "–" : (x.pct ? pct(x.valor) : n0(x.valor)) })))));
      const lin = Object.entries(r.lineas).filter(([, v]) => Math.abs(v) > 0.5).map(([n, v]) => ({ n, v }));
      const izq = card("Composición del costo del mes", "USD por línea del kardex.", tabla([{ t: "Línea", k: "n", x: 1 }, { t: "USD", k: "v", fmt: usd, signo: 1 }], lin.concat([{ n: "Costo por kardex", v: r.costo, tot: 1 }]), { tot: x => !!x.tot }));
      const der = card("Pendientes al cierre (según el cierre mensual del sistema)", "Valuados al costo del sistema. Son los documentos que la planilla concilia a mano entre existencia física y contable.",
        r.pendientes ? tabla([{ t: "Pendiente", k: "n", x: 1 }, { t: "USD", k: "usd", fmt: usd }], r.pendientes) : aviso("El sistema todavía no generó el cierre de ese mes."));
      root.append(fila(izq, der));
      if ((r.nc_mes || []).length) root.append(card("Notas de proveedores sin artículo del mes", "Clasificación automática; las «sin clasificar» se corrigen en Compras, stock y proveedores → Notas de crédito y planes.",
        tabla([{ t: "Grupo", k: "n", x: 1 }, { t: "Renglones", k: "renglones", fmt: n0 }, { t: "USD", k: "usd", fmt: usd, signo: 1 }], r.nc_mes)));
      if ((r.ventas_bajo_costo || []).length) root.append(card("Ventas debajo del costo", "Las 40 de mayor pérdida. Tocá una para ver la factura.", tabla([
        { t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Artículo", k: "articulo", x: 1 }, { t: "Cantidad", k: "cant", fmt: n2 }, { t: "Venta", k: "venta", fmt: usd }, { t: "Costo kardex", k: "costo", fmt: usd }, { t: "Pérdida", k: "perdida", fmt: usd }],
        r.ventas_bajo_costo, { alto: 340, clic: x => UI.drill && UI.drill.ficha ? UI.drill.ficha("factura", x.idtr) : null })));
      root.append(card("Integraciones de planta (combustibles y granos)", "Lo que la telemetría de tanques y la planta de granos tienen que cargar en el ERP para que el kardex mida litros y kilos sin carga manual.", tabla([
        { t: "", k: "sem", html: 1 }, { t: "Dato", k: "n", x: 1 }, { t: "Hoy", k: "res" }, { t: "Qué falta", k: "que", x: 1 }],
        r.integraciones.map(x => ({ ...x, sem: punto(x.estado), res: x.valor == null ? "–" : (x.pct ? pct(x.valor) : n0(x.valor)) })))));
      root.append(el(`<p class="dr-ayuda">Calendario: día 1, corte y lista de pendientes; días 1 y 2, administración resuelve lo que el sistema marcó y se cargan las notas de crédito llegadas; día 3, revisión de controles y congelamiento. Los ajustes que lleguen después de congelar un mes van al mes en curso y se muestran como «ajustes de compras de meses anteriores».</p>`));
    } });
})();
