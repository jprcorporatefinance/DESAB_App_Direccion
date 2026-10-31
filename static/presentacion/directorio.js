/* DESAB · Reunión de Dirección. Presentación sistemática conectada a la plataforma: cada número se lee en vivo de la app
   (los mismos datos del ERP que usan las pantallas), cada gráfico tiene ayuda y apertura (drill down) y cada lámina abre la
   pantalla de la app que la respalda; desde la app se vuelve a la misma lámina. Nada es de prueba: si una fuente no responde,
   la lámina lo dice en vez de inventar. */
"use strict";
(function () {
  // ======================================================================== utilidades
  const $ = s => document.querySelector(s);
  const el = h => { const t = document.createElement("template"); t.innerHTML = h.trim(); return t.content.firstElementChild; };
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const nf = (x, d = 0) => x == null || !isFinite(x) ? "–" : Number(x).toLocaleString("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d });
  const M = (x, d = 1) => x == null || !isFinite(x) ? "–" : nf(x, d) + " M";          // millones de USD (la serie ya viene en M)
  const Mu = (x, d = 1) => x == null || !isFinite(x) ? "–" : nf(x / 1e6, d) + " M";   // USD → M
  const P = (x, d = 1) => x == null || !isFinite(x) ? "–" : nf(x * 100, d) + " %";
  const pp = (x, d = 1) => x == null || !isFinite(x) ? "–" : (x >= 0 ? "+" : "") + nf(x * 100, d) + " pp";
  const sg = (x, d = 1) => x == null || !isFinite(x) ? "–" : (x >= 0 ? "+" : "") + nf(x, d);
  const EJ = e => "EJ" + String(e).slice(2);
  const mes = ym => { const [a, m] = String(ym).split("-"); return ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"][+m - 1] + "-" + a.slice(2); };
  const sum = a => (a || []).reduce((x, y) => x + (y || 0), 0);
  async function api(p) {
    const r = await fetch(p, { credentials: "same-origin" });
    if (!r.ok) throw new Error(`${p}: ${r.status}`);
    return r.json();
  }
  const tip = (t, d, f) => `<span class="tipi" data-t="${esc(t)}" data-d="${esc(d)}" data-f="${esc(f || "")}">${esc(t)}</span>`;
  // ayuda flotante de los términos
  document.addEventListener("mouseover", e => {
    const x = e.target.closest(".tipi"), a = $("#ayuda");
    if (!x) { a.style.display = "none"; return; }
    a.innerHTML = `<b>${esc(x.dataset.t)}</b>${esc(x.dataset.d)}${x.dataset.f ? `<div class="f">${esc(x.dataset.f)}</div>` : ""}`;
    a.style.display = "block";
    const r = x.getBoundingClientRect();
    a.style.left = Math.min(innerWidth - 360, r.left) + "px"; a.style.top = (r.bottom + 8) + "px";
  });

  // ======================================================================== gráficos (ECharts, colores del tema)
  const vivos = new Set();
  const C = () => ({ s1: css("--s1"), s2: css("--s2"), s3: css("--s3"), s4: css("--s4"), s5: css("--s5"), s6: css("--s6"), s7: css("--s7"), s8: css("--s8"),
    pos: css("--pos"), neg: css("--neg"), text: css("--text"), t2: css("--text-2"), mut: css("--muted"), line: css("--line"), sur: css("--surface"), acc: css("--accent") });
  function graf(div, opt) {
    const c = C();
    const ch = echarts.init(div, null, { renderer: "canvas" });
    const base = {
      textStyle: { fontFamily: "Inter, system-ui, sans-serif", color: c.t2 }, animationDuration: 700,
      grid: { left: 56, right: 24, top: 40, bottom: 36, containLabel: true },
      tooltip: { trigger: "axis", backgroundColor: c.sur, borderColor: c.line, textStyle: { color: c.text, fontSize: 12.5 }, extraCssText: "box-shadow:0 8px 24px rgba(0,0,0,.15);border-radius:10px;max-width:360px;white-space:normal" },
      legend: { top: 0, textStyle: { color: c.t2 }, itemGap: 16 },
    };
    const ax = a => a && [].concat(a).map(x => ({ axisLine: { lineStyle: { color: c.line } }, axisLabel: { color: c.t2 }, splitLine: { lineStyle: { color: c.line } }, ...x }));
    ch.setOption({ ...base, ...opt, xAxis: ax(opt.xAxis), yAxis: ax(opt.yAxis), tooltip: { ...base.tooltip, ...(opt.tooltip || {}) }, grid: { ...base.grid, ...(opt.grid || {}) }, legend: opt.legend === false ? { show: false } : { ...base.legend, ...(opt.legend || {}) } });
    vivos.add(ch);
    return ch;
  }
  addEventListener("resize", () => vivos.forEach(c => c.resize()));
  const fila = (n, color, v) => `<div style="display:flex;justify-content:space-between;gap:14px"><span><i style="display:inline-block;width:9px;height:9px;border-radius:3px;background:${color};margin-right:6px"></i>${esc(n)}</span><b>${v}</b></div>`;
  /* cascada: pasos [{n, v, total?, nota?}] */
  function cascada(div, pasos, { unidad = M, alClic, titulo } = {}) {
    const c = C(), base = [], val = [], extra = [];
    let acc = 0;
    pasos.forEach(p => {
      if (p.total) { base.push(0); val.push(p.v); extra.push(null); acc = p.v; return; }
      const a = acc, b = acc + p.v; acc = b;
      if (a >= 0 && b >= 0) { base.push(Math.min(a, b)); val.push(Math.abs(p.v)); extra.push(null); }
      else if (a <= 0 && b <= 0) { base.push(Math.max(a, b)); val.push(-Math.abs(p.v)); extra.push(null); }
      else { base.push(0); val.push(Math.max(a, b)); extra.push(Math.min(a, b)); }     // cruza el cero: una parte arriba y otra abajo
    });
    const color = i => pasos[i].total ? (pasos[i].v >= 0 ? c.s1 : c.s8) : (pasos[i].v >= 0 ? c.pos : c.neg);
    const etq = i => pasos[i].total ? nf(pasos[i].v, Math.abs(pasos[i].v) < 10 ? 2 : 1) : sg(pasos[i].v, Math.abs(pasos[i].v) < 10 ? 2 : 1);
    return graf(div, {
      tooltip: { trigger: "item", formatter: q => { const p = pasos[q.dataIndex]; return `<b>${esc(p.nombre || p.n)}</b><br>${p.total ? "Total" : (p.v >= 0 ? "Suma" : "Resta")}: <b>${unidad(p.v)}</b>${p.nota ? `<div style="margin-top:6px;color:${c.t2}">${esc(p.nota)}</div>` : ""}${alClic ? `<div style="margin-top:6px;color:${c.acc}">Tocá para abrir</div>` : ""}`; } },
      legend: false, grid: { bottom: 70, top: titulo ? 36 : 26 }, title: titulo ? { text: titulo, textStyle: { fontSize: 13, color: c.t2 } } : undefined,
      xAxis: { type: "category", data: pasos.map(p => p.n), axisLabel: { interval: 0, rotate: pasos.length > 6 ? 28 : 0, width: 120, overflow: "truncate", fontSize: 11.5 } },
      yAxis: { type: "value", axisLabel: { formatter: v => nf(v, Math.abs(v) < 10 ? 1 : 0) } },
      series: [
        { type: "bar", stack: "w", data: base, itemStyle: { color: "transparent" }, emphasis: { disabled: true }, tooltip: { show: false }, silent: true },
        { type: "bar", stack: "w", barMaxWidth: 70, data: val.map((v, i) => ({ value: v, itemStyle: { color: color(i), borderRadius: 4 }, label: { position: v < 0 && extra[i] == null ? "bottom" : "top" } })),
          label: { show: true, formatter: q => etq(q.dataIndex), color: c.text, fontSize: 11.5, fontWeight: 650 } },
        { type: "bar", stack: "w", barMaxWidth: 70, data: extra.map((v, i) => v == null ? null : ({ value: v, itemStyle: { color: color(i), borderRadius: 4 } })), label: { show: false } },
      ],
    }).on("click", q => alClic && alClic(q.dataIndex));
  }

  // ======================================================================== datos (todos de la plataforma)
  const D = {};
  const FUENTES = { serie: "/api/rentabilidad/serie", dir: "/api/direccion", causas: "/api/causas/arbol", eq: "/api/equilibrio/tablero",
    ppto: "/api/organizacion/ppto/arbol", sup: "/api/organizacion/ppto/supuestos", granos: "/api/granos/mercado", apv: "/api/valuacion/apv", plz: "/api/rentabilidad/plazas" };
  async function cargar() {
    await Promise.all(Object.entries(FUENTES).map(async ([k, u]) => { try { D[k] = await api(u); } catch (e) { D[k] = null; D["_err_" + k] = e.message; } }));
    const F = (D.serie && D.serie.filas) || [];
    D.F = F; D.H = F.filter(f => f.roic != null);          // ejercicios con ROIC y WACC (EJ13 en adelante)
    D.u = F[F.length - 1] || {};
    const apv = D.apv && D.apv.res;
    D.plan = apv ? apv.plan.yrs : []; D.igual = apv ? apv.igual.yrs : [];
  }
  const falta = (k, txt) => `<div class="aviso">${esc(txt || "Esta fuente de la plataforma no respondió")}${D["_err_" + k] ? ` (${esc(D["_err_" + k])})` : ""}. La lámina no muestra datos inventados: abrí la pantalla en la app.</div>`;
  const ejUlt = () => D.u.ej || 2026;

  // ======================================================================== ida y vuelta con la app
  function irApp(vista, txt) {
    return `<a class="bt" data-app="${vista}" href="/#/${vista}">${esc(txt || "Ver en la plataforma")} ↗</a>`;
  }
  document.addEventListener("click", e => {
    const a = e.target.closest("[data-app]");
    if (!a) return;
    try { sessionStorage.setItem("desab_volver_presentacion", JSON.stringify({ url: location.pathname + "#" + LAM[idx].id, titulo: LAM[idx].titulo })); } catch (_) { }
  });

  // ======================================================================== drill down (ventana con migas)
  const pila = [];
  function abrirDrill(nivel) { pila.length = 0; pila.push(nivel); $("#drill").classList.add("on"); pintarDrill(); }
  function bajar(nivel) { pila.push(nivel); pintarDrill(); }
  async function pintarDrill() {
    const n = pila[pila.length - 1], cu = $("#dcuerpo");
    $("#dmigas").innerHTML = pila.map((p, i) => i < pila.length - 1 ? `<a data-i="${i}">${esc(p.titulo)}</a><span>›</span>` : `<b>${esc(p.titulo)}</b>`).join("");
    $("#dmigas").querySelectorAll("a").forEach(a => a.onclick = () => { pila.length = +a.dataset.i + 1; pintarDrill(); });
    vivosDrill.forEach(c => c.dispose()); vivosDrill.clear();
    cu.innerHTML = '<div class="cargando">Abriendo…</div>';
    try { cu.innerHTML = ""; await n.pintar(cu); } catch (e) { cu.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; }
    requestAnimationFrame(() => vivosDrill.forEach(c => c.resize()));     // que tome el ancho real de la ventana
  }
  const vivosDrill = new Set();
  const grafD = (div, opt) => { const ch = graf(div, opt); vivosDrill.add(ch); vivos.delete(ch); return ch; };
  $("#dcerrar").onclick = () => $("#drill").classList.remove("on");
  $("#drill").onclick = e => { if (e.target.id === "drill") $("#drill").classList.remove("on"); };

  /* el explorador de la plataforma: grupo de centros de costo → centro → cuenta → operaciones del ERP */
  const ESTRUCTURA = "Sueldos y cargas|Gastos fijos|Gastos semifijos y no recurrentes|Gastos variables|Amortizaciones";
  function nivelExplorador(s) {
    return { titulo: s.titulo, pintar: async cu => {
      const q = o => Object.entries({ grupos: o.grupos || ESTRUCTURA, fuente: "real", desde: o.desde, hasta: o.hasta, gcc: o.gcc, entidad: o.entidad, cuenta: o.cuenta, rubro: o.rubro })
        .filter(([, v]) => v != null && v !== "").map(([k, v]) => k + "=" + encodeURIComponent(v)).join("&");
      if (s.nivel === "operaciones") {
        const r = await api("/api/drill/operaciones?" + q(s));
        cu.append(el(`<p class="mut">${esc(r.n)} ${r.tipo === "facturas" ? "facturas" : "renglones contables"} leídos del ERP · total <b>${Mu(r.total, 2)}</b>${r.limite ? " (los más grandes)" : ""}</p>`));
        if (r.aviso) { cu.append(el(`<div class="aviso">${esc(r.aviso)}</div>`)); return; }
        const fs = (r.filas || r.items || []).slice(0, 60);
        const cols = fs.length ? Object.keys(fs[0]).filter(k => !/^_|^id$/.test(k)).slice(0, 7) : [];
        cu.append(el(`<div style="overflow:auto"><table class="t"><thead><tr>${cols.map(k => `<th>${esc(k)}</th>`).join("")}</tr></thead><tbody>${fs.map(x => `<tr>${cols.map(k => `<td class="${typeof x[k] === "number" ? "n" : ""}">${typeof x[k] === "number" ? nf(x[k], Math.abs(x[k]) < 100 ? 2 : 0) : esc(x[k])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`));
        return;
      }
      const r = await api("/api/drill/nivel?" + q(s));
      cu.append(el(`<p class="mut">Real ${mes(s.desde)} a ${mes(s.hasta)} · total <b>${Mu(r.total, 2)}</b> · ${P(Math.abs(r.pct_total || 0))} de la venta. Tocá una barra para abrirla.</p>`));
      const it = r.items.slice().sort((a, b) => a.v - b.v);
      const g = el(`<div class="graf" style="height:${Math.min(820, 60 + it.length * 28)}px"></div>`); cu.append(g);
      const c = C();
      const ch = grafD(g, { legend: false, grid: { left: 10, right: 90, top: 10, bottom: 10 },
        tooltip: { trigger: "item", formatter: q => { const x = it[q.dataIndex]; return `<b>${esc(x.n)}</b><br>${Mu(x.v, 2)} · ${P(Math.abs(x.pct || 0), 2)} de la venta${(x.partes || []).length ? "<br>" + x.partes.slice().sort((a, b) => Math.abs(b.v) - Math.abs(a.v)).slice(0, 4).map(p => fila(p.n, c.s5, Mu(p.v, 2))).join("") : ""}`; } },
        xAxis: { type: "value", axisLabel: { formatter: v => nf(v / 1e6, 1) } }, yAxis: { type: "category", data: it.map(x => x.n.length > 44 ? x.n.slice(0, 43) + "…" : x.n), axisLabel: { fontSize: 11.5 } },
        series: [{ type: "bar", data: it.map(x => ({ value: x.v, itemStyle: { color: x.v >= 0 ? c.pos : c.neg, borderRadius: 4 } })), label: { show: true, position: "right", formatter: q => Mu(q.value, 2), fontSize: 11, color: c.t2 } }] });
      ch.on("click", q => {
        const x = it[q.dataIndex], nx = { ...s, titulo: x.n };
        if (x.abre === "entidad") Object.assign(nx, { nivel: "entidad", gcc: x.clave });
        else if (x.abre === "clave") Object.assign(nx, { nivel: "clave", entidad: x.clave });
        else Object.assign(nx, { nivel: "operaciones", cuenta: x.cuenta || null, rubro: x.cuenta ? null : (x.rubro || x.n) });
        bajar(nivelExplorador(nx));
      });
    } };
  }
  const ejMeses = ej => [`${ej - 1}-07`, `${ej}-06`];

  // ======================================================================== láminas
  const PARTES = [
    { n: 1, t: "Las variables", d: "Qué medimos y por qué: del árbol de valor a cada indicador", c: "--s1" },
    { n: 2, t: "El diagnóstico", d: "Qué pasó en 14 ejercicios y por qué", c: "--s8" },
    { n: 3, t: "Por dentro", d: "Plazas, estructura y negocios: dónde se gana y dónde se pierde", c: "--s5" },
    { n: 4, t: "El plan", d: "Del EVA de hoy al del plan: presupuesto, supuestos y caja", c: "--s3" },
    { n: 5, t: "El control", d: "Cómo se gobierna: tablero, cierre y la plataforma", c: "--s7" },
  ];
  const LAM = [];
  const L = (parte, id, titulo, render) => LAM.push({ parte, id, titulo, render });
  const lam = (sup, h1, bajada) => `<div class="sup">${esc(sup)}</div><h1>${h1}</h1>${bajada ? `<p class="bajada">${bajada}</p>` : ""}`;
  const concepto = (txt, formula, ejemplo) => `<div class="concepto">${txt}${formula ? `<div class="formula"><b>Fórmula</b>${formula}</div>` : ""}${ejemplo ? `<div class="ejemplo"><b class="lbl">Ejemplo con DESAB</b>${ejemplo}</div>` : ""}</div>`;
  const kpi = (l, v, s, c = "--s1", ir) => `<div class="k${ir ? " clic" : ""}" style="--c:var(${c})" ${ir ? `data-ir="${ir}"` : ""}><div class="l">${l}</div><div class="v">${v}</div><div class="s">${s || ""}</div></div>`;
  const planX = () => D.plan.map(y => EJ(ejUlt() + y.t));
  const ejsH = () => D.H.map(f => EJ(f.ej));

  // ---------------------------------------------------------------- 0. portada y mapa
  L(0, "portada", "Portada", r => {
    const u = D.u;
    r.append(el(`<div class="portada"><div class="sup" style="color:#9cc3ff">Reunión de Dirección · ${new Date().toLocaleDateString("es-AR", { day: "numeric", month: "long", year: "numeric" })}</div>
      <h1>Cómo crea valor DESAB<br>y qué decidimos hoy</h1>
      <p class="bajada">Todo lo que sigue sale en vivo de la plataforma de gestión, que lee el ERP de DESAB. Cada gráfico se abre hasta la operación que lo forma y cada lámina tiene su pantalla en la app.</p>
      <div class="kp" style="margin-top:26px">
        ${kpi("Venta " + EJ(u.ej), M(u.ventas), "insumos " + M(u.ventas_insumos) + " · granos " + M(u.ventas_granos), "--s5")}
        ${kpi("ROIC", P(u.roic), "rinde el capital invertido", "--s4")}
        ${kpi("WACC", P(u.wacc), "lo que cuesta ese capital", "--s6")}
        ${kpi("EVA", M(u.eva, 2), "valor creado (o destruido) en el año", "--s8")}
        ${kpi("Capital invertido", M(u.K), "deudores + stock + bienes de uso − proveedores sin costo", "--s7")}</div>
      <div class="mut" style="color:rgba(255,255,255,.7);font-size:12.5px">Foto del ERP: ${esc((D.dir && D.dir.foto || "").replace("T", " ").slice(0, 16))} · último mes cerrado ${D.dir ? mes(D.dir.mes) : "–"}</div></div>`));
  });
  L(0, "mapa", "El recorrido", r => {
    r.append(el(`<div>${lam("El recorrido", "Cinco pasos, en este orden", "Primero acordamos qué medir; después miramos qué pasó y por qué; bajamos a cada plaza y negocio; armamos el plan y cerramos con cómo se controla. Tocá un paso para ir.")}</div>`));
    const m = el(`<div class="mapa">${PARTES.map(p => `<div class="paso" data-parte="${p.n}"><div class="num" style="background:var(${p.c})">${p.n}</div><b>${esc(p.t)}</b><div class="t2">${esc(p.d)}</div><div class="mut" style="font-size:12px;margin-top:8px">${LAM.filter(l => l.parte === p.n).length} láminas</div></div>`).join("")}</div>`);
    m.querySelectorAll(".paso").forEach(p => p.onclick = () => ir(LAM.findIndex(l => l.parte === +p.dataset.parte)));
    r.append(m);
    r.append(el(`<div class="tj" style="margin-top:18px"><h3>Cómo se usa</h3><div class="t2">Flechas ← → o los botones para avanzar. Pasá el cursor por un término subrayado para ver su definición y fórmula, y por cualquier punto de un gráfico para ver su composición. Hacé clic en una barra, burbuja o nodo para abrirlo. «Ver en la plataforma» abre la pantalla de la app; desde ahí, «Volver a la presentación» te trae a esta misma lámina.</div></div>`));
  });

  // ---------------------------------------------------------------- 1. las variables
  L(1, "arbol", "El árbol de valor", r => {
    const u = D.u;
    r.append(el(`<div>${lam("1 · Las variables", "Una sola pregunta: ¿el negocio rinde más de lo que cuesta su capital?", `El ${tip("EVA", "Valor económico agregado: la ganancia operativa después de pagar a todo el capital que usa el negocio, también al del dueño.", "EVA = NOPAT − WACC × capital invertido (+ subsidio de proveedores)")} responde esa pregunta en un número. Todo lo demás son las ramas que lo explican. Tocá un nodo para ir a su lámina.`)}</div>`));
    const g = el(`<div class="tj"><div class="graf alto"></div></div>`); r.append(g);
    const c = C(), n = (name, val, ir, color, children) => ({ name, value: val, ir, children, itemStyle: { color, borderColor: color }, label: { backgroundColor: c.sur, borderColor: color, borderWidth: 1.5, borderRadius: 8, padding: [6, 9], formatter: `{a|${name}}\n{b|${val}}`, rich: { a: { fontSize: 12, color: c.t2 }, b: { fontSize: 14, fontWeight: 800, color: c.text, lineHeight: 20 } } } });
    const data = n("EVA " + EJ(u.ej), M(u.eva, 2), "eva", c.s8, [
      n("NOPAT", M(u.nopat, 2), "margen", c.s3, [
        n("Venta", M(u.ventas), "ventas", c.s5, [n("Insumos", M(u.ventas_insumos), "ventas", c.s5), n("Granos", M(u.ventas_granos), "ventas", c.s5)]),
        n("Margen + servicios", M((u.rep_musd || {})["Margen insumos a reposición"] + (u.rep_musd || {})["Margen granos"] + u.servicios_y_bonif), "margen", c.s3),
        n("Estructura", M(-u.gastos_estructura), "margen", c.s2),
        n("Rentas de la macro", M(sum(Object.values(u.norep_musd || {})), 2), "historia", c.s4)]),
      n("Cargo por el capital", M(-u.cargo, 2), "wacc", c.s7, [
        n("WACC", P(u.wacc), "wacc", c.s6, [n("Proveedores", P(u.w_prov, 0) + " del capital", "wacc", c.s6), n("Bancos", P(u.w_banco, 0), "wacc", c.s6), n("Patrimonio", P(u.w_eq, 0), "wacc", c.s6)]),
        n("Capital invertido", M(u.K), "capital", c.s7, [n("Días de cobro", nf(u.dias.cobro, 0) + " días", "capital", c.s7), n("Días de stock", nf(u.dias.stock, 0) + " días", "capital", c.s7)])]),
      n("Subsidio de proveedores", "+" + M(u.subsidio, 2), "wacc", c.s4)]);
    graf(g.firstChild, { tooltip: { trigger: "item", formatter: q => `<b>${esc(q.name)}</b>: ${esc(q.value)}<br><span style="color:${c.acc}">Tocá para ir a la lámina</span>` }, legend: false,
      series: [{ type: "tree", data: [data], orient: "LR", left: "9%", right: "16%", top: "4%", bottom: "4%", symbolSize: 10, initialTreeDepth: 3, expandAndCollapse: true,
        lineStyle: { color: c.line, width: 1.6, curveness: .5 }, label: { position: "left", verticalAlign: "middle", align: "right" }, leaves: { label: { position: "right", align: "left" } }, animationDurationUpdate: 600 }] })
      .on("click", q => { if (q.data && q.data.ir && (!q.data.children || q.event.event.detail > 1 || q.data.children.length === 0)) irId(q.data.ir); });
    r.append(el(`<div class="nota-pie">Un clic en un nodo con ramas las abre o cierra; doble clic (o clic en una hoja) va a su lámina. Valores del ${EJ(u.ej)} en millones de USD.</div>`));
  });

  L(1, "ventas", "Venta", r => {
    const u = D.u, F = D.F.filter(f => f.ej >= 2013);
    r.append(el(`<div>${lam("1 · Las variables · Venta", "La venta: tamaño del negocio, no su valor", "Vender más sólo crea valor si cada dólar vendido deja margen después de pagar la estructura y el capital que inmoviliza (crédito al cliente y stock). Por eso la venta es el punto de partida, no la meta.")}</div>`));
    const w = el(`<div class="g2"><div class="tj">${concepto(`<p>Facturación neta del ejercicio en USD, separada en <b>insumos</b> (fitosanitarios, fertilizantes, semillas, varios y combustibles) y <b>granos</b> (acopio y canje).</p><p>La línea punteada es el plan de la consultoría a cinco años; la gris, lo que pasa si nada cambia (misma venta, mismo margen).</p>`,
      `Venta = Σ precio × cantidad, en USD al cambio de cada factura`,
      `En el ${EJ(u.ej)} DESAB vendió <b>${M(u.ventas)}</b>: ${M(u.ventas_insumos)} de insumos y ${M(u.ventas_granos)} de granos (${P(u.ventas_granos / u.ventas, 0)} de la venta con un margen de ${P((u.ventas_granos - u.costo_granos) / u.ventas_granos)}).`)}
      <div class="acc">${irApp("rentabilidad", "Rentabilidad")}${irApp("estados", "Estados financieros")}</div></div>
      <div class="tj"><h3>Venta por ejercicio y plan</h3><div class="t2">Tocá un ejercicio para ver su composición.</div><div class="graf"></div></div></div>`);
    r.append(w);
    const c = C(), xs = [...F.map(f => EJ(f.ej)), ...planX()], nH = F.length;
    graf(w.querySelector(".graf"), {
      tooltip: { formatter: qs => { const i = qs[0].dataIndex; const f = F[i]; if (!f) { const y = D.plan[i - nH], g = D.igual[i - nH]; return `<b>${xs[i]}</b> (proyección)${fila("Plan", c.s1, M(y && y.S))}${fila("Si nada cambia", c.mut, M(g && g.S))}`; }
        return `<b>${xs[i]}</b>${fila("Insumos", c.s5, M(f.ventas_insumos))}${fila("Granos", c.s4, M(f.ventas_granos))}${fila("Total", c.text, M(f.ventas))}${f.g_ventas != null ? fila("Crecimiento", c.t2, P(f.g_ventas)) : ""}`; } },
      xAxis: { type: "category", data: xs }, yAxis: { type: "value", name: "M USD" },
      series: [{ name: "Insumos", type: "bar", stack: "v", data: F.map(f => f.ventas_insumos ?? f.ventas), itemStyle: { color: c.s5, borderRadius: [0, 0, 0, 0] } },
        { name: "Granos", type: "bar", stack: "v", data: F.map(f => f.ventas_granos ?? 0), itemStyle: { color: c.s4, borderRadius: [4, 4, 0, 0] } },
        { name: "Plan", type: "line", data: [...F.map((f, i) => i === nH - 1 ? f.ventas : null), ...D.plan.map(y => y.S)], lineStyle: { type: "dashed", width: 2.5, color: c.s1 }, itemStyle: { color: c.s1 }, symbolSize: 7 },
        { name: "Si nada cambia", type: "line", data: [...F.map((f, i) => i === nH - 1 ? f.ventas : null), ...D.igual.map(y => y.S)], lineStyle: { type: "dotted", width: 2, color: c.mut }, itemStyle: { color: c.mut }, symbolSize: 5 }] })
      .on("click", q => { const f = F[q.dataIndex]; if (f) abrirDrill(composicionEJ(f)); });
    // mes a mes del ejercicio en curso
    const v = D.dir && D.dir.graficos && D.dir.graficos.venta;
    if (v) {
      const w2 = el(`<div class="tj" style="margin-top:18px"><h3>Ejercicio en curso: venta acumulada desde julio</h3><div class="t2">Real (barras) contra el mismo período del año anterior y el presupuesto (punteado). Millones de USD.</div><div class="graf bajo"></div></div>`); r.append(w2);
      graf(w2.querySelector(".graf"), { tooltip: { valueFormatter: x => Mu(x, 2) }, xAxis: { type: "category", data: v.meses.map(mes) }, yAxis: { type: "value", axisLabel: { formatter: x => nf(x / 1e6, 0) } },
        series: [{ name: "Real", type: "bar", data: v.real, itemStyle: { color: c.s1, borderRadius: 4 } }, { name: "Año anterior", type: "line", data: v.anterior, lineStyle: { color: c.mut }, itemStyle: { color: c.mut }, symbol: "none" },
          { name: "Presupuesto", type: "line", data: v.ppto, lineStyle: { type: "dashed", color: c.s3, width: 2.5 }, itemStyle: { color: c.s3 }, symbol: "circle", symbolSize: 5 }] });
    }
  });
  /* cascada horizontal: un renglón por concepto, con el nombre completo a la izquierda y el valor al final de la barra */
  const RAYADO = { symbol: "rect", dashArrayX: [1, 0], dashArrayY: [3, 4], rotation: .7, color: "rgba(255,255,255,.35)" };
  function cascadaH(div, pasos, { unidad = M } = {}) {
    const c = C(), base = [], val = [];
    let acc = 0;
    pasos.forEach(p => {
      if (p.total) { base.push(Math.min(0, p.v)); val.push(Math.abs(p.v)); acc = p.v; return; }
      const a = acc, b = acc + p.v; acc = b;
      base.push(Math.min(a, b)); val.push(Math.abs(p.v));
    });
    const lo = Math.min(0, ...base), hi = Math.max(0, ...base.map((b, i) => b + val[i])), r = (hi - lo) || 1;
    const color = p => p.total ? (p.v >= 0 ? c.s1 : c.s8) : p.macro ? (p.v >= 0 ? c.s4 : c.s2) : (p.v >= 0 ? c.pos : c.neg);
    return graf(div, {
      tooltip: { trigger: "item", formatter: q => { const p = pasos[q.dataIndex]; return `<b>${esc(p.n)}</b><br>${p.total ? "Total" : (p.v >= 0 ? "Suma" : "Resta")}: <b>${unidad(p.v)}</b>${p.nota ? `<div style="margin-top:6px;color:${c.t2}">${esc(p.nota)}</div>` : ""}`; } },
      legend: false, grid: { left: 12, right: 64, top: 8, bottom: 24, containLabel: true },
      yAxis: { type: "category", inverse: true, data: pasos.map(p => p.n), axisTick: { show: false }, splitLine: { show: false },
        axisLabel: { fontSize: 13, width: 280, overflow: "truncate", formatter: (v, i) => pasos[i].total ? `{t|${v}}` : pasos[i].macro ? `{m|${v}}` : v,
          rich: { t: { fontWeight: 700, color: c.text, fontSize: 13.5 }, m: { color: c.s4, fontSize: 13 } } } },
      xAxis: { type: "value", min: lo - r * .03, max: hi + r * .1, axisLabel: { formatter: v => nf(v, r < 10 ? 1 : 0) } },
      series: [
        { type: "bar", stack: "w", data: base, itemStyle: { color: "transparent" }, emphasis: { disabled: true }, tooltip: { show: false }, silent: true },
        { type: "bar", stack: "w", barWidth: "62%", data: pasos.map((p, i) => ({ value: val[i], itemStyle: { color: color(p), borderRadius: 5, decal: p.macro ? RAYADO : undefined } })),
          label: { show: true, position: "right", color: c.text, fontSize: 13, fontWeight: 650, formatter: q => { const p = pasos[q.dataIndex]; return p.total ? nf(p.v, 2) : sg(p.v, 2); } } },
      ],
    });
  }
  function composicionEJ(f) {
    return { titulo: "ROIC repetible y no repetible · " + EJ(f.ej), pintar: async cu => {
      const rm = f.rep_musd || {}, nm = f.norep_musd || {};
      if (!Object.keys(rm).length) { cu.append(el(`<div class="aviso">El ${EJ(f.ej)} no tiene la apertura del NOPAT.</div>`)); return; }
      const c = C(), t = D.serie.t || 0.35;
      const rep = sum(Object.values(rm)), mac = sum(Object.values(nm)), pre = rep + mac;
      const brecha = (f.roic_rep ?? 0) - (f.wacc ?? 0);
      const tarjeta = (l, v, s_, col) => `<div style="flex:1;min-width:180px;border:1px solid var(--line);border-top:4px solid ${col};border-radius:12px;padding:10px 14px;background:var(--surface-2)">
        <div style="font-size:12.5px;color:var(--text-2);font-weight:600">${l}</div><div style="font-size:28px;font-weight:750;letter-spacing:-.02em;color:${col}">${v}</div><div style="font-size:12px;color:var(--muted)">${s_}</div></div>`;
      cu.append(el(`<div style="display:flex;gap:12px;flex-wrap:wrap;margin:8px 0 16px">
        ${tarjeta("ROIC repetible", P(f.roic_rep), `NOPAT repetible ${M(rep * (1 - t), 2)}`, c.s3)}
        ${tarjeta("ROIC no repetible (macro)", P(f.roic_norep), `rentas de la macro ${M(mac * (1 - t), 2)}`, c.s4)}
        ${tarjeta("ROIC total", P(f.roic), `NOPAT ${M(f.nopat, 2)} ÷ capital ${M(f.K)}`, c.s1)}
        ${tarjeta("WACC", P(f.wacc), `lo repetible queda ${brecha >= 0 ? "arriba" : "abajo"}: ${pp(brecha)}`, c.s8)}</div>`));
      cu.append(el(`<h3 style="margin:4px 0 4px">Lo repetible, lo que puso la macro y lo que hay que cubrir</h3>`));
      const g1 = el(`<div style="height:190px"></div>`); cu.append(g1);
      const ch1 = graf(g1, { legend: false, tooltip: { trigger: "item", formatter: q => `<b>${esc(q.name)}</b><br>${P(q.value)}` }, grid: { left: 12, right: 80, top: 6, bottom: 22, containLabel: true },
        yAxis: { type: "category", inverse: true, data: ["ROIC repetible", "ROIC no repetible (macro)", "WACC"], axisTick: { show: false }, splitLine: { show: false }, axisLabel: { fontSize: 13.5, fontWeight: 600 } },
        xAxis: { type: "value", axisLabel: { formatter: v => nf(v * 100, 0) + " %" } },
        series: [{ type: "bar", barWidth: "56%", data: [{ value: f.roic_rep, itemStyle: { color: c.s3, borderRadius: 5 } }, { value: f.roic_norep, itemStyle: { color: c.s4, borderRadius: 5, decal: RAYADO } }, { value: f.wacc, itemStyle: { color: c.s8, borderRadius: 5 } }],
          label: { show: true, position: "right", fontSize: 15, fontWeight: 700, color: c.text, formatter: q => P(q.value) } }] });
      vivosDrill.add(ch1); vivos.delete(ch1);
      const pasos = [...Object.entries(rm).map(([n, v]) => ({ n, v })), { n: "Resultado repetible", v: rep, total: true },
        ...Object.entries(nm).filter(([, v]) => Math.abs(v) > 0.005).map(([n, v]) => ({ n: n + " (macro)", v, macro: true })),
        { n: "Resultado operativo", v: pre, total: true }, { n: "Impuesto " + nf(t * 100, 0) + " %", v: -pre * t }, { n: "NOPAT", v: f.nopat, total: true },
        { n: "Cargo por el capital", v: -f.cargo, nota: `WACC ${P(f.wacc)} × capital ${M(f.K)}` }, { n: "Subsidio de proveedores", v: f.subsidio, nota: "Lo que se ahorra por financiarse con proveedores más barato que el mercado" },
        { n: "EVA", v: f.eva, total: true }];
      cu.append(el(`<h3 style="margin:16px 0 2px">De lo repetible al EVA · millones de USD</h3><p class="mut" style="margin:0 0 6px">Verde suma y rojo resta en lo repetible; ámbar rayado es lo que puso la macro; azul, los subtotales. Pasá el mouse por una barra para ver el detalle.</p>`));
      const g = el(`<div style="height:${pasos.length * 40 + 50}px"></div>`); cu.append(g);
      const ch = cascadaH(g, pasos); vivosDrill.add(ch); vivos.delete(ch);
    } };
  }

  L(1, "margen", "Margen y estructura", r => {
    const u = D.u, ca = D.causas && D.causas.causas.find(x => x.id === "margen");
    r.append(el(`<div>${lam("1 · Las variables · Margen y estructura", "Lo que deja la venta y lo que cuesta sostenerla", "El margen de los insumos, el de los granos y los servicios tienen que pagar la estructura (sueldos, sucursales, logística, administración). Lo que sobra es el resultado operativo.")}</div>`));
    const w = el(`<div class="g2"><div class="tj">${concepto(`<p><b>Margen</b>: venta menos el costo de reposición de lo vendido (kardex). <b>Servicios y bonificaciones</b>: lo que pagan los proveedores por volumen y los recuperos. <b>Estructura</b>: todo el gasto que no es costo de la mercadería.</p>`,
      `Resultado operativo = margen insumos + margen granos + servicios − estructura`,
      `${EJ(u.ej)}: margen de insumos ${M((u.rep_musd || {})["Margen insumos a reposición"])} + granos ${M((u.rep_musd || {})["Margen granos"], 2)} + servicios ${M(u.servicios_y_bonif)} − estructura ${M(u.gastos_estructura)}. La estructura se come ${P(u.gastos_estructura / u.ventas)} de la venta.`)}
      <div class="acc">${irApp("costo-kardex", "Costo por kardex")}${irApp("analisis", "Análisis")}</div></div>
      <div class="tj"><h3>Del margen al resultado operativo · ${EJ(u.ej)}</h3><div class="t2">Antes de impuestos, millones de USD. Tocá la estructura para abrirla por centro de costo.</div><div class="graf"></div></div></div>`);
    r.append(w);
    const rm = u.rep_musd || {};
    const pasos = [{ n: "Margen insumos", v: rm["Margen insumos a reposición"] }, { n: "Margen granos", v: rm["Margen granos"] }, { n: "Servicios y bonificaciones", v: rm["Servicios y bonificaciones"] },
      { n: "Estructura", v: rm["Estructura (TC real de EJ26)"], nota: "Sueldos, sucursales, logística y administración. Tocá para abrir." }, { n: "Financiación de proveedores", v: rm["Financiación de proveedores"], nota: "Interés implícito en el plazo de los proveedores, reclasificado" },
      { n: "Resultado repetible", v: sum(Object.values(rm)), total: true }];
    cascada(w.querySelector(".graf"), pasos, { alClic: i => { if (pasos[i].n === "Estructura") { const [d, h] = ejMeses(u.ej); abrirDrill(nivelExplorador({ titulo: "Estructura " + EJ(u.ej) + " por grupo de centros", nivel: "gcc", desde: d, hasta: h })); } } });
    if (ca && ca.serie) {
      const s = ca.serie, c = C();
      const w2 = el(`<div class="tj" style="margin-top:18px"><h3>${esc(ca.titulo)}</h3><div class="t2">${esc(ca.tesis)}</div><div class="graf bajo"></div></div>`); r.append(w2);
      graf(w2.querySelector(".graf"), { tooltip: { valueFormatter: x => P(x) }, xAxis: { type: "category", data: s.map(x => EJ(x.ej)) }, yAxis: { type: "value", name: "% de la venta", scale: true, axisLabel: { formatter: v => nf(v * 100, 0) + " %" } },
        series: [{ name: "Margen total", type: "line", data: s.map(x => x.margen_total), areaStyle: { opacity: .12 }, lineStyle: { width: 2.5, color: c.s3 }, itemStyle: { color: c.s3 } },
          { name: "Margen de insumos", type: "line", data: s.map(x => x.margen_insumos), lineStyle: { color: c.s5 }, itemStyle: { color: c.s5 } },
          { name: "Estructura", type: "line", data: s.map(x => x.estructura), lineStyle: { width: 2.5, color: c.s2 }, itemStyle: { color: c.s2 } }] });
    }
  });

  L(1, "capital", "Capital invertido", r => {
    const u = D.u, d = u.dias || {};
    r.append(el(`<div>${lam("1 · Las variables · Capital invertido", "Para vender hay que financiar al cliente y tener stock", `Cada dólar vendido inmoviliza capital: el crédito al productor (${nf(d.cobro, 0)} días), el stock (${nf(d.stock, 0)} días) y los bienes de uso. Ese capital tiene un costo, aunque no aparezca en el estado de resultados.`)}</div>`));
    const w = el(`<div class="g2"><div class="tj">${concepto(`<p>Las cintas muestran <b>quién pone la plata</b> (izquierda) y <b>en qué está invertida</b> (derecha), al cierre del ${EJ(u.ej)}. Los proveedores financian ${P(u.proveedores / (u.proveedores + u.deuda_bancaria + u.patrimonio), 0)} de todo: la empresa se sostiene con su crédito.</p>`,
      `Capital invertido = deudores + stock + bienes de uso − proveedores sin costo<br>Días de cobro = deudores ÷ venta × 365`,
      `Capital invertido ${M(u.K)}: deudores ${M(u.deudores)}, stock ${M(u.inventario)}, bienes de uso ${M(u.bienes_uso)}, menos ${M(u.proveedores - u.Dprov)} de proveedores sin costo (los días libres de Corteva). Rotación: ${nf(u.rotacion, 2)} veces.`)}
      <div class="acc">${irApp("teso-posicion", "Posición de tesorería")}${irApp("clientes", "Clientes")}</div></div>
      <div class="tj"><h3>De dónde viene y en qué está el capital · ${EJ(u.ej)}</h3><div class="t2">Millones de USD. Pasá el cursor por una cinta.</div><div class="graf alto"></div></div></div>`);
    r.append(w);
    const c = C(), libre = u.proveedores - u.Dprov, otros = u.proveedores + u.deuda_bancaria + u.patrimonio - u.deudores - u.inventario - u.bienes_uso;
    const nodos = [["Proveedores con costo", c.s6], ["Proveedores sin costo", c.s4], ["Bancos", c.s2], ["Patrimonio", c.s7], ["DESAB", c.s1], ["Deudores", c.s5], ["Stock", c.s3], ["Bienes de uso", c.s7], ["Caja y otros activos netos", c.mut]];
    const links = [["Proveedores con costo", "DESAB", u.Dprov], ["Proveedores sin costo", "DESAB", libre], ["Bancos", "DESAB", u.deuda_bancaria], ["Patrimonio", "DESAB", u.patrimonio],
      ["DESAB", "Deudores", u.deudores], ["DESAB", "Stock", u.inventario], ["DESAB", "Bienes de uso", u.bienes_uso], ["DESAB", "Caja y otros activos netos", otros]].filter(l => l[2] > 0.01);
    const tot = u.proveedores + u.deuda_bancaria + u.patrimonio;
    graf(w.querySelector(".graf"), { legend: false, tooltip: { trigger: "item", formatter: q => q.dataType === "edge" ? `<b>${esc(q.data.source)} → ${esc(q.data.target)}</b><br>${M(q.data.value)} · ${P(q.data.value / tot)} del total` : `<b>${esc(q.name)}</b><br>${M(q.value)}` },
      series: [{ type: "sankey", left: 170, right: 210, levels: [{ depth: 0, label: { position: "left" } }], nodeGap: 14, nodeWidth: 16, layoutIterations: 0, emphasis: { focus: "adjacency" }, lineStyle: { color: "gradient", opacity: .45, curveness: .5 },
        label: { color: c.text, fontSize: 12.5, formatter: q => `${q.name}  ${nf(q.value, 1)}` }, data: nodos.map(([name, color]) => ({ name, itemStyle: { color } })), links: links.map(([source, target, value]) => ({ source, target, value })) }] });
    // días de cobro y stock
    const H = D.H.filter(f => f.dias), metas = (D.causas && D.causas.metas) || {};
    const w2 = el(`<div class="tj" style="margin-top:18px"><h3>Días de cobro y de stock por ejercicio</h3><div class="t2">Punteado: la meta del plan (${metas.cobro || "–"} y ${metas.stock || "–"} días). Cada día menos de cobro libera ${M(u.ventas_insumos / 365, 2)} de capital.</div><div class="graf bajo"></div></div>`); r.append(w2);
    const xs = [...H.map(f => EJ(f.ej)), EJ(ejUlt() + 1), EJ(ejUlt() + 2)];
    graf(w2.querySelector(".graf"), { tooltip: { valueFormatter: x => x == null ? "–" : nf(x, 0) + " días" }, xAxis: { type: "category", data: xs }, yAxis: { type: "value", name: "días" },
      series: [{ name: "Cobro", type: "line", data: H.map(f => f.dias.cobro), lineStyle: { width: 2.5, color: c.s5 }, itemStyle: { color: c.s5 }, areaStyle: { opacity: .08 } },
        { name: "Stock", type: "line", data: H.map(f => f.dias.stock), lineStyle: { width: 2.5, color: c.s3 }, itemStyle: { color: c.s3 } },
        { name: "Meta de cobro", type: "line", data: [...H.map((f, i) => i === H.length - 1 ? f.dias.cobro : null), (u.dias.cobro + (metas.cobro || u.dias.cobro)) / 2, metas.cobro], lineStyle: { type: "dashed", color: c.s5 }, itemStyle: { color: c.s5 } },
        { name: "Meta de stock", type: "line", data: [...H.map((f, i) => i === H.length - 1 ? f.dias.stock : null), (u.dias.stock + (metas.stock || u.dias.stock)) / 2, metas.stock], lineStyle: { type: "dashed", color: c.s3 }, itemStyle: { color: c.s3 } }] });
  });

  L(1, "roic", "ROIC", r => {
    const u = D.u, H = D.H;
    r.append(el(`<div>${lam("1 · Las variables · ROIC", "El ROIC: cuánto rinde cada dólar invertido en el negocio", `Se compara con el ${tip("WACC", "Costo promedio ponderado del capital: lo que piden proveedores, bancos y el dueño por financiar el negocio.", "Σ peso × costo después de impuestos")}: si el ROIC queda abajo, crecer destruye valor. Las barras separan lo <b>repetible</b> (margen, servicios, estructura) de lo que puso la <b>macro</b> (tenencia de stock, remedición, intereses en pesos).`)}</div>`));
    const w = el(`<div class="g2"><div class="tj">${concepto(`<p>El ROIC sale del NOPAT (resultado operativo después de impuestos) sobre el capital invertido. Se puede leer como <b>margen × rotación</b>: cuánto deja cada dólar vendido y cuántas veces por año gira el capital.</p>`,
      `ROIC = NOPAT ÷ capital invertido<br>= (NOPAT ÷ venta) × (venta ÷ capital)`,
      `${EJ(u.ej)}: NOPAT ${M(u.nopat, 2)} ÷ capital ${M(u.K)} = <b>${P(u.roic)}</b>, contra un WACC de ${P(u.wacc)}: brecha de ${pp(u.roic - u.wacc)}. Repetible ${P(u.roic_rep)}, macro ${P(u.roic_norep)}.`)}
      <div class="acc">${irApp("rentabilidad", "Rentabilidad: ROIC repetible")}</div></div>
      <div class="tj"><h3>ROIC por componente, WACC y plan</h3><div class="t2">Puntos porcentuales del ROIC después de impuestos. Tocá un ejercicio para abrirlo.</div><div class="graf alto"></div></div></div>`);
    r.append(w);
    const c = C(), comps = Object.keys(u.rep_pp || {}), compsN = Object.keys(u.norep_pp || {});
    const pal = [c.s3, c.s4, c.s5, c.s2, c.s6], paln = [c.s7, c.s8, "#94a3b8", "#64748b"];
    const xs = [...ejsH(), ...planX()], nH = H.length, nul = D.plan.map(() => null);
    graf(w.querySelector(".graf"), {
      tooltip: { formatter: qs => { const i = qs[0].dataIndex, f = H[i]; if (!f) { const y = D.plan[i - nH]; return `<b>${xs[i]}</b> (plan)${fila("ROIC del plan", c.s1, P(y && y.roic))}`; }
        return `<b>${xs[i]}</b>${comps.map((k, j) => fila(k, pal[j % 5], pp((f.rep_pp || {})[k]))).join("")}${compsN.map((k, j) => fila(k + " (macro)", paln[j % 4], pp((f.norep_pp || {})[k]))).join("")}<hr style="border:0;border-top:1px solid ${c.line}">${fila("ROIC", c.text, P(f.roic))}${fila("WACC", c.s8, P(f.wacc))}`; } },
      legend: { type: "scroll", top: 0 }, grid: { top: 58 },
      xAxis: { type: "category", data: xs }, yAxis: { type: "value", axisLabel: { formatter: v => nf(v * 100, 0) + " %" } },
      series: [...comps.map((k, j) => ({ name: k, type: "bar", stack: "r", data: [...H.map(f => (f.rep_pp || {})[k] ?? null), ...nul], itemStyle: { color: pal[j % 5] }, emphasis: { focus: "series" } })),
        ...compsN.map((k, j) => ({ name: k + " (macro)", type: "bar", stack: "r", data: [...H.map(f => (f.norep_pp || {})[k] ?? null), ...nul], itemStyle: { color: paln[j % 4], decal: { symbol: "rect", dashArrayX: [1, 0], dashArrayY: [2, 3], rotation: .7, color: "rgba(255,255,255,.35)" } }, emphasis: { focus: "series" } })),
        { name: "ROIC", type: "line", data: [...H.map(f => f.roic), ...nul], lineStyle: { width: 3, color: c.text }, itemStyle: { color: c.text }, z: 5 },
        { name: "WACC", type: "line", data: [...H.map(f => f.wacc), ...nul], lineStyle: { width: 2.5, color: c.s8 }, itemStyle: { color: c.s8 }, z: 5 },
        { name: "ROIC del plan", type: "line", data: [...H.map((f, i) => i === nH - 1 ? f.roic : null), ...D.plan.map(y => y.roic)], lineStyle: { type: "dashed", width: 2.5, color: c.s1 }, itemStyle: { color: c.s1 }, z: 5 }] })
      .on("click", q => { const f = H[q.dataIndex]; if (f) abrirDrill(composicionEJ(f)); });
  });

  L(1, "wacc", "WACC", r => {
    const u = D.u;
    const cp = u.w_prov * u.i_prov * (1 - 0.35), cb = u.w_banco * u.kd * (1 - 0.35), ce = u.costo_neto - cp - cb, sub = u.subsidio / u.K;
    r.append(el(`<div>${lam("1 · Las variables · WACC", "El costo del capital: quién financia y cuánto cobra", `Los proveedores ponen ${P(u.w_prov, 0)} del capital y cobran ${P(u.i_prov)} (implícito en la lista de precios por plazo); los bancos ${P(u.w_banco, 0)} al ${P(u.kd)}; el dueño ${P(u.w_eq, 0)} y, por el riesgo que corre con tanta deuda, pide mucho más.`)}</div>`));
    const w = el(`<div class="g2"><div class="tj">${concepto(`<p>El <b>costo neto</b> es lo que la empresa paga de verdad. El <b>WACC de mercado</b> agrega el ${tip("subsidio de proveedores", "Diferencia entre lo que cobraría un banco y lo que cobra el proveedor por el mismo plazo: es una ventaja de DESAB, que suma al EVA.", "(kd − tasa del proveedor) × (1 − t) × deuda con proveedores")}: lo que costaría ese mismo capital si no existiera el crédito barato de los proveedores.</p>`,
      `WACC = Σ peso × costo × (1 − t)<br>ku = Rf + β·(1 − R²)·ERP + EMBI·λ + primas`,
      `Proveedores ${pp(cp)} + bancos ${pp(cb)} + patrimonio ${pp(ce)} (Ke implícito ${P(ce / u.w_eq, 0)}) = costo neto <b>${P(u.costo_neto)}</b>; + subsidio ${pp(sub)} = WACC de mercado <b>${P(u.wacc)}</b>.`)}
      <div class="acc">${irApp("valuacion-apv", "Valuación APV")}${irApp("rentabilidad", "Rentabilidad")}</div></div>
      <div class="tj"><h3>Cómo se arma el WACC · ${EJ(u.ej)}</h3><div class="t2">Puntos porcentuales sobre el capital invertido.</div><div class="graf"></div></div></div>`);
    r.append(w);
    cascada(w.querySelector(".graf"), [{ n: "Proveedores", v: cp * 100, nota: `${P(u.w_prov)} del capital × ${P(u.i_prov)} × (1 − 35 %)` }, { n: "Bancos", v: cb * 100, nota: `${P(u.w_banco)} × ${P(u.kd)} × (1 − 35 %)` },
      { n: "Patrimonio", v: ce * 100, nota: `${P(u.w_eq)} × Ke implícito ${P(ce / u.w_eq)}` }, { n: "Costo neto", v: u.costo_neto * 100, total: true }, { n: "Subsidio de proveedores", v: sub * 100 }, { n: "WACC de mercado", v: u.wacc * 100, total: true }], { unidad: x => nf(x, 2) + " pp" });
    const H = D.H, c = C();
    const w2 = el(`<div class="tj" style="margin-top:18px"><h3>WACC, costo del capital propio (ku) y de la deuda (kd) por ejercicio</h3><div class="graf bajo"></div></div>`); r.append(w2);
    graf(w2.querySelector(".graf"), { tooltip: { valueFormatter: x => P(x) }, xAxis: { type: "category", data: ejsH() }, yAxis: { type: "value", axisLabel: { formatter: v => nf(v * 100, 0) + " %" } },
      series: [["WACC", "wacc", c.s8], ["ku (sin deuda)", "ku", c.s7], ["kd bancos", "kd", c.s5], ["Tasa de proveedores", "i_prov", c.s4], ["Riesgo país", "embi", c.mut]].map(([n, k, col]) => ({ name: n, type: "line", data: H.map(f => f[k]), lineStyle: { color: col, width: k === "wacc" ? 3 : 1.8 }, itemStyle: { color: col }, symbolSize: 5 })) });
  });

  L(1, "eva", "EVA", r => {
    const u = D.u, H = D.H;
    r.append(el(`<div>${lam("1 · Las variables · EVA", "El EVA: el resultado después de pagarle a todo el capital", `En ${H.length} ejercicios el EVA fue positivo ${H.filter(f => f.eva > 0).length} vez/veces. La línea punteada es el plan; la gris, seguir igual.`)}</div>`));
    const w = el(`<div class="g2"><div class="tj">${concepto(`<p>Un resultado contable positivo no alcanza: si no cubre el costo del capital, el dueño estaría mejor con su plata en otro lado. El ${tip("margen EVA", "EVA sobre venta: cuántos centavos de valor deja cada dólar vendido.", "EVA ÷ venta")} lo pone en la escala de la venta.</p>`,
      `EVA = NOPAT − WACC × capital + subsidio<br>= (ROIC − WACC) × capital + subsidio`,
      `${EJ(u.ej)}: ${M(u.nopat, 2)} − ${P(u.wacc)} × ${M(u.K)} + ${M(u.subsidio, 2)} = <b class="neg">${M(u.eva, 2)}</b>. Margen neto contable ${P(u.resultado_neto / u.ventas)} contra margen EVA ${P(u.eva_margen)}.`)}
      <div class="acc">${irApp("rentabilidad", "Rentabilidad")}${irApp("causas", "Causas y soluciones")}</div></div>
      <div class="tj"><h3>EVA por ejercicio y proyección</h3><div class="t2">Millones de USD. Tocá un ejercicio para ver de la venta al EVA.</div><div class="graf"></div></div></div>`);
    r.append(w);
    const c = C(), xs = [...ejsH(), ...planX()], nH = H.length;
    const evaP = y => y.NOP - u.wacc * y.K + (y.SUB || 0);
    graf(w.querySelector(".graf"), {
      tooltip: { formatter: qs => { const i = qs[0].dataIndex, f = H[i]; if (!f) { const y = D.plan[i - nH], g = D.igual[i - nH]; return `<b>${xs[i]}</b> (proyección)${fila("Plan", c.s1, M(evaP(y), 2))}${fila("Si nada cambia", c.mut, M(evaP(g), 2))}${fila("ROIC del plan", c.t2, P(y.roic))}`; }
        return `<b>${xs[i]}</b>${fila("NOPAT", c.s3, M(f.nopat, 2))}${fila("Cargo por el capital", c.s8, M(-f.cargo, 2))}${fila("Subsidio de proveedores", c.s4, M(f.subsidio, 2))}${fila("EVA", c.text, M(f.eva, 2))}${fila("ROIC − WACC", c.t2, pp(f.roic - f.wacc))}${fila("Capital", c.t2, M(f.K))}`; } },
      xAxis: { type: "category", data: xs }, yAxis: { type: "value", name: "M USD" },
      series: [{ name: "EVA", type: "bar", data: [...H.map(f => ({ value: f.eva, itemStyle: { color: f.eva >= 0 ? c.pos : c.neg, borderRadius: 4 } })), ...D.plan.map(() => null)] },
        { name: "Plan", type: "line", data: [...H.map((f, i) => i === nH - 1 ? f.eva : null), ...D.plan.map(evaP)], lineStyle: { type: "dashed", width: 2.5, color: c.s1 }, itemStyle: { color: c.s1 } },
        { name: "Si nada cambia", type: "line", data: [...H.map((f, i) => i === nH - 1 ? f.eva : null), ...D.igual.map(evaP)], lineStyle: { type: "dotted", width: 2, color: c.mut }, itemStyle: { color: c.mut } }] })
      .on("click", q => { const f = H[q.dataIndex]; if (f) abrirDrill(composicionEJ(f)); });
  });

  L(1, "relaciones", "Crecer, rendir y valer", r => {
    const H = D.H.filter((f, i) => i > 0);
    r.append(el(`<div>${lam("1 · Las variables · Relaciones", "¿Crecer ayudó? Cada burbuja es un ejercicio", `Eje horizontal: crecimiento de la venta. Eje vertical: ${tip("ROIC − WACC", "La brecha entre lo que rinde y lo que cuesta el capital: si es negativa, cada dólar invertido destruye valor.", "ROIC − WACC")}. Tamaño: capital invertido. Color: EVA. Arriba a la derecha está crecer creando valor; abajo a la derecha, crecer destruyéndolo.`)}</div>`));
    const w = el(`<div class="g2"><div class="tj">${concepto(`<p>El ${tip("RONIC", "Rendimiento del capital nuevo: cuánto NOPAT adicional generó el capital que se agregó.", "Δ NOPAT ÷ Δ capital")} y la ${tip("tasa de reinversión", "Qué parte del NOPAT se volvió a invertir en capital de trabajo y bienes de uso.", "Δ capital ÷ NOPAT")} dicen si conviene crecer: con RONIC menor que el WACC, cada dólar que se reinvierte vale menos de un dólar, y conviene ordenar antes de crecer.</p>`,
      `Crecimiento fundamental = reinversión × RONIC`,
      `${EJ(D.u.ej)}: RONIC a 3 años ${P(D.u.ronic3)} contra WACC ${P(D.u.wacc)}; reinversión ${P(D.u.reinversion, 0)}. Recomendación de la plataforma: <b>${esc(D.u.dividendos || "–")}</b>.`)}<div class="acc">${irApp("rentabilidad", "Indicadores de valor")}</div></div>
      <div class="tj"><div class="graf alto"></div></div></div>`);
    r.append(w);
    const c = C(), mx = Math.max(...H.map(f => f.K || 1));
    graf(w.querySelector(".graf"), { legend: false, grid: { left: 60, bottom: 50 },
      tooltip: { trigger: "item", formatter: q => { const f = H[q.dataIndex]; return `<b>${EJ(f.ej)}</b>${fila("Crecimiento de la venta", c.t2, P(f.ventas / D.F.find(x => x.ej === f.ej - 1).ventas - 1))}${fila("ROIC − WACC", c.t2, pp(f.roic - f.wacc))}${fila("Capital", c.t2, M(f.K))}${fila("EVA", f.eva >= 0 ? c.pos : c.neg, M(f.eva, 2))}<div style="color:${c.acc};margin-top:4px">Tocá para abrir</div>`; } },
      xAxis: { type: "value", name: "crecimiento de la venta", nameLocation: "middle", nameGap: 30, axisLabel: { formatter: v => nf(v * 100, 0) + " %" } },
      yAxis: { type: "value", name: "ROIC − WACC", axisLabel: { formatter: v => nf(v * 100, 0) + " pp" } },
      series: [{ type: "scatter", data: H.map(f => [f.ventas / D.F.find(x => x.ej === f.ej - 1).ventas - 1, f.roic - f.wacc, f.K, f.eva]), symbolSize: d => 14 + 50 * Math.sqrt(Math.max(1, d[2]) / mx),
        itemStyle: { color: q => q.data[3] >= 0 ? c.pos : c.neg, opacity: .78, borderColor: c.sur, borderWidth: 1.5 },
        label: { show: true, formatter: q => EJ(H[q.dataIndex].ej), position: "top", fontSize: 11, color: c.t2 },
        markLine: { silent: true, symbol: "none", lineStyle: { color: c.mut, type: "dashed" }, data: [{ xAxis: 0 }, { yAxis: 0 }] } }] })
      .on("click", q => abrirDrill(composicionEJ(H[q.dataIndex])));
  });

  L(1, "solvencia", "Solvencia", r => {
    const H = D.H.filter(f => f.z != null), u = D.u;
    r.append(el(`<div>${lam("1 · Las variables · Solvencia", "¿Aguanta? Altman y Merton", `El ${tip("Z″ de Altman", "Puntaje de riesgo de quiebra para empresas de mercados emergentes, a partir de cuatro razones del balance.", "Z″ = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4")} y el ${tip("modelo de Merton", "Trata al patrimonio como una opción sobre los activos: con la volatilidad de los activos estima la probabilidad de que valgan menos que la deuda.", "DD = [ln(V/D) + (μ − σ²/2)·T] ÷ (σ·√T)")} miran lo mismo desde dos lados: cuánto margen hay antes de que los activos no alcancen para pagar.`)}</div>`));
    const w = el(`<div class="g2"><div class="tj">${concepto(`<p><b>X1</b> capital de trabajo ÷ activo · <b>X2</b> resultados acumulados ÷ activo · <b>X3</b> EBIT ÷ activo · <b>X4</b> patrimonio ÷ pasivo. Zona segura arriba de 5,85; gris entre 4,35 y 5,85; riesgo abajo de 4,35.</p>`, null,
      `${EJ(u.ej)}: Z″ = <b>${nf(u.z, 2)}</b> (zona ${esc(u.z_zona)}); probabilidad de default a 1 año por Merton <b>${P(u.pd1)}</b>, a 5 años ${P(u.pd5)}; distancia al default ${nf(u.dd, 2)} desvíos.`)}
      <div class="acc">${irApp("equilibrio", "Tablero de equilibrio")}${irApp("rentabilidad", "Solvencia")}</div></div>
      <div class="tj"><h3>Z″ por componente y probabilidad de default</h3><div class="graf"></div></div></div>`);
    r.append(w);
    const c = C(), ks = ["X1", "X2", "X3", "X4"], col = [c.s5, c.s3, c.s4, c.s7];
    graf(w.querySelector(".graf"), { grid: { right: 60 },
      tooltip: { formatter: qs => { const f = H[qs[0].dataIndex]; return `<b>${EJ(f.ej)}</b>${ks.map((k, j) => fila(k + " (aporte)", col[j], nf(((f.altman || {}).aporte || {})[k], 2))).join("")}${fila("Constante", c.mut, "3,25")}${fila("Z″", c.text, nf(f.z, 2))}${fila("PD 1 año (Merton)", c.s8, P(f.pd1))}`; } },
      xAxis: { type: "category", data: H.map(f => EJ(f.ej)) }, yAxis: [{ type: "value", name: "Z″" }, { type: "value", name: "PD", axisLabel: { formatter: v => nf(v * 100, 0) + " %" }, splitLine: { show: false } }],
      series: [{ name: "Constante", type: "bar", stack: "z", data: H.map(() => 3.25), itemStyle: { color: c.line } }, ...ks.map((k, j) => ({ name: k, type: "bar", stack: "z", data: H.map(f => ((f.altman || {}).aporte || {})[k]), itemStyle: { color: col[j] } })),
        { name: "PD 1 año (Merton)", type: "line", yAxisIndex: 1, data: H.map(f => f.pd1), lineStyle: { color: c.s8, width: 2.5 }, itemStyle: { color: c.s8 },
          markArea: undefined }, { name: "Zona segura", type: "line", data: H.map(() => 5.85), lineStyle: { type: "dashed", color: c.pos }, symbol: "none" }, { name: "Zona de riesgo", type: "line", data: H.map(() => 4.35), lineStyle: { type: "dashed", color: c.neg }, symbol: "none" }] });
  });

  L(1, "macro", "La macro y el mercado", r => {
    const S = D.sup && D.sup.estimacion, G = D.granos;
    r.append(el(`<div>${lam("1 · Las variables · Macro y mercado", "Lo que no controlamos pero mueve los números", "El precio de los granos decide el poder de compra del productor; el tipo de cambio real decide cuánto pesan en dólares los sueldos y gastos en pesos. Las líneas punteadas son lo que espera el mercado (futuros de A3 y el relevamiento del BCRA).")}</div>`));
    const w = el(`<div class="g2i"><div class="tj"><h3>Soja y maíz: precio de la próxima cosecha, día a día</h3><div class="t2">Ajuste diario de los futuros de cosecha en A3 Mercados (USD/t). Punteado: la curva de futuros de hoy.</div><div class="graf"></div><div class="acc">${irApp("granos", "Granos y mercado")}</div></div>
      <div class="tj"><h3>Tipo de cambio real contra el año anterior</h3><div class="t2">Índice de precios ÷ dólar, cada mes contra el mismo mes de 2025/26. Más de 1: los gastos en pesos pesan más en USD. Punteado: escenario macro del presupuesto.</div><div class="graf"></div><div class="acc">${irApp("ppto-org", "Supuestos del presupuesto")}</div></div></div>`);
    r.append(w);
    const c = C(), [g1, g2] = w.querySelectorAll(".graf");
    if (G && G.cosecha) {
      const ser = ["Soja", "Maíz"].filter(k => G.cosecha[k]).map((k, j) => ({ name: `${k} ${G.cosecha[k].simbolo}`, type: "line", showSymbol: false, data: G.cosecha[k].serie.map(x => [x.fecha, x.ajuste]), lineStyle: { width: 2.2, color: [c.s3, c.s4][j] }, itemStyle: { color: [c.s3, c.s4][j] } }));
      const curvas = ["Soja", "Maíz"].filter(k => (G.curvas || {})[k]).map((k, j) => ({ name: `Curva ${k} (futuros de hoy)`, type: "line", data: G.curvas[k].filter(x => x.ym).map(x => [x.ym + "-15", x.ajuste]), lineStyle: { type: "dashed", width: 2, color: [c.s3, c.s4][j] }, itemStyle: { color: [c.s3, c.s4][j] }, symbolSize: 5 }));
      graf(g1, { tooltip: { valueFormatter: x => nf(x, 1) + " USD/t" }, legend: { type: "scroll" }, grid: { top: 50 }, xAxis: { type: "time" }, yAxis: { type: "value", scale: true, name: "USD/t" }, series: [...ser, ...curvas] });
    } else g1.outerHTML = falta("granos");
    if (S && S.indices) {
      const I = S.indices;
      graf(g2, { tooltip: { formatter: qs => { const x = I[qs[0].dataIndex]; return `<b>${mes(x.ym)}</b>${x.proyectado ? " (escenario)" : " (real)"}${fila("TCR ÷ año anterior", c.s1, nf(x.tcr_vs_anterior, 3))}${fila("Dólar", c.t2, "$ " + nf(x.tc, 0))}`; } },
        xAxis: { type: "category", data: I.map(x => mes(x.ym)) }, yAxis: { type: "value", scale: true },
        series: [{ name: "Real", type: "line", data: I.map(x => x.proyectado ? null : x.tcr_vs_anterior), lineStyle: { width: 3, color: c.s1 }, itemStyle: { color: c.s1 } },
          { name: "Escenario (REM BCRA)", type: "line", data: I.map((x, i) => x.proyectado || (I[i + 1] && I[i + 1].proyectado) ? x.tcr_vs_anterior : null), lineStyle: { type: "dashed", width: 2.5, color: c.s1 }, itemStyle: { color: c.s1 } },
          { name: "Sin cambio", type: "line", data: I.map(() => 1), symbol: "none", lineStyle: { type: "dotted", color: c.mut } }] });
    } else g2.outerHTML = falta("sup");
    if (S && S.macro) r.append(el(`<div class="nota-pie">Fuentes del escenario: ${esc(S.macro.fuente)}</div>`));
  });

  // ---------------------------------------------------------------- 2. el diagnóstico
  L(2, "historia", "La macro lo tapaba", r => {
    const H = D.H;
    r.append(el(`<div>${lam("2 · El diagnóstico", "Durante años la macro tapó un negocio que no rendía", "El resultado operativo de cada ejercicio separado en lo que se repite (margen, servicios, estructura) y lo que puso la macro (tenencia de stock con inflación, remedición de saldos en pesos, intereses en pesos, licuación de la estructura). Sin las rentas, el negocio repetible casi nunca cubrió el costo del capital.")}</div>`));
    const w = el(`<div class="tj"><div class="t2">Tocá un ejercicio para abrir su ROIC repetible y no repetible y la cascada hasta el EVA.</div><div class="graf alto" style="cursor:pointer"></div><div class="acc">${irApp("rentabilidad", "Rentabilidad: resultado repetible")}</div></div>`); r.append(w);
    const c = C();
    const rep = H.map(f => (f.roic_rep ?? 0) * f.K), nrep = H.map(f => (f.roic_norep ?? 0) * f.K), carg = H.map(f => f.cargo - f.subsidio);
    graf(w.querySelector(".graf"), { tooltip: { valueFormatter: x => M(x, 2) },
      xAxis: { type: "category", data: ejsH() }, yAxis: { type: "value", name: "M USD (después de impuestos)" },
      series: [{ name: "NOPAT repetible", type: "bar", stack: "n", barMaxWidth: 46, data: rep, itemStyle: { color: c.s3, borderRadius: 3 } },
        { name: "Rentas de la macro", type: "bar", stack: "n", data: nrep, itemStyle: { color: c.s4, decal: { symbol: "rect", dashArrayX: [1, 0], dashArrayY: [2, 3], rotation: .7, color: "rgba(255,255,255,.35)" } } },
        { name: "Costo neto del capital (cargo − subsidio)", type: "line", data: carg, lineStyle: { width: 3, color: c.s8 }, itemStyle: { color: c.s8 } }] })
      .on("click", q => abrirDrill(composicionEJ(H[q.dataIndex])));
  });

  L(2, "causas", "Las cuatro causas", r => {
    const K = D.causas;
    r.append(el(`<div>${lam("2 · El diagnóstico", "Cuatro causas explican el EVA negativo", K ? `EVA ${EJ(K.problema.ej)}: <b class="neg">${M(K.problema.eva, 2)}</b>. ROIC ${P(K.problema.roic)} contra un WACC de ${P(K.problema.wacc)}. Tocá una causa para ver su evolución y lo que hay detrás.` : "")}</div>`));
    if (!K) { r.append(el(falta("causas"))); return; }
    const cols = ["--s2", "--s7", "--s4", "--s8"];
    const g = el(`<div class="causas">${K.causas.map((x, i) => `<div class="causa" style="--c:var(${cols[i]})" data-i="${i}"><h3>${i + 1}. ${esc(x.titulo)}</h3><p>${esc(x.tesis)}</p><div class="acc" style="margin-top:10px">${(x.detras || []).slice(0, 3).map(d => `<span class="chip">${esc(d.t)}: <b>${esc(typeof d.v === "number" ? nf(d.v, Math.abs(d.v) < 10 ? 1 : 0) : d.v)}${esc(d.u ? " " + d.u : "")}</b></span>`).join("")}</div></div>`).join("")}</div>`);
    r.append(g); r.append(el(`<div class="acc">${irApp("causas", "Causas y soluciones")}</div>`));
    g.querySelectorAll(".causa").forEach(x => x.onclick = () => {
      const ca = K.causas[+x.dataset.i];
      abrirDrill({ titulo: ca.titulo, pintar: async cu => {
        cu.append(el(`<p>${esc(ca.tesis)}</p>`));
        if ((ca.detras || []).length) cu.append(el(`<table class="t"><tbody>${ca.detras.map(d => `<tr><td>${esc(d.t)}</td><td class="n"><b>${esc(typeof d.v === "number" ? nf(d.v, 2) : d.v)}</b> ${esc(d.u || "")}</td><td class="mut">${esc(d.d || "")}</td></tr>`).join("")}</tbody></table>`));
        if ((ca.serie || []).length) {
          const ks = Object.keys(ca.serie[0]).filter(k => k !== "ej"), c = C(), pal = [c.s1, c.s3, c.s2, c.s4, c.s7];
          const gg = el(`<div class="graf"></div>`); cu.append(gg);
          grafD(gg, { tooltip: { valueFormatter: v => nf(v, 2) }, xAxis: { type: "category", data: ca.serie.map(s => EJ(s.ej)) }, yAxis: { type: "value" }, series: ks.map((k, j) => ({ name: k.replace(/_/g, " "), type: "line", data: ca.serie.map(s => s[k]), lineStyle: { color: pal[j % 5], width: 2.2 }, itemStyle: { color: pal[j % 5] } })) });
        }
        cu.append(el(`<div class="acc">${(ca.abrir || []).map(([v, t]) => irApp(v, t)).join("")}</div>`));
      } });
    });
  });

  L(2, "cintas", "A dónde va cada dólar", r => {
    const u = D.u;
    r.append(el(`<div>${lam("2 · El diagnóstico", "A dónde va cada dólar que entra", `De ${M(u.ventas + u.servicios_y_bonif)} que entraron en el ${EJ(u.ej)}, el ${P((u.costo_insumos + u.costo_granos) / (u.ventas + u.servicios_y_bonif), 0)} se fue en mercadería y el ${P(u.gastos_estructura / (u.ventas + u.servicios_y_bonif), 0)} en estructura: quedó ${M(u.ebit, 2)} de resultado operativo, contra ${M(u.cargo, 1)} que cuesta el capital.`)}</div>`));
    const w = el(`<div class="g2"><div class="tj"><div class="graf alto"></div></div><div class="tj"><h3>El resultado operativo contra el costo del capital</h3><div class="graf"></div><div class="acc">${irApp("estados", "Estados financieros")}${irApp("pyg-arbol", "Árbol del resultado")}</div></div></div>`);
    r.append(w);
    const c = C(), [g1, g2] = w.querySelectorAll(".graf");
    const nodos = [["Venta de insumos", c.s5], ["Venta de granos", c.s4], ["Servicios y bonificaciones", c.s7], ["Ingresos", c.s1], ["Costo de insumos", c.mut], ["Costo de granos", c.mut], ["Estructura", c.s2], ["Resultado operativo", c.pos]];
    const links = [["Venta de insumos", "Ingresos", u.ventas_insumos], ["Venta de granos", "Ingresos", u.ventas_granos], ["Servicios y bonificaciones", "Ingresos", u.servicios_y_bonif],
      ["Ingresos", "Costo de insumos", u.costo_insumos], ["Ingresos", "Costo de granos", u.costo_granos], ["Ingresos", "Estructura", u.gastos_estructura], ["Ingresos", "Resultado operativo", Math.max(0.01, u.ebit)]];
    const tot = u.ventas + u.servicios_y_bonif;
    graf(g1, { legend: false, tooltip: { trigger: "item", formatter: q => q.dataType === "edge" ? `<b>${esc(q.data.source)} → ${esc(q.data.target)}</b><br>${M(q.data.value)} · ${nf(q.data.value / tot * 100, 1)} centavos de cada dólar` : `<b>${esc(q.name)}</b><br>${M(q.value)}` },
      series: [{ type: "sankey", left: 190, right: 200, levels: [{ depth: 0, label: { position: "left" } }], nodeGap: 16, nodeWidth: 16, layoutIterations: 0, emphasis: { focus: "adjacency" }, lineStyle: { color: "gradient", opacity: .42, curveness: .5 },
        label: { color: c.text, fontSize: 12.5, formatter: q => `${q.name}  ${nf(q.value, 1)}` }, data: nodos.map(([name, color]) => ({ name, itemStyle: { color } })), links: links.map(([source, target, value]) => ({ source, target, value })) }] })
      .on("click", q => { if (q.dataType === "node" && q.name === "Estructura") { const [d, h] = ejMeses(u.ej); abrirDrill(nivelExplorador({ titulo: "Estructura " + EJ(u.ej), nivel: "gcc", desde: d, hasta: h })); } });
    cascada(g2, [{ n: "Resultado operativo", v: u.ebit, total: true }, { n: "Financiación de proveedores", v: (u.rep_musd || {})["Financiación de proveedores"] }, { n: "Rentas de la macro", v: sum(Object.values(u.norep_musd || {})) },
      { n: "Impuesto 35 %", v: u.nopat - u.ebit - (u.rep_musd || {})["Financiación de proveedores"] - sum(Object.values(u.norep_musd || {})) }, { n: "NOPAT", v: u.nopat, total: true },
      { n: "Cargo por el capital", v: -u.cargo }, { n: "Subsidio de proveedores", v: u.subsidio }, { n: "EVA", v: u.eva, total: true }]);
  });

  // ---------------------------------------------------------------- 3. por dentro
  L(3, "plazas", "Las plazas", r => {
    const Z = D.plz;
    r.append(el(`<div>${lam("3 · Por dentro", "Cada plaza y cada negocio en un solo gráfico", `Real del ${Z ? EJ(Z.ej) : "último ejercicio"}. Horizontal: venta. Vertical: ROIC. Tamaño: capital invertido. Color: EVA (verde crea, rojo destruye). La línea punteada es el WACC: lo que queda abajo destruye valor. Tocá una burbuja para abrir su estructura cuenta por cuenta.`)}</div>`));
    if (!Z) { r.append(el(falta("plz"))); return; }
    const pl = Z.plazas.filter(p => p.capital > 0);
    const w = el(`<div class="g2"><div class="tj">${concepto(`<p>Cada plaza lleva su parte de la estructura central (por el criterio de cada área) y su parte del capital: sus propios deudores, el stock y los proveedores por su costo, los bienes de uso por su venta.</p>`,
      `EVA plaza = (EBIT + financiación de proveedores) × (1 − t) − WACC × capital + subsidio`,
      `Las plazas y negocios suman ${Mu(sum(Z.plazas.map(p => p.eva)), 2)}; las rentas de la macro y otras diferencias que no se asignan, ${Mu((Z.sin_asignar || {}).eva, 2)}: total ${Mu(Z.eva_empresa, 2)}, el EVA de la empresa.`)}
      <div class="acc">${irApp("rentabilidad", "Rentabilidad")}${irApp("analisis", "Análisis por entidad")}${irApp("ppto-org", "Presupuesto por organigrama")}</div></div>
      <div class="tj"><div class="graf alto"></div></div></div>`); r.append(w);
    const c = C(), mx = Math.max(...pl.map(p => p.capital), 1), W = Z.wacc;
    graf(w.querySelector(".graf"), { legend: false, grid: { left: 60, bottom: 50, right: 40 },
      tooltip: { trigger: "item", formatter: q => { const p = pl[q.dataIndex]; return `<b>${esc(p.entidad)}</b>${fila("Venta", c.t2, Mu(p.ventas, 2))}${fila("Margen bruto", c.t2, Mu(p.margen_bruto, 2))}${fila("Estructura central asignada", c.t2, Mu(p.estructura_central, 2))}${fila("EBIT", c.t2, Mu(p.ebit, 2))}${fila("Capital", c.t2, Mu(p.capital, 2))}${fila("ROIC", c.t2, P(p.roic))}${fila("EVA", p.eva >= 0 ? c.pos : c.neg, Mu(p.eva, 2))}<div style="color:${c.acc};margin-top:4px">Tocá para abrir su estructura</div>`; } },
      xAxis: { type: "log", min: 2e5, name: "venta (USD, escala logarítmica)", nameLocation: "middle", nameGap: 30, axisLabel: { formatter: v => nf(v / 1e6, v < 1e6 ? 1 : 0) + " M" } },
      yAxis: { type: "value", name: "ROIC", axisLabel: { formatter: v => nf(v * 100, 0) + " %" } },
      series: [{ type: "scatter", data: pl.map(p => [Math.max(p.ventas, 1e5), p.roic, p.capital, p.eva]), symbolSize: d => 10 + 38 * Math.sqrt(Math.max(.1, d[2]) / mx), labelLayout: { moveOverlap: "shiftY", hideOverlap: false }, labelLine: { show: true, lineStyle: { color: C().mut } },
        itemStyle: { color: q => q.data[3] >= 0 ? c.pos : c.neg, opacity: .78, borderColor: c.sur, borderWidth: 1.5 },
        label: { show: true, formatter: q => pl[q.dataIndex].entidad, position: "right", fontSize: 11.5, color: c.text },
        markLine: { silent: true, symbol: "none", lineStyle: { type: "dashed", color: c.s8, width: 2 }, label: { formatter: "WACC " + P(W), color: c.s8 }, data: [{ yAxis: W }] } }] })
      .on("click", q => { const p = pl[q.dataIndex]; const [d, h] = ejMeses(Z.ej); abrirDrill(nivelExplorador({ titulo: p.entidad + ": estructura " + EJ(Z.ej), nivel: "clave", entidad: p.entidad, desde: d, hasta: h })); });
    const tb = Z.plazas.slice().sort((a, b) => b.eva - a.eva);
    const g2 = el(`<div class="tj" style="margin-top:18px"><h3>EVA por plaza y negocio · ${EJ(Z.ej)}</h3><div class="t2">Millones de USD. La última barra es lo que no se asigna a ninguna plaza.</div><div class="graf"></div></div>`); r.append(g2);
    const filas = [...tb.map(p => ({ n: p.entidad, v: p.eva / 1e6, nota: `ROIC ${P(p.roic)} · capital ${Mu(p.capital, 1)} · venta ${Mu(p.ventas, 1)}` })), { n: "Sin asignar (macro)", v: (Z.sin_asignar || {}).eva / 1e6, nota: "Rentas de la macro y diferencias que no se asignan a plazas" }, { n: "EVA de la empresa", v: Z.eva_empresa / 1e6, total: true }];
    cascada(g2.querySelector(".graf"), filas, { unidad: x => M(x, 2) });
  });

  // ---------------------------------------------------------------- 3b. entorno, zonas, vendedores y clientes (módulos Mercado y Comercial)
  const cache = {};
  const lazy = (k, u) => cache[k] || (cache[k] = api(u).catch(e => { delete cache[k]; throw e; }));
  const espera = (r, txt) => { const h = el(`<div class="tj"><div class="cargando">${esc(txt)}</div></div>`); r.append(h); return h; };

  L(3, "entorno", "El entorno de la campaña", r => {
    r.append(el(`<div>${lam("3 · Por dentro · Entorno", "¿La campaña viene a favor o en contra?", "Cada indicador público que mueve el negocio de DESAB (precios de granos, insumos, dólar, tasas, crédito, inflación, actividad y clima), leído de su fuente oficial con la frecuencia con que se publica, con su variación y por qué influye. Tocá un indicador para ver su evolución.")}</div>`));
    const h = espera(r, "Leyendo BCRA, INDEC, A3, Banco Mundial y clima…");
    lazy("tab", "/api/mercado/tablero").then(T => {
      h.remove();
      const c = C(), colE = { favor: c.pos, a_favor: c.pos, contra: c.neg, en_contra: c.neg, neutro: c.s4 };
      const ge = el(`<div class="g2"><div class="tj"><h3>Balance del entorno</h3><div class="t2">${esc(T.lectura || "")}</div><div class="graf bajo"></div>
        <div class="acc"><span class="chip ok">${T.puntos.a_favor} a favor</span><span class="chip no">${T.puntos.en_contra} en contra</span><span class="chip av">${T.puntos.neutro} neutros</span></div>${irApp("mercado-tablero", "Tablero de la campaña")}</div>
        <div class="tj"><h3>Los que más pesan</h3><div id="claves"></div></div></div>`);
      r.append(ge);
      graf(ge.querySelector(".graf"), { legend: false, series: [{ type: "gauge", min: -1, max: 1, startAngle: 200, endAngle: -20, radius: "95%", center: ["50%", "65%"],
        axisLine: { lineStyle: { width: 18, color: [[0.4, c.neg], [0.6, c.s4], [1, c.pos]] } }, pointer: { width: 5, itemStyle: { color: c.text } }, axisTick: { show: false }, splitLine: { show: false },
        axisLabel: { show: false }, detail: { formatter: v => (v >= 0 ? "+" : "") + nf(v * 100, 0), fontSize: 30, fontWeight: 800, color: c.text, offsetCenter: [0, "10%"] }, data: [{ value: T.balance }] }] });
      const tarjeta = x => `<div class="ind" data-id="${esc(x.id)}" style="border-left:4px solid ${colE[x.estado] || c.mut}"><div class="h"><span>${tip(x.n, (x.como || "") + (x.razon ? " · " + x.razon : ""), x.fuente || "")}</span><span class="mut">${esc(x.fecha || "")}</span></div>
        <div class="v">${typeof x.ultimo === "number" ? nf(x.ultimo, Math.abs(x.ultimo) < 10 ? 2 : 0) : esc(x.ultimo ?? "–")} <span class="mut" style="font-size:12px;font-weight:500">${esc(x.u || "")}</span></div>
        <div class="mut" style="font-size:12px">${x.var_anio != null ? "interanual " + (x.var_anio >= 0 ? "+" : "") + P(x.var_anio) : ""}${x.var_mes != null ? " · mes " + (x.var_mes >= 0 ? "+" : "") + P(x.var_mes) : ""}</div></div>`;
      ge.querySelector("#claves").innerHTML = `<div class="grilla-ind">${(T.claves || []).map(tarjeta).join("")}</div>`;
      Object.entries(T.grupos || {}).forEach(([g, xs]) => r.append(el(`<div class="tj" style="margin-top:16px"><h3>${esc(g)}</h3><div class="grilla-ind" style="margin-top:8px">${xs.map(tarjeta).join("")}</div></div>`)));
      r.querySelectorAll(".ind[data-id]").forEach(d => d.onclick = () => abrirDrill(indicadorMercado(d.dataset.id, [...Object.values(T.grupos || {}).flat(), ...(T.claves || [])].find(x => x.id === d.dataset.id))));
      r.append(el(`<div class="acc">${irApp("mercado-indicadores", "Indicadores y su influencia")}${irApp("mercado-fuentes", "Fuentes y actualización")}</div>`));
    }).catch(e => { h.outerHTML = falta("tab", "El módulo de mercado no respondió: " + e.message); });
  });
  function indicadorMercado(id, x) {
    return { titulo: x ? x.n : id, pintar: async cu => {
      if (x) cu.append(el(`<p>${esc(x.como || "")}</p><p class="mut">${esc(x.razon || "")} · fuente: ${esc(x.fuente || "")}</p>`));
      const R = await api("/api/mercado/indicadores?series=1&ids=" + encodeURIComponent(id));
      const it = (R.indicadores || R.items || [R])[0] || {};
      const s = it.serie || it.series || [];
      const pts = Array.isArray(s) ? s.map(p => Array.isArray(p) ? p : [p.fecha || p.x || p.mes, p.valor ?? p.v ?? p.y]) : Object.entries(s);
      if (!pts.length) { cu.append(el(`<div class="aviso">Sin serie para graficar.</div>`)); return; }
      const g = el(`<div class="graf"></div>`); cu.append(g);
      const c = C();
      grafD(g, { tooltip: { valueFormatter: v => nf(v, 2) }, xAxis: { type: "category", data: pts.map(p => p[0]) }, yAxis: { type: "value", scale: true }, dataZoom: [{ type: "inside" }],
        series: [{ type: "line", name: it.n || id, data: pts.map(p => p[1]), showSymbol: false, lineStyle: { width: 2.2, color: c.s1 }, areaStyle: { opacity: .08 } }] });
      if ((it.relaciones || []).length) cu.append(el(`<p class="mut">Relación con la venta de DESAB: ${it.relaciones.map(z => esc(z.texto || z.txt || JSON.stringify(z))).join(" · ")}</p>`));
    } };
  }

  L(3, "zonas", "Mapa por zona", r => {
    r.append(el(`<div>${lam("3 · Por dentro · Zonas", "Dónde vende DESAB, cuánto del mercado tiene y dónde crea valor", "Zona de influencia de cada plaza (40 km), sobre los departamentos del IGN. El mercado de cada zona sale del área sembrada (MAGyP) por el gasto en insumos por hectárea de su región; la participación es la venta de insumos de DESAB sobre ese mercado. Elegí qué colorear y tocá un departamento o una plaza.")}</div>`));
    const h = espera(r, "Armando el mapa de zonas…");
    Promise.all([lazy("mapa", "/api/mercado/mapa"), lazy("geo", "/api/mercado/geo")]).then(([MP, GEO]) => {
      h.remove();
      const c = C(), Z = D.plz;
      const evaPl = {}; (Z ? Z.plazas : []).forEach(p => evaPl[p.entidad] = p);
      const props = (GEO.features || [])[0] ? Object.keys(GEO.features[0].properties || {}) : [];
      const claves = Object.keys(MP.deptos || {});
      const prop = props.find(k => GEO.features.some(f => claves.includes(String(f.properties[k])))) || props[0];
      GEO.features.forEach(f => { f.properties._id = String(f.properties[prop]); });
      echarts.registerMap("desab_deptos", GEO);
      // EVA de cada departamento con el EVA real reconciliado de su plaza (margen EVA de la plaza × venta del departamento)
      const plazasDe = d => (Array.isArray(d.plazas) ? d.plazas : Object.keys(d.plazas || {})).map(x => typeof x === "object" ? x.plaza : x);
      // EVA del departamento = Σ EVA real de cada plaza × la parte de la venta de esa plaza que cae en el departamento
      const evaDep = d => { const ps = (Array.isArray(d.plazas) ? d.plazas : []).filter(x => x && evaPl[x.plaza]); if (!ps.length) return null; return ps.reduce((s, x) => s + evaPl[x.plaza].eva * (x.peso ?? 0), 0); };
      const deps = Object.entries(MP.deptos || {}).map(([id, d]) => ({ id, ...d, eva_r: evaDep(d) }));
      const modos = { venta: ["Venta de DESAB (USD)", d => d.venta, v => Mu(v, 2)], part: ["Participación de mercado", d => d.participacion, v => P(v)], eva: ["EVA real (USD)", d => d.eva_r, v => Mu(v, 2)], mercado: ["Mercado de insumos (USD)", d => d.mercado, v => Mu(v, 1)] };
      const w = el(`<div class="g2"><div class="tj" id="zlado"></div><div class="tj"><div class="acc" id="zmodo" style="margin:0 0 6px"></div><div class="graf" style="height:600px"></div></div></div>`); r.append(w);
      const lado = w.querySelector("#zlado"), gdiv = w.querySelector(".graf");
      const tt = x => x && typeof x === "object" ? x.total : x;
      const pl = Object.entries(MP.plazas || {}).map(([n, p]) => ({ n, ...p, mercado_r: p.mercado, part_r: p.participacion, mercado: tt(p.mercado), participacion: tt(p.participacion), eva_r: evaPl[n] ? evaPl[n].eva : null }));
      const tot = MP.totales || {};
      lado.innerHTML = concepto(`<p>${esc(MP.periodo_txt || "")}. Campaña de área sembrada ${esc(MP.campania || "")}.</p><p>Los círculos son las plazas: tamaño = venta; color = EVA real reconciliado con la empresa.</p>`, `Participación = venta de insumos de la zona ÷ (área sembrada × gasto en insumos por ha)`,
        pl.length ? `Mercado de las zonas ${Mu(pl.reduce((s, p) => s + (p.mercado || 0), 0), 0)}; DESAB vende ${Mu(pl.reduce((s, p) => s + (p.venta_insumos || 0), 0), 1)}: ${P(pl.reduce((s, p) => s + (p.venta_insumos || 0), 0) / Math.max(1, pl.reduce((s, p) => s + (p.mercado || 0), 0)))} de participación.` : "") +
        `<table class="t" style="margin-top:10px"><thead><tr><th>Plaza</th><th>Venta</th><th>Particip.</th><th>EVA</th></tr></thead><tbody>${pl.sort((a, b) => (b.venta || 0) - (a.venta || 0)).map(p => `<tr class="clic" data-p="${esc(p.n)}"><td>${esc(p.n)}</td><td class="n">${Mu(p.venta, 1)}</td><td class="n">${P(p.participacion)}</td><td class="n ${p.eva_r >= 0 ? "pos" : "neg"}">${Mu(p.eva_r, 2)}</td></tr>`).join("")}</tbody></table>
        <div class="acc">${irApp("mercado-mapa", "Mapa por zona (app)")}${irApp("mercado-competencia", "Competencia y mercado")}</div>`;
      let modo = "venta", ch = null;
      const pintar = () => {
        const [tit, f, fm] = modos[modo];
        const vals = deps.map(f).filter(v => v != null && isFinite(v));
        const mx = Math.max(...vals.map(Math.abs), 1), mn = modo === "eva" ? -mx : Math.min(0, ...vals);
        if (ch) ch.dispose(), vivos.delete(ch);
        const mxv = Math.max(...pl.map(p => p.venta || 0), 1);
        ch = graf(gdiv, { legend: false, tooltip: { trigger: "item", formatter: q => {
            if (q.seriesType === "scatter") { const p = pl[q.dataIndex]; return `<b>${esc(p.n)}</b> (${esc(p.localidad || "")})${fila("Venta", c.t2, Mu(p.venta, 2))}${fila("Margen", c.t2, P(p.margen_pct))}${fila("Participación", c.t2, P(p.participacion))}${fila("EVA real", p.eva_r >= 0 ? c.pos : c.neg, Mu(p.eva_r, 2))}<div style="color:${c.acc}">Tocá para abrir</div>`; }
            const d = deps.find(x => x.id === q.name); if (!d) return esc(q.name);
            return `<b>${esc(d.nombre || d.id)}</b>${fila("Plazas", c.t2, esc(plazasDe(d).join(", ") || "–"))}${fila("Venta DESAB", c.t2, Mu(d.venta, 2))}${fila("Mercado", c.t2, Mu(d.mercado, 1))}${fila("Participación", c.t2, P(d.participacion))}${fila("EVA real", (d.eva_r || 0) >= 0 ? c.pos : c.neg, Mu(d.eva_r, 2))}`; } },
          visualMap: { min: mn, max: modo === "eva" ? mx : Math.max(...vals, 1), left: 10, bottom: 10, calculable: true, text: [tit, ""], textStyle: { color: c.t2 }, formatter: v => fm(v),
            inRange: { color: modo === "eva" ? [c.neg, "#f1f5f9", c.pos] : ["#e0ecff", c.s5, c.s1] }, outOfRange: { color: css("--surface-3") }, seriesIndex: 0 },
          geo: { map: "desab_deptos", nameProperty: "_id", roam: true, zoom: 1.6, center: [-63.3, -34.0], scaleLimit: { min: 1, max: 12 }, itemStyle: { areaColor: css("--surface-3"), borderColor: c.sur, borderWidth: .6 }, emphasis: { itemStyle: { areaColor: c.s4 }, label: { show: false } } },
          series: [{ type: "map", geoIndex: 0, itemStyle: { areaColor: css("--surface-3"), color: css("--surface-3") }, data: deps.filter(d => f(d) != null && isFinite(f(d))).map(d => ({ name: d.id, value: f(d) })) },
            { type: "scatter", coordinateSystem: "geo", data: pl.filter(p => p.lon).map(p => ({ value: [p.lon, p.lat, p.venta], itemStyle: { color: p.eva_r >= 0 ? c.pos : c.neg, borderColor: "#fff", borderWidth: 2 } })),
              symbolSize: v => 10 + 30 * Math.sqrt((v[2] || 0) / mxv), label: { show: true, formatter: q => pl.filter(p => p.lon)[q.dataIndex].n, position: "right", fontSize: 11, color: c.text, fontWeight: 650 }, zlevel: 2 }] });
        ch.on("click", q => { if (q.seriesType === "scatter") abrirDrill(plazaZona(pl.filter(p => p.lon)[q.dataIndex])); else { const d = deps.find(x => x.id === q.name); if (d) abrirDrill(deptoZona(d)); } });
      };
      w.querySelector("#zmodo").innerHTML = Object.entries(modos).map(([k, [t]]) => `<button class="bt${k === modo ? " pri" : ""}" data-m="${k}">${esc(t)}</button>`).join("");
      w.querySelectorAll("#zmodo button").forEach(b => b.onclick = () => { modo = b.dataset.m; w.querySelectorAll("#zmodo button").forEach(x => x.classList.toggle("pri", x === b)); pintar(); });
      lado.querySelectorAll("tr[data-p]").forEach(t => t.onclick = () => abrirDrill(plazaZona(pl.find(p => p.n === t.dataset.p))));
      pintar();
      const fuera = Object.keys(evaPl).filter(n => !MP.plazas[n]);
      if (fuera.length) r.append(el(`<div class="nota-pie">Fuera del mapa (sin localidad única o no geográficos): ${esc(fuera.join(", "))}. El EVA real de los departamentos usa el margen EVA reconciliado de su plaza.</div>`));
    }).catch(e => { h.outerHTML = falta("mapa", "El mapa no respondió: " + e.message); });
  });
  function plazaZona(p) {
    return { titulo: p.n, pintar: async cu => {
      cu.append(el(`<div class="kp">${kpi("Venta", Mu(p.venta, 2), "insumos " + Mu(p.venta_insumos, 2), "--s5")}${kpi("Margen", P(p.margen_pct), "", "--s3")}${kpi("Mercado de su zona", Mu(p.mercado, 1), nf((p.area_ha || 0) / 1000, 0) + " mil ha", "--s7")}${kpi("Participación", P(p.participacion), "", "--s4")}${kpi("EVA real", Mu(p.eva_r, 2), "reconciliado con la empresa", p.eva_r >= 0 ? "--s3" : "--s8")}</div>`));
      const pr = p.part_r && typeof p.part_r === "object" ? p.part_r : null, mr = p.mercado_r && typeof p.mercado_r === "object" ? p.mercado_r : null;
      if (pr) cu.append(el(`<table class="t"><thead><tr><th>Rubro</th><th>Mercado de la zona</th><th>Participación de DESAB</th></tr></thead><tbody>${Object.keys(pr).map(k => `<tr><td>${esc(k)}</td><td class="n">${Mu((mr || {})[k], 1)}</td><td class="n"><b>${P(pr[k])}</b></td></tr>`).join("")}</tbody></table>`));
      const rub = p.rubros || {};
      const ks = Object.keys(rub);
      if (ks.length) { const g = el(`<div class="graf bajo"></div>`); cu.append(g); const c = C(); const val = k => typeof rub[k] === "object" ? (rub[k].venta ?? rub[k].v) : rub[k];
        grafD(g, { tooltip: { valueFormatter: v => Mu(v, 2) }, xAxis: { type: "category", data: ks }, yAxis: { type: "value", axisLabel: { formatter: v => nf(v / 1e6, 1) } }, series: [{ type: "bar", name: "Venta", data: ks.map(val), itemStyle: { color: c.s5, borderRadius: 4 } }] }); }
      const comp = p.competidores || [];
      cu.append(el(`<h3 style="margin-top:14px">Competidores cerca (${comp.length})</h3><table class="t"><tbody>${comp.map(x => `<tr><td><b>${esc(x.nombre || x.n)}</b></td><td>${esc(x.tipo || "")}</td><td>${esc(x.localidad || "")}${x.km != null ? " · " + nf(x.km, 0) + " km" : ""}</td><td>${x.url || x.fuente ? `<a href="${esc(x.url || x.fuente)}" target="_blank" rel="noopener">fuente</a>` : ""}</td></tr>`).join("") || `<tr><td class="mut">Sin competidores relevados en el radio.</td></tr>`}</tbody></table>`));
      cu.append(el(`<div class="acc">${irApp("zonas-comerciales", "Vendedores de la zona")}${irApp("mercado-mapa", "Mapa por zona")}</div>`));
    } };
  }
  function deptoZona(d) {
    return { titulo: d.nombre || d.id, pintar: async cu => {
      cu.append(el(`<div class="kp">${kpi("Venta de DESAB", Mu(d.venta, 2), (Array.isArray(d.plazas) ? d.plazas : Object.keys(d.plazas || {})).join(", "), "--s5")}${kpi("Mercado de insumos", Mu(d.mercado, 1), nf((d.area_ha || 0) / 1000, 0) + " mil ha sembradas", "--s7")}${kpi("Participación", P(d.participacion), "", "--s4")}${kpi("EVA real", Mu(d.eva_r, 2), "", (d.eva_r || 0) >= 0 ? "--s3" : "--s8")}</div>`));
      const mr = d.mercado_rubros || {};
      if (Object.keys(mr).length) cu.append(el(`<table class="t"><thead><tr><th>Rubro</th><th>Mercado estimado</th></tr></thead><tbody>${Object.entries(mr).map(([k, v]) => `<tr><td>${esc(k)}</td><td class="n">${Mu(typeof v === "object" ? v.v ?? v.mercado : v, 2)}</td></tr>`).join("")}</tbody></table>`));
    } };
  }

  L(3, "vendedores", "Los vendedores", r => {
    r.append(el(`<div>${lam("3 · Por dentro · Vendedores", "Quién vende, quién retiene y quién crea valor", "Últimos 12 meses, con el vendedor de cada factura leído del ERP. El índice de eficiencia combina venta, margen, contribución después del costo del crédito, crecimiento, retención y renovación de clientes. Tocá un vendedor para ver su ficha.")}</div>`));
    const h = espera(r, "Armando el ranking de vendedores…");
    lazy("com", "/api/comercial/resumen").then(R => {
      h.remove();
      const c = C(), V = R.vendedores.filter(v => (v.ltm || {}).venta >= (R.min_rank || 150000) && v.nombre);
      const top = V.slice().sort((a, b) => b.ltm.venta - a.ltm.venta).slice(0, 15);
      const w = el(`<div class="g2i"><div class="tj"><h3>Ranking por venta · los 15 primeros</h3><div class="t2">Color: índice de eficiencia (verde alto, rojo bajo).</div><div class="graf alto"></div></div>
        <div class="tj"><h3>Eficiencia: crecer contra crear valor</h3><div class="t2">Horizontal: crecimiento en los mismos meses. Vertical: contribución después del crédito (% de la venta). Tamaño: venta. Color: índice.</div><div class="graf alto"></div></div></div>`); r.append(w);
      const [g1, g2] = w.querySelectorAll(".graf");
      const colI = i => i == null ? c.mut : i >= 60 ? c.pos : i >= 45 ? c.s4 : c.neg;
      const tipV = v => `<b>${esc(v.nombre)}</b> · ${esc(v.plaza || "")}${fila("Venta 12 m", c.t2, Mu(v.ltm.venta, 2))}${fila("Crecimiento", c.t2, P(v.ltm.crec))}${fila("Margen bruto", c.t2, P(v.ltm.mb_pct))}${fila("Contribución después del crédito", c.t2, P(v.ltm.contrib_pct))}${fila("Plazo medio", c.t2, nf(v.ltm.plazo, 0) + " días")}${fila("Clientes activos", c.t2, nf(v.ltm.activos))}${fila("NRR", c.t2, P((v.rel || {}).nrr, 0))}${fila("EVA de la cartera", (v.ltm.eva || 0) >= 0 ? c.pos : c.neg, Mu(v.ltm.eva, 2))}${fila("Índice", colI(v.indice), nf(v.indice, 0))}<div style="color:${c.acc}">Tocá para ver la ficha</div>`;
      graf(g1, { legend: false, grid: { left: 10, right: 70, top: 10 }, tooltip: { trigger: "item", formatter: q => tipV(top[q.dataIndex]) },
        xAxis: { type: "value", axisLabel: { formatter: v => nf(v / 1e6, 0) + " M" } }, yAxis: { type: "category", inverse: true, data: top.map((v, i) => `${i < 3 ? ["🥇", "🥈", "🥉"][i] + " " : ""}${v.nombre}`), axisLabel: { fontSize: 11.5 } },
        series: [{ type: "bar", data: top.map(v => ({ value: v.ltm.venta, itemStyle: { color: colI(v.indice), borderRadius: 4 } })), label: { show: true, position: "right", formatter: q => Mu(q.value, 1), fontSize: 11 } }] })
        .on("click", q => abrirDrill(fichaVendedor(top[q.dataIndex])));
      const mx = Math.max(...V.map(v => v.ltm.venta));
      graf(g2, { legend: false, grid: { left: 60, bottom: 50 }, tooltip: { trigger: "item", formatter: q => tipV(V[q.dataIndex]) },
        xAxis: { type: "value", name: "crecimiento", nameLocation: "middle", nameGap: 30, axisLabel: { formatter: v => nf(v * 100, 0) + " %" } }, yAxis: { type: "value", name: "contribución después del crédito", axisLabel: { formatter: v => nf(v * 100, 0) + " %" } },
        series: [{ type: "scatter", data: V.map(v => [Math.max(-1, Math.min(2, v.ltm.crec ?? 0)), v.ltm.contrib_pct, v.ltm.venta]), symbolSize: d => 8 + 34 * Math.sqrt(d[2] / mx),
          itemStyle: { color: q => colI(V[q.dataIndex].indice), opacity: .8, borderColor: c.sur }, labelLayout: { hideOverlap: true },
          label: { show: true, formatter: q => V[q.dataIndex].ltm.venta > mx * .35 ? V[q.dataIndex].nombre.split(" ")[0] : "", position: "top", fontSize: 10.5, color: c.t2 },
          markLine: { silent: true, symbol: "none", lineStyle: { type: "dashed", color: c.mut }, data: [{ xAxis: 0 }, { yAxis: 0 }] } }] })
        .on("click", q => abrirDrill(fichaVendedor(V[q.dataIndex])));
      const hz = (R.hallazgos || []).slice(0, 6);
      if (hz.length) r.append(el(`<div class="tj" style="margin-top:16px"><h3>Lo que muestran los datos</h3><ul style="margin:6px 0 0;padding-left:18px">${hz.map(x => `<li style="margin:4px 0">${esc(typeof x === "string" ? x : x.t || x.texto || "")}</li>`).join("")}</ul></div>`));
      r.append(el(`<div class="acc">${irApp("vendedores", "Vendedores: ranking y eficiencia")}${irApp("vendedor-ficha", "Ficha del vendedor")}</div>`));
    }).catch(e => { h.outerHTML = falta("com", "El módulo comercial no respondió: " + e.message); });
  });
  function fichaVendedor(v) {
    return { titulo: v.nombre, pintar: async cu => {
      const l = v.ltm || {}, rl = v.rel || {};
      cu.append(el(`<div class="kp">${kpi("Venta 12 m", Mu(l.venta, 2), "crecimiento " + P(l.crec), "--s5")}${kpi("Margen bruto", P(l.mb_pct), "", "--s3")}${kpi("Contribución después del crédito", P(l.contrib_pct), "plazo " + nf(l.plazo, 0) + " días", "--s4")}${kpi("Clientes", nf(l.activos), "renovación " + P(rl.renov, 0), "--s7")}${kpi("EVA de la cartera", Mu(l.eva, 2), "índice " + nf(v.indice, 0), (l.eva || 0) >= 0 ? "--s3" : "--s8")}</div>`));
      const pz = v.plazos || {};
      if (Object.keys(pz).length) { const g = el(`<div class="graf bajo"></div>`); cu.append(g); const c = C();
        grafD(g, { legend: false, tooltip: { trigger: "item", formatter: q => `${esc(q.name)}: ${Mu(q.value, 2)} (${nf(q.percent, 0)} %)` }, series: [{ type: "pie", radius: ["45%", "75%"], data: Object.entries(pz).map(([k, x]) => ({ name: k, value: typeof x === "object" ? x.venta ?? x.v : x })), label: { color: c.t2 }, itemStyle: { borderColor: c.sur, borderWidth: 2 } }] }); }
      cu.append(el(`<table class="t"><tbody><tr><td>Clientes tradicionales</td><td class="n">${nf(rl.trad)}</td><td>retenidos ${P(rl.ret_trad, 0)}</td></tr><tr><td>Nuevos en el último ejercicio</td><td class="n">${nf(rl.nuevos_eu)}</td><td>${Mu(rl.venta_nuevos_eu, 2)}</td></tr><tr><td>Perdidos</td><td class="n">${nf(rl.perdidos)}</td><td>${Mu(rl.venta_perdida, 2)}</td></tr><tr><td>En riesgo</td><td class="n">${nf(rl.riesgo)}</td><td>${Mu(rl.venta_riesgo, 2)}</td></tr><tr><td>NRR / GRR</td><td class="n">${P(rl.nrr, 0)}</td><td>${P(rl.grr, 0)}</td></tr></tbody></table>`));
      cu.append(el(`<div class="acc">${irApp("vendedor-ficha", "Abrir la ficha completa")}</div>`));
    } };
  }

  L(3, "clientes", "Clientes ganados y perdidos", r => {
    r.append(el(`<div>${lam("3 · Por dentro · Clientes", "Cada año se gana y se pierde casi un tercio de los clientes", "Por zona: cuántos clientes nuevos se ganaron, cuántos se recuperaron y cuántos se perdieron, y cuánta venta movió cada grupo. NRR = venta de los clientes del año anterior este año ÷ su venta del año anterior; GRR = lo mismo sin las ampliaciones.")}</div>`));
    const h = espera(r, "Midiendo la base de clientes…");
    lazy("com", "/api/comercial/resumen").then(R => {
      h.remove();
      const c = C(), F = R.flujos || [];
      const ej = Math.max(...F.filter(f => !/curso|fecha|ytd/i.test(f.etq || "")).map(f => f.ej));
      const tot = F.find(f => f.ej === ej && /total/i.test(f.plaza || "")) || null;
      const pz = F.filter(f => f.ej === ej && !/total/i.test(f.plaza || "")).sort((a, b) => (b.venta_ant || 0) - (a.venta_ant || 0));
      if (tot) r.append(el(`<div class="kp">${kpi("Clientes al inicio", nf(tot.activos_ini), EJ(ej), "--s1")}${kpi("Nuevos", "+" + nf(tot.nuevos), Mu(tot.venta_nuevos, 2), "--s3")}${kpi("Recuperados", "+" + nf(tot.recuperados), Mu(tot.venta_recuperados, 2), "--s5")}${kpi("Perdidos", "−" + nf(tot.perdidos), Mu(tot.venta_perdida, 2), "--s8")}${kpi("NRR · GRR", P(tot.nrr, 0) + " · " + P(tot.grr, 0), "", "--s7")}</div>`));
      const w = el(`<div class="g2"><div class="tj"><h3>Puente de la venta · ${EJ(ej)}</h3><div class="t2">De la venta del año anterior a la de este año, en millones de USD.</div><div class="graf"></div></div><div class="tj"><h3>Ganados y perdidos por zona · ${EJ(ej)}</h3><div class="t2">Cantidad de clientes. Tocá una zona para ver la lista.</div><div class="graf alto"></div></div></div>`); r.append(w);
      const [g1, g2] = w.querySelectorAll(".graf");
      if (tot) cascada(g1, [{ n: "Venta año anterior", v: tot.venta_ant / 1e6, total: true }, { n: "Perdidos", v: -(tot.venta_perdida || 0) / 1e6 }, { n: "Contracción", v: -(Math.abs(tot.contraccion || 0)) / 1e6 }, { n: "Ampliación", v: (tot.ampliacion || 0) / 1e6 },
        { n: "Recuperados", v: (tot.venta_recuperados || 0) / 1e6 }, { n: "Nuevos", v: (tot.venta_nuevos || 0) / 1e6 }, ...(Math.abs(tot.venta_otros || 0) > 1000 ? [{ n: "Otros", v: tot.venta_otros / 1e6 }] : []), { n: "Venta del año", v: tot.venta / 1e6, total: true }], { unidad: x => M(x, 2) });
      else g1.outerHTML = `<div class="aviso">Sin el total del ejercicio.</div>`;
      graf(g2, { grid: { left: 10, right: 50, top: 40 }, tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: qs => { const f = pz[qs[0].dataIndex]; return `<b>${esc(f.plaza)}</b>${fila("Nuevos", c.pos, nf(f.nuevos) + " · " + Mu(f.venta_nuevos, 2))}${fila("Recuperados", c.s5, nf(f.recuperados) + " · " + Mu(f.venta_recuperados, 2))}${fila("Perdidos", c.neg, nf(f.perdidos) + " · " + Mu(f.venta_perdida, 2))}${fila("NRR / GRR", c.t2, P(f.nrr, 0) + " / " + P(f.grr, 0))}`; } },
        xAxis: { type: "value" }, yAxis: { type: "category", inverse: true, data: pz.map(f => f.plaza) },
        series: [{ name: "Nuevos", type: "bar", stack: "c", data: pz.map(f => f.nuevos), itemStyle: { color: c.pos } }, { name: "Recuperados", type: "bar", stack: "c", data: pz.map(f => f.recuperados), itemStyle: { color: c.s5 } },
          { name: "Perdidos", type: "bar", stack: "c", data: pz.map(f => -f.perdidos), itemStyle: { color: c.neg }, label: { show: true, position: "left", formatter: q => nf(-q.value), fontSize: 11, color: c.t2 } }] })
        .on("click", q => { const f = pz[q.dataIndex]; abrirDrill(listaClientes(f.plaza)); });
      r.append(el(`<div class="acc">${irApp("clientes-flujo", "Clientes nuevos y perdidos")}${irApp("zonas-comerciales", "Zonas: venta, EVA y vendedores")}</div>`));
    }).catch(e => { h.outerHTML = falta("com", "El módulo comercial no respondió: " + e.message); });
  });
  function listaClientes(plaza) {
    return { titulo: "Clientes perdidos y nuevos · " + plaza, pintar: async cu => {
      const R = await lazy("com", "/api/comercial/resumen"), Ls = R.listas || {};
      const t = (k, tit) => { const xs = (Ls[k] || []).filter(x => x.plaza === plaza).slice(0, 15); return `<h3 style="margin-top:12px">${esc(tit)} (${xs.length})</h3><table class="t"><thead><tr><th>Cliente</th><th>Vendedor</th><th>Venta</th><th>Última compra</th></tr></thead><tbody>${xs.map(x => `<tr><td>${esc(x.nombre)}</td><td>${esc(x.vend_nombre || "–")}</td><td class="n">${Mu(x.venta, 2)}</td><td>${esc(x.ultima || "")}</td></tr>`).join("") || `<tr><td class="mut" colspan="4">Ninguno en la lista principal.</td></tr>`}</tbody></table>`; };
      cu.append(el(`<div>${t("perdidos_ej26", "Perdidos en el último ejercicio")}${t("nuevos_ej26", "Nuevos en el último ejercicio")}${t("riesgo", "En riesgo hoy")}</div>`));
    } };
  }

  L(3, "estructura", "La estructura por dentro", r => {
    const u = D.u, [d, h] = ejMeses(u.ej);
    r.append(el(`<div>${lam("3 · Por dentro", "La estructura, de la empresa a la factura", `${M(u.gastos_estructura)} de estructura en el ${EJ(u.ej)}. El explorador de la plataforma la abre por grupo de centros de costo, centro, cuenta y, al final, cada renglón contable leído del ERP en el momento. Tocá una barra para bajar un nivel; las migas de arriba vuelven.`)}</div>`));
    const host = el(`<div class="tj"><div id="exp-inline"></div><div class="acc">${irApp("analisis", "Análisis")}${irApp("presupuesto", "Presupuesto")}</div></div>`); r.append(host);
    const n = nivelExplorador({ titulo: "Estructura " + EJ(u.ej), nivel: "gcc", desde: d, hasta: h });
    const b = el(`<button class="bt pri">Abrir el explorador de la estructura</button>`); host.querySelector("#exp-inline").append(b);
    b.onclick = () => abrirDrill(n);
    host.querySelector("#exp-inline").append(el(`<p class="t2" style="margin-top:10px">Cada monto viaja con su porcentaje de la venta del mismo período. Es el mismo explorador que se abre desde cualquier gráfico de la plataforma.</p>`));
  });

  // ---------------------------------------------------------------- 4. el plan
  L(4, "soluciones", "Del EVA de hoy al del plan", r => {
    const K = D.causas;
    r.append(el(`<div>${lam("4 · El plan", "Cinco decisiones llevan el EVA de " + (K ? M(K.cierre.hoy, 1) : "–") + " a " + (K ? M(K.cierre.central, 2) : "–"), K ? `Escenario central. Rango: ${M(K.cierre.min, 2)} en el mínimo a ${M(K.cierre.max, 2)} en el máximo. Cada escalón es una decisión con su indicador y su meta; tocá un escalón para ver su rango y cómo se mide.` : "")}</div>`));
    if (!K) { r.append(el(falta("causas"))); return; }
    const w = el(`<div class="g2"><div class="tj"><h3>Cascada del EVA (millones de USD)</h3><div class="graf alto"></div></div><div class="tj" id="sol-l"></div></div>`); r.append(w);
    const cas = K.cascada.map(x => ({ ...x, n: x.n.length > 28 ? x.n.slice(0, 27) + "…" : x.n, nombre: x.n }));
    cascada(w.querySelector(".graf"), cas, { alClic: i => { const s = K.soluciones.find(z => z.t === K.cascada[i].n); if (s) abrirDrill(solucion(s)); } });
    w.querySelector("#sol-l").innerHTML = `<h3>Las decisiones</h3>${K.soluciones.map(s => `<div style="border-bottom:1px solid var(--line);padding:9px 0"><b>${esc(s.t)}</b><div class="t2">${esc(s.indicador)}: hoy ${esc(s.hoy)} → meta ${esc(s.meta)}</div><div><span class="chip ok">EVA ${M(s.eva[1], 2)}</span> <span class="chip">${esc(s.estado)}</span></div></div>`).join("")}<div class="acc">${irApp("causas", "Causas y soluciones")}</div>`;
  });
  function solucion(s) {
    return { titulo: s.t, pintar: async cu => {
      cu.append(el(`<div class="kp">${kpi("Mínimo", M(s.eva[0], 2), "EVA por año", "--s4")}${kpi("Central", M(s.eva[1], 2), "EVA por año", "--s3")}${kpi("Máximo", M(s.eva[2], 2), "EVA por año", "--s1")}</div>`));
      cu.append(el(`<table class="t"><tbody><tr><td>Cómo</td><td>${esc(s.como)}</td></tr><tr><td>Indicador</td><td>${esc(s.indicador)}</td></tr><tr><td>Hoy</td><td>${esc(s.hoy)}</td></tr><tr><td>Meta</td><td>${esc(s.meta)}</td></tr><tr><td>Nota</td><td>${esc(s.nota || "")}</td></tr><tr><td>Estado</td><td>${esc(s.estado)}</td></tr></tbody></table>`));
    } };
  }

  L(4, "presupuesto", "El presupuesto por organigrama", r => {
    const A = D.ppto;
    r.append(el(`<div>${lam("4 · El plan", "El presupuesto lo arma cada responsable, desde cada cliente", "La reformulación 2026/27: lo real hasta el último cierre (barras llenas) y el presupuesto después (punteado), construido cliente por cliente y cuenta por cuenta por cada persona del organigrama, con los hallazgos de la consultoría aplicados.")}</div>`));
    if (!A || !A.er) { r.append(el(falta("ppto"))); return; }
    const m = A.meta, E = A.er, nr = m.real.length, c = C();
    r.append(el(`<div class="kp">${kpi("Venta del ejercicio", Mu(sum(E.Ventas), 1), "real + presupuesto", "--s5")}${kpi("Margen bruto", Mu(sum(E["Margen bruto"]), 1), P(sum(E["Margen bruto"]) / sum(E.Ventas)) + " de la venta", "--s3")}${kpi("EBITDA", Mu(sum(E.EBITDA), 2), "", "--s4")}${kpi("Resultado neto", Mu(sum(E["Resultado neto"]), 2), "", sum(E["Resultado neto"]) >= 0 ? "--s3" : "--s8")}${kpi("Responsables", nf(A.nodos.length - 1), "cada uno con sus partidas", "--s7")}</div>`));
    const w = el(`<div class="g2i"><div class="tj"><h3>Mes a mes: real y presupuesto</h3><div class="t2">Venta (barras) y resultado neto (línea), USD.</div><div class="graf"></div></div><div class="tj"><h3>De dónde sale la utilidad del plan</h3><div class="t2">Efecto de cada hallazgo de la consultoría en el ejercicio, miles de USD. Tocá uno para ver quién responde.</div><div class="graf"></div></div></div>`); r.append(w);
    const [g1, g2] = w.querySelectorAll(".graf");
    graf(g1, { tooltip: { valueFormatter: x => Mu(x, 2) }, xAxis: { type: "category", data: m.meses.map(mes) }, yAxis: [{ type: "value", axisLabel: { formatter: v => nf(v / 1e6, 0) } }, { type: "value", splitLine: { show: false }, axisLabel: { formatter: v => nf(v / 1e6, 1) } }],
      series: [{ name: "Venta real", type: "bar", data: E.Ventas.map((v, i) => i < nr ? v : null), itemStyle: { color: c.s5, borderRadius: 4 }, stack: "v" },
        { name: "Venta presupuestada", type: "bar", data: E.Ventas.map((v, i) => i >= nr ? v : null), stack: "v", itemStyle: { color: "transparent", borderColor: c.s5, borderType: "dashed", borderWidth: 1.5, borderRadius: 4 } },
        { name: "Resultado neto", type: "line", yAxisIndex: 1, data: E["Resultado neto"].map((v, i) => i < nr ? v : null), lineStyle: { width: 2.5, color: c.text }, itemStyle: { color: c.text } },
        { name: "Resultado presupuestado", type: "line", yAxisIndex: 1, data: E["Resultado neto"].map((v, i) => i >= nr - 1 ? v : null), lineStyle: { type: "dashed", width: 2.5, color: c.text }, itemStyle: { color: c.text } }] });
    const hs = (A.hallazgos || []).filter(h => h.efecto_ej27 && Math.abs(h.efecto_ej27) > 1).sort((a, b) => b.efecto_ej27 - a.efecto_ej27);
    graf(g2, { legend: false, grid: { left: 10, right: 70 }, tooltip: { trigger: "item", formatter: q => { const h = hs[q.dataIndex]; return `<b>${esc(h.titulo)}</b><br>${nf(h.efecto_ej27 / 1e3, 0)} mil USD en el ejercicio<br><span style="color:${c.t2}">${esc(h.fuente || "")}</span>`; } },
      xAxis: { type: "value", axisLabel: { formatter: v => nf(v / 1e3, 0) } }, yAxis: { type: "category", inverse: true, data: hs.map(h => h.titulo.length > 38 ? h.titulo.slice(0, 37) + "…" : h.titulo), axisLabel: { fontSize: 11 } },
      series: [{ type: "bar", data: hs.map(h => ({ value: h.efecto_ej27, itemStyle: { color: h.efecto_ej27 >= 0 ? c.pos : c.neg, borderRadius: 4 } })), label: { show: true, position: "right", formatter: q => nf(q.value / 1e3, 0), fontSize: 11 } }] })
      .on("click", q => { const h = hs[q.dataIndex], nodo = A.nodos.find(n => n.id === h.responsable); abrirDrill({ titulo: h.titulo, pintar: async cu => cu.append(el(`<table class="t"><tbody><tr><td>Qué es</td><td>${esc(h.que || "")}</td></tr><tr><td>Responsable</td><td>${esc(nodo ? nodo.nombre + " · " + nodo.puesto : h.responsable)}</td></tr><tr><td>Ejecutan</td><td>${esc(h.ejecutan || "")}</td></tr><tr><td>Se mide</td><td>${esc(h.mide || "")}</td></tr><tr><td>Efecto en el ejercicio</td><td><b>${nf(h.efecto_ej27 / 1e3, 0)} mil USD</b></td></tr><tr><td>Fuente</td><td>${esc(h.fuente || "")}</td></tr></tbody></table><div class="acc">${irApp("ppto-org", "Abrir el presupuesto por organigrama")}</div>`)) }); });
    r.append(el(`<div class="acc">${irApp("ppto-org", "Presupuesto por organigrama")}${irApp("org-esquema", "Organigrama")}</div>`));
  });

  L(4, "supuestos", "Los supuestos del presupuesto", r => {
    const S = D.sup && D.sup.estimacion;
    r.append(el(`<div>${lam("4 · El plan", "Cada supuesto, estimado con la historia, el ruido y la macro", S ? `Por plaza y rubro, la venta combina tres estimaciones pesadas por su precisión: la tendencia (la venta salta ${P(S.ruido.tendencia, 0)} de un año a otro), el ritmo del ejercicio (erra ${P(S.ruido.ritmo, 0)} al predecir el año) y la macro (+${P(S.prior_insumos.g)}). Cada punto es la estimación central; la barra, el rango P10–P90.` : "")}</div>`));
    if (!S) { r.append(el(falta("sup", "Los supuestos todavía no se estimaron"))); return; }
    const V = S.ventas.filter(v => v.rubro !== "Total" && (v.historia || {})["EJ26"] > 300000).sort((a, b) => b.historia.EJ26 - a.historia.EJ26).slice(0, 22);
    const w = el(`<div class="tj"><div class="graf alto"></div><div class="acc">${irApp("ppto-org", "Supuestos base (pestaña del presupuesto)")}</div></div>`); r.append(w);
    const c = C();
    graf(w.querySelector(".graf"), { legend: false, grid: { left: 10, right: 30, top: 20 },
      tooltip: { trigger: "item", formatter: q => { const v = V[q.dataIndex]; return `<b>${esc(v.entidad)} · ${esc(v.rubro)}</b>${Object.entries(v.historia).map(([k, x]) => fila(k, c.mut, Mu(x, 2))).join("")}<hr style="border:0;border-top:1px solid ${c.line}">${(v.componentes || []).map(k => fila(`${k.n} (peso ${P(k.peso, 0)})`, c.t2, P(k.g))).join("")}${fila("Estimado", c.s1, P(v.g - 1))}${fila("P10 – P90", c.t2, P(v.p10 - 1, 0) + " a " + P(v.p90 - 1, 0))}${fila("Margen", c.t2, P(v.mb_anterior) + " → " + P(v.mb))}`; } },
      xAxis: { type: "value", axisLabel: { formatter: v => nf((v - 1) * 100, 0) + " %" } }, yAxis: { type: "category", inverse: true, data: V.map(v => `${v.entidad} · ${v.rubro}`), axisLabel: { fontSize: 11 } },
      series: [{ type: "custom", renderItem: (p, api) => { const y = api.coord([0, api.value(0)])[1], a = api.coord([api.value(1), 0])[0], b = api.coord([api.value(2), 0])[0];
          return { type: "line", shape: { x1: a, y1: y, x2: b, y2: y }, style: { stroke: c.line, lineWidth: 6, lineCap: "round" } }; }, data: V.map((v, i) => [i, v.p10, v.p90]), z: 1 },
        { type: "scatter", data: V.map((v, i) => [v.g, i]), symbolSize: 13, itemStyle: { color: c.s1 }, z: 3, encode: { x: 0, y: 1 } }],
    });
  });

  L(4, "plan5", "El plan a cinco años", r => {
    const A = D.apv;
    r.append(el(`<div>${lam("4 · El plan", "Cuánto vale DESAB hoy y cuánto con el plan", A ? `Valuación por ${tip("APV", "Valor presente ajustado: valor del negocio sin deuda + valor de los beneficios de financiarse (escudo fiscal y subsidio de proveedores) − costos de dificultades financieras.", "APV = Vu + VA(escudo fiscal) + VA(subsidio) − VA(costos de quiebra)")} con los mismos datos del ERP. Seguir igual: patrimonio de ${M(A.res.igual.E_valor, 2)}. Con el plan: ${M(A.res.plan.E_valor, 1)}.` : "")}</div>`));
    if (!A) { r.append(el(falta("apv"))); return; }
    const w = el(`<div class="g2i"><div class="tj"><h3>Del valor operativo al patrimonio</h3><div class="graf"></div></div><div class="tj"><h3>ROIC y venta a cinco años</h3><div class="graf"></div></div></div>`); r.append(w);
    const [g1, g2] = w.querySelectorAll(".graf"), c = C(), p = A.res.plan, ig = A.res.igual;
    graf(g1, { tooltip: { valueFormatter: x => M(x, 2) }, xAxis: { type: "category", data: ["Valor sin deuda", "Escudo fiscal", "Subsidio proveedores", "Costo de dificultades", "No operativo", "Deuda", "Patrimonio"] }, yAxis: { type: "value" },
      series: [["Seguir igual", ig, c.mut], ["Con el plan", p, c.s1]].map(([n, x, col]) => ({ name: n, type: "bar", data: [x.Vu, x.TS, x.SUB, -x.CFD, x.nonop, -x.D0, x.E_valor], itemStyle: { color: col, borderRadius: 4 } })) });
    const xs = D.plan.map(y => EJ(ejUlt() + y.t));
    graf(g2, { tooltip: {}, xAxis: { type: "category", data: [EJ(ejUlt()), ...xs] }, yAxis: [{ type: "value", axisLabel: { formatter: v => nf(v * 100, 0) + " %" } }, { type: "value", splitLine: { show: false }, name: "venta M" }],
      series: [{ name: "ROIC plan", type: "line", data: [D.u.roic, ...D.plan.map(y => y.roic)], lineStyle: { type: "dashed", width: 3, color: c.s1 }, itemStyle: { color: c.s1 } },
        { name: "ROIC seguir igual", type: "line", data: [D.u.roic, ...D.igual.map(y => y.roic)], lineStyle: { type: "dotted", width: 2, color: c.mut }, itemStyle: { color: c.mut } },
        { name: "WACC", type: "line", data: [D.u.wacc, ...D.plan.map(() => D.u.wacc)], lineStyle: { color: c.s8 }, symbol: "none" },
        { name: "Venta plan (M)", type: "bar", yAxisIndex: 1, data: [D.u.ventas, ...D.plan.map(y => y.S)], itemStyle: { color: "transparent", borderColor: c.s5, borderType: "dashed", borderWidth: 1.5 }, barWidth: "40%" }] });
    r.append(el(`<div class="acc">${irApp("valuacion-apv", "Valuación APV")}${irApp("valuacion-cfroi", "CFROI")}</div>`));
  });

  L(4, "caja", "La caja", r => {
    const T = D.dir && D.dir.tesoreria, G = D.dir && D.dir.graficos && D.dir.graficos.caja;
    r.append(el(`<div>${lam("4 · El plan", "La caja: la restricción que manda en el corto plazo", T ? `Posición neta hoy ${Mu(T.posicion_neta, 1)}. Con los cobros y pagos ya comprometidos, la caja mínima se rompe el ${esc(T.fecha_saldo_minimo)} y la necesidad de financiamiento llega a ${Mu(T.necesidad_financiamiento, 1)} si no se actúa.` : "")}</div>`));
    if (G) {
      const c = C(), w = el(`<div class="tj"><h3>Caja y deuda bancaria, últimos 13 meses</h3><div class="graf"></div><div class="acc">${irApp("teso-posicion", "Posición de tesorería")}${irApp("teso-planificador", "Planificador de caja")}${irApp("bancos-posicion", "Bancos")}</div></div>`); r.append(w);
      graf(w.querySelector(".graf"), { tooltip: { valueFormatter: x => Mu(x, 2) }, xAxis: { type: "category", data: G.meses.map(mes) }, yAxis: { type: "value", axisLabel: { formatter: v => nf(v / 1e6, 0) } },
        series: [{ name: "Caja", type: "line", data: G.caja, areaStyle: { opacity: .15 }, lineStyle: { width: 2.5, color: c.s3 }, itemStyle: { color: c.s3 } }, { name: "Deuda bancaria", type: "line", data: G.deuda, lineStyle: { width: 2.5, color: c.s8 }, itemStyle: { color: c.s8 } },
          { name: "Caja mínima", type: "line", data: G.meses.map(() => (T || {}).caja_minima), lineStyle: { type: "dashed", color: c.mut }, symbol: "none" }] });
    } else r.append(el(falta("dir")));
    if (T) r.append(el(`<div class="kp" style="margin-top:16px">${kpi("Bancos y caja", Mu(T.bancos_y_caja), "hoy", "--s3")}${kpi("Cheques de terceros", Mu(T.cheques_terceros), "en cartera", "--s5")}${kpi("Cheques propios", Mu(T.cheques_propios), "emitidos", "--s2")}${kpi("Granos a cobrar", Mu(T.granos_a_cobrar), "", "--s4")}${kpi("Necesidad máxima", Mu(T.necesidad_financiamiento), "hasta " + esc(T.hasta), "--s8")}</div>`));
  });

  // ---------------------------------------------------------------- 5. el control
  L(5, "tablero", "El tablero de equilibrio", r => {
    const E = D.eq;
    r.append(el(`<div>${lam("5 · El control", "Dieciocho indicadores, cada uno con su meta y su dueño", "Liquidez, rentabilidad, solvencia y riesgo, recalculados con cada cierre. Verde cumple la meta, amarillo cerca, rojo lejos. Tocá un indicador para ver su serie, su fórmula y quién responde.")}</div>`));
    if (!E) { r.append(el(falta("eq"))); return; }
    const g = el(`<div class="grilla-ind"></div>`); r.append(g);
    const c = C(), colE = { ok: c.pos, av: c.s4, no: c.neg, nd: c.mut };
    E.indicadores.forEach((x, i) => {
      const fm = v => v == null ? "–" : x.unidad === "%" || x.unidad === "pct" ? P(v) : x.unidad === "usd" ? Mu(v, 2) : nf(v, 2) + (x.unidad && x.unidad !== "x" ? " " + x.unidad : "");
      const d = el(`<div class="ind" style="border-left:4px solid ${colE[x.estado] || c.mut}"><div class="h"><span>${esc(x.nombre)}</span><span class="mut">${esc(x.dim)}</span></div><div class="v">${fm(x.hoy)}</div><div class="mut" style="font-size:12px">meta ${x.sentido} ${fm(x.meta)} · hace 12 meses ${fm(x.hace12)}</div><div class="sp"></div></div>`);
      g.append(d);
      const s = x.serie || {};
      if (s.x && s.v) graf(d.querySelector(".sp"), { legend: false, grid: { left: 0, right: 0, top: 4, bottom: 0, containLabel: false }, tooltip: { show: false }, xAxis: { type: "category", show: false, data: s.x }, yAxis: { type: "value", show: false, scale: true }, series: [{ type: "line", data: s.v, symbol: "none", lineStyle: { color: colE[x.estado] || c.s1, width: 2 }, areaStyle: { opacity: .1, color: colE[x.estado] || c.s1 } }] });
      d.onclick = () => abrirDrill({ titulo: x.nombre, pintar: async cu => {
        cu.append(el(`<div class="formula"><b>Fórmula</b>${esc(x.formula)}</div><p>${esc(x.lectura || "")}</p><p class="mut">Responde: ${esc((x.gob || {}).puesto || "–")} · palanca: ${esc((x.gob || {}).palanca || "–")}</p>`));
        if (s.x) { const gg = el(`<div class="graf"></div>`); cu.append(gg); grafD(gg, { tooltip: { valueFormatter: fm }, xAxis: { type: "category", data: s.x.map(v => /^\d{4}-\d{2}$/.test(v) ? mes(v) : v) }, yAxis: { type: "value", scale: true }, series: [{ name: x.nombre, type: "line", data: s.v, lineStyle: { width: 2.5, color: c.s1 }, itemStyle: { color: c.s1 }, areaStyle: { opacity: .08 } }, { name: "Meta", type: "line", data: s.x.map(() => x.meta), lineStyle: { type: "dashed", color: c.s3 }, symbol: "none" }] }); }
        cu.append(el(`<div class="acc">${irApp("equilibrio", "Tablero de equilibrio")}${(x.gob || {}).vista ? irApp(x.gob.vista, x.gob.vista_lbl || "Pantalla del responsable") : ""}</div>`));
      } });
    });
  });

  L(5, "cierre", "El cierre contable", r => {
    r.append(el(`<div>${lam("5 · El control", "Gestión y contabilidad hablan el mismo idioma", "El cierre anual según la RT 54 sale de la plataforma: el mismo ejercicio medido en libros, reexpresado a moneda de cierre y en dólares, y el puente que explica cada diferencia contra la gestión.")}</div>`));
    const host = el(`<div class="tj"><div class="cargando">Midiendo el ejercicio de cuatro formas (la primera vez tarda unos segundos)…</div></div>`); r.append(host);
    api("/api/cierre/puente?ej=" + ejUlt()).then(P_ => {
      host.innerHTML = "";
      const L_ = (m, k) => m && m.er ? m.er.lineas[k] : null, du = P_.dolares && !P_.dolares.error ? P_.dolares : null, pv = P_.pesos_vs_dolares || {}, gc = P_.gestion_vs_contable || {};
      host.append(el(`<div class="kp">${kpi("Resultado en libros", Mu(L_(P_.registrado, "Resultado del ejercicio"), 0) + " $", "pesos, con el ajuste de la empresa", "--s5")}${kpi("Reexpresado RT 54", Mu(L_(P_.reexpresado, "Resultado del ejercicio"), 0) + " $", "moneda de cierre", "--s7")}${kpi("En dólares", du ? Mu(L_(du, "Resultado del ejercicio"), 2) : "–", "método temporal", "--s3")}${kpi("Margen neto contable", P(gc.margen_neto_contable), "", "--s4")}${kpi("Margen EVA", P(gc.margen_eva), "lo que no ve el estado de resultados", "--s8")}</div>`));
      const g = el(`<div class="graf"></div>`); host.append(g);
      const pasos = [{ n: "Resultado reexpresado en USD", v: (pv.resultado_pesos_al_cierre_en_usd || 0) / 1e6, total: true }, { n: "Efecto del tipo de cambio real", v: -(pv.efecto_tipo_de_cambio_real || 0) / 1e6 },
        { n: "Resultado en dólares", v: (pv.resultado_dolares || 0) / 1e6, total: true }, { n: "Ajuste costo por kardex", v: -(gc.ajuste_costo_kardex || 0) / 1e6 }, { n: "Rentas de la macro y otros", v: ((gc.resultado_gestion || 0) - (pv.resultado_dolares || 0) + (gc.ajuste_costo_kardex || 0)) / 1e6 },
        { n: "Resultado de gestión", v: (gc.resultado_gestion || 0) / 1e6, total: true }];
      cascada(g, pasos, { unidad: x => M(x, 2) });
      host.append(el(`<div class="acc">${irApp("cierre-puente", "El puente")}${irApp("cierre-estados", "Estados contables RT 54")}</div>`));
    }).catch(e => { host.innerHTML = falta("cierre", "El puente del cierre no respondió: " + e.message); });
  });

  L(5, "plataforma", "La plataforma", r => {
    const dir = D.dir;
    r.append(el(`<div>${lam("5 · El control", "Una sola plataforma, conectada al ERP, para gobernar", "Todo lo que vieron hoy está vivo: se actualiza con cada cierre, se abre hasta la operación y tiene un responsable. Estas son las pantallas, por función.")}</div>`));
    const grupos = [["Dirección", [["direccion", "Tablero de Dirección"], ["equilibrio", "Equilibrio financiero"], ["causas", "Causas y soluciones"], ["agentes", "Mellizo digital"]]],
      ["Valor", [["rentabilidad", "Rentabilidad y EVA"], ["valuacion-apv", "Valuación APV"], ["valuacion-cfroi", "CFROI"], ["costo-kardex", "Costo por kardex"]]],
      ["Plan y control", [["ppto-org", "Presupuesto por organigrama"], ["presupuesto", "Presupuesto"], ["control", "Control presupuestario"], ["analisis", "Análisis"]]],
      ["Caja y finanzas", [["teso-posicion", "Tesorería"], ["teso-planificador", "Planificador de caja"], ["bancos-posicion", "Bancos"], ["granos", "Granos y coberturas"]]],
      ["Gente y comercial", [["org-esquema", "Organigrama"], ["org-remuneraciones", "Remuneraciones"], ["clientes", "Clientes"], ["cotizador", "Cotizador"]]],
      ["Contabilidad", [["estados", "Estados financieros"], ["cierre-puente", "Puente gestión-contabilidad"], ["cierre-estados", "Estados RT 54"], ["reporting", "Reporting"]]]];
    r.append(el(`<div class="g3">${grupos.map(([g, vs]) => `<div class="tj"><h3>${esc(g)}</h3><div class="acc" style="flex-direction:column;align-items:stretch">${vs.map(([v, t]) => irApp(v, t)).join("")}</div></div>`).join("")}</div>`));
    if (dir && dir.decisiones) r.append(el(`<div class="tj" style="margin-top:18px"><h3>Lo que la plataforma pide decidir hoy</h3>${dir.decisiones.map(d => `<div style="border-bottom:1px solid var(--line);padding:8px 0"><b>${esc(d.que)}</b><div class="t2">${esc(d.por_que)} · <span class="chip">${esc(d.quien)}</span></div></div>`).join("")}</div>`));
  });

  L(5, "decisiones", "Lo que decidimos hoy", r => {
    const K = D.causas;
    r.append(el(`<div>${lam("Cierre", "Lo que pedimos decidir hoy", "Cada decisión tiene su efecto en el EVA, su indicador y su responsable. Desde mañana se mide en la plataforma con cada cierre.")}</div>`));
    if (K) r.append(el(`<div class="g2i">${K.soluciones.map((s, i) => `<div class="tj" style="border-top:4px solid var(${["--s1", "--s3", "--s5", "--s7", "--s4"][i % 5]})"><h3>${i + 1}. ${esc(s.t)}</h3><div class="t2">${esc(s.como)}</div><div class="acc"><span class="chip ok">EVA central ${M(s.eva[1], 2)} por año</span><span class="chip">${esc(s.indicador)}: ${esc(s.hoy)} → ${esc(s.meta)}</span></div></div>`).join("")}</div>`));
    r.append(el(`<div class="acc" style="margin-top:18px">${irApp("causas", "Causas y soluciones")}${irApp("ppto-org", "Presupuesto por organigrama")}${irApp("equilibrio", "Tablero de equilibrio")}</div>`));
  });

  // ======================================================================== navegación
  let idx = 0;
  function indice() {
    const nav = $("#indice"); nav.innerHTML = "";
    const grupos = [{ n: 0, t: "Apertura" }, ...PARTES];
    grupos.forEach(p => {
      const ls = LAM.map((l, i) => [l, i]).filter(([l]) => l.parte === p.n);
      if (!ls.length) return;
      nav.append(el(`<h4>${p.n ? p.n + ". " : ""}${esc(p.t)}</h4>`));
      ls.forEach(([l, i]) => { const a = el(`<a href="#${l.id}" data-i="${i}"><span class="n">${i + 1}</span><span>${esc(l.titulo)}</span></a>`); a.onclick = e => { e.preventDefault(); ir(i); }; nav.append(a); });
    });
  }
  function irId(id) { const i = LAM.findIndex(l => l.id === id); if (i >= 0) ir(i); }
  function ir(i) {
    idx = Math.max(0, Math.min(LAM.length - 1, i));
    const l = LAM[idx];
    vivos.forEach(c => c.dispose()); vivos.clear();
    const esc_ = $("#escena"); esc_.innerHTML = ""; esc_.scrollTop = 0;
    const r = el(`<div class="lam"></div>`); esc_.append(r);
    try { l.render(r); } catch (e) { r.append(el(`<div class="aviso">No se pudo armar la lámina: ${esc(e.message)}</div>`)); console.error(e); }
    r.querySelectorAll("[data-ir]").forEach(k => k.onclick = () => irId(k.dataset.ir));
    document.querySelectorAll("#indice a").forEach(a => a.classList.toggle("act", +a.dataset.i === idx));
    const p = PARTES.find(x => x.n === l.parte);
    $("#parte").textContent = `${idx + 1} / ${LAM.length} · ${p ? p.n + ". " + p.t + " · " : ""}${l.titulo}`;
    $("#progreso").style.width = ((idx + 1) / LAM.length * 100) + "%";
    history.replaceState(null, "", "#" + l.id);
    const act = document.querySelector("#indice a.act"); if (act) act.scrollIntoView({ block: "nearest" });
  }
  document.addEventListener("keydown", e => {
    if ($("#drill").classList.contains("on")) { if (e.key === "Escape") $("#drill").classList.remove("on"); return; }
    if (e.target.closest("input,textarea,select")) return;
    if (e.key === "ArrowRight" || e.key === "PageDown" || e.key === " ") { e.preventDefault(); ir(idx + 1); }
    if (e.key === "ArrowLeft" || e.key === "PageUp") { e.preventDefault(); ir(idx - 1); }
    if (e.key === "Home") ir(0); if (e.key === "End") ir(LAM.length - 1);
  });
  addEventListener("hashchange", () => { const i = LAM.findIndex(l => l.id === location.hash.slice(1)); if (i >= 0 && i !== idx) ir(i); });
  $("#ant").onclick = () => ir(idx - 1); $("#sig").onclick = () => ir(idx + 1);
  $("#tema").onclick = () => { const d = document.documentElement, oscuro = d.dataset.theme ? d.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; d.dataset.theme = oscuro ? "light" : "dark"; try { localStorage.setItem("desab_pres_tema", d.dataset.theme); } catch (_) { } ir(idx); };
  try { const t = localStorage.getItem("desab_pres_tema"); if (t) document.documentElement.dataset.theme = t; } catch (_) { }

  (async () => {
    await cargar();
    const caidas = Object.keys(FUENTES).filter(k => !D[k]);
    if (caidas.length) $("#vivo").innerHTML = `<i style="background:var(--s4)"></i>${caidas.length} fuente(s) sin respuesta`;
    if (!D.serie) { $("#escena").innerHTML = `<div class="aviso">No se pudo leer la serie de rentabilidad de la plataforma (${esc(D._err_serie || "")}). ¿La sesión de la plataforma está abierta? <a href="/">Ingresar</a></div>`; return; }
    indice();
    const h = location.hash.slice(1), i = LAM.findIndex(l => l.id === h);
    ir(i >= 0 ? i : 0);
  })();
})();
