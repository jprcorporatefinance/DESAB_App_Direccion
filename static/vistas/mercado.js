/* Mercado y entorno: tablero de la campaña (a favor / en contra / neutro), indicadores con su evolución y su relación medida
   con la venta de DESAB, granos e insumo-producto, mapa real de venta, EVA, mercado y participación por zona, competencia y
   estado de las fuentes públicas. Todo sale de /api/mercado/*. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, seg, toast, col } = UI;
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const aviso = (t, c = "info") => el(`<div class="aviso ${c}">${t}</div>`);
  const EST = { a_favor: ["ok", "A favor"], en_contra: ["no", "En contra"], neutro: ["neu", "Neutro"] };
  const chip = e => `<span class="chip ${EST[e] ? EST[e][0] : "neu"}">${EST[e] ? EST[e][1] : esc(e)}</span>`;
  const usdM = x => x == null ? "–" : "USD " + f.usd(x);
  const val = (v, u) => v == null ? "–" : u === "%" ? f.P(v, 1) : u === "M USD" ? f.N(v, 0) : u === "pb" ? f.N(v, 0) : Math.abs(v) >= 1000 ? f.N(v, 0) : f.N(v, 2);
  const varTxt = (v, t) => v == null ? "–" : t === "log" ? `<span class="${v > 0 ? "pos" : v < 0 ? "neg" : ""}">${(v > 0 ? "+" : "") + f.P(v, 1)}</span>` : `<span class="${v > 0 ? "pos" : v < 0 ? "neg" : ""}">${f.PP(v, 1)}</span>`;
  const rel = i => { const r = i.relaciones || {}; const ks = Object.keys(r); if (!ks.length) return '<span class="mut">–</span>';
    const k = ks.reduce((a, b) => Math.abs(r[a].r || 0) >= Math.abs(r[b].r || 0) ? a : b), x = r[k];
    if (x.corta) return '<span class="mut">historia corta</span>';
    const t = `r = ${f.N(x.r, 2)} con ${k} · rezago ${x.rezago} m · n ${x.n} (efectivo ${f.N(x.n_ef, 1)}) · p ajustado ${f.N(x.p_aj, 3)}`;
    return x.significativa ? `<span class="chip ${x.coherente ? "ok" : "av"}" title="${esc(t)}">${x.coherente ? "medida" : "espuria?"} r ${f.N(x.r, 2)}</span>`
      : `<span class="mut" title="${esc(t)}">no signif. (r ${f.N(x.r, 2)})</span>`; };
  let CACHE = {};
  const traer = async (k, url) => CACHE[k] || (CACHE[k] = await api(url));

  // ====================================================================== tablero de la campaña
  UI.vista({ id: "mercado-tablero", grupo: "Mercado y entorno", modulo: "mercado", titulo: "Tablero de la campaña",
    sub: "Qué variables del mercado y la macro juegan hoy a favor o en contra de DESAB, y cuánto donde se puede medir", icono: "mundo",
    render: async root => {
      const T = await traer("tablero", "/api/mercado/tablero");
      const tono = T.balance > 0.15 ? "pos" : T.balance < -0.15 ? "neg" : "av";
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Balance del entorno", v: (T.balance > 0 ? "+" : "") + f.N(T.balance * 100, 0), s: T.lectura, tono, ayuda: "(peso a favor − peso en contra) / peso total × 100. Cada indicador pesa de 1 a 3 según cuánto mueve la venta de insumos." },
        { l: "A favor", v: f.N(T.puntos.a_favor), s: "puntos de peso", tono: "pos" },
        { l: "En contra", v: f.N(T.puntos.en_contra), s: "puntos de peso", tono: "neg" },
        { l: "Neutros", v: f.N(T.puntos.neutro), s: "cambio chico o informativos" },
        { l: "Venta de insumos 12 meses", v: usdM((T.venta_12m || {}).insumos), s: "base para traducir los impactos medidos a USD" }]));
      const claves = el('<div class="tw"></div>');
      claves.append(tabla([{ t: "Variable", k: "n", x: 1 }, { t: "Estado", k: "estado", fmt: chip }, { t: "Último", k: "ultimo", fmt: (v, r) => val(v, r.u) + ` <span class="mut">${esc(r.u)}</span>` },
        { t: "Variación 12 meses", k: "var_anio", fmt: (v, r) => varTxt(v, r.t) }, { t: "Por qué", k: "razon", x: 1 }], T.claves, { clic: r => { location.hash = "#/mercado-indicadores"; sessionStorage.setItem("mercado.ind", r.id); } }));
      root.append(card("Las variables que más pesan", "Ordenadas por importancia para la venta de insumos. Tocá una para ver su evolución y la relación medida con la venta.", claves));
      if (T.impactos && T.impactos.length) {
        root.append(card("Impactos medidos (relación significativa con la venta de DESAB)", "Elasticidad × variación interanual × venta de 12 meses del rubro. No se suman: las variables se mueven juntas.",
          tabla([{ t: "Variable", k: "n", x: 1 }, { t: "Rubro", k: "impacto", fmt: v => esc(v.rubro) }, { t: "Efecto en la venta", k: "impacto", fmt: v => f.P(v.pct, 1) },
            { t: "USD por año", k: "impacto", fmt: v => usdM(v.usd) }, { t: "Rezago", k: "impacto", fmt: v => v.rezago + " meses" }], T.impactos)));
      } else root.append(aviso("<b>Ningún indicador tiene todavía una relación estadísticamente significativa y coherente con la venta de DESAB</b> (con ~4 años de venta mensual, rezagos de 0 a 6 meses y la corrección por autocorrelación). Los semáforos se apoyan en la dirección que predice la teoría; los impactos en USD aparecen solos cuando la historia alcance.", "info"));
      for (const [g, lst] of Object.entries(T.grupos)) {
        root.append(card(g, "", tabla([{ t: "Indicador", k: "n", x: 1 }, { t: "Estado", k: "estado", fmt: chip }, { t: "Fecha", k: "fecha", fmt: v => f.fecha(v) },
          { t: "Último", k: "ultimo", fmt: (v, r) => r.sin_datos ? '<span class="mut">sin datos</span>' : val(v, r.u) + ` <span class="mut">${esc(r.u)}</span>` },
          { t: "Mes", k: "var_mes", fmt: (v, r) => varTxt(v, r.t) }, { t: "12 meses", k: "var_anio", fmt: (v, r) => varTxt(v, r.t) },
          { t: "Relación con la venta", k: "relaciones", fmt: (v, r) => rel(r) }, { t: "Lectura", k: "razon", x: 1 }], lst,
          { clic: r => { sessionStorage.setItem("mercado.ind", r.id); location.hash = "#/mercado-indicadores"; } })));
      }
      if (T.clima && Object.keys(T.clima).length) {
        const fl = Object.entries(T.clima).map(([p, c]) => ({ p, ...c }));
        root.append(card("Lluvia por plaza", "Open-Meteo (reanálisis ERA5): últimos 30 y 90 días contra el promedio 2001–2025 del mismo período, y pronóstico de 7 días.",
          tabla([{ t: "Plaza", k: "p" }, { t: "Lluvia 30 días", k: "lluvia_30", fmt: v => f.N(v, 0) + " mm" }, { t: "Normal 30 días", k: "normal_30", fmt: v => f.N(v, 0) + " mm" },
            { t: "Lluvia 90 días", k: "lluvia_90", fmt: v => f.N(v, 0) + " mm" }, { t: "Normal 90 días", k: "normal_90", fmt: v => f.N(v, 0) + " mm" },
            { t: "Desvío 90 días", k: "anomalia_90", fmt: v => varTxt(v, "log") }, { t: "Pronóstico 7 días", k: "pronostico_7d", fmt: v => v == null ? "–" : f.N(v, 0) + " mm" }, { t: "Hasta", k: "hasta", fmt: f.fecha }], fl)));
      }
      const P = T.presupuesto;
      if (P && P.meses) {
        const fl = P.meses.filter(m => m.tc_real != null || m.inflacion_real != null || m.tamar_real != null);
        root.append(card("Escenario macro del presupuesto contra lo que está pasando", esc(P.fuente || ""),
          fl.length ? tabla([{ t: "Mes", k: "mes", fmt: f.mes }, { t: "Dólar presupuesto", k: "tc_ppto", fmt: v => f.N(v, 0) }, { t: "Dólar real (promedio)", k: "tc_real", fmt: v => f.N(v, 0) },
            { t: "Inflación presupuesto", k: "inflacion_ppto", fmt: v => f.P(v, 1) }, { t: "Inflación real", k: "inflacion_real", fmt: v => f.P(v, 1) },
            { t: "TAMAR presupuesto", k: "tamar_ppto", fmt: v => f.P(v, 1) }, { t: "TAMAR real", k: "tamar_real", fmt: v => f.P(v, 1) }], fl) : '<p class="mut">Todavía no hay meses del presupuesto con dato real.</p>'));
      }
      root.append(card("Método", "", `<pre style="white-space:pre-wrap;font-size:12px">${esc(T.metodo || "")}</pre>`));
    } });

  // ====================================================================== indicador por indicador
  UI.vista({ id: "mercado-indicadores", grupo: "Mercado y entorno", modulo: "mercado", titulo: "Indicadores y su influencia",
    sub: "Evolución diaria o mensual de cada variable pública, cómo influye en DESAB y qué relación tiene con la venta", icono: "grafico",
    render: async root => {
      const T = await traer("tablero", "/api/mercado/tablero");
      const todos = Object.values(T.grupos).flat();
      let id = sessionStorage.getItem("mercado.ind") || "soja_cosecha";
      if (!todos.find(i => i.id === id)) id = todos[0].id;
      const sel = el(`<div class="filtro"><label>Indicador</label><select>${Object.entries(T.grupos).map(([g, l]) => `<optgroup label="${esc(g)}">${l.map(i => `<option value="${i.id}" ${i.id === id ? "selected" : ""}>${esc(i.n)}</option>`).join("")}</optgroup>`).join("")}</select></div>`);
      sel.querySelector("select").onchange = e => { sessionStorage.setItem("mercado.ind", e.target.value); UI.rutear(); };
      root.append(sel);
      const D = await api(`/api/mercado/indicadores?ids=${id}&series=1`);
      const i = D.indicadores[0];
      if (!i || i.sin_datos) { root.append(aviso("La fuente de este indicador todavía no devolvió datos. Mirá «Fuentes y actualización».", "err")); return; }
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Último dato", v: val(i.ultimo, i.u), s: `${esc(i.u)} · ${f.fecha(i.fecha)}` },
        { l: "Contra un mes atrás", v: varTxt(i.var_mes, i.t), s: val(i.hace_mes, i.u) },
        { l: "Contra un año atrás", v: varTxt(i.var_anio, i.t), s: val(i.hace_anio, i.u) },
        { l: "Para DESAB", v: chip(i.estado), s: esc(i.razon) },
        { l: "Periodicidad", v: i.f === "D" ? "Diaria" : "Mensual", s: `${f.N(i.puntos)} datos desde ${f.fecha(i.desde)}${i.simbolo ? " · " + esc(i.simbolo) : ""}` }]));
      root.append(aviso(`<b>Cómo influye en DESAB.</b> ${esc(i.como)} <span class="mut">Sentido esperado: ${i.s > 0 ? "si sube, a favor" : i.s < 0 ? "si sube, en contra" : "informativo"}.</span>`, "info"));
      const g1 = grafDiv();
      root.append(card(i.f === "D" ? "Evolución diaria (3 años)" : "Evolución mensual", "", g1));
      const S = i.serie || [];
      G.lineas(g1, { x: S.map(p => p[0]), series: [{ n: i.n, d: S.map(p => p[1]) }], unidad: i.u === "%" ? "%" : "n", escala: true, xFmt: v => i.f === "D" ? f.fecha(v) : f.mes(v), xTip: v => f.fecha(v) });
      // relación con la venta
      const rs = Object.entries(i.relaciones || {}).filter(([, r]) => !r.corta);
      const cuerpo = el("<div></div>");
      if (!rs.length) cuerpo.append(aviso(esc((Object.values(i.relaciones || {})[0] || {}).lectura || "Sin relación medible con la venta."), ""));
      else {
        cuerpo.append(tabla([{ t: "Rubro", k: 0 }, { t: "r", k: 1, fmt: r => f.N(r.r, 2) }, { t: "Rezago", k: 1, fmt: r => r.rezago + " meses" }, { t: "Meses (n)", k: 1, fmt: r => r.n },
          { t: "n efectivo", k: 1, fmt: r => f.N(r.n_ef, 1) }, { t: "p ajustado", k: 1, fmt: r => f.N(r.p_aj, 3) }, { t: "Elasticidad", k: 1, fmt: r => f.N(r.elasticidad, 2) },
          { t: "", k: 1, fmt: r => r.significativa ? (r.coherente ? '<span class="chip ok">significativa</span>' : '<span class="chip av">signo contrario</span>') : '<span class="chip neu">sin evidencia</span>' },
          { t: "Lectura", k: 1, x: 1, fmt: r => esc(r.lectura) }], rs));
        // gráfico: variación interanual del indicador (desplazado por el rezago) vs la de la venta del rubro principal
        const [rub, r] = rs.reduce((a, b) => Math.abs(b[1].r) > Math.abs(a[1].r) ? b : a);
        const M = (i.mensual || []), V = (D.venta_mensual || {})[rub] || [];
        const yoy = (arr, tr) => { const m = new Map(arr); return arr.map(([k, v]) => { const d = new Date(k + "-01T00:00:00"); d.setMonth(d.getMonth() - 12); const k0 = d.toISOString().slice(0, 7); const v0 = m.get(k0); return [k, v0 == null ? null : tr === "log" ? (v0 > 0 && v > 0 ? Math.log(v / v0) : null) : v - v0]; }); };
        const v3 = V.map(([k], j) => [k, j >= 2 ? V[j][1] + V[j - 1][1] + V[j - 2][1] : null]).filter(p => p[1] != null);
        const yv = new Map(yoy(v3, "log")), yi = yoy(M, i.t);
        const corr = new Map(yi.map(([k, v]) => { const d = new Date(k + "-01T00:00:00"); d.setMonth(d.getMonth() + r.rezago); return [d.toISOString().slice(0, 7), v]; }));
        const xs = [...yv.keys()].filter(k => corr.has(k));
        const g2 = grafDiv();
        cuerpo.append(el(`<p class="nota" style="margin-top:10px">Variación interanual de la venta de ${esc(rub)} (suma de 3 meses) y del indicador adelantado ${r.rezago} meses. ${i.t === "log" ? "Ambas en log (≈ %)." : "El indicador en puntos."}</p>`), g2);
        setTimeout(() => G.lineas(g2, { x: xs, series: [{ n: "Venta " + rub + " (i.a.)", d: xs.map(k => yv.get(k)) }, { n: i.n + " (i.a., adelantado)", d: xs.map(k => corr.get(k)) }], unidad: "%", xFmt: f.mes, xTip: f.mes, cero: true }), 0);
      }
      root.append(card("Relación con la venta de DESAB", "Variaciones interanuales, rezagos de 0 a 6 meses, corrección por autocorrelación y por haber probado 7 rezagos.", cuerpo));
    } });

  // ====================================================================== granos e insumo-producto
  UI.vista({ id: "mercado-granos", grupo: "Mercado y entorno", modulo: "mercado", titulo: "Granos, insumo-producto y poder de compra",
    sub: "Futuros de A3 (soja, maíz, trigo, girasol), Chicago, dólar futuro, relación insumo-producto y cuántos insumos paga una hectárea", icono: "grano",
    render: async root => {
      const D = await traer("granos", "/api/mercado/granos");
      root.append(aviso(`Ajustes de A3 Mercados al <b>${f.fecha(D.fecha)}</b> (los baja el módulo Granos todos los días hábiles después de las 17:30). La curva punteada es la de hace un mes (${f.fecha(D.fecha_mes)}).`, "info"));
      const gs = ["Soja", "Maíz", "Trigo", "Girasol"].filter(g => (D.curvas[g] || []).length);
      const divs = gs.map(() => grafDiv());
      root.append(fila(...gs.slice(0, 2).map((g, k) => card(`${g}: curva de futuros (USD/t)`, "", divs[k]))));
      if (gs.length > 2) root.append(fila(...gs.slice(2).map((g, k) => card(`${g}: curva de futuros (USD/t)`, "", divs[k + 2]))));
      gs.forEach((g, k) => { const c = D.curvas[g].filter(x => x.ym), m = new Map((D.curvas_mes[g] || []).map(x => [x.ym, x.ajuste]));
        G.lineas(divs[k], { x: c.map(x => x.ym), series: [{ n: "Hoy", d: c.map(x => x.ajuste) }, { n: "Hace un mes", d: c.map(x => m.get(x.ym) ?? null), punteada: true }], unidad: "n", escala: true, xFmt: f.mes, xTip: f.mes }); });
      const gc = grafDiv("alto"), C = D.cosecha || {}, nom = { soja_cosecha: "Soja cosecha (mayo)", maiz_cosecha: "Maíz cosecha (abril)", trigo_cosecha: "Trigo cosecha (diciembre)", soja_cbot: "Soja Chicago", maiz_cbot: "Maíz Chicago" };
      const ks = Object.keys(nom).filter(k => C[k]); const fechas = [...new Set(ks.flatMap(k => C[k].serie.map(p => p[0])))].sort();
      root.append(card("Evolución diaria de las posiciones de cosecha", "Serie continua: cada día, la próxima posición de cosecha que cotiza en A3 (y la más cercana de las réplicas de Chicago).", gc));
      G.lineas(gc, { x: fechas, series: ks.map(k => { const m = new Map(C[k].serie); return { n: nom[k], d: fechas.map(x => m.get(x) ?? null) }; }), unidad: "n", escala: true, xFmt: f.fecha, xTip: f.fecha });
      if (D.poder && D.poder.length) root.append(card("Poder de compra del productor", "Ingreso por hectárea = precio de cosecha de A3 × rinde medio de las 5 últimas campañas en los departamentos de las zonas de DESAB (MAGyP). Insumos = semilla + fertilizantes + fitosanitarios por hectárea (MAGyP, márgenes de septiembre 2026, Núcleo Sur).",
        tabla([{ t: "Cultivo", k: "cultivo" }, { t: "Precio cosecha", k: "precio", fmt: v => f.N(v, 0) + " USD/t" }, { t: "Hace un año", k: "precio_hace_anio", fmt: v => v == null ? "–" : f.N(v, 0) + " USD/t" },
          { t: "Rinde zona", k: "rinde_kg_ha", fmt: v => f.N(v, 0) + " kg/ha" }, { t: "Ingreso por ha", k: "ingreso_ha", fmt: v => f.N(v, 0) + " USD" }, { t: "Insumos por ha", k: "insumos_ha", fmt: v => f.N(v, 0) + " USD" },
          { t: "Veces que la cosecha paga los insumos", k: "veces", fmt: (v, r) => `<b>${f.N(v, 2)}</b>` + (r.veces_hace_anio ? ` <span class="mut">(hace un año ${f.N(r.veces_hace_anio, 2)})</span>` : "") },
          { t: "Quintales para pagar los insumos", k: "qq_insumos", fmt: v => f.N(v, 1) + " qq/ha" }], D.poder)));
      if (D.insumo_producto && D.insumo_producto.length) {
        const gi = grafDiv(), I = D.insumo_producto, xs = I[0].serie.map(p => p[0]);
        root.append(card("Relación insumo-producto (precios internacionales, Banco Mundial)", I.map(x => `${esc(x.n)}: <b>${f.N(x.ultimo, 2)}</b> en ${f.mes(x.fecha)} (hace un año ${f.N(x.hace_anio, 2)}; promedio 10 años ${f.N(x.promedio_10a, 2)})`).join(" · ") +
          (D.urea_maiz_local ? ` · Con el maíz de cosecha de A3: <b>${f.N(D.urea_maiz_local.valor, 2)}</b> kg de maíz por kg de urea. ${esc(D.urea_maiz_local.nota)}` : ""), gi));
        G.lineas(gi, { x: xs, series: I.map(x => { const m = new Map(x.serie); return { n: x.n, d: xs.map(k => m.get(k) ?? null) }; }), unidad: "x", xFmt: f.mes, xTip: f.mes });
      }
      if (D.dolar && D.dolar.curva && D.dolar.curva.length) root.append(card("Dólar futuro (A3)", `Contado implícito ${f.N(D.dolar.contado, 2)} ARS/USD al ${f.fecha(D.dolar.fecha)}.`,
        tabla([{ t: "Posición", k: "simbolo" }, { t: "Mes", k: "ym", fmt: f.mes }, { t: "Ajuste", k: "ajuste", fmt: v => f.N(v, 2) }, { t: "TNA implícita", k: "tna", fmt: v => f.P(v, 1) }, { t: "Devaluación acumulada", k: "deval_acum", fmt: v => f.P(v, 1) }], D.dolar.curva)));
    } });

  // ====================================================================== tipo de cambio real y dólar proyectado
  UI.vista({ id: "mercado-tcr", grupo: "Mercado y entorno", modulo: "mercado", titulo: "Tipo de cambio real y dólar proyectado",
    sub: "TCR bilateral con EE. UU. (BCRA) desde 1997, promedio de 20 años, dólar proyectado a 3–5 años y costo en dólares de endeudarse en pesos", icono: "grafico",
    render: root => renderTcr(root) });

  async function renderTcr(root, D0) {
      const D = D0 || await api("/api/mercado/tcr");
      const H = D.historia, S = D.supuestos, R = D.rem || {}, Pa = D.paridad || {}, Hh = H.hoy_estimado;
      const nomAncla = { prom_20a: "promedio 20 años", prom_10a: "promedio 10 años", actual: "nivel de hoy (TCR constante)", valor: "valor cargado" }[S.ancla];
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "TCR bilateral hoy (estimado)", v: f.N(Hh.tcr, 1), s: `${f.fecha(Hh.fecha)} · último dato BCRA ${f.N(H.actual, 1)} al ${f.fecha(H.hasta)}`, ayuda: "Último ITCRB Estados Unidos × (dólar de hoy ÷ dólar de ese día) × inflación EE. UU. ÷ inflación Argentina de los días transcurridos. Base 17-12-15 = 100; más alto = peso más barato." },
        { l: "Promedio 20 años", v: f.N(H.prom_20a, 1), s: `10 años ${f.N(H.prom_10a, 1)} · desde 1997 ${f.N(H.prom_total, 1)}` },
        { l: "Depreciación real hasta el ancla", v: (H.brecha_ancla > 0 ? "+" : "") + f.P(H.brecha_ancla, 1), s: `ancla: ${nomAncla} (${f.N(D.ancla, 1)})`, tono: Math.abs(H.brecha_ancla) < 0.05 ? "" : "av" },
        { l: "Percentil histórico", v: f.P(H.percentil, 0), s: `de los meses desde ${f.mes(H.desde)} estuvieron más apreciados` },
        { l: "Inflación EE. UU. 12 meses", v: D.pi_usa.medida_12m == null ? "–" : f.P(D.pi_usa.medida_12m, 1), s: `CPI-U (BLS) a ${f.mes(D.pi_usa.fecha)} · meta Fed ${f.P(S.meta_fed, 0)}` }]));
      // gráfico: historia + proyección + ancla
      const g = grafDiv("alto"), Hs = D.serie, Pj = D.proyeccion;
      const xs = [...Hs.map(p => p[0]), ...Pj.map(p => p.ym)];
      const nh = Hs.length;
      G.lineas(g, { x: xs, unidad: "n", escala: true, xFmt: f.mes, xTip: f.mes, hoy: Hs[nh - 1][0], hoyTxt: "último dato",
        series: [{ n: "ITCRB Estados Unidos (BCRA)", d: [...Hs.map(p => p[1]), ...Pj.map(() => null)] },
                 { n: "Proyección", d: [...Hs.map((p, j) => j === nh - 1 ? p[1] : null), ...Pj.map(p => p.tcr)], punteada: true },
                 { n: "Ancla (" + nomAncla + ")", d: xs.map(() => D.ancla), punteada: true, color: col("--muted") }] });
      root.append(card("Tipo de cambio real bilateral con EE. UU.", `Promedio mensual del dato diario, ${f.mes(H.desde)} a hoy. Mínimo ${f.N(H.min.v, 1)} (${f.mes(H.min.mes)}), máximo ${f.N(H.max.v, 1)} (${f.mes(H.max.mes)}). El BCRA ya empalma los índices de precios de 2007–2015.`, g));
      // tabla anual
      root.append(card("Dólar proyectado", "E_t = E_t−1 × (TCR_t ÷ TCR_t−1) × (1 + π_t) ÷ (1 + π*_t), mes a mes, desde el dólar mayorista de hoy. Valores a diciembre de cada año; variaciones diciembre contra diciembre.",
        tabla([{ t: "Año", k: "anio", fmt: (v, r) => v + (r.meses_proyectados < 12 ? ` <span class="mut">(${r.meses_proyectados} m)</span>` : "") },
          { t: "Dólar a diciembre", k: "tc_dic", fmt: v => f.N(v, 0) }, { t: "Devaluación", k: "devaluacion", fmt: v => v == null ? "–" : f.P(v, 1) },
          { t: "Inflación Argentina", k: "inflacion", fmt: v => f.P(v, 1) }, { t: "Inflación EE. UU.", k: "inflacion_usa", fmt: v => f.P(v, 1) },
          { t: "TCR a diciembre", k: "tcr_dic", fmt: v => f.N(v, 1) }, { t: "Variación del TCR", k: "var_tcr", fmt: v => v == null ? "–" : varTxt(v, "log") }], D.anual)));
      // contraste con el REM
      if (R.tc_rem) root.append(card("Contra lo que espera el mercado (REM del BCRA)", `Relevamiento del ${f.fecha(R.fecha)}: dólar esperado para ${f.mes(R.mes)}.`,
        el(`<div>${kpis([
          { l: "Dólar REM (mediana)", v: f.N(R.tc_rem, 0), s: R.tc_p10 ? `P10 ${f.N(R.tc_p10, 0)} · P90 ${f.N(R.tc_p90, 0)}` : "" },
          { l: "Dólar proyectado", v: R.tc_modelo == null ? "–" : f.N(R.tc_modelo, 0), s: R.dif_modelo_rem == null ? "" : `${R.dif_modelo_rem > 0 ? "+" : ""}${f.P(R.dif_modelo_rem, 1)} contra el REM` },
          { l: "TCR que implica el REM", v: R.tcr_rem == null ? "–" : f.N(R.tcr_rem, 1), s: `proyección ${f.N(R.tcr_modelo, 1)} · ancla ${f.N(D.ancla, 1)}` },
          { l: "Devaluación REM a 12 meses", v: f.P(R.devaluacion_rem, 1), s: `desde el dólar de hoy (${R.meses_desde_hoy} meses, anualizada)` }])}
          <p class="nota">${R.tcr_rem > R.tcr_modelo ? "El mercado espera más depreciación real que la proyección en ese plazo: el REM llega antes a niveles cercanos al ancla." : "La proyección supone más depreciación real que el mercado en ese plazo."}</p></div>`)));
      // prima de paridad
      if (Pa.escenarios) root.append(card("Costo en dólares de endeudarse en pesos (prima de paridad)",
        `Prima = (1 + TEA en pesos) ÷ (1 + devaluación esperada) − 1. Tasa en pesos: ${esc(Pa.fuente_tasa)}, TNA ${f.P(Pa.tna, 2)} → TEA ${f.P(Pa.tea, 1)} (capitalización mensual). Es tasa de préstamo, no de plazo fijo. Tasa en dólares: ${f.P(Pa.tasa_usd, 1)} — ${esc(Pa.tasa_usd_fuente)}`,
        el(`<div>${tabla([{ t: "Devaluación esperada", k: "n", x: 1 }, { t: "12 meses", k: "devaluacion", fmt: v => f.P(v, 1) }, { t: "Costo en USD de la deuda en pesos", k: "prima", fmt: v => `<b>${f.P(v, 1)}</b>` },
          { t: "Préstamo en USD", k: "prima", fmt: () => f.P(Pa.tasa_usd, 1) }, { t: "Conviene", k: "conviene", fmt: v => `<span class="chip ${v === "dólares" ? "av" : "ok"}">en ${v}</span>` }], Pa.escenarios).outerHTML}
          <p class="nota">Devaluación que iguala las dos deudas: <b>${f.P(Pa.devaluacion_equilibrio, 1)}</b>. Si se espera más devaluación que eso, la deuda en pesos sale más barata en dólares; si se espera menos, conviene el préstamo en dólares — siempre que los flujos estén en dólares. Es una comparación ex ante: si la devaluación efectiva es otra, el costo efectivo cambia.</p></div>`)));
      // supuestos
      const puede = UI.puede("mercado", "C"), dis = puede ? "" : "disabled";
      const anios = Object.keys(S.inflacion_ar).sort();
      const fm = el(`<div class="form-sup" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;font-size:13px">
        <label>Ancla<br><select id="t_ancla" ${dis}>${["prom_20a", "prom_10a", "actual", "valor"].map(k => `<option value="${k}" ${k === S.ancla ? "selected" : ""}>${{ prom_20a: "Promedio 20 años", prom_10a: "Promedio 10 años", actual: "TCR constante", valor: "Valor cargado" }[k]}</option>`).join("")}</select></label>
        <label>Valor del ancla (si se carga)<br><input id="t_valor" type="number" step="0.1" value="${S.ancla_valor ?? ""}" ${dis}></label>
        <label>Años para converger<br><input id="t_anios" type="number" min="1" max="10" value="${S.anios_convergencia}" ${dis}></label>
        <label>Fracción de la brecha que se cierra (0–1)<br><input id="t_frac" type="number" step="0.05" min="0" max="1" value="${S.fraccion_convergencia}" ${dis}></label>
        <label>Horizonte (años)<br><input id="t_hor" type="number" min="1" max="10" value="${S.horizonte_anios}" ${dis}></label>
        <label>Meta de inflación de la Fed<br><input id="t_fed" type="number" step="0.001" value="${S.meta_fed}" ${dis}></label>
        <label>Tasa préstamo en USD (anual)<br><input id="t_usd" type="number" step="0.001" value="${S.tasa_usd}" ${dis}></label>
        <label>TNA en pesos (vacío = descuento de documentos BCRA)<br><input id="t_tna" type="number" step="0.001" value="${S.tasa_pesos_tna ?? ""}" ${dis}></label>
        ${anios.map(a => `<label>Inflación Argentina ${a}<br><input data-a="${a}" type="number" step="0.005" value="${S.inflacion_ar[a]}" ${dis}></label>`).join("")}
      </div>`);
      const pie = el(`<div style="margin-top:10px"><p class="nota">${esc(S.inflacion_ar_fuente)} Los meses del escenario macro del presupuesto (REM) tienen prioridad sobre la inflación anual.</p>${puede ? '<button class="btn pri" id="t_ok">Recalcular y guardar</button> <button class="btn" id="t_rest">Supuestos de fábrica</button>' : ""}</div>`);
      const cuerpo = el("<div></div>"); cuerpo.append(fm, pie);
      root.append(card("Supuestos", "Tasas en decimales (0,02 = 2 %).", cuerpo));
      if (puede) {
        const num = id => { const v = fm.querySelector(id).value; return v === "" ? null : +v; };
        const enviar = async body => { try { const N2 = await api("/api/mercado/tcr", { method: "POST", body }); root.innerHTML = ""; toast("Proyección recalculada."); await renderTcr(root, N2); } catch (e) { toast(e.message); } };
        pie.querySelector("#t_ok").onclick = () => enviar({ ancla: fm.querySelector("#t_ancla").value, ancla_valor: num("#t_valor"), anios_convergencia: num("#t_anios"),
          fraccion_convergencia: num("#t_frac"), horizonte_anios: num("#t_hor"), meta_fed: num("#t_fed"), tasa_usd: num("#t_usd"), tasa_pesos_tna: num("#t_tna"),
          inflacion_ar: Object.fromEntries([...fm.querySelectorAll("input[data-a]")].map(i => [i.dataset.a, i.value === "" ? null : +i.value])) });
        pie.querySelector("#t_rest").onclick = () => enviar({ restablecer: true });
      }
      root.append(card("Método", "", `<pre style="white-space:pre-wrap;font-size:12px">${esc(D.metodo || "")}</pre>`));
  }

  // ====================================================================== mapa
  let LL = null;
  function cargarLeaflet() {
    if (window.L) return Promise.resolve();
    if (LL) return LL;
    LL = new Promise((ok, mal) => {
      const css = document.createElement("link"); css.rel = "stylesheet"; css.href = "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css"; document.head.append(css);
      const s = document.createElement("script"); s.src = "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"; s.onload = ok; s.onerror = () => mal(new Error("No se pudo cargar el mapa (Leaflet desde cdnjs)")); document.head.append(s);
    });
    return LL;
  }
  const escala = (vals, n = 5) => { const v = vals.filter(x => x != null && isFinite(x)).sort((a, b) => a - b); if (!v.length) return [0]; return Array.from({ length: n - 1 }, (_, k) => v[Math.floor((k + 1) * v.length / n)]); };
  const SEQ = ["#e8f0fb", "#b9d1f0", "#7eaae2", "#3f7cc9", "#1c4f94"], SEQ2 = ["#fdf3e1", "#f8d9a0", "#f0b356", "#d9861c", "#9c5a08"];
  const colorSeq = (v, cortes, pal) => { if (v == null || !isFinite(v) || v <= 0) return null; let k = 0; while (k < cortes.length && v > cortes[k]) k++; return pal[k]; };
  const colorEva = (v, m) => { if (v == null) return null; const t = Math.min(1, Math.abs(v) / (m || 1)); return v >= 0 ? `rgba(22,140,72,${0.18 + 0.7 * t})` : `rgba(200,40,40,${0.18 + 0.7 * t})`; };
  let MAPA_CAPA = "venta", PERIODO = null;

  UI.vista({ id: "mercado-mapa", grupo: "Mercado y entorno", modulo: "mercado", titulo: "Mapa por zona: venta, EVA y participación",
    sub: "Zona de influencia de cada plaza sobre los departamentos del IGN, coloreada por venta, EVA, mercado estimado o participación", icono: "mundo",
    render: async root => {
      const cab = el('<div class="fila" style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:8px"></div>');
      root.append(cab);
      const [M, GJ] = await Promise.all([api("/api/mercado/mapa" + (PERIODO ? "?periodo=" + PERIODO : "")), traer("geo", "/api/mercado/geo")]);
      PERIODO = M.periodo;
      const selP = el(`<div class="filtro"><label>Venta</label><select>${M.periodos.map(([v, t]) => `<option value="${v}" ${v === M.periodo ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></div>`);
      selP.querySelector("select").onchange = e => { PERIODO = e.target.value; UI.rutear(); };
      cab.append(selP, seg([["venta", "Venta"], ["eva", "EVA"], ["mercado", "Mercado estimado"], ["part", "Participación"]], MAPA_CAPA, v => { MAPA_CAPA = v; pintar(); }));
      const T = M.totales;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Mercado de insumos de las zonas", v: usdM(T.mercado_zonas), s: `área MAGyP ${esc(M.campania || "")} × gasto por ha` },
        { l: "Venta de insumos de DESAB en las zonas", v: usdM(T.venta_insumos_zonas), s: esc(M.periodo_txt) },
        { l: "Participación estimada", v: f.P(T.participacion, 1), s: "fitosanitarios + fertilizantes + semillas" },
        { l: "Radio de la zona", v: f.N(M.supuestos.radio_km, 0) + " km", s: "editable en «Competencia y mercado»" }]));
      const caja = el('<div style="height:620px;border-radius:12px;overflow:hidden;border:1px solid var(--line);position:relative;z-index:0;isolation:isolate"></div>');
      const det = el('<div class="cuerpo"><p class="mut">Tocá una plaza o un departamento para ver su detalle.</p></div>');
      root.append(fila(card("Mapa", `EVA: ${esc(M.eva_fuente || "")} (EJ${String(M.eva_ej || "").slice(2)}). Venta y EVA de cada plaza se reparten entre los departamentos de su zona según el mercado que aporta cada uno.`, caja), card("Detalle", "", det)));
      root.lastChild.className = "fila f21";
      try { await cargarLeaflet(); } catch (e) { caja.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; return; }
      const map = L.map(caja, { scrollWheelZoom: true }).setView([-33.8, -62.6], 7);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 13, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · departamentos: IGN' }).addTo(map);
      setTimeout(() => map.invalidateSize(), 200);
      const D = M.deptos, P = M.plazas;
      const vals = { venta: Object.values(D).map(d => d.venta_insumos), mercado: Object.values(D).map(d => d.mercado), part: Object.values(D).map(d => d.participacion) };
      const cortes = { venta: escala(vals.venta.filter(v => v > 0)), mercado: escala(vals.mercado.filter(v => v > 0)), part: escala(vals.part.filter(v => v > 0)) };
      const maxEva = Math.max(...Object.values(D).map(d => Math.abs(d.eva || 0)), 1);
      const color = d => !d ? null : MAPA_CAPA === "eva" ? colorEva(d.eva, maxEva) : MAPA_CAPA === "mercado" ? colorSeq(d.mercado, cortes.mercado, SEQ2) : MAPA_CAPA === "part" ? colorSeq(d.participacion, cortes.part, SEQ) : colorSeq(d.venta_insumos, cortes.venta, SEQ);
      const capa = L.geoJSON(GJ, { style: ft => { const c = color(D[ft.properties.id]); return { color: "#555", weight: 0.6, fillColor: c || "#999", fillOpacity: c ? 0.75 : 0.04 }; },
        onEachFeature: (ft, ly) => { const d = D[ft.properties.id]; ly.bindTooltip(`<b>${esc(ft.properties.nombre)}</b> (${esc(ft.properties.provincia)})` + (d ? `<br>Venta asignada: ${usdM(d.venta_insumos)}<br>Mercado: ${usdM(d.mercado)}<br>Participación: ${f.P(d.participacion, 1)}<br>EVA asignado: ${usdM(d.eva)}` : "<br><span>sin datos del MAGyP</span>"), { sticky: true });
          ly.on("click", () => detDepto(ft.properties, d)); } }).addTo(map);
      const maxV = Math.max(...Object.values(P).map(p => p.venta || 0), 1);
      Object.entries(P).forEach(([n, p]) => {
        L.circle([p.lat, p.lon], { radius: M.supuestos.radio_km * 1000, color: "#1c4f94", weight: 1, dashArray: "4 4", fill: false, interactive: false }).addTo(map);
        const ev = p.eva; const mk = L.circleMarker([p.lat, p.lon], { radius: 6 + 16 * Math.sqrt((p.venta || 0) / maxV), color: "#fff", weight: 2, fillColor: ev == null ? "#888" : ev >= 0 ? "#168c48" : "#c82828", fillOpacity: 0.95 }).addTo(map);
        mk.bindTooltip(`<b>${esc(n)}</b><br>Venta: ${usdM(p.venta)}<br>EVA: ${usdM(p.eva)}<br>Participación: ${f.P(p.participacion.total, 1)}`);
        mk.on("click", () => detPlaza(n, p));
      });
      (M.competidores || []).forEach(c => (c.sedes || []).forEach(s => L.circleMarker([s.lat, s.lon], { radius: 3.5, color: "#7a3fb0", weight: 1, fillColor: "#b98ae0", fillOpacity: 0.9 }).bindTooltip(`${esc(c.nombre)}<br><span>${esc(s.localidad)}</span>`).addTo(map)));
      const ley = L.control({ position: "bottomright" });
      let leyDiv = null;
      ley.onAdd = () => { const d = leyDiv = L.DomUtil.create("div"); d.style.cssText = "background:var(--surface);color:var(--text);padding:8px 10px;border-radius:8px;font-size:11.5px;box-shadow:0 2px 8px rgba(0,0,0,.2);max-width:230px"; d.id = "ley-merc"; return d; };
      ley.addTo(map);
      function pintar() {
        capa.setStyle(ft => { const c = color(D[ft.properties.id]); return { color: "#555", weight: 0.6, fillColor: c || "#999", fillOpacity: c ? 0.75 : 0.04 }; });
        const d = leyDiv; if (!d) return;
        const fm = MAPA_CAPA === "part" ? (v => f.P(v, 1)) : (v => usdM(v));
        if (MAPA_CAPA === "eva") d.innerHTML = `<b>EVA asignado</b><br><span style="display:inline-block;width:12px;height:12px;background:rgba(22,140,72,.8)"></span> crea valor<br><span style="display:inline-block;width:12px;height:12px;background:rgba(200,40,40,.8)"></span> destruye valor<br><span class="mut">intensidad = tamaño (máx. ${usdM(maxEva)})</span>`;
        else { const cs = cortes[MAPA_CAPA], pal = MAPA_CAPA === "mercado" ? SEQ2 : SEQ, tit = { venta: "Venta de insumos asignada", mercado: "Mercado de insumos estimado", part: "Participación estimada" }[MAPA_CAPA];
          d.innerHTML = `<b>${tit}</b><br>` + pal.map((c, k) => `<span style="display:inline-block;width:12px;height:12px;background:${c};vertical-align:middle"></span> ${k === 0 ? "hasta " + fm(cs[0]) : k === pal.length - 1 ? "más de " + fm(cs[k - 1]) : fm(cs[k - 1]) + " a " + fm(cs[k])}`).join("<br>"); }
        d.innerHTML += `<br><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#168c48"></span>/<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#c82828"></span> plaza (tamaño = venta; color = EVA)<br><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#b98ae0"></span> competidor`;
      }
      pintar();
      function detPlaza(n, p) {
        const rub = Object.entries(p.rubros || {}).map(([k, v]) => ({ k, ...v, mk: p.mercado[k], part: p.participacion[k] }));
        det.innerHTML = `<h3 style="margin:0 0 6px">${esc(n)}</h3>` + kpis([{ l: "Venta", v: usdM(p.venta), s: esc(M.periodo_txt) }, { l: "Margen bruto", v: usdM(p.margen), s: f.P(p.margen_pct, 1) },
          { l: "EVA EJ" + String(M.eva_ej || "").slice(2), v: usdM(p.eva), s: esc(p.clase || ""), tono: p.eva == null ? "" : p.eva >= 0 ? "pos" : "neg" }, { l: "Participación", v: f.P(p.participacion.total, 1), s: "de " + usdM(p.mercado.total) }]);
        det.append(tabla([{ t: "Rubro", k: "k" }, { t: "Venta", k: "venta", fmt: usdM }, { t: "Margen", k: "margen", fmt: usdM }, { t: "Mercado zona", k: "mk", fmt: v => v == null ? "–" : usdM(v) }, { t: "Participación", k: "part", fmt: v => v == null ? "–" : f.P(v, 1) }], rub));
        const ar = Object.entries(p.area_ha || {}).map(([k, v]) => `${esc(k)} ${f.N(v / 1000, 0)} mil ha`).join(" · ");
        det.append(el(`<p class="nota">Área de la zona (${esc(M.campania || "")}): ${ar}. Departamentos: ${p.deptos.slice(0, 6).map(d => `${esc((D[d.id] || {}).nombre || d.id)} ${f.P(d.fraccion, 0)}`).join(", ")}.</p>`));
        if (p.competidores.length) det.append(el("<h4 style='margin:10px 0 4px'>Competidores cerca</h4>"), tabla([{ t: "Competidor", k: "nombre", x: 1 }, { t: "Dónde", k: "localidad" }, { t: "km", k: "km" }, { t: "Tipo", k: "tipo" }], p.competidores));
      }
      function detDepto(pr, d) {
        if (!d) { det.innerHTML = `<h3>${esc(pr.nombre)}</h3><p class="mut">Sin estimaciones del MAGyP para este departamento.</p>`; return; }
        det.innerHTML = `<h3 style="margin:0 0 6px">${esc(pr.nombre)} <span class="mut">(${esc(pr.provincia)} · región ${esc(d.region || "")})</span></h3>` + kpis([{ l: "Mercado de insumos", v: usdM(d.mercado) }, { l: "Venta DESAB asignada", v: usdM(d.venta_insumos) }, { l: "Participación", v: f.P(d.participacion, 1) }, { l: "EVA asignado", v: usdM(d.eva), tono: d.eva == null ? "" : d.eva >= 0 ? "pos" : "neg" }]);
        det.append(tabla([{ t: "Rubro", k: 0 }, { t: "Mercado", k: 1, fmt: usdM }], Object.entries(d.mercado_rubros || {})));
        det.append(el(`<p class="nota">Área sembrada: ${Object.entries(d.area_ha || {}).map(([k, v]) => `${esc(k)} ${f.N(v / 1000, 0)} mil ha`).join(" · ")}. Plazas que lo atienden: ${(d.plazas || []).map(x => `${esc(x.plaza)} (${f.P(x.fraccion, 0)} del departamento)`).join(", ") || "ninguna"}.</p>`));
      }
      const sm = Object.entries(M.sin_mapa || {}).map(([p, v]) => ({ p, ...v }));
      if (sm.length) root.append(card("Plazas y negocios sin localidad propia (fuera del mapa)", "C. F. es virtual, Comercios Centro no tiene una localidad única en la base, Negocios Especiales no es geográfico y Combustibles no entra en el mercado de insumos.",
        tabla([{ t: "Plaza o negocio", k: "p" }, { t: "Venta", k: "venta", fmt: usdM }, { t: "Venta de insumos", k: "venta_insumos", fmt: usdM }, { t: "EVA", k: "eva", fmt: usdM }], sm)));
      const pl = Object.entries(P).map(([n, p]) => ({ n, ...p, pt: p.participacion.total, mt: p.mercado.total }));
      root.append(card("Resumen por plaza", "Ordenado por EVA.", tabla([{ t: "Plaza", k: "n" }, { t: "Venta", k: "venta", fmt: usdM }, { t: "Venta insumos", k: "venta_insumos", fmt: usdM }, { t: "Margen", k: "margen", fmt: usdM },
        { t: "EVA", k: "eva", fmt: usdM, signo: 1 }, { t: "Mercado zona", k: "mt", fmt: usdM }, { t: "Participación", k: "pt", fmt: v => f.P(v, 1) }, { t: "Competidores cerca", k: "competidores", fmt: v => v.length }],
        pl.sort((a, b) => (b.eva ?? -1e12) - (a.eva ?? -1e12)), { clic: r => detPlaza(r.n, P[r.n]) })));
      root.append(card("Criterio", "", `<pre style="white-space:pre-wrap;font-size:12px">${esc(M.criterio || "")}</pre>`));
    } });

  // ====================================================================== competencia y mercado (con los supuestos editables)
  UI.vista({ id: "mercado-competencia", grupo: "Mercado y entorno", modulo: "mercado", titulo: "Competencia y mercado",
    sub: "Competidores por zona con sus fuentes públicas, tamaño del mercado y los supuestos del cálculo de participación", icono: "gente",
    render: async root => {
      const [Cm, S] = await Promise.all([traer("comp", "/api/mercado/competencia"), api("/api/mercado/supuestos")]);
      root.append(aviso(esc(Cm.nota) + ` <span class="mut">Actualizado ${f.fecha(Cm.actualizado)}.</span>`, "info"));
      root.append(card(`Competidores relevados (${Cm.competidores.length})`, "Tocá la fuente para abrirla.", tabla([{ t: "Competidor", k: "nombre", x: 1 }, { t: "Tipo", k: "tipo" },
        { t: "Localidades en la zona", k: "localidades", x: 1, fmt: v => esc((v || []).join(", ")) }, { t: "Rubros", k: "rubros", x: 1, fmt: v => esc((v || []).join(", ")) },
        { t: "Tamaño (dato público)", k: "tamano", x: 1, fmt: v => v ? esc(v) : '<span class="mut">sin dato público</span>' }, { t: "Marcas", k: "marcas", fmt: v => v ? esc(v) : "–" },
        { t: "Fuente", k: "fuente", fmt: (v, r) => `<a href="${esc(v)}" target="_blank" rel="noopener">abrir</a>` + (r.fuente2 ? ` · <a href="${esc(r.fuente2)}" target="_blank" rel="noopener">2</a>` : "") + (r.verificado ? "" : ' <span class="chip av" title="La fuente es un aviso o una red social">a confirmar</span>') }], Cm.competidores)));
      root.append(card("Datos públicos del mercado nacional", "", tabla([{ t: "Dato", k: "dato", x: 1 }, { t: "Fuente", k: "fuente", fmt: (v, r) => v ? `<a href="${esc(v)}" target="_blank" rel="noopener">abrir</a>` + (r.verificado ? "" : ' <span class="mut">(no verificado)</span>') : "–" }], Cm.mercado_nacional || [])));
      // supuestos editables
      const g = S.gasto_ha, puede = UI.puede("mercado", "C");
      const regs = Object.keys(g.regiones || {}), cults = S.cultivos, rubs = ["semillas", "fertilizantes", "fitosanitarios"];
      const t = el(`<div class="tw"><table class="t"><thead><tr><th>Región</th><th>Cultivo</th>${rubs.map(r => `<th>${r} (USD/ha)</th>`).join("")}<th>Total</th></tr></thead><tbody>${regs.map(rg => cults.map(c => { const x = (g.regiones[rg] || {})[c] || {};
        return `<tr><td>${esc(rg)}</td><td>${esc(c)}</td>${rubs.map(r => `<td><input type="number" step="0.1" min="0" data-rg="${esc(rg)}" data-c="${esc(c)}" data-r="${r}" value="${x[r] ?? ""}" style="width:80px" ${puede ? "" : "disabled"}></td>`).join("")}<td>${f.N(rubs.reduce((a, r) => a + (+x[r] || 0), 0), 1)}</td></tr>`; }).join("")).join("")}</tbody></table></div>`);
      const pie = el(`<div style="display:flex;gap:10px;align-items:center;margin-top:10px;flex-wrap:wrap"><label>Radio de la zona de influencia (km) <input type="number" id="radio" min="5" max="150" step="1" value="${S.radio_km}" style="width:70px" ${puede ? "" : "disabled"}></label>
        ${puede ? '<button class="btn pri" id="guardar">Guardar supuestos</button><button class="btn" id="restab">Volver a los de fábrica</button>' : '<span class="mut">Sólo consulta.</span>'}</div>`);
      const cuerpo = el("<div></div>"); cuerpo.append(el(`<p class="nota">${esc(g.fuente || "")} ${g.url ? `<a href="${esc(g.url)}" target="_blank" rel="noopener">Informe del MAGyP</a>` : ""}</p>`), t, pie);
      root.append(card("Supuestos del mercado por zona (editables)", "Mercado de cada departamento = área sembrada (MAGyP) × gasto por hectárea de su región. Cambiar estos valores recalcula el mapa y la participación.", cuerpo));
      if (puede) {
        pie.querySelector("#guardar").onclick = async () => {
          const nuevo = JSON.parse(JSON.stringify(g)); t.querySelectorAll("input").forEach(i => { ((nuevo.regiones[i.dataset.rg] = nuevo.regiones[i.dataset.rg] || {})[i.dataset.c] = nuevo.regiones[i.dataset.rg][i.dataset.c] || {})[i.dataset.r] = +i.value || 0; });
          nuevo.fuente = (g.fuente || "") + " · Editado en la plataforma.";
          try { await api("/api/mercado/supuestos", { method: "POST", body: { gasto_ha: nuevo, radio_km: +pie.querySelector("#radio").value } }); CACHE = {}; toast("Supuestos guardados: el mapa usa los nuevos valores."); UI.rutear(); } catch (e) { toast(e.message); } };
        pie.querySelector("#restab").onclick = async () => { try { await api("/api/mercado/supuestos", { method: "POST", body: { restablecer: true } }); CACHE = {}; toast("Supuestos de fábrica restablecidos."); UI.rutear(); } catch (e) { toast(e.message); } };
      }
    } });

  // ====================================================================== fuentes
  UI.vista({ id: "mercado-fuentes", grupo: "Mercado y entorno", modulo: "mercado", titulo: "Fuentes y actualización",
    sub: "Conectores a BCRA, INDEC, A3, Banco Mundial, MAGyP, clima y cotizaciones: periodicidad, última bajada y hasta qué fecha llegan", icono: "engranaje",
    render: async root => {
      const D = await api("/api/mercado/fuentes");
      const puede = UI.puede("mercado", "C");
      if (puede) { const b = el('<button class="btn pri" style="margin-bottom:10px">Bajar todo ahora</button>'); b.onclick = async () => { await api("/api/mercado/actualizar", { method: "POST", body: {} }); CACHE = {}; toast("Bajando las fuentes públicas en segundo plano (1 a 2 minutos)."); }; root.append(b); }
      root.append(card("Conectores", "Se refrescan solos cada 20 minutos si están vencidos (las diarias cada pocas horas, las mensuales una vez por día). Ninguna consulta lleva datos de DESAB.",
        tabla([{ t: "Fuente", k: "nombre", x: 1 }, { t: "Periodicidad", k: "periodicidad" }, { t: "Último éxito", k: "ultimo_ok", fmt: v => v ? f.fecha(v) + " " + v.slice(11, 16) : '<span class="neg">nunca</span>' },
          { t: "Datos hasta", k: "hasta", fmt: v => v ? f.fecha(v) : "–" }, { t: "Filas", k: "filas", fmt: v => f.N(v) },
          { t: "Estado", k: "error", fmt: (v, r) => v ? `<span class="chip no" title="${esc(v)}">error</span>` : r.ultimo_ok ? '<span class="chip ok">ok</span>' : '<span class="chip neu">pendiente</span>' },
          { t: "Detalle", k: "detalle", x: 1, fmt: (v, r) => esc(r.error || v || "") }, { t: "", k: "url", fmt: v => `<a href="${esc(v)}" target="_blank" rel="noopener">sitio</a>` },
          { t: "", k: "fuente", fmt: v => puede ? `<button class="btn chico" data-f="${v}">bajar</button>` : "" }], D.fuentes)));
      root.querySelectorAll("button[data-f]").forEach(b => b.onclick = async ev => { ev.stopPropagation(); await api("/api/mercado/actualizar", { method: "POST", body: { fuentes: [b.dataset.f] } }); CACHE = {}; toast("Bajando " + b.dataset.f + "…"); setTimeout(() => UI.rutear(), 6000); });
      root.append(card("Pendientes y límites", "", `<ul style="margin:0;padding-left:18px;font-size:13px;line-height:1.55">
        <li><b>Pizarra de la Cámara Arbitral de Rosario</b>: sólo se publica como página HTML (sin CSV ni API); se usa el disponible y los futuros de A3, que cubren lo mismo con la misma frecuencia.</li>
        <li><b>Chicago (CBOT)</b>: no hay fuente diaria abierta sin clave; se usan las réplicas que cotiza A3 (SOY.CME, CRN.CME) y la serie mensual del Banco Mundial.</li>
        <li><b>Maquinaria agrícola (INDEC)</b>: no está en la API de series; se usa como termómetro el crédito prendario para maquinaria del BCRA.</li>
        <li><b>Precio local de fertilizantes y fitosanitarios</b>: no hay serie pública; se usa urea y DAP internacionales (Banco Mundial) y el IPI de agroquímicos.</li>
        <li><b>Estimaciones agrícolas</b>: el MAGyP publica por departamento hasta la campaña 2024/25; la 2025/26 entra sola cuando la publiquen.</li>
        <li><b>Mapa por localidad del cliente</b>: la foto local no tiene la localidad; cuando vuelva la VPN, <code>mercado.zonas.consulta_localidades()</code> la lee del ERP (sólo lectura, con reintentos).</li>
        <li><b>Participación por rubro de competidores</b>: no hay datos públicos de venta por zona de cada competidor; la participación de DESAB se estima contra el mercado total, no contra cada rival.</li></ul>`));
    } });
})();
