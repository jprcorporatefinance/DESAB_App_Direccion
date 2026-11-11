/* Plan de trabajo dentro de la plataforma (módulo valor/, datos en valor/plan.json y datos/valor/valor.sqlite).
   Plan de la semana: agenda, tareas con estado, hitos, conexión con Clarion y lista priorizada de todo el plan.
   Manuales y Gantt: lo de cada persona (objetivo, reuniones, verificaciones y manuales) y el Gantt interactivo.
   Relevamiento de procesos: tareas T101 y T111, cada proceso del mapa con cómo se hace hoy y si el flujo coincide. */
"use strict";
(function () {
  const { api, el, card, kpis, tabla, esc, toast } = UI;
  const MOD = "valor", DIAS = ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"], INI = "2026-11-09";
  const dd = s => new Date(s + "T12:00:00"), add = (s, n) => { const d = dd(s); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };
  const fd = s => { const d = dd(s); return `${DIAS[d.getDay()]} ${d.getDate()}/${d.getMonth() + 1}`; };
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const CHIP = { "hecha": "ok", "en curso": "av", "pendiente": "", "trabada": "no" };
  const chip = (e, atr) => `<span class="chip ${CHIP[e] || ""}">${esc(e)}</span>${atr ? ' <span class="chip no">atrasada</span>' : ""}`;
  let P = null, VER = null;
  const cargar = async () => { P = await api("/api/valor/plan"); try { VER = (await api("/api/valor/verificaciones")).filas; } catch (e) { VER = []; } return P; };
  const edita = () => UI.puede(MOD, "C");
  const banner = () => el(`<div class="aviso info" style="margin-bottom:12px"><b>Objetivo general:</b> ${esc(P.general)}</div>`);

  function verManual(m) {
    const v = el(`<div class="dr-velo"><div class="dr-ventana" style="width:min(1200px,96vw);height:92vh;display:flex;flex-direction:column"><button class="dr-cerrar">✕</button>
      <div style="padding:8px 44px 8px 14px" class="t2"><b>${esc(m.cod)} · ${esc(m.titulo)}</b> · ${esc(m.persona)} · <a class="lnk" target="_blank" rel="noopener" href="/static/plan/${encodeURIComponent(m.archivo)}">abrir en otra pestaña</a></div>
      <iframe src="/static/plan/${encodeURIComponent(m.archivo)}" style="flex:1;border:0;width:100%;border-radius:0 0 10px 10px;background:#fff"></iframe></div></div>`);
    document.body.append(v); v.querySelector(".dr-cerrar").onclick = () => v.remove();
  }
  const manualDe = cod => (P.manuales || []).find(m => m.cod === cod);

  function editarTarea(t, despues) {
    const v = el(`<div class="dr-velo"><div class="dr-ventana"><button class="dr-cerrar">✕</button><div class="dr-cuerpo">
      <h3 style="margin:0 40px 4px 0">${esc(t.id)} · ${esc(t.n)}</h3><p class="t2">${esc(P.frentes[t.f] || t.f)} · ${esc(t.r)} · ${fd(t.i)} a ${fd(t.fin)}${t.dep && t.dep.length ? " · depende de " + t.dep.join(", ") : ""}</p>
      ${t.app ? `<p><a class="lnk" href="#/${t.app}">Ir a la pantalla donde se hace: ${esc(t.app_que || t.app)} →</a></p>` : ""}
      ${edita() ? `<label>Estado <select id="te">${["pendiente", "en curso", "hecha", "trabada"].map(x => `<option ${x === t.estado ? "selected" : ""}>${x}</option>`).join("")}</select></label>
      <label style="margin-left:12px">Avance <input id="ta" type="number" min="0" max="100" step="10" value="${t.avance || 0}" style="width:70px"> %</label>
      <label style="margin-left:12px">Prioridad <select id="tp">${["alta", "media", "baja"].map(x => `<option ${x === t.prioridad ? "selected" : ""}>${x}</option>`).join("")}</select></label><br><br>
      <label>Nota (qué se hizo, qué falta, qué traba)<br><textarea id="tn" rows="4" style="width:100%">${esc(t.nota || "")}</textarea></label><br><br>
      <button class="btn" id="tg">Guardar</button>` : `<p>Estado: ${chip(t.estado, t.atrasada)} · ${t.avance || 0} %</p><p>${esc(t.nota || "")}</p>`}
      <h4>Historial</h4><div id="th" class="t2">Cargando…</div></div></div></div>`);
    document.body.append(v); const cerrar = () => v.remove(); v.querySelector(".dr-cerrar").onclick = cerrar;
    api(`/api/valor/plan/historial/${t.id}`).then(r => { v.querySelector("#th").innerHTML = r.filas.length ? r.filas.map(h => `${esc((h.momento || "").replace("T", " ").slice(0, 16))} · ${esc(h.usuario || "")} · ${esc(h.estado)} ${h.avance ?? ""} % ${h.nota ? "· " + esc(h.nota) : ""}`).join("<br>") : "Sin cambios todavía."; }).catch(() => {});
    const g = v.querySelector("#tg");
    if (g) g.onclick = async () => {
      try { P = await api("/api/valor/plan", { method: "POST", body: JSON.stringify({ tarea: t.id, estado: v.querySelector("#te").value, avance: +v.querySelector("#ta").value, prioridad: v.querySelector("#tp").value, nota: v.querySelector("#tn").value }) });
        toast("Tarea guardada"); cerrar(); despues && despues(); } catch (e) { toast(e.message); } };
  }
  const colsTareas = [{ t: "Tarea", k: "id" }, { t: "Qué", k: "n", x: 1 }, { t: "Responsable", k: "r" }, { t: "Desde", k: "i", fmt: fd }, { t: "Hasta", k: "fin", fmt: fd },
    { t: "Estado", k: "estado", fmt: (v, x) => chip(v, x.atrasada) }, { t: "Avance", k: "avance", fmt: v => (v || 0) + " %" }, { t: "Prioridad", k: "prioridad" },
    { t: "Dónde en la app", k: "app", fmt: (v, x) => v ? `<a class="lnk" href="#/${v}" onclick="event.stopPropagation()">${esc(x.app_que || v)}</a>` : '<span class="t2">fuera de la plataforma</span>' }];

  // ================================================================ PLAN DE LA SEMANA
  UI.vista({ id: "plan-semana", grupo: "Dirección y gobierno", modulo: MOD, titulo: "Plan de la semana", sub: "Agenda, tareas con su estado, hitos y lista priorizada del plan del 9/11 al 8/1", icono: "calendario", filtros: [],
    render: async root => {
      await cargar(); let sem = P.semana_actual;
      const pintar = () => {
        root.innerHTML = ""; root.append(banner());
        const ini = add(INI, 7 * (sem - 1)), fin = add(ini, 6);
        const sel = el(`<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-bottom:10px">${Array.from({ length: 9 }, (_, i) => `<button class="btn chico ${i + 1 === sem ? "" : "sec"}" data-s="${i + 1}" ${i + 1 === sem ? 'style="font-weight:700"' : ""}>Semana ${i + 1}${i + 1 === P.semana_actual ? " (esta)" : ""}</button>`).join("")}</div>`);
        sel.querySelectorAll("[data-s]").forEach(b => b.onclick = () => { sem = +b.dataset.s; pintar(); }); root.append(sel);
        const ts = P.tareas.filter(t => t.i <= fin && t.fin >= ini), ag = P.agenda.filter(a => a.sem === sem), hs = P.hitos.filter(h => h.d >= ini && h.d <= fin);
        const n = e => ts.filter(t => t.estado === e).length, atr = ts.filter(t => t.atrasada).length, rr = P.relevamiento_resumen || {};
        const vc = (VER || []).filter(x => x.corrobora === "si").length;
        root.insertAdjacentHTML("beforeend", kpis([{ l: `Tareas de la semana ${sem}`, v: String(ts.length), s: `${n("hecha")} hechas · ${n("en curso")} en curso · ${n("pendiente")} pendientes` },
          { l: "Atrasadas", v: String(atr), tono: atr ? "neg" : "pos", s: "pasó la fecha de fin y no está hecha" }, { l: "Reuniones", v: String(ag.length), s: `${fd(ini)} a ${fd(fin)}` },
          { l: "Relevamiento de procesos", v: `${rr.relevados || 0} / ${rr.procesos || 0}`, s: `${rr.validados || 0} con el flujo validado (T101 y T111)` },
          { l: "Verificaciones corroboradas", v: `${vc} / ${(VER || []).length}`, s: "Plan y verificaciones" },
          { l: "Conexión con Clarion", v: P.clarion.ok ? "Responde" : "No responde", tono: P.clarion.ok ? "pos" : "neg", s: `usuario ${esc(P.clarion.usuario || "")} · T131` }]));
        // agenda
        const dias = Array.from({ length: 6 }, (_, i) => add(ini, i));
        const agd = el(`<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px"></div>`);
        dias.forEach(d => {
          const fer = (P.feriados || {})[d], c = el(`<div class="card" style="padding:8px 10px;margin:0;${d === P.hoy ? "outline:2px solid var(--s1)" : ""}"><div class="t2"><b>${fd(d)}</b>${d === P.hoy ? " · hoy" : ""}</div></div>`);
          if (fer) c.append(el(`<div class="t2">${esc(fer)}</div>`));
          ag.filter(a => a.fecha === d).forEach(a => { const m = manualDe(a.mat);
            const r = el(`<div style="border-left:3px solid var(--s1);padding:4px 6px;margin-top:6px"><div class="t2">${a.ini}–${a.fin}${a.mov ? " · reubicada" : ""}</div><b>${esc(a.persona)}</b> · ${esc(a.tema)}<div class="t2">${esc(a.mat)} se envía ${fd(a.envio)}</div></div>`);
            if (m) { const b = el(`<button class="btn chico" style="margin-top:4px">Leer ${esc(a.mat)}</button>`); b.onclick = () => verManual(m); r.append(b); }
            c.append(r); });
          if (!fer && !ag.some(a => a.fecha === d)) c.append(el(`<div class="t2" style="margin-top:6px">Sin reuniones</div>`));
          agd.append(c);
        });
        root.append(card(`Agenda de la semana ${sem}`, "Reuniones desde las 15:00. Cada una con el manual de lectura previa (los de las semanas siguientes se suman cuando se escriben).", agd));
        root.append(card(`Tareas de la semana ${sem}`, edita() ? "Tocá una tarea para cambiar su estado, avance, prioridad o nota. Queda guardado con tu usuario y la hora." : "Sólo lectura.",
          tabla(colsTareas, ts.sort((a, b) => a.i.localeCompare(b.i)), { clic: x => editarTarea(x, pintar) })));
        const extra = [];
        if (hs.length) extra.push(card("Hitos de la semana", "", tabla([{ t: "Hito", k: "n", x: 1 }, { t: "Fecha", k: "d", fmt: fd }, { t: "Frente", k: "f", fmt: v => esc(P.frentes[v] || v) }], hs)));
        extra.push(card("Conexión de la plataforma con Clarion (T131)", "La plataforma lee el ERP con su propio usuario de sólo lectura. Si no responde, avisar a Patricio.",
          el(`<p>${P.clarion.ok ? "✔" : "✖"} Usuario <b>${esc(P.clarion.usuario || "")}</b> · ${esc(P.clarion.detalle || "")}</p>`)));
        root.append(fila(...extra));
        // lista priorizada
        const filt = { p: "", f: "", e: "" };
        const box = el("<div></div>"), ctl = el(`<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">
          <select data-k="p"><option value="">Todas las personas</option>${["Antonella", "Ramiro", "Patricio", "Leandro", "Joaquín", "Marcos", "Andrés", "JPR"].map(x => `<option>${x}</option>`).join("")}</select>
          <select data-k="f"><option value="">Todos los frentes</option>${Object.entries(P.frentes).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("")}</select>
          <select data-k="e"><option value="">Todos los estados</option>${["pendiente", "en curso", "hecha", "trabada"].map(x => `<option>${x}</option>`).join("")}</select></div>`);
        const rp = () => { const O = { alta: 0, media: 1, baja: 2 };
          const xs = P.tareas.filter(t => (!filt.p || t.r.split(",").map(s => s.trim()).includes(filt.p)) && (!filt.f || t.f === filt.f) && (!filt.e || t.estado === filt.e))
            .sort((a, b) => (O[a.prioridad] - O[b.prioridad]) || a.i.localeCompare(b.i));
          box.innerHTML = ""; box.append(tabla([{ t: "Frente", k: "f", fmt: v => esc(P.frentes[v] || v) }, ...colsTareas], xs, { alto: 560, clic: x => editarTarea(x, pintar) })); };
        ctl.querySelectorAll("select").forEach(s => s.onchange = () => { filt[s.dataset.k] = s.value; rp(); });
        const w = el("<div></div>"); w.append(ctl, box); rp();
        const hechas = P.tareas.filter(t => t.estado === "hecha").length;
        root.append(card("Lista priorizada: todas las tareas del plan (T151)", `${P.tareas.length} tareas, ${hechas} hechas. Orden: prioridad y fecha de inicio. La prioridad la fija el responsable con la Dirección.`, w));
        root.append(card("Gantt", '<a class="lnk" href="#/plan-manuales">Ver el Gantt interactivo y los manuales →</a>', el("<div></div>")));
      };
      pintar();
    } });

  // ================================================================ MANUALES Y GANTT
  UI.vista({ id: "plan-manuales", grupo: "Dirección y gobierno", modulo: MOD, titulo: "Manuales y Gantt", sub: "Lo que le toca a cada persona: objetivo, reuniones, verificaciones y manuales; y el Gantt interactivo", icono: "libro", filtros: [],
    render: async root => {
      await cargar();
      const personas = ["Andrés", "Antonella", "Leandro", "Marcos", "Ramiro", "Patricio", "Joaquín"];
      let sel = "Gantt";
      const pintar = () => {
        root.innerHTML = ""; root.append(banner());
        const tabs = el(`<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">${["Gantt", ...personas].map(p => `<button class="btn chico ${p === sel ? "" : "sec"}" data-p="${p}" ${p === sel ? 'style="font-weight:700"' : ""}>${p}</button>`).join("")}</div>`);
        tabs.querySelectorAll("[data-p]").forEach(b => b.onclick = () => { sel = b.dataset.p; pintar(); }); root.append(tabs);
        if (sel === "Gantt") {
          root.append(card("Gantt del plan · 9/11/2026 al 8/1/2027", 'Gantt, agenda semanal y día por día; filtrá por persona o por frente. <a class="lnk" target="_blank" rel="noopener" href="/static/plan/Gantt_plan_DESAB.html">Abrir en otra pestaña</a>',
            el(`<iframe src="/static/plan/Gantt_plan_DESAB.html" style="width:100%;height:82vh;border:0;border-radius:8px;background:#fff"></iframe>`)));
          return;
        }
        const ms = (P.manuales || []).filter(m => m.persona === sel), ag = P.agenda.filter(a => a.persona === sel && a.sem === P.semana_actual);
        const ver = (VER || []).filter(v => (v.responsable || "").includes(sel));
        const ts = P.tareas.filter(t => t.r.split(",").map(s => s.trim()).includes(sel) && t.i <= add(INI, 7 * P.semana_actual - 1) && t.fin >= add(INI, 7 * (P.semana_actual - 1)));
        root.append(card(`Objetivo de ${sel}`, "", el(`<p style="font-size:1.05em;line-height:1.5;margin:0">${esc((P.objetivos || {})[sel] || "")}</p>`)));
        const bm = el(`<div style="display:flex;gap:8px;flex-wrap:wrap"></div>`);
        ms.forEach(m => { const b = el(`<button class="btn">${esc(m.cod)} · ${esc(m.titulo)}</button>`); b.onclick = () => verManual(m); bm.append(b); });
        root.append(fila(card("Manuales", ms.length ? "Se abren dentro de la plataforma." : "Todavía no hay manuales para esta persona.", bm),
          card(`Reuniones de esta semana`, "", tabla([{ t: "Día", k: "fecha", fmt: fd }, { t: "Hora", k: "ini", fmt: (v, x) => `${v}–${x.fin}` }, { t: "Tema", k: "tema" }, { t: "Material", k: "mat" }], ag))));
        root.append(card(`Tareas de ${sel} esta semana`, "Tocá una para actualizarla.", tabla(colsTareas, ts, { clic: x => editarTarea(x, pintar) })));
        root.append(card(`Verificaciones de ${sel}`, '<a class="lnk" href="#/valor-plan">Registrar resultados en Plan y verificaciones →</a>',
          tabla([{ t: "Código", k: "codigo" }, { t: "Cifra", k: "cifra", x: 1 }, { t: "Método independiente", k: "metodo", x: 1 }, { t: "Tolerancia", k: "tolerancia" },
            { t: "¿Corrobora?", k: "corrobora", fmt: v => v === "si" ? "✔ sí" : v === "no" ? "✖ no" : "pendiente" }], ver)));
      };
      pintar();
    } });

  // ================================================================ RELEVAMIENTO DE PROCESOS
  UI.vista({ id: "plan-relevamiento", grupo: "Cierre contable y reporting", modulo: MOD, titulo: "Relevamiento de procesos", sub: "T101 y T111: cada proceso impositivo, de cierre y de control, con cómo se hace hoy y si el flujo de la plataforma coincide", icono: "check", filtros: [],
    render: async root => {
      let R = await api("/api/valor/relevamiento"), g = "";
      const pintar = () => {
        root.innerHTML = "";
        const ps = R.procesos, rel = ps.filter(x => x.datos.quien).length, val = ps.filter(x => ["sí", "parcial", "no"].includes(x.datos.coincide)).length;
        const hs = ps.reduce((a, x) => a + (+String(x.datos.horas_mes || "").replace(",", ".") || 0), 0);
        root.insertAdjacentHTML("beforeend", kpis([{ l: "Procesos del mapa", v: String(ps.length), s: "cierre contable, impuestos y controles" }, { l: "Relevados", v: `${rel} / ${ps.length}`, tono: rel === ps.length ? "pos" : "" },
          { l: "Flujo validado", v: `${val} / ${ps.length}`, s: `${ps.filter(x => x.datos.coincide === "no").length} no coinciden` }, { l: "Horas por mes hoy", v: String(Math.round(hs)), s: "lo que se puede automatizar" }]));
        root.append(el(`<p class="t2" style="max-width:1000px">Para cada proceso: quién lo hace hoy, cuándo, cuántas horas por mes, con qué herramienta o planilla, de dónde saca los datos, qué problemas tiene y si el flujo que dibuja la plataforma (<a class="lnk" href="#/imp-cierres">cierres contables</a>, <a class="lnk" href="#/imp-impuestos">cierres impositivos</a>, <a class="lnk" href="#/imp-matriz">matriz de controles</a>) coincide con lo que se hace. Lo carga Antonella con JPR; lo que no coincide se corrige en el mapa antes de automatizar.</p>`));
        const ctl = el(`<div style="margin-bottom:8px"><select><option value="">Todos los grupos</option><option>Cierre contable</option><option>Impuestos</option><option>Controles</option></select></div>`);
        ctl.querySelector("select").value = g; ctl.querySelector("select").onchange = e => { g = e.target.value; pintar(); };
        const CO = { "sí": "ok", "parcial": "av", "no": "no" };
        root.append(card("Procesos", edita() ? "Tocá un proceso para relevarlo." : "Sólo lectura.", (() => { const w = el("<div></div>"); w.append(ctl, tabla([{ t: "Grupo", k: "grupo" }, { t: "Proceso", k: "nombre", x: 1 }, { t: "Según el mapa", k: "responsable_mapa", fmt: (v, x) => esc([v, x.momento_mapa].filter(Boolean).join(" · ")) },
          { t: "Quién lo hace hoy", k: "datos", fmt: d => esc(d.quien || "–") }, { t: "Horas/mes", k: "datos", fmt: d => esc(d.horas_mes || "–") }, { t: "Herramienta hoy", k: "datos", fmt: d => esc(d.herramienta || "–") },
          { t: "¿El flujo coincide?", k: "datos", fmt: d => d.coincide ? `<span class="chip ${CO[d.coincide] || ""}">${esc(d.coincide)}</span>` : "–" }, { t: "Relevó", k: "usuario", fmt: (v, x) => v ? `${esc(v)} · ${esc((x.momento || "").slice(0, 10))}` : "" }],
          ps.filter(x => !g || x.grupo === g), { alto: 640, clic: x => editar(x) })); return w; })()));
      };
      const editar = x => {
        const d = x.datos || {}, inp = (k, l, w = "100%") => `<label>${l}<br><input id="r_${k}" value="${esc(d[k] || "")}" style="width:${w}"></label>`;
        const v = el(`<div class="dr-velo"><div class="dr-ventana"><button class="dr-cerrar">✕</button><div class="dr-cuerpo">
          <h3 style="margin:0 40px 4px 0">${esc(x.nombre)}</h3><p class="t2">${esc(x.grupo)} · ${esc(x.tarea)} · ${esc(x.que || "")}</p>
          <p class="t2"><b>Flujo de la plataforma:</b> ${x.pasos.map(esc).join(" → ")}${x.reemplaza ? `<br><b>Reemplaza:</b> ${esc(x.reemplaza)}` : ""}</p>
          ${edita() ? `${inp("quien", "Quién lo hace hoy")}<br>${inp("cuando", "Cuándo (día del mes o frecuencia)")}<br>${inp("horas_mes", "Horas por mes", "100px")}<br>
          ${inp("herramienta", "Herramienta o planilla que usa hoy")}<br>${inp("fuente", "De dónde saca los datos")}<br>
          <label>Problemas, errores frecuentes o dependencias<br><textarea id="r_problemas" rows="3" style="width:100%">${esc(d.problemas || "")}</textarea></label><br>
          <label>¿El flujo de la plataforma coincide con lo que se hace? <select id="r_coincide"><option value=""></option>${["sí", "parcial", "no"].map(o => `<option ${o === d.coincide ? "selected" : ""}>${o}</option>`).join("")}</select></label>
          <label style="margin-left:10px">Prioridad para automatizar <select id="r_automatizable"><option value=""></option>${["alta", "media", "baja", "no conviene"].map(o => `<option ${o === d.automatizable ? "selected" : ""}>${o}</option>`).join("")}</select></label><br><br>
          <label>Qué cambiar en el mapa o nota<br><textarea id="r_nota" rows="3" style="width:100%">${esc(d.nota || "")}</textarea></label><br><br>
          <button class="btn" id="rg">Guardar</button>` : `<pre style="white-space:pre-wrap">${esc(JSON.stringify(d, null, 1))}</pre>`}</div></div></div>`);
        document.body.append(v); const cerrar = () => v.remove(); v.querySelector(".dr-cerrar").onclick = cerrar;
        const b = v.querySelector("#rg");
        if (b) b.onclick = async () => { const body = { proceso: x.proceso }; R.campos.forEach(k => { const i = v.querySelector("#r_" + k); if (i) body[k] = i.value; });
          try { R = await api("/api/valor/relevamiento", { method: "POST", body: JSON.stringify(body) }); toast("Relevamiento guardado"); cerrar(); pintar(); } catch (e) { toast(e.message); } };
      };
      pintar();
    } });
})();
