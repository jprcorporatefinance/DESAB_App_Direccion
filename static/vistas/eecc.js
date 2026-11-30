/* Cierre mensual automático (reemplaza la planilla ancha), estados contables por período con drill-down y comparación del costo
   kardex contra el contable en toda la historia (noviembre 2026). Backend: cierre/mensual.py y cierre/periodos.py. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, toast } = UI;
  const usd = x => f.usd(x), pct = x => x == null ? "–" : f.P(x, 1), n0 = x => f.N(x, 0), k0 = x => f.K(x, 0);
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
  const selector = (opts, val, onch, ancho = 200) => {
    const s = el(`<select style="max-width:${ancho}px">${opts.map(o => `<option value="${esc(o.v)}"${o.v === val ? " selected" : ""}>${esc(o.t)}</option>`).join("")}</select>`);
    s.onchange = () => onch(s.value); return s;
  };
  const lab = (t, x) => { const d = el(`<label class="t2" style="display:flex;flex-direction:column;gap:3px;font-size:12px">${esc(t)}</label>`); d.append(x); return d; };
  const barra = () => el(`<div class="card" style="display:flex;flex-wrap:wrap;gap:10px;align-items:end;padding:10px 12px"></div>`);
  const mesesAtras = (n) => { const out = [], d = new Date(); d.setDate(1); for (let i = 0; i < n; i++) { d.setMonth(d.getMonth() - 1); out.push(d.toISOString().slice(0, 7)); } return out; };
  // tabla genérica para las filas de detalle de un control (columnas = claves del primer registro)
  const NOMBRES = { articulo: "Artículo", rubro: "Rubro", stock: "Stock", promedio: "Promedio USD", precio_venta: "Precio de venta USD", desvalorizacion: "Desvalorización USD",
    valor_inicial: "Valor inicial", valor_final: "Valor final", variacion: "Variación", cuenta: "Cuenta", nombre: "Nombre", concepto: "Concepto", asientos: "Asientos",
    usd: "USD", ars: "Pesos", cant: "Cantidad", precio: "Precio USD", origen: "Origen del precio", saldo_ars: "Saldo $", saldo_usd: "Saldo USD", fecha: "Fecha",
    idtr: "Transacción", venta: "Venta", costo: "Costo", perdida: "Pérdida" };
  const tablaAuto = (filas, alto = 420) => {
    if (!filas || !filas.length) return el('<p class="dr-ayuda">Sin detalle.</p>');
    const ks = Object.keys(filas[0]);
    return tabla(ks.map(k => ({ t: NOMBRES[k] || k, k, x: typeof filas[0][k] === "string" ? 1 : 0,
      fmt: typeof filas[0][k] === "number" ? (["cant", "stock", "asientos", "idtr"].includes(k) ? (v => f.N(v, k === "cant" || k === "stock" ? 2 : 0)) : (v => f.N(v, ["promedio", "precio", "precio_venta"].includes(k) ? 2 : 0))) : null })), filas, { alto });
  };
  const fmtCtl = (c) => { const v = c.valor; if (v == null) return "–"; if (c.fmt === "pct") return pct(v); if (c.fmt === "n") return n0(v); if (c.fmt === "txt") return ""; if (c.fmt === "ars") return "$ " + n0(v); return usd(v); };

  // ================================================================ cierre mensual automático
  const CM = { mes: "", leer: true };
  let sondeo = null;
  UI.vista({ id: "cierre-mensual", grupo: "Cierre y reporting", modulo: "cierre", titulo: "Cierre mensual automático",
    sub: "Un botón procesa el mes como la planilla ancha: kardex, controles cruzados con alarmas, devengamientos, asientos propuestos y estados del mes", icono: "check", filtros: [],
    render: async root => {
      const r = await api("/api/cierre/mensual" + (CM.mes ? "?mes=" + CM.mes : ""));
      CM.mes = r.mes;
      const e = r.estado || {};
      // barra de acciones
      const b = barra();
      const meses = [...new Set([r.ultimo_mes, ...r.historia.map(h => h.mes), ...mesesAtras(18)])].sort().reverse();
      b.append(lab("Mes", selector(meses.map(m => ({ v: m, t: f.mes(m) + (r.historia.some(h => h.mes === m) ? " · procesado" : "") })), CM.mes, v => { CM.mes = v; UI.rutear(); }, 200)));
      const chk = el(`<label style="display:flex;gap:6px;align-items:center;font-size:12.5px"><input type="checkbox" ${CM.leer ? "checked" : ""}> Leer el ERP antes (3 a 6 minutos)</label>`);
      chk.querySelector("input").onchange = ev => { CM.leer = ev.target.checked; };
      const bp = el(`<button class="btn"${e.corriendo ? " disabled" : ""}>${e.corriendo ? "Procesando…" : "Procesar el mes"}</button>`);
      bp.onclick = async () => {
        try { await api("/api/cierre/mensual/procesar", { method: "POST", body: { mes: CM.mes, leer_erp: CM.leer } }); toast("Proceso iniciado"); UI.rutear(); }
        catch (x) { toast(x.message); }
      };
      const bx = el(`<a class="btn sec chico" href="/api/cierre/mensual/excel?mes=${CM.mes}">Bajar asientos y controles (Excel)</a>`);
      const bc = el(`<button class="btn sec chico">Cerrar el mes</button>`);
      bc.onclick = () => {
        const v = ventana();
        v.append(el(`<h3>Cerrar ${esc(f.mes(CM.mes))}</h3>`), el(`<p class="dr-ayuda">Quedan congelados los controles y el costo del mes. Si hay alarmas en rojo, escribí la justificación (al menos 20 caracteres). Todos los asientos tienen que estar aprobados, rechazados o cargados.</p>`));
        const ta = el(`<textarea rows="4" style="width:100%" placeholder="Notas del cierre"></textarea>`), ok = el(`<button class="btn">Cerrar el mes</button>`);
        ok.onclick = async () => { try { await api("/api/cierre/mensual/cerrar", { method: "POST", body: { mes: CM.mes, notas: ta.value } }); v.cerrar(); toast("Mes cerrado"); UI.rutear(); } catch (x) { toast(x.message); } };
        v.append(ta, ok);
      };
      b.append(chk, bp, bx, bc); root.append(b);
      if (r.cerrado) root.append(aviso(`Mes cerrado por ${esc(r.cerrado.usuario)} el ${f.fecha(r.cerrado.fecha)}. ${esc(r.cerrado.notas || "")}`, "ok"));
      // progreso
      if (e.corriendo || (e.pasos && e.pasos.length && e.mes === CM.mes && !r.corrida)) {
        const pr = el(`<div class="card" style="padding:12px 14px"><b>${e.corriendo ? "Procesando" : "Último proceso"} ${esc(f.mes(e.mes || CM.mes))}</b><ol style="margin:8px 0 0 18px;font-size:13px">${(e.pasos || []).map(p => `<li>${esc(p.hora)} · ${esc(p.t)}</li>`).join("")}</ol>${e.error ? `<p class="neg">${esc(e.error)}</p>` : ""}</div>`);
        root.append(pr);
      }
      clearTimeout(sondeo);
      if (e.corriendo) sondeo = setTimeout(() => { if (document.body.contains(root)) UI.rutear(); }, 4000);
      if (!r.corrida) { root.append(aviso("Este mes todavía no se procesó. Tocá «Procesar el mes».")); return; }
      const C = r.corrida, s = C.resumen;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Venta de insumos y combustibles", v: usd(s.ventas), s: f.mes(C.mes) },
        { l: "Costo por kardex", v: usd(s.costo_kardex), s: `contable ${usd(s.costo_contable)}` },
        { l: "Margen kardex", v: pct(s.margen_kardex), s: `contable ${pct(s.margen_contable)}` },
        { l: "Alarmas", v: String(s.alarmas), s: `${s.advertencias} advertencias · ${s.ok} controles bien`, tono: s.alarmas ? "neg" : "pos" },
        { l: "Asientos propuestos", v: String(r.asientos.filter(a => a.estado === "propuesto").length), s: `${r.asientos.filter(a => a.estado === "aprobado").length} aprobados · ${r.asientos.filter(a => a.estado === "cargado").length} cargados` }]));
      root.append(el(`<p class="dr-ayuda">Procesado el ${f.fecha(C.fecha)} a las ${esc(String(C.fecha).slice(11, 16))} por ${esc(C.usuario)} en ${n0(C.segundos)} segundos · cambio de cierre ${f.N(C.tc, 2)}.</p>`));
      if (s.alarmas) root.append(aviso(`<b>${s.alarmas} controles no cruzan.</b> Revisalos antes de aprobar los asientos; para cerrar el mes con alarmas hay que justificarlas.`, "error"));
      // controles
      const grupos = [...new Set(C.controles.map(c => c.grupo))];
      const tc = el(`<table class="tabla" style="width:100%"><thead><tr><th></th><th>Control</th><th>Hoja de la planilla ancha</th><th style="text-align:right">Valor</th><th>Detalle</th></tr></thead><tbody></tbody></table>`);
      const tb = tc.querySelector("tbody");
      grupos.forEach(g => {
        tb.insertAdjacentHTML("beforeend", `<tr><td colspan="5" style="background:var(--surface-2);font-weight:600;padding:6px 8px">${esc(g)}</td></tr>`);
        C.controles.filter(c => c.grupo === g).forEach(c => {
          const tr = el(`<tr style="cursor:${c.filas && c.filas.length ? "pointer" : "default"}"><td>${punto(c.estado)}</td><td>${esc(c.n)}</td><td class="t2">${esc(c.hoja || "")}</td>
            <td style="text-align:right;white-space:nowrap">${fmtCtl(c)}</td><td class="t2" style="font-size:12.5px">${esc(c.detalle)}${c.filas && c.filas.length ? ` <u>ver ${c.filas.length}</u>` : ""}</td></tr>`);
          if (c.filas && c.filas.length) tr.onclick = () => { const v = ventana(); v.append(el(`<h3>${esc(c.n)}</h3>`), el(`<p class="dr-ayuda">${esc(c.detalle)}</p>`), tablaAuto(c.filas, 520)); };
          tb.append(tr);
        });
      });
      const cc = el('<div style="overflow:auto"></div>'); cc.append(tc);
      root.append(card("Controles cruzados", "Los mismos que hoy se hacen a mano en la planilla ancha, sobre los datos del ERP. Rojo = no cruza (alarma); amarillo = revisar; tocá un control con detalle para verlo.", cc));
      // margen por rubro
      const mr = C.margen_rubro.map(x => ({ n: `${x.cond} · ${x.rubro}`, v: x.mes.venta, c: x.mes.costo, m: x.mes.margen, p: x.mes.pct, pa: x.acum.pct, pan: x.anterior.pct, va: x.acum.venta }));
      root.append(card("Margen por rubro (kardex)", "Del mes, acumulado del ejercicio y mismo acumulado del ejercicio anterior. Hoja «Margen por Rubro».", tabla([
        { t: "Condición y rubro", k: "n", x: 1 }, { t: "Venta del mes", k: "v", fmt: usd }, { t: "Costo del mes", k: "c", fmt: usd }, { t: "Margen del mes", k: "m", fmt: usd, signo: 1 },
        { t: "% del mes", k: "p", fmt: pct }, { t: "Venta acumulada", k: "va", fmt: usd }, { t: "% acumulado", k: "pa", fmt: pct }, { t: "% año anterior", k: "pan", fmt: pct }], mr, { alto: 380 })));
      pintarAsientos(root, r, C);
      // estados del mes
      const ek = C.estados.kardex || [], ec = C.estados.contable || [];
      const filasE = ec.map((x, i) => ({ n: x.n, c: x.v, k: (ek.find(y => y.n === x.n) || {}).v, tot: x.total ? 1 : 0 }));
      root.append(fila(card("Resultado del mes: contable contra kardex", "USD. La base kardex reemplaza el costo de insumos y combustibles por el del kardex y saca las bonificaciones de planes que el kardex ya bajó del costo.",
        tabla([{ t: "Línea", k: "n", x: 1 }, { t: "Contable", k: "c", fmt: usd, signo: 1 }, { t: "Kardex", k: "k", fmt: usd, signo: 1 }], filasE, { alto: 460, tot: x => !!x.tot })),
        card("RECPAM e intereses del mes", "Estimaciones de gestión.", el(`<div style="font-size:13.5px;line-height:1.6">${C.recpam ? `<p><b>RECPAM estimado del mes:</b> ${usd(C.recpam.recpam_usd)} (inflación ${pct(C.recpam.inflacion)} sobre una posición monetaria neta en pesos de $ ${n0(C.recpam.posicion_ars)}). El registro formal es la reexpresión del cierre de ejercicio (pantalla «Estados contables (RT 54)»).</p>` : "<p>Sin índice de inflación para el mes.</p>"}
          ${C.compras_plazo ? `<p><b>Compras financiadas por proveedores:</b> ${n0(C.compras_plazo.nuevas)} del mes; interés implícito segregado ${usd(C.compras_plazo.segregado)}; devengado en el mes ${usd(C.compras_plazo.devengado)} (${n0(C.compras_plazo.n)} compras vivas).</p>` : ""}</div>`))));
    } });

  const ESTADOS_A = { propuesto: "#EF6C00", aprobado: "#2E7D32", cargado: "#1565C0", rechazado: "#9AA0A6" };
  function pintarAsientos(root, r, C) {
    const cont = el("<div></div>");
    if (!r.asientos.length) cont.append(el('<p class="dr-ayuda">No hay asientos para proponer este mes.</p>'));
    r.asientos.forEach(a => {
      const tc = a.tc || C.tc || 0;
      const box = el(`<div style="border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:0 0 12px"></div>`);
      box.append(el(`<div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><b>${esc(a.concepto)}</b><span class="t2">${f.fecha(a.fecha)}</span>
        <span style="background:${ESTADOS_A[a.estado] || "#999"};color:#fff;border-radius:10px;padding:1px 8px;font-size:11.5px">${esc(a.estado)}</span>
        <span class="t2">${usd(a.usd)} · $ ${n0(a.usd * tc)}</span>${a.resuelto_por ? `<span class="t2">por ${esc(a.resuelto_por)}</span>` : ""}</div>`));
      const lineas = a.lineas.map(l => ({ ...l, debe_ars: l.debe * tc, haber_ars: l.haber * tc }));
      lineas.push({ cuenta: "", nombre: "Totales", debe: lineas.reduce((s, x) => s + x.debe, 0), haber: lineas.reduce((s, x) => s + x.haber, 0),
        debe_ars: lineas.reduce((s, x) => s + x.debe_ars, 0), haber_ars: lineas.reduce((s, x) => s + x.haber_ars, 0), tot: 1 });
      box.append(tabla([{ t: "Cuenta", k: "cuenta", x: 1 }, { t: "Nombre", k: "nombre", x: 1 }, { t: "Debe USD", k: "debe", fmt: v => v ? n0(v) : "" },
        { t: "Haber USD", k: "haber", fmt: v => v ? n0(v) : "" }, { t: "Debe $", k: "debe_ars", fmt: v => v ? n0(v) : "" }, { t: "Haber $", k: "haber_ars", fmt: v => v ? n0(v) : "" },
        { t: "Nota", k: "nota", x: 1 }], lineas, { alto: 360, tot: x => !!x.tot }));
      box.append(el(`<p class="dr-ayuda" style="white-space:pre-line">${esc(a.calculo || "")}</p>`));
      if (a.registrado && a.registrado.length) {
        const prop = {}; a.lineas.forEach(l => { prop[l.cuenta] = (prop[l.cuenta] || 0) + l.debe - l.haber; });
        const filas = a.registrado.map(x => ({ cuenta: x.cuenta, nombre: x.nombre, reg: x.usd, prop: prop[x.cuenta] || 0, dif: (prop[x.cuenta] || 0) - x.usd }));
        Object.keys(prop).filter(k => !a.registrado.some(x => x.cuenta === k)).forEach(k => filas.push({ cuenta: k, nombre: (a.lineas.find(l => l.cuenta === k) || {}).nombre, reg: 0, prop: prop[k], dif: prop[k] }));
        const det = el(`<details><summary class="t2" style="cursor:pointer">Comparar con lo cargado a mano este mes (planilla ancha): ${a.registrado.length} cuentas</summary></details>`);
        det.append(tabla([{ t: "Cuenta", k: "cuenta", x: 1 }, { t: "Nombre", k: "nombre", x: 1 }, { t: "Registrado USD", k: "reg", fmt: n0, signo: 1 },
          { t: "Propuesto USD", k: "prop", fmt: n0, signo: 1 }, { t: "Diferencia", k: "dif", fmt: n0, signo: 1 }], filas, { alto: 320 }));
        box.append(det);
      }
      const acc = el('<div style="display:flex;gap:8px;margin-top:6px"></div>');
      const boton = (t, est, cls = "sec") => { const x = el(`<button class="btn chico ${cls}">${t}</button>`);
        x.onclick = async () => { try { await api("/api/cierre/mensual/asiento", { method: "POST", body: { id: a.id, estado: est } }); toast(`Asiento ${est}`); UI.rutear(); } catch (z) { toast(z.message); } }; return x; };
      if (a.estado === "propuesto") acc.append(boton("Aprobar", "aprobado", ""), boton("Rechazar", "rechazado"));
      if (a.estado === "aprobado") acc.append(boton("Marcar cargado en Clarion", "cargado", ""), boton("Volver a propuesto", "propuesto"));
      if (a.estado === "rechazado") acc.append(boton("Volver a propuesto", "propuesto"));
      box.append(acc); cont.append(box);
    });
    root.append(card("Asientos propuestos y devengamientos", "Mismo formato que los asientos que hoy se cargan a mano (COSTO PROPIO, COSTO CMB, PEND DE LIQUIDAR CYO y sus reversos) más los devengamientos nuevos. Circuito: propuesto → aprobado por otra persona → cargado en Clarion. Se bajan a Excel para cargarlos.", cont));
  }

  // ================================================================ estados contables por período con drill-down
  const EP = { estado: "er", per: "mes", base: "contable", moneda: "usd", desde: (UI.embed && UI.embed.desde()) || "", hasta: (UI.embed && UI.embed.desde() && UI.embed.hasta()) || "", vert: false, abiertos: new Set() };
  UI.vista({ id: "eecc-periodos", grupo: "Cierre y reporting", modulo: "cierre", titulo: "Estados contables por período",
    sub: "Resultado y situación patrimonial por mes, trimestre o ejercicio, con apertura rubro → familia → subfamilia → cuenta → asientos, en base contable o kardex", icono: "tabla", filtros: [],
    render: async root => {
      const qs = new URLSearchParams(Object.entries({ estado: EP.estado, per: EP.per, base: EP.base, moneda: EP.moneda, desde: EP.desde, hasta: EP.hasta }).filter(([, v]) => v)).toString();
      let r;
      try { r = await api("/api/cierre/periodos?" + qs); } catch (x) { root.append(aviso(esc(x.message), "error")); EP.desde = ""; return; }
      EP.desde = r.desde; EP.hasta = r.hasta; EP.moneda = r.moneda;
      const b = barra();
      b.append(lab("Estado", selector([{ v: "er", t: "Estado de resultados" }, { v: "esp", t: "Situación patrimonial" }], EP.estado, v => { EP.estado = v; UI.rutear(); }, 190)));
      b.append(lab("Apertura", selector([{ v: "mes", t: "Mensual" }, { v: "trim", t: "Trimestral (del ejercicio)" }, { v: "ej", t: "Anual (ejercicio julio–junio)" }], EP.per, v => {
        EP.per = v; EP.desde = ""; UI.rutear(); }, 200)));
      b.append(lab("Base del costo", selector([{ v: "contable", t: "Contable (libros)" }, { v: "kardex", t: "Kardex (procedimiento nuevo)" }], EP.base, v => { EP.base = v; if (v === "kardex") EP.moneda = "usd"; UI.rutear(); }, 210)));
      b.append(lab("Moneda", selector([{ v: "usd", t: "Dólares" }, { v: "ars", t: "Pesos nominales" }], EP.moneda, v => { EP.moneda = v; if (v === "ars") EP.base = "contable"; UI.rutear(); }, 150)));
      const d1 = el(`<input type="month" value="${r.desde}" min="${r.rango.desde}" max="${r.rango.hasta}">`), d2 = el(`<input type="month" value="${r.hasta}" min="${r.rango.desde}" max="${r.rango.hasta}">`);
      b.append(lab("Desde", d1), lab("Hasta", d2));
      const ap = el('<button class="btn chico">Aplicar</button>'); ap.onclick = () => { EP.desde = d1.value; EP.hasta = d2.value; UI.rutear(); };
      const ab = el('<button class="btn chico sec">Abrir todo</button>'), ce = el('<button class="btn chico sec">Cerrar todo</button>');
      b.append(ap, ab, ce);
      if (EP.estado === "er") { const v = el(`<label style="display:flex;gap:6px;align-items:center;font-size:12.5px"><input type="checkbox" ${EP.vert ? "checked" : ""}> % sobre ventas</label>`);
        v.querySelector("input").onchange = ev => { EP.vert = ev.target.checked; UI.rutear(); }; b.append(v); }
      root.append(b);
      if (EP.base === "kardex") root.append(aviso(`Base kardex: el costo de insumos y combustibles es el del kardex desde ${f.mes(r.kardex_desde)}; las bonificaciones de planes ya están dentro del costo desde jul-19; las existencias de insumos y combustibles son las del kardex y lo que no coincide con la contabilidad queda en «Diferencia de medición kardex – contable a conciliar».`));
      if (EP.moneda === "usd") root.append(el(`<p class="dr-ayuda">Dólares: cada asiento a su cambio; las partidas monetarias en pesos se remiden al dólar de cierre de cada mes (la diferencia va a resultados financieros como resultado por exposición). Para los estados oficiales en moneda homogénea (RT 54) usá «Estados contables (RT 54)».</p>`));
      const cols = r.columnas, vent = r.ventas;
      const fmt = (v, i) => v == null ? "" : (EP.vert && vent && vent[i] ? f.P(v / vent[i], 1) : f.K(v, 0));
      // gráfico
      const g = grafDiv();
      const busca = n => r.filas.find(x => x.n === n);
      if (EP.estado === "er") {
        const s = ["Ventas netas de bienes y servicios", "Resultado bruto de ventas y servicios", "Resultado del ejercicio"].map(n => busca(n)).filter(Boolean);
        G.barras(g, { cats: cols.map(c => c.t), unidad: "M", series: s.map(x => ({ n: x.n.replace(" de bienes y servicios", "").replace(" de ventas y servicios", ""), d: x.v })) });
      } else {
        const s = ["Total del activo", "Total del pasivo", "Total patrimonio neto"].map(n => busca(n)).filter(Boolean);
        G.lineas(g, { x: cols.map(c => c.t), unidad: "M", series: s.map(x => ({ n: x.n, d: x.v })), xFmt: v => v });
      }
      root.append(card(EP.estado === "er" ? "Ventas, resultado bruto y resultado" : "Activo, pasivo y patrimonio", `${EP.moneda === "usd" ? "USD" : "Pesos nominales"} · base ${EP.base}`, g));
      // tabla árbol
      const t = el(`<table class="tabla eecc" style="width:100%;font-size:12.5px"><thead><tr><th style="min-width:320px;text-align:left">${EP.estado === "er" ? "Línea / familia / subfamilia / cuenta" : "Rubro / familia / subfamilia / cuenta"}</th>${cols.map(c => `<th style="text-align:right;white-space:nowrap">${esc(c.t)}</th>`).join("")}</tr></thead><tbody></tbody></table>`);
      const tb = t.querySelector("tbody");
      const pintar = () => {
        tb.innerHTML = "";
        const fila_ = (n, padre) => {
          const tiene = n.hijos && n.hijos.length, abierto = EP.abiertos.has(n.id);
          const neg = n.v.map(v => v != null && v < 0);
          const estilo = n.titulo ? "background:var(--surface-2);font-weight:700" : n.total ? `font-weight:700;border-top:1px solid var(--line-2)${n.total === "fin" ? ";background:var(--surface-2)" : ""}` : n.nivel === 0 ? "font-weight:600" : "";
          const tr = el(`<tr style="${estilo}"><td style="padding-left:${8 + 18 * (n.nivel || 0)}px;cursor:${tiene || n.cta || (n.id || "").includes("K") ? "pointer" : "default"}">${tiene ? (abierto ? "▾ " : "▸ ") : (n.nivel ? "· " : "")}${esc(n.n)}${n.cod ? ` <span class="t2" style="font-size:11px">${esc(n.cod)}</span>` : ""}${n.cta && !tiene && !String(n.cta).includes(":") && n.cta.length > 4 ? ` <span class="t2" style="font-size:11px">${esc(n.cta)}</span>` : ""}</td>
            ${n.v.map((v, i) => `<td style="text-align:right;white-space:nowrap" class="${neg[i] ? "neg" : ""}">${n.titulo ? "" : fmt(v, i)}</td>`).join("")}</tr>`);
          tr.firstElementChild.onclick = () => {
            if (tiene) { abierto ? EP.abiertos.delete(n.id) : EP.abiertos.add(n.id); pintar(); return; }
            const cta = n.cta || (n.id || "").split("|").slice(1).join("|");
            if (cta) detalle(cta, n.n);
          };
          tb.append(tr);
          if (tiene && abierto) n.hijos.forEach(h => fila_(h, n));
        };
        r.filas.forEach(n => fila_(n));
        if (r.control) tb.insertAdjacentHTML("beforeend", `<tr><td class="t2" style="padding-left:8px">Control: activo − pasivo − patrimonio</td>${r.control.map(v => `<td style="text-align:right" class="${Math.abs(v) > 1 ? "neg" : "pos"}">${f.N(v, 0)}</td>`).join("")}</tr>`);
      };
      const detalle = async (cta, nombre) => {
        const v = ventana(); v.append(el(`<h3>${esc(nombre)}</h3>`), el(`<p class="dr-ayuda">${esc(f.mes(r.desde))} a ${esc(f.mes(r.hasta))}${EP.estado === "esp" ? " · movimientos del período (el saldo es el acumulado)" : ""}. Cargando…</p>`));
        try {
          if (/^K[PCS]:/.test(cta)) {
            const k = await api(`/api/cierre/periodos/kardex?clave=${encodeURIComponent(cta)}&desde=${r.desde}&hasta=${r.hasta}`);
            v.lastChild.textContent = k.tipo === "stock" ? `Existencias valuadas por el kardex al cierre de ${f.mes(r.hasta)}: ${usd(k.total)}` : `Costo por kardex del período: ${usd(k.total)} sobre una venta de ${usd(k.venta)}`;
            v.append(tabla(k.tipo === "stock" ? [{ t: "Artículo", k: "articulo", x: 1 }, { t: "Clave", k: "clave", x: 1 }, { t: "Stock", k: "stock", fmt: x => f.N(x, 2) }, { t: "Promedio USD", k: "promedio", fmt: x => f.N(x, 2) }, { t: "Valor USD", k: "valor", fmt: n0 }]
              : [{ t: "Artículo", k: "articulo", x: 1 }, { t: "Cantidad vendida", k: "cant", fmt: x => f.N(x, 2) }, { t: "Venta USD", k: "venta", fmt: n0 }, { t: "Costo kardex USD", k: "costo", fmt: n0 }, { t: "Margen %", k: "margen_pct", fmt: pct }], k.filas, { alto: 520 }));
            return;
          }
          if (!/^[0-9.]+$/.test(cta)) { v.lastChild.textContent = "Fila calculada por la plataforma: no tiene asientos propios."; return; }
          const a = await api(`/api/cierre/periodos/asientos?cta=${encodeURIComponent(cta)}&desde=${r.desde}&hasta=${r.hasta}`);
          v.lastChild.textContent = `${a.n} renglones${a.limite ? " (los 1.000 de mayor importe)" : ""} · ${usd(a.usd)} · $ ${n0(a.ars)}`;
          v.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Asiento", k: "nro", fmt: n0 }, { t: "Concepto", k: "concepto", x: 1 }, { t: "USD", k: "usd", fmt: n0, signo: 1 },
            { t: "Pesos", k: "ars", fmt: n0, signo: 1 }, { t: "Usuario", k: "usuario", x: 1 }], a.filas, { alto: 540, clic: x => UI.drill && UI.drill.operacion ? UI.drill.operacion("asiento", x.idasiento) : null }));
        } catch (x) { v.lastChild.textContent = x.message; }
      };
      ab.onclick = () => { const rec = n => { if (n.hijos && n.hijos.length) { EP.abiertos.add(n.id); n.hijos.forEach(rec); } }; r.filas.forEach(rec); pintar(); };
      ce.onclick = () => { EP.abiertos.clear(); pintar(); };
      pintar();
      const w = el('<div style="overflow:auto;max-height:72vh"></div>'); w.append(t);
      root.append(card(EP.estado === "er" ? "Estado de resultados" : "Estado de situación patrimonial", `${EP.vert ? "% sobre las ventas netas" : `miles de ${EP.moneda === "usd" ? "dólares" : "pesos"}`}. Tocá una línea para abrirla; en la cuenta, para ver sus asientos (o los artículos, en las filas del kardex).`, w));
    } });

  // ================================================================ costo kardex contra contable: toda la historia
  const CH = { ej: null };
  UI.vista({ id: "costo-historia", grupo: "Cierre y reporting", modulo: "cierre", titulo: "Costo por kardex contra costo contable: toda la historia",
    sub: "El procedimiento nuevo aplicado a cada mes desde julio de 2012, comparado con el costo que registró la contabilidad", icono: "grafico", filtros: [],
    render: async root => {
      const r = await api("/api/cierre/costo_historia");
      const E = r.ejercicios.filter(x => x.meses >= 1), M = r.mensual;
      const cerr = E.filter(x => x.meses === 12);
      const tk = cerr.reduce((s, x) => s + x.costo_kardex, 0), tc = cerr.reduce((s, x) => s + x.costo_contable_neto_bonif, 0), tv = cerr.reduce((s, x) => s + x.ventas, 0);
      CH.ej = CH.ej || (cerr.length ? cerr[cerr.length - 1].ej : E[E.length - 1].ej);
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Ejercicios completos comparados", v: String(cerr.length), s: `${f.mes(r.desde)} a ${f.mes(r.hasta)}` },
        { l: "Costo por kardex acumulado", v: usd(tk), s: `margen ${pct(tv ? 1 - tk / tv : null)}` },
        { l: "Costo contable acumulado", v: usd(tc), s: `neto de bonificaciones de planes · margen ${pct(tv ? 1 - tc / tv : null)}` },
        { l: "Diferencia acumulada", v: usd(tk - tc), s: `${pct(tc ? (tk - tc) / tc : null)} del costo contable`, tono: Math.abs(tk - tc) / tc < 0.02 ? "pos" : "" },
        { l: "Ejercicios dentro de ±2 %", v: `${cerr.filter(x => Math.abs(x.dif_pct || 0) <= 0.02).length} de ${cerr.length}`, s: "brecha anual del costo" }]));
      root.append(aviso(`Costo contable = cuentas de costo de insumos y combustibles (5.1.01.01/02/03/04/12 y 5.1.09.10) menos, desde jul-19, las bonificaciones de planes que la contabilidad registra como ingreso (4.1.06.01) y el kardex baja del costo. Las brechas mensuales son normales: la contabilidad ajusta el inventario por recuento; lo que importa es la brecha anual.`));
      const g1 = grafDiv(), g2 = grafDiv(), g3 = grafDiv(), g4 = grafDiv(), g5 = grafDiv(), g6 = grafDiv();
      root.append(card("Costo mes a mes", "USD. Kardex (cada venta a su promedio ponderado) contra contable (por diferencia de inventario).", g1));
      root.append(fila(card("Costo por ejercicio", "USD. El % sobre las barras es la brecha kardex − contable.", g2), card("Margen bruto por ejercicio", "Sobre la misma venta (la facturación de insumos y combustibles).", g3)));
      root.append(fila(card("Diferencia acumulada", "USD. Suma de kardex − contable desde julio de 2012: si vuelve a cero, las dos bases miden lo mismo en el tiempo.", g4),
        card("Existencias al cierre de cada mes", "USD. Stock valuado por el kardex contra el inventario contable de insumos y combustibles (1.1.04.01 + 1.1.04.06).", g5)));
      const x = M.map(m => m.mes);
      G.lineas(g1, { x, unidad: "M", series: [{ n: "Kardex", d: M.map(m => m.costo_kardex) }, { n: "Contable neto de bonificaciones", d: M.map(m => m.costo_contable_neto_bonif) }], xFmt: f.mes, xTip: f.mes });
      G.barras(g2, { cats: E.map(e => "EJ" + String(e.ej).slice(2)), unidad: "M", series: [{ n: "Kardex", d: E.map(e => e.costo_kardex), etiq: E.map(e => e.dif_pct == null ? "" : (e.dif_pct > 0 ? "+" : "") + f.P(e.dif_pct, 1)) },
        { n: "Contable neto", d: E.map(e => e.costo_contable_neto_bonif) }], alClic: i => { CH.ej = E[i].ej; UI.rutear(); } });
      G.lineas(g3, { x: E.map(e => "EJ" + String(e.ej).slice(2)), unidad: "%", series: [{ n: "Kardex", d: E.map(e => e.margen_kardex) }, { n: "Contable", d: E.map(e => e.margen_contable) }] });
      G.lineas(g4, { x, unidad: "M", series: [{ n: "Diferencia acumulada", d: M.map(m => m.dif_acum), area: true }], xFmt: f.mes, xTip: f.mes });
      G.lineas(g5, { x, unidad: "M", series: [{ n: "Stock kardex", d: M.map(m => m.stock_kardex) }, { n: "Inventario contable", d: M.map(m => m.stock_contable) }], xFmt: f.mes, xTip: f.mes });
      // por rubro del ejercicio elegido
      const R = r.rubros.filter(z => z.ej === CH.ej);
      const b = barra(); b.append(lab("Ejercicio del gráfico por rubro", selector(E.map(e => ({ v: String(e.ej), t: "EJ" + String(e.ej).slice(2) + (e.meses < 12 ? ` (${e.meses} meses)` : "") })), String(CH.ej), v => { CH.ej = +v; UI.rutear(); }, 180)));
      root.append(b);
      root.append(card(`Costo por rubro · EJ${String(CH.ej).slice(2)}`, "USD. Contable: por el rubro de la cuenta (dígitos 7 a 9); kardex: por el rubro del artículo.", g6));
      G.barras(g6, { cats: R.map(z => z.rubro), unidad: "M", series: [{ n: "Kardex", d: R.map(z => z.kardex) }, { n: "Contable", d: R.map(z => z.contable) }] });
      root.append(card("Detalle por ejercicio", "USD. Tocá una fila para ver ese ejercicio en el gráfico por rubro.", tabla([
        { t: "Ejercicio", k: "ejn", x: 1 }, { t: "Venta", k: "ventas", fmt: usd }, { t: "Costo kardex", k: "costo_kardex", fmt: usd }, { t: "Costo contable", k: "costo_contable", fmt: usd },
        { t: "Bonificaciones de planes (contable)", k: "bonif_contable", fmt: usd }, { t: "Contable neto", k: "costo_contable_neto_bonif", fmt: usd }, { t: "Diferencia", k: "dif", fmt: usd, signo: 1 },
        { t: "Diferencia %", k: "dif_pct", fmt: pct }, { t: "Margen kardex", k: "margen_kardex", fmt: pct }, { t: "Margen contable", k: "margen_contable", fmt: pct },
        { t: "Stock kardex al cierre", k: "stock_kardex", fmt: usd }, { t: "Inventario contable", k: "stock_contable", fmt: usd }],
        E.map(e => ({ ...e, ejn: "EJ" + String(e.ej).slice(2) + (e.meses < 12 ? ` (${e.meses} m)` : "") })), { alto: 520, clic: z => { CH.ej = z.ej; UI.rutear(); } })));
    } });
})();
