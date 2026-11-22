/* Consejo CFO: la Dirección pregunta, compara costo y tiempo de Sonnet, Opus y Fable, decide si ejecutar, sigue el
   avance en vivo y lee el informe con los cursos de acción, los votos y el acta. */
"use strict";
(function () {
  const { api, el, card, kpis, tabla, f, esc, toast } = UI;
  const usd = x => x == null ? "–" : "USD " + f.N(x, 2);
  const min = x => x == null ? "–" : f.N(x, 0) + " min";
  const ESTADO = { corriendo: "av", terminada: "ok", detenida: "neu", "sin decisión": "no", "sin crédito": "no", error: "no", interrumpida: "no" };
  const chip = s => `<span class="chip ${ESTADO[s] || "neu"}">${esc(s || "")}</span>`;
  let OP = null, sondeo = null;
  const form = { pregunta: "", indicaciones: "", alcance: "enfocado", agentes: null, modelo: "opus", est: null };

  const css = `<style>
    .cs-modelos{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-top:10px}
    .cs-modelo{border:1px solid var(--line);border-radius:12px;padding:14px;cursor:pointer;background:var(--surface,transparent)}
    .cs-modelo.on{border-color:var(--s1);box-shadow:0 0 0 2px color-mix(in srgb,var(--s1) 35%,transparent)}
    .cs-modelo h3{margin:0 0 4px;font-size:15px}.cs-modelo .p{font-size:26px;font-weight:700;margin:8px 0 2px}
    .cs-modelo .t2{font-size:12px}.cs-esp{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
    .cs-esp label{border:1px solid var(--line);border-radius:999px;padding:3px 10px;font-size:12px;cursor:pointer;display:flex;gap:5px;align-items:center}
    .cs-esp label.sug{border-color:var(--s1)}
    .cs-ta{width:100%;min-height:80px;padding:10px;border-radius:10px;border:1px solid var(--line);font:inherit;background:transparent;color:inherit}
    .cs-pasos{font-family:ui-monospace,monospace;font-size:12px;max-height:340px;overflow:auto;white-space:pre-wrap;background:color-mix(in srgb,var(--line) 25%,transparent);padding:10px;border-radius:8px}
    .cs-barra{height:8px;border-radius:99px;background:var(--line);overflow:hidden;margin:8px 0}.cs-barra>div{height:100%;background:var(--s1)}
    .cs-acc{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;align-items:center}
  </style>`;

  // ---------------------------------------------------------------- 1 · pregunta y estimación
  function tarjetaPregunta(root) {
    const c = el(`<div>
      <label class="t2">Pregunta para el Consejo</label>
      <textarea class="cs-ta" id="csPreg" placeholder="Ej.: ¿Cómo financiamos el pico de capital de trabajo de la cosecha gruesa sin deteriorar la solvencia?">${esc(form.pregunta)}</textarea>
      <label class="t2" style="margin-top:8px;display:block">Indicaciones o restricciones (opcional)</label>
      <textarea class="cs-ta" id="csInd" style="min-height:44px" placeholder="Ej.: mantener patrimonio sobre activo por encima de 28 %">${esc(form.indicaciones)}</textarea>
      <div class="cs-acc"><span class="t2">Alcance:</span><span id="csAlc"></span>
        <button class="btn" id="csEst">Estimar costo y tiempo</button></div>
      <div id="csRes"></div></div>`);
    c.querySelector("#csAlc").append(UI.seg([["enfocado", "Enfocado (especialistas sugeridos)"], ["completo", "Completo (18 especialistas)"]], form.alcance,
      v => { form.alcance = v; form.agentes = null; }));
    c.querySelector("#csEst").onclick = () => { form.agentes = null; estimar(c); };
    root.append(card("Nueva pregunta al Consejo", "Primero se estima con los tres modelos; la pregunta se ejecuta sólo cuando la Dirección lo confirma.", c));
    if (form.est) mostrar(c);
  }

  async function estimar(c) {
    form.pregunta = c.querySelector("#csPreg").value.trim();
    form.indicaciones = c.querySelector("#csInd").value.trim();
    if (form.pregunta.length < 10) return toast("Escribí la pregunta completa.");
    const res = c.querySelector("#csRes"); res.innerHTML = '<div class="cargando">Estimando…</div>';
    try {
      form.est = await api("/api/consejo/estimar", { method: "POST", body: { pregunta: form.pregunta, alcance: form.alcance, agentes: form.agentes } });
      form.agentes = form.est.especialistas;
      mostrar(c);
    } catch (e) { res.innerHTML = `<div class="vacio">${esc(e.message)}</div>`; }
  }

  function mostrar(c) {
    const E = form.est, res = c.querySelector("#csRes");
    const esp = OP.especialistas.map(a => `<label class="${E.sugeridos.includes(a.id) ? "sug" : ""}" title="${esc(a.mandato)}">
      <input type="checkbox" value="${a.id}" ${form.agentes.includes(a.id) ? "checked" : ""}>${esc(a.nombre.replace("Agente de ", ""))}</label>`).join("");
    const tarjetas = Object.entries(E.modelos).map(([k, m]) => `<div class="cs-modelo ${k === form.modelo ? "on" : ""}" data-m="${k}">
      <h3>${esc(m.modelo_nombre)}</h3><div class="t2">${esc(m.lectura)}</div>
      <div class="p">${usd(m.costo_usd)}</div><div class="t2">entre ${usd(m.costo_min)} y ${usd(m.costo_max)}</div>
      <div style="margin-top:8px"><b>${min(m.minutos)}</b> <span class="t2">(${f.N(m.minutos_min, 0)}–${f.N(m.minutos_max, 0)} min)</span></div>
      <div class="t2" style="margin-top:6px">${m.agentes_total} agentes · USD ${m.precios.entrada}/${m.precios.salida} por millón (entrada/salida)</div>
      ${m.avisos.length ? `<div class="t2" style="margin-top:6px">⚠ ${esc(m.avisos.join("; "))}</div>` : ""}</div>`).join("");
    res.innerHTML = `<h3 style="margin:16px 0 4px">Especialistas que van a trabajar</h3>
      <div class="t2">Marcados en color: los sugeridos para esta pregunta. Agregá o sacá y volvé a estimar.</div>
      <div class="cs-esp">${esp}</div><button class="btn chico" id="csRe">Volver a estimar con esta selección</button>
      <h3 style="margin:18px 0 4px">Elegí el modelo</h3><div class="cs-modelos">${tarjetas}</div>
      <p class="t2" style="margin-top:8px">${esc(E.nota)} Precios: ${esc(E.fuente_precios)}.</p>
      <div class="cs-acc"><button class="btn primario" id="csEje"></button><button class="btn" id="csNo">No ejecutar</button></div>`;
    const btn = res.querySelector("#csEje");
    const rotular = () => { const m = E.modelos[form.modelo]; btn.textContent = `Ejecutar con ${m.modelo_nombre} · ≈ ${usd(m.costo_usd)} · ≈ ${min(m.minutos)}`; };
    rotular();
    res.querySelectorAll(".cs-modelo").forEach(t => t.onclick = () => { form.modelo = t.dataset.m; res.querySelectorAll(".cs-modelo").forEach(x => x.classList.toggle("on", x === t)); rotular(); });
    res.querySelector("#csRe").onclick = () => { form.agentes = [...res.querySelectorAll(".cs-esp input:checked")].map(i => i.value); estimar(c); };
    res.querySelector("#csNo").onclick = () => { form.est = null; res.innerHTML = ""; toast("No se ejecutó nada."); };
    btn.onclick = async () => {
      const sel = [...res.querySelectorAll(".cs-esp input:checked")].map(i => i.value);
      if (sel.join() !== form.agentes.join()) return toast("Cambiaste los especialistas: volvé a estimar antes de ejecutar.");
      const m = E.modelos[form.modelo];
      if (!confirm(`¿Ejecutar la pregunta con ${m.modelo_nombre}?\n\nCosto estimado: ${usd(m.costo_usd)} (entre ${usd(m.costo_min)} y ${usd(m.costo_max)})\nTiempo estimado: ${min(m.minutos)}`)) return;
      btn.disabled = true;
      try {
        await api("/api/consejo/ejecutar", { method: "POST", body: { pregunta: form.pregunta, indicaciones: form.indicaciones, modelo: form.modelo, agentes: form.agentes } });
        form.est = null; toast("El Consejo empezó a trabajar."); UI.rutear();
      } catch (e) { btn.disabled = false; toast(e.message); }
    };
  }

  // ---------------------------------------------------------------- 2 · corrida en curso
  function tarjetaCurso(root, C) {
    const c = el(`<div></div>`);
    const pintar = C => {
      const pct = Math.min(100, Math.round(100 * (C.agentes_terminados || 0) / Math.max(C.estimado?.agentes_total || 1, 1)));
      c.innerHTML = kpis([
        { l: "Fase", v: esc(C.fase || "") }, { l: "Modelo", v: esc(C.modelo_nombre) },
        { l: "Tiempo", v: min(C.minutos_transcurridos), s: `estimado ${min(C.estimado?.minutos)}` },
        { l: "Costo hasta ahora", v: usd(C.costo_acumulado), s: `estimado ${usd(C.estimado?.costo_usd)}` },
        { l: "Agentes terminados", v: `${C.agentes_terminados} de ${C.estimado?.agentes_total ?? "?"}` }]) +
        `<div class="cs-barra"><div style="width:${pct}%"></div></div>
         <div class="t2" style="margin-bottom:6px"><b>Pregunta:</b> ${esc(C.pregunta)} · lanzada por ${esc(C.usuario)}</div>
         <div class="cs-pasos">${esc((C.pasos || []).slice(-60).join("\n"))}</div>
         <div class="cs-acc">${UI.yo.edita ? `<button class="btn" id="csDet">Detener (arma un informe parcial)</button>` : ""}</div>`;
      const d = c.querySelector("#csDet");
      if (d) d.onclick = async () => { if (!confirm("¿Detener? Cada agente entrega lo que tiene y se arma un informe parcial.")) return;
        d.disabled = true; try { await api("/api/consejo/detener", { method: "POST", body: { id: C.id } }); toast("Deteniendo…"); } catch (e) { toast(e.message); } };
      const p = c.querySelector(".cs-pasos"); p.scrollTop = p.scrollHeight;
    };
    pintar(C);
    root.append(card("El Consejo está trabajando", "Se actualiza solo cada 4 segundos. Podés cerrar esta pantalla: la corrida sigue en el servidor.", c));
    clearInterval(sondeo);
    sondeo = setInterval(async () => {
      if (!document.body.contains(c)) return clearInterval(sondeo);
      try { const r = await api("/api/consejo/estado"); if (!r.corrida || r.corrida.estado !== "corriendo") { clearInterval(sondeo); toast("El Consejo terminó."); UI.rutear(); return; } pintar(r.corrida); }
      catch (e) { }
    }, 4000);
  }

  // ---------------------------------------------------------------- 3 · historial
  function tarjetaHistorial(root, L) {
    const t = tabla([
      { t: "Fecha", k: "inicio", fmt: v => esc((v || "").replace("T", " ").slice(0, 16)) },
      { t: "Pregunta", k: "pregunta", x: 1, fmt: v => esc(v) },
      { t: "Modelo", k: "modelo_nombre", fmt: v => esc((v || "").replace("Claude ", "")) },
      { t: "Quién", k: "usuario", fmt: v => esc(v) },
      { t: "Costo est.", k: "estimado", fmt: v => v ? usd(v.costo_usd) : "–" },
      { t: "Costo real", k: "costo_real", fmt: usd },
      { t: "Tiempo", k: "minutos_reales", fmt: min },
      { t: "Estado", k: "estado", fmt: chip },
      { t: "Decisión", k: "decision", x: 1, fmt: v => esc((v || "").slice(0, 160)) }],
      L, { clic: r => r.informe ? window.open(`/api/consejo/informe/${r.id}`, "_blank") : toast("Esa corrida no tiene informe."), alto: 460 });
    const tot = L.reduce((s, r) => s + (r.costo_real || 0), 0);
    root.append(card("Preguntas anteriores", `Tocá una fila para abrir su informe (cursos de acción, votos de la Dirección y acta). Gasto acumulado: ${usd(tot)}.`,
      L.length ? t : '<div class="vacio">Todavía no se hizo ninguna pregunta.</div>'));
  }

  UI.vista({ id: "consejo", grupo: "Dirección y gobierno", modulo: "consejo", titulo: "Consejo CFO", icono: "gente", filtros: [],
    sub: "Preguntas de la Dirección al consejo de agentes: contexto, 18 especialistas, CFO y cuatro directores; con costo y tiempo estimados antes de ejecutar",
    render: async root => {
      root.append(el(css));
      OP = OP || await api("/api/consejo/opciones");
      if (!OP.credencial) root.append(card("Falta la credencial de Claude", "", '<div class="vacio">El servidor no tiene acceso a la API de Claude (clave en el .env del Consejo o «ant auth login» en la PC del servidor).</div>'));
      const [e, h] = await Promise.all([api("/api/consejo/estado"), api("/api/consejo/corridas")]);
      if (e.corrida && e.corrida.estado === "corriendo") tarjetaCurso(root, e.corrida);
      else if (UI.yo.edita) tarjetaPregunta(root);
      else root.append(card("Nueva pregunta al Consejo", "", '<div class="vacio">Tu acceso es de consulta: podés ver las preguntas anteriores y sus informes.</div>'));
      tarjetaHistorial(root, h.corridas || []);
    } });
})();
