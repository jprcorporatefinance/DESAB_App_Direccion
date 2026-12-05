/* Presupuesto: resumen, estados, entidades, reglas, riesgo, supuestos, versiones y control.
   Registra además los filtros globales (versión, entidad, escenario, mes) que usan los otros módulos. */
"use strict";
(function () {
  const { $, $$, api, toast, el, card, grafDiv, kpis, tabla, seg, pestanas, f, cls, esc, col } = UI;
  const C = UI.ctx;
  const cache = {};
  async function estado(forzar) { if (!cache.estado || forzar) cache.estado = await api("/api/estado"); if (!C.version || !cache.estado.versiones.some(v => v.id == C.version)) { const vs = cache.estado.versiones; const v = vs.find(x => x.estado === "aprobado") || vs.find(x => x.optimizada) || vs[0]; C.version = v ? v.id : null; } return cache.estado; }
  async function calc(mc = false) { await estado(); if (!C.version) throw new Error("No hay presupuestos: creá uno en Presupuesto › Versiones."); const k = `${C.version}|${C.escenario}|${mc}`; if (!cache[k]) cache[k] = await api(`/api/calculo/${C.version}?escenario=${C.escenario}${mc ? "&mc=1" : ""}`); return cache[k]; }
  async function ctrl() { await estado(); if (!C.version) throw new Error("No hay presupuestos: creá uno en Presupuesto › Versiones."); const k = "ctrl" + C.version; if (!cache[k]) cache[k] = await api(`/api/control/${C.version}`); return cache[k]; }
  const limpiar = () => Object.keys(cache).forEach(k => delete cache[k]);
  UI.ppto = { estado, calc, ctrl, limpiar };
  const rows = df => { const o = {}; df.columns.forEach((c, j) => o[c] = df.data.map(r => r[j])); return o; };
  UI.rows = rows;
  const suma = a => a.reduce((x, y) => x + (y || 0), 0);

  // ---------------------------------------------------------------- filtros globales
  UI.filtro("version", () => { const e = el('<div class="filtro"><label>Presupuesto</label><select><option>…</option></select></div>');
    estado().then(s => { $("select", e).innerHTML = s.versiones.map(v => `<option value="${v.id}" ${v.id == C.version ? "selected" : ""}>${v.id} · ${esc(v.nombre)}${v.estado === "aprobado" ? " ✔" : ""}</option>`).join(""); });
    $("select", e).onchange = ev => UI.setCtx("version", +ev.target.value); return e; });
  UI.filtro("escenario", () => { const e = el('<div class="filtro"><label>Escenario de venta</label></div>'); e.append(seg([["central", "Central"], ["p10", "Malo P10"], ["p90", "Bueno P90"]], C.escenario, v => UI.setCtx("escenario", v))); return e; });
  UI.filtro("entidad", () => { const e = el('<div class="filtro"><label>Entidad</label><select><option>Consolidado</option></select></div>');
    calc().then(c => { const g = (t, xs) => `<optgroup label="${t}">${xs.map(x => `<option ${x === C.entidad ? "selected" : ""}>${esc(x)}</option>`).join("")}</optgroup>`;
      const ent = c.entidades; $("select", e).innerHTML = `<option ${C.entidad === "Consolidado" ? "selected" : ""}>Consolidado</option>` + g("Plazas", ent.filter(x => x.tipo === "plaza").map(x => x.entidad)) + g("Negocios", ent.filter(x => x.tipo === "negocio").map(x => x.entidad)) + g("Áreas centrales", ent.filter(x => x.tipo === "area").map(x => x.entidad)); }).catch(() => { });
    $("select", e).onchange = ev => UI.setCtx("entidad", ev.target.value); return e; });
  UI.filtro("mes", () => { const e = el('<div class="filtro"><label>Mes</label><select></select></div>');
    estado().then(s => { const f0 = s.foto || {}; const hasta = f0.cerrado || f0.hasta; if (!hasta) return; const ms = []; let [y, m] = hasta.split("-").map(Number); for (let i = 0; i < 18; i++) { ms.push(`${y}-${String(m).padStart(2, "0")}`); m--; if (!m) { m = 12; y--; } }
      if (!C.mes || !ms.includes(C.mes)) C.mes = ms[0]; $("select", e).innerHTML = ms.map(x => `<option value="${x}" ${x === C.mes ? "selected" : ""}>${f.mes(x)}${x === f0.cerrado ? " (último cerrado)" : ""}</option>`).join(""); });
    $("select", e).onchange = ev => UI.setCtx("mes", ev.target.value); return e; });
  UI.filtro("actualizar", () => { const e = el('<button class="btn pri" title="Trae lo real de la base del ERP (sólo lectura) y recalcula">Actualizar</button>');
    e.onclick = async () => { try { await api("/api/actualizar", { method: "POST" }); toast("Leyendo la base: 3 a 5 minutos. Podés seguir trabajando."); vigilar(); } catch (er) { toast(er.message); } }; return e; });
  function vigilar() { const t = setInterval(async () => { const s = await estado(true); pie(s); if (!s.actualizando && !s.optimizando) { clearInterval(t); limpiar(); toast("Listo: datos actualizados."); UI.rutear(); } }, 5000); }
  function pie(s) { const p = $("#pieNav"); if (!p || !s) return; const fo = s.foto || {}; p.innerHTML = fo.error ? "Sin foto de lo real" : `Real hasta <b>${f.mes(fo.hasta)}</b><br>Último cierre ${f.mes(fo.cerrado)}<br>Foto ${String(fo.generado || "").replace("T", " ").slice(0, 16)}${s.actualizando ? "<br>Actualizando…" : ""}`; }
  UI.onCtx(() => { }); setTimeout(() => estado().then(pie).catch(() => { }), 300);

  // ---------------------------------------------------------------- piezas de presupuesto
  function cascadaResultado(E, titulo) {
    const t = k => suma(E[k]);
    return [{ n: "Margen bruto", v: t("Margen bruto"), total: true, nota: `Venta ${f.M(t("Ventas"))} M − costo ${f.M(-t("Costo de ventas"))} M (${f.P(t("Margen bruto") / t("Ventas"))} de la venta)` },
      { n: "Bonificaciones y recuperos", v: t("Bonificaciones y recuperos") + t("Otros ingresos operativos"), partes: [{ n: "Bonificaciones y recuperos", v: t("Bonificaciones y recuperos") }, { n: "Otros ingresos operativos", v: t("Otros ingresos operativos") }] },
      { n: "Estructura", v: t("Estructura"), partes: [{ n: "Fija", v: t("Gastos: fijo") }, { n: "Semifija y no recurrente", v: t("Gastos: semifijo y no recurrente") }, { n: "Variable", v: t("Gastos: variable") }], nota: "De la estructura, sueldos y cargas: " + f.M(t("Sueldos y cargas")) + " M" },
      { n: "Amortizaciones", v: t("Amortizaciones") }, { n: "EBIT", v: t("EBIT"), total: true }, { n: "Resultados financieros", v: t("Resultados financieros") },
      { n: "Impuesto", v: t("Impuesto a las ganancias") }, { n: "Resultado neto", v: t("Resultado neto"), total: true }];
  }
  UI.cascadaResultado = cascadaResultado;
  // de la venta al EBIT, cada escalón con su % de la venta (la cascada del resumen y de la apertura de un mes)
  function cascadaVenta(E, j) {
    const t = k => j == null ? suma(E[k]) : (E[k][j] || 0), V = t("Ventas") || 1, pc = v => " · " + f.P(Math.abs(v) / V, 1) + " de la venta";
    const sue = t("Sueldos y cargas"), fij = t("Gastos: fijo") - sue;
    return [{ n: "Venta", v: t("Ventas"), total: true, nota: "Venta presupuestada del período: el 100 %" },
      { n: "Costo de ventas", v: t("Costo de ventas"), nota: "Lo que cuesta la mercadería vendida" + pc(t("Costo de ventas")) },
      { n: "Margen bruto", v: t("Margen bruto"), total: true, nota: "Venta − costo" + pc(t("Margen bruto")) },
      { n: "Bonificaciones y recuperos", v: t("Bonificaciones y recuperos") + t("Otros ingresos operativos"), partes: [{ n: "Bonificaciones y recuperos", v: t("Bonificaciones y recuperos") }, { n: "Otros ingresos operativos", v: t("Otros ingresos operativos") }],
        nota: "Bonificaciones que liquidan los proveedores (en bloque: julio revierte, junio y feb–mar suman) y recuperos" + pc(t("Bonificaciones y recuperos") + t("Otros ingresos operativos")) },
      { n: "Sueldos y cargas", v: sue, nota: "Dotación × costo por persona × 13 sueldos" + pc(sue) },
      { n: "Gastos fijos", v: fij, nota: "Alquileres, honorarios, servicios: no se mueven con la venta" + pc(fij) },
      { n: "Semifijos y no recurrentes", v: t("Gastos: semifijo y no recurrente"), nota: "Escalones que cambian con el nivel de actividad" + pc(t("Gastos: semifijo y no recurrente")) },
      { n: "Gastos variables", v: t("Gastos: variable"), nota: "Fletes, comisiones, impuestos sobre la venta: se mueven con la venta" + pc(t("Gastos: variable")) },
      { n: "Amortizaciones", v: t("Amortizaciones"), nota: "Desgaste de los bienes de uso" + pc(t("Amortizaciones")) },
      { n: "EBIT", v: t("EBIT"), total: true, nota: "Resultado operativo" + pc(t("EBIT")) }].map(p => ({ ...p, pct: p.v / V }));
  }
  UI.cascadaVenta = cascadaVenta;
  // por qué un mes da lo que da: los dos o tres rubros que más lo mueven
  function porQueMes(E, j) {
    const V = E.Ventas[j] || 1, b = E["Bonificaciones y recuperos"][j], mb = E["Margen bruto"][j], es_ = E.Estructura[j], eb = E.EBIT[j];
    let t = `Venta ${f.M(E.Ventas[j])} M · margen bruto ${f.M(mb)} M (${f.P(mb / V)}) · bonificaciones y recuperos ${f.M(b)} M · estructura ${f.M(es_)} M (${f.P(-es_ / V)}) → EBIT ${f.M(eb)} M.`;
    if (b < -0.3 * Math.abs(mb)) t += " El mes cae por la reversión de bonificaciones que los proveedores liquidan en julio (calendario real), no por gastos.";
    else if (eb < 0 && mb < -es_) t += " La venta del mes no alcanza: el margen bruto no cubre la estructura fija (mes de baja estacional).";
    return t;
  }
  function limites(c) {
    const filas = []; (c.mc && c.mc.limites || []).forEach(l => filas.push({ t: l.txt, v: fmtU(l.valor, l.unidad), tope: l.sentido + " " + fmtU(l.limite, l.unidad), e: l.dentro }));
    c.operativos.forEach(l => { const vs = l.valores, peor = l.sentido === ">=" ? Math.min(...vs) : Math.max(...vs); filas.push({ t: l.txt, v: "peor mes " + fmtU(peor, l.unidad), tope: l.sentido + " " + fmtU(l.limite, l.unidad), e: !l.meses_fuera.length, n: l.meses_fuera.length }); });
    return tabla([{ t: "Límite", k: "t", x: 1 }, { t: "Valor", k: "v" }, { t: "Tope", k: "tope" }, { t: "", k: "e", fmt: (v, r) => v ? '<span class="chip ok">✓ dentro</span>' : `<span class="chip no">✕ fuera${r.n ? " " + r.n + " m" : ""}</span>` }], filas);
  }
  const fmtU = (v, u) => v == null ? "–" : u === "pct" ? f.P(v) : u === "x" ? f.N(v, 2) : f.M(v) + " M";

  // ---------------------------------------------------------------- RESUMEN
  UI.vista({ id: "presupuesto", grupo: "Presupuesto", titulo: "Resumen del presupuesto", sub: "Estado de resultados, caja y riesgo del ejercicio", icono: "grafico", filtros: ["version", "escenario", "actualizar"],
    render: async root => {
      const c = await calc(), r = c.resumen, o = c.optimizacion, E = rows(c.er), B = rows(c.balance), ms = c.meses.map(f.mes);
      root.innerHTML = kpis([
        { l: "Venta", v: f.M(r.ventas) + " M", s: `EJ${String(c.meta.ej).slice(2)} · escenario ${C.escenario}` },
        { l: "Margen bruto", v: f.M(r.margen_bruto) + " M", s: f.P(r.margen_bruto / r.ventas) + " de la venta" },
        { l: "Estructura total", v: f.P(r.estructura_total / r.ventas), s: f.M(r.estructura_total) + " M · tope 11 %", tono: r.estructura_total / r.ventas > .11 ? "av" : "pos" },
        { l: "EBIT", v: f.M(r.ebit) + " M", s: f.P(r.ebit / r.ventas) + " de la venta", vc: cls(r.ebit) },
        { l: "EVA del año", v: f.M(r.eva) + " M", s: "capital medio " + f.M(r.capital_medio) + " M", vc: cls(r.eva), tono: r.eva >= 0 ? "pos" : "neg" },
        { l: "P(EVA > 0)", v: o && o.optimo ? f.P(o.optimo.mc.p_eva_pos, 0) : "–", s: o && o.base ? "sin palancas " + f.P(o.base.mc.p_eva_pos, 0) : "correr Riesgo" },
        { l: "Deuda bancaria máxima", v: f.M(r.deuda_max) + " M", s: "en " + f.mes(r.mes_deuda_max) },
        { l: "Dotación", v: f.N(r.dotacion), s: "personas (estimada)" }]);
      const f1 = el('<div class="fila f2"></div>');
      const cg = card("De la venta al EBIT", "Cascada del año en millones de USD, cada escalón con su % de la venta. Tocá un escalón para abrirlo.", grafDiv("alto"));
      const cm = card("Venta mes a mes", "Millones de USD · la estacionalidad de la campaña", grafDiv("alto")); f1.append(cg, cm); root.append(f1);
      const pv = cascadaVenta(E), mxv = Math.max(...pv.filter(x => !["Venta", "Costo de ventas"].includes(x.n)).map(x => Math.abs(x.v))) * 2.2;
      G.cascada($(".graf", cg), pv, { corte: Math.abs(pv[0].v) > 3 * mxv ? mxv : null, extra: { xAxis: { axisLabel: { rotate: 0, interval: 0, width: 66, overflow: "break", fontSize: 10.5, lineHeight: 12 } } }, etiqueta: p => `${f.M(p.v, 1)} · ${f.P(Math.abs(p.pct), 1)}`, alClic: (i, p) => UI.drill.escalon(p.n === "Venta" ? "Ventas" : p.n, { fuente: "ppto" }) });
      G.barras($(".graf", cm), { alClic: j => UI.drill.abrir({ grupos: ["Ventas"], fuente: "ppto", desde: c.meses[j], hasta: c.meses[j], titulo: "Venta de " + f.mes(c.meses[j]) }), cats: ms, series: [{ n: "Venta", d: E.Ventas, slot: 0 }], nota: j => `Margen bruto ${f.M(E["Margen bruto"][j])} M (${f.P(E["Margen bruto"][j] / E.Ventas[j])}) · estructura ${f.M(-E["Estructura total"][j])} M` });
      const f2 = el('<div class="fila f3"></div>');
      const ce = card("EBIT mes a mes", "Millones de USD. Pasá el mouse para ver por qué; tocá un mes para ver su composición de la venta al EBIT", grafDiv());
      const cc = card("Caja y deuda bancaria", "Cierre de cada mes: la deuda se toma para sostener la caja mínima", grafDiv());
      const cl = card("Límites del año", "Apetito de riesgo y límites operativos", limites(c)); f2.append(ce, cc, cl); root.append(f2);
      G.barras($(".graf", ce), { alClic: j => UI.drill.abrir({ grupos: ["Ventas", "Costo de ventas", "Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos", "Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables", "Amortizaciones"], por: "grupo", fuente: "ppto", desde: c.meses[j], hasta: c.meses[j], titulo: "EBIT de " + f.mes(c.meses[j]) + ": de la venta al resultado" }), cats: ms, series: [{ n: "EBIT", d: E.EBIT, colores: E.EBIT.map(v => v >= 0 ? col("--s3") : col("--s8")) }], nota: j => porQueMes(E, j) });
      G.lineas($(".graf", cc), { x: ms, series: [{ n: "Caja", d: B.Disponibilidades, slot: 3 }, { n: "Deuda bancaria", d: B["Deudas financieras"], slot: 7, area: true }] });
      if (c.valor_palancas) root.append(card("Valor de cada palanca en el año", "Cada palanca sola, desde el primer mes que se puede decidir hoy (miles de USD)", (() => { const d = grafDiv(); setTimeout(() => G.barras(d, { cats: c.valor_palancas.map(p => p.nombre), series: [{ n: "Δ EVA del año", d: c.valor_palancas.map(p => p.d_eva), colores: c.valor_palancas.map(p => p.d_eva >= 0 ? col("--s3") : col("--s8")) }], horizontal: true, unidad: "K", nota: j => { const p = c.valor_palancas[j]; return `Desde ${f.mes(p.desde)} · plazo ${p.plazo_meses} meses · P(EVA>0) ${f.PP(p.d_p_eva_pos)} · deuda P90 ${f.K(p.d_deuda_p90)} mil. ${p.fuente}`; } }), 0); return d; })()));
    } });

  // ---------------------------------------------------------------- ESTADOS
  UI.vista({ id: "presupuesto/estados", grupo: "Presupuesto", titulo: "Estados presupuestados", sub: "Resultados, situación patrimonial y flujo de fondos mes a mes", icono: "tabla", filtros: ["version", "escenario"],
    render: async root => {
      const c = await calc(); let k = C._est || "er", vv = C._estv || "ppto";
      const cont = el("<div></div>");
      const pint = async () => {
        let real = null; if (vv !== "ppto") { const ct = await ctrl(); real = ct[k] && ct[k].real; }
        const src = c[k], p = rows(src), meses = c.meses, r = real ? rows(real) : null, rm = real ? real.index : [];
        const fuertes = ["Margen bruto", "Estructura", "EBITDA", "EBIT", "Resultado neto", "Activo", "Pasivo", "Patrimonio neto", "Flujo operativo", "Flujo libre", "Variación de caja", "Caja al cierre"];
        const flujo = k === "er" || k === "flujo";
        const filas = src.columns.map(ln => { const o = { l: ln }; let tot = 0; meses.forEach((m, i) => { const pv = p[ln][i]; let v = pv; if (vv !== "ppto") { const j = rm.indexOf(m); v = j < 0 || !r[ln] ? null : (vv === "real" ? r[ln][j] : r[ln][j] - pv); } o[m] = v; tot += v || 0; }); o.tot = flujo && ln !== "Caja al cierre" ? tot : null; return o; });
        const fm = k === "indicadores" ? (x => x == null ? "" : Math.abs(x) < 50 ? f.N(x, 2) : f.K(x)) : (x => x == null ? "" : f.K(x));
        cont.innerHTML = ""; cont.append(card({ er: "Estado de resultados", balance: "Situación patrimonial", flujo: "Flujo de fondos", indicadores: "Indicadores" }[k], `Miles de USD${vv === "var" ? " · real − presupuesto (+ es mejor en resultados)" : vv === "real" ? " · real hasta " + f.mes(rm[rm.length - 1]) : ""}`,
          tabla([{ t: "", k: "l" }, ...meses.map(m => ({ t: f.mes(m), k: m, fmt: fm, signo: vv === "var" })), ...(flujo ? [{ t: "Año", k: "tot", fmt: fm }] : [])], filas, { tot: r0 => fuertes.includes(r0.l) })));
        if (k === "flujo" && vv === "ppto" && c.flujo_directo) { const d = rows(c.flujo_directo); cont.append(card("Método directo", "Cobranzas y pagos a proveedores (miles de USD)", tabla([{ t: "", k: "l" }, ...meses.map(m => ({ t: f.mes(m), k: m, fmt: fm })), { t: "Año", k: "tot", fmt: fm }], Object.keys(d).map(l => { const o = { l, tot: suma(d[l]) }; meses.forEach((m, i) => o[m] = d[l][i]); return o; })))); }
      };
      const bar = el('<div class="fila" style="grid-template-columns:auto auto 1fr;align-items:center"></div>');
      bar.append(seg([["er", "Resultados"], ["balance", "Situación patrimonial"], ["flujo", "Flujo de fondos"], ["indicadores", "Indicadores"]], k, v => { k = C._est = v; pint(); }));
      bar.append(seg([["ppto", "Presupuesto"], ["real", "Real"], ["var", "Real − presupuesto"]], vv, v => { vv = C._estv = v; pint(); }));
      root.append(bar, cont); await pint();
    } });

  // ---------------------------------------------------------------- ENTIDADES
  UI.vista({ id: "presupuesto/entidades", grupo: "Presupuesto", titulo: "Presupuesto por entidad", sub: "Plazas, negocios y áreas: EVA, tope de estructura y dotación", icono: "gente", filtros: ["version", "escenario"],
    render: async root => {
      const c = await calc(), ent = c.entidades, tp = {}; (c.topes || []).forEach(t => tp[t.entidad] = t);
      const neg = ent.filter(e => e.tipo !== "area"), ar = ent.filter(e => e.tipo === "area");
      const f1 = el('<div class="fila f2"></div>');
      const cd = card("Dónde se crea y dónde se destruye valor", "Capital (eje x) contra EVA (eje y); el tamaño es la venta. Arriba de la línea crean valor.", grafDiv("alto"));
      const ce = card("Fijo propio contra su tope", "Miles de USD: lo que excede el tope se recorta (hasta 25 % en el año); el resto es decisión estratégica", grafDiv("alto"));
      f1.append(cd, ce); root.append(f1);
      G.dispersion($(".graf", cd), { puntos: neg.map(e => ({ n: e.entidad, x: e.capital, y: e.eva, r: e.ventas, g: e.tipo === "plaza" ? "Plazas" : "Negocios", txt: `ROIC ${e.roic == null ? "–" : f.P(e.roic)} · EBIT ${f.M(e.ebit)} M · dotación ${e.dotacion}` })), ejes: { x: { t: "Capital", u: "M" }, y: { t: "EVA", u: "M" }, r: { t: "Venta", u: "M" } }, cuadrantes: { x0: 0, y0: 0 } });
      const ord = neg.filter(e => e.fijo_propio > 0).sort((a, b) => b.fijo_propio - a.fijo_propio);
      G.barras($(".graf", ce), { alClic: j => UI.drill.abrir({ grupos: UI.drill.ESTRUCTURA, fuente: "ppto", desde: c.meses[0], hasta: c.meses.at(-1), entidad: ord[j].entidad, titulo: ord[j].entidad }), cats: ord.map(e => e.entidad), series: [{ n: "Fijo propio", d: ord.map(e => e.fijo_propio), colores: ord.map(e => (tp[e.entidad] || {}).exceso > 0 ? col("--s2") : col("--s1")) }], ref: { n: "Tope", d: ord.map(e => (tp[e.entidad] || {}).tope ?? null) }, horizontal: true, unidad: "K", nota: j => { const t = tp[ord[j].entidad] || {}; return `Tope ${f.K(t.tope)} mil · recorte ${f.K(t.exceso)} mil (${t.personas_menos || 0} personas) · brecha estratégica ${f.K(t.brecha_estrategica)} mil`; } });
      const det = el('<div id="detEnt"></div>');
      root.append(card("Negocios", "Miles de USD. Tocá una fila para ver su presupuesto mes a mes y su dotación.", tabla([{ t: "Negocio", k: "entidad" }, { t: "Venta", k: "ventas", fmt: f.K }, { t: "Margen bruto", k: "margen_bruto", fmt: f.K }, { t: "Estructura central", k: "estructura_central", fmt: f.K }, { t: "EBIT", k: "ebit", fmt: f.K, signo: 1 }, { t: "Capital", k: "capital", fmt: f.K }, { t: "ROIC", k: "roic", fmt: v => v == null ? "–" : f.P(v) }, { t: "EVA", k: "eva", fmt: f.K, signo: 1 }, { t: "Dotación", k: "dotacion" }, { t: "Fijo propio", k: "fijo_propio", fmt: f.K }, { t: "Tope", k: "tope", fmt: f.K }, { t: "Recorte", k: "exceso", fmt: f.K }, { t: "Brecha estratégica", k: "brecha", fmt: f.K }],
        neg.map(e => ({ ...e, tope: (tp[e.entidad] || {}).tope, exceso: (tp[e.entidad] || {}).exceso, brecha: (tp[e.entidad] || {}).brecha_estrategica })), { clic: r0 => detalle(r0.entidad, det), barras: ["eva"] })));
      root.append(card("Áreas centrales", "Se reparten a los negocios con su criterio (miles de USD)", tabla([{ t: "Área", k: "entidad" }, { t: "Criterio de reparto", k: "criterio", x: 1 }, { t: "Estructura propia", k: "estructura_propia", fmt: f.K }, { t: "Fijo", k: "fijo_propio", fmt: f.K }, { t: "Variable", k: "variable_propio", fmt: f.K }, { t: "Dotación", k: "dotacion" }], ar, { clic: r0 => detalle(r0.entidad, det), barras: ["estructura_propia"] })));
      root.append(det);
    } });
  async function detalle(e, box) {
    box.innerHTML = '<div class="cargando">Cargando…</div>';
    const d = await api(`/api/entidad/${C.version}/${encodeURIComponent(e)}`), ms = d.meses.map(f.mes);
    box.innerHTML = "";
    const grupos = {}; d.filas.forEach(x => (grupos[x.grupo] = grupos[x.grupo] || []).push(x));
    const fila = el('<div class="fila f2"></div>');
    const gm = grafDiv("alto"); fila.append(card(`${esc(e)}: resultado mes a mes`, "Barras apiladas por rubro de control; pasá el mouse para ver la composición", gm));
    const gt = grafDiv("alto"); fila.append(card("Composición del gasto", "Tamaño = monto del año; tocá un bloque para abrirlo", gt)); box.append(fila);
    const gs = Object.keys(grupos).filter(g => !["Ventas"].includes(g));
    G.barras(gm, { alClic: (j, si) => UI.drill.abrir({ grupos: [gs[si]], fuente: "ppto", desde: d.meses[j], hasta: d.meses[j], entidad: e, titulo: `${e} · ${f.mes(d.meses[j])}` }), cats: ms, apilado: true, unidad: "K", series: gs.map((g, i) => ({ n: g, slot: i, d: d.meses.map((_, j) => suma(grupos[g].map(x => x.meses[j]))), partes: d.meses.map((_, j) => grupos[g].map(x => ({ n: x.detalle, v: x.meses[j] })).filter(x => x.v).sort((a, b) => Math.abs(b.v) - Math.abs(a.v))) })) });
    const gast = Object.entries(grupos).filter(([g]) => ["Sueldos y cargas", "Gastos fijos", "Gastos variables", "Gastos semifijos y no recurrentes"].includes(g));
    G.mapa(gt, { unidad: "K", arbol: gast.map(([g, xs]) => ({ n: g, v: -suma(xs.map(x => x.total)), hijos: xs.filter(x => x.total < 0).map(x => ({ n: x.detalle, v: -x.total })) })), profundidad: 1 });
    if (d.dotacion.length) box.append(card("Dotación", d.vendedores_erp ? `${d.vendedores_erp} vendedores facturan en el ERP (parte no está en relación de dependencia)` : "", tabla([{ t: "Puesto", k: "puesto" }, { t: "Personas", k: "personas" }, { t: "Costo por persona (USD/mes)", k: "costo_mes", fmt: f.N }, { t: "Costo anual (13 sueldos)", k: "anual", fmt: f.N }, { t: "Fuente", k: "fuente", x: 1 }], d.dotacion.map(x => ({ ...x, anual: x.personas * x.costo_mes * 13 })))));
    if (d.ajuste) box.append(el(`<div class="aviso">Ajuste al tope: ${f.K(d.ajuste.monto_anual)} mil USD por año desde ${f.mes(d.ajuste.desde)} (${d.ajuste.personas} personas; indemnizaciones estimadas ${f.K(d.ajuste.costo_salida)} mil USD una vez).</div>`));
    const filas = []; Object.entries(grupos).forEach(([g, xs]) => { const o = { l: g, sec: 1, tot: 0 }; d.meses.forEach((m, j) => { o[m] = suma(xs.map(x => x.meses[j])); o.tot += o[m]; }); filas.push(o); xs.slice(0, 40).forEach(x => { const q = { l: "   " + x.detalle + (x.cuenta ? " · " + x.cuenta : ""), tot: x.total }; d.meses.forEach((m, j) => q[m] = x.meses[j]); filas.push(q); }); });
    box.append(card("Detalle por cuenta", "Miles de USD (el Excel trae todas las líneas)", tabla([{ t: "Grupo · detalle", k: "l" }, ...d.meses.map(m => ({ t: f.mes(m), k: m, fmt: x => x ? f.K(x) : "" })), { t: "Año", k: "tot", fmt: f.K }], filas, { tot: r => r.sec, alto: 520 })));
    box.scrollIntoView({ behavior: "smooth" });
  }

  // ---------------------------------------------------------------- REGLAS
  UI.vista({ id: "presupuesto/reglas", grupo: "Presupuesto", titulo: "Reglas de decisión", sub: "Qué decidir hoy para que el año dé lo presupuestado", icono: "regla", filtros: ["version"],
    render: async root => {
      const c = await calc();
      root.append(card("Reglas", "Cada regla con su valor, su porqué, su responsable y cuándo se revisa", el(`<div class="reglas">${c.reglas.map(r => `<div class="regla"><div class="a">${esc(r.ambito)}</div><div class="r">${esc(r.regla)}</div><div class="v">${esc(r.valor)}</div><div class="p">${esc(r.por_que)}</div><div class="q">${esc(r.responsable)} · revisión: ${esc(r.revision)}</div></div>`).join("")}</div>`)));
      const pp = c.piso_partes, g = grafDiv();
      const fila = el('<div class="fila f2"></div>');
      fila.append(card("Piso de precio por plazo", "Margen mínimo sobre la venta para no destruir valor, por grado de riesgo del cliente", g));
      fila.append(card("Tabla del piso", `= variable ${f.P(pp.variable)} + fijo ${f.P(pp.fijo)} − bonificaciones ${f.P(pp.bonif)} + stock ${f.P(pp.stock)} + WACC × días ÷ 365 + mora del grado × 23 %`, tabla([{ t: "Plazo", k: "plazo_dias", fmt: v => v === 0 ? "Contado" : v + " días" }, { t: "Grado A", k: "grado_A", fmt: f.P }, { t: "Grado B", k: "grado_B", fmt: f.P }, { t: "Grado C", k: "grado_C", fmt: f.P }, { t: "Grado D", k: "grado_D", fmt: f.P }], c.piso_precio)));
      root.append(fila);
      G.lineas(g, { x: c.piso_precio.map(r => r.plazo_dias === 0 ? "Contado" : r.plazo_dias + " d"), unidad: "%", series: ["A", "B", "C", "D"].map((k, i) => ({ n: "Grado " + k, d: c.piso_precio.map(r => r["grado_" + k]), slot: i })), nota: "Una venta por debajo de la curva de su grado no cubre su variable, su parte del fijo, el plazo y la mora." });
    } });

  // ---------------------------------------------------------------- RIESGO
  UI.vista({ id: "presupuesto/riesgo", grupo: "Presupuesto", titulo: "Riesgo del presupuesto", sub: "Monte Carlo del año contra el apetito de riesgo", icono: "riesgo", filtros: ["version"],
    render: async root => {
      const c = await calc(true), mc = c.mc;
      root.innerHTML = kpis([{ l: "P(EVA > 0)", v: f.P(mc.p_eva_pos, 0), s: "límite ≥ 50 %", tono: mc.p_eva_pos >= .5 ? "pos" : "neg" }, { l: "EVA mediano", v: f.M(mc.eva_p50) + " M", s: `P10 ${f.M(mc.eva_p10)} · P90 ${f.M(mc.eva_p90)}` }, { l: "Deuda máxima P90", v: f.M(mc.deuda_p90) + " M", s: "mediana " + f.M(mc.deuda_p50) + " M" }, { l: "Venta P10–P90", v: f.M(mc.ventas_p10, 0) + "–" + f.M(mc.ventas_p90, 0) + " M", s: mc.n + " futuros" }, { l: "Límites dentro", v: `${mc.dentro} de ${mc.limites.length}`, tono: mc.dentro === mc.limites.length ? "pos" : "av" }]);
      const fila = el('<div class="fila f2"></div>'), g = grafDiv("alto");
      fila.append(card("Distribución del EVA del año", "Cada barra es un tramo de EVA; en rojo los futuros que destruyen valor", g));
      fila.append(card("Apetito de riesgo", "Los siete límites de la hoja de ruta, aplicados al año", limites(c))); root.append(fila);
      const [cnt, ed] = mc.hist_eva, x = cnt.map((_, i) => (ed[i] + ed[i + 1]) / 2);
      G.barras(g, { cats: x.map(v => f.M(v, 1)), series: [{ n: "Futuros", d: cnt, colores: x.map(v => v < 0 ? col("--s8") : col("--s3")) }], unidad: "n", nota: j => `EVA entre ${f.M(ed[j])} y ${f.M(ed[j + 1])} M: ${cnt[j]} de ${mc.n} futuros (${f.P(cnt[j] / mc.n)})` });
    } });

  // ---------------------------------------------------------------- SUPUESTOS
  UI.vista({ id: "presupuesto/supuestos", grupo: "Presupuesto", titulo: "Supuestos", sub: "Todo lo editable del presupuesto: venta, margen, días, estructura, dotación, finanzas y palancas", icono: "engranaje", filtros: ["version"],
    render: async root => {
      await estado(); const v = await api("/api/version/" + C.version), s = v.supuestos, c = await calc();
      const pc = x => f.N(x * 100, 1), rd = t => { const n = parseFloat(String(t).replace(/\./g, "").replace(",", ".")); return isNaN(n) ? 0 : n; };
      const acc = el('<div class="row" style="display:flex;gap:8px;margin-bottom:14px"><button class="btn" id="prev">Recalcular (vista previa)</button><button class="btn pri" id="guar">Guardar cambios</button><span class="t2" style="align-self:center">«Guardar» deja los cambios en la versión con su motivo.</span></div>');
      root.append(acc); if (v.estado === "aprobado") root.append(el('<div class="aviso">Versión aprobada: para cambiarla, duplicala en Versiones.</div>'));
      const box = el("<div></div>"); root.append(box);
      let h = `<div class="card" style="margin-bottom:16px"><h2>Escenario y finanzas</h2><p class="nota">${esc(s.finanzas.nota || "")}</p><div style="display:flex;flex-wrap:wrap;gap:14px;margin-top:10px">` + [["sd_ventas", "Desvío de la venta %", 1], ["deriva_usd_pesos", "Cambio en USD de los gastos en pesos %", 1], ["finanzas.wacc", "WACC %", 1], ["finanzas.tasa_deuda", "Tasa de la deuda %", 1]].map(([p, t]) => `<label class="t2">${t}<br><input class="s" data-p="${p}" data-k="pct" value="${pc(p.split(".").reduce((o, k) => o[k], s))}"></label>`).join("") +
        [["finanzas.caja_minima", "Caja mínima"], ["finanzas.linea", "Línea bancaria"], ["finanzas.dividendos", "Dividendos"], ["finanzas.diferencia_cambio_anual", "Diferencia de cambio (USD/año)"]].map(([p, t]) => `<label class="t2">${t}<br><input class="n" data-p="${p}" value="${f.N(p.split(".").reduce((o, k) => o[k], s))}"></label>`).join("") + "</div></div>";
      h += `<div class="card" style="margin-bottom:16px"><h2>Palancas</h2><div class="tw"><table class="t"><thead><tr><th>Palanca</th><th>Intensidad (0 a 1)</th><th>Desde (AAAA-MM)</th><th>Efecto pleno</th><th>Plazo</th></tr></thead><tbody>` + c.palancas.map(p => { const q = (s.palancas || {})[p.id] || {}; return `<tr><td>${esc(p.nombre)}</td><td><input class="s" data-pal="${p.id}" data-f="intensidad" value="${f.N(q.intensidad || 0, 2)}"></td><td><input class="s" style="width:90px" data-pal="${p.id}" data-f="desde" value="${q.desde || ""}"></td><td>${f.N(p.efecto)} ${esc(p.unidad)}</td><td>${p.plazo} m</td></tr>`; }).join("") + "</tbody></table></div></div>";
      h += `<div class="card" style="margin-bottom:16px"><h2>Venta y margen por negocio y rubro</h2><p class="nota">Venta base = último ejercicio real; margen sobre la venta.</p><div class="tw" style="max-height:460px"><table class="t"><thead><tr><th>Negocio · rubro</th><th>Venta base</th><th>Crecimiento %</th><th>Margen %</th><th>Venta presupuestada</th></tr></thead><tbody>` + Object.entries(s.negocios).map(([e, n]) => Object.entries(n.rubros).map(([r, rr]) => `<tr><td>${esc(e)} · ${esc(r)}</td><td><input class="n" data-neg="${esc(e)}" data-rub="${esc(r)}" data-f="venta" value="${f.N(rr.venta)}"></td><td><input class="s" data-neg="${esc(e)}" data-rub="${esc(r)}" data-f="crecimiento" value="${pc(rr.crecimiento)}"></td><td><input class="s" data-neg="${esc(e)}" data-rub="${esc(r)}" data-f="margen" value="${pc(rr.margen)}"></td><td>${f.N(rr.venta * (1 + rr.crecimiento))}</td></tr>`).join("")).join("") + "</tbody></table></div></div>";
      const MES = ["jul", "ago", "sep", "oct", "nov", "dic", "ene", "feb", "mar", "abr", "may", "jun"];
      h += `<div class="card" style="margin-bottom:16px"><h2>Capital de trabajo: días de cada mes</h2><p class="nota">${esc(s.capital_trabajo.nota || "")}</p><div class="tw"><table class="t"><thead><tr><th>Días</th>${MES.map(m => `<th>${m}</th>`).join("")}</tr></thead><tbody>` + [["dias_inventario", "Inventario"], ["dias_proveedores", "Proveedores"]].map(([k, t]) => `<tr><td>${t}</td>` + s.capital_trabajo[k].map((x, i) => `<td><input class="s" data-ct="${k}" data-i="${i}" value="${f.N(x)}"></td>`).join("") + "</tr>").join("") + Object.entries(s.negocios).map(([e, n]) => `<tr><td>Cobro · ${esc(e)}</td>` + n.dias_cobro.map((x, i) => `<td><input class="s" data-dc="${esc(e)}" data-i="${i}" value="${f.N(x)}"></td>`).join("") + "</tr>").join("") + "</tbody></table></div></div>";
      h += `<div class="card"><h2>Estructura y dotación por entidad</h2><p class="nota">Fijos y escalones en USD por año; variables en % de la venta. La dotación es una estimación: cargá la de RR.HH.</p>` + Object.entries(s.estructura).map(([e, es]) => `<details class="d"><summary>${esc(e)} · ${es.dotacion.reduce((a, d) => a + d.personas, 0)} personas · ${es.lineas.length} cuentas</summary><div class="tw"><table class="t"><thead><tr><th>Puesto / cuenta</th><th>Tipo</th><th>Personas</th><th>Costo/mes</th><th>Anual (USD)</th><th>% de la venta</th><th>Real base</th></tr></thead><tbody>` +
        es.dotacion.map((d, i) => `<tr><td>${esc(d.puesto)}</td><td>dotación</td><td><input class="s" data-dot="${esc(e)}" data-i="${i}" data-f="personas" value="${d.personas}"></td><td><input class="n" data-dot="${esc(e)}" data-i="${i}" data-f="costo_mes" value="${f.N(d.costo_mes)}"></td><td>${f.N(d.personas * d.costo_mes * 13)}</td><td></td><td></td></tr>`).join("") +
        es.lineas.map((l, i) => `<tr><td>${esc(l.detalle)} <span class="mut">${l.cuenta}</span></td><td>${l.tipo}</td><td></td><td></td><td>${l.tipo !== "variable" ? `<input class="n" data-lin="${esc(e)}" data-i="${i}" data-f="anual" value="${f.N(l.anual)}">` : ""}</td><td>${l.tipo === "variable" ? `<input class="s" data-lin="${esc(e)}" data-i="${i}" data-f="pct" value="${f.N(l.pct * 100, 2)}">` : ""}</td><td>${f.N(l.real_base)}</td></tr>`).join("") + "</tbody></table></div></details>").join("") + "</div>";
      box.innerHTML = h;
      const leer = () => { const x = JSON.parse(JSON.stringify(s));
        $$("input[data-p]", box).forEach(i => { const p = i.dataset.p.split("."), val = i.dataset.k === "pct" ? rd(i.value) / 100 : rd(i.value); let o = x; p.slice(0, -1).forEach(k => o = o[k]); o[p.at(-1)] = val; });
        x.palancas = x.palancas || {}; $$("input[data-pal]", box).forEach(i => { const p = x.palancas[i.dataset.pal] = x.palancas[i.dataset.pal] || {}; p[i.dataset.f] = i.dataset.f === "desde" ? (i.value || null) : rd(i.value); });
        $$("input[data-neg]", box).forEach(i => { const r = x.negocios[i.dataset.neg].rubros[i.dataset.rub]; r[i.dataset.f] = i.dataset.f === "venta" ? rd(i.value) : rd(i.value) / 100; });
        $$("input[data-ct]", box).forEach(i => x.capital_trabajo[i.dataset.ct][+i.dataset.i] = rd(i.value));
        $$("input[data-dc]", box).forEach(i => x.negocios[i.dataset.dc].dias_cobro[+i.dataset.i] = rd(i.value));
        $$("input[data-dot]", box).forEach(i => x.estructura[i.dataset.dot].dotacion[+i.dataset.i][i.dataset.f] = rd(i.value));
        $$("input[data-lin]", box).forEach(i => { const l = x.estructura[i.dataset.lin].lineas[+i.dataset.i]; l[i.dataset.f] = i.dataset.f === "pct" ? rd(i.value) / 100 : rd(i.value); });
        return x; };
      $("#prev", acc).onclick = async () => { try { const x = leer(); x.escenario = C.escenario; const r = await api("/api/previa", { method: "POST", body: { supuestos: x } }); r.optimizacion = c.optimizacion; r.valor_palancas = c.valor_palancas; cache[`${C.version}|${C.escenario}|false`] = r; toast(`Vista previa: EVA ${f.M(r.resumen.eva)} M, EBIT ${f.M(r.resumen.ebit)} M (sin guardar).`); } catch (e) { toast(e.message); } };
      $("#guar", acc).onclick = async () => { const motivo = prompt("Motivo del cambio (queda en el historial):", ""); if (motivo === null) return; try { await api("/api/version/" + C.version, { method: "POST", body: { supuestos: leer(), motivo } }); limpiar(); toast("Guardado."); UI.rutear(); } catch (e) { toast(e.message); } };
    } });

  // ---------------------------------------------------------------- VERSIONES
  UI.vista({ id: "presupuesto/versiones", grupo: "Presupuesto", titulo: "Versiones", sub: "Alta, optimización, aprobación e historial", icono: "doc", filtros: [],
    render: async root => {
      const s = await estado(true);
      const alta = card("Nuevo presupuesto desde lo real", "Toma el último ejercicio cerrado como base", el('<div style="display:flex;gap:10px;flex-wrap:wrap;align-items:end"><label class="t2">Ejercicio<br><input class="s" id="nvEj" placeholder="2027"></label><label class="t2">Crecimiento %<br><input class="s" id="nvCre" value="4,2"></label><label class="t2">Nombre<br><input class="c" id="nvNom" style="width:260px"></label><button class="btn pri" id="nvOk">Crear</button></div>'));
      root.append(alta);
      $("#nvOk", alta).onclick = async () => { try { const r = await api("/api/nuevo", { method: "POST", body: { ej: $("#nvEj", alta).value ? +$("#nvEj", alta).value : null, crecimiento: parseFloat($("#nvCre", alta).value.replace(",", ".")) / 100, nombre: $("#nvNom", alta).value || null } }); C.version = r.id; limpiar(); toast("Presupuesto creado."); UI.rutear(); } catch (e) { toast(e.message); } };
      const t = tabla([{ t: "Versión", k: "n" }, { t: "EJ", k: "ej" }, { t: "Estado", k: "estado", fmt: v => v === "aprobado" ? '<span class="chip ok">aprobado</span>' : '<span class="chip neu">borrador</span>' }, { t: "Creada", k: "creado", fmt: v => String(v || "").replace("T", " ").slice(0, 16) }, { t: "Autor", k: "autor" }, { t: "Acciones", k: "id", fmt: (v, r) => `<span style="display:inline-flex;gap:6px"><button class="btn chico" data-a="ver" data-v="${v}">Ver</button><button class="btn chico" data-a="optimizar" data-v="${v}">Optimizar</button><button class="btn chico" data-a="duplicar" data-v="${v}">Duplicar</button>${r.estado !== "aprobado" ? `<button class="btn chico" data-a="aprobar" data-v="${v}">Aprobar</button><button class="btn chico" data-a="borrar" data-v="${v}">Borrar</button>` : ""}</span>` }],
        s.versiones.map(v => ({ ...v, n: `${v.id} · ${v.nombre}` })));
      root.append(card("Versiones", "«Optimizar» activa las palancas que crean valor, ajusta el fijo de cada negocio a su tope y crea una versión nueva (≈ 30 s)", t));
      $$("button[data-a]", t).forEach(b => b.onclick = async () => { const a = b.dataset.a, v = +b.dataset.v;
        if (a === "ver") { UI.setCtx("version", v); location.hash = "#/presupuesto"; return; }
        if (a === "borrar" && !confirm("¿Borrar la versión " + v + "?")) return; if (a === "aprobar" && !confirm("Aprobar fija la versión: después sólo se puede duplicar. ¿Seguir?")) return;
        try { const r = await api(`/api/version/${v}/${a}`, { method: "POST" }); limpiar(); if (a === "optimizar") { toast("Optimizando (≈ 30 s)…"); vigilar(); } else { toast("Hecho."); if (r.id) C.version = r.id; UI.rutear(); } } catch (e) { toast(e.message); } });
      const h = (await api("/api/historial")).historial;
      root.append(card("Historial", "", tabla([{ t: "Fecha", k: "fecha", fmt: v => String(v).replace("T", " ") }, { t: "Usuario", k: "usuario" }, { t: "Versión", k: "version" }, { t: "Acción", k: "accion" }, { t: "Detalle", k: "detalle", x: 1 }], h, { alto: 420 })));
    } });

  // ---------------------------------------------------------------- CONTROL DEL PRESUPUESTO (en Cierre y reporting)
  UI.vista({ id: "control", grupo: "Cierre y reporting", titulo: "Control del presupuesto", sub: "Real contra presupuesto: qué pasó y por qué", icono: "check", filtros: ["version", "actualizar"],
    render: async root => {
      const c = await ctrl(), cer = c.cerrados;
      (c.calidad || []).forEach(a => root.append(el(`<div class="aviso">${esc(a)}</div>`)));
      if (!cer.length) { root.append(el('<div class="aviso info">Todavía no hay meses cerrados del ejercicio.</div>')); return; }
      const p = rows(c.er.ppto), r = rows(c.er.real), ip = c.er.ppto.index, ir = c.er.real.index, s = (d, ix, k) => cer.reduce((a, m) => a + (d[k][ix.indexOf(m)] || 0), 0);
      const vP = s(p, ip, "Ventas"), vR = s(r, ir, "Ventas"), eP = s(p, ip, "EBIT"), eR = s(r, ir, "EBIT");
      root.insertAdjacentHTML("beforeend", kpis([{ l: `Venta ${f.mes(cer[0])} a ${f.mes(cer.at(-1))}`, v: f.M(vR) + " M", s: `presupuesto ${f.M(vP)} M`, d: f.P(vR / vP - 1) + " contra el presupuesto", dc: cls(vR - vP) },
        { l: "EBIT acumulado", v: f.M(eR) + " M", s: "presupuesto " + f.M(eP) + " M", vc: cls(eR), d: f.S(eR - eP) + " M", dc: cls(eR - eP), tono: eR >= eP ? "pos" : "neg" },
        ...(c.eva && c.eva.eva_real != null ? [{ l: "EVA acumulado", v: f.M(c.eva.eva_real) + " M", s: "presupuesto " + f.M(c.eva.eva_ppto) + " M", vc: cls(c.eva.eva_real), d: f.S(c.eva.eva_real - c.eva.eva_ppto) + " M", dc: cls(c.eva.eva_real - c.eva.eva_ppto) }] : []),
        ...(c.estimado && c.estimado.er ? [{ l: "Estimado de cierre · EBIT", v: f.M(c.estimado.er.EBIT) + " M", s: "presupuesto " + f.M(c.estimado.ppto.EBIT) + " M", d: "cumplimiento de venta " + f.P(c.estimado.cumplimiento), dc: cls(c.estimado.er.EBIT - c.estimado.ppto.EBIT) }] : [])]));
      // cascada del EBIT presupuestado al real por causas
      const mg = c.margen, es_ = c.estructura;
      const vol = suma(mg.map(x => x.efecto_volumen)), mez = suma(mg.map(x => x.efecto_mezcla)), mar = suma(mg.map(x => x.efecto_margen));
      const sue = suma(es_.map(x => x.efecto_sueldos)), fij = suma(es_.map(x => x.efecto_gasto_fijo)), vv = suma(es_.map(x => x.efecto_volumen_variable)), vg = suma(es_.map(x => x.efecto_gasto_variable));
      const otros = (eR - eP) - (vol + mez + mar + sue + fij + vv + vg);
      const top = (arr, k) => arr.map(x => ({ n: x.entidad, v: x[k] })).filter(x => Math.abs(x.v) > 1000);
      const fila = el('<div class="fila f2"></div>'), g1 = grafDiv("alto"), g2 = grafDiv("alto");
      fila.append(card("Del EBIT presupuestado al real", "Pasá el mouse: cada escalón muestra qué entidades lo explican", g1), card("Puente de caja", "De la caja presupuestada a la real al último mes cerrado", g2)); root.append(fila);
      G.cascada(g1, [{ n: "EBIT presupuestado", v: eP, total: true }, { n: "Volumen", v: vol, partes: top(mg, "efecto_volumen") }, { n: "Mezcla de rubros", v: mez, partes: top(mg, "efecto_mezcla") }, { n: "Margen (precio y costo)", v: mar, partes: top(mg, "efecto_margen") },
        { n: "Sueldos", v: sue, partes: top(es_, "efecto_sueldos") }, { n: "Gasto fijo", v: fij, partes: top(es_, "efecto_gasto_fijo") }, { n: "Variable por volumen", v: vv, partes: top(es_, "efecto_volumen_variable") }, { n: "Variable por gasto", v: vg, partes: top(es_, "efecto_gasto_variable") },
        { n: "Bonificaciones, ajuste contable y otros", v: otros, nota: "Bonificaciones y recuperos, otros ingresos, amortizaciones y la diferencia entre contabilidad y facturas" }, { n: "EBIT real", v: eR, total: true }], { alClic: (i, p) => !p.total && UI.drill.escalon(p.n, { fuente: "var" }) });
      const cj = c.caja; if (cj.length) G.cascada(g2, cj.map((x, i) => ({ n: x.paso, v: x.usd, total: i === 0 || i === cj.length - 1 })));
      root.append(card("Qué pasó y por qué", "Variaciones explicadas de los meses cerrados (+ es mejor que el presupuesto)", `<ul class="lista">${c.explicacion.map(x => `<li>${esc(x.texto)}</li>`).join("")}</ul>`));
      const f3 = el('<div class="fila f2"></div>');
      f3.append(card("Margen bruto: volumen, mezcla y margen", "Miles de USD", tabla([{ t: "Negocio", k: "entidad" }, { t: "Venta ppto", k: "ventas_ppto", fmt: f.K }, { t: "Venta real", k: "ventas_real", fmt: f.K }, { t: "Volumen", k: "efecto_volumen", fmt: f.K, signo: 1 }, { t: "Mezcla", k: "efecto_mezcla", fmt: f.K, signo: 1 }, { t: "Margen", k: "efecto_margen", fmt: f.K, signo: 1 }, { t: "Margen % ppto", k: "margen_pct_ppto", fmt: f.P }, { t: "Margen % real", k: "margen_pct_real", fmt: f.P }], mg)));
      f3.append(card("Estructura contra el presupuesto flexible", "Miles de USD; + es menos gasto", tabla([{ t: "Entidad", k: "entidad" }, { t: "Sueldos", k: "efecto_sueldos", fmt: f.K, signo: 1 }, { t: "Fijo", k: "efecto_gasto_fijo", fmt: f.K, signo: 1 }, { t: "Variable: volumen", k: "efecto_volumen_variable", fmt: f.K, signo: 1 }, { t: "Variable: gasto", k: "efecto_gasto_variable", fmt: f.K, signo: 1 }, { t: "Dotación ppto", k: "dotacion_ppto" }, { t: "Dotación real", k: "dotacion_real", fmt: v => v == null ? "–" : f.N(v) }], es_.filter(x => Math.abs(x.efecto_sueldos) + Math.abs(x.efecto_gasto_fijo) + Math.abs(x.efecto_gasto_variable) > 1000))));
      root.append(f3);
      if (c.capital.length) root.append(card("Capital de trabajo", "Efecto de los días y del volumen sobre la caja (millones de USD)", tabla([{ t: "Rubro", k: "rubro" }, { t: "Presupuesto", k: "ppto", fmt: f.M }, { t: "Real", k: "real", fmt: f.M }, { t: "Días ppto", k: "dias_ppto", fmt: f.N }, { t: "Días real", k: "dias_real", fmt: f.N }, { t: "Efecto días", k: "efecto_dias", fmt: f.M }, { t: "Efecto volumen", k: "efecto_volumen", fmt: f.M }, { t: "Efecto en caja", k: "efecto_caja", fmt: f.M, signo: 1 }], c.capital)));
      // por entidad × grupo con apertura de cuentas
      const eg = {}; c.entidad_grupo.forEach(x => (eg[x.entidad] = eg[x.entidad] || []).push(x));
      const filas = []; Object.entries(eg).sort((a, b) => Math.abs(suma(b[1].map(x => x.var))) - Math.abs(suma(a[1].map(x => x.var)))).forEach(([e, xs]) => { filas.push({ l: e, ppto: suma(xs.map(x => x.ppto)), real: suma(xs.map(x => x.real)), var: suma(xs.map(x => x.var)), sec: 1 }); xs.forEach(x => { filas.push({ l: "   " + x.grupo, ppto: x.ppto, real: x.real, var: x.var, pct: x.var_pct }); c.cuentas.filter(q => q.entidad === e && q.grupo === x.grupo).sort((a, b) => Math.abs(b.var) - Math.abs(a.var)).slice(0, 5).forEach(q => filas.push({ l: "      " + q.sub + (q.cuenta ? " · " + q.cuenta : ""), ppto: q.ppto, real: q.real, var: q.var, mut: 1 })); }); });
      root.append(card("Por entidad, rubro de control y cuenta", "Acumulado de los meses cerrados, miles de USD (signo de resultado)", tabla([{ t: "Entidad · rubro · cuenta", k: "l" }, { t: "Presupuesto", k: "ppto", fmt: f.K }, { t: "Real", k: "real", fmt: f.K }, { t: "Variación", k: "var", fmt: f.K, signo: 1 }, { t: "%", k: "pct", fmt: v => v == null ? "" : f.P(v) }], filas, { tot: x => x.sec, alto: 560 })));
      // dotación real
      const dr = (await api("/api/dotacion")).dotacion, calc0 = await calc(), ents = calc0.entidades.filter(x => x.dotacion > 0).map(x => x.entidad);
      const dbox = el(`<div><div class="tw"><table class="t"><thead><tr><th>Entidad</th><th>Presupuesto</th>${cer.map(m => `<th>${f.mes(m)}</th>`).join("")}</tr></thead><tbody>${ents.map(e => `<tr><td>${esc(e)}</td><td>${calc0.entidades.find(x => x.entidad === e).dotacion}</td>${cer.map(m => `<td><input class="s" data-e="${esc(e)}" data-m="${m}" value="${(dr[m] || {})[e] ?? ""}"></td>`).join("")}</tr>`).join("")}</tbody></table></div><button class="btn" style="margin-top:10px">Guardar dotación real</button></div>`);
      $("button", dbox).onclick = async () => { const filas2 = $$("input", dbox).filter(i => i.value !== "").map(i => ({ entidad: i.dataset.e, ym: i.dataset.m, personas: parseFloat(i.value.replace(",", ".")) })); await api("/api/dotacion", { method: "POST", body: { filas: filas2 } }); delete cache["ctrl" + C.version]; toast("Dotación guardada."); UI.rutear(); };
      root.append(card("Dotación real", "La base no tiene legajos: RR.HH. carga las personas por entidad al cierre del mes y el control separa dotación y costo por persona", dbox));
    } });
})();
