/* Causas y soluciones: por qué DESAB destruye valor (árbol causal con la evidencia de cada causa) y qué lo corrige
   (soluciones con indicador, meta, EVA por año y la cascada del EVA de hoy al EVA con las soluciones). */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, col } = UI;
  const pct = x => x == null ? "–" : f.P(x, 1), m1 = x => x == null ? "–" : f.N(x, 1) + " M", m2 = x => x == null ? "–" : f.N(x, 2) + " M";
  const EJN = e => "EJ" + String(e).slice(2);
  const ESTADO = { "Por decidir": "neu", "Pide datos a DESAB": "av", "A revisar": "av", "Urgente": "no" };
  const estado = s => `<span class="chip ${ESTADO[s] || (/cotizador/.test(s) ? "ok" : "neu")}">${esc(s)}</span>`;
  let metas = { cobro: 70, stock: 30 }, A = null, clave = "";

  // titular de cada causa en la caja del árbol
  const titular = (c, P) => ({
    margen: [m1(c.cifras.margen_insumos + c.cifras.margen_granos + c.cifras.servicios_y_bonif - c.cifras.estructura), "margen − estructura, antes del crédito de proveedores"],
    capital: [m1(c.cifras.cargo), `por año cuesta el capital (${f.N(c.cifras.dias_cobro, 0)} días de cobro)`],
    macro: [f.P(c.cifras.pct_macro, 0), "de la ganancia de EJ13–26 vino de la macro"],
    fragil: [f.P(c.cifras.w_prov, 0), "del capital lo financian los proveedores"] }[c.id]);

  function arbol(P, C) {
    const caja = (c, i) => { const [v, s] = titular(c, P);
      return `<a class="ca-causa ca-c${i + 1}" href="#" data-id="${c.id}"><span class="ca-n">${i + 1}</span><b>${esc(c.titulo)}</b><span class="ca-v">${v}</span><span class="t2">${esc(s)}</span></a>`; };
    const e = el(`<div class="ca-arbol">
      <div class="ca-raiz"><span class="t2">Problema · ${EJN(P.ej)}</span><b>Destruye ${m1(-P.eva)} de valor por año</b>
        <span class="t2">ROIC ${pct(P.roic)} contra un costo de capital neto de ${pct(P.costo_neto)}: ${f.N(-P.brecha_pp * 100, 1)} puntos de menos sobre ${m1(P.K)} de capital</span></div>
      <div class="ca-ramas">${C.map(caja).join("")}</div></div>`);
    e.querySelectorAll(".ca-causa").forEach(a => a.onclick = ev => { ev.preventDefault(); const d = document.getElementById("causa-" + a.dataset.id); if (d) d.scrollIntoView({ behavior: "smooth", block: "start" }); });
    return e;
  }

  function causa(c, i) {
    const g = grafDiv(), cats = c.serie.map(y => EJN(y.ej));
    const detras = c.detras.length ? `<div class="ca-detras"><div class="t2" style="margin-bottom:4px">Qué hay detrás</div><ul>${c.detras.map(d => `<li><b>${esc(d.t)}.</b> ${esc(d.d)}</li>`).join("")}</ul></div>` : "";
    const abrir = c.abrir.map(([id, t]) => `<a class="lnk" href="#/${id}">${esc(t)} →</a>`).join(" · ");
    const cuerpo = el(`<div><p class="ca-tesis">${esc(c.tesis)}</p><div class="ca-cuerpo"><div class="ca-graf"></div>${detras}</div><div class="t2" style="margin-top:8px">Abrir: ${abrir}</div></div>`);
    cuerpo.querySelector(".ca-graf").append(g);
    const k = card(`${i + 1}. ${c.titulo}`, { margen: "Margen y estructura sobre la venta, a dólar real de EJ26.", capital: "Días de venta inmovilizados en deudores y en stock.",
      macro: "NOPAT por año, M USD: lo que dejó el negocio y lo que puso la macro.", fragil: "Quién financia el capital invertido." }[c.id], cuerpo);
    k.id = "causa-" + c.id; k.classList.add("ca-c" + (i + 1));
    setTimeout(() => {
      if (c.id === "margen") G.lineas(g, { x: cats, unidad: "%", series: [{ n: "Margen total (insumos, granos, servicios y bonificaciones)", d: c.serie.map(y => y.margen_total), color: col("--rt-rep") },
        { n: "Margen de insumos a reposición", d: c.serie.map(y => y.margen_insumos), color: col("--rt-norep") }, { n: "Estructura", d: c.serie.map(y => y.estructura), color: col("--rt-baja"), punteada: true }] });
      if (c.id === "capital") G.barras(g, { cats, unidad: "d", series: [{ n: "Días de cobro", d: c.serie.map(y => y.cobro), color: col("--rt-rep") }, { n: "Días de stock", d: c.serie.map(y => y.stock), color: col("--rt-norep") }],
        ref: { n: `Meta de cobro (${metas.cobro} días)`, d: c.serie.map(() => metas.cobro), color: col("--rt-vara") } });
      if (c.id === "macro") G.barras(g, { cats, unidad: "M", apilado: true, series: [{ n: "Del negocio (repetible)", d: c.serie.map(y => y.rep * 1e6), color: col("--rt-rep") }, { n: "De la macro (no repetible)", d: c.serie.map(y => y.norep * 1e6), color: col("--rt-norep") }] });
      if (c.id === "fragil") G.barras(g, { cats, unidad: "%", apilado: true, series: [{ n: "Proveedores", d: c.serie.map(y => y.prov), color: col("--rt-norep") }, { n: "Bancos", d: c.serie.map(y => y.banco), color: col("--rt-gris") }, { n: "Patrimonio", d: c.serie.map(y => y.eq), color: col("--rt-rep") }] });
    });
    return k;
  }

  /* Granos por separado: cuánto tiene que ganar por tonelada para pagar su estructura y su capital, y con qué palancas.
     El plazo del canje no entra: cobrado bien (costo de capital × días / 365 + mora) deja la financiación en cero, no paga estructura. */
  let gp = null;
  function granosCalc(g, p) {
    const fv = p.t / g.t, ti = g.t_imp, otros = g.resultado - g.comision;
    const R = otros * fv + p.com * p.t / 1e6 + g.servicios * fv * p.serv + p.orig;
    const estr = g.estructura * (1 - p.recorte), cargo = g.wacc * g.ventas * fv * p.dias / 365, piso = estr + cargo / (1 - ti);
    return { R, estr, cargo, eva: (R - estr) * (1 - ti) - cargo, gana_t: R * 1e6 / p.t, necesita_t: piso * 1e6 / p.t,
      com_eq: (piso - otros * fv - g.servicios * fv * p.serv - p.orig) * 1e6 / p.t };
  }
  function granos(root) {
    const g = A.granos; if (!g || !g.t) return;
    const comHoy = g.comision * 1e6 / g.t;
    gp = gp || { t: 180000, com: comHoy + 3.3, serv: 0.10, orig: (g.originacion[0] + g.originacion[1]) / 2, recorte: 0.25, dias: 10 };
    const campos = [["t", "Toneladas por año", 1000, v => v, v => v], ["com", "Comisión de consignación (USD/t)", 0.1, v => v, v => v], ["serv", "Margen sobre servicios (%)", 1, v => v * 100, v => v / 100],
      ["orig", "Originación con futuros (M USD/año)", 0.05, v => v, v => v], ["recorte", "Recorte de su estructura (%)", 5, v => v * 100, v => v / 100], ["dias", "Capital propio (días de venta)", 1, v => v, v => v]];
    const ctrl = el(`<div class="ca-metas">${campos.map(([k, l, st, a]) => `<label>${l} <input type="number" step="${st}" value="${+a(gp[k]).toFixed(2)}" data-k="${k}"></label>`).join("")}</div>`);
    const res = el('<div class="ca-cierre"></div>'), gr = grafDiv(), nota = el('<p class="dr-ayuda"></p>');
    gr.style.height = "340px";
    const dibujar = () => {
      const hoy = granosCalc(g, { t: g.t, com: comHoy, serv: 0, orig: 0, recorte: 0, dias: gp.dias }), e = granosCalc(g, gp);
      res.innerHTML = `<div><span class="t2">Hoy (${f.N(g.t, 0)} t)</span><b class="neg">EVA ${m2(hoy.eva)}</b><span class="t2">gana ${f.N(hoy.gana_t, 1)} USD/t · necesita ${f.N(hoy.necesita_t, 1)} USD/t</span></div>
        <div><span class="t2">Escenario (${f.N(gp.t, 0)} t)</span><b class="${e.eva >= 0 ? "pos" : "neg"}">EVA ${m2(e.eva)}</b><span class="t2">gana ${f.N(e.gana_t, 1)} USD/t · necesita ${f.N(e.necesita_t, 1)} USD/t</span></div>
        <div><span class="t2">Comisión de equilibrio del escenario</span><b>${f.N(e.com_eq, 1)} USD/t</b><span class="t2">hoy ${f.N(comHoy, 1)} USD/t · con 1 % del valor ≈ ${f.N(comHoy + 3.3, 1)}</span></div>`;
      // cascada antes de impuestos: del resultado de hoy al resultado sobre estructura y capital
      const com = (gp.com - comHoy) * g.t / 1e6, serv = g.servicios * gp.serv, R0 = g.resultado + com + serv + gp.orig;
      const P = [{ n: "Resultado de Granos hoy", v: g.resultado, total: true }, { n: "Comisión", v: com, nota: `${f.N(comHoy, 1)} → ${f.N(gp.com, 1)} USD/t sobre ${f.N(g.t, 0)} t` },
        { n: "Servicios con margen", v: serv, nota: `${f.P(gp.serv, 0)} sobre ≈ ${f.N(g.servicios, 1)} M de fletes, secada y paritarias que hoy se recuperan al costo` },
        { n: "Originación con futuros", v: gp.orig, nota: "Estimación: no hay historia de las ofertas de los exportadores" },
        { n: "Escala", v: e.R - R0, nota: `De ${f.N(g.t, 0)} a ${f.N(gp.t, 0)} t con la misma estructura (máximo histórico ${f.N(g.t_max_hist, 0)} t)` },
        { n: "Resultado del escenario", v: e.R, total: true },
        { n: "Estructura atribuible", v: -e.estr, nota: `${f.N(g.estructura, 2)} M del costeo por actividad, menos ${f.P(gp.recorte, 0)}` },
        { n: "Costo del capital propio", v: -e.cargo / (1 - g.t_imp), nota: `${gp.dias} días de venta al ${pct(g.wacc)}, llevado a antes de impuestos` },
        { n: "Sobre estructura y capital", v: e.R - e.estr - e.cargo / (1 - g.t_imp), total: true, nota: `× (1 − ${f.P(g.t_imp, 0)}) = EVA ${m2(e.eva)}` }];
      G.cascada(gr, P.map(p => ({ ...p, v: p.v * 1e6 })), { unidad: "M", colores: { total: col("--rt-rep"), sube: col("--rt-sube"), baja: col("--rt-baja") },
        etiqueta: p => (p.total || p.v < 0 ? "" : "+") + f.N(p.v / 1e6, 2), extra: { grid: { bottom: 40 }, xAxis: { axisLabel: { rotate: 0, width: 96, overflow: "break", lineHeight: 13 } } } });
      nota.innerHTML = `M USD por año antes de impuestos. <b>El plazo va aparte:</b> el recargo que falta en el canje (${m2(g.canje_faltante)} por año; ${m2(g.canje_faltante_neto)} neto del sobreprecio) sólo paga el capital que se le presta al productor; cobrado bien deja la financiación en cero y no puede pagar la estructura de Granos. Reglas del canje: quintales sobre el futuro de la posición de cosecha neto de gastos, futuro vendido al firmar y nada de guarda sin cobertura (${g.carry[0]} de ${g.carry[1]} casos de guarda le ganaron al costo de capital).`;
    };
    ctrl.querySelectorAll("input").forEach(i => i.onchange = () => { const c = campos.find(x => x[0] === i.dataset.k); if (i.value !== "") gp[c[0]] = c[4](+i.value); dibujar(); });
    const cuerpo = el("<div></div>"); cuerpo.append(ctrl, res, gr, nota);
    const k = card("Granos por separado: qué tiene que ganar para pagar su estructura", "Escenario editable. Granos se mide por lo que cobra por su servicio (opera en consignación); el plazo del canje se calcula aparte.", cuerpo);
    k.classList.add("ca-c1"); root.append(k);
    setTimeout(dibujar);
  }

  function soluciones(root) {
    const S = A.soluciones, Z = A.cierre, P = A.problema;
    const ctrl = el(`<div class="ca-metas"><label>Meta de cobro <input type="number" min="20" max="200" step="5" value="${metas.cobro}" data-k="cobro"> días</label>
      <label>Meta de stock <input type="number" min="10" max="120" step="5" value="${metas.stock}" data-k="stock"> días</label><button class="btn">Recalcular</button></div>`);
    ctrl.querySelector("button").onclick = () => { ctrl.querySelectorAll("input").forEach(i => metas[i.dataset.k] = +i.value || metas[i.dataset.k]); UI.rutear(); };
    const g = grafDiv(); g.style.height = "380px";
    const res = el(`<div class="ca-cierre">
      <div><span class="t2">EVA hoy</span><b class="neg">${m2(Z.hoy)}</b></div>
      <div><span class="t2">Con las soluciones (central)</span><b class="${Z.central >= 0 ? "pos" : "neg"}">${m2(Z.central)}</b><span class="t2">rango ${m2(Z.min)} a ${m2(Z.max)}</span></div>
      <div><span class="t2">Sin la palanca de capital</span><b class="neg">${m2(Z.sin_capital)}</b><span class="t2">el margen solo no alcanza</span></div></div>`);
    const cuerpo = el("<div></div>"); cuerpo.append(ctrl, res, g,
      el(`<p class="dr-ayuda">EVA por año después de impuestos, comparable con la brecha de ${EJN(P.ej)}. Los efectos no son del todo independientes: el recargo por plazo ya está achicado por la reducción de días. Pasá el mouse por cada escalón para ver de dónde sale.</p>`));
    root.append(card("Qué lo corrige: del EVA de hoy al EVA con las soluciones", "M USD por año. Tocá las metas de días para ver cuánto mueve la palanca de capital.", cuerpo));
    setTimeout(() => G.cascada(g, A.cascada.map(p => ({ ...p, v: p.v * 1e6 })), { unidad: "M", colores: { total: col("--rt-rep"), sube: col("--rt-sube"), baja: col("--rt-baja") },
      etiqueta: p => (p.total || p.v < 0 ? "" : "+") + f.N(p.v / 1e6, 2), extra: { grid: { bottom: 110 }, xAxis: { axisLabel: { rotate: 25, width: 150, overflow: "truncate" } } } }));

    const T = S.map(s => ({ ...s, causa_t: { margen: "1. Margen", capital: "2. Capital" }[s.causa] || s.causa, rango: `${f.N(s.eva[0], 2)} a ${f.N(s.eva[2], 2)}` }));
    const t = tabla([{ t: "Solución", k: "t", x: 1 }, { t: "Ataca", k: "causa_t" }, { t: "Cómo", k: "como", x: 1 }, { t: "Indicador", k: "indicador", x: 1 }, { t: "Hoy", k: "hoy" }, { t: "Meta", k: "meta" },
      { t: "EVA/año central", k: "eva", fmt: v => m2(v[1]) }, { t: "Rango", k: "rango" }, { t: "Estado", k: "estado", fmt: estado }], T);
    const fuera = el(`<div class="ca-detras" style="margin-top:12px"><div class="t2" style="margin-bottom:4px">Fuera de la suma</div><ul>${A.fuera.map(x => `<li><b>${esc(x.t)}</b> ${estado(x.estado)} — ${esc(x.d)}</li>`).join("")}</ul></div>`);
    const c2 = el("<div></div>"); c2.append(t, fuera);
    root.append(card("Soluciones: qué, cómo, con qué indicador y cuánto vale", "Cada una con su meta medible. El estado dice qué falta para ejecutarla.", c2));
  }

  UI.vista({ id: "causas", grupo: "Análisis", modulo: "causas", titulo: "Causas y soluciones", sub: "Por qué DESAB destruye valor y qué lo corrige: cada causa con su evidencia y cada solución con su indicador, su meta y su efecto en el EVA", icono: "riesgo", filtros: [],
    render: async root => {
      const k = `${metas.cobro}|${metas.stock}`;
      if (!A || clave !== k) { A = await api(`/api/causas/arbol?cobro=${metas.cobro}&stock=${metas.stock}`); clave = k; }
      const P = A.problema, [c1, c2, c3] = A.causas;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: `EVA ${EJN(P.ej)}`, v: m2(P.eva), s: `ROIC ${pct(P.roic)} · costo neto ${pct(P.costo_neto)}`, tono: "neg" },
        { l: "Margen − estructura", v: m2(c1.cifras.margen_insumos + c1.cifras.margen_granos + c1.cifras.servicios_y_bonif - c1.cifras.estructura), s: `estructura ${pct(c1.cifras.estructura_pct)} de la venta` },
        { l: "Días de cobro", v: f.N(c2.cifras.dias_cobro, 0), s: `deudores ${m1(c2.cifras.deudores)} · stock ${f.N(c2.cifras.dias_stock, 0)} días` },
        { l: "Recargo por plazo cobrado", v: f.P(c2.cifras.recargo_cobrado / c2.cifras.recargo_debido, 0), s: `de lo que correspondía en cosecha y canje`, tono: "neg" },
        { l: "Ganancia que vino de la macro", v: f.P(c3.cifras.pct_macro, 0), s: `EVA acumulado sin la macro ${m1(c3.cifras.eva_rep_acum)}`, tono: "neg" },
        { l: "EVA con las soluciones", v: m2(A.cierre.central), s: `rango ${m2(A.cierre.min)} a ${m2(A.cierre.max)}`, tono: A.cierre.central >= 0 ? "pos" : "" }]));
      root.append(card("Por qué destruye valor", "Tocá una causa para ir a su evidencia.", arbol(P, A.causas)));
      A.causas.forEach((c, i) => { root.append(causa(c, i)); if (c.id === "margen") granos(root); });
      soluciones(root);
      const F = A.fuentes;
      root.append(card("De dónde sale cada cifra", "", `<ul class="t2" style="line-height:1.6;margin:0"><li><b>Problema y causas:</b> ${esc(F.serie)} (en vivo).</li>
        <li><b>Cosecha y canje:</b> análisis del ${esc((F.cosecha_canje || "").slice(0, 10))}. <b>Pedidos y plazas:</b> motor de mix del ${esc((F.motor_mix || "").slice(0, 10))}, con WACC ${pct(F.wacc_mix)}.</li>
        ${Object.values(F.supuestos).map(s => `<li>${esc(s)}</li>`).join("")}</ul>`));
    } });
})();
