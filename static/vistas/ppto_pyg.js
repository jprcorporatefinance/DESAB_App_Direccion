/* Presupuesto › Estado de resultados por partida: de la venta al EBIT, del bloque a la partida, por mes o por año.
   Presupuesto, real y presupuesto contra real en cada renglón, siempre con su % de la venta; cascada, flujo de cada dólar
   y margen necesario; objetivos y topes con lo que se incumple y qué hacer; partidas editables mes a mes para armar
   presupuestos nuevos (borrador → vista previa → guardar en la versión o como versión nueva). Sólo se aprueba lo que cumple. */
"use strict";
(function () {
  const { $, $$, api, toast, el, card, grafDiv, kpis, seg, f, cls, esc, col } = UI;
  const C = UI.ctx;
  const st = { per: "anio", mes: null, vista: "ppto", abiertos: new Set(["Estructura"]), borrador: null, base: null, cambios: [], filtro: "" };
  const MESES_L = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  const mesL = ym => `${MESES_L[+ym.slice(5, 7) - 1]} ${ym.slice(0, 4)}`;
  const css = `
  .pg-barra{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;margin-bottom:12px}
  .pg-per{font-size:13px;color:var(--text-2);padding:7px 12px;border:1px solid var(--line);border-radius:10px;background:var(--surface)}
  .pg-per b{color:var(--text)}
  .pg-bor{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 14px;border-radius:12px;background:var(--surface-2);border:1px dashed var(--accent);margin-bottom:14px;font-size:13px}
  .pg-obj{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
  .pg-obj h4{margin:0 0 6px;font-size:13.5px;display:flex;justify-content:space-between;align-items:center}
  .pg-ck{display:grid;grid-template-columns:20px 1fr auto;gap:2px 8px;padding:6px 0;border-top:1px solid var(--line);font-size:12.5px}
  .pg-ck .i{font-weight:700}.pg-ck.ok .i{color:var(--pos)}.pg-ck.no .i{color:var(--neg)}
  .pg-ck .v{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
  .pg-ck .h{grid-column:2/4;color:var(--neg);background:var(--neg-bg);border-radius:8px;padding:6px 8px;margin-top:3px}
  .pg-ley{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:12px;color:var(--text-2);margin-top:6px}
  .pg-ley i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;vertical-align:-1px}
  .pg-t{width:100%;border-collapse:collapse;font-size:12.8px}
  .pg-t th{position:sticky;top:0;background:var(--surface);z-index:1;text-align:right;font-weight:600;color:var(--text-2);padding:7px 8px;border-bottom:1px solid var(--line-2);white-space:nowrap}
  .pg-t th:first-child{text-align:left}
  .pg-t td{padding:5px 8px;border-bottom:1px solid var(--line);text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
  .pg-t td:first-child{text-align:left;white-space:normal;max-width:480px}
  .pg-t tr.n0 td{font-weight:650;background:var(--surface-2)} .pg-t tr.sub td{font-weight:720;background:var(--surface-3);border-top:2px solid var(--line-2)}
  .pg-t tr.n1 td:first-child{padding-left:26px}.pg-t tr.n2 td:first-child{padding-left:46px}.pg-t tr.n3 td:first-child{padding-left:66px;color:var(--text-2)}
  .pg-t tr.abre{cursor:pointer}.pg-t tr.abre:hover td{background:var(--surface-3)}
  .pg-t .fl{display:inline-block;width:14px;color:var(--muted)}
  .pg-t .mut{color:var(--muted);font-size:11.5px}
  .pg-t .ed{border:1px solid var(--line-2);background:var(--surface);border-radius:6px;padding:1px 7px;cursor:pointer;color:var(--accent-2)}
  .pg-t tr.cambio td:first-child::after{content:" ● editada";color:var(--accent);font-size:11px}
  .pg-sem{display:inline-block;width:8px;height:8px;border-radius:50%;margin-left:6px}
  .pg-ed table{border-collapse:collapse;font-size:12.5px;width:100%}
  .pg-ed th,.pg-ed td{padding:4px 5px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
  .pg-ed th:first-child,.pg-ed td:first-child{text-align:left}
  .pg-ed input{width:78px;text-align:right;padding:3px 5px;border:1px solid var(--line-2);border-radius:6px;background:var(--surface);color:var(--text);font:inherit}
  .pg-ed input:disabled{background:var(--surface-3);color:var(--muted)}
  .pg-ed .herr{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:10px 0}
  .pg-ed .como{font-size:12.5px;color:var(--text-2);background:var(--surface-2);border-radius:10px;padding:8px 12px;margin:6px 0 10px}`;
  document.head.append(el(`<style>${css}</style>`));

  const n2 = s => { const x = parseFloat(String(s).replace(/\./g, "").replace(",", ".")); return isNaN(x) ? null : x; };
  const fU = (v, u) => v == null ? "–" : u === "pct" ? f.P(v) : u === "x" ? f.N(v, 2) : u === "n" ? f.N(v) : f.M(v) + " M";

  // ---------------------------------------------------------------- período
  async function periodo() {
    const s = await UI.ppto.estado(), c = await UI.ppto.calc(), M = c.meses, cer = (s.foto || {}).cerrado;
    const ult = M.filter(m => m <= cer).slice(-1)[0];
    if (!st.mes || !M.includes(st.mes)) st.mes = ult || M[0];
    if (st.per === "mes") return { desde: st.mes, hasta: st.mes, M, cer, txt: `<b>${mesL(st.mes)}</b> · un mes${st.mes <= cer ? " (cerrado)" : " (por venir)"}` };
    if (st.per === "acum" && ult) return { desde: M[0], hasta: ult, M, cer, txt: `<b>Acumulado ${f.mes(M[0])} a ${f.mes(ult)}</b> · ${M.indexOf(ult) + 1} meses cerrados del EJ${String(c.meta.ej).slice(2)}` };
    return { desde: M[0], hasta: M.at(-1), M, cer, txt: `<b>Año EJ${String(c.meta.ej).slice(2)} completo</b> · ${f.mes(M[0])} a ${f.mes(M.at(-1))} (12 meses)` };
  }
  const qs = p => `?desde=${p.desde}&hasta=${p.hasta}`;
  const traer = (ruta, p, extra = "") => st.borrador ? api(`/api/pyg/${ruta}/${C.version}${p ? qs(p) : "?"}${extra}`, { method: "POST", body: { supuestos: st.borrador } }) : api(`/api/pyg/${ruta}/${C.version}${p ? qs(p) : "?"}${extra}`);

  // ---------------------------------------------------------------- vista
  UI.vista({ id: "presupuesto/pyg", despues: "presupuesto", grupo: "Presupuesto", titulo: "Estado de resultados por partida", sub: "De la venta al EBIT, partida por partida: presupuesto, real, objetivos y edición por mes o año", icono: "tabla", filtros: ["version", "actualizar"],
    render: async root => {
      const p = await periodo(), ver = (await UI.ppto.estado()).versiones.find(v => v.id == C.version) || {};
      if (st.baseV !== C.version) { st.borrador = null; st.cambios = []; st.baseV = C.version; }
      const puedeEditar = UI.puede("presupuesto", "C");
      // barra de período y vista
      const barra = el(`<div class="pg-barra"></div>`);
      barra.append(seg([["anio", "Año"], ["acum", "Acumulado cerrado"], ["mes", "Un mes"]], st.per, v => { st.per = v; UI.rutear(); }));
      if (st.per === "mes") { const sel = el(`<select class="c">${p.M.map(m => `<option value="${m}" ${m === st.mes ? "selected" : ""}>${mesL(m)}${m <= p.cer ? " · cerrado" : ""}</option>`).join("")}</select>`); sel.onchange = () => { st.mes = sel.value; UI.rutear(); }; barra.append(sel); }
      barra.append(seg([["ppto", "Presupuesto"], ["real", "Real"], ["vs", "Presupuesto vs real"]], st.vista, v => { st.vista = v; UI.rutear(); }));
      barra.append(el(`<div class="pg-per">Período: ${p.txt}</div>`));
      root.append(barra);
      if (st.borrador) root.append(barraBorrador(ver));
      const espera = el('<div class="cargando">Calculando el estado de resultados…</div>'); root.append(espera);
      const [A, O] = await Promise.all([traer("arbol", p), traer("objetivos", null)]);
      espera.remove();
      const cmp = A.comparables, sinReal = !cmp.length;
      const k = st.vista === "real" ? "real" : "ppto";
      if (st.vista !== "ppto" && sinReal) root.append(el(`<div class="aviso info">El período elegido no tiene meses cerrados todavía: se muestra sólo el presupuesto. El último mes cerrado es ${mesL(A.cerrado)}.</div>`));
      if (st.vista === "vs" && !sinReal) root.append(el(`<div class="aviso info">Presupuesto contra real de <b>${cmp.length === 1 ? mesL(cmp[0]) : f.mes(cmp[0]) + " a " + f.mes(cmp.at(-1))}</b> (los meses cerrados del período): el presupuesto se toma de esos mismos meses.</div>`));
      const N = {}; A.nodos.forEach(n => N[n.id] = n);
      const vs = st.vista === "vs" && !sinReal, kp = vs ? "ppto_cmp" : (sinReal ? "ppto" : k), vt = A.venta[kp] || 1, vr = A.venta.real || 1;
      // KPIs
      const g = id => N[id] || { ppto: 0, ppto_cmp: 0, real: 0 };
      const kpi = (l, id, nota) => { const x = g(id), v = x[kp], r = x.real; return { l, v: f.M(vs ? r : v) + " M", s: vs ? `ppto ${f.M(v)} M · ${f.P(Math.abs(r / vr))} de la venta` : `${f.P(Math.abs(v / vt))} de la venta${nota ? " · " + nota : ""}`, vc: id === "EBIT" ? cls(vs ? r : v) : "", d: vs ? `${f.S(r - v)} M contra el presupuesto` : "", dc: vs ? cls(id === "Venta" || id === "Margen bruto" || id === "EBIT" ? r - v : r - v) : "" }; };
      root.insertAdjacentHTML("beforeend", kpis([kpi("Venta", "Venta"), kpi("Margen bruto", "Margen bruto", `necesario ${f.P(A.margen.anual.eva0, 1)} para EVA = 0`), kpi("Bonificaciones y recuperos", "Bonificaciones y recuperos"), kpi("Estructura", "Estructura", "tope 11 %"), kpi("EBIT", "EBIT"),
        { l: "Objetivos", v: O.cumple ? "Cumple" : `${O.fuera} de ${O.total} fuera`, s: O.cumple ? "se puede aprobar" : "no se puede aprobar todavía", tono: O.cumple ? "pos" : "neg" }]));
      // objetivos y margen necesario
      root.append(cardObjetivos(O, ver, puedeEditar));
      // cascada y flujo
      const f1 = el('<div class="fila f2"></div>'), gc = grafDiv("alto"), gf = grafDiv("alto");
      gf.style.height = "600px"; gc.style.height = "600px";
      const perTxt = p.txt.replace(/<[^>]+>/g, "");
      f1.append(card(vs ? "Del EBIT presupuestado al real" : "De la venta al EBIT", `${perTxt}. ${vs ? "Cada escalón es la diferencia real − presupuesto de un bloque (+ es mejor)." : "Cada escalón con su % de la venta; la venta y el costo van con el eje cortado (≈). Tocá un escalón para abrirlo hasta la operación."}`, gc));
      const cf = card("Adónde va cada dólar de venta", `${perTxt} · ${vs || k === "real" ? "real" : "presupuesto"}. Pasá el mouse por un bloque o una cinta: se ve qué entra, qué sale y cuánto es de la venta.`, gf);
      cf.querySelector(".cuerpo").append(el(`<div class="pg-ley"><span><i style="background:${col("--s1")}"></i>Venta por negocio</span><span><i style="background:${col("--muted")}"></i>Costo de la mercadería</span><span><i style="background:${col("--s3")}"></i>Margen</span><span><i style="background:${col("--s5")}"></i>Bonificaciones y recuperos</span><span><i style="background:${col("--s2")}"></i>Estructura (cada rubro)</span><span><i style="background:${col("--pos")}"></i>EBIT ganancia</span><span><i style="background:${col("--neg")}"></i>Pérdida o reversión</span></div>`));
      f1.append(cf); root.append(f1);
      cascada(gc, N, kp, vs, p);
      flujo(gf, A, N, vs ? "real" : kp);
      // margen necesario y mes a mes
      const f2 = el('<div class="fila f2"></div>'), gm = grafDiv(), ge = grafDiv();
      const ma = A.margen.anual;
      f2.append(card("Margen necesario para pagar la estructura", `Año: margen bruto ${f.P(ma.margen)} · para no perder (EBIT = 0) ${f.P(ma.ebit0)} · para crear valor (EVA = 0) ${f.P(ma.eva0)}. Con la estructura en su tope de 11 %: ${f.P(ma.ebit0_tope)} y ${f.P(ma.eva0_tope)}. El fijo no baja en los meses flojos: ahí el margen necesario sube.`, gm));
      f2.append(card("Mes a mes", "EBIT presupuestado (barras) y real (línea) en millones de USD. Tocá un mes para ver sólo ese mes.", ge)); root.append(f2);
      const MA = A.meses_ej, msA = MA.map(f.mes);
      G.lineas(gm, { x: msA, unidad: "%", series: [{ n: "Margen bruto presupuestado", d: A.margen.margen, slot: 2 }, { n: "Necesario para EBIT = 0", d: A.margen.ebit0, slot: 1, punteada: true }, { n: "Necesario para EVA = 0", d: A.margen.eva0, slot: 7, punteada: true }],
        nota: "Donde la línea verde queda por debajo de las punteadas, ese mes no paga la estructura (o el capital)." });
      const eP = MA.map((_, j) => Object.values(A.serie).reduce((s, x) => s + (x.ppto[j] || 0), 0)), eR = MA.map((m, j) => m <= A.cerrado ? Object.values(A.serie).reduce((s, x) => s + (x.real[j] || 0), 0) : null);
      G.barras(ge, { cats: msA, series: [{ n: "EBIT presupuestado", d: eP, colores: eP.map(v => v >= 0 ? col("--s3") : col("--s8")) }], ref: { n: "EBIT real", d: eR, color: col("--s1") }, alClic: j => { st.per = "mes"; st.mes = MA[j]; UI.rutear(); },
        nota: j => `Venta ${f.M(A.serie.Venta.ppto[j])} M · margen ${f.M(A.serie.Venta.ppto[j] + A.serie["Costo de ventas"].ppto[j])} M · bonificaciones ${f.M(A.serie["Bonificaciones y recuperos"].ppto[j])} M · estructura ${f.M(A.serie.Estructura.ppto[j])} M${A.serie["Bonificaciones y recuperos"].ppto[j] < -500000 ? ". Este mes los proveedores revierten bonificaciones (calendario real): no es gasto." : ""}` });
      // árbol de partidas
      root.append(cardArbol(A, N, kp, vs, perTxt, puedeEditar, ver, O));
    } });

  // ---------------------------------------------------------------- objetivos
  function cardObjetivos(O, ver, puedeEditar) {
    const grupos = ["Rentable", "Líquido", "Solvente", "Riesgo y gobierno"];
    const cuerpo = el(`<div class="pg-obj">${grupos.map(gr => { const cs = O.checks.filter(c => c.objetivo === gr), fu = cs.filter(c => !c.ok).length;
      return `<div><h4>${gr}<span class="chip ${fu ? "no" : "ok"}">${fu ? `✕ ${fu} fuera` : "✓ cumple"}</span></h4>${cs.map(c => `<div class="pg-ck ${c.ok ? "ok" : "no"}"><span class="i">${c.ok ? "✓" : "✕"}</span><span>${esc(c.txt)}${c.meses_fuera.length ? ` <span class="mut">(${c.meses_fuera.length} ${c.meses_fuera.length === 1 ? "mes" : "meses"} fuera)</span>` : ""}</span><span class="v">${fU(c.valor, c.unidad)} <span class="mut">${c.sentido} ${fU(c.tope, c.unidad)}</span></span>${c.ok ? "" : `<div class="h"><b>Qué hacer:</b> ${esc(c.cambio)}</div>`}</div>`).join("")}</div>`; }).join("")}</div>`);
    const acc = el(`<div style="display:flex;gap:10px;align-items:center;margin-top:12px;flex-wrap:wrap"></div>`);
    if (ver.estado === "aprobado") acc.append(el('<span class="chip ok">Versión aprobada</span>'));
    else if (puedeEditar && !st.borrador) { const b = el(`<button class="btn ${O.cumple ? "pri" : ""}" ${O.cumple ? "" : "disabled"}>Aprobar este presupuesto</button>`);
      b.onclick = async () => { if (!confirm("Aprobar fija la versión: después sólo se puede duplicar. ¿Seguir?")) return; try { await api(`/api/version/${C.version}/aprobar`, { method: "POST" }); UI.ppto.limpiar(); toast("Presupuesto aprobado."); UI.rutear(); } catch (e) { toast(e.message, 8000); } };
      acc.append(b, el(`<span class="t2" style="font-size:12.5px">${O.cumple ? "Cumple todos los objetivos y topes." : "Sólo se aprueba un presupuesto que cumple todos los objetivos y topes: corregí las partidas marcadas abajo y volvé a medir."}</span>`)); }
    cuerpo.append(acc);
    return card(O.cumple ? "Objetivos y topes: el presupuesto cumple" : `Objetivos y topes: incumple ${O.fuera} de ${O.total}`, `Los cuatro objetivos del plan con los topes firmados (estructura ≤ 11 %, caja mínima, liquidez, proveedores, línea y apetito de riesgo con Monte Carlo). Año completo de la versión${st.borrador ? " con los cambios del borrador" : ""}.`, cuerpo);
  }

  // ---------------------------------------------------------------- cascada
  function cascada(div, N, kp, vs, p) {
    const B = ["Venta", "Costo de ventas", "Margen bruto", "Bonificaciones y recuperos", "Estructura", "Amortizaciones", "EBIT"];
    const hijos = id => Object.values(N).filter(n => n.padre === id);
    if (vs) {
      const pasos = [{ n: "EBIT presupuestado", v: N.EBIT.ppto_cmp, total: true }].concat(B.filter(b => !["Margen bruto", "EBIT"].includes(b)).map(b => ({ n: b, v: N[b].real - N[b].ppto_cmp, nota: `Real ${f.M(N[b].real)} M contra presupuesto ${f.M(N[b].ppto_cmp)} M`, partes: hijos(b).map(h => ({ n: h.n, v: h.real - h.ppto_cmp })).filter(x => Math.abs(x.v) >= 1000) })), [{ n: "EBIT real", v: N.EBIT.real, total: true }]);
      return G.cascada(div, pasos, { extra: { xAxis: { axisLabel: { rotate: 0, interval: 0, width: 82, overflow: "break", fontSize: 11, lineHeight: 13 } } }, alClic: (i, x) => !x.total && UI.drill.abrir(spec(x.n, "var", p)) });
    }
    const V = N.Venta[kp] || 1;
    const pasos = B.map(b => ({ n: b, v: N[b][kp], total: ["Venta", "Margen bruto", "EBIT"].includes(b), pct: N[b][kp] / V, nota: N[b].explica || "", partes: hijos(b).map(h => ({ n: h.n, v: h[kp] })) }));
    // la venta y el costo son diez veces el resto: el eje se corta para que se lean el margen, la estructura y el EBIT
    const mx = Math.max(...["Margen bruto", "Estructura", "EBIT"].map(b => Math.abs(N[b][kp]))) + Math.abs(N["Bonificaciones y recuperos"][kp]);
    const corte = Math.abs(N.Venta[kp]) > 3 * mx ? mx * 1.6 : null;
    G.cascada(div, pasos, { corte, extra: { xAxis: { axisLabel: { rotate: 0, interval: 0, width: 82, overflow: "break", fontSize: 11, lineHeight: 13 } } }, etiqueta: x => `${f.M(x.v, 1)} · ${f.P(Math.abs(x.pct), 1)}`, alClic: (i, x) => x.n !== "Margen bruto" && UI.drill.abrir(spec(x.n, kp === "real" ? "real" : "ppto", p)) });
  }
  const GR = { "Venta": ["Ventas"], "Costo de ventas": ["Costo de ventas"], "Bonificaciones y recuperos": ["Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos"], "Estructura": ["Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables"], "Amortizaciones": ["Amortizaciones"] };
  const TODOS = Object.values(GR).flat();
  const spec = (b, fuente, p) => b === "EBIT" || b.startsWith("EBIT") ? { grupos: TODOS, por: "grupo", fuente, desde: p.desde, hasta: p.hasta, titulo: "EBIT: de la venta al resultado" } : { grupos: GR[b] || [b], fuente, desde: p.desde, hasta: p.hasta, titulo: b };

  // ---------------------------------------------------------------- flujo de cada dólar
  function flujo(div, A, N, k) {
    const v = id => (N[id] || {})[k] || 0, V = v("Venta");
    if (V <= 0) { div.innerHTML = '<div class="vacio">Sin venta en el período.</div>'; return; }
    const nod = [], enl = [], add = (n, color, txt, lado) => nod.push({ n, color, txt, lado });
    const ents = Object.values(N).filter(n => n.padre === "Venta").map(n => ({ n: n.n, v: n[k] })).filter(x => x.v > 0).sort((a, b) => b.v - a.v);
    const top = ents.slice(0, 8), resto = ents.slice(8).reduce((s, x) => s + x.v, 0);
    top.forEach(x => { add(x.n, col("--s1"), "Venta de " + x.n, "izq"); enl.push({ de: x.n, a: "Venta", v: x.v, txt: `${x.n} aporta ${f.P(x.v / V, 1)} de la venta` }); });
    if (resto > 0) { add("Otros negocios", col("--s1"), `${ents.length - 8} negocios más chicos`, "izq"); enl.push({ de: "Otros negocios", a: "Venta", v: resto }); }
    const CO = -v("Costo de ventas"), MB = V - CO, b = v("Bonificaciones y recuperos"), AM = -v("Amortizaciones"), EB = v("EBIT");
    add("Venta", col("--s1"), "Toda la venta del período"); add("Costo de ventas", col("--muted"), "Lo que costó la mercadería vendida");
    enl.push({ de: "Venta", a: "Costo de ventas", v: Math.min(V, CO), txt: `De cada 100 de venta, ${f.N(Math.min(V, CO) / V * 100, 1)} se van en el costo de la mercadería` });
    const MC = "Margen para la estructura";
    if (MB > 0) { add("Margen bruto", col("--s3"), "Venta − costo"); enl.push({ de: "Venta", a: "Margen bruto", v: MB, txt: `Quedan ${f.N(MB / V * 100, 1)} de cada 100 de venta` }); enl.push({ de: "Margen bruto", a: MC, v: MB }); }
    if (b > 0) { add("Bonificaciones y recuperos", col("--s5"), "Lo que pagan los proveedores y los recuperos cobrados", "izq"); enl.push({ de: "Bonificaciones y recuperos", a: MC, v: b, txt: "Se suman al margen para pagar la estructura" }); }
    add(MC, col("--s3"), "Margen bruto + bonificaciones y recuperos: lo que hay para pagar la estructura");
    const sal = [];
    if (b < 0) { add("Reversión de bonificaciones", col("--neg"), "Bonificaciones que el proveedor revierte en el período (calendario real de liquidación)"); sal.push({ a: "Reversión de bonificaciones", v: -b }); }
    Object.values(N).filter(n => n.padre === "Estructura").forEach((h, i) => { const x = -h[k]; if (x > 0) { add(h.n, col(["--s2", "--s4", "--s6", "--s7"][i % 4]), `${h.n}: ${f.P(x / V, 1)} de la venta`); sal.push({ a: h.n, v: x }); } });
    if (AM > 0) { add("Amortizaciones", col("--s8"), "Desgaste de los bienes de uso"); sal.push({ a: "Amortizaciones", v: AM }); }
    if (EB > 0) { add("EBIT (ganancia)", col("--pos"), "Lo que queda después de pagar toda la estructura"); sal.push({ a: "EBIT (ganancia)", v: EB }); }
    const entra = Math.max(MB, 0) + Math.max(b, 0), sale = sal.reduce((s, x) => s + x.v, 0), falta = Math.max(0, sale - entra);
    const perd = falta + Math.max(0, -MB);
    if (perd > 0) { add("Pérdida del período", col("--neg"), `El margen no alcanza: faltan ${f.M(perd)} M para pagar todo (EBIT ${f.M(EB)} M)`, "izq"); if (falta > 0) enl.push({ de: "Pérdida del período", a: MC, v: falta, txt: "Lo que la venta no cubre: se financia con pérdida" }); if (MB < 0) enl.push({ de: "Pérdida del período", a: "Costo de ventas", v: -MB, txt: "El costo supera la venta" }); }
    sal.forEach(s => enl.push({ de: MC, a: s.a, v: s.v, txt: `De cada 100 de venta, ${f.N(s.v / V * 100, 1)} van a ${s.a}` }));
    G.flujo(div, { nodos: nod, enlaces: enl, base: V, unidad: "M", izq: 175, der: 260, gap: 16, unaLinea: true });
  }

  // ---------------------------------------------------------------- árbol de partidas
  function cardArbol(A, N, kp, vs, perTxt, puedeEditar, ver, O) {
    const cont = el("<div></div>");
    const busq = el(`<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:8px"><input class="c" placeholder="Buscar partida, cuenta o entidad…" style="min-width:280px" value="${esc(st.filtro)}"><button class="btn chico" data-a="ab">Abrir hasta entidad</button><button class="btn chico" data-a="ce">Cerrar todo</button><button class="btn chico" data-a="csv">Descargar CSV</button><span class="t2" style="font-size:12px">Tocá un renglón para abrirlo. ${puedeEditar ? "✎ edita la partida mes a mes." : ""}</span></div>`);
    const tw = el('<div class="tw" style="max-height:640px"></div>'); cont.append(busq, tw);
    const sobreTope = new Set(((O.checks.find(c => c.id === "topes") || {}).detalle || []).map(d => d.entidad));
    const editadas = new Set(st.cambios.map(c => c.clave));
    const hijos = {}; A.nodos.forEach(n => (hijos[n.padre] = hijos[n.padre] || []).push(n));
    const vr = A.venta.real || 1, vp = A.venta[kp] || 1;
    const pinta = () => {
      const q = st.filtro.trim().toLowerCase(), vis = new Set();
      if (q) A.nodos.forEach(n => { if ((n.n + " " + (n.cuenta || "") + " " + (n.entidad || "")).toLowerCase().includes(q)) { let x = n; while (x) { vis.add(x.id); x = N[x.padre]; } } });
      const cab = vs ? `<th>Concepto</th><th>Presupuesto</th><th>% venta</th><th>Real</th><th>% venta</th><th>Diferencia</th><th>Dif. %</th>` : `<th>Concepto</th><th>${kp === "real" ? "Real" : "Presupuesto"}</th><th>% de la venta</th><th>Tope</th>${puedeEditar ? "<th></th>" : ""}`;
      let h = `<table class="pg-t"><thead><tr>${cab}</tr></thead><tbody>`;
      const fila = n => {
        if (q && !vis.has(n.id)) return;
        const hs = hijos[n.id] || [], ab = q ? true : st.abiertos.has(n.id), tipo = n.tipo === "subtotal" ? "sub" : "n" + n.nivel;
        const flecha = hs.length ? `<span class="fl">${ab ? "▾" : "▸"}</span>` : `<span class="fl"></span>`;
        const nom = `${flecha}${esc(n.n)}${n.cuenta ? ` <span class="mut">${esc(n.cuenta)}</span>` : ""}${sobreTope.has(n.entidad) && n.tipo === "entidad" && ["Sueldos y cargas", "Gastos fijos"].includes(n.grupo) ? ' <span class="chip no">sobre su tope de fijo</span>' : ""}`;
        let cel;
        if (vs) { const pp = n.ppto_cmp, r = n.real, d = r - pp, dp = Math.abs(pp) > 1 ? d / Math.abs(pp) : null, sem = Math.abs(dp || 0) < .05 ? "--muted" : d >= 0 ? "--pos" : "--neg";
          cel = `<td>${f.K(pp)}</td><td class="mut">${f.P(pp / vp)}</td><td>${f.K(r)}</td><td class="mut">${f.P(r / vr)}</td><td class="${cls(d)}">${f.K(d)}</td><td class="${cls(d)}">${dp == null ? "–" : f.P(dp, 0)}<span class="pg-sem" style="background:${col(sem)}"></span></td>`; }
        else { const v = n[kp], tope = n.id === "Estructura" ? `≤ ${f.P(0.11, 0)} <span class="mut">(con amortiz.)</span>` : "";
          const ed = puedeEditar && n.edit && n.edit.tipo !== "calculado" ? `<button class="ed" data-e="${esc(n.id)}" title="Editar la partida mes a mes">✎</button>` : n.edit && n.edit.tipo === "calculado" ? `<span class="mut" title="${esc(n.edit.nota)}">calc.</span>` : "";
          cel = `<td>${f.K(v)}</td><td class="mut">${f.P(v / vp, 2)}</td><td class="mut">${tope}</td>${puedeEditar ? `<td>${ed}</td>` : ""}`; }
        h += `<tr class="${tipo} ${hs.length ? "abre" : ""} ${editadas.has(n.id) ? "cambio" : ""}" data-id="${esc(n.id)}"><td>${nom}</td>${cel}</tr>`;
        if (ab) hs.forEach(fila);
      };
      (hijos[null] || hijos["null"] || A.nodos.filter(n => n.padre == null)).forEach(fila);
      tw.innerHTML = h + "</tbody></table>";
      $$("tr.abre", tw).forEach(tr => tr.onclick = ev => { if (ev.target.closest("button")) return; const id = tr.dataset.id; st.abiertos.has(id) ? st.abiertos.delete(id) : st.abiertos.add(id); pinta(); });
      $$("button.ed", tw).forEach(b => b.onclick = () => editor(N[b.dataset.e], ver));
    };
    busq.querySelector("input").oninput = ev => { st.filtro = ev.target.value; pinta(); };
    busq.querySelector('[data-a="ab"]').onclick = () => { A.nodos.filter(n => n.tipo === "bloque" || n.tipo === "rubro").forEach(n => st.abiertos.add(n.id)); pinta(); };
    busq.querySelector('[data-a="ce"]').onclick = () => { st.abiertos.clear(); pinta(); };
    busq.querySelector('[data-a="csv"]').onclick = () => { const camino = n => { const c = []; let x = n; while (x) { c.unshift(x.n); x = N[x.padre]; } return c; };
      const csv = ["Bloque;Rubro o entidad;Entidad;Partida;Cuenta;Presupuesto período;Presupuesto meses cerrados;Real meses cerrados;% venta ppto"].concat(A.nodos.filter(n => n.hoja).map(n => { const c = camino(n); return [c[0], c[1] || "", n.entidad || "", n.tipo === "partida" ? n.n : "", n.cuenta || "", Math.round(n.ppto), Math.round(n.ppto_cmp), Math.round(n.real), (n.ppto / (A.venta.ppto || 1) * 100).toFixed(3).replace(".", ",")].map(x => String(x).replace(/;/g, ",")).join(";"); })).join("\n");
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv" })); a.download = `estado_resultados_${A.desde}_${A.hasta}.csv`; a.click(); };
    pinta();
    return card("Del bloque a la partida", `${perTxt} · miles de USD en signo de resultado (los gastos restan) · % de la venta del mismo período${vs ? " · diferencia = real − presupuesto: + es mejor" : ""}.`, cont);
  }

  // ---------------------------------------------------------------- borrador
  function barraBorrador(ver) {
    const b = el(`<div class="pg-bor"><b>Borrador con ${st.cambios.length} ${st.cambios.length === 1 ? "cambio" : "cambios"}</b><span class="t2">· lo que ves ya incluye los cambios (vista previa, sin guardar)</span><span style="flex:1"></span>
      <button class="btn chico" data-a="ver">Ver cambios</button>${ver.estado !== "aprobado" ? '<button class="btn chico" data-a="g">Guardar en esta versión</button>' : ""}<button class="btn chico pri" data-a="n">Guardar como versión nueva</button><button class="btn chico" data-a="x">Descartar</button></div>`);
    b.querySelector('[data-a="ver"]').onclick = () => alert(st.cambios.map(c => "• " + c.txt).join("\n"));
    b.querySelector('[data-a="x"]').onclick = () => { if (!confirm("¿Descartar todos los cambios del borrador?")) return; st.borrador = null; st.cambios = []; UI.rutear(); };
    const guardar = async nueva => { const motivo = prompt("Motivo del cambio (queda en el historial):", st.cambios.map(c => c.txt).join("; ").slice(0, 400)); if (motivo === null) return;
      try { let vid = C.version; if (nueva) { const r = await api(`/api/version/${vid}/duplicar`, { method: "POST" }); vid = r.id; st.borrador.nombre = (st.borrador.nombre || "Presupuesto") + " · " + new Date().toLocaleDateString("es-AR"); }
        await api(`/api/version/${vid}`, { method: "POST", body: { supuestos: st.borrador, motivo } }); st.borrador = null; st.cambios = []; UI.ppto.limpiar(); C.version = vid; st.baseV = vid; toast(nueva ? `Guardado como versión ${vid}.` : "Guardado."); UI.rutear(); } catch (e) { toast(e.message, 7000); } };
    const g = b.querySelector('[data-a="g"]'); if (g) g.onclick = () => guardar(false);
    b.querySelector('[data-a="n"]').onclick = () => guardar(true);
    return b;
  }

  // ---------------------------------------------------------------- editor de una partida
  async function editor(n, ver) {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana pg-ed"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="cuerpo"><div class="cargando">Leyendo la partida…</div></div></div></div>`);
    document.body.append(velo); const cerrar = () => velo.remove(); velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); };
    const box = velo.querySelector(".cuerpo");
    try {
      if (!st.borrador) { const v = await api("/api/version/" + C.version); st.base = v.supuestos; }
      const sup = JSON.parse(JSON.stringify(st.borrador || st.base));
      const d = await traer("partida", null, `&entidad=${encodeURIComponent(n.entidad || "")}&grupo=${encodeURIComponent(n.grupo || "")}&sub=${encodeURIComponent(n.tipo === "partida" ? n.sub : "")}&cuenta=${encodeURIComponent(n.cuenta || "")}`);
      const M = d.meses, ed = d.edit, lock = d.bloqueado, ms = M.map(f.mes);
      const gasto = (d.ppto.reduce((a, b) => a + b, 0) || -1) < 0, sg = gasto ? -1 : 1;
      const filaRO = (t, xs, fm = x => x == null ? "–" : f.K(x)) => `<tr><td>${t}</td>${xs.map(x => `<td>${fm(x)}</td>`).join("")}<td><b>${fm(xs.reduce((a, b) => a + (b || 0), 0))}</b></td></tr>`;
      const inp = (cl, xs, fm, extra = "") => `<tr class="${cl}"><td>${extra}</td>${xs.map((x, i) => `<td><input data-i="${i}" value="${fm(x)}" ${lock[i] ? "disabled title='Mes cerrado: ya pasó'" : ""}></td>`).join("")}<td class="tot"></td></tr>`;
      const sum = a => a.reduce((x, y) => x + (y || 0), 0);
      let como = "", filas = "", leer, total;
      const t = ed.tipo;
      if (t === "linea" && ed.clase === "fijo") {
        const l = sup.estructura[n.entidad].lineas[ed.i];
        como = `Gasto ${l.tipo === "escalon" ? "semifijo (escalón)" : "fijo"}: hoy ${f.N(-l.anual)} USD por año ÷ 12, ajustado por la deriva del peso. Cargá el monto de cada mes en USD (gasto en positivo). Los meses cerrados quedan con lo que ya pasó.`;
        filas = inp("v", d.ppto.map(x => x * sg), x => f.N(x), "Nuevo presupuesto (USD)");
        leer = () => { const xs = $$("tr.v input", box).map(i => n2(i.value)); l.mensual = xs.map((x, i) => lock[i] ? null : (x == null ? null : x * sg)); l.anual = sum(xs.map((x, i) => (lock[i] ? d.ppto[i] * sg : x || 0))) * sg; return `${n.entidad} · ${n.sub}: ${f.N(sum(xs))} USD en el año`; };
        total = () => { const xs = $$("tr.v input", box).map(i => n2(i.value) || 0); return { usd: sum(xs) * sg, txt: `${f.N(sum(xs))} USD` }; };
      } else if (t === "linea") {
        const l = sup.estructura[n.entidad].lineas[ed.i], baseV = l.base === "ventas_entidad" ? d.venta_entidad : d.venta_total, pcts = M.map((_, i) => (l.pct_mensual && l.pct_mensual[i] != null) ? l.pct_mensual[i] : l.pct);
        como = `Gasto variable: ${f.P(Math.abs(l.pct), 3)} de la venta ${l.base === "ventas_entidad" ? "de " + esc(n.entidad) : "total"}. Cargá el % de cada mes; el monto sale de multiplicarlo por la venta presupuestada.`;
        filas = filaRO("Venta de referencia (miles USD)", baseV) + inp("p", pcts.map(x => Math.abs(x) * 100), x => f.N(x, 3), "Nuevo % de la venta");
        const sgp = Math.sign(l.pct) || -1;
        leer = () => { const xs = $$("tr.p input", box).map(i => n2(i.value)); l.pct_mensual = xs.map((x, i) => lock[i] || x == null ? null : x / 100 * sgp); return `${n.entidad} · ${n.sub}: % de la venta por mes`; };
        total = () => { const xs = $$("tr.p input", box).map(i => n2(i.value) || 0); const u = sum(xs.map((x, i) => x / 100 * baseV[i])); return { usd: u * sgp, txt: `${f.N(u)} USD en el año` }; };
      } else if (t === "rubro") {
        const r = sup.negocios[n.entidad].rubros[ed.rubro], mg = M.map((_, i) => ed.venta[i] ? 1 + ed.costo[i] / ed.venta[i] : r.margen);
        como = `Venta del rubro ${esc(ed.rubro)} en ${esc(n.entidad)}: venta base ${f.N(r.venta)} USD × (1 + ${f.P(r.crecimiento)}) × estacionalidad. El costo sale de la venta × (1 − margen). Cargá la venta y el margen de cada mes.`;
        filas = inp("v", ed.venta, x => f.N(x), "Venta (USD)") + inp("m", mg.map(x => x * 100), x => f.N(x, 2), "Margen bruto %");
        leer = () => { const v = $$("tr.v input", box).map(i => n2(i.value)), m = $$("tr.m input", box).map(i => n2(i.value)); r.venta_mensual = v.map((x, i) => lock[i] ? null : x); r.margen_mensual = m.map((x, i) => lock[i] || x == null ? null : x / 100); return `${n.entidad} · ${ed.rubro}: venta ${f.N(sum(v))} USD y margen por mes`; };
        total = () => { const v = $$("tr.v input", box).map(i => n2(i.value) || 0), m = $$("tr.m input", box).map(i => n2(i.value) || 0); const mb = sum(v.map((x, i) => x * m[i] / 100)); return { usd: sum(v), txt: `venta ${f.N(sum(v))} USD · margen ${f.N(mb)} USD (${f.P(mb / (sum(v) || 1))})` }; };
      } else if (t === "dotacion") {
        const ds = sup.estructura[n.entidad].dotacion;
        como = `Sueldos de ${esc(n.entidad)}: personas × costo por persona por mes × 13 sueldos ÷ 12. Cargá las personas de cada mes (altas y bajas) y el costo mensual de cada puesto.`;
        filas = ds.map((p0, k) => inp(`d${k}`, M.map((_, i) => p0.personas_mensual && p0.personas_mensual[i] != null ? p0.personas_mensual[i] : p0.personas), x => f.N(x, 1), `${esc(p0.puesto)}<br><span class="mut">costo/mes USD</span> <input class="cm" data-k="${k}" value="${f.N(p0.costo_mes)}" style="width:70px">`)).join("");
        leer = () => { ds.forEach((p0, k) => { const xs = $$(`tr.d${k} input[data-i]`, box).map(i => n2(i.value)); p0.personas_mensual = xs.map((x, i) => lock[i] ? null : x); p0.costo_mes = n2($(`input.cm[data-k="${k}"]`, box).value) || p0.costo_mes; }); return `${n.entidad}: dotación y costo por persona`; };
        total = () => { let u = 0; ds.forEach((p0, k) => { const cm = n2($(`input.cm[data-k="${k}"]`, box).value) || 0; $$(`tr.d${k} input[data-i]`, box).forEach(i => u += (n2(i.value) || 0) * cm * 13 / 12); }); return { usd: -u, txt: `${f.N(u)} USD en el año` }; };
      } else if (t === "bonif" || t === "otros_ingresos") {
        const it = t === "bonif" ? { get: () => sup.bonif_pct_fs, set: x => sup.bonif_pct_fs = x } : { get: () => sup.otros_ingresos[n.entidad], set: x => sup.otros_ingresos[n.entidad] = x };
        como = t === "bonif" ? "Bonificaciones de proveedores: % sobre la venta de fitosanitarios y semillas del año; el mes sigue el calendario real en que los proveedores las liquidan." : `Recuperos y servicios de ${esc(n.entidad)}: % sobre la venta total.`;
        filas = `<tr><td>% del año</td><td colspan="13" style="text-align:left"><input class="pa" value="${f.N(it.get() * 100, 3)}"></td></tr>`;
        leer = () => { it.set((n2($("input.pa", box).value) || 0) / 100); return `${t === "bonif" ? "Bonificaciones" : "Recuperos " + n.entidad}: ${$("input.pa", box).value} %`; };
        total = () => ({ usd: null, txt: `${$("input.pa", box).value} %` });
      } else { box.innerHTML = `<div class="aviso">${esc((ed && ed.nota) || "Esta partida no se edita desde acá.")}</div>`; return; }
      const usdIn = t === "rubro" || (t === "linea" && ed.clase === "fijo");
      box.innerHTML = `<div class="dr-migas">${esc(n.grupo)} › ${esc(n.entidad || "")}${n.tipo === "partida" ? " › " + esc(n.sub) : ""}</div><h3 style="margin:0 40px 2px 0">${esc(n.tipo === "partida" ? n.sub : n.entidad)}${n.cuenta ? ` <span class="mut">${esc(n.cuenta)}</span>` : ""}</h3>
        <div class="como">${como}</div>
        <div class="tw"><table><thead><tr><th>Miles de USD</th>${ms.map((m, i) => `<th>${m}${lock[i] ? " 🔒" : ""}</th>`).join("")}<th>Año</th></tr></thead><tbody>
        ${filaRO("Real del ejercicio anterior", d.real_anterior)}${filaRO("Presupuesto vigente", d.ppto)}${filaRO("Real del ejercicio", d.real)}
        ${filas}</tbody></table></div>
        ${usdIn ? `<div class="herr"><span class="t2">Herramientas:</span><label class="t2">Total del año <input class="ta" style="width:110px"></label><button class="btn chico" data-h="rep">Repartir en los meses abiertos</button><label class="t2">Variar <input class="vp" style="width:60px" value="-10"> %</label><button class="btn chico" data-h="var">Aplicar</button><button class="btn chico" data-h="ant">Igual al real del año anterior</button></div>` : ""}
        <div style="display:flex;gap:10px;align-items:center;margin-top:10px;flex-wrap:wrap"><b class="tt"></b><span style="flex:1"></span><button class="btn" data-a="c">Cancelar</button><button class="btn pri" data-a="ok">Aplicar al borrador y medir objetivos</button></div>`;
      const act = () => { const r = total(); $(".tt", box).textContent = "Nuevo total: " + r.txt + (r.usd != null && d.venta_total ? ` · ${f.P(Math.abs(r.usd) / d.venta_total.reduce((a, b) => a + b, 0), 3)} de la venta del año` : ""); };
      $$("input", box).forEach(i => i.oninput = act); act();
      const celdas = () => $$("tr.v input[data-i]", box).filter(i => !i.disabled);
      const h = $(".herr", box);
      if (h) {
        h.querySelector('[data-h="rep"]').onclick = () => { const T = n2($("input.ta", box).value); if (T == null) return; const cs = celdas(), fijo = $$("tr.v input[data-i]", box).filter(i => i.disabled).reduce((s, i) => s + (n2(i.value) || 0), 0), act0 = cs.reduce((s, i) => s + (n2(i.value) || 0), 0), resto = T - fijo;
          cs.forEach(i => i.value = f.N(act0 ? (n2(i.value) || 0) / act0 * resto : resto / cs.length)); act(); };
        h.querySelector('[data-h="var"]').onclick = () => { const p0 = n2($("input.vp", box).value) || 0; celdas().forEach(i => i.value = f.N((n2(i.value) || 0) * (1 + p0 / 100))); act(); };
        h.querySelector('[data-h="ant"]').onclick = () => { celdas().forEach(i => i.value = f.N(Math.abs(d.real_anterior[+i.dataset.i] || 0))); act(); };
      }
      $('[data-a="c"]', box).onclick = cerrar;
      $('[data-a="ok"]', box).onclick = () => { const txt = leer(); st.borrador = sup; const prev = st.cambios.findIndex(c => c.clave === n.id); if (prev >= 0) st.cambios.splice(prev, 1); st.cambios.push({ clave: n.id, txt }); cerrar(); toast("Cambio aplicado al borrador: recalculando el estado de resultados y los objetivos…"); UI.rutear(); };
    } catch (e) { box.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
  }
})();
