/* Usuarios y accesos: alta, cambio, baja y blanqueo de clave; perfiles por gerencia (qué módulos ve y edita cada uno);
   historial de ingresos y cambios. Sólo para quien tiene el permiso «usuarios» en C. */
"use strict";
(function () {
  const { api, el, card, esc, toast } = UI;
  const NIV = { C: "Ve y edita", L: "Sólo ve", "-": "No ve" };
  let tab = "usuarios";

  function selNivel(id, v, heredado) {
    return `<select data-mod="${id}" title="${heredado ? "Heredado del perfil: " + NIV[heredado] : ""}">` +
      `<option value="">${heredado ? "Como el perfil (" + NIV[heredado] + ")" : "—"}</option>` +
      Object.entries(NIV).map(([k, t]) => `<option value="${k}" ${v === k ? "selected" : ""}>${t}</option>`).join("") + `</select>`;
  }
  const chipNiv = v => `<span class="chip ${v === "C" ? "ok" : v === "L" ? "neu" : "no"}">${NIV[v] || "No ve"}</span>`;

  function mostrarClave(u, clave) {
    const c = card("Clave provisoria de " + esc(u), "Pasásela a la persona por un canal privado. Se muestra una sola vez: al entrar, el sistema le pide que elija una propia.",
      `<div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><code style="font-size:18px;padding:8px 12px;border:1px solid var(--line-2);border-radius:8px;user-select:all">${esc(clave)}</code><button class="btn chico" id="copiar">Copiar</button></div>`, { clase: "" });
    c.querySelector("#copiar").onclick = () => navigator.clipboard.writeText(clave).then(() => toast("Copiada"), () => toast("Seleccioná la clave y copiala a mano"));
    return c;
  }

  async function formulario(root, d, fila, alVolver) {
    const nuevo = !fila;
    const f = fila || { usuario: "", nombre: "", correo: "", perfil: "AYF", permisos_extra: {}, activo: 1, vence: "", nota: "", vendedor: null };
    const perf = d.perfiles;
    const c = card(nuevo ? "Nuevo usuario" : "Usuario " + esc(f.usuario),
      "El perfil define qué módulos ve y edita. Si a esta persona hay que darle algo distinto, cambiá ese módulo abajo; lo demás sigue el perfil.",
      `<form id="fu" style="display:grid;gap:14px;max-width:760px" novalidate>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px">
          <label style="display:grid;gap:4px">Usuario<input class="c" id="u_usuario" value="${esc(f.usuario)}" ${nuevo ? "" : "disabled"} placeholder="nombre.apellido" autocapitalize="none"></label>
          <label style="display:grid;gap:4px">Nombre y apellido<input class="c" id="u_nombre" value="${esc(f.nombre)}"></label>
          <label style="display:grid;gap:4px">Correo<input class="c" id="u_correo" type="email" value="${esc(f.correo || "")}"></label>
          <label style="display:grid;gap:4px">Perfil<select id="u_perfil">${Object.entries(perf).map(([k, p]) => `<option value="${k}" ${k === f.perfil ? "selected" : ""}>${esc(p.nombre)} (${k})</option>`).join("")}</select></label>
          <label style="display:grid;gap:4px" title="Sólo para vendedores: con el número cargado, Clientes y Cotizador le muestran únicamente su cartera">N.º de vendedor en el sistema<input class="c" id="u_vendedor" inputmode="numeric" value="${esc(f.vendedor || "")}" placeholder="Sólo vendedores (ej. 89)"></label>
          <label style="display:grid;gap:4px">Acceso hasta (opcional)<input class="c" id="u_vence" type="date" value="${esc(f.vence || "")}"></label>
          <label style="display:grid;gap:4px">Nota (quién lo aprobó)<input class="c" id="u_nota" value="${esc(f.nota || "")}" placeholder="Aprobado por Andrés el …"></label>
        </div>
        <div><b style="font-size:13px">Módulos</b><div id="mods" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:8px 18px;margin-top:8px"></div></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn pri" type="submit">${nuevo ? "Crear usuario" : "Guardar cambios"}</button><button class="btn" type="button" id="volver">Volver</button></div>
      </form>`);
    const pintarMods = () => {
      const pp = perf[c.querySelector("#u_perfil").value].permisos;
      c.querySelector("#mods").innerHTML = Object.entries(d.modulos).map(([m, t]) =>
        `<label style="display:flex;justify-content:space-between;gap:10px;align-items:center;font-size:13px"><span>${esc(t)}</span>${selNivel(m, f.permisos_extra[m] || "", pp[m])}</label>`).join("");
    };
    pintarMods();
    c.querySelector("#u_perfil").onchange = pintarMods;
    c.querySelector("#volver").onclick = alVolver;
    c.querySelector("#fu").onsubmit = async ev => {
      ev.preventDefault();
      const extra = {}; c.querySelectorAll("#mods select").forEach(s => { if (s.value) extra[s.dataset.mod] = s.value; });
      const body = { usuario: c.querySelector("#u_usuario").value, nombre: c.querySelector("#u_nombre").value, correo: c.querySelector("#u_correo").value,
        perfil: c.querySelector("#u_perfil").value, vendedor: c.querySelector("#u_vendedor").value || null, vence: c.querySelector("#u_vence").value || null, nota: c.querySelector("#u_nota").value,
        permisos_extra: extra, activo: !!f.activo };
      try {
        const r = await api("/api/usuarios", { method: "POST", body });
        root.innerHTML = "";
        if (r.clave_temporal) root.append(mostrarClave(r.usuario, r.clave_temporal));
        toast(nuevo ? "Usuario creado" : "Cambios guardados");
        await pintar(root, !r.clave_temporal);
      } catch (e) { toast(e.message, 6000); }
    };
    return c;
  }

  async function pintar(root, limpiar = true) {
    const d = await api("/api/usuarios");
    if (limpiar) root.innerHTML = "";
    root.append(UI.pestanas([["usuarios", "Usuarios"], ["perfiles", "Perfiles por gerencia"], ["historial", "Historial de accesos"]], tab, v => { tab = v; pintar(root); }));
    const cuerpo = el(`<div style="display:grid;gap:16px;margin-top:14px"></div>`); root.append(cuerpo);
    if (tab === "usuarios") {
      const act = d.usuarios.filter(u => u.activo).length;
      const c = card(`Usuarios (${act} activos)`, "Cada persona entra con su usuario y su clave. La baja corta el acceso en el momento; el historial se conserva.",
        "", { acc: `<button class="btn pri chico" id="nuevo">Nuevo usuario</button>` });
      const filas = d.usuarios.map(u => `<tr><td><b>${esc(u.usuario)}</b><br><span class="mut" style="font-size:12px">${esc(u.nombre || "")}</span></td>
        <td>${esc((d.perfiles[u.perfil] || {}).nombre || u.perfil)}${u.vendedor ? ` <span class="chip neu" title="Ve sólo su cartera">vendedor ${esc(u.vendedor)}</span>` : ""}${Object.keys(u.permisos_extra || {}).length ? ' <span class="chip av" title="Tiene módulos distintos de su perfil">ajustado</span>' : ""}</td>
        <td>${u.activo ? (u.vence && u.vence < new Date().toISOString().slice(0, 10) ? '<span class="chip no">vencido</span>' : '<span class="chip ok">activo</span>') : '<span class="chip no">baja</span>'}${u.debe_cambiar ? ' <span class="chip neu">clave provisoria</span>' : ""}</td>
        <td>${esc(String(u.ultimo_ingreso || "–").replace("T", " "))}</td><td>${esc(u.vence || "–")}</td>
        <td style="white-space:nowrap"><button class="btn chico" data-a="editar" data-u="${esc(u.usuario)}">Editar</button> <button class="btn chico" data-a="clave" data-u="${esc(u.usuario)}">Blanquear clave</button> <button class="btn chico" data-a="${u.activo ? "baja" : "alta"}" data-u="${esc(u.usuario)}">${u.activo ? "Dar de baja" : "Reactivar"}</button></td></tr>`).join("");
      c.querySelector(".cuerpo").innerHTML = `<div class="tw"><table class="t"><thead><tr><th>Usuario</th><th>Perfil</th><th>Estado</th><th>Último ingreso</th><th>Acceso hasta</th><th></th></tr></thead><tbody>${filas || '<tr><td colspan="6">Todavía no hay usuarios.</td></tr>'}</tbody></table></div>`;
      cuerpo.append(c);
      c.querySelector("#nuevo").onclick = async () => { cuerpo.innerHTML = ""; cuerpo.append(await formulario(root, d, null, () => pintar(root))); };
      c.querySelectorAll("button[data-a]").forEach(b => b.onclick = async () => {
        const u = b.dataset.u, a = b.dataset.a;
        if (a === "editar") { cuerpo.innerHTML = ""; cuerpo.append(await formulario(root, d, d.usuarios.find(x => x.usuario === u), () => pintar(root))); return; }
        if (b.dataset.conf !== "1") { b.dataset.conf = "1"; b.textContent = "¿Confirmás?"; setTimeout(() => { b.dataset.conf = ""; pintar(root); }, 5000); return; }
        try {
          const r = await api(`/api/usuarios/${encodeURIComponent(u)}/${a}`, { method: "POST", body: {} });
          root.innerHTML = "";
          if (r.clave_temporal) root.append(mostrarClave(u, r.clave_temporal));
          toast(a === "clave" ? "Clave blanqueada" : a === "baja" ? "Usuario dado de baja" : "Usuario reactivado");
          await pintar(root, !r.clave_temporal);
        } catch (e) { toast(e.message, 6000); }
      });
    } else if (tab === "perfiles") {
      const mods = Object.entries(d.modulos);
      const c = card("Perfiles por gerencia", "Qué ve y qué edita cada perfil. Un cambio acá alcanza a todos los usuarios del perfil (salvo los módulos ajustados a mano). Lo aprueba la Dirección.",
        `<div class="tw"><table class="t"><thead><tr><th>Módulo</th>${Object.entries(d.perfiles).map(([k, p]) => `<th title="${esc(p.nombre)}">${esc(k)}</th>`).join("")}</tr></thead><tbody>` +
        mods.map(([m, t]) => `<tr><td>${esc(t)}</td>${Object.entries(d.perfiles).map(([k, p]) => `<td><select data-p="${k}" data-m="${m}">${Object.entries(NIV).map(([n, nt]) => `<option value="${n}" ${p.permisos[m] === n ? "selected" : ""}>${n === "C" ? "C" : n === "L" ? "L" : "–"}</option>`).join("")}</select></td>`).join("")}</tr>`).join("") +
        `</tbody></table></div><p class="nota" style="margin-top:10px">C = ve y edita · L = sólo ve · – = no ve. ${Object.entries(d.perfiles).map(([k, p]) => `<b>${esc(k)}</b> ${esc(p.nombre)}`).join(" · ")}</p>`,
        { acc: `<button class="btn pri chico" id="gp">Guardar perfiles</button>` });
      cuerpo.append(c);
      c.querySelector("#gp").onclick = async () => {
        try {
          for (const [k, p] of Object.entries(d.perfiles)) {
            const perm = {}; c.querySelectorAll(`select[data-p="${k}"]`).forEach(s => perm[s.dataset.m] = s.value);
            if (JSON.stringify(perm) !== JSON.stringify(Object.fromEntries(mods.map(([m]) => [m, p.permisos[m]])))) await api("/api/perfiles", { method: "POST", body: { id: k, nombre: p.nombre, permisos: perm } });
          }
          toast("Perfiles guardados"); pintar(root);
        } catch (e) { toast(e.message, 6000); }
      };
    } else {
      const h = await api("/api/accesos/historial");
      const c = card("Historial de accesos", "Ingresos, ingresos rechazados, salidas, altas, bajas, cambios de clave y cada cambio que alguien hizo en la plataforma.",
        `<div class="tw" style="max-height:600px"><table class="t"><thead><tr><th>Fecha</th><th>Usuario</th><th>Acción</th><th>Sobre</th><th>Detalle</th></tr></thead><tbody>` +
        h.historial.map(x => `<tr><td style="white-space:nowrap">${esc(String(x.fecha).replace("T", " "))}</td><td>${esc(x.usuario)}</td><td>${esc(x.accion)}</td><td>${esc(x.referencia || "")}</td><td style="max-width:420px;white-space:normal;font-size:12px">${esc(x.detalle || "")}</td></tr>`).join("") +
        `</tbody></table></div>`);
      cuerpo.append(c);
    }
  }

  UI.vista({ id: "usuarios", grupo: "Configuración", modulo: "usuarios", titulo: "Usuarios y accesos", icono: "gente",
    sub: "Quién entra, con qué perfil y qué ve cada uno", render: async root => { await pintar(root); } });
})();
