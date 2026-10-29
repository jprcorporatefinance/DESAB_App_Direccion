/* Presupuesto por organigrama: la reformulación EJ27 construida desde cada cliente y cada cuenta hasta la utilidad de la empresa,
   responsable por responsable. Drill-down por el organigrama, ficha con tareas, metas y partidas editables, estado de resultados
   contable consolidado, hallazgos aplicados y control contra lo real con «Actualizar». */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, toast, pestanas, col } = UI;
  const M2 = x => x == null ? "–" : f.N(x / 1e6, 2), K0 = x => x == null ? "–" : f.N(x / 1e3, 0), P1 = x => x == null || !isFinite(x) ? "–" : f.P(x, 1);
  const sum = a => (a || []).reduce((x, y) => x + (y || 0), 0);
  const NIVC = { 1: "--s7", 2: "--s1", 3: "--s5", 4: "--s3", 5: "--s4", 6: "--muted" };
  const ESTC = { pendiente: "neu", en_carga: "av", enviado: "av", observado: "no", aprobado: "ok" };
  const ini = n => String(n || "?").replace(/[^\p{L}\s]/gu, " ").split(/\s+/).filter(Boolean).slice(0, 2).map(x => x[0]).join("").toUpperCase() || "·";
  let A = null, foco = "_raiz", pest = "plan";
  const st = document.createElement("style");
  st.textContent = `
  .po-hero{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:16px}
  .po-k{border:1px solid var(--line);border-radius:14px;padding:12px 14px;background:var(--surface);box-shadow:var(--shadow);position:relative;overflow:hidden}
  .po-k::before{content:"";position:absolute;inset:0 auto 0 0;width:4px;background:var(--c,var(--s1))}
  .po-k .l{font-size:11.5px;color:var(--text-2);font-weight:600}.po-k .v{font-size:23px;font-weight:700;letter-spacing:-.02em;margin-top:2px;font-variant-numeric:tabular-nums}
  .po-k .s{font-size:11.5px;color:var(--muted);margin-top:2px}.po-k.ut{background:linear-gradient(135deg,var(--accent-bg),var(--surface))}
  .po-pasos{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;align-items:stretch}
  .po-paso{border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--surface-2);position:relative;font-size:12.5px}
  .po-paso b{display:block;font-size:13px;margin:2px 0 4px}.po-paso .n{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;background:var(--accent-2);color:#fff;font-weight:700;font-size:11.5px}
  .po-paso .q{color:var(--accent);font-size:11px;font-weight:650;text-transform:uppercase;letter-spacing:.05em}
  .po-paso:not(:last-child)::after{content:"→";position:absolute;right:-9px;top:50%;transform:translateY(-50%);color:var(--muted);font-weight:700;background:var(--bg);padding:0 1px}
  .po-migas{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:13px;margin-bottom:12px}.po-migas a{color:var(--accent);cursor:pointer;font-weight:600}.po-migas span{color:var(--muted)}
  .po-foco{display:grid;grid-template-columns:auto 1fr auto;gap:16px;align-items:center;border:1px solid var(--line);border-radius:16px;padding:16px 18px;background:linear-gradient(135deg,var(--accent-bg),var(--surface));box-shadow:var(--shadow);margin-bottom:14px}
  .po-av{flex:none;width:44px;height:44px;border-radius:50%;display:grid;place-items:center;color:#fff;font-weight:700}
  .po-foco h3{margin:0;font-size:19px}.po-foco .p{color:var(--text-2);font-size:13px}
  .po-fk{display:flex;gap:18px;flex-wrap:wrap}.po-fk div{min-width:110px}.po-fk .l{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.05em}.po-fk .v{font-size:18px;font-weight:700;font-variant-numeric:tabular-nums}
  .po-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}
  .po-c{border:1px solid var(--line);border-radius:14px;padding:12px 14px;background:var(--surface);box-shadow:var(--shadow);cursor:pointer;transition:transform .12s,border-color .12s}
  .po-c:hover{transform:translateY(-2px);border-color:var(--accent-2)}
  .po-c .h{display:flex;gap:10px;align-items:center}.po-c .av{flex:none;width:32px;height:32px;border-radius:50%;display:grid;place-items:center;color:#fff;font-size:12px;font-weight:700}
  .po-c .nm{font-weight:650;line-height:1.2}.po-c .pu{color:var(--text-2);font-size:12px;line-height:1.25}
  .po-c .nums{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:10px;font-size:11.5px;color:var(--text-2)}.po-c .nums b{display:block;font-size:14px;color:var(--text);font-variant-numeric:tabular-nums}
  .po-c .bar{height:6px;border-radius:3px;background:var(--surface-3);margin-top:9px;overflow:hidden;position:relative}.po-c .bar i{position:absolute;top:0;bottom:0;border-radius:3px}
  .po-c .pie{display:flex;justify-content:space-between;align-items:center;margin-top:8px;font-size:11.5px;color:var(--muted)}
  .po-c.vend{border-style:dashed}
  .po-tar{display:grid;gap:8px}.po-tar .t{display:flex;gap:10px;align-items:flex-start;border:1px solid var(--line);border-radius:10px;padding:9px 11px;background:var(--surface-2)}
  .po-tar .t .i{flex:none;width:22px;height:22px;border-radius:6px;background:var(--accent-2);color:#fff;display:grid;place-items:center;font-size:12px;font-weight:700}
  .po-tar .t b{display:block;font-size:13px}.po-tar .t span{color:var(--text-2);font-size:12.5px}
  .po-ed{border:1px solid var(--accent-2);border-radius:12px;padding:12px;background:var(--accent-bg);margin:8px 0}
  .po-ed .g{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
  .po-ed label{display:flex;flex-direction:column;gap:3px;font-size:11.5px;color:var(--text-2)}
  .po-ed input{font:inherit;padding:5px 8px;border:1px solid var(--line-2);border-radius:7px;background:var(--surface);color:var(--text);width:100%}
  .po-ed .ms{display:grid;grid-template-columns:repeat(12,minmax(64px,1fr));gap:4px;overflow:auto;margin-top:8px}.po-ed .ms label{font-size:10.5px}
  .po-ed .ms input:disabled{background:var(--surface-3);color:var(--muted)}
  .po-hal{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr))}
  .po-gr{display:inline-grid;place-items:center;min-width:22px;height:20px;border-radius:6px;font-size:11px;font-weight:700;color:#fff;padding:0 5px}
  .t td.real,.t th.real{background:color-mix(in srgb,var(--s3) 9%,var(--surface))}
  .po-busca{font:inherit;padding:6px 10px;border:1px solid var(--line-2);border-radius:8px;background:var(--surface);color:var(--text);min-width:240px}
  @media (max-width:1100px){.po-pasos{grid-template-columns:repeat(3,minmax(0,1fr))}.po-paso:nth-child(3)::after{display:none}.po-foco{grid-template-columns:auto 1fr}.po-foco .acc{grid-column:1/-1}}
  @media (max-width:640px){.po-pasos{grid-template-columns:1fr}.po-paso::after{display:none}}`;
  document.head.append(st);
  const GRC = g => ["", "--s3", "--s1", "--s5", "--warning", "--critical"][g] || "--muted";
  const chipG = g => g ? `<span class="po-gr" style="background:var(${GRC(g)})" title="Grado de riesgo ${g} (1 muy bajo · 5 muy alto)">${g}</span>` : `<span class="mut" title="Sin calificar: saldo chico o sin crédito">–</span>`;
  const chipE = (e, E) => `<span class="chip ${ESTC[e] || "neu"}">${esc((E || {})[e] || e)}</span>`;
  const av = n => `<span class="${n.tipo === "raiz" ? "po-av" : "av"}" style="background:var(${n.tipo === "vendedor" ? "--muted" : NIVC[n.nivel] || "--muted"})">${n.tipo === "raiz" ? "D" : esc(ini(n.nombre))}</span>`;

  function ventana(ancho) {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    velo.querySelector(".dr-ventana").style.width = ancho || "min(1180px,96vw)";
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); };
    const k = e => { if (e.key === "Escape" && [...document.querySelectorAll(".dr-velo")].pop() === velo) cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    const c = velo.querySelector(".dr-cuerpo"); c.cerrar = cerrar; return c;
  }
  async function cargar(nuevo) { if (!A || nuevo) A = await api("/api/organizacion/ppto/arbol"); return A; }
  const nodo = id => A.nodos.find(n => n.id === id);

  // ================================================================ vista
  UI.vista({ id: "ppto-org", grupo: "Presupuesto", modulo: "organizacion", titulo: "Presupuesto por organigrama", icono: "calendario", filtros: ["actualizar"],
    sub: "Reformulación del ejercicio 2026/27: de cada cliente y cada cuenta a la utilidad de la empresa, responsable por responsable",
    render: async (root) => {
      await cargar(true);
      if (A.vacio) { root.append(vacio()); return; }
      const cuerpo = el(`<div></div>`);
      const tabs = [["plan", "El plan"], ["org", "Organigrama"], ["er", "Estado de resultados"], ["sup", "Supuestos base"], ["hal", "Hallazgos aplicados"], ["ctl", "Control contra lo real"], ["metodo", "Cómo se construye"]];
      root.append(pestanas(tabs, pest, v => { pest = v; pintar(); }), cuerpo);
      async function pintar() { cuerpo.innerHTML = ""; try { await ({ plan, org, er: erTab, sup, hal, ctl, metodo })[pest](cuerpo); } catch (e) { cuerpo.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; console.error(e); } }
      pintar();
    } });

  function vacio() {
    const d = el(`<div></div>`);
    d.append(card("Todavía no hay propuesta", "La propuesta se arma desde lo real: la venta de cada cliente por rubro y mes, cada cuenta del estado de resultados y los hallazgos de la consultoría.",
      `<div class="aviso info">Tocá «Generar la propuesta». Si falta la venta por cliente en la foto de lo real, primero tocá «Actualizar» (3 a 5 minutos).</div>`,
      { acc: `<button class="btn pri" id="gen">Generar la propuesta</button>` }));
    setTimeout(() => { const b = d.querySelector("#gen"); if (b) b.onclick = () => generar(b); }, 0);
    d.append(card("Cómo se construye", "", pasos(A.metodo))); return d;
  }
  async function generar(b) { b.disabled = true; b.textContent = "Armando…"; try { const r = await api("/api/organizacion/ppto/generar", { method: "POST", body: {} }); toast(`Propuesta lista: ${f.N(r.partidas)} partidas, real hasta ${f.mes(r.cerrado)}.`, 6000); UI.rutear(); } catch (e) { toast(e.message); b.disabled = false; b.textContent = "Generar la propuesta"; } }
  function pasos(Ms) { return `<div class="po-pasos">${Ms.map(p => `<div class="po-paso"><span class="n">${p.n}</span><b>${esc(p.t)}</b><div class="q">${esc(p.quien)}</div><div class="t2" style="margin-top:4px">${esc(p.txt)}</div></div>`).join("")}</div>`; }

  // ================================================================ 1. el plan
  function plan(c) {
    const E = A.er, m = A.meta, nr = m.real.length, cmp = A.comparacion || {};
    const rn = sum(E["Resultado neto"]), rn26 = (cmp.EJ26 || {})["Resultado neto"], noRec = sum(A.hallazgos.filter(h => h.id === "prevision" || h.id === "fideicomiso").map(h => h.efecto_ej27 || 0));
    const raiz = nodo("_raiz"); const ns = A.nodos.filter(n => n.id !== "_raiz");
    const ap = ns.filter(n => n.estado === "aprobado").length, env = ns.filter(n => n.estado === "enviado").length;
    c.append(el(`<div class="po-hero">
      ${hk("Venta del ejercicio", M2(sum(E.Ventas)) + " M", `real ${f.mes(m.real[0])}–${f.mes(m.cerrado)} + presupuesto`, "--s1")}
      ${hk("Margen bruto", M2(sum(E["Margen bruto"])) + " M", P1(sum(E["Margen bruto"]) / sum(E.Ventas)) + " de la venta", "--s3")}
      ${hk("EBITDA", M2(sum(E.EBITDA)) + " M", "margen bruto + bonificaciones − estructura", "--s5")}
      ${hk("Utilidad neta del plan", M2(rn) + " M", rn26 != null ? `2025/26: ${M2(rn26)} M` : "", rn >= 0 ? "--s3" : "--critical", "ut")}
      ${hk("Utilidad recurrente", M2(rn - noRec) + " M", "sin la previsión única ni el costo del fideicomiso", "--s4", "ut")}
      ${hk("Carga del presupuesto", P1(ap / (ns.length || 1)), `${ap} aprobados · ${env} enviados · ${ns.length} responsables`, "--s7")}</div>`));
    // cascada de la utilidad
    const hs = A.hallazgos.filter(h => h.efecto_ej27 && Math.abs(h.efecto_ej27) > 1);
    const sh = sum(hs.map(h => h.efecto_ej27));
    const r26m = (cmp.EJ26_mes || {})["Resultado neto"] || Array(12).fill(0), dReal = sum(E["Resultado neto"].slice(0, nr)) - sum(r26m.slice(0, nr));
    const pasosC = [{ n: "Utilidad 2025/26", v: rn26 || 0, total: true, nota: "Estado de resultados contable del ejercicio cerrado" },
      { n: `Real ${f.mes(m.real[0])}–${f.mes(m.cerrado)}`, v: dReal, nota: `Resultado real de los meses cerrados (${M2(sum(E["Resultado neto"].slice(0, nr)))} M) contra los mismos meses de 2025/26 (${M2(sum(r26m.slice(0, nr)))} M)` },
      { n: `Base ${f.mes(m.ppto[0])}–${f.mes(m.meses[11])}`, v: rn - sh - (rn26 || 0) - dReal, nota: "Cada cliente y cada cuenta al ritmo real del ejercicio, sin hallazgos, contra los mismos meses de 2025/26" },
      ...hs.map(h => ({ n: h.titulo, v: h.efecto_ej27, nota: `${h.fuente} · responsable: ${nombre(h.responsable)}` })),
      { n: "Utilidad del plan", v: rn, total: true }];
    const g1 = grafDiv("alto");
    const g2 = grafDiv();
    const fila = el(`<div class="fila f21"></div>`);
    fila.append(card("De la utilidad de 2025/26 a la del plan", "Cada escalón es un hallazgo con su responsable. Pasá el cursor para ver de dónde sale.", g1),
      card("Mes a mes", `Real hasta ${f.mes(m.cerrado)}, presupuesto después. Resultado neto, USD M.`, g2));
    c.append(fila);
    setTimeout(() => {
      G.cascada(g1, pasosC, { unidad: "M" });
      UI.montar(g2, { ...base(), tooltip: { trigger: "axis", valueFormatter: v => f.M(v) + " M" }, legend: { bottom: 0 },
        xAxis: { type: "category", data: m.meses.map(f.mes) }, yAxis: { type: "value", axisLabel: { formatter: v => f.M(v, 1) } },
        series: [{ name: "Resultado del mes", type: "bar", data: E["Resultado neto"].map((v, i) => ({ value: v, itemStyle: { color: i < nr ? col("--s3") : col("--s1"), opacity: i < nr ? 1 : .8 } })) },
          { name: "Acumulado", type: "line", smooth: true, symbolSize: 6, data: E["Resultado neto"].map((_, i) => sum(E["Resultado neto"].slice(0, i + 1))), itemStyle: { color: col("--s5") } }] });
    }, 0);
    // qué me toca
    const yo = A.yo.persona && nodo(A.yo.persona);
    if (yo) { const b = el(`<button class="btn pri">Abrir mi parte</button>`); b.onclick = () => ficha(yo.id); c.append(card(`Tu parte, ${esc(yo.nombre.split(" ")[0])}`, `${esc(yo.puesto)} · ${yo.tareas} tareas · ${chipE(yo.estado, A.estados)}`, el(`<div>Tu parte suma <b>${M2(yo.total.resultado)} M</b> al resultado de la empresa (${f.N(yo.n.clientes)} clientes, ${f.N(yo.n.cuentas)} cuentas, ${yo.n.hallazgos} hallazgos a tu cargo).</div>`), { acc: "" })); c.lastChild.querySelector(".cuerpo").append(b); }
    // por división
    const divs = (raiz.hijos || []).map(nodo).filter(Boolean);
    c.append(card("Quién aporta qué", "Contribución de cada división al resultado del plan (venta, margen, estructura y resultado de todo lo que tiene a cargo). Tocá para bajar.",
      tabla([{ t: "División", k: "nombre", x: 1 }, { t: "Venta", k: "ventas", fmt: M2 }, { t: "Margen bruto", k: "margen", fmt: M2 }, { t: "Estructura", k: "estructura", fmt: M2 },
        { t: "Otros", k: "otros", fmt: M2 }, { t: "Resultado", k: "resultado", fmt: M2, signo: 1 }, { t: "Estado", k: "est" }],
      [...divs.map(n => ({ id: n.id, nombre: `${esc(n.nombre)} <span class="mut">· ${esc(n.puesto)}</span>`, ...n.total, est: chipE(n.estado, A.estados) })),
        { nombre: "<b>Empresa</b>", ...raiz.total, est: "", tot: 1 }], { tot: r => r.tot, clic: r => r.id && (foco = r.id, pest = "org", UI.rutear()), barras: ["resultado"] })));
    c.append(card("Cómo se construye: de la unidad mínima a la empresa", "", pasos(A.metodo)));
  }
  const hk = (l, v, s, c, x = "") => `<div class="po-k ${x}" style="--c:var(${c})"><div class="l">${l}</div><div class="v">${v}</div><div class="s">${s || ""}</div></div>`;
  const base = () => ({ animation: false, grid: { left: 8, right: 14, top: 22, bottom: 30, containLabel: true }, textStyle: { color: col("--text-2") } });
  const nombre = id => id === "directorio" ? "Directorio" : (nodo(id) || {}).nombre || id;

  // ================================================================ 2. organigrama con drill-down
  function org(c) {
    const n = nodo(foco) || nodo("_raiz"); foco = n.id;
    const cad = []; let x = n; while (x && x.padre) { x = nodo(x.padre); if (x) cad.unshift(x); }
    const mig = el(`<div class="po-migas">${cad.map(p => `<a data-id="${p.id}">${esc(p.id === "_raiz" ? "Empresa" : p.nombre)}</a><span>›</span>`).join("")}<b>${esc(n.id === "_raiz" ? "Empresa" : n.nombre)}</b></div>`);
    mig.querySelectorAll("a").forEach(a => a.onclick = () => { foco = a.dataset.id; org(limpio(c)); });
    c.append(mig);
    const T = n.total;
    const fc = el(`<div class="po-foco"><span class="po-av" style="background:var(${n.tipo === "raiz" ? "--s7" : n.tipo === "vendedor" ? "--muted" : NIVC[n.nivel] || "--muted"})">${n.tipo === "raiz" ? "D" : esc(ini(n.nombre))}</span><div><h3>${esc(n.id === "_raiz" ? "DESAB · toda la empresa" : n.nombre)}</h3><div class="p">${esc(n.puesto || "")} ${n.id !== "_raiz" ? chipE(n.estado, A.estados) : ""}</div>
      <div class="po-fk" style="margin-top:10px"><div><div class="l">Venta</div><div class="v">${M2(T.ventas)}</div></div><div><div class="l">Margen bruto</div><div class="v">${M2(T.margen)}</div></div>
      <div><div class="l">Estructura</div><div class="v">${M2(T.estructura)}</div></div><div><div class="l">Resultado</div><div class="v ${T.resultado < 0 ? "neg" : "pos"}">${M2(T.resultado)}</div></div>
      ${n.n.clientes ? `<div><div class="l">Clientes propios</div><div class="v">${f.N(n.n.clientes)}</div></div>` : ""}${n.n.cuentas ? `<div><div class="l">Cuentas propias</div><div class="v">${f.N(n.n.cuentas)}</div></div>` : ""}</div></div>
      <div class="acc" style="display:flex;gap:8px;flex-wrap:wrap">${n.id !== "_raiz" ? `<button class="btn pri" id="abrir">Abrir la ficha · ${n.tareas} tareas</button>` : `<button class="btn" id="er0">Ver el estado de resultados</button>`}</div></div>`);
    const b = fc.querySelector("#abrir"); if (b) b.onclick = () => ficha(n.id); const b0 = fc.querySelector("#er0"); if (b0) b0.onclick = () => { pest = "er"; UI.rutear(); };
    c.append(fc);
    const hs = (n.hijos || []).map(nodo).filter(Boolean).sort((a, b) => (a.tipo === "vendedor") - (b.tipo === "vendedor") || Math.abs(b.total.resultado) - Math.abs(a.total.resultado));
    const mx = Math.max(1, ...hs.map(h => Math.abs(h.total.resultado)));
    if (!hs.length) { c.append(el(`<div class="aviso info">No tiene equipo con partidas propias: abrí la ficha para ver y ajustar lo suyo.</div>`)); return; }
    const g = el(`<div class="po-grid"></div>`);
    hs.forEach(h => {
      const w = Math.round(48 * Math.abs(h.total.resultado) / mx);
      const k = el(`<div class="po-c ${h.tipo === "vendedor" ? "vend" : ""}"><div class="h">${av(h)}<div><div class="nm">${esc(h.nombre)}</div><div class="pu">${esc(h.puesto)}</div></div></div>
        <div class="nums"><div>Venta<b>${M2(h.total.ventas)}</b></div><div>Margen<b>${M2(h.total.margen)}</b></div><div>Resultado<b class="${h.total.resultado < 0 ? "neg" : "pos"}">${M2(h.total.resultado)}</b></div></div>
        <div class="bar" title="Peso en el resultado de ${esc(n.id === "_raiz" ? "la empresa" : n.nombre)}"><i style="${h.total.resultado >= 0 ? `left:50%;width:${w}%;background:var(--s3)` : `right:50%;width:${w}%;background:var(--critical)`}"></i></div>
        <div class="pie"><span>${h.hijos.length ? `${h.hijos.length} a cargo ›` : `${h.n.clientes ? f.N(h.n.clientes) + " clientes" : ""}${h.n.clientes && h.n.cuentas ? " · " : ""}${h.n.cuentas ? f.N(h.n.cuentas) + " cuentas" : ""}${!h.n.clientes && !h.n.cuentas ? h.tareas + " tareas" : ""}`}</span>${chipE(h.estado, A.estados)}</div></div>`);
      k.onclick = () => { if (h.hijos.length) { foco = h.id; org(limpio(c)); } else ficha(h.id); };
      g.append(k);
    });
    c.append(card(n.id === "_raiz" ? "Divisiones" : "Su equipo", "Tocá una tarjeta para bajar un nivel; si no tiene equipo, se abre su ficha. Las carteras con borde punteado son vendedores del ERP sin RTAC asignado.", g));
  }
  const limpio = c => { c.innerHTML = ""; return c; };

  // ================================================================ ficha de un responsable
  async function ficha(id) {
    const v = ventana();
    v.innerHTML = '<div class="cargando">Cargando…</div>';
    let D;
    try { D = await api(`/api/organizacion/ppto/nodo?id=${encodeURIComponent(id)}`); } catch (e) { v.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; return; }
    const n = D.nodo, an = nodo(id) || {}, m = D.meta, nr = m.real.length;
    v.innerHTML = "";
    const cab = el(`<div class="og-ficha"><h3>${esc(n.nombre)}</h3><div class="sub">${esc(n.puesto || "")} · ${chipE(D.estado.estado, D.estados)} ${D.estado.nota ? `<span class="mut">«${esc(D.estado.nota)}»</span>` : ""}</div>
      <div class="po-migas" style="margin-top:6px">${D.cadena.map(c => `<a data-id="${c.id}">${esc(c.id === "_raiz" ? "Empresa" : c.nombre)}</a><span>›</span>`).join("")}<b>${esc(n.nombre)}</b></div></div>`);
    cab.querySelectorAll(".po-migas a").forEach(a => a.onclick = () => { v.cerrar(); ficha(a.dataset.id); });
    v.append(cab);
    const E = D.er, Ep = D.er_propio;
    v.append(el(`<div class="po-hero" style="margin-top:10px">${hk("Venta a cargo", M2(sum(E.Ventas)) + " M", `propia ${M2(sum(Ep.Ventas))} M`, "--s1")}${hk("Margen bruto", M2(sum(E["Margen bruto"])) + " M", P1(sum(E["Margen bruto"]) / (sum(E.Ventas) || 1)), "--s3")}
      ${hk("Estructura", M2(sum(E.Estructura)) + " M", `propia ${M2(sum(Ep.Estructura))} M`, "--s5")}${hk("Aporte al resultado", M2(sum(E["Resultado neto"]) ) + " M", "todo lo que tiene a cargo", sum(E["Resultado neto"]) >= 0 ? "--s3" : "--critical", "ut")}</div>`));
    // acciones de estado
    const acc = el(`<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px"><input class="po-busca" id="nota" placeholder="Nota (opcional)"></div>`);
    const bot = (t, e, pri) => { const b = el(`<button class="btn ${pri ? "pri" : ""}">${t}</button>`); b.onclick = async () => { try { await api("/api/organizacion/ppto/estado", { method: "POST", body: { nodo: id, estado: e, nota: acc.querySelector("#nota").value } }); toast(D.estados[e] + "."); v.cerrar(); await cargar(true); ficha(id); } catch (er) { toast(er.message); } }; acc.append(b); };
    if (an.puede_cargar || A.yo.direccion) { bot("Empecé a cargar", "en_carga"); bot("Enviar para aprobar", "enviado", 1); }
    if (an.puede_aprobar || A.yo.direccion) { bot("Aprobar", "aprobado", 1); bot("Observar", "observado"); }
    if (acc.querySelectorAll("button").length) v.append(acc);
    const cu = el(`<div></div>`);
    const pt = [["tareas", `Tareas y metas`], ["partidas", `Partidas (${D.partidas.length})`], ["mes", "Resultado mensual"], ["equipo", `Equipo (${D.hijos.length})`], ["control", "Control"]];
    let p0 = D.partidas.length && !D.hijos.length ? "partidas" : "tareas";
    v.append(pestanas(pt, p0, x => { p0 = x; dib(); }), cu);
    function dib() {
      cu.innerHTML = "";
      if (p0 === "tareas") {
        const f2 = el(`<div class="fila f2"></div>`);
        f2.append(card("Qué tenés que completar", "En orden. Cada tarea sale de lo que tenés a cargo en el organigrama.", el(`<div class="po-tar">${D.tareas.map((t, i) => `<div class="t"><span class="i">${i + 1}</span><div><b>${esc(t.t)}</b><span>${esc(t.d)}</span></div></div>`).join("")}</div>`)),
          card("Metas que se miden con «Actualizar»", "Del manual de puestos y de los hallazgos a tu cargo.", D.metas.length ? tabla([{ t: "Indicador", k: "kpi", x: 1 }, { t: "Meta", k: "meta", x: 1 }, { t: "Frecuencia", k: "frec" }], D.metas) : '<span class="mut">Sin metas propias.</span>'));
        cu.append(f2);
      } else if (p0 === "partidas") partidas(cu, D, id, () => { v.cerrar(); cargar(true).then(() => ficha(id)); });
      else if (p0 === "mes") cu.append(card("Estado de resultados de todo lo que tiene a cargo", `Real hasta ${f.mes(m.cerrado)} (columnas sombreadas), presupuesto después. USD miles.`, erTabla(E, m.meses, nr)));
      else if (p0 === "equipo") cu.append(D.hijos.length ? card("Su equipo", "Tocá para abrir la ficha.", tabla([{ t: "Responsable", k: "n", x: 1 }, { t: "Venta", k: "ventas", fmt: M2 }, { t: "Margen", k: "margen", fmt: M2 }, { t: "Estructura", k: "estructura", fmt: M2 }, { t: "Resultado", k: "resultado", fmt: M2, signo: 1 }, { t: "Estado", k: "e" }],
        D.hijos.map(h => ({ ...h, n: `${esc(h.nombre)} <span class="mut">· ${esc(h.puesto)}</span>`, e: chipE(h.estado, D.estados) })), { clic: r => { v.cerrar(); ficha(r.id); }, barras: ["resultado"] })) : el(`<div class="aviso info">No tiene equipo con partidas.</div>`));
      else if (p0 === "control") controlFicha(cu, D);
    }
    dib();
  }

  function partidas(cu, D, id, recargar) {
    const m = D.meta, nr = m.real.length;
    const cl = D.partidas.filter(p => p.tipo === "cliente" || p.tipo === "nuevos"), ct = D.partidas.filter(p => p.tipo === "cuenta" || p.tipo === "impuesto"), ha = D.partidas.filter(p => p.tipo === "hallazgo");
    if (!D.partidas.length) { cu.append(el(`<div class="aviso info">No tiene partidas propias: su presupuesto es la suma de su equipo (pestaña «Equipo»).</div>`)); return; }
    if (cl.length) {
      const busca = el(`<input class="po-busca" placeholder="Buscar cliente o rubro…">`);
      const caja = el(`<div></div>`);
      const pint = () => {
        const q = busca.value.toLowerCase();
        const fs = cl.filter(p => !q || (p.detalle + " " + p.rubro + " " + p.entidad + " " + (p.cliente || "")).toLowerCase().includes(q)).sort((a, b) => b.venta_total - a.venta_total);
        const t = tabla([{ t: "Cliente", k: "c", x: 1 }, { t: "Rubro", k: "rubro" }, { t: "Plaza", k: "entidad" }, { t: "Grado", k: "g" }, { t: "Plazo", k: "pl" }, { t: "Margen", k: "mb" },
          { t: "Venta 25/26", k: "venta26", fmt: K0 }, { t: "Venta plan", k: "venta_total", fmt: K0 }, { t: "Recargo plazo", k: "recargo", fmt: K0 }, { t: "Contribución", k: "resultado", fmt: K0, signo: 1 }, { t: "", k: "ed" }],
          fs.slice(0, 400).map(p => ({ ...p, c: esc(p.detalle) + (p.tipo === "nuevos" ? ' <span class="chip av">nuevos</span>' : ""), g: chipG(p.drv.grado), pl: p.drv.plazo ? f.N(p.aj.plazo ?? p.drv.plazo) + " d" : "–",
            mb: P1(p.aj.mb ?? p.drv.mb), ed: Object.keys(p.aj).length ? '<span class="chip av">ajustada</span>' : "" })), { clic: (p, tr) => editor(tr, p), alto: 520, barras: ["venta_total"] });
        caja.innerHTML = ""; caja.append(t);
        if (fs.length > 400) caja.append(el(`<div class="mut" style="margin-top:6px">Se muestran los 400 de mayor venta; buscá para ver el resto.</div>`));
      };
      busca.oninput = pint; pint();
      const tot = { v: sum(cl.map(p => p.venta_total)), r: sum(cl.map(p => p.recargo)), c: sum(cl.map(p => p.resultado)) };
      cu.append(card(`Cartera: ${f.N(cl.length)} partidas cliente × rubro`, `Venta del ejercicio ${M2(tot.v)} M · recargo por plazo ${K0(tot.r)} mil · contribución ${M2(tot.c)} M. Tocá una fila para ajustarla: volumen, margen, plazo o mes a mes.`, el(`<div></div>`), { acc: "" }));
      cu.lastChild.querySelector(".cuerpo").append(busca, caja);
    }
    if (ct.length) cu.append(card(`Cuentas: ${ct.length}`, "Cada cuenta del estado de resultados de tus entidades. Base: 2025/26 mes a mes al ritmo real de 2026/27. Tocá para corregir el total o mes a mes.",
      tabla([{ t: "Cuenta", k: "c", x: 1 }, { t: "Entidad", k: "entidad" }, { t: "Línea", k: "linea" }, { t: "Criterio", k: "cr" }, { t: "Plan del ejercicio", k: "resultado", fmt: K0, signo: 1 }, { t: "", k: "ed" }],
        ct.sort((a, b) => Math.abs(b.resultado) - Math.abs(a.resultado)).map(p => ({ ...p, c: `${esc(p.detalle)} <span class="mut">${esc(p.cuenta || "")}</span>`, cr: CRIT[p.drv.regla] ? CRIT[p.drv.regla](p.drv) : "35 % del resultado", ed: Object.keys(p.aj).length ? '<span class="chip av">ajustada</span>' : "" })),
        { clic: (p, tr) => editor(tr, p), alto: 520, barras: ["resultado"] })));
    if (ha.length) cu.append(card("Hallazgos a tu cargo", "Efecto presupuestado de cada hallazgo de la consultoría que te toca ejecutar.", tabla([{ t: "Hallazgo", k: "detalle", x: 1 }, { t: "Línea", k: "linea" }, { t: "Efecto en el ejercicio", k: "resultado", fmt: K0, signo: 1 }], ha)));
    function editor(tr, p) {
      document.querySelectorAll(".po-ed").forEach(x => x.closest("tr").remove());
      const cli = p.tipo === "cliente" || p.tipo === "nuevos";
      const vals = cli ? p.venta : p.meses;
      const ed = el(`<tr><td colspan="20" style="position:static;white-space:normal;text-align:left"><div class="po-ed"><b>${esc(p.detalle)}</b> <span class="mut">${esc(p.rubro || p.linea || "")} · ${esc(p.entidad)}</span>
        <div class="g" style="margin-top:8px">${cli ? `<label>Volumen (% de lo propuesto)<input id="vol" type="number" step="1" value="${Math.round((p.aj.vol ?? 1) * 100)}"></label>
          <label>Margen bruto %<input id="mb" type="number" step="0.1" value="${((p.aj.mb ?? p.drv.mb) * 100).toFixed(1)}"></label>
          ${p.tipo === "cliente" ? `<label>Plazo medio (días)<input id="plazo" type="number" step="1" value="${Math.round(p.aj.plazo ?? p.drv.plazo)}"></label>` : ""}
          <label style="flex-direction:row;align-items:center;gap:6px;margin-top:16px"><input id="baja" type="checkbox" ${p.aj.baja ? "checked" : ""} style="width:auto"> Cliente perdido</label>
          <div class="mut" style="font-size:11.5px">Grado ${p.drv.grado || "–"}${p.drv.tasa ? ` · tasa del grado ${P1(p.drv.tasa)} anual` : ""}${p.drv.pd != null ? ` · prob. de mora ${P1(p.drv.pd)}` : ""} · ritmo de la plaza ${f.N(p.drv.g, 3)}</div>`
          : `<label>Total presupuestado (USD, meses abiertos)<input id="anual" type="number" step="100" value="${Math.round(sum(p.meses.slice(nr)))}"></label><div class="mut" style="font-size:11.5px">${CRIT[p.drv.regla] ? CRIT[p.drv.regla](p.drv) : ""}</div>`}</div>
        <div class="ms">${m.meses.map((mm, i) => `<label>${f.mes(mm)}<input data-i="${i}" type="number" step="100" value="${Math.round(vals[i])}" ${i < nr ? "disabled title='Real cerrado'" : ""}></label>`).join("")}</div>
        <div class="mut" style="font-size:11.5px;margin-top:6px">${cli ? "Mes a mes = venta en USD (incluye el recargo por plazo). Si cambiás un mes, ese valor manda." : "Mes a mes en USD con signo de resultado (gasto negativo). Si cambiás un mes, ese valor manda."}</div>
        <div style="display:flex;gap:8px;margin-top:10px"><button class="btn pri" id="ok">Guardar</button><button class="btn" id="rst">Volver a la propuesta</button><button class="btn" id="no">Cancelar</button></div></div></td></tr>`);
      tr.after(ed);
      const q = s => ed.querySelector(s);
      const meses0 = vals.map(x => Math.round(x));
      q("#no").onclick = () => ed.remove();
      q("#rst").onclick = () => guardar({});
      q("#ok").onclick = () => {
        const d = {};
        if (cli) { const vv = +q("#vol").value / 100; if (Math.abs(vv - 1) > 1e-6) d.vol = vv; const mb = +q("#mb").value / 100; if (Math.abs(mb - p.drv.mb) > 1e-6) d.mb = mb; if (q("#plazo") && +q("#plazo").value !== Math.round(p.drv.plazo)) d.plazo = +q("#plazo").value; if (q("#baja").checked) d.baja = true; }
        else { const a = +q("#anual").value; if (Math.abs(a - Math.round(sum(p.meses.slice(nr)))) > 1) d.anual = a; }
        const ms = [...ed.querySelectorAll(".ms input")].map(x => +x.value); if (ms.some((x, i) => i >= nr && x !== meses0[i])) d.meses = ms.map((x, i) => i < nr ? null : x);
        guardar(d);
      };
      async function guardar(d) { try { await api("/api/organizacion/ppto/ajuste", { method: "POST", body: { pid: p.id, datos: d } }); toast("Guardado. Se recalculó toda la cadena hasta la empresa."); recargar(); } catch (e) { toast(e.message); } }
    }
  }
  const CRIT = { venta: d => `con la venta (× ${f.N(d.f, 2)})`, fijo: d => `fijo al ritmo real 26/27 (× ${f.N(d.f, 2)})`, nivel: () => "nivel de 2025/26", fx: () => "mitad de 2025/26 (banda de posición en pesos)", cero: () => "cero: el costo contable debe igualar al de factura" };

  function erTabla(E, meses, nr, extra) {
    const filas = ["Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones y recuperos", "Otros ingresos operativos", "Gastos: fijo", "Gastos: semifijo y no recurrente", "Gastos: variable", "Estructura", "EBITDA", "Amortizaciones", "EBIT", "Resultados financieros", "Resultado antes de impuestos", "Impuesto a las ganancias", "Resultado neto", "Sueldos y cargas"];
    const TOT = new Set(["Margen bruto", "Estructura", "EBITDA", "EBIT", "Resultado antes de impuestos", "Resultado neto"]);
    let h = `<div class="tw"><table class="t"><thead><tr><th>USD miles</th>${meses.map((mm, i) => `<th class="${i < nr ? "real" : ""}">${f.mes(mm)}${i < nr ? "<br>real" : "<br>ppto"}</th>`).join("")}<th>Ejercicio</th>${(extra || []).map(x => `<th>${esc(x.t)}</th>`).join("")}</tr></thead><tbody>`;
    filas.forEach(k => { const a = E[k] || []; h += `<tr class="${TOT.has(k) ? "tot" : ""}" ${k === "Resultado neto" ? 'style="font-size:14px"' : ""}><td>${esc(k)}${k === "Sueldos y cargas" ? ' <span class="mut">(incluido en estructura)</span>' : ""}</td>${a.map((v, i) => `<td class="${i < nr ? "real" : ""} ${v < 0 ? "neg" : ""}">${K0(v)}</td>`).join("")}<td class="${sum(a) < 0 ? "neg" : ""}"><b>${K0(sum(a))}</b></td>${(extra || []).map(x => `<td>${x.d && x.d[k] != null ? K0(x.d[k]) : "–"}</td>`).join("")}</tr>`; });
    return el(h + "</tbody></table></div>");
  }

  // ================================================================ 3. estado de resultados
  function erTab(c) {
    const m = A.meta, nr = m.real.length, cmp = A.comparacion || {};
    const extra = [{ t: "2025/26 real", d: cmp.EJ26 }, { t: "EJ27 original", d: cmp["EJ27 original"] }];
    c.append(card("Estado de resultados contable del plan", `Mismas líneas y mismo criterio que «Estados financieros»: real hasta ${f.mes(m.cerrado)} (sombreado), presupuesto por partida después. «EJ27 original» es la versión de la plataforma del ${cmp["EJ27 original_nombre"] ? esc(cmp["EJ27 original_nombre"]) : "22/10"}, armada antes de los hallazgos.`, erTabla(A.er, m.meses, nr, extra)));
    const rn = sum(A.er["Resultado neto"]), o = (cmp["EJ27 original"] || {})["Resultado neto"];
    if (o != null) c.append(el(`<div class="aviso info"><b>Por qué el plan da ${M2(rn)} M y la versión original ${M2(o)} M.</b> La original suponía +4,2 % de venta y USD 1,56 M por cobrar el plazo. El plan parte de lo real de ${f.mes(m.real[0])}–${f.mes(m.cerrado)} (resultado ${M2(sum(A.er["Resultado neto"].slice(0, nr)))} M), mide el precio del plazo cliente por cliente (USD ${K0(A.recargo)} mil en el ejercicio: entre 91 y 300 días el recargo ya está en la lista) y reconoce dos costos que la original no tenía: la previsión por pérdida esperada (USD 0,89 M una vez) y el fideicomiso (USD ${K0(-((A.hallazgos.find(h => h.id === "fideicomiso") || {}).efecto_ej27 || 0))} mil). La utilidad recurrente es ${M2(rn - sum(A.hallazgos.filter(h => h.id === "prevision" || h.id === "fideicomiso").map(h => h.efecto_ej27 || 0)))} M.</div>`));
  }

  // ================================================================ 4. hallazgos
  function hal(c) {
    const g = el(`<div class="po-hal"></div>`);
    A.hallazgos.forEach(h => {
      const ef = h.efecto_ej27;
      const d = el(`<div class="regla"><div class="a">${esc(h.fuente)}</div><div class="r">${esc(h.titulo)}</div>
        <div class="v">${ef != null ? `Efecto en el ejercicio: <b class="${ef < 0 ? "neg" : "pos"}">${ef >= 0 ? "+" : ""}${K0(ef)} mil USD</b>` : `Meta: <b>${esc(h.meta || "")}</b>`}${h.como === "cliente" ? " · dentro de cada partida de cliente" : h.como === "linea" ? " · partida propia" : h.como === "meta" ? " · se mide con el balance" : ""}</div>
        <div class="p">${esc(h.que)}</div><div class="q">Responsable: <b>${esc(nombre(h.responsable))}</b>${h.ejecutan ? ` · ejecutan: ${esc(h.ejecutan)}` : ""} · se mide: ${esc(h.mide)}${h.desde ? ` · desde ${f.mes(h.desde)}` : ""}${h.intensidad != null && h.como !== "meta" ? ` · intensidad ${f.N(h.intensidad * 100)} %` : ""}</div></div>`);
      if (A.yo.direccion && h.como !== "meta") {
        const e = el(`<div style="display:flex;gap:8px;align-items:center;margin-top:8px;font-size:12px"><label>Intensidad % <input type="number" value="${Math.round((h.intensidad ?? 1) * 100)}" style="width:70px"></label><label>Desde <input type="month" value="${h.desde || ""}" style="width:140px"></label><button class="btn chico">Aplicar</button></div>`);
        e.querySelector("button").onclick = async () => { const [i, m] = e.querySelectorAll("input"); try { await api("/api/organizacion/ppto/hallazgo", { method: "POST", body: { id: h.id, intensidad: +i.value / 100, desde: m.value || null } }); toast("Hallazgo actualizado: se recalculó el plan."); await cargar(true); hal(limpio(c)); } catch (er) { toast(er.message); } };
        d.append(e);
      }
      g.append(d);
    });
    const efs = A.hallazgos.filter(h => h.efecto_ej27 != null);
    c.append(el(`<div class="po-hero">${hk("Hallazgos con efecto en resultados", efs.length, `${A.hallazgos.length - efs.length} metas de balance y liquidez`, "--s1")}${hk("Efecto neto en el ejercicio", M2(sum(efs.map(h => h.efecto_ej27))) + " M", "con sus plazos de implementación", "--s3", "ut")}${hk("Precio del plazo", K0(A.recargo) + " mil", "cliente por cliente, desde noviembre", "--s5")}</div>`));
    c.append(card("Hallazgos de la consultoría aplicados al presupuesto", "Cada uno con su responsable, cómo entra en los números y cómo se mide después con «Actualizar».", g));
  }

  // ================================================================ 5. control contra lo real
  async function ctl(c) {
    const C = await api("/api/organizacion/ppto/control");
    if (C.aviso) c.append(el(`<div class="aviso info">${esc(C.aviso)} Foto de lo real: hasta ${f.mes(C.hasta)}, último cierre ${f.mes(C.cerrado)}. Tocá «Actualizar» para traer lo nuevo del ERP.</div>`));
    if (!C.meses.length) { c.append(card("Cómo va a funcionar", "", `<ul class="lista"><li>Con cada cierre, «Actualizar» trae del ERP la venta de cada cliente por rubro y cada cuenta del estado de resultados.</li><li>Cada valor real cae en la misma partida que se presupuestó: el desvío se explica cliente por cliente y cuenta por cuenta.</li><li>Los desvíos suben por el organigrama: el RTAC ve sus clientes, el líder su plaza, el gerente su región y el Directorio la empresa.</li><li>Lo real que no tiene partida (un cliente nuevo de otro vendedor, una cuenta nueva) aparece aparte para asignarlo.</li></ul>`)); return; }
    const filas = A.nodos.filter(n => C.por_nodo[n.id]).map(n => ({ id: n.id, n: `${esc(n.nombre)} <span class="mut">· ${esc(n.puesto)}</span>`, ...C.por_nodo[n.id], var: C.por_nodo[n.id].real - C.por_nodo[n.id].ppto }));
    c.append(card(`Desvío por responsable · ${C.meses.map(f.mes).join(", ")}`, "Resultado real contra presupuesto de las partidas propias de cada uno (USD miles). Tocá para ver sus partidas.",
      tabla([{ t: "Responsable", k: "n", x: 1 }, { t: "Venta ppto", k: "venta_ppto", fmt: K0 }, { t: "Venta real", k: "venta_real", fmt: K0 }, { t: "Resultado ppto", k: "ppto", fmt: K0 }, { t: "Resultado real", k: "real", fmt: K0 }, { t: "Desvío", k: "var", fmt: K0, signo: 1 }],
        filas.sort((a, b) => Math.abs(b.var) - Math.abs(a.var)), { clic: r => ficha(r.id), barras: ["var"], alto: 560 })));
    const sp = Object.entries(C.sin_partida || {}).map(([k, v]) => ({ k: k.slice(2), tipo: k.startsWith("x:") ? "Venta de un cliente sin partida" : "Cuenta sin partida", r: Object.values(v).reduce((a, b) => a + b, 0) })).filter(r => Math.abs(r.r) > 1);
    if (sp.length) c.append(card("Real sin partida presupuestada", "Movimientos reales que no tienen una partida con la misma clave: una cuenta contable nueva o la venta de un cliente que no estaba en ninguna cartera. Se asignan al regenerar la propuesta.", tabla([{ t: "Entidad", k: "k", x: 1 }, { t: "Qué es", k: "tipo" }, { t: "Resultado real", k: "r", fmt: K0, signo: 1 }], sp)));
    c.append(card("Estado de resultados: real contra plan", "", tabla([{ t: "Línea", k: "linea", x: 1 }, { t: "Plan", k: "ppto", fmt: K0 }, { t: "Real", k: "real", fmt: K0 }, { t: "Desvío", k: "d", fmt: K0, signo: 1 }], C.er.map(r => ({ ...r, d: r.real - r.ppto })), { tot: r => ["Margen bruto", "EBITDA", "Resultado neto"].includes(r.linea) })));
  }
  function controlFicha(cu, D) {
    const C = D.control;
    if (!C || C.error) { cu.append(el(`<div class="aviso err">${esc((C || {}).error || "Sin control")}</div>`)); return; }
    if (!C.meses || !C.meses.length) { cu.append(el(`<div class="aviso info">${esc(C.aviso || "Todavía no hay meses presupuestados cerrados.")}</div>`)); return; }
    const por = {}; D.partidas.forEach(p => por[p.id] = p);
    cu.append(card(`Real contra presupuesto · ${C.meses.map(f.mes).join(", ")}`, `Plan ${K0(C.ppto)} mil · real ${K0(C.real)} mil · desvío ${K0(C.real - C.ppto)} mil USD`,
      tabla([{ t: "Partida", k: "n", x: 1 }, { t: "Venta ppto", k: "venta_ppto", fmt: K0 }, { t: "Venta real", k: "venta_real", fmt: K0 }, { t: "Resultado ppto", k: "ppto", fmt: K0 }, { t: "Real", k: "real", fmt: K0 }, { t: "Desvío", k: "var", fmt: K0, signo: 1 }],
        C.filas.filter(r => Math.abs(r.var) > 1 || Math.abs(r.ppto) > 1).sort((a, b) => Math.abs(b.var) - Math.abs(a.var)).map(r => ({ ...r, n: esc((por[r.id] || {}).detalle || r.id) + ((por[r.id] || {}).rubro ? ` <span class="mut">· ${esc(por[r.id].rubro)}</span>` : "") })), { alto: 520, barras: ["var"] })));
  }

  // ================================================================ supuestos base estimados (historia, estacionalidad, ruido y macro)
  async function sup(c) {
    const S = await api("/api/organizacion/ppto/supuestos");
    const E = S.estimacion, MC = S.macro;
    const tip = (t, d, fo) => `<span class="tipi" data-tip-t="${esc(t)}" data-tip="${esc(d)}" data-tip-f="${esc(fo || "")}">${esc(t)}</span>`;
    const pct = (x, d = 1) => x == null || !isFinite(x) ? "–" : f.P(x, d);
    const gx = x => x == null ? "–" : (x >= 1 ? "+" : "") + f.P(x - 1, 1);
    const acc = A.yo.direccion ? `<button class="btn" id="re">Re-estimar</button>` : "";
    if (!E) {
      c.append(card("Supuestos base", "La propuesta todavía no tiene los supuestos estimados con la historia y la macro.", A.yo.direccion ? `<button class="btn pri" id="re">Estimar los supuestos base</button>` : `<span class="mut">Los estima la Dirección.</span>`));
      const b = c.querySelector("#re"); if (b) b.onclick = () => reest(b, c);
      return;
    }
    const pi = E.prior_insumos || {};
    c.append(el(`<div class="po-hero">
      ${hk("Crecimiento de fondo (macro)", gx(1 + pi.g), "agro + ingreso del productor por tonelada", "--s1")}
      ${hk("Ruido de la venta año a año", pct(E.ruido.tendencia, 0), "por plaza × rubro: cuánto salta de un año a otro", "--s5")}
      ${hk("Ruido del ritmo del ejercicio", pct(E.ruido.ritmo, 0), `error de ${f.mes(S.meses[0])}–${f.mes(S.cerrado)} para predecir el año`, "--s4")}
      ${hk("Estacionalidad de varios años", pct((E.alfa || {}).Fitosanitarios, 0), "peso del perfil de la plaza sobre el año del cliente (fitosanitarios)", "--s3")}
      ${hk("Contracción del margen", f.N(E.v0_margen / 1e3, 0) + " mil", "V0: volumen al que el margen del cliente pesa la mitad", "--s7")}</div>`));
    // ---------------- escenario macro
    const meses = Object.keys(MC.meses).sort();
    const ind = {}; (E.indices || []).forEach(i => ind[i.ym] = i);
    const ed = A.yo.direccion;
    const inp = (m, k, v, st) => ed ? `<input class="c" data-m="${m}" data-k="${k}" type="number" step="${st}" value="${v ?? ""}" style="width:86px">` : (v ?? "–");
    const tm = el(`<div style="overflow:auto"><table class="t"><thead><tr><th>Mes</th>
      <th>${tip("Inflación mensual", "IPC nivel general esperado (REM BCRA, mediana).", "")}</th>
      <th>${tip("Dólar mayorista", "Promedio del mes esperado (REM BCRA, mediana).", "")}</th>
      <th>${tip("TCR contra el año anterior", "Tipo de cambio real: índice de precios ÷ dólar. Más de 1: el peso está más caro en dólares que en el mismo mes del año anterior, y los gastos en pesos pesan más en USD.", "(IPC ÷ dólar) ÷ (IPC ÷ dólar del mismo mes de 2025/26)")}</th>
      <th>${tip("TAMAR", "Tasa mayorista de bancos privados, TNA (REM BCRA).", "")}</th></tr></thead><tbody>
      ${S.meses.map(m => { const x = MC.meses[m], i = ind[m] || {}; const real = !x || m <= S.cerrado;
        return `<tr${real ? ' class="real"' : ""}><td>${f.mes(m)}${real ? ' <span class="mut">real</span>' : ""}</td>
        <td>${real ? "–" : inp(m, "inflacion", +(x.inflacion * 100).toFixed(2), "0.1")}${real ? "" : " %"}</td>
        <td>${real ? f.N(i.tc, 0) : inp(m, "tc", x.tc, "1")}</td><td>${f.N(i.tcr_vs_anterior, 3)}</td>
        <td>${real ? "–" : inp(m, "tamar", +(x.tamar * 100).toFixed(2), "0.1")}${real ? "" : " %"}</td></tr>`; }).join("")}</tbody></table></div>`);
    const par = el(`<div class="po-ed" style="margin-top:10px"><div class="g">
      <label>${tip("PBI 2027", "Crecimiento del PBI (REM). Mueve la venta de Combustibles.", "")}<input data-p="pbi" type="number" step="0.1" value="${+(MC.pbi * 100).toFixed(2)}" ${ed ? "" : "disabled"}></label>
      <label>${tip("PBI agro 2027", "Crecimiento del sector agropecuario (Presupuesto 2027): volumen de la actividad del productor.", "")}<input data-p="pbi_agro" type="number" step="0.1" value="${+(MC.pbi_agro * 100).toFixed(2)}" ${ed ? "" : "disabled"}></label>
      <label>Soja: cosecha anterior (USD/t)<input data-p="soja_a" type="number" value="${MC.precio_soja.cosecha_anterior}" ${ed ? "" : "disabled"}></label>
      <label>Soja: futuro de cosecha (USD/t)<input data-p="soja_f" type="number" value="${MC.precio_soja.futuro}" ${ed ? "" : "disabled"}></label>
      <label>Maíz: cosecha anterior (USD/t)<input data-p="maiz_a" type="number" value="${MC.precio_maiz.cosecha_anterior}" ${ed ? "" : "disabled"}></label>
      <label>Maíz: futuro de cosecha (USD/t)<input data-p="maiz_f" type="number" value="${MC.precio_maiz.futuro}" ${ed ? "" : "disabled"}></label>
      <label>${tip("Elasticidad al ingreso del productor", "Cuánto cambia la compra de insumos en USD por cada 1 % de cambio del ingreso por tonelada del productor.", "")}<input data-p="elasticidad_ingreso" type="number" step="0.05" value="${MC.elasticidad_ingreso}" ${ed ? "" : "disabled"}></label>
      <label>${tip("σ de la macro", "Error de la macro como predictor del crecimiento de fondo. Más chico: la macro pesa más contra la tendencia y el ritmo del ejercicio.", "")}<input data-p="sigma_macro" type="number" step="0.01" value="${MC.sigma_macro}" ${ed ? "" : "disabled"}></label></div>
      ${ed ? `<div style="margin-top:10px;display:flex;gap:8px;align-items:center;flex-wrap:wrap"><button class="btn pri" id="gm">Guardar el escenario y re-estimar</button><span class="mut">${S.macro_editado ? `Editado por ${esc(S.macro_editado.usuario)} el ${esc(S.macro_editado.fecha.replace("T", " ").slice(0, 16))}` : "Escenario de fábrica"}</span></div>` : ""}</div>`);
    const gtc = grafDiv();
    const fm = el(`<div class="fila f21"></div>`);
    const cm = el(`<div></div>`); cm.append(tm, par);
    fm.append(card("Escenario macro de los próximos meses", esc(MC.fuente), cm), card("Tipo de cambio real contra el año anterior", "Más de 1: el peso más caro en dólares que en el mismo mes de 2025/26 (los sueldos y gastos en pesos pesan más en USD).", gtc));
    c.append(fm);
    setTimeout(() => G.lineas(gtc, { x: S.meses.map(f.mes), unidad: "x", series: [{ n: "TCR ÷ mismo mes del año anterior", d: S.meses.map(m => (ind[m] || {}).tcr_vs_anterior) }, { n: "Sin cambio", d: S.meses.map(() => 1), punteada: true }] }), 0);
    if (ed) par.querySelector("#gm").onclick = async e => {
      const b = e.target, m = { meses: {} };
      tm.querySelectorAll("input[data-m]").forEach(i => { const o = m.meses[i.dataset.m] = m.meses[i.dataset.m] || {}; const v = +i.value; o[i.dataset.k] = i.dataset.k === "tc" ? v : v / 100; });
      const p = k => +par.querySelector(`[data-p="${k}"]`).value;
      Object.assign(m, { pbi: p("pbi") / 100, pbi_agro: p("pbi_agro") / 100, elasticidad_ingreso: p("elasticidad_ingreso"), sigma_macro: p("sigma_macro"),
        precio_soja: { cosecha_anterior: p("soja_a"), futuro: p("soja_f") }, precio_maiz: { cosecha_anterior: p("maiz_a"), futuro: p("maiz_f") } });
      b.disabled = true; b.textContent = "Re-estimando…";
      try { await api("/api/organizacion/ppto/macro", { method: "POST", body: { macro: m } }); toast("Escenario guardado: se re-estimaron todos los supuestos y se recalculó el plan.", 6000); await cargar(true); sup(limpio(c)); }
      catch (er) { toast(er.message); b.disabled = false; b.textContent = "Guardar el escenario y re-estimar"; }
    };
    // ---------------- venta por plaza × rubro
    const filas = (E.ventas || []).map(v => {
      const cp = n => (v.componentes || []).find(x => x.n === n) || {};
      const t = cp("tendencia"), r = cp("ritmo"), m = cp("macro");
      const h = v.historia || {}, ks = Object.keys(h);
      return { n: `${esc(v.entidad)} <span class="mut">· ${esc(v.rubro)}</span>`, ej: h[ks[ks.length - 1]], hist: ks.map(k => h[k]),
        t: t.g, tw: t.peso, r: r.g, rw: r.peso, m: m.g, mw: m.peso, g: v.g, p10: v.p10, p90: v.p90, mb0: v.mb_anterior, mb: v.mb };
    });
    const comp = (g, w) => g == null ? "–" : `${gx(1 + g)} <span class="mut" style="font-size:11px">· ${f.P(w || 0, 0)}</span>`;
    const spark = a => { const mx = Math.max(...a.map(x => x || 0)) || 1; return `<span style="display:inline-flex;gap:2px;align-items:flex-end;height:18px">${a.map(x => `<i style="width:6px;height:${Math.max(2, 18 * (x || 0) / mx)}px;background:var(--s1);border-radius:1px;display:inline-block"></i>`).join("")}</span>`; };
    c.append(card("Venta: crecimiento estimado por plaza × rubro",
      "Tres estimaciones del crecimiento, cada una con su peso según su ruido medido en la historia (el porcentaje gris). La banda P10–P90 suma el ruido propio de la serie: a nivel plaza × rubro la venta salta mucho de un año a otro.",
      tabla([{ t: "Plaza · rubro", k: "n", x: 1 }, { t: "EJ23→EJ26", k: "hist", fmt: v => spark(v) }, { t: "EJ26", k: "ej", fmt: K0 },
        { t: tip("Tendencia", "Crecimiento medio de los ejercicios cerrados.", "promedio de ln(venta EJ ÷ venta EJ anterior)"), k: "t", fmt: (v, r) => comp(v, r.tw) },
        { t: tip("Ritmo del ejercicio", "Meses cerrados de 2026/27 contra los mismos de 2025/26.", "ln(venta jul–sep 2026 ÷ jul–sep 2025)"), k: "r", fmt: (v, r) => comp(v, r.rw) },
        { t: tip("Macro", "Agro + elasticidad × ingreso del productor por tonelada (futuros de cosecha).", "ln(1 + PBI agro) + ε · ln(ingreso futuro ÷ ingreso de la cosecha anterior)"), k: "m", fmt: (v, r) => comp(v, r.mw) },
        { t: tip("Estimado", "Combinación por precisión: cada estimación pesa 1 ÷ σ².", "exp(Σ wᵢ · xᵢ ÷ Σ wᵢ)"), k: "g", fmt: v => `<b>${gx(v)}</b>` },
        { t: "P10 – P90", k: "p10", fmt: (v, r) => `<span class="mut">${gx(v)} a ${gx(r.p90)}</span>` },
        { t: tip("Margen", "Margen bruto de la plaza × rubro: último ejercicio, promedio de varios años y ritmo del ejercicio, combinados por precisión.", "1 − costo ÷ venta"), k: "mb", fmt: (v, r) => `${pct(r.mb0)} → <b>${pct(v)}</b>` }], filas, { alto: 560 })));
    // ---------------- gastos en pesos
    const gs = (E.gastos || []).map(g => ({ n: `${esc(g.linea)}${g.sueldo ? " · sueldos y cargas" : ""}`, beta: g.beta, bd: g.beta_datos, base: g.base_ppto, est: g.estimado, d: g.estimado - g.base_ppto }));
    c.append(card("Gastos en pesos: el tipo de cambio real",
      "En USD, un gasto en pesos sube cuando la inflación le gana al dólar. β = cuánto se mueve cada clase de gasto con el tipo de cambio real (1 = totalmente en pesos), estimado con la historia y contraído hacia 0,8; después se corrige el nivel con los meses cerrados según su ruido. Base = 2025/26 en los mismos meses.",
      tabla([{ t: "Clase de gasto", k: "n", x: 1 }, { t: tip("β", "Sensibilidad al tipo de cambio real usada (entre 0 y 1).", "ln(gasto USD 12 m) = a + β · ln(TCR 12 m)"), k: "beta", fmt: v => f.N(v, 2) },
        { t: "β de los datos", k: "bd", fmt: v => v == null ? "–" : `<span class="mut">${f.N(v, 2)}</span>` },
        { t: "Base 2025/26 (meses a presupuestar)", k: "base", fmt: K0 }, { t: "Estimado", k: "est", fmt: K0 }, { t: "Diferencia", k: "d", fmt: K0, signo: 1 }], gs)));
    c.append(card("Cómo se estimó cada supuesto", `Estimado el ${f.fecha(E.fecha)}. Cada responsable edita sus partidas y envía el dato definitivo: sus ajustes se aplican encima de esta estimación.`, `<ul class="lista">
      <li><b>Venta.</b> Por plaza × rubro, tres estimaciones del crecimiento en USD: la tendencia de los ejercicios cerrados, el ritmo de los meses cerrados de este ejercicio y la macro. Cada una pesa según cuánto se equivocó en la historia (ruido): con la venta saltando ${pct(E.ruido.tendencia, 0)} de un año a otro y el ritmo de ${S.meses.indexOf(S.cerrado) + 1} meses errando ${pct(E.ruido.ritmo, 0)}, la macro pesa más.</li>
      <li><b>Estacionalidad.</b> El mes a mes de cada cliente mezcla su propio 2025/26 con el perfil de varios años de su plaza × rubro. La mezcla que mejor predijo 2025/26 desde 2024/25 fue ${Object.entries(E.alfa || {}).map(([r, a]) => `${esc(r)} ${f.P(a, 0)}`).join(", ")} de perfil de la plaza: el calendario de un cliente en un año es casi todo ruido.</li>
      <li><b>Margen.</b> El de la plaza × rubro más el desvío propio de cada cliente, que pesa V ÷ (V + ${f.N(E.v0_margen / 1e3, 0)} mil USD): en la historia el margen propio de un cliente casi no anticipa el del año siguiente, así que se usa el de su plaza.</li>
      <li><b>Gastos en pesos.</b> Base 2025/26 del mismo mes × (tipo de cambio real proyectado ÷ el de ese mes)^β, por el nivel de los meses cerrados. Los gastos variables, las bonificaciones y los recuperos siguen a la venta estimada de su plaza.</li>
      <li><b>Lo que no se estima acá:</b> el plazo de cada cliente (sale de su cuenta corriente), los hallazgos de la consultoría (pestaña Hallazgos) y el impuesto (35 % del resultado).</li></ul>`, { acc }));
    const b = c.querySelector("#re"); if (b) b.onclick = () => reest(b, c);
  }
  async function reest(b, c) {
    b.disabled = true; b.textContent = "Estimando…";
    try { await api("/api/organizacion/ppto/reestimar", { method: "POST", body: {} }); toast("Supuestos re-estimados: se recalculó el plan.", 5000); await cargar(true); sup(limpio(c)); }
    catch (e) { toast(e.message); b.disabled = false; b.textContent = "Re-estimar"; }
  }

  // ================================================================ 6. método
  function metodo(c) {
    c.append(card("De la unidad mínima a la empresa", "Seis niveles. Cada uno suma el de abajo y agrega lo suyo; nadie presupuesta lo que no controla.", pasos(A.metodo)));
    const fl = el(`<div class="fila f2"></div>`);
    fl.append(card("Qué es una partida", "", `<ul class="lista">
      <li><b>Cliente × rubro × plaza</b>, mes a mes: venta, margen y plazo. Es del RTAC que le vende. La propuesta trae lo que compró en 2025/26 y lo lleva a 2026/27 con los supuestos base estimados (tendencia, ritmo del ejercicio y macro, estacionalidad de varios años y margen de su plaza; pestaña «Supuestos base»), más el recargo del plazo según su grado de riesgo.</li>
      <li><b>Clientes nuevos</b> de cada vendedor: los que empezaron a comprar en 2026/27, proyectados con la estacionalidad de la plaza (hasta el 35 % de la plaza).</li>
      <li><b>Cuenta contable × entidad</b>, mes a mes: todo el resto del estado de resultados. Es del responsable de la entidad. Lo variable va con la venta; lo que se paga en pesos, con el tipo de cambio real proyectado y el nivel de los meses cerrados.</li>
      <li><b>Hallazgo</b>: el efecto de una decisión de la consultoría que no vive dentro de otra partida (ahorros, previsión, costo del fideicomiso).</li>
      <li><b>Impuesto a las ganancias</b>: 35 % del resultado del ejercicio menos la planificación fiscal; lo carga Contabilidad.</li></ul>`),
      card("Estados y aprobación", "", `<ul class="lista"><li>${chipE("pendiente", A.estados)} nadie tocó la propuesta.</li><li>${chipE("en_carga", A.estados)} el responsable está revisando sus partidas.</li><li>${chipE("enviado", A.estados)} terminó: lo revisa su jefe directo.</li><li>${chipE("observado", A.estados)} el jefe pidió cambios (con nota).</li><li>${chipE("aprobado", A.estados)} el jefe lo aprobó: entra en el compromiso de la división.</li></ul>
      <p class="t2">Cada ajuste recalcula al instante toda la cadena: cartera, plaza, región, división y empresa. La base nunca se pisa: «Volver a la propuesta» deshace el ajuste.</p>
      <p class="t2">Después, cada cierre se controla con la misma clave: <b>Actualizar</b> trae lo real del ERP y el desvío aparece en la partida, en el responsable y en cada nivel hacia arriba.</p>`));
    c.append(fl);
    const meta = A.meta;
    c.append(card("La propuesta", `Generada el ${f.fecha(meta.generado)} por ${esc(meta.generado_por || "")} con lo real hasta ${f.mes(meta.cerrado)} (foto ${String(meta.foto || "").replace("T", " ").slice(0, 16)}).`,
      A.yo.direccion ? `<div class="aviso">Regenerar arma de nuevo la propuesta desde lo real: <b>los ajustes de cada responsable se conservan</b> si la partida sigue existiendo.</div><button class="btn" id="regen">Regenerar la propuesta</button>` : ""));
    setTimeout(() => { const b = document.getElementById("regen"); if (b) b.onclick = () => generar(b); }, 0);
  }
})();
