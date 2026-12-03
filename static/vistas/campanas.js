/* Ventas por campaña (módulo campanas/): cosecha contra cosecha.
   Resumen y puentes · Precio, cantidad y productos · Clientes · Plazas, clima y suelo (mapa) · Cosecha, mercados y macro ·
   Central de Deudores · Agente de ventas. Todas comparten los filtros de la barra superior. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, toast } = UI;
  const GR = "Clientes y comercial", MOD = "campanas";
  const M = x => x == null || x !== x ? "–" : (Math.abs(x) >= 1e6 ? f.N(x / 1e6, 2) + " M" : f.N(x / 1e3, 0) + " mil");
  const P = x => x == null || x !== x ? "–" : (x > 0 ? "+" : "") + f.N(x * 100, 1) + " %";
  const P0 = x => x == null || x !== x ? "–" : f.N(x * 100, 1) + " %";
  const N0 = x => x == null || x !== x ? "–" : f.N(x, 0), N2 = x => x == null || x !== x ? "–" : f.N(x, 2), N3 = x => x == null || x !== x ? "–" : f.N(x, 3);
  const KG = x => x == null ? "–" : f.N(x / 1e6, 1) + " M kg";
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const graf = (alto = 340) => { const d = grafDiv(); d.style.height = alto + "px"; return d; };
  const nota = t => el(`<p class="t2" style="max-width:1100px;line-height:1.5;margin:4px 0 12px">${t}</p>`);
  const aviso = t => el(`<div class="aviso">${t}</div>`);

  // ------------------------------------------------------------------ estado compartido y barra de filtros
  const E = { grupo: "total", y: null, base: null, modo: "auto", rubro: "", plaza: "", cond: "", cultivo: "" };
  let OPC = null; const cache = {};
  const qs = () => Object.entries(E).filter(([, v]) => v !== "" && v != null).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
  async function opciones() { if (!OPC) { OPC = await api("/api/campanas/opciones"); if (E.y == null) { E.y = OPC.actual; E.base = OPC.actual - 1; } } return OPC; }
  async function datos() { const k = qs(); if (!cache[k]) cache[k] = await api("/api/campanas/comparar?" + k); return cache[k]; }

  function barra(root, rerender) {
    const o = OPC, sel = (id, opts, val) => `<label class="t2" style="display:inline-flex;flex-direction:column;gap:2px;margin-right:10px">${id}<select data-k="${id}">${opts.map(([v, n]) => `<option value="${esc(String(v))}" ${String(v) === String(val ?? "") ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></label>`;
    const camps = o.campanias.map(c => [c.y, c.nombre]);
    const b = el(`<div class="card" style="padding:10px 14px"><div style="display:flex;flex-wrap:wrap;align-items:flex-end;gap:4px">
      ${sel("Campaña", Object.entries(o.grupos).map(([k, n]) => [k, n]), E.grupo).replace('data-k="Campaña"', 'data-k="grupo"')}
      ${sel("A", camps, E.y).replace('data-k="A"', 'data-k="y"')}
      ${sel("contra B", camps, E.base).replace('data-k="contra B"', 'data-k="base"')}
      ${sel("Modo", [["auto", "Automático"], ["fecha", "A la fecha"], ["completa", "Campaña completa"]], E.modo).replace('data-k="Modo"', 'data-k="modo"')}
      ${sel("Rubro", [["", "Todos"], ...Object.entries(o.rubros)], E.rubro).replace('data-k="Rubro"', 'data-k="rubro"')}
      ${sel("Plaza", [["", "Todas"], ...o.plazas.map(p => [p, p])], E.plaza).replace('data-k="Plaza"', 'data-k="plaza"')}
      ${sel("Condición", [["", "Propia y cuenta y orden"], ["P", "Propia"], ["T", "Cuenta y orden"]], E.cond).replace('data-k="Condición"', 'data-k="cond"')}
      ${sel("Cultivo (semillas)", [["", "Todos"], ...o.cultivos.map(c => [c, c])], E.cultivo).replace('data-k="Cultivo (semillas)"', 'data-k="cultivo"')}
      <button class="btn chico" data-a="ir">Analizar</button></div><div class="t2" data-r="ventanas" style="margin-top:8px"></div></div>`);
    b.querySelectorAll("select").forEach(s => s.onchange = () => { E[s.dataset.k] = s.value; if (s.dataset.k === "y" && +E.base >= +E.y) { E.base = +E.y - 1; } });
    b.querySelector('[data-a="ir"]').onclick = () => rerender();
    root.append(b);
    return b.querySelector('[data-r="ventanas"]');
  }
  const txtVentanas = w => {
    const A = w.A, B = w.B, c = x => x.corrimiento_meses ? ` · corrida ${x.corrimiento_meses > 0 ? "+" : ""}${x.corrimiento_meses} mes (siembra ${x.corrimiento_dias > 0 ? "atrasada" : "adelantada"} ${Math.abs(x.corrimiento_dias)} días)` : "";
    return `<b>${w.modo === "fecha" ? "A la fecha" : "Campaña completa"}</b> · ${esc(A.campania)}: <b>${A.meses.join(", ")}</b> (${A.desde} a ${A.hasta})${c(A)} &nbsp;contra&nbsp; ${esc(B.campania)}: <b>${B.meses.join(", ")}</b> (${B.desde} a ${B.hasta})${c(B)}.
      ${w.grupo !== "total" ? ` Semillas de la ${w.grupo} en su campaña: ${A.semillas[0]} a ${A.semillas[1]} y ${B.semillas[0]} a ${B.semillas[1]}.` : ""} Datos hasta ${w.corte_datos}.`;
  };
  async function marco(root, cuerpo) {
    root.innerHTML = "";
    await opciones();
    const vent = barra(root, () => marco(root, cuerpo));
    const zona = el("<div><div class='cargando'>Calculando…</div></div>"); root.append(zona);
    try { const d = await datos(); vent.innerHTML = txtVentanas(d.ventanas); zona.innerHTML = ""; await cuerpo(zona, d); }
    catch (e) { zona.innerHTML = ""; zona.append(aviso("No se pudo calcular: " + esc(e.message))); }
  }
  const montar = (div, op) => setTimeout(() => UI.montar(div, op), 0);
  const cascada = (div, pasos) => setTimeout(() => G.cascada(div, pasos, { unidad: "M" }), 0);
  const fichaCliente = async id => {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana"><button class="dr-cerrar">✕</button><div class="dr-cuerpo"><div class="cargando">Cargando…</div></div></div></div>`);
    document.body.append(velo); velo.querySelector(".dr-cerrar").onclick = () => velo.remove();
    try {
      const c = await api(`/api/campanas/cliente/${id}?${qs()}`), cu = velo.querySelector(".dr-cuerpo"); cu.innerHTML = "";
      cu.append(el(`<h3 style="margin:0 40px 6px 0">${esc(c.nombre || "Cliente " + id)} <span class="t2">#${id} ${c.localidad ? "· " + esc(c.localidad) : ""}</span></h3>`));
      cu.append(tabla([{ t: "Rubro", k: "rubro" }, { t: "Campaña A", k: "a", fmt: M }, { t: "Campaña B", k: "b", fmt: M }], c.rubros || []));
      if (c.granos && c.granos.length) cu.append(el("<h4>Granos entregados por cosecha</h4>"), tabla([{ t: "Cosecha", k: "cosecha" }, { t: "Cultivo", k: "cultivo" }, { t: "Kilos", k: "kg", fmt: N0 }, { t: "Merma por secado (kg)", k: "mh", fmt: N0 }], c.granos));
      const b = c.bcra;
      cu.append(el(`<h4>Central de Deudores (BCRA)</h4><p>${b ? `Período ${esc(b.periodo || "")}: situación <b>${b.sit_max ?? "sin deuda"}</b> · deuda ${N0(b.monto)} miles de $ en ${b.entidades ?? 0} entidades · peor entidad ${esc(b.peor_entidad || "–")} · hace 12 meses situación ${b.sit_hace_12m ?? "–"} · cheques rechazados ${b.cheques_n ?? 0} (impagos ${b.cheques_impagos ?? 0})${b.judicial ? " · <b>proceso judicial</b>" : ""}. Consultado ${esc((b.consultado || "").slice(0, 10))}.` : "Sin consultar todavía."}</p>`));
      cu.append(el(`<h4>Compra por año (USD)</h4><p class="t2">${Object.entries(c.compra_por_anio || {}).map(([y, v]) => `${y}: ${M(v)}`).join(" · ")}</p>`));
    } catch (e) { velo.querySelector(".dr-cuerpo").innerHTML = esc(e.message); }
  };

  // ================================================================ 1. RESUMEN
  UI.vista({ id: "campanas", grupo: GR, modulo: MOD, titulo: "Ventas por campaña", sub: "Cosecha contra cosecha: precio, cantidad, productos, clientes, ritmo y margen, con los meses que se comparan", icono: "grafico", filtros: [],
    render: root => marco(root, async (z, d) => {
      const p = d.pvm, c = d.clientes, m = d.margen, var_ = p.venta_b ? p.delta / p.venta_b : null;
      z.insertAdjacentHTML("beforeend", kpis([
        { l: "Venta " + d.ventanas.A.campania, v: M(p.venta_a), s: "contra " + M(p.venta_b) + " de " + d.ventanas.B.campania, d: P(var_), dc: var_ >= 0 ? "pos" : "neg" },
        { l: "Precio (artículos comparables)", v: P(p.idx_precio), s: "efecto " + M(p.precio) },
        { l: "Cantidad (artículos comparables)", v: P(p.idx_cantidad), s: "efecto " + M(p.cantidad) + " · cobertura " + P0(p.cobertura) },
        { l: "Clientes que compraron", v: N0(c.n_a), s: `contra ${N0(c.n_b)} · perdidos ${N0(c.n_perdidos)} · nuevos ${N0(c.n_nuevos + c.n_recuperados)}` },
        { l: "Margen bruto", v: P0(m.mg_a), s: "contra " + P0(m.mg_b), d: m.mg_a != null && m.mg_b != null ? f.PP(m.mg_a - m.mg_b) : "", dc: (m.mg_a || 0) >= (m.mg_b || 0) ? "pos" : "neg" }]));
      z.append(card("Lectura automática", "Calculada con reglas sobre los números de esta pantalla (sin IA). Para preguntas abiertas, usá el Agente de ventas.",
        el(`<ul style="margin:0;padding-left:18px;line-height:1.55">${(d.diagnostico || []).map(t => `<li>${esc(t)}</li>`).join("")}</ul>`)));
      const g1 = graf(330), g2 = graf(330);
      z.append(fila(card("Puente por precio, cantidad y artículos", "Exacto: suma la variación de la venta", g1), card("Puente por clientes", "La misma variación, abierta por tipo de cliente", g2)));
      cascada(g1, [{ n: d.ventanas.B.campania, v: p.venta_b, total: true }, { n: "Precio", v: p.precio, nota: "Σ (p₁ − p₀) × q₁ en artículos vendidos en las dos campañas" },
        { n: "Cantidad", v: p.cantidad, nota: "Σ (q₁ − q₀) × p₀ en artículos comparables" }, { n: "Artículos nuevos", v: p.nuevos, partes: [{ n: "Sustitutos de una línea existente", v: p.nuevos_sustitutos }, { n: "Líneas nuevas", v: p.nuevos_linea_nueva }] },
        { n: "Discontinuados", v: p.discontinuados }, { n: "Irregulares", v: p.irregulares, nota: "Artículos con devoluciones netas o cantidad cero en una de las dos campañas" }, { n: d.ventanas.A.campania, v: p.venta_a, total: true }]);
      cascada(g2, [{ n: d.ventanas.B.campania, v: p.venta_b, total: true }, { n: "Perdidos", v: c.perdidos, nota: `${c.n_perdidos} clientes que compraron en B y no en A` },
        { n: "Retenidos que bajan", v: c.retenidos_bajan, nota: `${c.n_bajan} clientes` }, { n: "Retenidos que suben", v: c.retenidos_suben, nota: `${c.n_suben} clientes` },
        { n: "Recuperados", v: c.recuperados, nota: `${c.n_recuperados} clientes que habían comprado antes de B` }, { n: "Nuevos", v: c.nuevos, nota: `${c.n_nuevos} clientes sin compras previas` },
        { n: d.ventanas.A.campania, v: p.venta_a, total: true }]);
      // venta por familia (pedido de JPR del 03/12/2026): ejercicio por día, semana, mes, trimestre y año; todos los ejercicios; drill al comprobante
      z.append(familias());
      // curva de avance
      const gc = graf(340), cu = d.curva, ks = Object.keys(cu.series);
      z.append(card("Curva de avance de la campaña", "Venta acumulada por semana desde el inicio de la campaña (marzo), sin corrimiento: si una curva va por arriba a la misma semana, esa campaña se adelantó", gc));
      montar(gc, { tooltip: { trigger: "axis", valueFormatter: v => M(v) }, legend: { top: 0 }, grid: { top: 36, left: 70, right: 20, bottom: 40 },
        xAxis: { type: "category", data: cu.semanas, axisLabel: { interval: 3 } }, yAxis: { type: "value", axisLabel: { formatter: v => f.N(v / 1e6, 0) + " M" } },
        series: ks.map((k, i) => ({ name: k, type: "line", smooth: true, symbol: "none", data: cu.series[k], lineStyle: { width: i === 0 ? 3 : i === 1 ? 2.5 : 1.2, type: i > 1 ? "dashed" : "solid" } })) });
      if (d.ritmo && d.ritmo.historia && d.ritmo.historia.length) {
        const r = d.ritmo;
        z.append(card("Ritmo de la campaña en curso", `A esta fecha normalmente se vendió el ${P0(r.avance_mediano)} de la campaña. Proyección por ritmo: <b>${M(r.proyeccion)}</b>${r.rango ? ` (entre ${M(r.rango[0])} y ${M(r.rango[1])})` : ""}.`,
          tabla([{ t: "Campaña", k: "campania" }, { t: "Avance a esta fecha", k: "avance", fmt: P0 }, { t: "Total de la campaña", k: "total", fmt: M }], r.historia)));
      }
      z.append(card("Por rubro", "Precio y cantidad sobre artículos comparables; cobertura = parte de la venta actual en artículos vendidos en las dos campañas",
        tabla([{ t: "Rubro", k: "rubro" }, { t: "Venta A", k: "venta_a", fmt: M }, { t: "Venta B", k: "venta_b", fmt: M }, { t: "Var.", k: "delta", fmt: M, signo: 1 },
          { t: "Precio", k: "precio", fmt: M, signo: 1 }, { t: "Cantidad", k: "cantidad", fmt: M, signo: 1 }, { t: "Nuevos", k: "nuevos", fmt: M, signo: 1 }, { t: "Discont.", k: "discontinuados", fmt: M, signo: 1 },
          { t: "Índice precio", k: "idx_precio", fmt: P, signo: 1 }, { t: "Índice cantidad", k: "idx_cantidad", fmt: P, signo: 1 }, { t: "Cobertura", k: "cobertura", fmt: P0 },
          { t: "Margen A", k: "mg_a", fmt: P0 }, { t: "Margen B", k: "mg_b", fmt: P0 }], d.rubros)));
      if (m.ef_volumen != null) z.append(card("Margen bruto", `Efecto volumen ${M(m.ef_volumen)} (más o menos venta al margen anterior) y efecto tasa ${M(m.ef_tasa)} (cambio del margen porcentual sobre la venta actual). El costo es el del ERP; en la campaña en curso puede faltar costo de los últimos días.`, el("<div></div>")));
      if (UI.puede(MOD, "C")) z.append(parametros());
    }) });

  // ================================================================ VENTA POR FAMILIA (campanas/familias.py)
  // Colores: azules para los insumos (del más oscuro, lo propio comercializado, al más claro, cuenta y orden), grises para
  // combustibles y granos, verde para servicios (lo especial: va fuera de la venta). Año anterior en gris continuo (referencia; lo punteado queda para proyecciones).
  const FC = { com: "#1E4E79", prod: "#006BA2", cyo: "#5B86B0", comb: "#758D99", gra: "#B4BDC2", serv: "#1F7A5A", venta: "#0D0D0D", prev: "#9DA5AB" };
  const FN = { com: "Insumos propios · comercialización", prod: "Insumos propios · producción", cyo: "Insumos por cuenta y orden", ins: "Total de insumos",
    comb: "Combustibles", gra: "Granos", serv: "Servicios (fuera de la venta)", venta: "Venta total" };
  const APILA = ["com", "prod", "cyo", "comb", "gra"];
  const MU = x => x == null || x !== x ? "–" : Math.abs(x) >= 1e6 ? f.N(x / 1e6, 2) + " M" : Math.abs(x) >= 1e3 ? f.N(x / 1e3, 0) + " mil" : f.N(x, 0);
  const PCT = (a, b) => a == null || !b ? null : a / b;
  const VAR = (a, b) => a == null || b == null || !b ? null : a / b - 1;
  const fmtF = iso => iso ? iso.slice(8, 10) + "/" + iso.slice(5, 7) + "/" + iso.slice(0, 4) : "";
  const FAMS = { cache: {} };
  async function famApi(per, ej) { const k = per + ":" + (ej || ""); if (!FAMS.cache[k]) FAMS.cache[k] = await api(`/api/campanas/familias?per=${per}${ej ? "&ej=" + ej : ""}`); return FAMS.cache[k]; }

  // tooltip: cada familia con su venta, % de la venta, el mismo período del año anterior, su %, la variación interanual y el cambio de peso
  function tipFam(r) {
    const v = r.v, p = r.p || {}, V = v.venta, Vp = p.venta;
    const fila = (k, neg) => {
      const a = v[k], b = p[k], pa = PCT(a, V), pb = PCT(b, Vp), va = VAR(a, b), dpp = pa != null && pb != null ? pa - pb : null;
      const c = va == null ? "" : va >= 0 ? "color:#1F7A5A" : "color:#C8102E";
      return `<tr style="${neg ? "font-weight:650;border-top:1px solid #D9D5CE" : ""}"><td style="padding:2px 10px 2px 0;white-space:nowrap">${FC[k] ? `<i style="display:inline-block;width:8px;height:8px;background:${FC[k]};margin-right:6px"></i>` : '<i style="display:inline-block;width:8px;margin-right:6px"></i>'}${FN[k]}</td>
        <td style="text-align:right;padding:2px 8px">${MU(a)}</td><td style="text-align:right;padding:2px 8px">${pa == null ? "–" : f.N(pa * 100, 1) + " %"}</td>
        <td style="text-align:right;padding:2px 8px;color:#666">${MU(b)}</td><td style="text-align:right;padding:2px 8px;color:#666">${pb == null ? "–" : f.N(pb * 100, 1) + " %"}</td>
        <td style="text-align:right;padding:2px 8px;${c}">${va == null ? "–" : (va > 0 ? "+" : "") + f.N(va * 100, 1) + " %"}</td><td style="text-align:right;padding:2px 0 2px 8px">${dpp == null ? "–" : (dpp > 0 ? "+" : "") + f.N(dpp * 100, 1) + " pp"}</td></tr>`;
    };
    const prevTxt = r.comparado_a ? `mismo período del año anterior hasta el ${fmtF(r.comparado_a)} (granos y servicios, hasta su último dato del mayor un año antes)` : "mismo período del año anterior";
    return `<div style="font-size:12px;min-width:560px"><b style="font-family:var(--serif);font-size:14px">${esc(r.et)}</b>
      <span style="color:#666"> · ${fmtF(r.desde)}${r.hasta !== r.desde ? " a " + fmtF(r.hasta) : ""}${r.abierto ? " · <b>período en curso</b>" : ""}</span>
      <table style="border-collapse:collapse;margin-top:6px;font-variant-numeric:tabular-nums;white-space:nowrap"><thead><tr style="color:#666;font-size:11px;text-align:right">
        <th style="text-align:left">USD</th><th style="padding:0 8px">Venta</th><th style="padding:0 8px">% venta</th><th style="padding:0 8px">Año ant.</th><th style="padding:0 8px">% año ant.</th><th style="padding:0 8px">Var. i.a.</th><th>Δ peso</th></tr></thead>
      <tbody>${fila("com")}${fila("prod")}${fila("cyo")}${fila("ins", true)}${fila("comb")}${fila("gra")}${fila("venta", true)}${fila("serv")}</tbody></table>
      <div style="color:#666;font-size:11px;margin-top:6px;max-width:560px;white-space:normal">% venta = familia ÷ venta total del período · año ant. = ${prevTxt} · var. i.a. = actual ÷ año anterior − 1 · Δ peso = % venta − % año anterior. Servicios no suman a la venta (igual que en el Tablero); su % es sobre la venta. Tocá una barra para abrirla.</div></div>`;
  }

  function familias() {
    const raiz = el(`<div></div>`);
    const S = { per: "mes", ej: null, sel: null };
    const gA = graf(400), gB = graf(380);
    const tit = el(`<p class="t2" style="margin:2px 0 8px"></p>`), titB = el(`<p class="t2" style="margin:2px 0 8px"></p>`);
    const ctr = el(`<div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:4px 0 6px"></div>`);
    const selEj = el(`<select aria-label="Ejercicio"></select>`);
    ctr.append(UI.seg([["dia", "Diaria"], ["semana", "Semanal"], ["mes", "Mensual"], ["trim", "Trimestral"], ["anio", "Anual"]], S.per, v => { S.per = v; pintarA(); }), selEj);
    const leyenda = el(`<div class="t2" style="font-size:11.5px;display:flex;flex-wrap:wrap;gap:12px;margin:2px 0 4px">${[...APILA, "serv"].map(k => `<span><i style="display:inline-block;width:10px;height:10px;background:${FC[k]};margin-right:5px;vertical-align:-1px"></i>${FN[k]}</span>`).join("")}
      <span><i style="display:inline-block;width:16px;border-top:2px solid ${FC.prev};margin-right:5px;vertical-align:3px"></i>Venta del mismo período un año antes (referencia)</span><span><i style="display:inline-block;width:10px;height:10px;background:repeating-linear-gradient(45deg,#006BA2 0 2px,#fff 2px 4px);margin-right:5px;vertical-align:-1px"></i>Período en curso</span></div>`);
    const cA = el("<div></div>"); cA.append(ctr, tit, leyenda.cloneNode(true), gA);
    const cB = el("<div></div>"); cB.append(titB, leyenda, gB);
    const drill = el(`<div></div>`);
    raiz.append(card("Venta del ejercicio por familia", "Día, semana, mes, trimestre o año del ejercicio elegido, en USD, contra el mismo período del ejercicio anterior. Insumos y combustibles por renglón de factura; granos y servicios por el mayor. Se lee de Clarion cada 15 minutos.", cA),
      card("La venta de todos los ejercicios", "Ejercicios de julio a junio desde EJ13, con lo cargado hasta hoy; el ejercicio en curso se compara con el anterior a la misma fecha.", cB), drill);

    const opcion = (d, filas, anual) => {
      const ks = filas.map(r => r.et), n = filas.length, muchas = n > 40;
      const abierto = filas.map(r => r.abierto);
      const series = APILA.map(k => ({ name: FN[k], type: "bar", stack: "v", barMaxWidth: 46, emphasis: { focus: "series" },
        data: filas.map((r, i) => ({ value: r.v[k], itemStyle: abierto[i] ? { color: FC[k], opacity: .55, decal: { symbol: "rect", dashArrayX: [1, 0], dashArrayY: [2, 3], rotation: -Math.PI / 4, color: "rgba(255,255,255,.55)" } } : { color: FC[k] } })),
        itemStyle: { color: FC[k] } }));
      // total sobre la última pila (cuando las barras son pocas)
      if (!muchas) series[series.length - 1].label = { show: true, position: "top", fontSize: 10.5, color: "#333", formatter: q => MU(filas[q.dataIndex].v.venta).replace(" M", "") };
      series.push({ name: "Año anterior", type: "line", data: filas.map(r => r.p ? r.p.venta : null), symbol: muchas ? "none" : "circle", symbolSize: 5,
        lineStyle: { color: FC.prev, width: 1.4 }, itemStyle: { color: FC.prev }, z: 5, connectNulls: false, label: { show: false } });
      series.push({ name: FN.serv, type: "line", data: filas.map(r => r.v.serv), symbol: muchas ? "none" : "circle", symbolSize: 5, lineStyle: { color: FC.serv, width: 1.6 }, itemStyle: { color: FC.serv }, z: 6, label: { show: false } });
      return { etq: false, animationDuration: 500, legend: { show: false }, grid: { top: 26, left: 64, right: 18, bottom: muchas ? 64 : 44 },
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, confine: true, extraCssText: "max-width:760px;white-space:normal", formatter: q => tipFam(filas[q[0].dataIndex]) },
        xAxis: { type: "category", data: ks, axisLabel: { interval: muchas ? Math.ceil(n / 24) - 1 : 0, fontSize: 10.5, rotate: muchas ? 0 : 0, hideOverlap: true } },
        yAxis: { type: "value", axisLabel: { formatter: v => Math.abs(v) >= 1e6 ? f.N(v / 1e6, 0) + " M" : f.N(v / 1e3, 0) + " mil" }, splitLine: { lineStyle: { color: "#EFECE6" } } },
        dataZoom: muchas ? [{ type: "inside" }, { type: "slider", height: 16, bottom: 8 }] : [], series };
    };
    const enganchar = (div, filas, op) => setTimeout(() => {
      const ch = UI.montar(div, op);
      if (!ch) return;
      ch.off("click"); ch.on("click", q => {
        const r = filas[q.dataIndex]; if (!r) return;
        const k = APILA[q.seriesIndex] || (q.seriesName === FN.serv ? "serv" : "ins");
        abrir({ fam: k === "ins" ? null : k, r });
      });
      ch.getZr().off("click"); ch.getZr().on("click", e => {         // clic en el fondo de la columna: abre el período con todas las familias
        if (e.target) return; const pt = [e.offsetX, e.offsetY]; if (!ch.containPixel("grid", pt)) return;
        const i = ch.convertFromPixel({ seriesIndex: 0 }, pt)[0]; if (filas[i]) abrir({ fam: null, r: filas[i] });
      });
    }, 0);
    const titular = (r, que) => {
      const V = r.v.venta, P_ = r.p && r.p.venta, va = VAR(V, P_);
      return `<b>${esc(que)}: ${MU(V)} USD</b>${va == null ? "" : `, ${(va > 0 ? "+" : "") + f.N(va * 100, 1)} % contra ${r.comparado_a ? "el año anterior a la misma fecha (" + MU(P_) + ")" : "el año anterior (" + MU(P_) + ")"}`}. Insumos ${MU(r.v.ins)} (${f.N(PCT(r.v.ins, V) * 100, 1)} % de la venta; propios ${f.N(PCT(r.v.com + r.v.prod, V) * 100, 1)} %, cuenta y orden ${f.N(PCT(r.v.cyo, V) * 100, 1)} %), combustibles ${f.N(PCT(r.v.comb, V) * 100, 1)} %, granos ${f.N(PCT(r.v.gra, V) * 100, 1)} %; servicios ${MU(r.v.serv)} fuera de la venta.`;
    };

    const cortesTxt = (d, abierto) => ` Datos hasta el ${fmtF(d.corte)} en facturas (insumos y combustibles) y hasta el ${fmtF(d.corte_asientos)} en el mayor (granos)${d.cortes && d.cortes.serv ? "; servicios, " + fmtF(d.cortes.serv) : ""}.${abierto ? " En el período en curso cada familia se compara con el año anterior hasta su propio último dato." : ""}`;
    async function pintarA() {
      { const c0 = window.echarts && echarts.getInstanceByDom(gA); if (c0) c0.dispose(); }   // el lienzo se rehace: liberar el gráfico anterior
      gA.innerHTML = "<div class='cargando'>Leyendo la venta…</div>";
      try {
        const per = S.per === "anio" ? "anio" : S.per, d = await famApi(per, per === "anio" ? null : S.ej);
        if (!selEj.options.length) {
          selEj.innerHTML = d.ejercicios.slice().reverse().map(y => `<option value="${y}">EJ${String(y % 100).padStart(2, "0")} · jul-${String((y - 1) % 100).padStart(2, "0")} a jun-${String(y % 100).padStart(2, "0")}</option>`).join("");
          selEj.value = S.ej = d.ej_actual; selEj.onchange = () => { S.ej = +selEj.value; pintarA(); };
        }
        let filas = d.filas;
        if (per === "anio") filas = filas.filter(r => +r.k === +(S.ej || d.ej_actual));
        gA.innerHTML = "";
        const ej = S.ej || d.ej_actual, eje = `EJ${String(ej % 100).padStart(2, "0")}`;
        const tot = { v: {}, p: {} };
        ["com", "prod", "cyo", "ins", "comb", "gra", "serv", "venta"].forEach(k => { tot.v[k] = filas.reduce((a, r) => a + (r.v[k] || 0), 0); tot.p[k] = filas.reduce((a, r) => a + ((r.p && r.p[k]) || 0), 0); });
        const ult = filas[filas.length - 1] || {};
        const rr = { et: eje, v: tot.v, p: tot.p, desde: (filas[0] || {}).desde, hasta: ult.hasta, abierto: ej === d.ej_actual, comparado_a: ej === d.ej_actual ? (ult.comparado_a || (d.corte && (+d.corte.slice(0, 4) - 1) + d.corte.slice(4))) : null };
        tit.innerHTML = titular(rr, `Venta ${eje}${rr.abierto ? " a la fecha (" + fmtF(d.corte) + ")" : ""}`) + cortesTxt(d, rr.abierto) + (d.lectura && d.lectura.error ? ` <span class="neg">Sin conexión con Clarion: se muestra lo guardado.</span>` : "");
        S.totA = rr;
        enganchar(gA, filas, opcion(d, filas));
      } catch (e) { gA.innerHTML = ""; gA.append(aviso("No se pudo leer la venta por familia: " + esc(e.message))); }
    }
    async function pintarB() {
      try {
        const d = await famApi("anio"); gB.innerHTML = "";
        const filas = d.filas.filter(r => r.v.venta > 0);
        const u = filas[filas.length - 1];
        titB.innerHTML = titular(u, `Venta ${u.et} a la fecha`) + cortesTxt(d, true);
        enganchar(gB, filas, opcion(d, filas, true));
      } catch (e) { gB.innerHTML = ""; gB.append(aviso("No se pudo leer: " + esc(e.message))); }
    }

    // ---------------------------------------------------------------- drill: familia → subcategorías → … → comprobante
    async function abrir({ fam, r }) {
      S.sel = { r, pila: fam ? [{ fam, ruta: [] }] : [] };
      [gA, gB].forEach(g => { const c = window.echarts && echarts.getInstanceByDom(g); if (c) c.dispatchAction({ type: "hideTip" }); });
      pintarDrill();
      drill.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    async function pintarDrill() {
      const { r, pila } = S.sel;
      drill.innerHTML = "";
      const cuerpo = el("<div></div>");
      const per = `${fmtF(r.desde)}${r.hasta !== r.desde ? " a " + fmtF(r.hasta) : ""}`;
      const migas = el(`<div class="t2" style="margin:0 0 8px;font-size:12.5px"></div>`);
      const paso = (t, i) => `<a href="#" data-i="${i}" style="color:#006BA2">${esc(t)}</a>`;
      const tope = pila[pila.length - 1];
      migas.innerHTML = [paso(`${r.et} · todas las familias`, -1), ...(tope ? [paso(FN[tope.fam], 0), ...tope.ruta.map((x, i) => paso(x, i + 1))] : [])].join(" › ");
      migas.querySelectorAll("a").forEach(a => a.onclick = ev => { ev.preventDefault(); const i = +a.dataset.i; if (i < 0) S.sel.pila = []; else { tope.ruta = tope.ruta.slice(0, i); } pintarDrill(); });
      drill.append(card(`Apertura de la venta · ${r.et}`, `${per} contra el mismo período del año anterior. Tocá una fila o una barra para bajar un nivel; al final están los comprobantes, y cada uno abre su ficha de Clarion.`, el("<div></div>")));
      const c0 = drill.querySelector(".card") || drill.firstChild; c0.append(migas, cuerpo);
      if (!tope) {             // nivel 0: las familias del período
        const filas = ["com", "prod", "cyo", "ins", "comb", "gra", "venta", "serv"].map(k => ({ k, n: FN[k], v: r.v[k], p: r.p ? r.p[k] : null }));
        const V = r.v.venta, Vp = r.p && r.p.venta;
        cuerpo.append(tabla([{ t: "Familia", k: "n", x: 1 }, { t: "Venta USD", k: "v", fmt: MU }, { t: "% de la venta", k: "v", fmt: v => P0(PCT(v, V)) }, { t: "Año anterior", k: "p", fmt: MU },
          { t: "% año ant.", k: "p", fmt: v => P0(PCT(v, Vp)) }, { t: "Var. i.a.", k: "v", fmt: (v, x) => P(VAR(v, x.p)), signo: 0 }],
          filas, { tot: x => x.k === "ins" || x.k === "venta", clic: x => { if (x.k === "venta") return; S.sel.pila = [{ fam: x.k, ruta: [] }]; pintarDrill(); } }));
        return;
      }
      cuerpo.innerHTML = "<div class='cargando'>Leyendo en la base…</div>";
      try {
        const a = await api(`/api/campanas/familias/apertura?fam=${tope.fam}&desde=${r.desde}&hasta=${r.hasta}&ruta=${encodeURIComponent(JSON.stringify(tope.ruta))}`);
        cuerpo.innerHTML = "";
        const sub = `${a.nivel} · ${FN[tope.fam]}${tope.ruta.length ? " › " + tope.ruta[tope.ruta.length - 1] : ""}: ${MU(a.total)} USD (${P0(PCT(a.total, a.venta))} de la venta del período) contra ${MU(a.total_p)} en el mismo período un año antes (${P0(PCT(a.total_p, a.venta_p))} de la venta de entonces); var. interanual ${P(VAR(a.total, a.total_p))}.`;
        cuerpo.append(el(`<p style="margin:0 0 8px"><b>${esc(sub)}</b></p>`));
        if (a.ultimo) {
          const ops = a.ops;
          cuerpo.append(el(`<p class="t2" style="margin:0 0 6px">${f.N(a.n_ops, 0)} comprobantes${a.n_ops > ops.length ? ` (se muestran los ${ops.length} más recientes)` : ""}. Tocá uno para ver el comprobante completo y su asiento.</p>`));
          cuerpo.append(tabla([{ t: "Fecha", k: "fecha", fmt: fmtF }, { t: "Comprobante", k: "doc" }, { t: "Cliente o concepto", k: "cliente", x: 1 }, { t: "Cantidad", k: "cant", fmt: v => v == null || !v ? "" : f.N(v, 0) },
            { t: "USD", k: "usd", fmt: v => f.N(v, 0), signo: 1 }], ops, { alto: 460, clic: x => UI.drill.ficha(x.ficha, x.id) }));
          return;
        }
        const filas = a.filas.map(x => ({ ...x, pv: PCT(x.v, a.venta), pp: PCT(x.p, a.venta_p), va: VAR(x.v, x.p), pt: PCT(x.v, a.total) }));
        const top = filas.slice(0, 15).reverse(), g = graf(Math.max(160, top.length * 26 + 50));
        cuerpo.append(g);
        setTimeout(() => {
          const ch = UI.montar(g, { etq: false, grid: { top: 8, left: 250, right: 70, bottom: 22 }, legend: { show: false },
            tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: q => { const x = top[q[0].dataIndex]; return `<b>${esc(x.et)}</b><br>Venta ${MU(x.v)} USD · ${P0(x.pv)} de la venta del período · ${P0(x.pt)} de ${esc(a.nivel === "Familia" ? "los insumos" : "lo abierto")}<br>Año anterior ${MU(x.p)} · ${P0(x.pp)} de la venta<br>Var. interanual ${P(x.va)}${x.ops ? `<br>${f.N(x.ops, 0)} comprobantes` : ""}`; } },
            xAxis: { type: "value", axisLabel: { formatter: v => MU(v) }, splitLine: { lineStyle: { color: "#EFECE6" } } },
            yAxis: { type: "category", data: top.map(x => x.et.length > 38 ? x.et.slice(0, 37) + "…" : x.et), axisLabel: { fontSize: 11 } },
            series: [{ name: "Venta", type: "bar", barMaxWidth: 16, data: top.map(x => x.v), itemStyle: { color: FC[tope.fam] === "#B4BDC2" ? "#758D99" : (FC[tope.fam] || "#006BA2") },
              label: { show: true, position: "right", fontSize: 10.5, color: "#333", formatter: q => MU(q.value) } },
              { name: "Año anterior", type: "scatter", symbol: "rect", symbolSize: [2, 16], data: top.map(x => x.p), itemStyle: { color: "#0D0D0D" }, z: 5 }] });
          if (ch) { ch.off("click"); ch.on("click", q => bajar(top[q.dataIndex])); }
        }, 0);
        cuerpo.append(el(`<p class="t2" style="font-size:11.5px;margin:2px 0 8px">Barras: venta del período; marca negra: el mismo período del año anterior (referencia). Los ${top.length < filas.length ? "15 mayores" : "elementos"} en el gráfico; todos en la tabla.</p>`));
        cuerpo.append(tabla([{ t: a.nivel, k: "et", x: 1 }, { t: "Venta USD", k: "v", fmt: MU }, { t: "% de la venta", k: "pv", fmt: P0 }, { t: "Año anterior", k: "p", fmt: MU }, { t: "% año ant.", k: "pp", fmt: P0 },
          { t: "Var. i.a.", k: "va", fmt: P, signo: 1 }, { t: "Comprobantes", k: "ops", fmt: N0 }], filas, { alto: 460, clic: bajar }));
        function bajar(x) { if (!x) return; if (a.nivel === "Familia") S.sel.pila = [{ fam: x.n, ruta: [] }]; else tope.ruta = [...tope.ruta, x.n]; pintarDrill(); }
      } catch (e) { cuerpo.innerHTML = ""; cuerpo.append(aviso("No se pudo abrir: " + esc(e.message))); }
    }
    pintarA(); pintarB();
    return raiz;
  }

  function parametros() {
    const p = OPC.param, cr = OPC.corrimientos || {};
    const d = el(`<div></div>`);
    d.append(card("Parámetros de campaña y corrimiento de la siembra", "Ventanas por cultivo y regla de corrimiento. Se guardan para todos.",
      el(`<div><p class="t2">Fina: desde el mes <input type="number" min="1" max="12" data-p="fina_ini" value="${p.fina_ini}" style="width:56px"> · Gruesa: desde el mes
      <input type="number" min="1" max="12" data-p="gruesa_ini" value="${p.gruesa_ini}" style="width:56px"> hasta el mes <input type="number" min="1" max="12" data-p="fin" value="${p.fin}" style="width:56px"> del año siguiente ·
      Corregir corrimiento <input type="checkbox" data-p="ajuste" ${p.ajuste ? "checked" : ""}> · máximo <input type="number" min="0" max="2" data-p="max_corrimiento" value="${p.max_corrimiento}" style="width:50px"> mes ·
      un mes cada <input type="number" min="15" max="90" data-p="umbral_dias" value="${p.umbral_dias}" style="width:56px"> días de desvío
      <button class="btn chico" data-a="g">Guardar</button></p></div>`)));
    d.append(card("Fecha mediana de venta de semilla de maíz y soja por campaña", "Desvío contra la mediana de las cinco campañas anteriores y corrimiento aplicado a campañas completas",
      tabla([{ t: "Campaña", k: "c" }, { t: "Fecha mediana", k: "mediana" }, { t: "Desvío (días)", k: "dias", fmt: N0, signo: 1 }, { t: "Corrimiento (meses)", k: "meses" }],
        Object.entries(cr).reverse().map(([y, x]) => ({ c: `${y}/${String(+y + 1).slice(2)}`, ...x })), { alto: 300 })));
    d.querySelector('[data-a="g"]').onclick = async () => {
      const b = {}; d.querySelectorAll("[data-p]").forEach(i => b[i.dataset.p] = i.type === "checkbox" ? i.checked : +i.value);
      try { await api("/api/campanas/param", { method: "POST", body: JSON.stringify(b) }); OPC = null; Object.keys(cache).forEach(k => delete cache[k]); toast("Parámetros guardados: recalculá con «Analizar»"); }
      catch (e) { toast(e.message); } };
    return d;
  }

  // ================================================================ 2. PRODUCTOS
  UI.vista({ id: "campanas-productos", grupo: GR, modulo: MOD, titulo: "Precio, cantidad y productos", sub: "Qué líneas explican la variación, qué artículos nuevos entraron y cuáles se dejaron de vender", icono: "caja", filtros: [],
    render: root => marco(root, async (z, d) => {
      const p = d.pvm;
      z.insertAdjacentHTML("beforeend", kpis([{ l: "Artículos comparables", v: N0(p.n_comparables), s: "cobertura " + P0(p.cobertura) }, { l: "Artículos nuevos", v: N0(p.n_nuevos), s: M(p.nuevos) + " · " + M(p.nuevos_lanzamiento) + " nunca vendidos" },
        { l: "Discontinuados", v: N0(p.n_discontinuados), s: M(p.discontinuados) }, { l: "Sustitutos", v: M(p.nuevos_sustitutos), s: "nuevos de una línea que ya se vendía" }]));
      z.append(card("Líneas de producto que más explican la variación", "Mezcla = variación que no es precio ni cantidad de artículos comparables (altas y bajas dentro de la línea)",
        tabla([{ t: "Línea", k: "linea", x: 1 }, { t: "Venta A", k: "v1", fmt: M }, { t: "Venta B", k: "v0", fmt: M }, { t: "Var.", k: "delta", fmt: M, signo: 1 }, { t: "Precio", k: "precio", fmt: M, signo: 1 },
          { t: "Cantidad", k: "cantidad", fmt: M, signo: 1 }, { t: "Mezcla", k: "mezcla", fmt: M, signo: 1 }], p.lineas, { alto: 520 })));
      z.append(fila(card("Artículos nuevos más vendidos", "Sustituto: su línea ya se vendía en B · Lanzamiento: nunca se había vendido",
        tabla([{ t: "Artículo", k: "articulo", x: 1 }, { t: "Línea", k: "linea", x: 1 }, { t: "Venta", k: "venta", fmt: M }, { t: "Tipo", k: "sustituto", fmt: (v, x) => (v ? "sustituto" : "línea nueva") + (x.lanzamiento ? " · lanzamiento" : "") }], p.top_nuevos)),
        card("Discontinuados más grandes", "Se vendían en B y no en A", tabla([{ t: "Artículo", k: "articulo", x: 1 }, { t: "Línea", k: "linea", x: 1 }, { t: "Venta B", k: "venta_b", fmt: M }], p.top_discontinuados))));
      z.append(card("Cruce clientes × artículos", "Variación de la venta según el tipo de cliente y el estado del artículo: muestra si los productos nuevos los compran clientes nuevos o los de siempre",
        tabla([{ t: "Clientes", k: "clientes" }, { t: "Artículos comparables", k: "comparable", fmt: M, signo: 1 }, { t: "Artículos nuevos", k: "nuevo", fmt: M, signo: 1 },
          { t: "Discontinuados", k: "discontinuado", fmt: M, signo: 1 }, { t: "Irregulares", k: "irregular", fmt: M, signo: 1 }], d.cruce)));
    }) });

  // ================================================================ 3. CLIENTES
  UI.vista({ id: "campanas-clientes", grupo: GR, modulo: MOD, titulo: "Clientes: nuevos, perdidos y por qué", sub: "Puente por cliente, motivo probable de cada pérdida (BCRA, granos, otros rubros, calendario) y retenidos que caen", icono: "personas", filtros: [],
    render: root => marco(root, async (z, d) => {
      const c = d.clientes;
      z.insertAdjacentHTML("beforeend", kpis([{ l: "Perdidos", v: N0(c.n_perdidos), s: M(c.perdidos), tono: "neg" }, { l: "Nuevos", v: N0(c.n_nuevos), s: M(c.nuevos), tono: "pos" },
        { l: "Recuperados", v: N0(c.n_recuperados), s: M(c.recuperados) }, { l: "Retenidos", v: N0(c.n_suben + c.n_bajan), s: `suben ${M(c.retenidos_suben)} · bajan ${M(c.retenidos_bajan)}` },
        { l: "Rubros por cliente", v: N2(c.rubros_por_cliente.a), s: "contra " + N2(c.rubros_por_cliente.b) + " (venta cruzada)" }, { l: "Venta por cliente", v: M(c.venta_por_cliente.a), s: "contra " + M(c.venta_por_cliente.b) }]));
      z.append(card("Motivo probable de los clientes perdidos", "Orden de la regla: crédito (BCRA ≥ 3, cheques impagos, empeoró) → sigue comprando otros rubros → sigue entregando granos (compra insumos en otro lado) → compró fuera de la ventana (calendario) → dejó de operar",
        tabla([{ t: "Motivo", k: "motivo", x: 1 }, { t: "Clientes", k: "clientes", fmt: N0 }, { t: "Venta perdida (B)", k: "venta_b", fmt: M }], d.motivos)));
      const sit = x => x == null ? (x === undefined ? "sin consultar" : "–") : x;
      z.append(card("Clientes perdidos", "Tocá un cliente para ver su ficha (rubros, granos y BCRA)",
        tabla([{ t: "Cliente", k: "nombre", x: 1, fmt: (v, x) => esc(v || "#" + x.idcli) }, { t: "Plaza", k: "plaza" }, { t: "Compró en B", k: "venta_b", fmt: M },
          { t: "Otros rubros en A", k: "otros_rubros", fmt: M }, { t: "Granos cosecha previa", k: "kg_a", fmt: KG }, { t: "Granos cosecha actual", k: "kg_actual", fmt: KG },
          { t: "BCRA", k: "sit", fmt: (v, x) => x.bcra ? `sit. ${v ?? "sin deuda"}${x.sit_hace_12m ? " (era " + x.sit_hace_12m + ")" : ""}` : "sin consultar" }, { t: "Motivo probable", k: "motivo", x: 1 }], d.perdidos, { alto: 520, clic: x => fichaCliente(x.idcli) })));
      z.append(fila(card("Nuevos y recuperados más grandes", "", tabla([{ t: "Cliente", k: "nombre", x: 1, fmt: (v, x) => esc(v || "#" + x.idcli) }, { t: "Tipo", k: "estado" }, { t: "Plaza", k: "plaza" }, { t: "Compra A", k: "venta_a", fmt: M }, { t: "Granos previos", k: "kg_a", fmt: KG }], d.nuevos_top, { alto: 420, clic: x => fichaCliente(x.idcli) })),
        card("Retenidos que más bajaron", "Compran todavía, pero menos: es la pérdida que no se ve en la cantidad de clientes", tabla([{ t: "Cliente", k: "nombre", x: 1, fmt: (v, x) => esc(v || "#" + x.idcli) }, { t: "A", k: "venta_a", fmt: M }, { t: "B", k: "venta_b", fmt: M }, { t: "Var.", k: "delta", fmt: M, signo: 1 }, { t: "Granos A / B", k: "kg_a", fmt: (v, x) => `${KG(v)} / ${KG(x.kg_b)}` }], d.retenidos_caen, { alto: 420, clic: x => fichaCliente(x.idcli) }))));
      if (d.deudores && d.deudores.disponible) z.append(card("Clientes según su situación en la Central de Deudores", "Variación de la venta por situación BCRA y tipo de cliente",
        tabla([{ t: "Situación BCRA", k: "situacion" }, { t: "Tipo de cliente", k: "estado" }, { t: "Clientes", k: "clientes", fmt: N0 }, { t: "Var. de venta", k: "delta", fmt: M, signo: 1 }], d.deudores.filas)));
      else z.append(aviso("Todavía no se consultó la Central de Deudores: abrí <b>Central de Deudores (BCRA)</b> y tocá «Consultar»."));
    }) });

  // ================================================================ 4. PLAZAS, CLIMA Y SUELO (MAPA)
  const cargar = (src, css) => new Promise(ok => { if (css) { const l = document.createElement("link"); l.rel = "stylesheet"; l.href = src; l.onload = ok; l.onerror = ok; document.head.append(l); } else { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = ok; document.head.append(s); } });
  async function leaflet() { if (window.L) return true; await cargar("https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css", true); await cargar("https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"); return !!window.L; }
  UI.vista({ id: "campanas-plazas", grupo: GR, modulo: MOD, titulo: "Plazas, clima y suelo", sub: "Mapa de la región con la variación de la venta, la lluvia, la humedad del suelo y los granos recibidos por plaza", icono: "mapa", filtros: [],
    render: root => marco(root, async (z, d) => {
      const pl = d.plazas, ca = Object.fromEntries((d.contexto.clima_a || []).map(x => [x.plaza, x]));
      const capas = { var: ["Variación de la venta", x => x.var, P], anom_lluvia_a: ["Lluvia en la ventana vs normal", x => x.anom_lluvia_a, P], anom_lluvia_previa_a: ["Lluvia de los 90 días previos vs normal", x => x.anom_lluvia_previa_a, P],
        anom_suelo_a: ["Humedad del suelo vs normal", x => x.anom_suelo_a, P], suelo_hoy: ["Humedad del suelo hoy (m³/m³)", x => x.suelo_hoy, N3], granos_var: ["Granos recibidos de la cosecha previa", x => x.granos_var, P] };
      let capa = "var";
      const sel = el(`<select>${Object.entries(capas).map(([k, v]) => `<option value="${k}">${v[0]}</option>`).join("")}</select>`);
      const mapa = el(`<div style="height:520px;border-radius:10px;overflow:hidden;position:relative;z-index:0"></div>`);
      const c = card("Mapa de la región", "Círculo: tamaño = venta de la campaña A; color = capa elegida (verde sube / sobre lo normal, rojo baja / bajo lo normal). Mapa © OpenStreetMap; clima y suelo: Open-Meteo (ERA5).", mapa, { acc: " " });
      c.querySelector(".acc").append(sel); z.append(c);
      const ok = await leaflet();
      if (!ok) { mapa.replaceWith(aviso("No se pudo cargar el mapa (sin acceso a cdnjs.cloudflare.com). La tabla de abajo tiene los mismos datos.")); }
      else {
        const L = window.L, m = L.map(mapa, { scrollWheelZoom: false }), geo = await api("/api/campanas/mapa?" + qs());
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 12, attribution: "© OpenStreetMap" }).addTo(m);
        const grupo = L.layerGroup().addTo(m), pts = geo.plazas.filter(x => x.lat);
        const colr = v => v == null ? "#9aa3b2" : v >= 0.1 ? "#1a7f4b" : v >= 0 ? "#6cbf8f" : v > -0.1 ? "#e8a07a" : "#c0392b";
        const pintar = () => { grupo.clearLayers(); const mx = Math.max(...pts.map(x => x.venta_a || 0), 1);
          pts.forEach(x => { const [n, fn, fm] = capas[capa], v = fn(x), vv = capa === "suelo_hoy" ? (v == null ? null : v - 0.3) : v;
            L.circleMarker([x.lat, x.lon], { radius: 8 + 26 * Math.sqrt((x.venta_a || 0) / mx), color: "#fff", weight: 1.5, fillColor: colr(vv), fillOpacity: 0.85 })
              .bindPopup(`<b>${esc(x.plaza)}</b><br>Venta ${M(x.venta_a)} (B ${M(x.venta_b)}, ${P(x.var)})<br>Precio ${M(x.precio)} · cantidad ${M(x.cantidad)}<br>Clientes nuevos ${M(x.cli_nuevos)} · perdidos ${M(x.cli_perdidos)}<br>Lluvia ${N0(x.lluvia_a)} mm (${P(x.anom_lluvia_a)} vs normal) · previa ${P(x.anom_lluvia_previa_a)}<br>Suelo ${P(x.anom_suelo_a)} vs normal · hoy ${N3(x.suelo_hoy)} m³/m³<br>Granos cosecha previa ${KG(x.granos_kg_a)} (${P(x.granos_var)})<br><i>${n}: ${fm(v)}</i>`)
              .bindTooltip(`${x.plaza}: ${fm(v)}`, { permanent: true, direction: "top", offset: [0, -8], className: "t2" }).addTo(grupo); });
          if (pts.length) m.fitBounds(L.latLngBounds(pts.map(x => [x.lat, x.lon])).pad(0.25)); };
        sel.onchange = () => { capa = sel.value; pintar(); }; pintar();
      }
      z.append(card("Plazas", "Las plazas sin coordenadas (comercios, negocios especiales) no tienen clima propio",
        tabla([{ t: "Plaza", k: "plaza" }, { t: "Venta A", k: "venta_a", fmt: M }, { t: "Venta B", k: "venta_b", fmt: M }, { t: "Var.", k: "var", fmt: P, signo: 1 }, { t: "Precio", k: "precio", fmt: M, signo: 1 }, { t: "Cantidad", k: "cantidad", fmt: M, signo: 1 },
          { t: "Cli. perdidos", k: "cli_perdidos", fmt: M, signo: 1 }, { t: "Cli. nuevos", k: "cli_nuevos", fmt: M, signo: 1 }, { t: "Lluvia A vs normal", k: "anom_lluvia_a", fmt: P, signo: 1 }, { t: "Lluvia B vs normal", k: "anom_lluvia_b", fmt: P, signo: 1 },
          { t: "Lluvia previa A", k: "anom_lluvia_previa_a", fmt: P, signo: 1 }, { t: "Suelo A vs normal", k: "anom_suelo_a", fmt: P, signo: 1 }, { t: "Suelo B vs normal", k: "anom_suelo_b", fmt: P, signo: 1 },
          { t: "Granos previos", k: "granos_kg_a", fmt: KG }, { t: "Var. granos", k: "granos_var", fmt: P, signo: 1 }], pl, { alto: 520 })));
      z.append(card("¿Con qué se mueve la venta entre plazas?", "Correlación de rangos entre la variación de la venta de cada plaza y cada factor (plazas con más de 50 mil USD). Con pocas plazas, sólo marca una tendencia.",
        tabla([{ t: "Factor", k: "factor", x: 1 }, { t: "r", k: "r", fmt: N2, signo: 1 }, { t: "Plazas", k: "n" }], d.corr_plazas || [])));
    }) });

  // ================================================================ 5. COSECHA, MERCADOS Y MACRO
  UI.vista({ id: "campanas-contexto", grupo: GR, modulo: MOD, titulo: "Cosecha, mercados y macro", sub: "Granos recibidos y su secado, precios y relaciones insumo/grano, macroeconomía y correlaciones históricas", icono: "grafico", filtros: [],
    render: root => marco(root, async (z, d) => {
      const x = d.contexto, cs = x.cosecha, A = d.ventanas.A.campania, B = d.ventanas.B.campania;
      if (cs && cs.disponible) {
        const cult = [...new Set([...Object.keys(cs.a || {}), ...Object.keys(cs.b || {}), ...Object.keys(cs.actual || {})])];
        const fc = c => `${c.slice(0, 2)}/${c.slice(2)}`;
        z.append(card(`Cosecha que financia la campaña: ${fc(cs.previa_a)} contra ${fc(cs.previa_b)}`, `Granos recibidos en planta (tickets de Clarion, leído ${esc((cs.leido || "").slice(0, 16).replace("T", " "))}). Merma por secado = kilos de merma por humedad / kilos: cuánto hubo que secar.`,
          tabla([{ t: "Cultivo", k: "c" }, { t: "Kilos " + fc(cs.previa_a), k: "ka", fmt: KG }, { t: "Kilos " + fc(cs.previa_b), k: "kb", fmt: KG }, { t: "Var.", k: "v", fmt: P, signo: 1 },
            { t: "Productores", k: "pa", fmt: (v, r) => `${N0(v)} / ${N0(r.pb)}` }, { t: "Humedad media", k: "ha", fmt: (v, r) => `${N2(v)} % / ${N2(r.hb)} %` },
            { t: "Merma por secado", k: "ma", fmt: (v, r) => `${P0(v)} / ${P0(r.mb)}` }, { t: "Cosecha " + fc(cs.en_curso) + " (en curso)", k: "kc", fmt: KG }],
            cult.map(c => { const a = cs.a[c] || {}, b = cs.b[c] || {}, k = cs.actual[c] || {}; return { c, ka: a.kg, kb: b.kg, v: a.kg && b.kg ? a.kg / b.kg - 1 : null, pa: a.productores, pb: b.productores, ha: a.humedad, hb: b.humedad, ma: a.merma_secado, mb: b.merma_secado, kc: k.kg }; }))));
      } else z.append(aviso("Faltan los granos recibidos: tocá «Releer Clarion» en Central de Deudores (necesita la VPN)."));
      const ma = x.mercados_a.precios, mb = x.mercados_b.precios;
      const filasM = [["wb_soja", "Soja (USD/t)"], ["wb_maiz", "Maíz (USD/t)"], ["wb_trigo", "Trigo (USD/t)"], ["wb_urea", "Urea (USD/t)"], ["wb_dap", "DAP (USD/t)"], ["wb_brent", "Petróleo Brent (USD/bbl)"]].map(([k, n]) => ({ n, a: ma[k], b: mb[k], v: ma[k] && mb[k] ? ma[k] / mb[k] - 1 : null }));
      const ra = x.mercados_a.relaciones, rb = x.mercados_b.relaciones, pa = x.precios_desab_a, pb = x.precios_desab_b;
      filasM.push({ n: "t de maíz por t de urea", a: ra.urea_maiz, b: rb.urea_maiz, v: ra.urea_maiz && rb.urea_maiz ? ra.urea_maiz / rb.urea_maiz - 1 : null, inv: 1 });
      filasM.push({ n: "t de soja por t de DAP", a: ra.dap_soja, b: rb.dap_soja, v: ra.dap_soja && rb.dap_soja ? ra.dap_soja / rb.dap_soja - 1 : null, inv: 1 });
      if (pa.bolsa_maiz && ma.wb_maiz) filasM.push({ n: "Bolsa de maíz DESAB en t de maíz", a: pa.bolsa_maiz / ma.wb_maiz, b: pb.bolsa_maiz && mb.wb_maiz ? pb.bolsa_maiz / mb.wb_maiz : null, inv: 1 });
      filasM.push({ n: "Precio DESAB: bolsa de maíz (USD)", a: pa.bolsa_maiz, b: pb.bolsa_maiz }, { n: "Precio DESAB: glifosato (USD por unidad)", a: pa.glifosato, b: pb.glifosato }, { n: "Precio DESAB: urea (USD por unidad)", a: pa.urea, b: pb.urea }, { n: "Precio DESAB: gasoil (USD/l)", a: pa.gasoil, b: pb.gasoil });
      filasM.forEach(r => { if (r.v == null && r.a && r.b) r.v = r.a / r.b - 1; });
      z.append(card("Mercados en la ventana de cada campaña", "Promedio mensual del Banco Mundial en los meses de la ventana. En las relaciones insumo/grano, menos es mejor para el productor.",
        tabla([{ t: "Variable", k: "n", x: 1 }, { t: A, k: "a", fmt: N2 }, { t: B, k: "b", fmt: N2 }, { t: "Var.", k: "v", fmt: P }], filasM)));
      const mac = x.macro_a.map((r, i) => ({ ...r, b: (x.macro_b[i] || {}).valor }));
      z.append(card("Macroeconomía en la ventana de cada campaña", "Promedio de los meses de la ventana (si un dato mensual todavía no se publicó, se usa el último). Fuentes: BCRA, INDEC, ArgentinaDatos.",
        tabla([{ t: "Variable", k: "nombre", x: 1 }, { t: "Unidad", k: "unidad" }, { t: A, k: "valor", fmt: N2 }, { t: B, k: "b", fmt: N2 }, { t: "Var.", k: "valor", fmt: (v, r) => v != null && r.b ? P(v / r.b - 1) : "–" }], mac)));
      const ir = el("<div><div class='cargando'>Calculando correlaciones…</div></div>");
      z.append(card("Interrelaciones históricas de la venta", "Variación interanual de la venta trimestral contra cada factor, con el rezago (0 a 3 meses) de mayor correlación. Usa el rubro y la plaza elegidos.", ir));
      try { const r = await api(`/api/campanas/interrelaciones?${E.rubro ? "rubro=" + E.rubro + "&" : ""}${E.plaza ? "plaza=" + encodeURIComponent(E.plaza) : ""}`);
        ir.innerHTML = ""; ir.append(tabla([{ t: "Factor", k: "factor", x: 1 }, { t: "Correlación", k: "r", fmt: N2, signo: 1 }, { t: "Rezago (meses)", k: "rezago" }, { t: "Meses", k: "n" }, { t: "¿Significativa?", k: "signif", fmt: v => v ? "sí" : "no" }], r.filas), nota(esc(r.metodo)));
      } catch (e) { ir.innerHTML = esc(e.message); }
    }) });

  // ================================================================ 6. CENTRAL DE DEUDORES
  UI.vista({ id: "campanas-deudores", grupo: GR, modulo: MOD, titulo: "Central de Deudores (BCRA)", sub: "Situación de los clientes en el sistema financiero, cheques rechazados y evolución de 24 meses", icono: "escudo", filtros: [],
    render: async root => {
      root.innerHTML = "";
      const z = el("<div></div>"); root.append(z);
      const pintar = async () => {
        z.innerHTML = "";
        const r = await api("/api/campanas/deudores"), e = r.estado || {}, o = await opciones();
        z.insertAdjacentHTML("beforeend", kpis([{ l: "Clientes consultados", v: N0(r.consultados), s: r.ultima ? "último " + esc(r.ultima.slice(0, 10)) : "nunca" },
          { l: "Empeoraron en 12 meses", v: N0(r.empeoraron_12m), tono: r.empeoraron_12m ? "neg" : "" }, { l: "Con cheques rechazados", v: N0(r.con_cheques_rechazados), s: N0(r.con_cheques_impagos) + " con cheques impagos" },
          { l: "En proceso judicial", v: N0(r.en_proceso_judicial) }]));
        const acc = el(`<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center"></div>`);
        if (UI.puede(MOD, "C")) {
          const b1 = el(`<button class="btn chico">Consultar la Central de Deudores</button>`), b2 = el(`<button class="btn chico">Releer Clarion (clientes y granos)</button>`);
          b1.onclick = async () => { try { await api("/api/campanas/deudores", { method: "POST", body: JSON.stringify({ n: 600 }) }); toast("Consulta iniciada: corre en segundo plano"); setTimeout(pintar, 1500); } catch (x) { toast(x.message); } };
          b2.onclick = async () => { b2.disabled = true; try { const x = await api("/api/campanas/clarion", { method: "POST" }); toast(`Clarion: ${x.clientes} clientes, ${x.granos_filas} filas de granos`); OPC = null; Object.keys(cache).forEach(k => delete cache[k]); } catch (x) { toast(x.message); } b2.disabled = false; };
          acc.append(b1, b2);
        }
        acc.append(el(`<span class="t2">${e.corriendo ? `Consultando: ${e.hechos} de ${e.total} (errores ${e.errores})…` : e.fin ? `Última corrida terminó ${esc(e.fin.slice(0, 16).replace("T", " "))}` : ""} · Clarion leído ${esc(((o.clarion || {}).leido || "nunca").slice(0, 16).replace("T", " "))}</span>`));
        z.append(card("Consulta", "API pública del BCRA (Central de Deudores v1.0): se consultan los 600 clientes de mayor compra de los últimos tres años y todos los que compraron más de 10 mil USD; se refresca cada 30 días. El CUIT no sale de la plataforma salvo hacia el BCRA.", acc));
        z.append(card("Clientes por situación", "1 normal · 2 riesgo bajo · 3 riesgo medio · 4 riesgo alto · 5 irrecuperable · 6 irrecuperable por disposición técnica. Monto en miles de $.",
          tabla([{ t: "Situación", k: "situacion" }, { t: "Descripción", k: "nombre" }, { t: "Clientes", k: "clientes", fmt: N0 }, { t: "Deuda (miles de $)", k: "monto_miles", fmt: N0 }], r.distribucion || [])));
        if (e.corriendo) setTimeout(() => { if (document.body.contains(z)) pintar(); }, 8000);
      };
      try { await pintar(); } catch (x) { z.append(aviso(esc(x.message))); }
    } });

  // ================================================================ 7. AGENTE DE VENTAS
  UI.vista({ id: "campanas-agente", grupo: GR, modulo: MOD, titulo: "Agente de ventas", sub: "Preguntale por qué cambió la venta: usa los mismos cálculos de estas pantallas, el clima, los granos, la macro y el BCRA", icono: "chispa", filtros: [],
    render: async root => {
      root.innerHTML = ""; await opciones();
      barra(root, () => toast("Filtros aplicados: el agente los usa en la próxima pregunta"));
      const st = await api("/api/campanas/agente"), hist = [];
      const z = el("<div></div>"); root.append(z);
      if (!st.credencial) {
        const cfg = el(`<div><p>Para que el agente funcione hace falta la clave de la API de Anthropic de DESAB (la misma que usan los agentes por puesto). La carga un administrador; queda guardada en la plataforma y no se muestra nunca.</p>
          <input type="password" id="ak" placeholder="Clave de la API" style="width:380px"> <button class="btn chico" id="ag">Guardar clave</button></div>`);
        cfg.querySelector("#ag").onclick = async () => { try { await api("/api/campanas/credencial", { method: "POST", body: JSON.stringify({ clave: cfg.querySelector("#ak").value }) }); toast("Clave guardada"); UI.rutear && UI.rutear(); } catch (x) { toast(x.message); } };
        z.append(card("Configurar el agente", "Sólo usuarios con permiso de administrar usuarios", cfg));
      }
      const chat = el(`<div style="display:flex;flex-direction:column;gap:10px"></div>`);
      const ej = ["¿Por qué cae la venta de semillas en la gruesa a la fecha?", "¿Los clientes perdidos se fueron por crédito, por clima o a la competencia?", "¿Qué plazas explican la caída y cómo estuvo la humedad del suelo ahí?", "¿Cuánto de la variación es precio y cuánto cantidad, por rubro?"];
      const entrada = el(`<div><textarea rows="3" style="width:100%" placeholder="Escribí tu pregunta…"></textarea><div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px">${ej.map(t => `<button class="btn chico" data-e="${esc(t)}">${esc(t)}</button>`).join("")}<span style="flex:1"></span><button class="btn" data-a="env">Preguntar</button></div></div>`);
      const ta = entrada.querySelector("textarea");
      entrada.querySelectorAll("[data-e]").forEach(b => b.onclick = () => { ta.value = b.dataset.e; });
      const burbuja = (rol, html) => chat.append(el(`<div class="card" style="padding:10px 14px;${rol === "user" ? "background:var(--surface-2,rgba(0,0,0,.03))" : ""}"><div class="t2">${rol === "user" ? "Vos" : "Agente de ventas · " + esc(st.modelo || "")}</div><div style="line-height:1.55">${html}</div></div>`));
      const md = t => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/^### (.*)$/gm, "<h4>$1</h4>").replace(/^## (.*)$/gm, "<h3>$1</h3>").replace(/^- (.*)$/gm, "• $1").replace(/\n/g, "<br>");
      entrada.querySelector('[data-a="env"]').onclick = async () => {
        const q = ta.value.trim(); if (!q) return; ta.value = ""; burbuja("user", esc(q));
        const esp = el(`<div class="cargando">El agente está analizando (puede tardar uno o dos minutos)…</div>`); chat.append(esp);
        try { const r = await api("/api/campanas/agente", { method: "POST", body: JSON.stringify({ pregunta: q, filtros: { ...E }, historial: hist }) });
          esp.remove(); burbuja("assistant", md(r.respuesta || "(sin respuesta)") + (r.pasos && r.pasos.length ? `<div class="t2" style="margin-top:6px">Consultó: ${r.pasos.map(p => esc(p.herramienta)).join(", ")} · ${N0(r.uso.entrada)} + ${N0(r.uso.salida)} tokens</div>` : ""));
          hist.push({ rol: "user", texto: q }, { rol: "assistant", texto: r.respuesta || "" });
        } catch (x) { esp.remove(); burbuja("assistant", "No se pudo responder: " + esc(x.message)); }
      };
      z.append(card("Conversación", "El agente ve números de cliente, razón social y resultados agregados; no ve CUIT. Siempre dice qué meses compara.", el("<div></div>")));
      z.lastChild.querySelector(".cuerpo").append(chat, entrada);
    } });
})();
