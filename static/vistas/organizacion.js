/* Organización: organigrama vivo, mi puesto, escala de autorizaciones y accesos, manual de puestos y procedimientos,
   remuneraciones y costo laboral (confidencial) y presupuesto integral construido por cada responsable.
   Todo se navega en el lugar: división → departamento → sector → persona → ficha del puesto. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, toast, seg, pestanas } = UI;
  const n0 = x => x == null || x !== x ? "–" : f.N(x, 0), n1 = x => x == null || x !== x ? "–" : f.N(x, 1), pct = x => x == null || x !== x ? "–" : f.P(x, 1);
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const cache = {};
  const dato = async (u, nuevo) => (!nuevo && cache[u]) || (cache[u] = await api(u));
  const limpiar = () => Object.keys(cache).forEach(k => delete cache[k]);
  const NIVC = { 1: "--s7", 2: "--s1", 3: "--s5", 4: "--s3", 5: "--s4", 6: "--muted" };
  const st = document.createElement("style");
  st.textContent = `
  .og-div{border:1px solid var(--line);border-radius:14px;background:var(--surface);box-shadow:var(--shadow);margin-bottom:14px;overflow:hidden}
  .og-div>.cab{display:flex;gap:12px;align-items:center;padding:12px 16px;cursor:pointer;background:var(--surface-2);border-bottom:1px solid var(--line)}
  .og-div>.cab .av{flex:none;width:34px;height:34px;border-radius:50%;display:grid;place-items:center;color:#fff;font-size:12px;font-weight:700}
  .og-div>.cab .t{font-weight:650}.og-div>.cab .s{color:var(--text-2);font-size:12.5px}
  .og-div>.cab .num{margin-left:auto;display:flex;gap:14px;font-size:12px;color:var(--text-2)}
  .og-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px;padding:12px 14px}
  .og-ger{border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--surface)}
  .og-ger .h{display:flex;gap:8px;align-items:center;cursor:pointer}
  .og-p{display:flex;gap:8px;align-items:center;padding:5px 6px;border-radius:8px;cursor:pointer;font-size:12.5px}
  .og-p:hover{background:var(--accent-bg)}
  .og-p .av{flex:none;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;color:#fff;font-size:11px;font-weight:700}
  .og-p .nm{font-weight:600;line-height:1.2}.og-p .pu{color:var(--text-2);font-size:11.5px;line-height:1.2}
  .og-p.vac .nm{color:var(--muted);font-style:italic}
  .og-sub{margin-left:16px;border-left:2px solid var(--line);padding-left:6px}
  .og-sec{font-size:10.5px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);font-weight:650;margin:8px 6px 2px}
  .og-hl{background:color-mix(in srgb,var(--warning) 35%,transparent)!important}
  .og-ficha h3{margin:0 40px 2px 0;font-size:19px}.og-ficha .sub{color:var(--text-2)}
  .og-ficha .bl{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:14px;margin-top:14px}
  .og-ficha .bx{border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:var(--surface-2)}
  .og-ficha .bx h4{margin:0 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
  .og-ficha ul{margin:0;padding-left:18px}.og-ficha li{margin:3px 0}
  .og-cad{display:flex;gap:6px;flex-wrap:wrap;align-items:center;font-size:12.5px;color:var(--text-2);margin-top:6px}
  .og-cad a{color:var(--accent);cursor:pointer}
  .og-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
  .og-form label{display:flex;flex-direction:column;font-size:11.5px;color:var(--text-2);gap:3px}
  .og-tree td:first-child{white-space:nowrap}
  .og-tree .tg{display:inline-block;width:16px;color:var(--muted)}
  .og-sem{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px}
  .og-sem .s{border:1px solid var(--line);border-radius:10px;padding:10px;background:var(--surface-2);font-size:12px}
  .og-sem .s b{display:block;font-size:12.5px;margin-bottom:3px}
  .og-bar{height:6px;border-radius:3px;background:var(--surface-3);overflow:hidden;margin-top:6px}.og-bar i{display:block;height:100%;background:var(--s3)}
  .og-xb{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:12px}.og-xc{display:flex;gap:8px;flex-wrap:wrap}
  .og-xb .og-mig{margin:0 0 0 auto;font-size:12.5px}.og-xb .og-mig a{color:var(--accent);cursor:pointer;font-weight:600}
  .og-xk{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px}
  .og-xkc{border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--surface-2);position:relative;overflow:hidden}
  .og-xkc .l{font-size:11.5px;color:var(--text-2);font-weight:600;display:flex;align-items:center;gap:6px}.og-xkc .l i{width:10px;height:10px;border-radius:3px;background:linear-gradient(90deg,var(--c1),var(--c2))}
  .og-xkc .v{font-size:19px;font-weight:700;letter-spacing:-.02em;margin-top:2px;font-variant-numeric:tabular-nums}.og-xkc .s{font-size:11px;color:var(--muted)}
  .og-xkc .b{height:5px;background:var(--surface-3);border-radius:3px;margin-top:7px;overflow:hidden}.og-xkc .b u{display:block;height:100%;background:linear-gradient(90deg,var(--c1),var(--c2));border-radius:3px;transition:width .7s cubic-bezier(.2,.8,.2,1)}
  .og-xkc.tot{background:linear-gradient(135deg,var(--accent-bg),var(--surface-2));border-color:color-mix(in srgb,var(--accent-2) 30%,transparent)}
  .og-xg{width:100%;transition:height .4s ease}
  @media (max-width:900px){.og-sem{grid-template-columns:repeat(2,minmax(0,1fr))}}
  @media print{.nav,.barra,.dr-cerrar{display:none!important}.dr-velo{position:static;background:none;padding:0}.dr-ventana{box-shadow:none;border:0;width:100%}}`;
  document.head.append(st);

  function ventana(ancho) {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    if (ancho) velo.querySelector(".dr-ventana").style.width = ancho;
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); };
    const k = e => { if (e.key === "Escape" && [...document.querySelectorAll(".dr-velo")].pop() === velo) cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    const c = velo.querySelector(".dr-cuerpo"); c.cerrar = cerrar; return c;
  }
  const ini = n => String(n || "?").split(/\s+/).filter(Boolean).slice(0, 2).map(x => x[0]).join("").toUpperCase();
  const av = p => `<span class="av" style="background:${UI.col(NIVC[p.nivel] || "--muted")}">${p.vacante ? "–" : esc(ini(p.nombre))}</span>`;
  const chipNivel = (n, N) => `<span class="chip neu" title="${esc((N[n] || {}).txt || "")}">N${n} · ${esc((N[n] || {}).nombre || "")}</span>`;
  const ars = (x, m) => m === "usd" ? f.usd(x) : (Math.abs(x) >= 1e6 ? f.N(x / 1e6, 2) + " M" : f.N(x, 0));
  const lista = a => a && a.length ? `<ul>${a.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : `<span class="mut">—</span>`;

  // ================================================================ datos comunes
  async function base() {
    const [E, M] = await Promise.all([dato("/api/organizacion/estructura"), dato("/api/organizacion/manual")]);
    const P = {}; E.personas.forEach(p => P[p.id] = p);
    const hijos = {}; E.personas.forEach(p => (hijos[p.reporta_a || "_"] = hijos[p.reporta_a || "_"] || []).push(p));
    const pu = {}; M.puestos.forEach(x => pu[x.puesto] = x);
    return { E, M, P, hijos, pu };
  }

  // ================================================================ ficha de una persona (puesto, objetivos, escala, presupuesto, costo)
  async function ficha(id) {
    const v = ventana(); v.classList.add("og-ficha"); v.innerHTML = '<div class="cargando">Abriendo la ficha…</div>';
    try {
      const B = await base(); const p = B.P[id]; const d = B.pu[p.puesto] || {}; const N = B.E.niveles;
      const A = await dato("/api/organizacion/autorizaciones").catch(() => null);
      const aut = A ? (A.personas.find(x => x.id === id) || {}).autoriza || [] : [];
      const jefe = B.P[p.reporta_a]; const eq = (B.hijos[id] || []);
      const cad = p.cadena.slice().reverse().map(i => `<a data-id="${i}">${esc(B.P[i].nombre)}</a>`).join(" › ");
      v.innerHTML = `<h3>${esc(p.vacante ? "Vacante" : p.nombre)}</h3><div class="sub">${esc(p.puesto)} · ${esc(p.departamento)} · División ${esc(p.division)} ${chipNivel(p.nivel, N)}</div>
        <div class="og-cad">${cad ? "Reporta por " + cad : "Primer nivel"}${p.nota ? ` · <span class="chip av">${esc(p.nota)}</span>` : ""}</div>
        <div class="bl">
          <div class="bx"><h4>Misión del puesto</h4><div>${esc(d.mision || "")}</div><h4 style="margin-top:10px">Funciones</h4>${lista(d.funciones)}</div>
          <div class="bx"><h4>Objetivos e indicadores</h4>${d.objetivos && d.objetivos.length ? `<table class="t"><thead><tr><th>Indicador</th><th>Meta</th><th>Frecuencia</th></tr></thead><tbody>${d.objetivos.map(o => `<tr><td>${esc(o.kpi)}</td><td>${esc(o.meta)}</td><td>${esc(o.frec)}</td></tr>`).join("")}</tbody></table>` : '<span class="mut">—</span>'}
            <h4 style="margin-top:10px">Procedimientos en los que participa</h4>${(d.procs || []).map(x => { const pr = B.M.procedimientos.find(y => y.id === x); return pr ? `<span class="chip neu" style="margin:2px">${x} · ${esc(pr.nombre)}</span>` : ""; }).join("") || '<span class="mut">—</span>'}</div>
          <div class="bx"><h4>Derechos y atribuciones</h4>${lista(d.derechos_todos)}</div>
          <div class="bx"><h4>Obligaciones</h4>${lista(d.obligaciones_todas)}</div>
          <div class="bx"><h4>Escala de autorizaciones (nivel ${p.nivel})</h4>${aut.length ? `<table class="t"><thead><tr><th>Concepto</th><th>Hasta</th></tr></thead><tbody>${aut.map(a => `<tr><td style="white-space:normal">${esc(a.concepto)}</td><td>${a.limite == null ? "eleva" : f.N(a.limite, 0) + " " + esc(a.unidad.split(" ")[0])}</td></tr>`).join("")}</tbody></table>` : '<span class="mut">No aprueba excepciones: las propone a su jefe.</span>'}
            <h4 style="margin-top:10px">Acceso a la plataforma</h4><div>Perfil <b>${esc(p.perfil)}</b> · ${esc(B.E.alcance_nivel[p.nivel] || "")}</div></div>
          <div class="bx"><h4>Aporte al presupuesto integral</h4>${(d.paquetes || []).map(k => { const q = B.M.paquetes[k]; return q ? `<div style="margin-bottom:6px"><b>${esc(q.nombre)}</b> <span class="mut">· semana ${q.semana}</span><ul>${q.datos.map(x => `<li>${esc(x.dato)} <span class="mut">(${esc(x.unidad)})</span></li>`).join("")}</ul></div>` : ""; }).join("") || '<span class="mut">No carga paquete propio; aporta información a su jefe.</span>'}</div>
          <div class="bx"><h4>Datos de la posición</h4><table class="t"><tbody>
            <tr><td>Jefe directo</td><td style="text-align:left">${jefe ? `<a class="lnk" data-id="${jefe.id}" style="color:var(--accent);cursor:pointer">${esc(jefe.nombre)}</a> · ${esc(jefe.puesto)}` : "Directorio"}</td></tr>
            <tr><td>Equipo</td><td style="text-align:left">${p.directos} directos · ${p.equipo} en total</td></tr>
            <tr><td>Área / sucursal</td><td style="text-align:left">${esc(p.area || "—")}</td></tr>
            <tr><td>Centro de costo</td><td style="text-align:left">${esc(p.centro_nombre || "sin asignar")}</td></tr>
            <tr><td>Entidad del presupuesto</td><td style="text-align:left">${esc(p.entidad || "—")}</td></tr>
            <tr><td>Convenio</td><td style="text-align:left">${esc(p.convenio)}</td></tr>
            <tr><td>Legajo · usuario</td><td style="text-align:left">${esc(p.legajo || "—")} · ${esc(p.usuario || "—")}</td></tr></tbody></table></div>
        </div><div id="og-rem"></div><div id="og-eq"></div><div id="og-ed" style="margin-top:12px"></div>`;
      v.querySelectorAll("[data-id]").forEach(a => a.onclick = () => { v.cerrar(); ficha(a.dataset.id); });
      if (eq.length) {
        const t = tabla([{ t: "Persona", k: "nombre" }, { t: "Puesto", k: "puesto", x: 1 }, { t: "Equipo", k: "equipo", fmt: n0 }], eq, { clic: x => { v.cerrar(); ficha(x.id); } });
        v.querySelector("#og-eq").append(card(`Equipo directo (${eq.length})`, "Tocá una persona para abrir su ficha.", t));
      }
      if (B.E.yo.ve_rem) {
        try {
          const R = await dato("/api/remuneraciones/informe"); const r = R.personas.find(x => x.id === id);
          if (r) v.querySelector("#og-rem").append(card(`Remuneración y costo · ${f.mes(R.mes)}`, `${r.fuente === "real" ? "Liquidación real." : esc(r.fuente_txt)} Pesos del mes.`,
            tabla([{ t: "Concepto", k: "c" }, { t: "Pesos", k: "v", fmt: n0 }, { t: "USD", k: "u", fmt: n0 }], [
              { c: "Remuneración bruta", v: r.bruto }, { c: "No remunerativo", v: r.no_rem }, { c: "Aportes y sindicato", v: -(r.aportes + r.sindicato) }, { c: "Ganancias (estimada)", v: -r.ganancias },
              { c: "Neto que cobra", v: r.neto }, { c: "Honorarios de directorio y beneficios", v: r.hon_dir + r.beneficios }, { c: "Percibe por todo concepto", v: r.percibe_total },
              { c: "Contribuciones patronales", v: r.contribuciones }, { c: "Provisión SAC y vacaciones", v: r.prov_sac + r.prov_vac }, { c: "Costo total mensual para DESAB", v: r.costo_total }, { c: "Costo total anual para DESAB", v: r.costo_anual }]
              .map(x => ({ ...x, u: x.v / (R.tc || 1) })), { tot: x => /Neto|todo concepto|Costo total/.test(x.c) })));
        } catch (e) { }
      }
      if (B.E.yo.ve_rem && !p.vacante) {
        const fb = el(`<div class="card" style="margin-top:12px"><div class="cab"><div><h2>Indemnización y FAL</h2><p class="nota">Despido sin causa a la fecha, cuándo entra en el Fondo de Asistencia Laboral y la readecuación propuesta. Confidencial.</p></div></div><div class="cuerpo"></div></div>`);
        v.querySelector("#og-rem").after(fb); fichaFal(fb.querySelector(".cuerpo"), id, () => { v.cerrar(); ficha(id); }).catch(() => fb.remove());
      }
      if (B.E.yo.edita_org) { const b = el(`<button class="btn">Editar posición</button>`); b.onclick = () => { v.cerrar(); editar(p, B); }; v.querySelector("#og-ed").append(b); }
    } catch (e) { v.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
  }

  function editar(p, B) {
    const v = ventana("min(860px,94vw)"); const nuevo = !p;
    p = p || { nombre: "", puesto: "", area: "", reporta_a: "", centro: "", convenio: "", legajo: "", usuario: "", vacante: 0, nota: "" };
    const opts = B.E.personas.filter(x => !x.vacante && x.id !== p.id).sort((a, b) => a.nivel - b.nivel || a.nombre.localeCompare(b.nombre, "es"));
    const puestos = [...new Set(B.E.personas.map(x => x.puesto))].sort();
    v.innerHTML = `<h3 style="margin:0 40px 10px 0">${nuevo ? "Agregar persona o vacante" : "Editar · " + esc(p.nombre)}</h3>
      <div class="og-form">
        <label>Nombre<input class="c" name="nombre" value="${esc(p.nombre)}"></label>
        <label>Puesto<input class="c" name="puesto" list="og-pu" value="${esc(p.puesto)}"><datalist id="og-pu">${puestos.map(x => `<option value="${esc(x)}">`).join("")}</datalist></label>
        <label>Reporta a<select name="reporta_a"><option value="">(primer nivel)</option>${opts.map(x => `<option value="${x.id}" ${x.id === p.reporta_a ? "selected" : ""}>${esc(x.nombre)} · ${esc(x.puesto)}</option>`).join("")}</select></label>
        <label>Área / sucursal<input class="c" name="area" value="${esc(p.area || "")}"></label>
        <label>Centro de costo<select name="centro"><option value="">(sin asignar)</option>${Object.entries(B.E.centros).map(([k, c]) => `<option value="${k}" ${k === p.centro ? "selected" : ""}>${esc(c.nombre)}</option>`).join("")}</select></label>
        <label>Convenio<select name="convenio">${["", "Comercio CCT 130/75", "Camioneros CCT 40/89", "Fuera de convenio"].map(x => `<option ${x === p.convenio ? "selected" : ""} value="${x}">${x || "(según el puesto)"}</option>`).join("")}</select></label>
        <label>Legajo<input class="c" name="legajo" value="${esc(p.legajo || "")}"></label>
        <label>Usuario de la plataforma<input class="c" name="usuario" value="${esc(p.usuario || "")}"></label>
        <label>Nota<input class="c" name="nota" value="${esc(p.nota || "")}"></label>
        <label style="flex-direction:row;align-items:center;gap:6px"><input type="checkbox" name="vacante" ${p.vacante ? "checked" : ""}> Es una vacante</label>
        ${nuevo ? `<label style="grid-column:1/-1">Excepción al límite de costo laboral del sector (sólo si la Dirección la autorizó: fundamento)<input class="c" name="excepcion_tope" placeholder="Ej.: reemplazo de una baja, aprobado por Dirección el 12/11/2026"></label>` : ""}
      </div><div style="display:flex;gap:8px;margin-top:14px"><button class="btn pri" id="g">Guardar</button>${nuevo ? "" : '<button class="btn" id="b">Dar de baja</button>'}</div>
      <p class="t2" style="margin-top:10px">Los cambios quedan en el historial con tu usuario. Al dar de baja, su equipo pasa a reportar a su jefe.</p>`;
    const val = () => { const o = {}; v.querySelectorAll("[name]").forEach(i => o[i.name] = i.type === "checkbox" ? (i.checked ? 1 : 0) : i.value.trim()); return o; };
    v.querySelector("#g").onclick = async () => { try { await api("/api/organizacion/persona", { method: "POST", body: { ...val(), id: nuevo ? undefined : p.id, reporta_a: val().reporta_a || null, centro: val().centro || null } }); limpiar(); v.cerrar(); toast("Guardado."); UI.rutear(); } catch (e) { toast(e.message, 10000); } };
    const bb = v.querySelector("#b"); if (bb) bb.onclick = async () => { if (!confirm(`¿Dar de baja a ${p.nombre}?`)) return; try { await api("/api/organizacion/persona", { method: "POST", body: { id: p.id, accion: "baja" } }); limpiar(); v.cerrar(); toast("Baja registrada."); UI.rutear(); } catch (e) { toast(e.message); } };
  }

  // ================================================================ ORGANIGRAMA
  function nodoPersona(p, B, hl) {
    const d = el(`<div class="og-p ${p.vacante ? "vac" : ""} ${hl && hl(p) ? "og-hl" : ""}">${av(p)}<div><div class="nm">${esc(p.vacante ? "Vacante" : p.nombre)}</div><div class="pu">${esc(p.puesto)}${p.area && !/^Gerente|^Director/.test(p.puesto) ? " · " + esc(p.area) : ""}${p.equipo ? ` · equipo ${p.equipo}` : ""}</div></div></div>`);
    d.onclick = e => { e.stopPropagation(); ficha(p.id); };
    return d;
  }
  function rama(p, B, hl, prof) {
    const w = el(`<div></div>`); w.append(nodoPersona(p, B, hl));
    const hs = (B.hijos[p.id] || []).slice().sort((a, b) => a.nivel - b.nivel || (b.equipo - a.equipo) || a.nombre.localeCompare(b.nombre, "es"));
    if (!hs.length) return w;
    const sub = el(`<div class="og-sub"></div>`);
    const areas = [...new Set(hs.map(h => h.area || ""))];
    if (hs.length > 6 && areas.length > 1) areas.forEach(a => { sub.append(el(`<div class="og-sec">${esc(a || "Sin sucursal asignada")}</div>`)); hs.filter(h => (h.area || "") === a).forEach(h => sub.append(rama(h, B, hl, prof + 1))); });
    else hs.forEach(h => sub.append(rama(h, B, hl, prof + 1)));
    w.append(sub); return w;
  }
  UI.vista({ id: "org-mapa", grupo: "Organización", modulo: "organizacion", titulo: "Organigrama", sub: "Estructura por dirección, gerencia y equipo · tocá una persona para ver su puesto, objetivos, escala y costo", icono: "gente", filtros: [],
    render: async root => {
      const B = await base(); const K = B.E.kpis; const N = B.E.niveles;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Personas", v: n0(K.personas), s: `${K.vacantes} vacante${K.vacantes === 1 ? "" : "s"} · ${K.divisiones} direcciones` },
        { l: "Directores y gerentes", v: `${K.directores} + ${K.gerentes}`, s: `${K.mandos_medios} responsables, líderes y supervisores` },
        { l: "Tramo de control medio", v: n1(K.tramo_control_medio), s: `máximo ${K.max_directos} reportes directos`, tono: K.max_directos > 12 ? "av" : "" },
        { l: "Por nivel", v: [2, 3, 4, 5, 6].map(n => K.por_nivel[n]).join(" · "), s: "N2 directores · N3 gerentes · N4 responsables · N5 ejecutivos · N6 operativos" }]));
      const barra = el(`<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px"><input class="c" placeholder="Buscar persona, puesto o sucursal…" style="min-width:300px"><span class="sp" style="flex:1"></span></div>`);
      const cont = el(`<div></div>`);
      if (B.E.yo.edita_org) {
        const a = el(`<button class="btn">+ Persona o vacante</button>`); a.onclick = () => editar(null, B); barra.append(a);
        const d = el(`<button class="btn" title="Escribe la dotación del organigrama por entidad en el presupuesto (dotación real del mes)">Enviar dotación al presupuesto</button>`);
        d.onclick = async () => { try { const r = await api("/api/organizacion/dotacion-presupuesto", { method: "POST", body: {} }); toast(`Dotación de ${f.mes(r.mes)} enviada: ${Object.values(r.entidades).reduce((a, b) => a + b, 0)} personas en ${Object.keys(r.entidades).length} entidades.`, 6000); } catch (e) { toast(e.message); } };
        barra.append(d);
      }
      const imp = el(`<button class="btn">Imprimir</button>`); imp.onclick = () => window.print(); barra.append(imp);
      root.append(barra, cont);
      const pintar = q => {
        cont.innerHTML = ""; const qq = (q || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
        const hl = qq ? (p => [p.nombre, p.puesto, p.area].join(" ").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().includes(qq)) : null;
        (B.hijos._ || []).forEach(dir => {
          const sub = B.E.personas.filter(p => p.director === dir.nombre);
          const visibles = hl ? sub.filter(hl) : sub; if (hl && !visibles.length) return;
          const box = el(`<div class="og-div"><div class="cab">${av(dir)}<div><div class="t">${esc(dir.nombre)}</div><div class="s">${esc(dir.puesto)}${dir.nota ? " · " + esc(dir.nota) : ""}</div></div>
            <div class="num"><span><b>${dir.equipo}</b> personas</span><span><b>${(B.hijos[dir.id] || []).filter(x => x.nivel === 3).length}</b> gerencias</span></div></div><div class="og-grid"></div></div>`);
          box.querySelector(".cab").onclick = () => ficha(dir.id);
          const g = box.querySelector(".og-grid");
          (B.hijos[dir.id] || []).slice().sort((a, b) => a.nivel - b.nivel || b.equipo - a.equipo).forEach(h => {
            if (hl && !B.E.personas.some(x => (x.id === h.id || x.cadena.includes(h.id)) && hl(x))) return;
            const gb = el(`<div class="og-ger"></div>`); gb.append(rama(h, B, hl, 0)); g.append(gb);
          });
          cont.append(box);
        });
        if (!cont.children.length) cont.innerHTML = '<div class="vacio">No hay coincidencias.</div>';
      };
      let t; barra.querySelector("input").oninput = e => { clearTimeout(t); t = setTimeout(() => pintar(e.target.value), 180); };
      pintar("");
      const g1 = grafDiv();
      const divs = (B.hijos._ || []).map(d => d.nombre);
      root.append(fila(card("Dotación por dirección y nivel", "Personas por nivel jerárquico en cada dirección.", g1),
        card("Escala jerárquica", "Qué decide y qué ve cada nivel en la plataforma.", tabla([{ t: "Nivel", k: "n" }, { t: "Rol", k: "r", x: 1 }, { t: "Qué ve", k: "a", x: 1 }],
          Object.entries(N).map(([k, x]) => ({ n: "N" + k + " · " + x.nombre, r: x.txt, a: B.E.alcance_nivel[k] }))))));
      G.barras(g1, { cats: (B.hijos._ || []).map(d => d.division), apilado: true, unidad: "u",
        series: [2, 3, 4, 5, 6].map((n, i) => ({ n: "N" + n + " " + N[n].nombre, d: (B.hijos._ || []).map(d => B.E.personas.filter(p => p.director === d.nombre && p.nivel === n && !p.vacante).length) })),
        nota: j => (B.hijos._ || [])[j].puesto, alClic: j => ficha((B.hijos._ || [])[j].id) });
    } });

  // ================================================================ MI PUESTO
  UI.vista({ id: "org-mipuesto", grupo: "Organización", modulo: "organizacion", titulo: "Mi puesto", sub: "Misión, objetivos, autorizaciones, procedimientos y lo que aporto al presupuesto", icono: "check", filtros: [],
    render: async root => {
      const B = await base(); const yo = B.E.yo.persona;
      if (yo) { root.append(card("Tu ficha", "Se abre en una ventana. También la podés imprimir.", el(`<button class="btn pri">Abrir mi ficha</button>`))); root.querySelector(".btn").onclick = () => ficha(yo); ficha(yo); }
      else root.append(el(`<div class="aviso info">Tu usuario (${esc(B.E.yo.usuario)}) no está vinculado a una persona del organigrama. ${B.E.yo.edita_org ? "Elegí una persona para ver su ficha o vinculá el usuario desde «Editar posición»." : "Pedile a RRHH que lo vincule."}</div>`));
      if (B.E.yo.direccion) {
        const sel = el(`<div class="filtro"><label>Ver la ficha de</label><select class="c"><option value="">Elegí una persona…</option>${B.E.personas.filter(p => !p.vacante).sort((a, b) => a.nombre.localeCompare(b.nombre, "es")).map(p => `<option value="${p.id}">${esc(p.nombre)} · ${esc(p.puesto)}</option>`).join("")}</select></div>`);
        sel.querySelector("select").onchange = e => e.target.value && ficha(e.target.value); root.append(card("Fichas de toda la organización", "", sel));
      }
    } });

  // ================================================================ AUTORIZACIONES Y ACCESOS
  UI.vista({ id: "org-autorizaciones", grupo: "Organización", modulo: "organizacion", titulo: "Autorizaciones y accesos", sub: "Escala de autorizaciones por nivel (propuesta para aprobar por el Directorio) y perfil de la plataforma de cada puesto", icono: "regla", filtros: [],
    render: async root => {
      const A = await dato("/api/organizacion/autorizaciones", true); const N = A.niveles;
      let pest = "doa"; const cuerpo = el(`<div></div>`);
      root.append(pestanas([["doa", "Escala de autorizaciones"], ["accesos", "Accesos a la plataforma"], ["perfiles", "Perfiles y módulos"]], pest, v => { pest = v; pintar(); }), cuerpo);
      const lim = (x, u) => x == null ? '<span class="mut">—</span>' : (/USD/.test(u) ? f.N(x, 0) : f.N(x, 1).replace(/,0$/, ""));
      function pintar() {
        cuerpo.innerHTML = "";
        if (pest === "doa") {
          const grupos = [...new Set(A.doa.map(d => d.grupo))];
          cuerpo.append(el(`<div class="aviso info">Cada nivel aprueba hasta el monto de su columna; lo que excede sube al nivel siguiente. Arriba del Director decide el órgano de la última columna. ${A.yo.edita ? "Tocá una fila para cambiar sus valores (queda registrado)." : ""}</div>`));
          grupos.forEach(g => {
            const fs = A.doa.filter(d => d.grupo === g);
            const t = el(`<div class="tw"><table class="t"><thead><tr><th>Concepto</th><th>Unidad</th><th>N5 Ejecutivo</th><th>N4 Responsable</th><th>N3 Gerente</th><th>N2 Director</th><th>Arriba</th><th>Quién / regla de control</th></tr></thead><tbody>${fs.map((d, i) => `<tr class="${A.yo.edita ? "clic" : ""}" data-i="${A.doa.indexOf(d)}"><td class="x"><b>${esc(d.concepto)}</b>${d.editado ? ' <span class="chip av">editado</span>' : ""}</td><td>${esc(d.unidad)}</td>${["n5", "n4", "n3", "n2"].map(k => `<td>${lim(d[k], d.unidad)}</td>`).join("")}<td class="x" style="min-width:120px">${esc(d.arriba)}</td><td class="x"><b>${esc(d.quien)}</b><br><span class="t2">${esc(d.regla)}</span></td></tr>`).join("")}</tbody></table></div>`);
            if (A.yo.edita) t.querySelectorAll("tr.clic").forEach(tr => tr.onclick = () => editarDoa(A.doa[+tr.dataset.i]));
            cuerpo.append(card(g, "", t));
          });
          cuerpo.append(card("Principios de control", "", `<ul class="lista">${["Cuatro ojos: quien carga no aprueba; quien compra no paga; quien cuenta no ajusta; quien vende no da el crédito.", "Toda excepción se pide y se registra en el sistema con su motivo (no por teléfono ni por WhatsApp).", "La escala se aplica dentro del presupuesto aprobado; sin partida, sube un nivel.", "El Directorio revisa la escala una vez por año y cada vez que cambia la estructura."].map(x => `<li>${esc(x)}</li>`).join("")}</ul>`));
        }
        if (pest === "accesos") {
          let filtro = "todos"; const caja = el(`<div></div>`);
          const sel = new Set(); const vend = {};
          const top = el(`<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px"></div>`);
          top.append(seg([["todos", "Todos"], ["sin", "Sin usuario"], ["dif", "Perfil distinto al del puesto"]], filtro, v => { filtro = v; tab(); }));
          if (A.yo.admin_usuarios) { const b = el(`<button class="btn pri">Crear usuarios para los marcados</button>`); b.onclick = crear; top.append(b); }
          const tab = () => {
            caja.innerHTML = "";
            const fs = A.personas.filter(p => filtro === "todos" || (filtro === "sin" && !p.usuario) || (filtro === "dif" && p.usuario && !p.coincide));
            const t = el(`<div class="tw" style="max-height:620px"><table class="t"><thead><tr><th>${A.yo.admin_usuarios ? '<input type="checkbox" id="todos">' : ""} Persona</th><th>Puesto</th><th>Nivel</th><th>Perfil sugerido</th><th>Usuario</th><th>Perfil actual</th><th>Autoriza</th></tr></thead><tbody>${fs.map(p => `<tr><td>${A.yo.admin_usuarios && !p.usuario ? `<input type="checkbox" data-id="${p.id}"> ` : ""}<a style="cursor:pointer;color:var(--accent)" data-f="${p.id}">${esc(p.nombre)}</a></td><td class="x">${esc(p.puesto)}</td><td>N${p.nivel}</td><td>${esc(p.perfil_sugerido)} · ${esc(p.perfil_nombre || "")}${p.perfil_sugerido === "VEN" && !p.usuario && A.yo.admin_usuarios ? ` <input class="s" placeholder="nº vend." data-v="${p.id}">` : ""}</td><td>${esc(p.usuario || "—")}</td><td>${p.usuario ? (p.coincide ? `<span class="chip ok">${esc(p.perfil_actual)}</span>` : `<span class="chip av">${esc(p.perfil_actual)}</span>`) : '<span class="chip neu">sin usuario</span>'}</td><td>${p.autoriza.length}</td></tr>`).join("")}</tbody></table></div>`);
            t.querySelectorAll("[data-f]").forEach(a => a.onclick = () => ficha(a.dataset.f));
            t.querySelectorAll("input[data-id]").forEach(i => i.onchange = () => i.checked ? sel.add(i.dataset.id) : sel.delete(i.dataset.id));
            t.querySelectorAll("input[data-v]").forEach(i => i.oninput = () => vend[i.dataset.v] = i.value.trim());
            const tt = t.querySelector("#todos"); if (tt) tt.onchange = () => t.querySelectorAll("input[data-id]").forEach(i => { i.checked = tt.checked; i.onchange(); });
            caja.append(t);
          };
          async function crear() {
            if (!sel.size) { toast("Marcá al menos una persona sin usuario."); return; }
            try {
              const r = await api("/api/organizacion/usuarios", { method: "POST", body: { ids: [...sel], vendedores: vend } });
              const v = ventana("min(900px,94vw)");
              v.innerHTML = `<h3 style="margin:0 40px 6px 0">Usuarios creados</h3><p class="t2">Entregale a cada persona su usuario y su clave provisoria: la cambia al entrar. Esta lista no se vuelve a mostrar.</p>`;
              v.append(tabla([{ t: "Persona", k: "nombre" }, { t: "Usuario", k: "usuario" }, { t: "Perfil", k: "perfil" }, { t: "Clave provisoria", k: "clave_temporal" }, { t: "Observación", k: "error", x: 1 }], r.resultado));
              limpiar();
            } catch (e) { toast(e.message); }
          }
          cuerpo.append(card("Usuario y perfil de cada persona", "El perfil sugerido sale del puesto. Lo aprueba el Director del área y lo ejecuta TIC (procedimiento P11). Los vendedores necesitan su número de vendedor del ERP.", el(`<div></div>`)));
          cuerpo.lastChild.querySelector(".cuerpo").append(top, caja); tab();
        }
        if (pest === "perfiles") {
          const mods = Object.keys(A.modulos); const pf = Object.entries(A.perfiles);
          const t = el(`<div class="tw"><table class="t"><thead><tr><th>Perfil</th>${mods.map(m => `<th title="${esc(A.modulos[m])}">${esc(m)}</th>`).join("")}</tr></thead><tbody>${pf.map(([k, p]) => `<tr><td><b>${k}</b> · ${esc(p.nombre)}</td>${mods.map(m => { const v = p.permisos[m]; return `<td>${v === "C" ? '<span class="chip ok">edita</span>' : v === "L" ? '<span class="chip neu">ve</span>' : '<span class="mut">·</span>'}</td>`; }).join("")}</tr>`).join("")}</tbody></table></div>`);
          cuerpo.append(card("Matriz de perfiles y módulos", "Se administra en Configuración → Usuarios y accesos. «Remuneraciones» es confidencial: Dirección y RRHH; a un Director o Gerente se le puede dar «ve» y entonces ve sólo su estructura.", t));
        }
      }
      function editarDoa(d) {
        const v = ventana("min(760px,94vw)");
        v.innerHTML = `<h3 style="margin:0 40px 10px 0">${esc(d.concepto)}</h3><p class="t2">${esc(d.unidad)}. Vacío = ese nivel no aprueba.</p><div class="og-form">${["n5", "n4", "n3", "n2"].map(k => `<label>${k.toUpperCase()} · ${esc(N[k[1]].nombre)}<input class="c" name="${k}" value="${d[k] == null ? "" : d[k]}"></label>`).join("")}
          <label>Arriba decide<input class="c" name="arriba" value="${esc(d.arriba)}"></label><label>Quién<input class="c" name="quien" value="${esc(d.quien)}"></label></div>
          <label style="display:flex;flex-direction:column;margin-top:10px;font-size:11.5px;color:var(--text-2)">Regla de control<textarea name="regla" rows="3">${esc(d.regla)}</textarea></label>
          <div style="margin-top:12px"><button class="btn pri">Guardar</button></div>`;
        v.querySelector("button.pri").onclick = async () => { const c = {}; v.querySelectorAll("[name]").forEach(i => c[i.name] = i.value.trim());
          try { const r = await api("/api/organizacion/autorizaciones", { method: "POST", body: { id: d.id, cambios: c } }); A.doa = r.doa; cache["/api/organizacion/autorizaciones"] = r; v.cerrar(); pintar(); toast("Guardado."); } catch (e) { toast(e.message); } };
      }
      pintar();
    } });

  // ================================================================ MANUAL
  UI.vista({ id: "org-manual", grupo: "Organización", modulo: "organizacion", titulo: "Manual de organización", sub: "Puestos (misión, funciones, derechos, obligaciones y objetivos), procedimientos y gobierno corporativo", icono: "libro", filtros: [],
    render: async root => {
      const B = await base(); const M = B.M; let pest = "puestos"; const cuerpo = el(`<div></div>`);
      const bar = el(`<div style="display:flex;gap:8px;align-items:center;margin-bottom:6px"></div>`); const imp = el(`<button class="btn chico">Imprimir el manual completo</button>`); imp.onclick = () => imprimir(M); bar.append(imp);
      root.append(bar, pestanas([["puestos", `Puestos (${M.puestos.length})`], ["proc", `Procedimientos (${M.procedimientos.length})`], ["gob", "Gobierno corporativo"], ["ppto", "Calendario del presupuesto"]], pest, v => { pest = v; pintar(); }), cuerpo);
      function pintar() {
        cuerpo.innerHTML = "";
        if (pest === "puestos") {
          [2, 3, 4, 5, 6].forEach(n => {
            const ps = M.puestos.filter(p => p.nivel === n); if (!ps.length) return;
            cuerpo.append(card(`N${n} · ${esc(M.niveles[n].nombre)}`, esc(M.niveles[n].txt), tabla([{ t: "Puesto", k: "puesto" }, { t: "Misión", k: "mision", x: 1 }, { t: "Ocupantes", k: "ocupantes", fmt: o => o.filter(x => !x.vacante).length + (o.some(x => x.vacante) ? " + vacante" : "") }, { t: "Reporta a", k: "reporta_a", x: 1, fmt: a => esc(a.join(", ")) }, { t: "Perfil", k: "perfil" }],
              ps, { clic: p => verPuesto(p) })));
          });
        }
        if (pest === "proc") M.procedimientos.forEach(p => cuerpo.append(card(`${p.id} · ${esc(p.nombre)}`, `Dueño: ${esc(p.dueno)} · ${esc(p.objetivo)}`,
          `<div class="fila f21" style="margin:0"><div><div class="tw"><table class="t"><thead><tr><th>#</th><th>Quién</th><th>Qué hace</th></tr></thead><tbody>${p.pasos.map((x, i) => `<tr><td>${i + 1}</td><td>${esc(x.quien)}</td><td class="x">${esc(x.que)}</td></tr>`).join("")}</tbody></table></div></div>
           <div><b>Controles</b><ul class="lista">${p.controles.map(x => `<li>${esc(x)}</li>`).join("")}</ul><b>Indicadores</b><ul class="lista">${p.kpis.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div></div>`)));
        if (pest === "gob") {
          const g = M.gobierno;
          cuerpo.append(card("Principios de gobierno", "Para administrar la empresa con eficiencia y crear valor para sus dueños.", `<ul class="lista">${g.principios.map(x => `<li>${esc(x)}</li>`).join("")}</ul>`));
          cuerpo.append(card("Órganos de gobierno y comités", "", tabla([{ t: "Órgano", k: "organo" }, { t: "Integrantes", k: "integrantes", x: 1 }, { t: "Frecuencia", k: "frecuencia" }, { t: "Qué decide", k: "decide", x: 1 }], g.organos)));
          cuerpo.append(card("Calendario de gestión", "", tabla([{ t: "Cuándo", k: "cuando" }, { t: "Qué", k: "que", x: 1 }], g.calendario)));
        }
        if (pest === "ppto") {
          cuerpo.append(card("Ciclo del presupuesto integral", "Seis semanas desde los lineamientos hasta la aprobación. Cada responsable carga su paquete en Organización → Presupuesto integral.", tabla([{ t: "Semana", k: "semana" }, { t: "Qué", k: "que", x: 1 }, { t: "Quién", k: "quien", x: 1 }], M.calendario)));
          cuerpo.append(card("Paquetes y datos que aporta cada responsable", "", tabla([{ t: "Paquete", k: "n" }, { t: "Nivel", k: "nivel", fmt: x => "N" + x }, { t: "Semana", k: "semana" }, { t: "Datos", k: "d", x: 1 }, { t: "Entra en el motor como", k: "destino", x: 1 }],
            Object.values(M.paquetes).map(p => ({ n: p.nombre, nivel: p.nivel, semana: p.semana, destino: p.destino, d: p.datos.map(x => x.dato).join(" · ") })))));
        }
      }
      function verPuesto(p) {
        const v = ventana(); v.classList.add("og-ficha");
        v.innerHTML = `<h3>${esc(p.puesto)}</h3><div class="sub">${chipNivel(p.nivel, M.niveles)} · Reporta a ${esc(p.reporta_a.join(", ") || "Directorio")} · Supervisa ${esc(p.supervisa.join(", ") || "—")} · ${esc(p.convenio)} · perfil ${esc(p.perfil)}</div>
          <div class="og-cad">Ocupantes: ${p.ocupantes.map(o => `<a data-id="${o.id}">${esc(o.vacante ? "Vacante" : o.nombre)}${o.area ? " (" + esc(o.area) + ")" : ""}</a>`).join(" · ")}</div>
          <div class="bl"><div class="bx"><h4>Misión</h4>${esc(p.mision)}<h4 style="margin-top:10px">Funciones</h4>${lista(p.funciones)}</div>
          <div class="bx"><h4>Objetivos</h4>${lista(p.objetivos.map(o => `${o.kpi}: ${o.meta} (${o.frec})`))}</div>
          <div class="bx"><h4>Derechos</h4>${lista(p.derechos_todos)}</div><div class="bx"><h4>Obligaciones</h4>${lista(p.obligaciones_todas)}</div></div>`;
        v.querySelectorAll("[data-id]").forEach(a => a.onclick = () => { v.cerrar(); ficha(a.dataset.id); });
      }
      pintar();
    } });

  function imprimir(M) {
    const w = window.open("", "_blank"); if (!w) { toast("Permití las ventanas emergentes para imprimir."); return; }
    const L = a => `<ul>${(a || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul>`;
    w.document.write(`<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Manual de organización DESAB</title><style>body{font:12px/1.5 "Segoe UI",system-ui,sans-serif;color:#111;max-width:900px;margin:30px auto;padding:0 20px}h1{font-size:22px}h2{font-size:16px;border-bottom:2px solid #4f5bd5;padding-bottom:3px;margin-top:28px;page-break-after:avoid}h3{font-size:13.5px;margin:18px 0 4px;page-break-after:avoid}table{border-collapse:collapse;width:100%;margin:6px 0}td,th{border:1px solid #ccc;padding:4px 6px;text-align:left;vertical-align:top}.p{page-break-inside:avoid;border:1px solid #ddd;border-radius:6px;padding:8px 12px;margin:10px 0}.m{color:#555}</style></head><body>
      <h1>DESAB · Manual de organización, puestos y procedimientos</h1><p class="m">Propuesta de JPR Consulting para aprobación del Directorio · generado desde la plataforma el ${new Date().toLocaleDateString("es-AR")}</p>
      <h2>1. Gobierno corporativo</h2>${L(M.gobierno.principios)}<table><tr><th>Órgano</th><th>Integrantes</th><th>Frecuencia</th><th>Qué decide</th></tr>${M.gobierno.organos.map(o => `<tr><td>${esc(o.organo)}</td><td>${esc(o.integrantes)}</td><td>${esc(o.frecuencia)}</td><td>${esc(o.decide)}</td></tr>`).join("")}</table>
      <h2>2. Escala jerárquica</h2><table>${Object.entries(M.niveles).map(([k, n]) => `<tr><td>N${k} · ${esc(n.nombre)}</td><td>${esc(n.txt)}</td><td>${esc(M.alcance_nivel[k] || "")}</td></tr>`).join("")}</table>
      <h2>3. Puestos</h2>${M.puestos.map(p => `<div class="p"><h3>${esc(p.puesto)} <span class="m">· N${p.nivel} · ${p.ocupantes.filter(o => !o.vacante).map(o => esc(o.nombre)).join(", ") || "vacante"}</span></h3><p><b>Misión.</b> ${esc(p.mision)}</p><p class="m">Reporta a ${esc(p.reporta_a.join(", ") || "Directorio")} · supervisa ${esc(p.supervisa.join(", ") || "—")}</p><b>Funciones</b>${L(p.funciones)}<b>Objetivos</b>${L(p.objetivos.map(o => `${o.kpi}: ${o.meta} (${o.frec})`))}<b>Derechos</b>${L(p.derechos_todos)}<b>Obligaciones</b>${L(p.obligaciones_todas)}</div>`).join("")}
      <h2>4. Procedimientos</h2>${M.procedimientos.map(p => `<div class="p"><h3>${p.id} · ${esc(p.nombre)}</h3><p class="m">Dueño: ${esc(p.dueno)} · ${esc(p.objetivo)}</p><table>${p.pasos.map((x, i) => `<tr><td>${i + 1}</td><td>${esc(x.quien)}</td><td>${esc(x.que)}</td></tr>`).join("")}</table><b>Controles</b>${L(p.controles)}<b>Indicadores</b>${L(p.kpis)}</div>`).join("")}
      <h2>5. Presupuesto integral</h2><table>${M.calendario.map(c => `<tr><td>Semana ${c.semana}</td><td>${esc(c.que)}</td><td>${esc(c.quien)}</td></tr>`).join("")}</table>${Object.values(M.paquetes).map(p => `<h3>${esc(p.nombre)} <span class="m">· N${p.nivel} · semana ${p.semana}</span></h3>${L(p.datos.map(x => `${x.dato} (${x.unidad}; fuente: ${x.fuente})`))}`).join("")}
      </body></html>`);
    w.document.close(); setTimeout(() => w.print(), 400);
  }

  // ================================================================ explorador del costo: barras apiladas animadas con bajada a personas
  const COMP = [["percibe", "Cobra la persona", "#14b8a6", "#0d9488"], ["ret", "Aportes y sindicato", "#60a5fa", "#3b82f6"], ["gan", "Ganancias", "#a78bfa", "#7c3aed"],
    ["contrib", "Contribuciones patronales", "#fb923c", "#ea580c"], ["prov", "SAC y vacaciones", "#fbbf24", "#d97706"], ["otros", "ART y otros", "#94a3b8", "#64748b"]];
  function explorador(box, P, divs, o) {
    const { fx, k, Mn } = o;
    const comp = arr => { const c = { percibe: 0, ret: 0, gan: 0, contrib: 0, prov: 0, costo: 0 };
      arr.forEach(x => { c.percibe += fx(k(x, "percibe_total")); c.ret += fx(k(x, "aportes") + k(x, "sindicato")); c.gan += fx(k(x, "ganancias")); c.contrib += fx(k(x, "contribuciones"));
        c.prov += fx(k(x, "prov_sac") + k(x, "prov_vac")); c.costo += fx(k(x, "costo_total")); });
      c.otros = Math.max(0, c.costo - c.percibe - c.ret - c.gan - c.contrib - c.prov); return c; };
    const st = box._st || (box._st = { modo: "monto", grupo: "gerencia", abierto: null });
    if (!box.querySelector(".og-xg")) box.innerHTML = `<div class="og-xb"><div class="og-xc"></div><div class="og-mig"></div></div><div class="og-xk"></div><div class="og-xg"></div>`;
    const ctr = box.querySelector(".og-xc"), mig = box.querySelector(".og-mig"), kp = box.querySelector(".og-xk"), gdiv = box.querySelector(".og-xg");
    const total = comp(P).costo || 1;
    const grupos = () => {
      if (st.abierto) return P.filter(x => (st.grupo === "gerencia" ? x.division + " · " + x.departamento : x.division) === st.abierto)
        .map(x => ({ n: x.nombre, sub: x.puesto, ps: [x], persona: x }));
      const key = x => st.grupo === "gerencia" ? x.division + " · " + x.departamento : x.division;
      return [...new Set(P.map(key))].map(g => { const ps = P.filter(x => key(x) === g); return { n: st.grupo === "gerencia" ? (/^(Dirección|Staff)/.test(ps[0].departamento) ? ps[0].departamento.split(" ")[0] + " · " + ps[0].division : ps[0].departamento) : g, sub: st.grupo === "gerencia" ? ps[0].division : `${ps.length} personas`, ps, key: g }; });
    };
    function pintar() {
      ctr.innerHTML = ""; ctr.append(
        seg([["gerencia", "Por gerencia"], ["direccion", "Por dirección"]], st.grupo, v => { st.grupo = v; st.abierto = null; pintar(); }),
        seg([["monto", "Montos"], ["pct", "Composición %"]], st.modo, v => { st.modo = v; pintar(); }));
      mig.innerHTML = st.abierto ? `<a>‹ Todas las ${st.grupo === "gerencia" ? "gerencias" : "direcciones"}</a> <span class="mut">/</span> <b>${esc(st.abierto)}</b>` : `<span class="mut">Tocá una barra para ver a cada persona</span>`;
      const a = mig.querySelector("a"); if (a) a.onclick = () => { st.abierto = null; pintar(); };
      const G_ = grupos().map(g => ({ ...g, c: comp(g.ps) })).sort((x, y) => y.c.costo - x.c.costo);
      const sel = G_.length ? comp(G_.flatMap(g => g.ps)) : comp([]);
      // tarjetas de composición del conjunto que se está viendo (se animan con el cambio)
      kp.innerHTML = COMP.filter(([key]) => key !== "otros" || sel.otros > 1).map(([key, t, c1, c2]) => `<div class="og-xkc" style="--c1:${c1};--c2:${c2}"><div class="l"><i></i>${t}</div><div class="v">${Mn(sel[key])}</div><div class="s">${pct(sel[key] / (sel.costo || 1))} del costo</div><div class="b"><u style="width:${(100 * sel[key] / (sel.costo || 1)).toFixed(1)}%"></u></div></div>`).join("")
        + `<div class="og-xkc tot"><div class="l">Costo laboral total</div><div class="v">${Mn(sel.costo)}</div><div class="s">${pct(sel.costo / total)} de DESAB</div></div>`;
      const alto = Math.max(300, G_.length * (st.abierto ? 32 : 44) + 60); gdiv.style.height = alto + "px";
      const cats = G_.map(g => g.n);
      const val = (g, key) => st.modo === "pct" ? g.c[key] / (g.c.costo || 1) : g.c[key];
      const vis = COMP.filter(([key]) => key !== "otros" || G_.some(g => g.c.otros > 1));
      const series = vis.map(([key, t, c1, c2], i) => ({
        name: t, type: "bar", stack: "c", barWidth: st.abierto ? 20 : 28, universalTransition: true,
        data: G_.map((g, j) => ({ value: val(g, key), groupId: g.key || g.n })),
        itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [{ offset: 0, color: c1 }, { offset: 1, color: c2 }]),
          borderRadius: i === vis.length - 1 ? [0, 8, 8, 0] : i === 0 ? [8, 0, 0, 8] : 0, borderColor: UI.col("--surface"), borderWidth: 1.5 },
        emphasis: { focus: "series", itemStyle: { shadowBlur: 12, shadowColor: "rgba(0,0,0,.18)" } }, blur: { itemStyle: { opacity: 0.25 } },
        label: i === vis.length - 1 ? { show: true, position: "right", distance: 8, color: UI.col("--text"), fontWeight: 650, fontSize: 12,
          formatter: q => st.modo === "pct" ? "" : `${Mn(G_[q.dataIndex].c.costo)}  ·  ${pct(G_[q.dataIndex].c.costo / total)}` } : { show: false },
        animationDelay: j => j * 35 + i * 60 }));
      const op = {
        animation: true, animationDuration: 900, animationEasing: "cubicOut", animationDurationUpdate: 700, animationEasingUpdate: "cubicInOut",
        textStyle: { fontFamily: getComputedStyle(document.body).fontFamily },
        grid: { left: 8, right: st.modo === "pct" ? 24 : 135, top: 8, bottom: 40, containLabel: true },
        legend: { bottom: 0, icon: "roundRect", itemWidth: 12, itemHeight: 12, textStyle: { color: UI.col("--text-2"), fontSize: 12 } },
        tooltip: { trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(99,102,241,.07)" } }, backgroundColor: UI.col("--surface"), borderColor: UI.col("--line-2"), padding: 12,
          extraCssText: "box-shadow:0 12px 32px rgba(0,0,0,.16);border-radius:12px;min-width:300px", textStyle: { color: UI.col("--text"), fontSize: 12 },
          formatter: ps => { const g = G_[ps[0].dataIndex], c = g.c;
            return `<div style="font-weight:700;font-size:13px">${esc(g.n)}</div><div style="color:${UI.col("--text-2")};margin-bottom:8px">${esc(g.sub || "")}</div>`
              + `<div style="display:flex;height:10px;border-radius:5px;overflow:hidden;gap:2px;margin-bottom:8px">${vis.map(([key, , c1, c2]) => `<i style="flex:${Math.max(c[key], 0)};background:linear-gradient(90deg,${c1},${c2})"></i>`).join("")}</div>`
              + vis.map(([key, t, c1]) => `<div style="display:flex;justify-content:space-between;gap:14px"><span><i style="display:inline-block;width:9px;height:9px;border-radius:3px;background:${c1};margin-right:6px"></i>${t}</span><span><b>${Mn(c[key])}</b> <span style="color:${UI.col("--muted")}">${pct(c[key] / (c.costo || 1))}</span></span></div>`).join("")
              + `<div style="display:flex;justify-content:space-between;border-top:1px solid ${UI.col("--line")};margin-top:6px;padding-top:6px"><b>Costo para DESAB</b><b>${Mn(c.costo)}</b></div>`
              + `<div style="color:${UI.col("--muted")};margin-top:4px">${g.persona ? "Tocá para abrir la ficha" : `${g.ps.length} personas · tocá para ver cada una`}</div>`; } },
        xAxis: { type: "value", max: st.modo === "pct" ? 1 : (v => v.max), axisLabel: { show: st.modo === "pct", color: UI.col("--text-2"), formatter: v => f.P(v, 0) }, splitLine: { show: st.modo === "pct", lineStyle: { color: UI.col("--line"), type: [3, 3] } } },
        yAxis: { type: "category", data: cats, inverse: true, axisTick: { show: false }, axisLine: { show: false },
          axisLabel: { color: UI.col("--text"), fontSize: 12, fontWeight: 550, width: 230, overflow: "truncate", formatter: (v, i) => v } },
        series };
      const ch = UI.montar(gdiv, op);
      if (!ch) return;
      ch.off("click"); ch.on("click", q => { const g = G_[q.dataIndex]; if (!g) return; if (g.persona) return ficha(g.persona.id); st.abierto = g.key; pintar(); });
      ch.getZr().off("click"); ch.getZr().on("click", e => { if (e.target) return; const pt = [e.offsetX, e.offsetY]; if (!ch.containPixel("grid", pt)) return;
        const j = ch.convertFromPixel({ seriesIndex: 0 }, pt)[1]; const g = G_[j]; if (!g) return; if (g.persona) return ficha(g.persona.id); st.abierto = g.key; pintar(); });
      ch.resize();
    }
    pintar();
  }

  // ================================================================ REMUNERACIONES Y COSTO LABORAL
  UI.vista({ id: "org-remuneraciones", grupo: "Organización", modulo: "remuneraciones", titulo: "Remuneraciones y costo laboral", sub: "Lo que percibe cada persona por todo concepto y lo que le cuesta a DESAB, con subtotales por dirección, departamento y sector", icono: "caja", filtros: [], chip: ["no", "confidencial"],
    render: async root => {
      const st_ = UI.ctx.datos.rem || (UI.ctx.datos.rem = { mon: "ars", per: "mes", mes: null, abiertos: {} });
      const R = await dato("/api/remuneraciones/informe" + (st_.mes ? "?mes=" + st_.mes : ""));
      const tc = R.tc || 1, fx = x => st_.mon === "usd" ? x / tc : x;
      const Mn = x => st_.mon === "usd" ? f.N(x, 0) : (Math.abs(x) >= 1e6 ? f.N(x / 1e6, 2) + " M" : f.N(x, 0));
      // anual: 13 sueldos (el SAC ya está adentro), plus vacacional, honorarios y beneficios por 12
      const k = (x, c) => st_.per !== "anual" ? x[c] : ({ costo_total: x.costo_anual, percibe_total: x.neto * 13 + (x.hon_dir + x.beneficios) * 12, prov_sac: 0, prov_vac: x.prov_vac * 12,
        hon_dir: x.hon_dir * 12, beneficios: x.beneficios * 12 })[c] ?? x[c] * 13;
      const S = (arr, c) => arr.reduce((a, x) => a + fx(k(x, c)), 0);
      const P = R.personas; const reales = R.reales;
      const top = el(`<div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:12px"></div>`);
      top.append(seg([["ars", "Pesos"], ["usd", "USD"]], st_.mon, v => { st_.mon = v; UI.rutear(); }), seg([["mes", "Mensual"], ["anual", "Anual (13 sueldos)"]], st_.per, v => { st_.per = v; UI.rutear(); }));
      if (R.meses.length > 1) top.append(UI.selectFiltro("Mes", R.meses.map(m => [m, f.mes(m)]), R.mes, v => { st_.mes = v; limpiar(); UI.rutear(); }));
      root.append(top);
      root.append(el(`<div class="aviso ${reales ? "info" : ""}"><b>${reales ? `${reales} de ${P.length} personas con liquidación real` : "Montos estimados"}.</b> ${reales < P.length ? `El ERP no tiene legajos: el costo REAL de cada centro de costo de ${f.mes(R.mes)} (contabilidad) se reparte entre las personas del organigrama imputadas a ese centro según su nivel, con tope por persona. Lo que no se puede asignar queda abajo como «costo sin persona del organigrama». Neto y Ganancias se calculan con los parámetros legales. Cuando RRHH carga la liquidación del mes, cada persona pasa a real.` : ""} TC implícito ${f.N(tc, 0)} $/USD.</div>`));
      const bruto = S(P, "bruto"), neto = S(P, "neto"), per = S(P, "percibe_total"), costo = S(P, "costo_total"), contrib = S(P, "contribuciones");
      const sinp = R.conciliacion.reduce((a, c) => a + fx(c.sin_persona_costo) * (st_.per === "anual" ? 13 : 1), 0);
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Personas", v: n0(P.length), s: R.alcance === "total" ? "toda la organización" : "tu estructura" },
        { l: `Remuneración bruta ${st_.per === "anual" ? "anual" : "del mes"}`, v: Mn(bruto), s: st_.mon === "usd" ? "USD" : "pesos" },
        { l: "Neto que cobran", v: Mn(neto), s: `${pct(neto / bruto)} del bruto` },
        { l: "Perciben por todo concepto", v: Mn(per), s: "neto + honorarios de directorio + beneficios" },
        { l: "Costo laboral total DESAB", v: Mn(costo), s: `${pct(costo / bruto - 1)} sobre el bruto · cargas ${Mn(contrib)}`, tono: "neg" },
        ...(R.alcance === "total" ? [{ l: "Costo sin persona del organigrama", v: Mn(sinp), s: "en la contabilidad, no asignable a la nómina", tono: sinp > 0 ? "av" : "" }] : [])]));
      // ---- gráfico por dirección: lo que percibe la persona contra lo que cuesta
      const divs = [...new Set(P.map(x => x.division))];
      const g1 = grafDiv();
      const ex = el(`<div></div>`);
      root.append(card("Cómo se compone el costo de cada gerencia", "Cada barra es el costo laboral para DESAB, partido en lo que cobra la persona, lo que se retiene y lo que paga la empresa por encima. Pasá el mouse para el detalle; tocá una barra para ver a cada persona y una persona para abrir su ficha.", ex));
      root.append(card("Por dirección: lo que percibe la persona y lo que paga DESAB", "Apilado: neto que cobra + retenciones (aportes, sindicato, Ganancias) + cargas y provisiones = costo laboral. Tocá una barra para abrir la dirección.", g1));
      G.barras(g1, { cats: divs, apilado: true, unidad: st_.mon === "usd" ? "K" : "M", series: [
        { n: "Neto + honorarios + beneficios", d: divs.map(d => S(P.filter(x => x.division === d), "percibe_total")) },
        { n: "Aportes, sindicato y Ganancias", d: divs.map(d => P.filter(x => x.division === d).reduce((a, x) => a + fx(k(x, "aportes") + k(x, "sindicato") + k(x, "ganancias")), 0)) },
        { n: "Contribuciones y provisiones", d: divs.map(d => P.filter(x => x.division === d).reduce((a, x) => a + fx(k(x, "costo_total") - k(x, "percibe_total") - k(x, "aportes") - k(x, "sindicato") - k(x, "ganancias")), 0)) }],
        nota: j => `${P.filter(x => x.division === divs[j]).length} personas`, alClic: j => { st_.abiertos["D:" + divs[j]] = 1; pintarT(); tw.scrollIntoView({ behavior: "smooth" }); } });
      explorador(ex, P, divs, { fx, k, Mn, tc, per: st_.per, mon: st_.mon, total: costo });
      // ---- tabla jerárquica con subtotales y drill
      const cols = [["personas", "Personas"], ["bruto", "Bruto"], ["no_rem", "No rem."], ["ret", "Aportes y sind."], ["ganancias", "Ganancias"], ["neto", "Neto"], ["otros", "Hon. y benef."], ["percibe_total", "Percibe total"], ["contribuciones", "Contribuciones"], ["prov", "SAC y vac."], ["costo_total", "Costo DESAB"], ["pct", "% del costo"]];
      const agg = arr => ({ personas: arr.length, bruto: S(arr, "bruto"), no_rem: S(arr, "no_rem"), ret: S(arr, "aportes") + S(arr, "sindicato"), ganancias: S(arr, "ganancias"), neto: S(arr, "neto"), otros: S(arr, "hon_dir") + S(arr, "beneficios"),
        percibe_total: S(arr, "percibe_total"), contribuciones: S(arr, "contribuciones"), prov: S(arr, "prov_sac") + S(arr, "prov_vac"), costo_total: S(arr, "costo_total") });
      const tw = el(`<div></div>`);
      const tarj = card("Detalle por dirección, departamento, sector y persona", "Tocá una fila para abrir o cerrar; tocá una persona para ver su ficha. Subtotales en cada nivel.", tw,
        { acc: `<button class="btn chico" id="abr">Abrir todo</button><button class="btn chico" id="cer">Cerrar</button><button class="btn chico" id="csv">CSV</button>` });
      root.append(tarj);
      const filasT = () => {
        const out = []; const tot = agg(P);
        divs.forEach(d => { const a = P.filter(x => x.division === d); out.push({ tipo: 0, key: "D:" + d, n: d, ...agg(a) });
          if (!st_.abiertos["D:" + d]) return;
          [...new Set(a.map(x => x.departamento))].forEach(dep => { const b = a.filter(x => x.departamento === dep); out.push({ tipo: 1, key: "P:" + d + dep, n: dep, ...agg(b) });
            if (!st_.abiertos["P:" + d + dep]) return;
            const secs = [...new Set(b.map(x => x.sector))];
            secs.forEach(s => { const c = b.filter(x => x.sector === s);
              if (secs.length > 1) out.push({ tipo: 2, key: "S:" + d + dep + s, n: s, ...agg(c) });
              if (secs.length > 1 && !st_.abiertos["S:" + d + dep + s]) return;
              c.slice().sort((x, y) => y.costo_total - x.costo_total).forEach(x => out.push({ tipo: 3, id: x.id, n: x.nombre, sub: x.puesto, fuente: x.fuente, ftxt: x.fuente_txt, ...agg([x]) })); }); }); });
        out.push({ tipo: -1, n: "Total", ...tot }); out.forEach(r => r.pct = r.costo_total / (tot.costo_total || 1)); return out;
      };
      const pintarT = () => {
        const fs = filasT();
        const h = `<div class="tw og-tree" style="max-height:720px"><table class="t"><thead><tr><th>Dirección › departamento › sector › persona</th>${cols.map(c => `<th>${c[1]}</th>`).join("")}</tr></thead><tbody>${fs.map((r, i) => {
          const pad = [0, 14, 28, 42][Math.max(0, r.tipo)] || 0, ab = r.key && st_.abiertos[r.key];
          const nom = r.tipo === 3 ? `<span style="padding-left:${pad}px">${esc(r.n)} <span class="mut">· ${esc(r.sub)}</span> ${r.fuente === "real" ? '<span class="chip ok">real</span>' : r.fuente === "estimado" ? `<span class="chip neu" title="${esc(r.ftxt)}">est.</span>` : `<span class="chip av" title="${esc(r.ftxt)}">sin dato</span>`}</span>`
            : `<span style="padding-left:${pad}px">${r.tipo >= 0 ? `<span class="tg">${ab ? "▾" : "▸"}</span>` : ""}${esc(r.n)}</span>`;
          return `<tr class="${r.tipo === -1 ? "tot" : r.tipo === 0 ? "sec clic" : "clic"}" data-i="${i}"><td>${nom}</td>${cols.map(([c]) => `<td>${c === "personas" ? n0(r[c]) : c === "pct" ? pct(r[c]) : Mn(r[c])}</td>`).join("")}</tr>`; }).join("")}</tbody></table></div>`;
        tw.innerHTML = h;
        tw.querySelectorAll("tr.clic").forEach(tr => tr.onclick = () => { const r = fs[+tr.dataset.i]; if (r.tipo === 3) return ficha(r.id); st_.abiertos[r.key] = !st_.abiertos[r.key]; pintarT(); });
      };
      tarj.querySelector("#abr").onclick = () => { P.forEach(x => { st_.abiertos["D:" + x.division] = 1; st_.abiertos["P:" + x.division + x.departamento] = 1; st_.abiertos["S:" + x.division + x.departamento + x.sector] = 1; }); pintarT(); };
      tarj.querySelector("#cer").onclick = () => { st_.abiertos = {}; pintarT(); };
      tarj.querySelector("#csv").onclick = () => {
        const cab = ["Dirección", "Departamento", "Sector", "Persona", "Puesto", "Nivel", "Convenio", "Centro de costo", "Fuente", "Bruto", "No remunerativo", "Aportes", "Sindicato", "Ganancias", "Neto", "Honorarios directorio", "Beneficios", "Percibe total", "Contribuciones", "Provisión SAC", "Provisión vacaciones", "Costo mensual DESAB", "Costo anual DESAB"];
        const L = [cab.join(";")].concat(P.map(x => [x.division, x.departamento, x.sector, x.nombre, x.puesto, x.nivel, x.convenio, x.centro_nombre, x.fuente, ...["bruto", "no_rem", "aportes", "sindicato", "ganancias", "neto", "hon_dir", "beneficios", "percibe_total", "contribuciones", "prov_sac", "prov_vac", "costo_total", "costo_anual"].map(c => f.N(fx(x[c]), 0))].map(v => `"${String(v ?? "").replace(/"/g, '""')}"`).join(";")));
        const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["﻿" + L.join("\n")], { type: "text/csv" })); a.download = `remuneraciones_${R.mes}_${st_.mon}.csv`; a.click();
      };
      pintarT();
      // ---- conciliación contra la contabilidad (sólo Dirección y RRHH)
      if (R.conciliacion.length) {
        const C = R.conciliacion.slice().sort((a, b) => b.sueldos - a.sueldos);
        root.append(card(`Conciliación con la contabilidad de ${f.mes(R.mes)}`, `Sueldos y contribuciones de cada centro de costo (ERP) contra lo asignado a las personas del organigrama. Total contable ${Mn(fx(R.total_contable_ars))}. «Puestos equivalentes» = sueldos ÷ sueldo de referencia (${Mn(fx(R.sueldo_ref))}). Tocá un centro para ver sus cuentas.`,
          tabla([{ t: "Centro de costo", k: "nombre" }, { t: "Entidad", k: "entidad" }, { t: "Personas", k: "personas", fmt: n0 }, { t: "Puestos equiv.", k: "puestos_equiv", fmt: n1 }, { t: "Sueldos", k: "sueldos", fmt: x => Mn(fx(x)) }, { t: "Contribuciones", k: "contribuciones", fmt: x => Mn(fx(x)) },
            { t: "Tasa", k: "tasa_contrib", fmt: (x, r) => r.sueldos > 0 && (x > 0.35 || x < 0.15) ? `<span class="chip av" title="Fuera del rango esperable (20–30 %): revisar imputación">${pct(x)}</span>` : pct(x) }, { t: "Asignado a personas", k: "asignado", fmt: x => Mn(fx(x)) },
            { t: "Sin persona", k: "sin_persona", fmt: (x, r) => x > 0 ? `<b>${Mn(fx(x))}</b>` : r.personas && !r.sueldos ? '<span class="chip av">sin costo</span>' : "–" }], C,
            { alto: 520, clic: c => { const v = ventana("min(980px,94vw)"); v.innerHTML = `<h3 style="margin:0 40px 6px 0">${esc(c.nombre)}</h3><p class="t2">${c.personas} personas del organigrama · entidad ${esc(c.entidad)}</p>`;
              v.append(tabla([{ t: "Cuenta", k: "cta" }, { t: "Descripción", k: "des", x: 1 }, { t: "Concepto", k: "concepto" }, { t: "Pesos", k: "ars", fmt: n0 }, { t: "USD", k: "usd", fmt: n0 }], c.cuentas));
              const ps = P.filter(x => (x.centro || "(sin centro)") === c.centro); if (ps.length) v.append(card("Personas imputadas", "", tabla([{ t: "Persona", k: "nombre" }, { t: "Puesto", k: "puesto", x: 1 }, { t: "Bruto", k: "bruto", fmt: n0 }, { t: "Costo", k: "costo_total", fmt: n0 }, { t: "Fuente", k: "fuente" }], ps, { clic: x => ficha(x.id) }))); } })));
      }
      // ---- parámetros, importación y actualización
      if (R.edita) {
        const pr = el(`<div><div class="tw"><table class="t"><thead><tr><th>Parámetro</th><th>Valor</th></tr></thead><tbody>${Object.entries(R.params).map(([k, p]) => `<tr><td class="x">${esc(p.txt)}${p.editado ? ' <span class="chip av">editado</span>' : ""}</td><td><input class="n" style="width:130px" data-k="${k}" value="${p.u === "%" ? +(p.v * 100).toFixed(4) : p.v}"> ${p.u === "%" ? "%" : p.u}</td></tr>`).join("")}</tbody></table></div><button class="btn pri" style="margin-top:10px">Guardar parámetros</button></div>`);
        pr.querySelector("button").onclick = async () => { const o = {}; pr.querySelectorAll("[data-k]").forEach(i => { const p = R.params[i.dataset.k]; o[i.dataset.k] = i.value === "" ? null : (+String(i.value).replace(",", ".")) / (p.u === "%" ? 100 : 1); });
          try { await api("/api/remuneraciones/parametros", { method: "POST", body: { params: o } }); limpiar(); toast("Parámetros guardados."); UI.rutear(); } catch (e) { toast(e.message); } };
        const im = el(`<div><p class="t2" style="margin-top:0">Pegá desde Excel (o subí un CSV) la liquidación del mes con una fila por persona. Columnas: <b>nombre</b> (o legajo / CUIL), <b>bruto</b>, no remunerativo, aportes, sindicato, ganancias, neto, contribuciones, ART, otros costos. Se vincula por legajo o por nombre.</p>
          <div style="display:flex;gap:8px;align-items:center;margin-bottom:8px"><label class="t2">Período <input class="c" value="${R.mes}" id="per" style="width:110px"></label><input type="file" accept=".csv,.txt" id="arch"></div>
          <textarea id="txt" rows="6" style="width:100%" placeholder="nombre;bruto;aportes;sindicato;ganancias;neto;contribuciones"></textarea><button class="btn pri" style="margin-top:8px">Importar liquidación</button><div id="res"></div></div>`);
        im.querySelector("#arch").onchange = async e => { const fl = e.target.files[0]; if (fl) im.querySelector("#txt").value = await fl.text(); };
        im.querySelector("button").onclick = async () => { try { const r = await api("/api/remuneraciones/importar", { method: "POST", body: { periodo: im.querySelector("#per").value.trim(), texto: im.querySelector("#txt").value } });
          im.querySelector("#res").innerHTML = `<div class="aviso ${r.sin_identificar.length ? "" : "info"}" style="margin-top:8px">${r.cargadas} personas cargadas en ${esc(r.periodo)}.${r.sin_identificar.length ? " Sin identificar: " + esc(r.sin_identificar.join(", ")) : ""}</div>`; limpiar(); } catch (e) { toast(e.message); } };
        const ac = el(`<div><p class="t2" style="margin-top:0">Relee del ERP las cuentas de sueldos, contribuciones, honorarios de directores y prepaga de un mes (necesita la red de DESAB o la VPN).</p><input class="c" id="m" value="${R.mes}" style="width:110px"> <button class="btn">Leer del ERP</button></div>`);
        ac.querySelector("button").onclick = async e => { e.target.disabled = true; try { const r = await api("/api/remuneraciones/actualizar", { method: "POST", body: { mes: ac.querySelector("#m").value.trim() } }); toast(`${r.cuentas} cuentas de ${f.mes(r.mes)} leídas.`); st_.mes = r.mes; limpiar(); UI.rutear(); } catch (er) { toast(er.message); } e.target.disabled = false; };
        root.append(fila(card("Parámetros legales y de estimación", "Validar con el liquidador de sueldos: tope de aportes, escala y deducciones de Ganancias vigentes.", pr), card("Importar la liquidación real", "", im)));
        root.append(card("Costo contable de otro mes", "", ac));
      }
    } });

  // ================================================================ PRESUPUESTO INTEGRAL
  UI.vista({ id: "org-presupuesto", grupo: "Organización", modulo: "organizacion", titulo: "Presupuesto integral por responsable", sub: "Qué aporta cada uno, en qué semana, quién lo aprueba y cómo se integra en el presupuesto de la compañía", icono: "calendario", filtros: [],
    render: async root => {
      const D = await dato("/api/organizacion/presupuesto", true); const E = D.estados; const Q = D.paquetes; const V = D.version && !D.version.error ? D.version : null;
      const chipE = e => `<span class="chip ${e === "aprobado" ? "ok" : e === "observado" ? "no" : e === "enviado" ? "av" : "neu"}">${esc(E[e] || e)}</span>`;
      const ap = Q.filter(x => x.estado === "aprobado").length, env = Q.filter(x => x.estado === "enviado").length, obs = Q.filter(x => x.estado === "observado").length;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: `Paquetes del ciclo ${D.ciclo}`, v: n0(Q.length), s: `${new Set(Q.map(x => x.persona)).size} responsables` },
        { l: "Aprobados", v: pct(ap / (Q.length || 1)), s: `${ap} paquetes`, tono: ap === Q.length ? "pos" : "" },
        { l: "Para aprobar", v: n0(env), s: `${obs} observados` },
        { l: "Versión del presupuesto", v: V ? "EJ" + String(V.ej).slice(2) : "–", s: V ? `${esc(V.nombre)} · ${esc(V.estado)}` : "sin versión cargada" }]));
      // calendario con avance por semana
      const sem = el(`<div class="og-sem">${D.calendario.map(c => { const qs = Q.filter(x => x.semana === c.semana); const a = qs.filter(x => x.estado === "aprobado").length; return `<div class="s"><b>Semana ${c.semana}</b>${esc(c.que)}<div class="mut" style="margin-top:4px">${esc(c.quien)}</div><div class="og-bar"><i style="width:${qs.length ? Math.round(100 * a / qs.length) : 0}%"></i></div><div class="mut">${a}/${qs.length} aprobados</div></div>`; }).join("")}</div>`);
      root.append(card("Calendario del ciclo presupuestario", "Del lineamiento del Directorio a la aprobación final, en seis semanas.", sem));
      // mis paquetes
      const mios = Q.filter(x => x.es_mio), aprobar = Q.filter(x => !x.es_mio && x.puede_aprobar && x.estado === "enviado");
      if (mios.length || aprobar.length) {
        const c = el(`<div></div>`);
        [...mios, ...aprobar].forEach(x => c.append(paquete(x)));
        root.append(card(mios.length ? "Mis paquetes" : "Para aprobar", "Cargá los datos, guardá y enviá para aprobar. Tu jefe directo lo aprueba u observa.", c));
      }
      // vista integrada: dirección → departamento → responsable, con los números de la versión del presupuesto
      const ent = V ? V.entidades : {}; const CL = D.costo_laboral_usd_mes || {};
      const num = es => { let v = 0, m = 0, s = 0, d = 0, c = 0; es.forEach(e => { const x = ent[e] || {}; v += x.ventas || 0; m += x.margen || 0; s += x.sueldos || 0; d += x.dotacion || 0; c += CL[e] || 0; }); return { ventas: v, margen: m, sueldos: s, dot: d, cl: c }; };
      const divs = [...new Set(Q.map(x => x.division))]; const ab = UI.ctx.datos.pptoAb || (UI.ctx.datos.pptoAb = {});
      const tw = el(`<div></div>`);
      const pint = () => {
        const fs = [];
        divs.forEach(d => { const a = Q.filter(x => x.division === d); const es = [...new Set(a.flatMap(x => x.entidades))];
          fs.push({ t: 0, k: d, n: d, q: a, es });
          if (!ab[d]) return;
          [...new Set(a.map(x => x.departamento))].forEach(dep => { const b = a.filter(x => x.departamento === dep); const es2 = [...new Set(b.flatMap(x => x.entidades))];
            fs.push({ t: 1, k: d + dep, n: dep, q: b, es: es2 });
            if (!ab[d + dep]) return;
            b.slice().sort((x, y) => x.nivel - y.nivel || x.semana - y.semana).forEach(x => fs.push({ t: 2, n: x.nombre, sub: x.paquete_nombre, q: [x], es: x.entidades, x })); }); });
        tw.innerHTML = `<div class="tw og-tree" style="max-height:720px"><table class="t"><thead><tr><th>Dirección › departamento › responsable</th><th>Paquetes</th><th>Avance</th><th>Entidades</th><th>Venta ppto. USD</th><th>Margen ppto.</th><th>Sueldos ppto. año</th><th>Dotación ppto.</th>${Object.keys(CL).length ? "<th>Costo laboral real USD/mes</th>" : ""}<th>Estado</th></tr></thead><tbody>${fs.map((r, i) => {
          const n = num(r.es), a = r.q.filter(x => x.estado === "aprobado").length;
          return `<tr class="${r.t === 0 ? "sec clic" : "clic"}" data-i="${i}"><td><span style="padding-left:${r.t * 16}px">${r.t < 2 ? `<span class="tg">${ab[r.k] ? "▾" : "▸"}</span>` : ""}${esc(r.n)}${r.sub ? ` <span class="mut">· ${esc(r.sub)}</span>` : ""}</span></td><td>${r.q.length}</td><td>${pct(a / (r.q.length || 1))}</td><td class="x" style="min-width:140px">${esc(r.es.join(", ")) || "–"}</td><td>${f.usd(n.ventas)}</td><td>${f.usd(n.margen)}</td><td>${f.usd(n.sueldos)}</td><td>${n0(n.dot)}</td>${Object.keys(CL).length ? `<td>${f.N(n.cl, 0)}</td>` : ""}<td>${r.x ? chipE(r.x.estado) : ""}</td></tr>`; }).join("")}</tbody></table></div>`;
        tw.querySelectorAll("tr.clic").forEach(tr => tr.onclick = () => { const r = fs[+tr.dataset.i]; if (r.t === 2) { const v = ventana("min(980px,94vw)"); v.append(paquete(r.x, () => { v.cerrar(); limpiar(); UI.rutear(); })); return; } ab[r.k] = !ab[r.k]; pint(); });
      };
      root.append(card("Presupuesto integrado: de la compañía a cada responsable", `Cada fila suma las entidades del presupuesto que caen bajo esa estructura${V ? ` (versión «${esc(V.nombre)}»)` : ""}. Tocá para bajar hasta el paquete de cada responsable.${Object.keys(CL).length ? " El costo laboral real sale de Remuneraciones." : ""}`, tw));
      pint();
      root.append(card("Qué aporta cada puesto", "Definición de cada paquete: datos, unidad, fuente y dónde entra en el motor del presupuesto.",
        tabla([{ t: "Paquete", k: "nombre" }, { t: "Semana", k: "semana" }, { t: "Responsables", k: "r" }, { t: "Datos que aporta", k: "d", x: 1 }, { t: "Destino en el motor", k: "destino", x: 1 }],
          Object.entries(D.definiciones).map(([k, p]) => ({ ...p, r: Q.filter(x => x.paquete === k).length, d: p.datos.map(x => `${x.dato} (${x.unidad})`).join(" · ") })))));
      function paquete(x, alGuardar) {
        const def = D.definiciones[x.paquete]; const d = el(`<div class="regla" style="margin-bottom:10px"></div>`);
        d.innerHTML = `<div class="a">Semana ${x.semana} · ${esc(x.departamento)}</div><div class="r">${esc(x.paquete_nombre)} · ${esc(x.nombre)} ${chipE(x.estado)}</div><div class="p">Aprueba: ${esc(x.aprueba)} · Entidades: ${esc(x.entidades.join(", ") || "—")} · Entra en: ${esc(def.destino)}</div>
          <div class="tw" style="margin-top:8px"><table class="t"><thead><tr><th>Dato</th><th>Unidad</th><th>Fuente sugerida</th><th>Valor / supuesto</th></tr></thead><tbody>${def.datos.map((y, i) => `<tr><td class="x">${esc(y.dato)}</td><td>${esc(y.unidad)}</td><td>${esc(y.fuente)}</td><td><input class="c" style="width:240px" data-i="${i}" value="${esc((x.datos || {})[y.dato] || "")}" ${x.puede_cargar ? "" : "disabled"}></td></tr>`).join("")}</tbody></table></div>
          <textarea rows="2" style="width:100%;margin-top:8px" placeholder="Comentario, fundamento o observación" ${x.puede_cargar || x.puede_aprobar ? "" : "disabled"}>${esc(x.nota || "")}</textarea>
          <div class="q">${x.usuario ? `Último cambio: ${esc(x.usuario)} · ${esc((x.fecha || "").replace("T", " "))}` : "Sin cambios todavía"}</div><div style="display:flex;gap:6px;margin-top:8px;flex-wrap:wrap" class="bts"></div>`;
        const bts = d.querySelector(".bts");
        const guardar = async est => { const datos = {}; d.querySelectorAll("input[data-i]").forEach(i => datos[def.datos[+i.dataset.i].dato] = i.value.trim());
          try { await api("/api/organizacion/paquete", { method: "POST", body: { persona: x.persona, paquete: x.paquete, estado: est, nota: d.querySelector("textarea").value, datos } }); toast(`${E[est]}.`); if (alGuardar) alGuardar(); else { limpiar(); UI.rutear(); } } catch (e) { toast(e.message); } };
        if (x.puede_cargar) { const b1 = el(`<button class="btn chico">Guardar borrador</button>`); b1.onclick = () => guardar("en_carga"); const b2 = el(`<button class="btn chico pri">Enviar para aprobar</button>`); b2.onclick = () => guardar("enviado"); bts.append(b1, b2); }
        if (x.puede_aprobar && !x.es_mio) { const b3 = el(`<button class="btn chico pri">Aprobar</button>`); b3.onclick = () => guardar("aprobado"); const b4 = el(`<button class="btn chico">Observar</button>`); b4.onclick = () => guardar("observado"); bts.append(b3, b4); }
        return d;
      }
    } });

  // ================================================================ FAL Y ESTRUCTURA (meta de costo laboral)
  const ACC_CHIP = { mantener: "neu", reforzar: "ok", reubicar: "av", centralizar: "av", no_reponer: "av", retiro_fal: "no" };
  const accTxt = { mantener: "Mantener", reforzar: "Reforzar", reubicar: "Reubicar", centralizar: "Centralizar", no_reponer: "No reponer", retiro_fal: "Retiro con FAL" };
  const M$ = x => x == null ? "–" : "$ " + f.N(x / 1e6, Math.abs(x) >= 1e8 ? 0 : 1) + " M";
  const antig = a => a == null ? "–" : (a < 1 ? f.N(a * 12, 0) + " meses" : f.N(a, 1) + " años");
  async function datoFal(nuevo) { return dato("/api/remuneraciones/fal", nuevo); }

  // ficha FAL de una persona: indemnización, cuándo entra en el FAL, simulador de fecha y decisión
  async function fichaFal(box, id, alCambiar) {
    const D = await datoFal(); const x = D.personas.find(p => p.id === id); if (!x) { box.innerHTML = '<span class="mut">Sin datos de remuneración para esta persona.</span>'; return; }
    const ed = D.edita; const disp = D.disponible;
    const tbl = i => `<table class="t"><tbody>
      <tr><td>Mejor remuneración mensual (a la fecha)</td><td>${M$(i.rem)}</td></tr>
      <tr><td>Antigüedad (art. 245): ${i.en_prueba ? "en período de prueba" : `${i.anios} ${i.anios === 1 ? "año" : "años"} computables`}${i.tope_aplicado ? " · con tope del convenio" : ""}</td><td>${M$(i.art245)}</td></tr>
      <tr><td>Preaviso (${i.en_prueba ? "15 días" : i.anios_enteros < 5 ? "1 mes" : "2 meses"}) + SAC</td><td>${M$(i.preaviso + i.sac_preaviso)}</td></tr>
      <tr><td>Integración del mes + SAC</td><td>${M$(i.integracion + i.sac_integracion)}</td></tr>
      <tr class="tot"><td>Lo que puede pagar el FAL</td><td>${M$(i.fal_cubre)}</td></tr>
      <tr><td class="mut">Liquidación final, no la cubre el FAL (vacaciones ${i.dias_vac} días y SAC proporcional)</td><td class="mut">${M$(i.liq_final)}</td></tr>
      <tr class="tot"><td>Total a pagar</td><td>${M$(i.total)}</td></tr>
      <tr><td class="mut">En sueldos de hoy · en USD al TC de ${f.mes(D.mes)}</td><td class="mut">${M$(i.total / i.deflactor)} · ${f.usd(i.total / i.deflactor / D.tc)}</td></tr></tbody></table>`;
    box.innerHTML = `<div class="bl">
      <div class="bx"><h4>Antigüedad y remuneración</h4>
        <div>Ingreso: <b>${f.fecha(x.alta)}</b> ${x.alta_supuesta ? '<span class="chip av">supuesto: falta la fecha real</span>' : ""} · ${antig(x.antig_anios)}</div>
        <div>Mejor remuneración: <b>${M$(x.rem)}</b> por mes ${x.rem_editada ? '<span class="chip ok">cargada por RRHH</span>' : `<span class="chip neu">${x.fuente === "real" ? "liquidación real" : "estimada por centro de costo"}</span>`}</div>
        ${ed ? `<div class="og-form" style="margin-top:8px"><label>Fecha de ingreso<input class="c" type="date" id="fa-alta" value="${x.alta_supuesta ? "" : x.alta}"></label><label>Mejor remuneración mensual ($)<input class="c" id="fa-rem" value="${x.rem_editada ? Math.round(x.rem) : ""}" placeholder="${Math.round(x.rem)}"></label></div><button class="btn chico" id="fa-g1" style="margin-top:6px">Guardar</button>` : ""}
        <h4 style="margin-top:12px">¿Entra en el FAL?</h4>
        <div>${x.fal.entra ? `<span class="chip ok">Sí, desde el ${f.fecha(x.fal.desde)}</span>` : `<span class="chip av">Desde el ${f.fecha(x.fal.desde)}</span>`}</div>
        <div class="mut" style="margin-top:4px">El fondo se puede usar después de 6 meses de aportes (${f.fecha(disp)}) y sólo para trabajadores registrados con 12 meses o más de antigüedad al egreso. DESAB no está obligada a usarlo; si no alcanza, completa con fondos propios.</div></div>
      <div class="bx"><h4>Indemnización hoy (egreso ${f.fecha(x.indem_hoy.egreso)})</h4>${tbl(x.indem_hoy)}</div>
      <div class="bx"><h4>Simular otra fecha de egreso</h4><input class="c" type="date" id="fa-eg" value="${x.fecha_egreso || x.indem_fal.egreso}"> <button class="btn chico" id="fa-sim">Calcular</button><div id="fa-res" style="margin-top:8px"></div></div>
      <div class="bx"><h4>Readecuación propuesta</h4><div><span class="chip ${ACC_CHIP[x.accion_propuesta]}">${accTxt[x.accion_propuesta]}</span> ${esc(x.porque)}</div>
        ${x.decidido ? `<div style="margin-top:6px">Decidido: <span class="chip ${ACC_CHIP[x.accion]}">${accTxt[x.accion]}</span> · ${esc(D.etapas_txt[x.etapa] || "sin etapa")}${x.fecha_egreso ? " · egreso " + f.fecha(x.fecha_egreso) : ""}${x.nota ? `<div class="mut">${esc(x.nota)}</div>` : ""}</div>` : ""}
        ${ed ? `<div class="og-form" style="margin-top:8px"><label>Acción<select class="c" id="fa-ac">${Object.entries(D.acciones_txt).map(([k, t]) => `<option value="${k}" ${k === x.accion ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></label>
          <label>Etapa<select class="c" id="fa-et"><option value="0">—</option>${Object.entries(D.etapas_txt).map(([k, t]) => `<option value="${k}" ${+k === x.etapa ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></label>
          <label>Fecha de egreso (retiro)<input class="c" type="date" id="fa-fe" value="${x.fecha_egreso || ""}"></label></div>
          <textarea id="fa-nt" rows="2" style="width:100%;margin-top:6px" placeholder="Fundamento (obligatorio para un retiro con el FAL)">${esc(x.nota || "")}</textarea><button class="btn chico pri" id="fa-g2" style="margin-top:6px">Guardar decisión</button>` : ""}</div></div>`;
    const sim = async () => { const r = box.querySelector("#fa-res"); r.innerHTML = '<span class="mut">Calculando…</span>';
      try { const S = await api(`/api/remuneraciones/fal/simular?id=${encodeURIComponent(id)}&egreso=${box.querySelector("#fa-eg").value}`);
        r.innerHTML = `<div style="margin-bottom:6px">${S.fal.entra ? '<span class="chip ok">Entra en el FAL</span>' : `<span class="chip av">${esc(S.fal.motivo)}</span>`} · saldo proyectado del FAL a esa fecha <b>${M$(S.saldo_fal)}</b>${S.fal.entra ? ` · cubre ${f.P(Math.min(1, S.saldo_fal / S.indem.fal_cubre), 0)} si se usa sólo para esta persona` : ""}</div>${tbl(S.indem)}`; } catch (e) { r.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; } };
    box.querySelector("#fa-sim").onclick = sim; sim();
    const g1 = box.querySelector("#fa-g1"); if (g1) g1.onclick = async () => { try { const rem = box.querySelector("#fa-rem").value.replace(/\./g, "").replace(",", ".");
      await api("/api/remuneraciones/fal/persona", { method: "POST", body: { id, alta: box.querySelector("#fa-alta").value, mejor_rem: rem ? +rem : "" } }); toast("Guardado."); limpiar(); alCambiar && alCambiar(); } catch (e) { toast(e.message); } };
    const g2 = box.querySelector("#fa-g2"); if (g2) g2.onclick = async () => { try {
      await api("/api/remuneraciones/fal/persona", { method: "POST", body: { id, accion: box.querySelector("#fa-ac").value, etapa: +box.querySelector("#fa-et").value || "", fecha_egreso: box.querySelector("#fa-fe").value, nota: box.querySelector("#fa-nt").value } }); toast("Decisión guardada."); limpiar(); alCambiar && alCambiar(); } catch (e) { toast(e.message); } };
  }
  function ventanaFal(id, nombre, alCambiar) {
    const v = ventana("min(1100px,96vw)"); v.classList.add("og-ficha"); v.innerHTML = `<h3>${esc(nombre)}</h3><div class="sub">Indemnización, Fondo de Asistencia Laboral y readecuación</div><div id="fb"></div>`;
    fichaFal(v.querySelector("#fb"), id, () => { v.cerrar(); alCambiar && alCambiar(); });
  }

  UI.vista({ id: "org-fal", grupo: "Organización", modulo: "remuneraciones", titulo: "FAL y estructura", sub: "Indemnización de cada persona, cuándo entra en el Fondo de Asistencia Laboral, límite de costo laboral por sector y plan por etapas hacia la meta", icono: "regla", filtros: [], chip: ["no", "confidencial"],
    render: async root => {
      const D = await datoFal(true); const T = D.totales; const P = D.params; const meta = P.meta.v; const baseV = P.base.v === "venta";
      const st_ = UI.ctx.datos.fal || (UI.ctx.datos.fal = { sec: null, q: "" });
      const E = D.etapas; const e3 = E[E.length - 1];
      root.append(el(`<div class="aviso ${T.ratio_margen > meta * 1.5 ? "" : "info"}"><b>Hoy el costo laboral es ${f.P(baseV ? T.ratio_venta : T.ratio_margen)} ${baseV ? "de la venta" : "del margen bruto"}; la meta es ${f.P(meta, 0)}.</b>
        Con el plan propuesto (sin despidos: centralizar, reubicar, no reponer y las tres palancas de margen de «Causas y soluciones») llega a <b>${f.P(e3.ratio)}</b> al cierre de la etapa 3.
        ${e3.ratio > meta ? ` Para el ${f.P(meta, 0)} faltan <b>${f.usd(e3.brecha_usd)} USD por año</b>: ${baseV ? "" : `con la estructura protegida, el margen bruto tendría que llegar a <b>${f.usd(e3.margen_necesario)}</b> (hoy ${f.usd(T.margen)})`}. Recortar esa diferencia en personas resentiría el servicio: la meta se alcanza sobre todo por margen, y la estructura acompaña con el límite por sector.` : ""}
        ${T.altas_faltantes ? `<br><span class="chip av">${T.altas_faltantes} de ${T.personas} personas sin fecha de ingreso</span> se calculan con ${P.antig_supuesta.v} años supuestos hasta que RRHH las cargue (abajo, «Cargar fechas de ingreso»).` : ""}
        ${D.reales < T.personas ? ` Las remuneraciones de ${T.personas - D.reales} personas son estimadas por centro de costo (${f.mes(D.mes)}).` : ""}</div>`));
      root.insertAdjacentHTML("beforeend", kpis([
        { l: `Costo laboral ÷ ${baseV ? "venta" : "margen bruto"}`, v: f.P(baseV ? T.ratio_venta : T.ratio_margen), s: `${f.usd(T.costo_usd)} USD/año sobre ${f.usd(baseV ? T.ventas : T.margen)} · meta ${f.P(meta, 0)}`, tono: "neg" },
        { l: "Costo laboral máximo con la meta", v: f.usd(T.limite_cia), s: `exceso hoy ${f.usd(T.costo_usd - T.limite_cia)} USD/año` },
        { l: "Con el plan (etapa 3)", v: f.P(e3.ratio), s: `ahorro ${f.usd(e3.ahorro)} + margen ${f.usd(e3.palancas)} USD/año`, tono: e3.ratio <= meta ? "pos" : "av" },
        { l: "Indemnizaciones si todos se fueran hoy", v: f.usd(T.pasivo_indem_hoy_usd), s: `USD · ${M$(T.pasivo_indem_hoy_ars)} · pasivo contingente` },
        { l: "Aporte mensual al FAL", v: M$(T.aporte_mes), s: `${f.P(P.alicuota.v)} de la masa SIPA · sale del F.931, no es costo nuevo` },
        { l: `FAL disponible desde ${f.fecha(D.disponible)}`, v: M$(T.saldo_disponible), s: `a 12 meses ${M$(T.saldo_12m)} · cubre ${f.P(T.cobertura_disponible)} del pasivo elegible` }]));
      // ---------------- organigrama por sector con indemnización
      const secs = D.sectores.filter(s => !s.madre || s.personas);
      const porEnt = {}; D.personas.forEach(x => (porEnt[x.entidad] = porEnt[x.entidad] || []).push(x));
      const barra = el(`<div class="og-xb"><input class="c" placeholder="Buscar persona, puesto o sector…" style="min-width:280px" value="${esc(st_.q)}"><div class="og-xc"></div></div>`);
      barra.querySelector(".og-xc").append(seg([["todos", "Todos"], ["fal", "Entran al FAL"], ["cambio", "Con readecuación"], ["exceso", "Sectores que pasan el límite"]], st_.filtro || "todos", v => { st_.filtro = v; pintar(); }));
      const grid = el(`<div class="og-grid" style="padding:0"></div>`);
      const pintar = () => {
        grid.innerHTML = ""; const qq = (st_.q || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
        const ok = x => (!qq || [x.nombre, x.puesto, x.entidad, x.sector].join(" ").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().includes(qq))
          && (st_.filtro !== "fal" || x.fal.entra) && (st_.filtro !== "cambio" || x.accion !== "mantener");
        secs.slice().sort((a, b) => (b.exceso_usd || 0) - (a.exceso_usd || 0)).forEach(s => {
          const ps = (porEnt[s.entidad] || []).filter(ok); if (!ps.length || (st_.filtro === "exceso" && !((s.exceso_usd ?? 0) > 0))) return;
          const lim = s.madre ? (D.sectores.find(y => y.entidad === s.madre) || s) : s; const uso = lim.limite_usd ? lim.costo_usd / lim.limite_usd : null;
          const b = el(`<div class="og-ger"><div class="h" style="justify-content:space-between"><div><b>${esc(s.entidad)}</b>${s.madre ? ` <span class="mut">(dentro de ${esc(s.madre)})</span>` : ""}<div class="mut" style="font-size:11.5px">${s.personas} personas · ${f.usd(s.costo_usd)} USD/año${s.venta_por_empleado ? ` · venta/empleado ${f.usd(s.venta_por_empleado)}` : ""}</div></div>
            ${uso != null ? `<span class="chip ${uso > 1 ? "no" : "ok"}" title="Costo laboral contra el límite del sector">${f.P(uso, 0)} del límite</span>` : ""}</div>
            ${uso != null ? `<div class="og-bar"><i style="width:${Math.min(100, Math.round(100 / Math.max(1, uso)))}%;background:var(--s3)"></i></div>` : ""}<div class="ps" style="margin-top:6px"></div></div>`);
          const L = b.querySelector(".ps");
          ps.sort((a, c) => a.nivel - c.nivel || a.nombre.localeCompare(c.nombre, "es")).forEach(x => {
            const r = el(`<div class="og-p">${av(x)}<div style="flex:1"><div class="nm">${esc(x.nombre)}</div><div class="pu">${esc(x.puesto)} · ${antig(x.antig_anios)}${x.alta_supuesta ? "*" : ""}</div></div>
              <div style="text-align:right;font-size:11.5px"><div><b>${M$(x.indem_hoy.total)}</b></div><div>${x.fal.entra ? '<span class="chip ok">FAL</span>' : '<span class="chip neu">FAL ' + f.fecha(x.fal.desde).slice(3) + "</span>"} ${x.accion !== "mantener" ? `<span class="chip ${ACC_CHIP[x.accion]}">${accTxt[x.accion]}</span>` : ""}</div></div></div>`);
            r.onclick = () => ventanaFal(x.id, x.nombre, () => UI.rutear()); L.append(r);
          });
          grid.append(b);
        });
        if (!grid.children.length) grid.innerHTML = '<div class="vacio">No hay coincidencias.</div>';
      };
      let tq; barra.querySelector("input").oninput = e => { clearTimeout(tq); tq = setTimeout(() => { st_.q = e.target.value; pintar(); }, 180); };
      const cOrg = el(`<div></div>`); cOrg.append(barra, grid);
      root.append(card("Organigrama por sector: indemnización y FAL de cada persona", `Tocá una persona para ver el cálculo (antigüedad, preaviso, integración y liquidación final), simular otra fecha de egreso y registrar la decisión. El monto es lo que costaría un despido sin causa a fin de este mes. * antigüedad supuesta.`, cOrg));
      pintar();
      // ---------------- límite por sector
      const sv = D.sectores.filter(s => !s.madre);
      const g1 = grafDiv();
      root.append(card(`Límite de costo laboral por sector`, `Unidades con margen propio (plazas, combustibles y granos): límite = ${f.P(P.meta_directa.v, 0)} de su ${baseV ? "venta" : "margen bruto"}. Servicios centrales: lo que queda de la meta de la compañía (${f.usd(T.limite_cia)}) repartido según su costo actual. Una incorporación en un sector que pasa su límite queda frenada hasta que la Dirección la autorice con fundamento.`, g1));
      const ord = sv.slice().sort((a, b) => b.costo_usd - a.costo_usd);
      G.barras(g1, { cats: ord.map(s => s.entidad), unidad: "K", series: [{ n: "Costo laboral USD/año", d: ord.map(s => s.costo_usd), colores: ord.map(s => s.costo_usd > s.limite_usd ? UI.col("--s8") : UI.col("--s3")) }],
        ref: { n: "Límite", d: ord.map(s => s.limite_usd), brecha: ["Dentro del límite por", "Pasa el límite por"] }, nota: j => { const s = ord[j]; return `${s.personas} personas${s.venta_por_empleado ? ` · venta por empleado ${f.usd(s.venta_por_empleado)} USD · mínima para el límite ${f.usd(s.venta_min_por_empleado)}` : ""}${s.dotacion_max != null ? ` · dotación máxima con el costo medio actual ${f.N(s.dotacion_max, 1)}` : ""}`; },
        alClic: j => { st_.q = ord[j].entidad; UI.rutear(); } });
      root.append(card("Venta, margen y costo por empleado de cada sector", "Venta mínima por empleado: la que hace falta, con el margen y el costo medio actuales del sector, para quedar dentro del límite. Dotación máxima: cuántas personas entran en el límite con el costo medio actual.",
        tabla([{ t: "Sector", k: "entidad" }, { t: "Tipo", k: "tipo", fmt: v => v === "unidad" ? "Con margen" : "Central" }, { t: "Personas", k: "personas" }, { t: "Costo laboral USD", k: "costo_usd", fmt: f.usd },
          { t: "Venta USD", k: "ventas", fmt: f.usd }, { t: "Margen bruto USD", k: "margen", fmt: f.usd }, { t: "Venta / empleado", k: "venta_por_empleado", fmt: f.usd }, { t: "Margen / empleado", k: "margen_por_empleado", fmt: f.usd },
          { t: `Costo ÷ ${baseV ? "venta" : "margen"}`, k: "ratio", fmt: v => v == null ? "–" : f.P(v) }, { t: "Límite USD", k: "limite_usd", fmt: f.usd }, { t: "Exceso USD", k: "exceso_usd", fmt: v => v > 0 ? `<span class="neg">${f.usd(v)}</span>` : `<span class="pos">${f.usd(v)}</span>` },
          { t: "Venta mínima / empleado", k: "venta_min_por_empleado", fmt: f.usd }, { t: "Dotación máxima", k: "dotacion_max", fmt: n1 }], ord, { clic: s => { st_.q = s.entidad; UI.rutear(); } })));
      // ---------------- plan por etapas
      const g2 = grafDiv();
      root.append(card("Plan progresivo hacia la meta", `Costo laboral ÷ ${baseV ? "venta" : "margen bruto"} en cada etapa. Ahorro: el costo que liberan las acciones por persona de esa etapa o anteriores (centralizar ${f.P(P.ahorro_centralizar.v, 0)}, reubicar ${f.P(P.ahorro_reubicar.v, 0)}, no reponer y retiro 100 %). Margen: palancas de «Causas y soluciones».`, g2));
      G.barras(g2, { cats: E.map(e => e.nombre), unidad: "%", series: [{ n: "Costo laboral ÷ base", d: E.map(e => e.ratio) }], ref: { n: `Meta ${f.P(meta, 0)}`, d: E.map(() => meta) },
        nota: j => { const e = E[j]; return `Costo ${f.usd(e.costo_usd)} · margen ${f.usd(e.margen)} · ahorro acumulado ${f.usd(e.ahorro)} · palancas ${f.usd(e.palancas)} · ${e.personas_afectadas} personas con readecuación · faltan ${f.usd(e.brecha_usd)} USD/año para la meta`; } });
      root.append(card("Etapas", "", tabla([{ t: "Etapa", k: "nombre", x: 1 }, { t: "Costo laboral USD", k: "costo_usd", fmt: f.usd }, { t: "Margen bruto USD", k: "margen", fmt: f.usd }, { t: "Ratio", k: "ratio", fmt: v => f.P(v) },
        { t: "Ahorro acumulado", k: "ahorro", fmt: f.usd }, { t: "Palancas de margen", k: "palancas", fmt: f.usd }, { t: "Personas", k: "personas_afectadas" }, { t: "Costo máximo con la meta", k: "costo_max_meta", fmt: f.usd },
        { t: "Faltante USD/año", k: "brecha_usd", fmt: f.usd }, ...(baseV ? [] : [{ t: "Margen necesario", k: "margen_necesario", fmt: f.usd }])], E)));
      // ---------------- quién y cómo
      const cam = D.personas.filter(x => x.accion !== "mantener").sort((a, b) => (a.etapa || 9) - (b.etapa || 9) || a.entidad.localeCompare(b.entidad, "es"));
      root.append(fila(card("Readecuación por tipo de acción", "Ninguna acción propuesta es un despido: los retiros con el FAL los decide la Dirección persona por persona, con fundamento.",
        tabla([{ t: "Acción", k: "txt", x: 1 }, { t: "Personas", k: "personas" }, { t: "Costo USD/año", k: "costo_usd", fmt: f.usd }, { t: "Ahorro USD/año", k: "ahorro_usd", fmt: f.usd }], D.acciones)),
        card("Quién y cuándo", "Tocá una persona para ver su indemnización y cambiar la decisión.",
          tabla([{ t: "Persona", k: "nombre" }, { t: "Puesto", k: "puesto", x: 1 }, { t: "Sector", k: "entidad" }, { t: "Acción", k: "accion", fmt: v => `<span class="chip ${ACC_CHIP[v]}">${accTxt[v]}</span>` },
            { t: "Etapa", k: "etapa", fmt: v => v || "–" }, { t: "Por qué", k: "porque", x: 1 }, { t: "Indemnización si se fuera al quedar disponible el FAL", k: "_i", fmt: (v, x) => M$(x.indem_fal.fal_cubre) }, { t: "FAL desde", k: "_f", fmt: (v, x) => f.fecha(x.fal.desde) }],
            cam, { clic: x => ventanaFal(x.id, x.nombre, () => UI.rutear()) }))));
      // ---------------- saldo del FAL
      const g3 = grafDiv(); const Y = D.proyeccion;
      root.append(card("Saldo del FAL", `Aporte de ${f.P(P.alicuota.v)} de la masa salarial (con SAC en junio y diciembre), rendimiento ${f.P(P.tna.v)} menos comisión ${f.P(P.comision.v)}, sueldos que suben ${f.P(P.ajuste_salarial.v)} por mes. Línea punteada: el mismo saldo en pesos de ${f.mes(D.mes)}. Disponible desde ${f.fecha(D.disponible)}.`, g3));
      G.lineas(g3, { x: Y.map(y => y.mes), xFmt: v => f.mes(v), xTip: v => f.mes(v), unidad: "M", hoy: Y.findIndex(y => y.disponible), hoyTxt: "disponible",
        series: [{ n: "Saldo (pesos corrientes)", d: Y.map(y => y.saldo), area: true }, { n: `Saldo en pesos de ${f.mes(D.mes)}`, d: Y.map(y => y.saldo_hoy), punteada: true }, { n: "Pagado con el FAL", d: Y.map(y => y.pagado) }],
        nota: j => `Acreditado ${M$(Y[j].acreditado)} · rendimiento ${M$(Y[j].rendimiento)}${Y[j].desab_completa ? ` · DESAB completa ${M$(Y[j].desab_completa)}` : ""}` });
      // ---------------- parámetros y carga de fechas
      if (D.edita) {
        const pr = el(`<div><div class="og-form">${Object.entries(P).map(([k, p]) => `<label title="${esc(p.txt)}">${esc(p.txt)}${p.editado ? " ✎" : ""}<input class="c" data-k="${k}" data-u="${p.u}" value="${p.u === "%" ? +(p.v * 100).toFixed(4) : esc(p.v)}"></label>`).join("")}</div><button class="btn pri" style="margin-top:8px">Guardar parámetros</button></div>`);
        pr.querySelector("button").onclick = async () => { const b = {}; pr.querySelectorAll("input").forEach(i => { const v = i.value.trim(); b[i.dataset.k] = v === "" ? null : i.dataset.u === "%" ? +v.replace(",", ".") / 100 : ["fecha", "mes", "texto"].includes(i.dataset.u) ? v : +v.replace(",", "."); });
          try { await api("/api/remuneraciones/fal/parametros", { method: "POST", body: { params: b } }); toast("Parámetros guardados."); limpiar(); UI.rutear(); } catch (e) { toast(e.message); } };
        const im = el(`<div><p class="t2" style="margin-top:0">Una línea por persona: <b>nombre o legajo; fecha de ingreso; mejor remuneración mensual (opcional)</b>. Sirve el export del sistema de sueldos o del F.931 pegado desde Excel.</p><input type="file" accept=".csv,.txt"><textarea rows="6" style="width:100%" placeholder="Antonela Tomera;15/03/2016;2950000"></textarea><button class="btn pri" style="margin-top:8px">Cargar fechas de ingreso</button><div class="res"></div></div>`);
        im.querySelector("input").onchange = async e => { const fl = e.target.files[0]; if (fl) im.querySelector("textarea").value = await fl.text(); };
        im.querySelector("button").onclick = async () => { try { const r = await api("/api/remuneraciones/fal/importar", { method: "POST", body: { texto: im.querySelector("textarea").value } });
          im.querySelector(".res").innerHTML = `<div class="aviso ${r.sin_identificar.length ? "" : "info"}" style="margin-top:8px">${r.cargadas} personas actualizadas.${r.sin_identificar.length ? " Sin identificar: " + esc(r.sin_identificar.join(", ")) : ""}</div>`; limpiar(); } catch (e) { toast(e.message); } };
        root.append(fila(card("Parámetros del FAL, la meta y el plan", "Validar con el asesor laboral y el contador: texto vigente de la Ley 27.802, topes de convenio y reglamentación de ARCA.", pr), card("Cargar fechas de ingreso y remuneraciones", "", im)));
      }
    } });

})();
