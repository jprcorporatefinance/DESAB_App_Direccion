/* Metas: lo proyectado contra lo real, en el presupuesto y en la caja.
   El reforecast pisa los meses cerrados con lo real y el cash flow directo pisa cada día proyectado con el mayor: si sólo
   queda lo real se pierde a dónde había que llegar. Acá la meta queda congelada (metas/ en el servidor) y se compara con
   lo real a la fecha y con la proyección de cierre de la versión vigente (filtro «Presupuesto»).
   Datos: /api/metas (metas fijadas), /api/calculo/{v} (versión vigente), /api/control/{v} (real de los meses cerrados),
   /api/metas/caja/real (cash flow directo real por mes) y /api/metas/caja/bases (proyección de caja de cada foto). */
"use strict";
(function () {
  const { $, $$, api, toast, el, card, grafDiv, kpis, tabla, seg, f, cls, esc, col } = UI;
  const C = UI.ctx;
  const M = { tab: "venta", meta: null };
  try { M.tab = localStorage.getItem("desab.metas.tab") || "venta"; } catch (e) { }

  // ---------------------------------------------------------------- datos
  const columnas = df => { const o = {}; if (!df) return o; df.columns.forEach((c, j) => o[c] = df.data.map(r => r[j])); return o; };
  const suma = a => a.reduce((s, x) => s + (+x || 0), 0);
  async function fotoDeVersion(vid) {
    const k = await api(`/api/calculo/${vid}?escenario=${C.escenario || "central"}`);
    return { meses: k.er.index, er: columnas(k.er), balance: columnas(k.balance), flujo: columnas(k.flujo), flujo_directo: columnas(k.flujo_directo),
      eva: k.eva, resumen: k.resumen, operativos: (k.operativos || []).map(o => ({ id: o.id, txt: o.txt, limite: o.limite, sentido: o.sentido, unidad: o.unidad, valores: o.valores })),
      version: k.version, escenario: C.escenario || "central" };
  }
  async function metas() { return (await api("/api/metas")).metas; }
  async function metaElegida(lista) {
    const id = M.meta || (lista.find(m => m.principal) || lista[0] || {}).id;
    if (!id) return null; M.meta = id;
    return (await api(`/api/metas/${id}`)).meta;
  }
  async function fijarVigente(principal) {
    await UI.ppto.estado(); const v = (await UI.ppto.estado()).versiones.find(x => x.id == C.version);
    const nombre = prompt("Nombre de la meta (queda congelada: lo real nunca la pisa)", `Meta EJ27 · ${v ? v.nombre.slice(0, 90) : "versión " + C.version}`);
    if (!nombre) return;
    const datos = await fotoDeVersion(C.version);
    const r = await api("/api/metas/fijar", { method: "POST", body: { version: +C.version, nombre, principal, nota: `Fijada desde la versión ${C.version} (${datos.escenario})`, datos } });
    M.meta = r.id; toast("Meta fijada: desde ahora todo lo real se mide contra ella."); UI.rutear();
  }

  /* Real de los meses cerrados. El control mide con el costo contable; si la versión vigente incorpora lo real (reforecast),
     sus meses cerrados traen el costo kardex (económico) y se muestran como «real económico». */
  function armarReal(ctrl, vig) {
    const er = columnas(ctrl.er.real), bal = columnas(ctrl.balance.real), ix = ctrl.er.real.index, ib = ctrl.balance.real.index, cer = ctrl.cerrados;
    const de = (o, idx, k, m) => { const i = idx.indexOf(m); return i < 0 || !o[k] ? null : o[k][i]; };
    const R = { cer, contable: {}, economico: null };
    ["Ventas", "Margen bruto", "Estructura total", "EBIT", "Resultado neto", "Costo de ventas"].forEach(k => R.contable[k] = cer.map(m => de(er, ix, k, m)));
    R.balance = {}; ["Disponibilidades", "Créditos por ventas", "Bienes de cambio", "Deudas comerciales", "Deudas financieras", "Patrimonio neto"].forEach(k => R.balance[k] = cer.map(m => de(bal, ib, k, m)));
    R.eva_contable = ctrl.eva ? ctrl.eva.eva_real : null;
    // cobranzas y pagos con la misma definición que el presupuesto (motor.py): ventas − Δ deudores; compras − Δ proveedores
    const fl = columnas(ctrl.flujo.real), ifl = ctrl.flujo.real.index;
    R.cobranzas = cer.map(m => { const i = ifl.indexOf(m), j = ix.indexOf(m); return i < 0 || j < 0 ? null : er.Ventas[j] + fl["Créditos por ventas"][i]; });
    R.pagos = cer.map(m => { const i = ifl.indexOf(m), j = ix.indexOf(m); return i < 0 || j < 0 ? null : -(-er["Costo de ventas"][j] - fl["Bienes de cambio"][i] - fl["Deudas comerciales"][i]); });
    // ¿la versión vigente trae lo real en los meses cerrados? (misma venta mes a mes)
    const vi = vig.er.index, ve = columnas(vig.er);
    const iguales = cer.every(m => { const a = de(ve, vi, "Ventas", m), b = de(er, ix, "Ventas", m); return a != null && b != null && Math.abs(a - b) <= Math.max(1, Math.abs(b) * 0.005); });
    if (iguales) { R.economico = {}; ["Ventas", "Margen bruto", "Estructura total", "EBIT", "Resultado neto", "Costo de ventas"].forEach(k => R.economico[k] = cer.map(m => de(ve, vi, k, m)));
      R.eva_economico = suma(cer.map(m => vig.eva.mensual[vi.indexOf(m)])); }
    const dif = (ctrl.cuentas || []).filter(x => x.entidad === "Diferencia de costo contable");
    R.ajuste_kardex = dif.length ? suma(dif.map(x => x.ppto)) : null;
    return R;
  }
  // días sobre los últimos tres meses: saldo ÷ (flujo de 3 meses) × 91
  const dias = (saldo, flujo3) => saldo == null || !flujo3 ? null : Math.abs(saldo) / Math.abs(flujo3) * 91;

  /* Tabla de cumplimiento: meta del ejercicio, meta a la fecha, real a la fecha, desvío, proyección de cierre y brecha. */
  function indicadores(meta, vig, R, caja) {
    const mm = meta.datos.meses, cer = R.cer, idx = cer.map(m => mm.indexOf(m)).filter(i => i >= 0), ult = cer.at(-1), iu = mm.indexOf(ult);
    const me = meta.datos.er, mb = meta.datos.balance, md = meta.datos.flujo_directo || {}, vi = vig.er.index, ve = columnas(vig.er), vb = columnas(vig.balance);
    const real = R.economico || R.contable, alFecha = k => suma(idx.map(i => me[k][i])), anual = k => suma(me[k]), alFechaDe = a => suma(idx.map(i => a[i]));
    const tri = (o, k, i) => suma([i - 2, i - 1, i].filter(j => j >= 0).map(j => o[k][j]));
    const triR = (k) => suma(real[k].slice(-3));
    const fin = (o, k) => o[k] ? o[k][o[k].length - 1] : null;
    const L = [];
    const fila = (o) => { L.push(o); return o; };
    fila({ id: "venta", n: "Venta", u: "M", mejor: "mas", anual: anual("Ventas"), meta: alFecha("Ventas"), real: suma(real.Ventas), cierre: vig.resumen.ventas, def: "Lo facturado en el período, en dólares.", fx: "Σ ventas de los meses" });
    fila({ id: "mb", n: "Margen bruto", u: "M", mejor: "mas", anual: anual("Margen bruto"), meta: alFecha("Margen bruto"), real: suma(real["Margen bruto"]), cierre: vig.resumen.margen_bruto, def: "Venta menos costo de lo vendido.", fx: "Ventas − costo de ventas" });
    fila({ id: "mbp", n: "Margen bruto sobre venta", u: "%", mejor: "mas", anual: anual("Margen bruto") / anual("Ventas"), meta: alFecha("Margen bruto") / alFecha("Ventas"), real: suma(real["Margen bruto"]) / suma(real.Ventas), cierre: vig.resumen.margen_bruto / vig.resumen.ventas, def: "Cuánto queda de cada dólar vendido después del costo.", fx: "Margen bruto ÷ ventas" });
    fila({ id: "estructura", n: "Estructura total", u: "M", mejor: "menos", abs: true, anual: anual("Estructura total"), meta: alFecha("Estructura total"), real: suma(real["Estructura total"]), cierre: -Math.abs(vig.resumen.estructura_total), def: "Gastos fijos, variables y amortizaciones.", fx: "Σ estructura (en negativo: es gasto)" });
    fila({ id: "ebit", n: "EBIT", u: "M", mejor: "mas", anual: anual("EBIT"), meta: alFecha("EBIT"), real: suma(real.EBIT), cierre: vig.resumen.ebit, def: "Resultado de la operación antes de intereses e impuestos.", fx: "Margen bruto − estructura" });
    fila({ id: "eva", n: "EVA", u: "M", mejor: "mas", anual: meta.datos.eva.anual, meta: suma(idx.map(i => meta.datos.eva.mensual[i])), real: R.economico ? R.eva_economico : R.eva_contable, cierre: vig.eva.anual, def: "Lo que queda después de pagar el costo de todo el capital.", fx: "NOPAT − WACC × capital" });
    fila({ id: "rn", n: "Resultado neto", u: "M", mejor: "mas", anual: anual("Resultado neto"), meta: alFecha("Resultado neto"), real: suma(real["Resultado neto"]), cierre: vig.resumen.resultado_neto, def: "Lo que gana el accionista después de intereses e impuestos.", fx: "EBIT − intereses − impuesto" });
    if (iu >= 0) {
      fila({ id: "caja", n: `Caja al cierre de ${f.mes(ult)}`, u: "M", mejor: "mas", anual: fin(mb, "Disponibilidades"), meta: mb.Disponibilidades[iu], real: R.balance.Disponibilidades.at(-1), cierre: fin(vb, "Disponibilidades"), cierreN: "junio", def: "Disponibilidades del balance al fin de mes.", fx: "Saldo de caja y bancos" });
      fila({ id: "deuda", n: `Deuda bancaria a ${f.mes(ult)}`, u: "M", mejor: "menos", abs: true, anual: fin(mb, "Deudas financieras"), meta: mb["Deudas financieras"][iu], real: R.balance["Deudas financieras"].at(-1), cierre: fin(vb, "Deudas financieras"), cierreN: "junio", def: "Deudas financieras del balance al fin de mes.", fx: "Saldo de préstamos y descubiertos" });
      const vCier = vi.length - 1;
      fila({ id: "dso", n: "Días de cobro", u: "d", mejor: "menos", anual: dias(fin(mb, "Créditos por ventas"), tri(me, "Ventas", mm.length - 1)), meta: dias(mb["Créditos por ventas"][iu], tri(me, "Ventas", iu)), real: dias(R.balance["Créditos por ventas"].at(-1), triR("Ventas")), cierre: dias(fin(vb, "Créditos por ventas"), tri(ve, "Ventas", vCier)), cierreN: "junio", def: "Cuántos días de venta están en la calle sin cobrar.", fx: "Deudores ÷ venta de 3 meses × 91" });
      fila({ id: "dio", n: "Días de stock", u: "d", mejor: "menos", anual: dias(fin(mb, "Bienes de cambio"), tri(me, "Costo de ventas", mm.length - 1)), meta: dias(mb["Bienes de cambio"][iu], tri(me, "Costo de ventas", iu)), real: dias(R.balance["Bienes de cambio"].at(-1), triR("Costo de ventas")), cierre: dias(fin(vb, "Bienes de cambio"), tri(ve, "Costo de ventas", vCier)), cierreN: "junio", def: "Cuántos días de costo hay inmovilizados en mercadería.", fx: "Bienes de cambio ÷ costo de 3 meses × 91" });
      fila({ id: "dpo", n: "Días de proveedores", u: "d", mejor: "mas", anual: dias(fin(mb, "Deudas comerciales"), tri(me, "Costo de ventas", mm.length - 1)), meta: dias(mb["Deudas comerciales"][iu], tri(me, "Costo de ventas", iu)), real: dias(R.balance["Deudas comerciales"].at(-1), triR("Costo de ventas")), cierre: dias(fin(vb, "Deudas comerciales"), tri(ve, "Costo de ventas", vCier)), cierreN: "junio", def: "Cuántos días de costo financian los proveedores.", fx: "Proveedores ÷ costo de 3 meses × 91" });
    }
    if (md.Cobranzas) {
      const vfd = columnas(vig.flujo_directo || null);
      fila({ id: "cobranzas", n: "Cobranzas", u: "M", mejor: "mas", anual: suma(md.Cobranzas), meta: alFechaDe(md.Cobranzas), real: suma(R.cobranzas), cierre: vfd.Cobranzas ? suma(vfd.Cobranzas) : null, def: "Lo cobrado a clientes por cualquier medio (caja, cheques, canje, compensaciones), con la misma definición que el presupuesto.", fx: "Ventas − variación de deudores" });
      fila({ id: "pagos", n: "Pagos a proveedores", u: "M", mejor: "menos", abs: true, anual: suma(md["Pagos a proveedores"]), meta: alFechaDe(md["Pagos a proveedores"]), real: suma(R.pagos), cierre: vfd["Pagos a proveedores"] ? suma(vfd["Pagos a proveedores"]) : null, def: "Lo pagado a proveedores por cualquier medio, con la misma definición que el presupuesto.", fx: "Compras − variación de proveedores" });
    }
    L.forEach(x => {
      const sg = x.mejor === "mas" ? 1 : -1, val = v => v == null || isNaN(v) ? null : (x.abs ? Math.abs(v) : v);
      const m = val(x.meta), r = val(x.real), a = val(x.anual), c = val(x.cierre);
      x.desvio = m == null || r == null ? null : r - m;
      x.bueno = x.desvio == null ? null : sg * x.desvio >= -Math.abs(m || 0) * 0.005;
      x.cerca = x.desvio == null ? null : !x.bueno && sg * x.desvio >= -Math.abs(m || 0) * 0.05;
      x.brecha = a == null || c == null ? null : c - a;
      x.llega = x.brecha == null ? null : sg * x.brecha >= -Math.abs(a || 0) * 0.005;
      x.vm = m; x.vr = r; x.va = a; x.vc = c;
    });
    return L;
  }
  const fmt = (u, v, signo) => v == null || isNaN(v) ? "–" : u === "%" ? (signo ? f.PP(v) : f.P(v)) : u === "d" ? (signo && v > 0 ? "+" : "") + f.N(v) + " d" : (signo ? f.S(v) : f.M(v)) + " M";
  const sello = (ok, cerca, txt) => ok == null ? `<span class="chip">sin dato</span>` : `<span class="chip ${ok ? "ok" : cerca ? "av" : "mal"}">${ok ? "✓ " : cerca ? "≈ " : "✗ "}${txt[ok ? 0 : cerca ? 1 : 2]}</span>`;

  const CSS = `.chip.ok{background:var(--pos-bg);color:var(--pos)}.chip.mal{background:var(--neg-bg);color:var(--neg)}.chip.av{background:color-mix(in srgb,var(--warning) 18%,var(--surface));color:var(--warning)}
    .metas-bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:16px}.metas-bar select{min-height:34px;border-radius:8px;border:1px solid var(--line-2);background:var(--surface);color:var(--text);padding:4px 8px;max-width:520px}
    .metas-trio{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-bottom:18px}.metas-trio .k{border:1px solid var(--line);border-radius:12px;padding:14px 16px;background:var(--surface)}
    .metas-trio .k b{display:block;font-size:12px;color:var(--text-2);font-weight:600;letter-spacing:.02em;text-transform:uppercase}.metas-trio .k p{margin:6px 0 0;color:var(--text-2);font-size:13px;line-height:1.45}
    @media (max-width:800px){.metas-trio{grid-template-columns:1fr}}`;
  document.head.append(el(`<style id="metas-css">${CSS}</style>`));

  function barraMetas(root, lista, meta, edita) {
    const b = el(`<div class="metas-bar"><label class="mut">Meta de referencia</label><select></select></div>`);
    const s = $("select", b);
    s.innerHTML = lista.map(m => `<option value="${m.id}" ${meta && m.id === meta.id ? "selected" : ""}>${esc(m.nombre)}${m.principal ? " · de referencia" : ""} (${esc((m.creado || "").slice(0, 10))})</option>`).join("");
    s.onchange = () => { M.meta = +s.value; UI.rutear(); };
    if (edita) {
      const b1 = el(`<button class="btn chico" title="Congela la versión elegida en el filtro «Presupuesto» como una meta nueva">Fijar la versión vigente como meta</button>`);
      b1.onclick = () => fijarVigente(false).catch(e => toast(e.message));
      b.append(b1);
      if (meta && !meta.principal) { const b2 = el(`<button class="btn chico">Usar ésta por defecto</button>`); b2.onclick = async () => { await api(`/api/metas/${meta.id}/principal`, { method: "POST", body: {} }); toast("Meta de referencia cambiada."); UI.rutear(); }; b.append(b2); }
    }
    root.append(b);
  }

  // ================================================================ PRESUPUESTO · METAS CONTRA REAL
  UI.vista({ id: "metas", despues: "presupuesto", grupo: "Presupuesto", titulo: "Metas: plan contra real", sub: "La meta congelada, lo real a la fecha y la proyección de cierre: ¿cumplimos o no?", icono: "check", filtros: ["version"],
    render: async root => {
      const lista = await metas(), edita = UI.yo.permisos ? UI.puede("presupuesto", "C") : true;
      if (!lista.length) {
        root.append(card("Todavía no hay una meta fijada", "Sin una meta congelada, cuando lo real reemplaza a lo presupuestado se pierde a dónde había que llegar.",
          `<p>Elegí en el filtro «Presupuesto» la versión que aprobó la Dirección y fijala como meta. Queda guardada con fecha y autor y nunca se recalcula.</p>`));
        if (edita) { const b = el(`<button class="btn pri">Fijar la versión vigente como meta</button>`); b.onclick = () => fijarVigente(true).catch(e => toast(e.message)); root.append(b); }
        return;
      }
      const meta = await metaElegida(lista);
      barraMetas(root, lista, meta, edita);
      const [vig, ctrl, est] = [await UI.ppto.calc(), await UI.ppto.ctrl(), await UI.ppto.estado()];
      let caja = null; try { caja = await api(`/api/metas/caja/real?desde=${meta.datos.meses[0]}&hasta=${ctrl.cerrado || ctrl.hasta}`); } catch (e) { }
      if (!ctrl.cerrados.length) { root.append(el('<div class="aviso info">Todavía no hay meses cerrados del ejercicio: la comparación empieza con el primer cierre.</div>')); return; }
      const R = armarReal(ctrl, vig), L = indicadores(meta, vig, R, caja), cer = R.cer;
      const vNom = (est.versiones.find(x => x.id == C.version) || {}).nombre || ("versión " + C.version);
      root.insertAdjacentHTML("beforeend", `<div class="metas-trio">
        <div class="k"><b>1 · La meta</b><p>${esc(meta.nombre)}. Fijada el ${esc((meta.creado || "").slice(0, 10))} por ${esc(meta.autor || "")}; no cambia aunque cambien las versiones.</p></div>
        <div class="k"><b>2 · Lo real</b><p>${f.mes(cer[0])} a ${f.mes(cer.at(-1))} (meses cerrados del ERP)${R.economico ? ", con el costo kardex de la versión vigente" : ", con el costo contable"}.</p></div>
        <div class="k"><b>3 · La proyección de cierre</b><p>${esc(vNom)}: lo real más lo que falta del ejercicio.</p></div></div>`);
      const g = id => L.find(x => x.id === id) || {};
      const k1 = g("venta"), k2 = g("ebit"), k3 = g("eva"), k4 = g("caja");
      const cumple = L.filter(x => x.bueno).length, med = L.filter(x => x.bueno != null).length, llegan = L.filter(x => x.llega).length, medC = L.filter(x => x.llega != null).length;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Metas cumplidas a la fecha", v: `${cumple} de ${med}`, s: `${f.mes(cer[0])} a ${f.mes(cer.at(-1))}`, tono: cumple >= med * .7 ? "pos" : "neg" },
        { l: "Metas que se alcanzan al cierre", v: `${llegan} de ${medC}`, s: "con la proyección vigente", tono: llegan >= medC * .7 ? "pos" : "neg" },
        { l: "Venta a la fecha", v: fmt("M", k1.vr), s: "meta " + fmt("M", k1.vm), d: fmt("M", k1.desvio, 1) + " contra la meta", dc: cls(k1.desvio) },
        { l: `EBIT a la fecha${R.economico ? " (económico)" : ""}`, v: fmt("M", k2.vr), vc: cls(k2.vr), s: "meta " + fmt("M", k2.vm), d: fmt("M", k2.desvio, 1), dc: cls(k2.desvio) },
        { l: "EVA a la fecha", v: fmt("M", k3.vr), vc: cls(k3.vr), s: "meta " + fmt("M", k3.vm), d: fmt("M", k3.desvio, 1), dc: cls(k3.desvio) },
        { l: "EVA del ejercicio", v: fmt("M", k3.vc), vc: cls(k3.vc), s: "meta " + fmt("M", k3.va), d: fmt("M", k3.brecha, 1) + " contra la meta", dc: cls(k3.brecha) },
      ]));
      if (R.economico && R.eva_contable != null) root.append(el(`<div class="aviso info">Lo real se muestra con el costo kardex (económico), que es como se arma el presupuesto. Con el costo contable del ERP, el EBIT de ${f.mes(cer[0])}–${f.mes(cer.at(-1))} es ${fmt("M", suma(R.contable.EBIT))} y el EVA ${fmt("M", R.eva_contable)}: la diferencia es el «Ajuste a costo kardex» (${fmt("M", R.ajuste_kardex)}).</div>`));
      else if (!R.economico && R.ajuste_kardex) root.append(el(`<div class="aviso">Lo real está con el costo contable del ERP. La versión vigente ajusta a costo kardex por ${fmt("M", R.ajuste_kardex)}: para medir con el mismo costo que la meta, elegí en el filtro una versión que incorpore lo real (reforecast).</div>`));

      // tabla de cumplimiento
      root.append(card("¿Cumplimos la meta?", `Meta y real de ${f.mes(cer[0])} a ${f.mes(cer.at(-1))}; a la derecha, adónde llega el ejercicio con la proyección vigente. Pasá el mouse por cada indicador para ver su fórmula.`,
        tabla([{ t: "Indicador", k: "n", fmt: (v, r) => `<span data-tip="${esc(r.def)}" data-tip-t="${esc(r.n)}" data-tip-f="${esc(r.fx)}" style="border-bottom:1px dotted var(--line-2)">${esc(v)}</span>` },
          { t: "Meta a la fecha", k: "vm", fmt: (v, r) => fmt(r.u, v) }, { t: "Real a la fecha", k: "vr", fmt: (v, r) => fmt(r.u, v) },
          { t: "Desvío", k: "desvio", fmt: (v, r) => `<span class="${v == null ? "" : ((r.mejor === "mas" ? 1 : -1) * v >= 0 ? "pos" : "neg")}">${fmt(r.u, v, 1)}</span>` },
          { t: "A la fecha", k: "bueno", fmt: (v, r) => sello(v, r.cerca, ["cumple", "cerca", "no cumple"]) },
          { t: "Meta del ejercicio", k: "va", fmt: (v, r) => fmt(r.u, v) }, { t: "Proyección de cierre", k: "vc", fmt: (v, r) => fmt(r.u, v) + (r.cierreN ? ` <span class="mut">(${r.cierreN})</span>` : "") },
          { t: "Brecha al cierre", k: "brecha", fmt: (v, r) => `<span class="${v == null ? "" : ((r.mejor === "mas" ? 1 : -1) * v >= 0 ? "pos" : "neg")}">${fmt(r.u, v, 1)}</span>` },
          { t: "Al cierre", k: "llega", fmt: (v, r) => sello(v, false, ["llega", "", "no llega"]) }], L, {})));

      // evolución mes a mes de un indicador
      const SER = { venta: ["Venta", "Ventas"], mb: ["Margen bruto", "Margen bruto"], ebit: ["EBIT", "EBIT"], estructura: ["Estructura", "Estructura total"], eva: ["EVA", null], caja: ["Caja al cierre", "Disponibilidades"] };
      const cont = el("<div></div>");
      const sel = seg(Object.entries(SER).map(([k, v]) => [k, v[0]]), M.tab, v => { M.tab = v; try { localStorage.setItem("desab.metas.tab", v); } catch (e) { } dibujar(); });
      const c1 = card("Mes a mes: meta, real y proyección", "Barras: lo real de los meses cerrados y la proyección vigente del resto. Línea punteada: la meta congelada.", cont, { acc: "" });
      $(".cab", c1).append(sel); root.append(c1);
      const fila2 = el('<div class="fila f2"></div>'), gA = grafDiv("alto"), gB = grafDiv("alto");
      function dibujar() {
        cont.innerHTML = ""; const gM = grafDiv("alto"); cont.append(gM);
        const mm = meta.datos.meses, vi = vig.er.index, ve = columnas(vig.er), vb = columnas(vig.balance), [nom, k] = SER[M.tab];
        const metaS = M.tab === "eva" ? meta.datos.eva.mensual : M.tab === "caja" ? meta.datos.balance.Disponibilidades : meta.datos.er[k];
        const vigS = M.tab === "eva" ? vig.eva.mensual : M.tab === "caja" ? vb.Disponibilidades : ve[k];
        const realDe = m => { const i = cer.indexOf(m); if (i < 0) return null; if (M.tab === "caja") return R.balance.Disponibilidades[i]; if (M.tab === "eva") return R.economico ? vig.eva.mensual[vi.indexOf(m)] : null; return (R.economico || R.contable)[k][i]; };
        const rr = mm.map(realDe), pr = mm.map((m, i) => cer.includes(m) ? null : vigS[vi.indexOf(m)]);
        G.barras(gM, { cats: mm.map(f.mes), unidad: "M", series: [{ n: "Real", d: rr, slot: 0 }, { n: "Proyección vigente", d: pr, slot: 4 }], ref: { n: "Meta", d: metaS, brecha: ["Por encima de la meta", "Por debajo de la meta"] } });
        // acumulado: dónde teníamos que llegar contra dónde vamos
        if (M.tab !== "caja") {
          const acum = a => { let s = 0; return a.map(x => x == null ? null : (s += x)); };
          const rp = mm.map((m, i) => rr[i] ?? pr[i]);
          G.lineas(gA, { x: mm, xFmt: f.mes, xTip: f.mes, unidad: "M", hoy: cer.at(-1), hoyTxt: "último cierre", series: [{ n: "Meta acumulada", d: acum(metaS), punteada: true, slot: 7 }, { n: "Real + proyección, acumulado", d: acum(rp), slot: 0, area: true }] });
        } else gA.innerHTML = `<div class="vacio">La caja es un saldo: no se acumula. Mirá la barra de cada mes.</div>`;
      }
      fila2.append(card("Dónde teníamos que llegar y dónde vamos", "Acumulado del ejercicio: la meta congelada contra lo real más la proyección.", gA),
        card("Qué dice la comparación", "Lectura automática de la tabla", `<ul class="lista">${lectura(L, cer).map(t => `<li>${t}</li>`).join("")}</ul>`));
      root.append(fila2);
      dibujar();
      // objetivos operativos de la meta contra el real del balance
      const ops = (meta.datos.operativos || []).filter(o => ["liq_acida", "pct_proveedores", "apalancamiento", "caja"].includes(o.id));
      if (ops.length) {
        const ib = cer.map(m => meta.datos.meses.indexOf(m)), bal = R.balance;
        const realOp = id => { const i = bal.Disponibilidades.length - 1; const ca = bal.Disponibilidades[i], de = bal["Créditos por ventas"][i], pr = bal["Deudas comerciales"][i], ba = bal["Deudas financieras"][i], pn = bal["Patrimonio neto"][i];
          return id === "caja" ? ca : id === "liq_acida" ? (ca + de) / (pr + ba) : id === "pct_proveedores" ? pr / (pr + ba + pn) : id === "apalancamiento" ? (pr + ba) / pn : null; };
        const filas = ops.map(o => { const v = realOp(o.id), ok = v == null ? null : (o.sentido === ">=" ? v >= o.limite : v <= o.limite);
          return { n: o.txt, limite: o.limite, u: o.unidad, meta: o.valores[ib.at(-1)], real: v, ok, sentido: o.sentido }; });
        const fu = (u, v) => v == null ? "–" : u === "usd" ? f.M(v) + " M" : u === "pct" ? f.P(v) : f.N(v, 2);
        root.append(card(`Objetivos de solvencia a ${f.mes(cer.at(-1))}`, "El límite que fija el presupuesto, lo que la meta preveía para ese mes y lo que dio el balance real.",
          tabla([{ t: "Objetivo", k: "n", x: true }, { t: "Límite", k: "limite", fmt: (v, r) => (r.sentido === ">=" ? "≥ " : "≤ ") + fu(r.u, v) }, { t: "Meta del mes", k: "meta", fmt: (v, r) => fu(r.u, v) }, { t: "Real", k: "real", fmt: (v, r) => fu(r.u, v) },
            { t: "Estado", k: "ok", fmt: v => sello(v, false, ["dentro del límite", "", "fuera del límite"]) }], filas, {})));
      }
    } });

  function lectura(L, cer) {
    const t = [], g = id => L.find(x => x.id === id), per = `${f.mes(cer[0])} a ${f.mes(cer.at(-1))}`;
    const v = g("venta"), mb = g("mbp"), e = g("ebit"), ev = g("eva");
    if (v && v.desvio != null) t.push(`En ${per} se vendió ${fmt("M", v.vr)} contra ${fmt("M", v.vm)} de meta (${fmt("M", v.desvio, 1)}).`);
    if (mb && mb.desvio != null) t.push(`El margen bruto fue ${f.P(mb.vr)} de la venta contra ${f.P(mb.vm)} previsto (${f.PP(mb.desvio)}): ${mb.desvio >= 0 ? "se vendió con mejor margen" : "se vendió con menos margen que el previsto"}.`);
    if (e && e.desvio != null) t.push(`El EBIT quedó ${fmt("M", e.vr)} contra ${fmt("M", e.vm)} (${fmt("M", e.desvio, 1)}).`);
    if (ev && ev.vc != null) t.push(`Con la proyección vigente el EVA del ejercicio llega a ${fmt("M", ev.vc)} contra una meta de ${fmt("M", ev.va)}: ${ev.llega ? "la meta se alcanza" : "faltan " + fmt("M", Math.abs(ev.brecha)) + " para alcanzarla"}.`);
    const malos = L.filter(x => x.bueno === false && !x.cerca).map(x => x.n.toLowerCase());
    if (malos.length) t.push(`Fuera de la meta a la fecha: ${malos.join(", ")}.`);
    const lejos = L.filter(x => x.llega === false).map(x => x.n.toLowerCase());
    if (lejos.length) t.push(`No llegan al cierre con lo proyectado: ${lejos.join(", ")}. Son las palancas a mover.`);
    return t;
  }

  // ================================================================ TESORERÍA · PLAN DE CAJA CONTRA REAL
  UI.vista({ id: "teso-metas", grupo: "Tesorería", titulo: "Plan de caja contra real", sub: "Lo que el presupuesto y cada proyección dijeron que iba a entrar y salir, contra lo que entró y salió", icono: "check", filtros: ["version"],
    render: async root => {
      const lista = await metas(), edita = UI.yo.permisos ? UI.puede("tesoreria", "C") : true;
      const meta = lista.length ? await metaElegida(lista) : null;
      if (meta) barraMetas(root, lista, meta, false);
      const cont = el("<div></div>"); root.append(cont);
      // 1 · mes a mes contra el presupuesto congelado
      if (meta && meta.datos.flujo_directo && meta.datos.flujo_directo.Cobranzas) {
        const mm = meta.datos.meses, hoyYm = new Date().toISOString().slice(0, 7), md = meta.datos.flujo_directo;
        const [caja, ctrl, vig] = [await api(`/api/metas/caja/real?desde=${mm[0]}&hasta=${hoyYm}`), await UI.ppto.ctrl(), await UI.ppto.calc()];
        const R = armarReal(ctrl, vig), cer = R.cer;
        if (caja.vacio) cont.append(el(`<div class="aviso">${esc(caja.mensaje || "Sin historia del cash flow directo.")}</div>`));
        const cj = ym => (caja.meses || []).find(x => x.ym === ym);
        // meses cerrados: misma definición que el presupuesto (balance) y, al lado, lo que pasó por la caja (cash flow directo)
        const filas = cer.filter(m => mm.includes(m)).map((m, k) => { const i = mm.indexOf(m), x = cj(m) || { familias: {} };
          const cm = md.Cobranzas[i], pm = md["Pagos a proveedores"][i], cr = R.cobranzas[k], pr = R.pagos[k];
          const cc = (x.familias.cobranzas || 0) + (x.familias.cobro_granos || 0), pc = (x.familias.proveedores || 0);
          return { ym: m, cm, cr, dc: cr - cm, pm, pr, dp: pr - pm, nm: cm + pm, nr: cr + pr, dn: (cr + pr) - (cm + pm), cc, pc, sc: cr - cc }; });
        const tot = filas.reduce((a, r) => { ["cm", "cr", "dc", "pm", "pr", "dp", "nm", "nr", "dn", "cc", "pc", "sc"].forEach(k => a[k] = (a[k] || 0) + r[k]); return a; }, { ym: "Total", tot: 1 });
        const okC = tot.dc >= -Math.abs(tot.cm) * .005, okN = tot.dn >= -Math.abs(tot.nm) * .005;
        cont.insertAdjacentHTML("beforeend", kpis([
          { l: `Cobranzas ${f.mes(cer[0])}–${f.mes(cer.at(-1))}: real contra meta`, v: f.M(tot.cr) + " M", s: "meta " + f.M(tot.cm) + " M", d: f.S(tot.dc) + " M · " + f.P(tot.cr / tot.cm - 1), dc: cls(tot.dc), tono: okC ? "pos" : "neg" },
          { l: "Pagos a proveedores: real contra meta", v: f.M(Math.abs(tot.pr)) + " M", s: "meta " + f.M(Math.abs(tot.pm)) + " M", d: f.S(tot.dp) + " M en la caja", dc: cls(tot.dp) },
          { l: "Neto comercial (cobranzas − pagos)", v: f.S(tot.nr) + " M", vc: cls(tot.nr), s: "meta " + f.S(tot.nm) + " M", d: f.S(tot.dn) + " M contra la meta", dc: cls(tot.dn), tono: okN ? "pos" : "neg" },
          { l: "De lo cobrado, entró por caja y bancos", v: f.P(tot.cc / tot.cr), s: f.M(tot.cc) + " M de " + f.M(tot.cr) + " M", d: f.M(tot.sc) + " M sin pasar por la caja", dc: "" }]));
        const gC = grafDiv("alto");
        cont.append(card("Cobranzas y pagos a proveedores: meta contra real", `Meta: el flujo de «${esc(meta.nombre)}». Real: la misma cuenta con el balance del ERP (ventas − variación de deudores; compras − variación de proveedores), para comparar igual contra igual.`, gC));
        G.barras(gC, { cats: filas.map(r => f.mes(r.ym)), unidad: "M", series: [{ n: "Cobranzas meta", d: filas.map(r => r.cm), slot: 1 }, { n: "Cobranzas reales", d: filas.map(r => r.cr), slot: 0 }, { n: "Pagos meta", d: filas.map(r => r.pm), slot: 4 }, { n: "Pagos reales", d: filas.map(r => r.pr), slot: 7 }] });
        cont.append(card("Mes a mes", "Millones de USD; + en el desvío es más caja que la meta. «Por caja» es lo que registró el cash flow directo (efectivo, transferencias, cheques y tarjetas al recibirlos, y granos cobrados).", tabla([{ t: "Mes", k: "ym", fmt: (v, r) => r.tot ? "Total" : f.mes(v) },
          { t: "Cobranzas meta", k: "cm", fmt: f.M }, { t: "Cobranzas reales", k: "cr", fmt: f.M }, { t: "Desvío", k: "dc", fmt: f.S, signo: 1 },
          { t: "Pagos meta", k: "pm", fmt: f.M }, { t: "Pagos reales", k: "pr", fmt: f.M }, { t: "Desvío", k: "dp", fmt: f.S, signo: 1 },
          { t: "Neto meta", k: "nm", fmt: f.S }, { t: "Neto real", k: "nr", fmt: f.S }, { t: "Desvío", k: "dn", fmt: f.S, signo: 1 },
          { t: "¿Cumple?", k: "dn", fmt: (v, r) => sello(v >= -Math.abs(r.nm) * .005, false, ["sí", "", "no"]) },
          { t: "Cobrado por caja", k: "cc", fmt: f.M }, { t: "Sin pasar por caja", k: "sc", fmt: f.M, clase: "mut" }], [...filas, tot], { tot: r => r.tot })));
        cont.append(el(`<div class="aviso info">«Sin pasar por caja» es lo que el balance da por cobrado y el cash flow directo no ve entrar: canje en granos que se liquida después, compensaciones, retenciones y notas de crédito, neto del IVA que sí entra con la cobranza. Hay que conciliarlo con Créditos y Cobranzas antes de fijar la meta de caja.</div>`));
        // caja y deuda al cierre de cada mes: meta contra real
        const fd = mm.map((m, i) => ({ m, cajaM: meta.datos.balance.Disponibilidades[i], deudaM: meta.datos.balance["Deudas financieras"][i], cajaR: cer.includes(m) ? R.balance.Disponibilidades[cer.indexOf(m)] : null, deudaR: cer.includes(m) ? R.balance["Deudas financieras"][cer.indexOf(m)] : null }));
        const gF = grafDiv("alto");
        cont.append(card("Fondos netos al cierre de cada mes: meta contra real", "Caja menos deuda bancaria del balance. Línea punteada: la meta; puntos: lo real de los meses cerrados.", gF));
        G.lineas(gF, { x: mm, xFmt: f.mes, xTip: f.mes, unidad: "M", cero: true, series: [{ n: "Fondos netos · meta", d: fd.map(x => x.cajaM - x.deudaM), punteada: true, slot: 7 }, { n: "Fondos netos · real", d: fd.map(x => x.cajaR == null ? null : x.cajaR - x.deudaR), slot: 0 }] });
      } else cont.append(el(`<div class="aviso info">Fijá una meta en Presupuesto › Metas: plan contra real para comparar la caja mes a mes contra el presupuesto.</div>`));

      // 2 · cada proyección de caja contra lo que pasó
      const B = await api("/api/metas/caja/bases");
      const bx = el("<div></div>");
      const acc = edita ? `<button class="btn chico" id="mt-guardar">Guardar la proyección de hoy</button>` : "";
      const cB = card("Cada proyección contra lo que pasó", "El cash flow directo reemplaza cada día proyectado por el real cuando el día pasa. Para no perder la vara, cada foto guarda sola su proyección de los 70 días siguientes; acá se compara con el mayor.", bx, { acc });
      cont.append(cB);
      if (edita) $("#mt-guardar", cB).onclick = async () => { await api("/api/metas/caja/fijar", { method: "POST", body: {} }); toast("Proyección guardada."); UI.rutear(); };
      const nomFam = id => { for (const b of B.bases) { const x = (b.catalogo || []).find(c => c.id === id); if (x) return x.n; } return id; };
      bx.append(tabla([{ t: "Foto", k: "foto", fmt: v => esc(v.split("-").reverse().join("/")) }, { t: "Proyecta", k: "desde", fmt: (v, r) => `${esc(r.desde || "")} a ${esc(r.hasta || "")}` }, { t: "Días ya ocurridos", k: "dias_pasados" }, { t: "Guardada por", k: "autor" }], B.bases, {}));
      const conComp = B.bases.filter(b => b.comparacion);
      if (!conComp.length) bx.append(el(`<div class="aviso info" style="margin-top:12px">La proyección de la foto del ${esc((B.foto || "").split("-").reverse().join("/"))} quedó guardada. Cuando «Actualizar» traiga los días siguientes del ERP, acá se ve concepto por concepto lo que se proyectó contra lo que pasó.</div>`));
      conComp.slice(0, 1).forEach(b => {
        const cp = b.comparacion, fams = [...new Set([...Object.keys(cp.proyectado), ...Object.keys(cp.real)])].filter(k => Math.abs(cp.proyectado[k] || 0) + Math.abs(cp.real[k] || 0) > 1000);
        const filas = fams.map(k => ({ n: nomFam(k), p: cp.proyectado[k] || 0, r: cp.real[k] || 0, d: (cp.real[k] || 0) - (cp.proyectado[k] || 0) })).sort((a, c) => Math.abs(c.d) - Math.abs(a.d));
        bx.append(el(`<h3 style="margin:16px 0 6px">Foto del ${esc(b.foto)}: del ${esc(cp.desde)} al ${esc(cp.hasta)}</h3>`));
        bx.insertAdjacentHTML("beforeend", kpis([{ l: "Saldo proyectado", v: f.M(cp.saldo_proyectado) + " M" }, { l: "Saldo real", v: f.M(cp.saldo_real) + " M", d: f.S(cp.saldo_real - cp.saldo_proyectado) + " M contra lo proyectado", dc: cls(cp.saldo_real - cp.saldo_proyectado) }]));
        bx.append(tabla([{ t: "Familia", k: "n" }, { t: "Proyectado", k: "p", fmt: v => f.M(v, 3) }, { t: "Real", k: "r", fmt: v => f.M(v, 3) }, { t: "Diferencia", k: "d", fmt: v => f.S(v, 3), signo: 1 }], filas, {}));
        if (b.semanas && b.semanas.length) { const gS = grafDiv(); bx.append(gS); G.barras(gS, { cats: b.semanas.map(s => "Semana del " + s.semana.slice(8, 10) + "/" + s.semana.slice(5, 7)), unidad: "M", series: [{ n: "Neto proyectado", d: b.semanas.map(s => s.proyectado), slot: 4 }, { n: "Neto real", d: b.semanas.map(s => s.real), slot: 0 }] }); }
      });
      const vr = el(`<p class="mut" style="margin-top:12px">La evolución del saldo de cada proyección contra el disponible real de cada mañana está en <a href="#/teso-real">Tesorería › Proyectado vs real</a>.</p>`);
      bx.append(vr);
    } });
})();
