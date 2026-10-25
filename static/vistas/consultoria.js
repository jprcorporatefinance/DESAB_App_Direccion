/* Consultoría JPR: los entregables del proyecto por etapa y por tarea, con la conclusión aprobada de cada una.
   Cada carpeta se habilita por perfil (Dirección ve todo). */
"use strict";
(function () {
  const { api, el, card, esc, toast, pestanas } = UI;
  let sec = null, busca = "";
  const EST = { terminada: ["ok", "Terminada"], en_curso: ["av", "En curso"], bloqueada: ["no", "Bloqueada"], pendiente: ["neu", "Pendiente"] };
  const url = r => "/consultoria/archivo/" + r.split("/").map(encodeURIComponent).join("/");
  const ICO = { html: "Ver", htm: "Ver", pdf: "PDF", xlsx: "Excel", xlsm: "Excel", csv: "CSV", md: "Nota", txt: "Texto", json: "Datos", docx: "Word", pptx: "PowerPoint" };
  const boton = a => a.ext === "md" || a.ext === "txt"
    ? `<button class="btn chico" data-texto="${esc(a.ruta)}" title="${esc(a.nombre)}">${ICO[a.ext]}</button>`
    : `<a class="btn chico" style="text-decoration:none" href="${url(a.ruta)}" target="_blank" rel="noopener" title="${esc(a.nombre)} · ${a.kb} KB">${ICO[a.ext] || a.ext.toUpperCase()}</a>`;

  /* markdown mínimo para las conclusiones (títulos, listas, negritas, tablas simples) */
  function md(t) {
    let L = esc(t).split(/\r?\n/), h = "", lista = false, tabla = false;
    const meta = {}; while (L.length && /^[a-z_]+:/.test(L[0])) { const [k, ...v] = L.shift().split(":"); meta[k] = v.join(":").trim(); }
    if (Object.keys(meta).length) h += `<p style="margin:0 0 6px"><span class="chip ${meta.estado === "aprobada" || meta.estado === "validada" ? "ok" : "av"}">${meta.estado || "sin estado"}</span>${meta.validado_por ? ` · validó ${meta.validado_por}` : ""}${meta.fecha ? ` · ${meta.fecha}` : ""}</p>`;
    const inl = s => s.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\*(.+?)\*/g, "<i>$1</i>").replace(/`(.+?)`/g, "<code>$1</code>");
    for (const l of L) {
      if (/^\s*\|/.test(l)) { if (/^\s*\|[\s:-|]+\|\s*$/.test(l)) continue; if (!tabla) { h += '<div class="tw"><table class="t"><tbody>'; tabla = true; } h += "<tr>" + l.trim().replace(/^\||\|$/g, "").split("|").map(c => `<td style="white-space:normal">${inl(c.trim())}</td>`).join("") + "</tr>"; continue; }
      if (tabla) { h += "</tbody></table></div>"; tabla = false; }
      if (/^\s*[-*] /.test(l)) { if (!lista) { h += "<ul>"; lista = true; } h += `<li>${inl(l.replace(/^\s*[-*] /, ""))}</li>`; continue; }
      if (lista) { h += "</ul>"; lista = false; }
      const m = l.match(/^(#{1,4}) (.*)/);
      if (m) h += `<h${m[1].length + 2} style="margin:12px 0 4px">${inl(m[2])}</h${m[1].length + 2}>`;
      else if (l.trim()) h += `<p style="margin:6px 0">${inl(l)}</p>`;
    }
    return h + (lista ? "</ul>" : "") + (tabla ? "</tbody></table></div>" : "");
  }
  async function verTexto(ruta, destino) {
    try {
      const r = await fetch("/consultoria/api/texto?ruta=" + encodeURIComponent(ruta));
      if (!r.ok) throw new Error((await r.json()).error || "No se pudo abrir");
      const t = await r.text();
      destino.innerHTML = /\.md$/i.test(ruta) ? md(t) : `<pre style="white-space:pre-wrap;font-size:12.5px">${esc(t)}</pre>`;
      destino.hidden = false;
    } catch (e) { toast(e.message, 5000); }
  }
  const enlazarTextos = (c, destino) => c.querySelectorAll("[data-texto]").forEach(b => b.onclick = () => {
    const d = destino || b.closest("tr")?.nextElementSibling?.querySelector(".lectura") || c.querySelector(".lectura");
    if (d && !d.hidden && d.dataset.r === b.dataset.texto) { d.hidden = true; return; }
    if (d) { d.dataset.r = b.dataset.texto; verTexto(b.dataset.texto, d); }
  });
  const coincide = (...xs) => !busca || xs.join(" ").toLowerCase().includes(busca);

  function pintarSeccion(cuerpo, s, d) {
    const porRuta = Object.fromEntries(s.archivos.map(a => [a.ruta, a]));
    if (s.tareas) {
      const filas = s.tareas.filter(t => coincide(t.id, t.nombre, t.entregable, ...t.archivos)).map(t => {
        const arch = t.archivos.map(r => porRuta[r]).filter(Boolean);
        const grupos = {}; arch.forEach(a => (grupos[a.titulo] = grupos[a.titulo] || []).push(a));
        const docs = Object.entries(grupos).map(([tit, as]) => `<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:2px 0"><span style="min-width:220px">${esc(tit)}</span>${as.map(boton).join(" ")}</div>`).join("") || '<span class="mut">Sin archivo en la carpeta</span>';
        const e = EST[t.estado] || null;
        return `<tr><td style="white-space:nowrap"><b>${esc(t.id)}</b></td><td style="white-space:normal;min-width:200px;text-align:left"><b>${esc(t.nombre || "")}</b>${t.entregable ? `<br><span class="mut" style="font-size:12px">${esc(t.entregable)}</span>` : ""}${e ? `<br><span class="chip ${e[0]}">${e[1]}</span>` : ""}</td>
          <td style="white-space:normal;text-align:left">${docs}</td><td>${t.conclusion ? `<button class="btn chico" data-texto="${esc(t.conclusion)}">Conclusión</button>` : ""}</td></tr>
          <tr><td colspan="4" style="padding:0;border:0"><div class="lectura" hidden style="padding:10px 16px;background:var(--surface-2);border-radius:8px;margin:4px 0 10px"></div></td></tr>`;
      }).join("");
      const tareaIds = new Set(s.tareas.flatMap(t => t.archivos));
      const sueltos = s.archivos.filter(a => !tareaIds.has(a.ruta) && coincide(a.titulo, a.nombre));
      const c = card(esc(s.titulo), esc(s.bajada), `<div class="tw"><table class="t"><thead><tr><th style="text-align:left">Tarea</th><th style="text-align:left">Qué es</th><th style="text-align:left">Entregables</th><th></th></tr></thead><tbody>${filas || '<tr><td colspan="4">Nada coincide con la búsqueda.</td></tr>'}</tbody></table></div>`);
      cuerpo.append(c); enlazarTextos(c);
      if (sueltos.length) cuerpo.append(lista("Informes de la etapa", "Informes de cierre, reuniones y modelos que no llevan número de tarea.", sueltos));
    } else {
      const arch = s.archivos.filter(a => coincide(a.titulo, a.nombre, a.carpeta));
      const porCarpeta = {}; arch.forEach(a => (porCarpeta[a.carpeta] = porCarpeta[a.carpeta] || []).push(a));
      const claves = Object.keys(porCarpeta).sort();
      if (!claves.length) cuerpo.append(card(esc(s.titulo), esc(s.bajada), "Nada coincide con la búsqueda."));
      claves.forEach((k, i) => cuerpo.append(lista(i === 0 && !k ? esc(s.titulo) : esc(k ? k.replace(/_/g, " ").replace(/\//g, " › ") : s.titulo), i === 0 ? esc(s.bajada) : "", porCarpeta[k])));
    }
    if (d.puede_editar) cuerpo.append(panelVisibilidad(s, d));
  }
  function lista(titulo, nota, arch) {
    const grupos = {}; arch.forEach(a => (grupos[a.titulo] = grupos[a.titulo] || []).push(a));
    const c = card(titulo, nota, `<div class="tw"><table class="t"><tbody>${Object.entries(grupos).map(([t, as]) => `<tr><td style="white-space:normal;text-align:left">${esc(t)}</td><td style="white-space:nowrap;text-align:right">${as.map(boton).join(" ")}</td></tr>`).join("")}</tbody></table></div><div class="lectura" hidden style="padding:10px 16px;background:var(--surface-2);border-radius:8px;margin-top:10px"></div>`);
    enlazarTextos(c, c.querySelector(".lectura"));
    return c;
  }
  function panelVisibilidad(s, d) {
    const act = new Set(d.visibilidad[s.id] || []);
    const c = card("Quién ve esta carpeta", "Dirección la ve siempre. Marcá los otros perfiles que la pueden abrir (además tienen que tener el módulo «Consultoría JPR» en su perfil).",
      `<div style="display:flex;gap:14px;flex-wrap:wrap">${Object.entries(d.perfiles).filter(([k]) => k !== "DIR").map(([k, n]) => `<label style="display:flex;gap:6px;align-items:center;font-size:13px"><input type="checkbox" value="${esc(k)}" ${act.has(k) ? "checked" : ""}>${esc(n)} (${esc(k)})</label>`).join("")}</div>`,
      { acc: `<button class="btn chico pri" id="gv">Guardar</button>` });
    c.querySelector("#gv").onclick = async () => {
      const perfiles = [...c.querySelectorAll("input:checked")].map(i => i.value);
      try { await api("/consultoria/api/visibilidad", { method: "POST", body: { seccion: s.id, perfiles } }); d.visibilidad[s.id] = perfiles; toast("Guardado"); } catch (e) { toast(e.message, 6000); }
    };
    return c;
  }

  async function render(root) {
    const d = await api("/consultoria/api/catalogo");
    if (d.vacio || !d.secciones.length) {
      root.append(card("Todavía no hay entregables", "", d.vacio ? `La carpeta de la consultoría no está en el servidor (${esc(d.carpeta)}). Descomprimí <code>desab-consultoria-*.zip</code> en la carpeta <code>entregables</code> del servidor: ver LEEME_INSTALACION.md.` : "Tu perfil no tiene carpetas habilitadas. Pedíselo a la Dirección."));
      return;
    }
    if (!sec || !d.secciones.some(s => s.id === sec)) sec = d.secciones[0].id;
    const barra = el(`<div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:12px"></div>`);
    const bus = el(`<input class="c" type="search" placeholder="Buscar tarea o informe…" style="min-width:240px" value="${esc(busca)}">`);
    barra.append(bus);
    const cuerpo = el(`<div style="display:grid;gap:16px"></div>`);
    const pintar = () => { cuerpo.innerHTML = ""; pintarSeccion(cuerpo, d.secciones.find(s => s.id === sec), d); };
    let t; bus.oninput = () => { clearTimeout(t); t = setTimeout(() => { busca = bus.value.trim().toLowerCase(); pintar(); }, 200); };
    root.append(pestanas(d.secciones.map(s => [s.id, s.titulo]), sec, v => { sec = v; pintar(); }), barra, cuerpo);
    pintar();
  }
  UI.vista({ id: "consultoria", grupo: "Consultoría", modulo: "consultoria", titulo: "Entregables por etapa", icono: "libro",
    sub: "Lo que produjo JPR Consulting para DESAB: cada tarea con sus informes y su conclusión aprobada", render });
})();
