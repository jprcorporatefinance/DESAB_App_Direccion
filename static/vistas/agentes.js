/* Mellizo digital: agentes por puesto generados del manual de Organización. Plantel jerárquico, encargo de tareas,
   seguimiento de cada corrida (herramientas, delegaciones, propuestas) y la bandeja donde la persona aprueba o rechaza. */
"use strict";
(function () {
  const { api, el, card, kpis, tabla, f, esc, toast } = UI;
  const usd = x => x == null ? "–" : f.usd(x);
  // markdown mínimo (títulos, listas, negritas, tablas) para el temario
  function md(t) {
    const inl = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`(.+?)`/g, "<code>$1</code>");
    let h = "", lista = 0, tab = false;
    const cerrar = () => { if (lista) { h += "</ul>".repeat(lista); lista = 0; } if (tab) { h += "</tbody></table></div>"; tab = false; } };
    for (const l of (t || "").split(/\r?\n/)) {
      if (/^\s*\|/.test(l)) { const c = l.trim().replace(/^\||\|$/g, "").split("|").map(x => x.trim());
        if (c.every(x => /^:?-{2,}:?$/.test(x))) continue;
        if (!tab) { cerrar(); tab = true; h += `<div class="tw"><table class="t"><thead><tr>${c.map(x => `<th>${inl(x)}</th>`).join("")}</tr></thead><tbody>`; }
        else h += `<tr>${c.map(x => `<td class="x">${inl(x)}</td>`).join("")}</tr>`; continue; }
      const m = l.match(/^(#{1,4})\s+(.*)/); if (m) { cerrar(); h += `<h${m[1].length + 2} style="margin:12px 0 6px">${inl(m[2])}</h${m[1].length + 2}>`; continue; }
      const b = l.match(/^(\s*)(?:[-*]|\d+\.)\s+(.*)/);
      if (b) { if (tab) cerrar(); const n = Math.floor(b[1].length / 2) + 1; while (lista < n) { h += "<ul>"; lista++; } while (lista > n) { h += "</ul>"; lista--; } h += `<li>${inl(b[2])}</li>`; continue; }
      if (!l.trim()) { cerrar(); continue; }
      cerrar(); h += `<p>${inl(l)}</p>`;
    }
    cerrar(); return `<div class="t2 ag-md">${h}</div>`;
  }

  const TAREAS = {
    directorio: "Prepará el temario de la próxima reunión del Directorio: tomá lo que excede a los directores, pedí análisis a quien corresponda si falta, simulá el efecto de las palancas de capital (cobro y stock) y recomendá qué decidir en cada tema, ordenado por efecto en el EVA y urgencia. Guardá el temario.",
    dir_ayf: "Con el diagnóstico de causas y la cartera vencida, armá un plan de 90 días para bajar los días de cobro hacia 70, delegando el análisis en tu gerente, y dictaminá lo que te llegue.",
    ger_ayf: "Prepará el informe semanal de caja y cobranzas para el Comité de Dirección: posición del día contra la caja mínima, cartera vencida y propuestas de tus equipos. Dictaminá lo que esté dentro de tu escala.",
    sup_cc: "Revisá la cartera vencida a más de 30 días: elegí los 10 clientes más críticos, pedile a la ejecutiva la carpeta y las propuestas, y dictaminalas.",
    ejec_cc: "Armá la carpeta de crédito de los 5 clientes con más vencido a más de 30 días y proponé para cada uno la acción de cobranza y el límite que corresponde.",
    resp_tes: "Revisá la posición de caja del día contra la caja mínima y proponé qué hacer con el excedente o el faltante dentro de la escala de financiamiento.",
    dir_mlc: "Pedile a cada gerente comercial el diagnóstico de su región (vendedores con EVA negativo, plazo que no se cobra, pedidos chicos) y armá un plan comercial de 90 días con las propuestas que entren en la escala.",
    ger_com1: "Revisá los vendedores de tu región con EVA negativo y el recargo por plazo que no se cobra; proponé las tres acciones de mayor efecto en el EVA y dictaminá lo que te traiga el RTAC.",
    ger_com2: "Revisá los vendedores de tu región con EVA negativo y el recargo por plazo que no se cobra; proponé las tres acciones de mayor efecto en el EVA y dictaminá lo que te traiga el RTAC.",
    ger_com3: "Revisá los vendedores de tu región con EVA negativo y el recargo por plazo que no se cobra; proponé las tres acciones de mayor efecto en el EVA y dictaminá lo que te traiga el RTAC.",
    rtac1: "Armá la tabla de recargo por plazo (30 a 240 días, grados A a D) para una venta de 10.000 USD y proponé cómo aplicarla en las ventas a cosecha de la región.",
    rtac2: "Armá la tabla de recargo por plazo (30 a 240 días, grados A a D) para una venta de 10.000 USD y proponé cómo aplicarla en las ventas a cosecha de la región.",
    rtac3: "Armá la tabla de recargo por plazo (30 a 240 días, grados A a D) para una venta de 10.000 USD y proponé cómo aplicarla en las ventas a cosecha de la región.",
    dir_cyg: "Con tu gerente, revisá la posición de granos, la cobertura propuesta y lo que Granos necesita para pagar su estructura; armá las propuestas para el Comité de Riesgo.",
    ger_gra: "Revisá la exposición abierta por cereal contra la escala, los contratos a fijar vencidos y la propuesta de cobertura; proponé y dictaminá lo que corresponda.",
    com_gra: "Revisá la posición y el canje esperado y proponé cómo llevar la comisión de consignación hacia el equilibrio y qué coberturas hacen falta.",
  };
  const ESTADO = { corriendo: "av", terminada: "ok", error: "no", truncada: "av", declinada: "no", "en dictamen": "neu", "para aprobar": "av", aprobada: "ok", rechazada: "no", "rechazada por dictamen": "no" };
  const chip = s => `<span class="chip ${ESTADO[s] || "neu"}">${esc(s)}</span>`;
  let PL = null, EST = null;

  function ventana() {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); velo._cerrada = true; };
    const k = e => { if (e.key === "Escape") cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    const c = velo.querySelector(".dr-cuerpo"); c._velo = velo; return c;
  }
  const nombre = id => (PL && PL[id] ? PL[id].puesto : id);

  // ---------------------------------------------------------------- plantel
  function arbol(root) {
    const raiz = Object.values(PL).filter(a => !a.jefe);
    const nodo = a => `<li><div class="ag-nodo ag-${a.tipo}">
        <div><b>${esc(a.puesto)}</b> <span class="chip ${a.tipo === "decisional" ? "av" : "neu"}">${a.tipo}</span> <span class="t2">nivel ${a.nivel} · perfil ${esc(a.perfil || "–")} · ${esc(a.procs.join(", "))}</span></div>
        <div class="t2">${a.herramientas.length} herramientas · ${esc(a.modelo)} (esfuerzo ${esc(a.esfuerzo)})${a.conceptos.length ? " · autoriza: " + esc(a.conceptos.join(", ")) : ""}</div>
        <div class="ag-acc"><button class="btn chico pri" data-enc="${a.id}">Encargar tarea</button> <button class="btn chico" data-ins="${a.id}">Ver instrucción</button></div></div>
        ${a.subordinados.length ? `<ul>${a.subordinados.map(s => nodo(PL[s])).join("")}</ul>` : ""}</li>`;
    const e = el(`<ul class="ag-arbol">${raiz.map(nodo).join("")}</ul>`);
    e.querySelectorAll("[data-enc]").forEach(b => b.onclick = () => encargar(b.dataset.enc));
    e.querySelectorAll("[data-ins]").forEach(b => b.onclick = () => { const a = PL[b.dataset.ins], v = ventana();
      v.innerHTML = `<h3 style="margin:0 40px 6px 0">${esc(a.puesto)}: instrucción generada del manual</h3><p class="t2">Se arma sola con el puesto, sus procedimientos, la escala de autorizaciones vigente y los principios de gobierno. Si RRHH cambia el manual, cambia el agente.</p>
        <pre class="ag-pre">${esc(a.sistema)}</pre><p class="t2">Herramientas: ${a.herramientas.map(esc).join(", ")}</p>`; });
    root.append(card("Plantel: un mellizo por puesto", "Administración y Finanzas (P02 Crédito y cobranzas, P07 Tesorería), Comercial (P01 Venta, cotización y facturación) y Granos (P05). Los decisionales dictaminan contra la escala; los operativos buscan datos y proponen.", e));
  }

  function encargar(aid) {
    const v = ventana();
    v.innerHTML = `<h3 style="margin:0 40px 6px 0">Encargar una tarea a ${esc(nombre(aid))}</h3>
      <p class="t2">El agente trabaja con los datos de la plataforma que ve su puesto, delega en quienes le reportan y deja sus propuestas en la bandeja. No ejecuta nada: aprueba la persona.</p>
      <textarea class="ag-tarea" rows="6">${esc(TAREAS[aid] || "")}</textarea>
      <div style="margin-top:10px"><button class="btn pri">Encargar</button> <span class="t2 ag-msg"></span></div>`;
    const b = v.querySelector("button.pri");
    if (!EST.credencial) { b.disabled = true; v.querySelector(".ag-msg").textContent = "Falta la credencial de la API de Claude en el servidor."; }
    b.onclick = async () => {
      b.disabled = true;
      try { const r = await api("/api/agentes/encargar", { method: "POST", body: { agente: aid, tarea: v.querySelector("textarea").value } });
        v._velo.remove(); seguir(r.corrida); }
      catch (e) { b.disabled = false; v.querySelector(".ag-msg").textContent = e.message; }
    };
  }

  // ---------------------------------------------------------------- corridas
  function pasosHtml(c, nivel = 0) {
    const icon = { tarea: "▶", texto: "💬", herramienta: "🔧", resultado: "↳", error: "⚠" };
    const corto = (s, n = 600) => { s = s || ""; return s.length > n ? s.slice(0, n) + "…" : s; };
    let h = `<div class="ag-corrida" style="margin-left:${nivel * 18}px"><div><b>${esc(nombre(c.agente))}</b> ${chip(c.estado)} <span class="t2">#${c.id} · ${esc((c.inicio || "").slice(11))}${c.fin ? "–" + esc(c.fin.slice(11)) : ""} · ${f.N(c.tokens_in, 0)} entrada (${f.N(c.cache_leido, 0)} de caché) · ${f.N(c.tokens_out, 0)} salida</span></div>`;
    const hijas = [...(c.hijas || [])];
    c.pasos.forEach(p => {
      if (p.tipo === "resultado" && p.nombre === "delegar" && hijas.length) { h += pasosHtml(hijas.shift(), nivel + 1); return; }
      const txt = p.tipo === "herramienta" ? `${esc(p.nombre)} <span class="t2">${esc(corto(p.entrada, 300))}</span>` : esc(corto(p.salida || p.entrada, p.tipo === "texto" ? 4000 : 500));
      h += `<div class="ag-paso ag-${p.tipo}"><span>${icon[p.tipo] || "·"}</span><div>${txt}</div></div>`;
    });
    hijas.forEach(x => h += pasosHtml(x, nivel + 1));
    if (c.error) h += `<div class="aviso err">${esc(c.error)}</div>`;
    return h + "</div>";
  }
  function seguir(cid) {
    const v = ventana();
    const pintar = async () => {
      if (v._velo._cerrada) return;
      try {
        const { corrida: c } = await api(`/api/agentes/corrida/${cid}`);
        const vivo = JSON.stringify(c).includes('"corriendo"');
        v.innerHTML = `<h3 style="margin:0 40px 6px 0">Corrida #${c.id}: ${esc(nombre(c.agente))}</h3><p class="t2">${esc(c.tarea)}</p>${(c.inicio || "") < ((EST && EST.vigencia_costo_capital) || "2026-11-20") ? '<div class="aviso err">Corrida hecha con el WACC viejo de 17,15 %: los costos de capital y EVA de abajo están sobrestimados.</div>' : ""}${pasosHtml(c)}
          ${vivo ? '<div class="cargando">Trabajando… (se actualiza solo)</div>' : '<p class="t2">Terminó. Las propuestas quedaron en la bandeja.</p>'}`;
        if (vivo) setTimeout(pintar, 2500); else if (location.hash === "#/agentes") UI.rutear();
      } catch (e) { v.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
    };
    pintar();
  }

  // ---------------------------------------------------------------- bandeja
  function decidir(p) {
    const v = ventana();
    const dict = p.dictamenes.map(d => `<li><b>${esc(d.puesto)}</b>: ${esc(d.dictamen.replace("_", " "))} — ${esc(d.motivo)}</li>`).join("");
    v.innerHTML = `<h3 style="margin:0 40px 6px 0">Propuesta #${p.id}: ${esc(p.titulo)}</h3>
      <p>${chip(p.estado)} <span class="t2">${esc(p.concepto)} · ${f.N(p.monto, 0)} · ${p.cliente ? "cliente " + p.cliente + " · " : ""}propuso ${esc(nombre(p.agente))} · aprueba: ${esc(p.aprueba)}${p.nivel_req ? " (nivel " + p.nivel_req + ")" : ""}</span></p>
      <p><b>Acción:</b> ${esc(p.accion)}</p><p><b>Fundamento:</b> ${esc(p.fundamento)}</p>
      <p><b>Efecto estimado:</b> EVA ${usd(p.eva)} por año · caja ${usd(p.caja)}</p>
      ${(p.fecha || "") < ((EST && EST.vigencia_costo_capital) || "2026-11-20") ? `<div class="aviso err">Esta propuesta se calculó con el WACC viejo de 17,15 %: el EVA y el costo del capital que cita están sobrestimados. El vigente es ${EST && EST.costo_capital && EST.costo_capital.wacc != null ? (100 * EST.costo_capital.wacc).toFixed(2).replace(".", ",") + " %" : "el de Rentabilidad"}.</div>` : ""}
      ${dict ? `<div class="t2">Dictámenes</div><ul>${dict}</ul>` : ""}
      ${p.decision_usuario ? `<p class="t2">Decidió ${esc(p.decision_usuario)} el ${esc((p.decision_fecha || "").replace("T", " "))}: ${esc(p.decision_motivo || "")}</p>` : ""}
      ${p.estado === "para aprobar" ? `<textarea class="ag-tarea" rows="3" placeholder="Motivo (obligatorio para rechazar: el agente aprende de él)"></textarea>
        <div style="margin-top:8px"><button class="btn pri" data-d="aprobar">Aprobar</button> <button class="btn" data-d="rechazar">Rechazar</button> <span class="t2 ag-msg"></span></div>` : ""}`;
    v.querySelectorAll("[data-d]").forEach(b => b.onclick = async () => {
      try { await api("/api/agentes/decidir", { method: "POST", body: { propuesta: p.id, decision: b.dataset.d, motivo: v.querySelector("textarea").value } });
        v._velo.remove(); toast(b.dataset.d === "aprobar" ? "Aprobada" : "Rechazada"); UI.rutear(); }
      catch (e) { v.querySelector(".ag-msg").textContent = e.message; }
    });
  }

  UI.vista({ id: "agentes", grupo: "Dirección", modulo: "agentes", titulo: "Mellizo digital", sub: "Un agente por puesto, generado del manual de procedimientos: buscan datos, proponen y dictaminan según la escala de autorizaciones; decide la persona", icono: "gente", filtros: [],
    render: async root => {
      const [e, pl, co, pr, te] = await Promise.all([api("/api/agentes/estado"), api("/api/agentes/plantel"), api("/api/agentes/corridas"), api("/api/agentes/propuestas"),
        api("/api/agentes/temarios")]);
      EST = e; PL = Object.fromEntries(pl.agentes.map(a => [a.id, a]));
      const P = pr.propuestas, abiertas = P.filter(p => p.estado === "para aprobar");
      if (!e.credencial) root.append(el(`<div class="aviso">Falta la credencial de la API de Claude en el servidor: definí <code>ANTHROPIC_API_KEY</code> (o <code>ANTHROPIC_API_KEY_FILE</code> con la ruta a un archivo) y reiniciá la plataforma. Mientras tanto se puede ver el plantel y la instrucción de cada agente.</div>`));
      const K = e.costo_capital || {}, VIG = e.vigencia_costo_capital || "2026-11-20";
      const viejo = x => (x || "") < VIG;
      const pc = v => v == null ? "–" : (100 * v).toFixed(2).replace(".", ",") + " %";
      const nViejas = co.corridas.filter(c => viejo(c.inicio)).length;
      if (K.wacc != null) root.append(el(`<div class="aviso">Costo de capital vigente (EJ${String(K.ejercicio).slice(2)}, medido el ${esc(VIG.split("-").reverse().join("/"))} con el costo efectivo de cada fuente):
        <b>WACC ${pc(K.wacc)}</b> sobre todas las fuentes y <b>${pc(K.wacc_fuentes_con_costo)}</b> sobre las fuentes con costo · Ke ${pc(K.ke)} · bancos ${pc(K.kd_bancos)} (cartera real, con préstamos a tasa 0 de Corteva y otros proveedores) · proveedores con costo ${pc(K.costos && K.costos.proveedores_con_costo)}.
        ${nViejas ? `<br><b>Atención:</b> ${nViejas} corrida${nViejas > 1 ? "s" : ""}, sus propuestas y el temario anteriores a esa fecha se calcularon con el WACC viejo de 17,15 %: los EVA y costos de capital que muestran están sobrestimados. Para cifras vigentes, volvé a encargar la tarea.` : ""}</div>`));
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Agentes del piloto", v: f.N(pl.agentes.length, 0), s: `${pl.agentes.filter(a => a.tipo === "decisional").length} decisionales · ${pl.agentes.filter(a => a.tipo === "operativo").length} operativos` },
        { l: "Para aprobar", v: f.N(abiertas.length, 0), s: "propuestas esperando a la persona", tono: abiertas.length ? "neg" : "" },
        { l: "En dictamen", v: f.N(P.filter(p => p.estado === "en dictamen").length, 0), s: "entre agentes" },
        { l: "Corridas", v: f.N(co.corridas.length, 0), s: co.corridas[0] ? "última " + co.corridas[0].inicio.replace("T", " ") : "todavía ninguna" },
        { l: "Modelo", v: esc(e.modelo), s: `SDK ${esc(e.sdk || "no instalado")}` }]));
      const T = te.temarios;
      if (T.length) {
        const sel = el(`<div class="ca-metas">${T.length > 1 ? `<label>Temario <select class="ag-sel">${T.map((t, i) => `<option value="${i}">${esc(t.titulo)} · ${esc(t.fecha.replace("T", " "))}</option>`).join("")}</select></label>` : ""}</div>`);
        const cuerpo = el(`<div></div>`), txt = el(`<div></div>`);
        const ver = i => { txt.innerHTML = md(T[i].contenido) + `<p class="t2">Armado por el agente del Directorio (corrida #${T[i].corrida}) el ${esc(T[i].fecha.replace("T", " "))}. Decide el Directorio en su reunión.</p>` + (viejo(T[i].fecha) ? `<div class="aviso err">Temario armado con el WACC viejo (17,15 %): sus EVA están desactualizados.</div>` : ""); };
        cuerpo.append(sel, txt); ver(0);
        const s = sel.querySelector("select"); if (s) s.onchange = () => ver(+s.value);
        root.append(card(`Temario del Directorio: ${esc(T[0].titulo)}`, "Lo que excede a los directores, simulado y con recomendación. Las decisiones se registran en la bandeja.", cuerpo));
      }
      arbol(root);
      const tb = tabla([{ t: "#", k: "id" }, { t: "Propuesta", k: "titulo", x: 1 }, { t: "Concepto", k: "concepto" }, { t: "Monto", k: "monto", fmt: v => f.N(v, 0) },
        { t: "Propuso", k: "agente", fmt: nombre }, { t: "Aprueba / le toca", k: "aprueba", fmt: (v, r) => r.estado === "en dictamen" && r.pendiente_de ? "dictamina " + esc(nombre(r.pendiente_de)) : esc(v || "") }, { t: "EVA/año", k: "eva", fmt: (v, r) => usd(v) + (viejo(r.fecha) ? ' <span class="t2" title="Calculado con el WACC viejo de 17,15 %">(WACC viejo)</span>' : "") }, { t: "Estado", k: "estado", fmt: chip }], P, { clic: decidir, alto: 420 });
      const enDict = P.filter(p => p.estado === "en dictamen" && p.pendiente_de);
      const bandeja = card("Bandeja de decisiones", "Tocá una propuesta para ver el fundamento, los dictámenes y aprobarla o rechazarla. Quien encargó la tarea no aprueba lo que salió de ella.",
        P.length ? tb : '<div class="vacio">Todavía no hay propuestas.</div>',
        { acc: enDict.length && e.credencial ? `<button class="btn chico" id="agEscalar">Pasar ${enDict.length} elevada${enDict.length > 1 ? "s" : ""} a quien dictamina</button>` : "" });
      root.append(bandeja);
      const be = bandeja.querySelector("#agEscalar");
      if (be) be.onclick = async () => { be.disabled = true;
        try { await api("/api/agentes/escalar", { method: "POST", body: {} }); toast("Los jefes están dictaminando: se ve en Corridas"); setTimeout(() => UI.rutear(), 4000); }
        catch (er) { be.disabled = false; toast(er.message); } };
      const tc = tabla([{ t: "#", k: "id" }, { t: "Agente", k: "agente", fmt: nombre }, { t: "Tarea", k: "tarea", x: 1 }, { t: "Encargó", k: "usuario" }, { t: "Inicio", k: "inicio", fmt: v => (v || "").replace("T", " ") + (viejo(v) ? ' <span class="t2">(WACC viejo)</span>' : "") },
        { t: "Estado", k: "estado", fmt: chip }, { t: "Tokens", k: "tokens_in", fmt: (v, r) => `${f.N(v, 0)} / ${f.N(r.tokens_out, 0)}` }], co.corridas, { clic: r => seguir(r.id), alto: 360 });
      root.append(card("Corridas", "Cada tarea encargada, con lo que hizo cada agente: herramientas, delegaciones y propuestas.", co.corridas.length ? tc : '<div class="vacio">Todavía no se encargó ninguna tarea.</div>'));
    } });
})();
