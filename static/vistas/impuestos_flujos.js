/* Impuestos y cierre mensual · flujos: cada cierre contable y cada impuesto dibujado como cuadros y flechas, con sus
   cuentas, lo que falta registrar (pendientes leídos de Clarion), los exportables y la matriz de controles.
   Datos: /api/impuestos/procesos, /pendientes, /agenda, /exportables/*. */
"use strict";
(function () {
  const { api, el, card, kpis, tabla, f, esc, toast, col } = UI;
  const P = "/api/impuestos";
  const aviso = (t, c = "info") => el(`<div class="aviso ${c}">${t}</div>`);
  const edita = () => !UI.yo.permisos || UI.puede("impuestos", "C");
  const TIPOS = { fuente: ["Clarion", "--s1"], externo: ["Externo (ARCA, provincias, bancos)", "--s6"], proceso: ["Lo calcula la plataforma", "--s3"],
    control: ["Control", "--s5"], asiento: ["Asiento propuesto", "--s2"], reverso: ["Reverso día 1", "--s4"], salida: ["Salida: TXT, DDJJ, pago, reclamo", "--s8"] };
  let PER = null;
  try { PER = JSON.parse(localStorage.getItem("desab.impuestos") || "{}").periodo; } catch (e) { }
  PER = PER || new Date(Date.now() - 20 * 864e5).toISOString().slice(0, 7);

  const corta = (s, n) => { const w = String(s || "").split(/\s+/), L = []; let l = ""; w.forEach(p => { if ((l + " " + p).trim().length > n) { if (l) L.push(l); l = p; } else l = (l + " " + p).trim(); }); if (l) L.push(l); return L; };
  const leyenda = tipos => `<div style="display:flex;flex-wrap:wrap;gap:14px;margin:4px 0 10px;font-size:12px">${tipos.map(t => `<span style="display:inline-flex;align-items:center;gap:6px"><i style="width:12px;height:12px;border-radius:3px;background:${col(TIPOS[t][1])};display:inline-block"></i>${TIPOS[t][0]}</span>`).join("")}</div>`;

  /* Flujo en serpentina: 4 cuadros por fila, la fila siguiente vuelve en sentido contrario, flechas en el hueco. */
  function flujo(pasos) {
    const N = 4, bw = 214, bh = 96, gx = 46, gy = 52, x0 = 18, y0 = 14;
    const filas = Math.ceil(pasos.length / N), W = x0 * 2 + N * bw + (N - 1) * gx, H = y0 * 2 + filas * bh + (filas - 1) * gy;
    const pos = pasos.map((_, i) => { const r = Math.floor(i / N), c = r % 2 ? N - 1 - (i % N) : i % N; return { x: x0 + c * (bw + gx), y: y0 + r * (bh + gy), r }; });
    let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" style="max-width:${W}px;display:block"><defs><marker id="fl-ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="${col("--muted")}"/></marker></defs>`;
    for (let i = 0; i < pasos.length - 1; i++) {
      const a = pos[i], b = pos[i + 1];
      if (a.r === b.r) { const izq = b.x > a.x; s += `<path d="M${izq ? a.x + bw : a.x} ${a.y + bh / 2}H${izq ? b.x - 2 : b.x + bw + 2}" stroke="${col("--muted")}" stroke-width="1.6" fill="none" marker-end="url(#fl-ar)"/>`; }
      else s += `<path d="M${a.x + bw / 2} ${a.y + bh}V${b.y - 2}" stroke="${col("--muted")}" stroke-width="1.6" fill="none" marker-end="url(#fl-ar)"/>`;
    }
    pasos.forEach((p, i) => {
      const { x, y } = pos[i], c = col((TIPOS[p.tipo] || TIPOS.proceso)[1]);
      const tl = corta(p.t, 25).slice(0, 2), dl = corta(p.d, 33).slice(0, 3 - (tl.length - 1));
      s += `<g><rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="10" fill="${c}" fill-opacity=".12" stroke="${c}" stroke-width="1.6" ${p.tipo === "reverso" ? 'stroke-dasharray="5 4"' : ""}/>
        <rect x="${x}" y="${y}" width="6" height="${bh}" rx="3" fill="${c}"/>
        <text x="${x + 16}" y="${y + 22}" font-size="10.5" fill="${col("--muted")}" style="text-transform:uppercase;letter-spacing:.05em">${i + 1} · ${esc((TIPOS[p.tipo] || TIPOS.proceso)[0].split(" (")[0].split(":")[0])}</text>
        ${tl.map((l, k) => `<text x="${x + 16}" y="${y + 41 + k * 16}" font-size="13.5" font-weight="600" fill="${col("--text")}">${esc(l)}</text>`).join("")}
        ${dl.map((l, k) => `<text x="${x + 16}" y="${y + 41 + tl.length * 16 + k * 14}" font-size="11.5" fill="${col("--text-2")}">${esc(l)}</text>`).join("")}</g>`;
    });
    return s + "</svg>";
  }

  /* Mapa general: de dónde sale la información, qué hace la plataforma y qué produce. */
  function mapa() {
    const cols = [["Fuentes", "fuente", ["Clarion (ERP, sólo lectura)", "ARCA: Mis Comprobantes, Mis Retenciones, LPG", "Provincias y COMARB: padrones, SIRCREB", "Bancos (Interbanking)", "Proveedores y principales: facturas, liquidaciones"]],
      ["Plataforma", "proceso", ["Cierres contables: devengamientos y reversos", "Liquidación de impuestos", "Controles de consistencia", "Pendientes: qué falta registrar o reclamar"]],
      ["Salidas", "salida", ["Asientos propuestos para Clarion", "TXT y DDJJ para ARCA, COMARB y provincias", "Pagos y VEP", "Reclamos a proveedores, sucursales y agentes"]]];
    const W = 1080, bw = 288, bh = 50, gx = 88, y0 = 46;
    const H = y0 + 5 * (bh + 14) + 10;
    let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" style="display:block"><defs><marker id="mp-ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10z" fill="${col("--muted")}"/></marker></defs>`;
    cols.forEach(([titulo, tipo, items], c) => {
      const x = 16 + c * (bw + gx), color = col(TIPOS[tipo][1]), alto = items.length * (bh + 14) - 14, yy = y0 + (5 * (bh + 14) - 14 - alto) / 2;
      s += `<text x="${x + bw / 2}" y="26" text-anchor="middle" font-size="15" font-weight="700" fill="${col("--text")}">${titulo}</text>`;
      items.forEach((t, i) => { const y = yy + i * (bh + 14); const L = corta(t, 38).slice(0, 2);
        s += `<rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="9" fill="${color}" fill-opacity=".13" stroke="${color}" stroke-width="1.4"/>` +
          L.map((l, k) => `<text x="${x + 14}" y="${y + (L.length === 1 ? 30 : 21 + k * 16)}" font-size="13" fill="${col("--text")}">${esc(l)}</text>`).join(""); });
      if (c < 2) s += `<path d="M${x + bw + 8} ${y0 + 2.5 * (bh + 14)}H${x + bw + gx - 10}" stroke="${col("--muted")}" stroke-width="2.4" marker-end="url(#mp-ar)"/>`;
    });
    return s + "</svg>";
  }

  async function pendientes(claves, cont) {
    cont.innerHTML = "";
    for (const k of claves) {
      const box = el(`<div class="cargando">Leyendo Clarion…</div>`); cont.append(box);
      try {
        const r = await api(`${P}/pendientes?clave=${k}&periodo=${PER}`);
        const cols = r.filas.length ? Object.keys(r.filas[0]).map(c => ({ t: c, k: c, fmt: v => typeof v === "number" ? f.N(v, 2) : esc(v ?? "") })) : [];
        box.replaceWith(card(esc(r.titulo), esc(r.nota) + ` · ${f.N(r.filas.length)} renglones`, r.filas.length ? tabla(cols, r.filas, { alto: 360 }) : el(`<div class="mut">Sin pendientes.</div>`)));
      } catch (e) { box.replaceWith(aviso(esc(e.message), "err")); }
    }
  }

  // ---------------------------------------------------------------- cierres contables
  UI.vista({ id: "imp-cierres", despues: "imp-tablero", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Cierres contables: flujos y pendientes", icono: "flecha",
    sub: "Cada devengamiento y su reverso: cuentas, qué se hace, de dónde sale la información y qué falta registrar o reclamar", filtros: [],
    render: async root => {
      const C = await api(P + "/procesos");
      root.append(card("El cierre de punta a punta", "La plataforma lee, calcula, controla y propone; nada se tipea de una planilla a otra.", el(`<div>${mapa()}</div>`)));
      const b = el(`<div class="fila" style="align-items:center;gap:10px;flex-wrap:wrap"><span class="mut">Mes que se cierra</span><input type="month" value="${PER}" style="width:170px"></div>`);
      b.querySelector("input").onchange = ev => { PER = ev.target.value; };
      root.append(b);
      root.append(card("Procesos del cierre contable", `${C.contables.length} procesos. Tocá uno para ver su flujo y traer los pendientes de Clarion.`,
        tabla([{ t: "Proceso", k: "nombre", x: 1 }, { t: "Tipo", k: "clase" }, { t: "Cuentas", k: "cuentas", fmt: v => v.length + (v.length > 1 ? " cuentas" : " cuenta") }, { t: "Cuándo", k: "momento" }, { t: "Responsable", k: "responsable" },
          { t: "Reverso", k: "reverso", fmt: v => v ? "día 1" : "" }, ], C.contables, { clic: p => abrir(p) })));
      const det = el("<div></div>"); root.append(det);
      function abrir(p) {
        det.innerHTML = "";
        const acc = p.pendientes.length ? `<button class="btn chico pri">Traer pendientes de ${esc(f.mes(PER))}</button>` : "";
        const cuerpo = el(`<div><p>${esc(p.que)}</p>${leyenda([...new Set(p.pasos.map(x => x.tipo))])}<div class="flujo">${flujo(p.pasos)}</div>
          ${p.asiento ? `<div class="fila f2" style="margin-top:12px"><div class="aviso info"><b>Debe:</b> ${esc(p.asiento.debe)}</div><div class="aviso info"><b>Haber:</b> ${esc(p.asiento.haber)}</div></div>` : ""}
          <p class="mut">Cuentas: ${p.cuentas.map(c => `<b>${esc(c[0])}</b> ${esc(c[1])}`).join(" · ")} · ${esc(p.momento)} · ${esc(p.responsable)}${p.reverso ? " · se revierte el día 1" : ""}</p><div class="pend"></div></div>`);
        const c = card(esc(p.nombre), esc(p.clase), cuerpo, { acc });
        det.append(c); c.scrollIntoView({ behavior: "smooth", block: "start" });
        const bt = c.querySelector(".acc .btn"); if (bt) bt.onclick = () => pendientes(p.pendientes, cuerpo.querySelector(".pend"));
      }
      abrir(C.contables[0]);
    } });

  // ---------------------------------------------------------------- cierres impositivos y exportables
  UI.vista({ id: "imp-impuestos", despues: "imp-cierres", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Cierres impositivos y exportables", icono: "doc",
    sub: "Cada impuesto como flujo: de dónde sale, contra qué se controla y qué archivo se presenta en ARCA, COMARB o la provincia", filtros: [],
    render: async root => {
      const C = await api(P + "/procesos");
      root.append(card("Impuestos", "Tocá uno para ver su flujo, sus cuentas y sus exportables.",
        tabla([{ t: "Impuesto", k: "nombre", x: 1 }, { t: "Organismo", k: "jurisdiccion" }, { t: "Frecuencia", k: "frecuencia" }, { t: "Vencimiento", k: "vencimiento", x: 1 }, { t: "Responsable", k: "responsable" },
          { t: "Exportables", k: "exportables", fmt: v => v.length ? f.N(v.length) : "" }], C.impositivos, { clic: p => abrir(p) })));
      const det = el("<div></div>"); root.append(det);
      function abrir(p) {
        det.innerHTML = "";
        const cuerpo = el(`<div>${leyenda([...new Set(p.pasos.map(x => x.tipo))])}<div>${flujo(p.pasos)}</div>
          <p class="mut">Cuentas: ${p.cuentas.map(esc).join(" · ") || "—"} · vencimiento: ${esc(p.vencimiento)}</p></div>`);
        det.append(card(esc(p.nombre), esc(p.jurisdiccion + " · " + p.frecuencia), cuerpo));
        if (p.id === "iva") det.append(libroIVA());
        if (p.exportables.length || ["cm03", "sircar_sf", "sircar_sl", "arba", "sicore", "granos_iva"].includes(p.id)) det.append(validador(p));
      }
      abrir(C.impositivos[0]);
    } });

  function libroIVA() {
    const frm = el(`<form style="display:grid;gap:10px;grid-template-columns:repeat(2,minmax(0,1fr))">
      <label>TXT de comprobantes que generó Clarion (LIBRO_IVA_DIGITAL_Ventas_Cbte.TXT o Compras)<input type="file" name="cbte" required></label>
      <label>Mis Comprobantes emitidos de ARCA (para controlar la moneda)<input type="file" name="arca"></label>
      <div style="display:flex;gap:8px"><button class="btn chico" data-a="control">Controlar</button><button class="btn chico pri" data-a="corregido">Bajar el TXT corregido</button></div></form>`);
    const out = el("<div></div>");
    const c = card("Libro IVA Digital: control y corrección antes de presentar", "Verifica el formato reconstruyendo el archivo byte por byte y corrige la moneda de los comprobantes que ARCA tiene en pesos y el libro informa en dólares. Cuando la base de Clarion esté en línea, el TXT se genera directamente desde el sistema.", el("<div></div>"));
    c.querySelector(".cuerpo").append(frm, out);
    frm.querySelectorAll("button").forEach(b => b.onclick = async ev => {
      ev.preventDefault();
      if (!frm.cbte.files.length) { toast("Elegí el TXT de comprobantes"); return; }
      const r = await fetch(`${P}/exportables/libro-iva/${b.dataset.a}`, { method: "POST", body: new FormData(frm) });
      if (b.dataset.a === "corregido") {
        if (!r.ok) { toast((await r.json()).error, 7000); return; }
        const blob = await r.blob(), a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = frm.cbte.files[0].name; a.click(); toast("TXT corregido descargado."); return;
      }
      const j = await r.json(); out.innerHTML = "";
      if (!r.ok || j.error) { out.append(aviso(esc(j.error), "err")); return; }
      out.insertAdjacentHTML("beforeend", kpis([{ l: "Líneas", v: f.N(j.lineas) }, { l: "Formato", v: j.identicas === j.lineas ? "correcto" : `${f.N(j.lineas - j.identicas)} líneas distintas`, s: `${j.largo} posiciones` },
        { l: "Moneda a corregir", v: f.N(j.n_moneda_a_corregir || 0), tono: j.n_moneda_a_corregir ? "neg" : "" }]));
      if (j.moneda_a_corregir && j.moneda_a_corregir.length) out.append(tabla([{ t: "Tipo", k: "tipo" }, { t: "PV", k: "pv" }, { t: "Número", k: "nro" }, { t: "Nombre", k: "nombre", x: 1 }, { t: "Moneda", k: "moneda" }, { t: "TC", k: "tc", fmt: v => f.N(v, 2) }], j.moneda_a_corregir, { alto: 320 }));
    });
    return c;
  }

  function validador(p) {
    const frm = el(`<form><input type="file" name="archivos" multiple accept=".txt,.TXT"> <button class="btn chico">Validar antes de presentar</button></form>`);
    const out = el("<div></div>");
    const c = card(`Exportables de ${esc(p.nombre)}: validación previa`, "Largo de cada línea, CUIT con dígito verificador, fechas, duplicados y total por jurisdicción para cruzarlo contra el mayor y la liquidación.", el("<div></div>"));
    c.querySelector(".cuerpo").append(frm, out);
    frm.onsubmit = async ev => { ev.preventDefault(); const r = await fetch(P + "/exportables/validar", { method: "POST", body: new FormData(frm) }); const j = await r.json(); out.innerHTML = "";
      if (!r.ok || j.error) { out.append(aviso(esc(j.error), "err")); return; }
      out.append(tabla([{ t: "Archivo", k: "archivo", x: 1 }, { t: "Líneas", k: "lineas" }, { t: "Largos", k: "largos", fmt: v => Object.entries(v).map(([l, n]) => `${l}: ${n}`).join(" · ") },
        { t: "Duplicadas", k: "duplicadas" }, { t: "Errores", k: "errores", fmt: v => v.length ? v.slice(0, 3).map(e => `línea ${e.linea}: ${esc(e.error)}`).join("<br>") : "" },
        { t: "Total por jurisdicción", k: "totales_por_jurisdiccion", fmt: v => Object.entries(v).map(([j, x]) => `${j}: ${f.N(x, 2)}`).join("<br>") },
        { t: "Estado", k: "estado", fmt: v => `<span class="chip ${v === "ok" ? "ok" : "no"}">${v}</span>` }], j.resultados, {})); };
    return c;
  }

  // ---------------------------------------------------------------- matriz de controles
  const NODOS = [["Clarion", /clarion|mayor|asiento|saldos|órdenes|renglones|ingresos por cuenta|existencia|numeración|libro iva|txt de clarion|motor/i],
    ["ARCA", /arca|mis retenc|mis comprob|lpg|coe/i], ["Provincias y COMARB", /arba|api|dgr|sircreb|sirtac|padr|sifere|base declarada/i],
    ["Bancos", /extracto|interbanking|banco/i], ["Lo presentado", /ddjj|planilla|txt sircar|presentad/i], ["Regla / esperado", /cero|secuencia|reverso|venta de las sucursales|liquidación del mes/i]];
  const nodo = s => (NODOS.find(([_, re]) => re.test(s)) || ["Clarion"])[0];
  function grafoControles(K) {
    const W = 1040, H = 470, cx = W / 2, cy = H / 2 + 6, R = 180, bw = 196, bh = 46;
    const pos = {}; NODOS.forEach(([n], i) => { const a = -Math.PI / 2 + i * 2 * Math.PI / NODOS.length; pos[n] = { x: cx + Math.cos(a) * R * 1.75, y: cy + Math.sin(a) * R }; });
    const pares = {}; K.forEach(k => { let a = nodo(k.fuente_a), b = nodo(k.fuente_b); if (a === b) b = "Regla / esperado"; const key = [a, b].sort().join("|"); (pares[key] = pares[key] || []).push(k.id); });
    let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" style="display:block">`; const usados = [];
    Object.entries(pares).forEach(([key, ids]) => { const [a, b] = key.split("|"), A = pos[a], B = pos[b]; const lw = ids.join(" ").length * 6.8 + 12;
      let mx, my; for (const t of [0.5, 0.36, 0.64, 0.26, 0.74]) { mx = A.x + (B.x - A.x) * t; my = A.y + (B.y - A.y) * t;
        if (!usados.some(u => Math.abs(u.x - mx) < (u.w + lw) / 2 + 4 && Math.abs(u.y - my) < 24)) break; }
      usados.push({ x: mx, y: my, w: lw });
      s += `<line x1="${A.x}" y1="${A.y}" x2="${B.x}" y2="${B.y}" stroke="${col("--s5")}" stroke-width="${1 + ids.length}" stroke-opacity=".55"/>
        <rect x="${mx - ids.join(" ").length * 3.4 - 6}" y="${my - 11}" width="${ids.join(" ").length * 6.8 + 12}" height="20" rx="6" fill="${col("--surface")}" stroke="${col("--s5")}"/>
        <text x="${mx}" y="${my + 4}" text-anchor="middle" font-size="11" font-weight="600" fill="${col("--text")}">${ids.join(" ")}</text>`; });
    NODOS.forEach(([n]) => { const p = pos[n]; s += `<rect x="${p.x - bw / 2}" y="${p.y - bh / 2}" width="${bw}" height="${bh}" rx="10" fill="${col("--s1")}" fill-opacity=".14" stroke="${col("--s1")}" stroke-width="1.6"/>
      <text x="${p.x}" y="${p.y + 5}" text-anchor="middle" font-size="14" font-weight="700" fill="${col("--text")}">${esc(n)}</text>`; });
    return s + "</svg>";
  }
  UI.vista({ id: "imp-matriz", despues: "imp-controles", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Matriz de controles", icono: "check",
    sub: "Qué se controla contra qué, con qué frecuencia y dónde se resuelve", filtros: [],
    render: async root => {
      const K = (await api(P + "/procesos")).controles;
      const op = K.filter(k => k.estado === "operativo").length;
      root.insertAdjacentHTML("beforeend", kpis([{ l: "Controles definidos", v: f.N(K.length) }, { l: "Operativos hoy", v: f.N(op) }, { l: "Esperan la base de Clarion", v: f.N(K.length - op) }]));
      root.append(card("Cada línea es un control entre dos fuentes", "El grosor indica cuántos controles cruzan ese par. El detalle está en la tabla.", el(`<div>${grafoControles(K)}</div>`)));
      root.append(card("Matriz", "«con base»: se activa apenas la plataforma pueda leer Clarion en línea.",
        tabla([{ t: "Id", k: "id" }, { t: "Qué se controla", k: "que", x: 1 }, { t: "Fuente", k: "fuente_a", x: 1 }, { t: "Contra", k: "fuente_b", x: 1 }, { t: "Frecuencia", k: "frecuencia" },
          { t: "Cómo", k: "como" }, { t: "Dónde", k: "pantalla" }, { t: "Estado", k: "estado", fmt: v => `<span class="chip ${v === "operativo" ? "ok" : "av"}">${esc(v)}</span>` }], K, {})));
    } });

  // ---------------------------------------------------------------- agenda de vencimientos (Errepar)
  UI.vista({ id: "imp-agenda", despues: "imp-calendario", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Agenda de vencimientos (Errepar)", icono: "calendario",
    sub: "Obligaciones de DESAB importadas de Errepar y fechadas mes a mes; las fechas importadas pisan a la regla", filtros: [],
    render: async root => {
      let mes = new Date().toISOString().slice(0, 7);
      const up = el(`<form><input type="file" name="archivos" multiple accept=".xlsx,.xls,.csv,.ics"> <button class="btn chico pri">Importar</button> <span class="mut">«Obligaciones personalizadas Errepar.xlsx», la agenda exportada de Errepar (xlsx, csv o ics) o el calendario del Estudio.</span></form>`);
      root.append(card("Importar", "Errepar no tiene un conector público: se importa su exportación. Cada importación reemplaza la anterior del mismo archivo.", up));
      const cont = el("<div></div>"); root.append(cont);
      up.onsubmit = async ev => { ev.preventDefault(); const r = await fetch(P + "/agenda/importar", { method: "POST", body: new FormData(up) }); const j = await r.json();
        toast(j.error || j.resultados.map(x => `${x.archivo}: ${x.obligaciones ? x.obligaciones + " obligaciones" : x.fechas + " fechas"}`).join(" · "), 7000); ver(); };
      async function ver() {
        const A = await api(`${P}/agenda?mes=${mes}`);
        cont.innerHTML = "";
        const nav = el(`<div class="fila" style="align-items:center;gap:10px;flex-wrap:wrap"><input type="month" value="${mes}" style="width:170px"><span class="mut">Fuente: ${esc(A.fuente || "sin importar")}${A.importado ? " · " + esc(A.importado) : ""} · ${A.obligaciones} obligaciones · ${A.fechas} fechas importadas</span></div>`);
        nav.querySelector("input").onchange = e => { mes = e.target.value; ver(); };
        cont.append(nav);
        const conf = A.vencimientos.filter(v => !v.fecha), fe = A.vencimientos.filter(v => v.fecha);
        cont.append(card(`Vencimientos de ${f.mes(mes)}`, `${fe.length} con fecha · ${conf.length} a confirmar (importá la agenda con fechas de Errepar o del organismo).`,
          tabla([{ t: "Fecha", k: "fecha", fmt: v => v ? f.fecha(v) : "<b>a confirmar</b>" }, { t: "Obligación", k: "obligacion", x: 1 }, { t: "Regla", k: "regla", x: 1 }, { t: "Norma", k: "norma", x: 1 },
            { t: "Origen", k: "origen", fmt: v => `<span class="chip ${v === "importada" ? "ok" : v === "a confirmar" ? "no" : "neu"}">${esc(v)}</span>` }], [...fe, ...conf], {})));
      }
      ver();
    } });
})();
