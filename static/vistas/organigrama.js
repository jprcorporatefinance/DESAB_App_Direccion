/* Organigrama en esquema: cajas y líneas, drill down por rama (abrir y cerrar dependencias), zoom y desplazamiento, buscador.
   En cada caja: puesto, persona, dotación, costo laboral propio y de toda la rama (mensual o anual, pesos y USD).
   Costo laboral real = empleados registrados (Remuneraciones) + monotributistas recurrentes que en la práctica son empleados.
   Los montos y los monotributistas sólo con permiso de remuneraciones; el resto ve el esquema sin montos. */
"use strict";
(function () {
  const { api, el, card, kpis, tabla, f, esc, toast, seg } = UI;
  const W = 240, HG = 22, VG = 50, IND = 30, VGC = 12;
  const NIVC = { 1: "var(--s7)", 2: "var(--s1)", 3: "var(--s5)", 4: "var(--s3)", 5: "var(--s4)", 6: "var(--muted)" };
  const CLASE_CHIP = { encubierto: "av", servicio: "neu", eventual: "neu" };
  const st = { abiertos: null, per: "mes", z: 0.85, tx: 30, ty: 20, sel: null, mono: true, filtro: "encubierto", q: "" };
  const css = document.createElement("style");
  css.textContent = `
  .oe-barra{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px}
  .oe-barra input.c{min-width:260px}
  .oe-lienzo{position:relative;height:calc(100vh - 250px);min-height:480px;border:1px solid var(--line);border-radius:14px;overflow:hidden;
    background:var(--surface-2);background-image:radial-gradient(color-mix(in srgb,var(--line-2) 70%,transparent) 1px,transparent 1px);background-size:22px 22px;cursor:grab;touch-action:none;user-select:none}
  .oe-lienzo.arrastra{cursor:grabbing}
  .oe-mundo{position:absolute;left:0;top:0;transform-origin:0 0}
  .oe-mundo svg{position:absolute;left:0;top:0;overflow:visible;pointer-events:none}
  .oe-mundo path{fill:none;stroke:var(--line-2);stroke-width:1.6}
  .oe-mundo path.mono{stroke:var(--warning);stroke-dasharray:5 4}
  .oe-n{position:absolute;box-sizing:border-box;width:${W}px;border:1px solid var(--line-2);border-top:4px solid var(--nc);border-radius:10px;background:var(--surface);
    box-shadow:var(--shadow);padding:6px 10px 7px;font-size:11.5px;line-height:1.3;cursor:pointer;color:var(--text);transition:box-shadow .15s}
  .oe-n:hover{box-shadow:var(--shadow-lg)}
  .oe-n .tp{display:flex;justify-content:space-between;gap:6px;white-space:nowrap;color:var(--muted);font-size:10.5px;text-transform:uppercase;letter-spacing:.05em;font-weight:650}
  .oe-n .tp span:first-child{overflow:hidden;text-overflow:ellipsis}.oe-n .tp span:last-child{flex:none}
  .oe-n .pu{font-weight:700;font-size:12px;margin-top:2px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:31px}
  .oe-n .pe{color:var(--text-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .oe-n .mm{display:grid;grid-template-columns:auto 1fr;gap:1px 8px;margin-top:5px;padding-top:5px;border-top:1px solid var(--line);font-variant-numeric:tabular-nums}
  .oe-n .mm span{color:var(--muted)}.oe-n .mm b{text-align:right;font-weight:650}.oe-n .mm i{font-style:normal;color:var(--text-2);font-weight:500}
  .oe-n .mm .w{color:var(--warning)}
  .oe-n.t-vacante{opacity:.72}.oe-n.t-vacante .pe{font-style:italic}
  .oe-n.t-mono{border-style:dashed;border-top-style:solid;background:color-mix(in srgb,var(--warning) 9%,var(--surface))}
  .oe-n.t-sin_persona{border-style:dashed;border-top-style:solid;background:var(--surface-3)}
  .oe-n.t-raiz{background:linear-gradient(135deg,var(--accent-bg),var(--surface))}
  .oe-n.sel{outline:2px solid var(--accent);outline-offset:2px}
  .oe-n.hl{box-shadow:0 0 0 3px color-mix(in srgb,var(--warning) 65%,transparent)}
  .oe-n.atenua{opacity:.35}
  .oe-tg{position:absolute;right:6px;bottom:-11px;min-width:30px;height:21px;padding:0 7px;border-radius:11px;border:1px solid var(--line-2);background:var(--surface);
    color:var(--text-2);font:600 11px/19px inherit;cursor:pointer;box-shadow:var(--shadow)}
  .oe-tg:hover{background:var(--accent-bg);color:var(--accent)}
  .oe-zoom{position:absolute;right:10px;top:10px;display:flex;gap:4px;z-index:2}
  .oe-zoom button{min-width:30px}
  .oe-leyenda{position:absolute;left:10px;bottom:8px;z-index:2;display:flex;gap:10px;flex-wrap:wrap;font-size:11px;color:var(--text-2);background:color-mix(in srgb,var(--surface) 88%,transparent);padding:4px 8px;border-radius:8px;border:1px solid var(--line)}
  .oe-leyenda i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:4px;vertical-align:-1px}
  .oe-ficha h3{margin:0 40px 2px 0;font-size:18px}.oe-ficha .sub{color:var(--text-2)}
  .oe-ficha .bl{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:12px;margin-top:12px}
  .oe-ficha .bx{border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--surface-2)}
  .oe-ficha .bx h4{margin:0 0 6px;font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
  .oe-ficha table.mini{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
  .oe-ficha table.mini td,.oe-ficha table.mini th{padding:3px 4px;border-bottom:1px solid var(--line);text-align:right}
  .oe-ficha table.mini td,.oe-ficha table.mini th{white-space:nowrap}.oe-ficha table.mini td:first-child,.oe-ficha table.mini th:first-child{text-align:left;color:var(--text-2);white-space:normal}
  .oe-crit{list-style:none;margin:0;padding:0}.oe-crit li{display:flex;gap:8px;padding:3px 0}.oe-crit b{width:18px;text-align:center}
  .oe-crit .si{color:var(--pos)}.oe-crit .no{color:var(--neg)}.oe-crit .nd{color:var(--muted)}
  .oe-spark{display:flex;align-items:flex-end;gap:3px;height:54px;margin-top:6px}.oe-spark i{flex:1;background:var(--s4);border-radius:2px 2px 0 0;min-height:1px}
  .oe-spark i.neg{background:var(--neg)}
  .oe-dep a{color:var(--accent);cursor:pointer}
  .oe-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}
  .oe-form label{display:flex;flex-direction:column;font-size:11.5px;color:var(--text-2);gap:3px}
  .oe-log{font:11.5px/1.45 ui-monospace,Consolas,monospace;background:var(--surface-3);border-radius:8px;padding:8px;max-height:180px;overflow:auto;white-space:pre-wrap}
  @media (max-width:700px){.oe-barra input.c{min-width:0;flex:1}}`;
  document.head.append(css);

  const M$ = x => x == null || x !== x ? "–" : "$ " + f.N(x / 1e6, Math.abs(x) >= 1e8 ? 1 : 2) + " M";
  let D = null, MO = null;
  const U$ = x => x == null || x !== x || !D || !D.tc ? "–" : "US$ " + f.usd(x / D.tc);
  const norm = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const sufPer = () => st.per === "mes" ? "/mes" : "/año";
  const v = (n, base) => n ? (n[base + "_" + st.per] || 0) : 0;

  function ventana(ancho) {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    if (ancho) velo.querySelector(".dr-ventana").style.width = ancho;
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); };
    const k = e => { if (e.key === "Escape" && [...document.querySelectorAll(".dr-velo")].pop() === velo) cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    const c = velo.querySelector(".dr-cuerpo"); c.cerrar = cerrar; return c;
  }

  // ================================================================ árbol
  let POR = {}, HIJOS = {};
  function indexar() {
    POR = {}; HIJOS = {};
    D.nodos.forEach(n => { POR[n.id] = n; });
    D.nodos.forEach(n => { if (n.padre != null && POR[n.padre]) (HIJOS[n.padre] = HIJOS[n.padre] || []).push(n); });
    const ord = { persona: 0, vacante: 1, mono: 2, sin_persona: 3 };
    Object.values(HIJOS).forEach(a => a.sort((x, y) => (ord[x.tipo] - ord[y.tipo]) || ((x.nivel || 9) - (y.nivel || 9)) || ((y.rama || {}).dot - (x.rama || {}).dot) || String(x.nombre).localeCompare(String(y.nombre), "es")));
    if (!st.abiertos) abrirHasta(3);
  }
  const hijosV = n => (HIJOS[n.id] || []).filter(h => st.mono || (h.tipo !== "mono" && h.tipo !== "sin_persona"));
  function abrirHasta(nivel) {
    st.abiertos = new Set(["_raiz"]);
    D.nodos.forEach(n => { if (n.tipo === "persona" && n.nivel < nivel && hijosV(n).length) st.abiertos.add(n.id); });
  }
  function medir(n, H) {
    const hs = st.abiertos.has(n.id) ? hijosV(n) : [];
    n._hs = hs;
    if (!hs.length) { n._w = W; return; }
    hs.forEach(h => medir(h, H));
    n._modo = hs.length >= 3 && hs.every(h => !hijosV(h).length) ? "col" : "fila";
    n._w = n._modo === "col" ? IND + W : Math.max(W, hs.reduce((a, h) => a + h._w, 0) + HG * (hs.length - 1));
  }
  function ubicar(n, x0, y, H, out) {
    out.push(n); n._y = y;
    const hs = n._hs;
    if (!hs.length) { n._x = x0 + (n._w - W) / 2; return; }
    if (n._modo === "col") {
      n._x = x0;
      hs.forEach((h, i) => { h._hs = []; h._x = x0 + IND; h._y = y + H + VGC + i * (H + VGC); out.push(h); });
      return;
    }
    const tot = hs.reduce((a, h) => a + h._w, 0) + HG * (hs.length - 1);
    let x = x0 + (n._w - tot) / 2;
    hs.forEach(h => { ubicar(h, x, y + H + VG, H, out); x += h._w + HG; });
    n._x = (hs[0]._x + hs[hs.length - 1]._x) / 2;
  }
  function lineas(lista, H) {
    const ps = [];
    lista.forEach(n => {
      const hs = n._hs || []; if (!hs.length) return;
      const px = n._x + W / 2, py = n._y + H;
      if (n._modo === "col") {
        const sx = n._x + IND / 2, last = hs[hs.length - 1];
        ps.push(`<path d="M${px} ${py} V${py + VGC / 2} H${sx} V${last._y + H / 2}"/>`);
        hs.forEach(h => ps.push(`<path class="${h.tipo === "mono" ? "mono" : ""}" d="M${sx} ${h._y + H / 2} H${h._x}"/>`));
      } else {
        const my = py + VG / 2;
        ps.push(`<path d="M${px} ${py} V${my}"/>`);
        if (hs.length > 1) ps.push(`<path d="M${hs[0]._x + W / 2} ${my} H${hs[hs.length - 1]._x + W / 2}"/>`);
        hs.forEach(h => ps.push(`<path class="${h.tipo === "mono" ? "mono" : ""}" d="M${h._x + W / 2} ${my} V${h._y}"/>`));
      }
    });
    return ps.join("");
  }
  function caja(n, H) {
    const r = n.rama || {}, nh = hijosV(n).length, ab = st.abiertos.has(n.id);
    const color = n.tipo === "mono" ? "var(--warning)" : n.tipo === "sin_persona" ? "var(--muted)" : NIVC[n.nivel] || "var(--muted)";
    const tp = n.tipo === "raiz" ? "Organización" : n.tipo === "mono" ? (n.origen === "cuenta" ? "Monotributo · estimado" : "Monotributo") : n.tipo === "sin_persona" ? "Sin persona" : `N${n.nivel} · ${esc((D.niveles[n.nivel] || {}).nombre || "")}`;
    const dot = n.tipo === "mono" ? `≈ ${f.N(n.dot, 0)} pers.` : n.tipo === "sin_persona" ? (n.equiv ? `≈ ${f.N(n.equiv, 1)} puestos` : "") : r.dot > 1 || nh ? `${f.N(r.dot, 0)} en la rama` : n.tipo === "vacante" ? "vacante" : "";
    let mm = "";
    if (D.ve_montos) {
      const propio = n.tipo === "mono" ? v(n, "enc_fact") : v(n, "reg");
      const ramaR = v(r, "reg") + v(r, "enc_fact");
      mm = `<div class="mm"><span>${n.tipo === "mono" ? "Facturado" : "Propio"}</span><b>${n.tipo === "raiz" ? "–" : M$(propio)} <i>${n.tipo === "raiz" ? "" : U$(propio)}</i></b>` +
        (n.tipo === "mono" ? `<span>Si fuera empleado</span><b class="w">${M$(v(n, "enc_emp"))}</b>` :
          `<span>Rama${v(r, "enc_fact") ? ' <span class="w" title="incluye monotributistas recurrentes">●</span>' : ""}</span><b>${M$(ramaR)} <i>${U$(ramaR)}</i></b>`) + `</div>`;
    }
    const nombre = n.tipo === "vacante" ? "Vacante" : n.tipo === "raiz" ? `DESAB · ${f.N(r.dot, 0)} personas` : n.nombre;
    return `<div class="oe-n t-${n.tipo}${st.sel === n.id ? " sel" : ""}" data-id="${esc(n.id)}" style="left:${n._x}px;top:${n._y}px;height:${H}px;--nc:${color}" title="${esc(n.puesto)} · ${esc(nombre)}">
      <div class="tp"><span>${tp}</span><span>${dot}</span></div><div class="pu">${esc(n.puesto)}</div><div class="pe">${esc(nombre)}</div>${mm}
      ${nh ? `<button class="oe-tg" data-tg="${esc(n.id)}" title="${ab ? "Cerrar" : "Abrir"} sus ${nh} dependencias directas">${ab ? "−" : "+"} ${nh}</button>` : ""}</div>`;
  }

  // ================================================================ lienzo: dibujo, zoom y desplazamiento
  function lienzo(root) {
    const H = D.ve_montos ? 124 : 82;
    const caj = el(`<div class="oe-lienzo"><div class="oe-mundo"></div>
      <div class="oe-zoom"><button class="btn chico" data-z="-" title="Alejar (Ctrl + rueda)">−</button><button class="btn chico" data-z="1" title="Tamaño real">100 %</button><button class="btn chico" data-z="+" title="Acercar">+</button><button class="btn chico" data-z="fit" title="Ver todo">Ajustar</button></div>
      <div class="oe-leyenda">${[2, 3, 4, 5, 6].map(n => `<span><i style="background:${NIVC[n]}"></i>N${n} ${esc((D.niveles[n] || {}).nombre || "")}</span>`).join("")}${D.ve_montos ? `<span><i style="background:var(--warning)"></i>Monotributista recurrente</span>` : ""}</div></div>`);
    const mundo = caj.querySelector(".oe-mundo");
    const aplicar = () => { mundo.style.transform = `translate(${st.tx}px,${st.ty}px) scale(${st.z})`; };
    let lista = [];
    const dibujar = () => {
      const raiz = POR._raiz; medir(raiz, H); lista = []; ubicar(raiz, 0, 0, H, lista);
      const maxX = Math.max(...lista.map(n => n._x + W)), maxY = Math.max(...lista.map(n => n._y + H));
      mundo.style.width = maxX + "px"; mundo.style.height = maxY + "px";
      mundo.innerHTML = `<svg width="${maxX}" height="${maxY}">${lineas(lista, H)}</svg>` + lista.map(n => caja(n, H)).join("");
      resaltar(); aplicar();
    };
    const resaltar = () => {
      const q = norm(st.q);
      mundo.querySelectorAll(".oe-n").forEach(b => { const n = POR[b.dataset.id]; const ok = q && norm([n.nombre, n.puesto, n.area, n.centro_nombre].join(" ")).includes(q); b.classList.toggle("hl", !!ok); });
    };
    const centrar = id => {
      const n = POR[id]; if (!n || n._x == null) return;
      const r = caj.getBoundingClientRect();
      st.tx = r.width / 2 - (n._x + W / 2) * st.z; st.ty = r.height / 3 - (n._y + H / 2) * st.z; aplicar();
    };
    const ajustar = () => {
      const r = caj.getBoundingClientRect(), w = parseFloat(mundo.style.width) || 1, h = parseFloat(mundo.style.height) || 1;
      st.z = Math.max(0.15, Math.min(1.2, (r.width - 40) / w, (r.height - 60) / h));
      st.tx = (r.width - w * st.z) / 2; st.ty = 20; aplicar();
    };
    const zoomEn = (z, cx, cy) => {
      z = Math.max(0.15, Math.min(2.2, z));
      const r = caj.getBoundingClientRect(); cx = cx == null ? r.width / 2 : cx; cy = cy == null ? r.height / 2 : cy;
      st.tx = cx - (cx - st.tx) * z / st.z; st.ty = cy - (cy - st.ty) * z / st.z; st.z = z; aplicar();
    };
    caj.querySelector(".oe-zoom").onclick = e => {
      const b = e.target.closest("button"); if (!b) return; e.stopPropagation();
      ({ "-": () => zoomEn(st.z / 1.2), "+": () => zoomEn(st.z * 1.2), "1": () => zoomEn(1), fit: ajustar })[b.dataset.z]();
    };
    caj.addEventListener("wheel", e => {
      e.preventDefault();
      const r = caj.getBoundingClientRect();
      if (e.ctrlKey || e.metaKey) zoomEn(st.z * Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top);
      else { st.tx -= e.shiftKey ? e.deltaY : e.deltaX; st.ty -= e.shiftKey ? 0 : e.deltaY; aplicar(); }
    }, { passive: false });
    let arr = null;
    caj.addEventListener("pointerdown", e => {
      if (e.target.closest(".oe-zoom") || e.target.closest(".oe-tg")) return;
      arr = { x: e.clientX, y: e.clientY, tx: st.tx, ty: st.ty, mov: false, id: e.pointerId };
    });
    caj.addEventListener("pointermove", e => {
      if (!arr) return;
      const dx = e.clientX - arr.x, dy = e.clientY - arr.y;
      if (!arr.mov && Math.hypot(dx, dy) > 4) { arr.mov = true; caj.classList.add("arrastra"); try { caj.setPointerCapture(arr.id); } catch (x) { } }
      if (arr.mov) { st.tx = arr.tx + dx; st.ty = arr.ty + dy; aplicar(); }
    });
    const soltar = e => {
      if (!arr) return; const mov = arr.mov; arr = null; caj.classList.remove("arrastra");
      if (mov) return;
      const tg = e.target.closest && e.target.closest(".oe-tg");
      if (tg) return;
      const b = e.target.closest && e.target.closest(".oe-n");
      if (b) { st.sel = b.dataset.id; mundo.querySelectorAll(".oe-n.sel").forEach(x => x.classList.remove("sel")); b.classList.add("sel"); ficha(b.dataset.id, api_) ; }
    };
    caj.addEventListener("pointerup", soltar);
    caj.addEventListener("pointercancel", () => { arr = null; caj.classList.remove("arrastra"); });
    caj.addEventListener("click", e => {
      const tg = e.target.closest(".oe-tg"); if (!tg) return; e.stopPropagation();
      const id = tg.dataset.tg, n = POR[id], antes = { x: n._x, y: n._y };
      if (st.abiertos.has(id)) cerrarRama(id); else st.abiertos.add(id);
      dibujar(); st.tx += (antes.x - n._x) * st.z; st.ty += (antes.y - n._y) * st.z; aplicar();   // la caja tocada queda quieta
    });
    const api_ = {
      dibujar, centrar, ajustar, resaltar,
      ir: id => { let x = POR[id]; const cad = []; while (x && x.padre) { cad.push(x.padre); x = POR[x.padre]; } cad.forEach(p => st.abiertos.add(p)); st.sel = id; dibujar(); centrar(id); },
    };
    root.append(caj);
    dibujar();
    requestAnimationFrame(() => ajustar());
    return api_;
  }
  function cerrarRama(id) { st.abiertos.delete(id); (HIJOS[id] || []).forEach(h => cerrarRama(h.id)); }

  // ================================================================ fichas
  function tablaMontos(filas) {
    return `<table class="mini"><tr><th></th><th>Mensual</th><th>Anual</th><th>USD mensual</th><th>USD anual</th></tr>${filas.map(([t, m, a, cl]) =>
      `<tr><td>${t}</td><td class="${cl || ""}">${M$(m)}</td><td class="${cl || ""}">${M$(a)}</td><td>${U$(m)}</td><td>${U$(a)}</td></tr>`).join("")}</table>`;
  }
  function ficha(id, L) {
    const n = POR[id]; if (!n) return;
    if (n.tipo === "mono") return fichaCaso(n.clave, L);
    const c = ventana("min(980px,96vw)"); c.classList.add("oe-ficha");
    const r = n.rama || {};
    const cad = []; let x = POR[n.padre]; while (x && x.tipo !== "raiz") { cad.unshift(x); x = POR[x.padre]; }
    const deps = HIJOS[id] || [];
    let h = `<h3>${esc(n.tipo === "vacante" ? "Vacante" : n.nombre)}</h3><div class="sub">${esc(n.puesto)}${n.centro_nombre ? " · " + esc(n.centro_nombre) : ""}${n.entidad ? " · " + esc(n.entidad) : ""}</div>`;
    if (cad.length) h += `<div class="sub oe-dep" style="margin-top:4px">Reporta a: ${cad.map(p => `<a data-ir="${esc(p.id)}">${esc(p.nombre)}</a>`).join(" › ")}</div>`;
    h += `<div class="bl">`;
    if (D.ve_montos) {
      if (n.tipo !== "raiz") h += `<div class="bx"><h4>Costo laboral propio</h4>${tablaMontos([["Costo para DESAB", n.reg_mes, n.reg_anual]])}
        ${n.bruto != null ? `<p class="t2" style="margin:6px 0 0">Bruto ${M$(n.bruto)} · neto ${M$(n.neto)} · percibe por todo concepto ${M$(n.percibe)} por mes.</p>` : ""}
        <p class="t2" style="margin:6px 0 0">${esc(n.fuente_txt || "")}</p></div>`;
      h += `<div class="bx"><h4>Toda la rama (${f.N(r.dot, 0)} personas${r.dot_enc ? `, de las cuales ≈ ${f.N(r.dot_enc, 0)} monotributistas` : ""})</h4>${tablaMontos([
        ["Registrado (en relación de dependencia)", r.reg_mes, r.reg_anual],
        ["Monotributistas recurrentes (facturado)", r.enc_fact_mes, r.enc_fact_anual],
        ["<b>Costo laboral real</b>", (r.reg_mes || 0) + (r.enc_fact_mes || 0), (r.reg_anual || 0) + (r.enc_fact_anual || 0)],
        ["Si se regularizan los monotributistas", (r.reg_mes || 0) + (r.enc_emp_mes || 0), (r.reg_anual || 0) + (r.enc_emp_anual || 0), "neg"]])}</div>`;
    } else h += `<div class="bx"><h4>Dotación</h4><p style="margin:0">${f.N(r.dot, 0)} personas en la rama. Los montos los ven quienes tienen acceso a las remuneraciones.</p></div>`;
    if (deps.length) h += `<div class="bx oe-dep"><h4>Dependencias directas (${deps.length})</h4><table class="mini">${deps.map(d => `<tr><td><a data-ir="${esc(d.id)}">${esc(d.tipo === "vacante" ? "Vacante" : d.nombre)}</a><br><span class="mut">${esc(d.puesto)}</span></td><td>${f.N((d.rama || {}).dot, 0)} pers.</td>${D.ve_montos ? `<td>${M$(v(d.rama, "reg") + v(d.rama, "enc_fact"))}${sufPer()}</td>` : ""}</tr>`).join("")}</table></div>`;
    h += `</div>`;
    c.innerHTML = h;
    c.querySelectorAll("[data-ir]").forEach(a => a.onclick = () => { c.cerrar(); L.ir(a.dataset.ir); ficha(a.dataset.ir, L); });
  }
  function fichaCaso(clave, L) {
    const k = (MO && MO.casos || []).find(x => x.clave === clave); if (!k) return toast("Caso no encontrado.");
    const c = ventana("min(1000px,96vw)"); c.classList.add("oe-ficha");
    const crit = k.criterios.map(x => `<li><b class="${x.ok === true ? "si" : x.ok === false ? "no" : "nd"}">${x.ok === true ? "✓" : x.ok === false ? "✗" : "?"}</b><span><b style="width:auto">${esc(x.k)}</b> · ${esc(x.txt)}</span></li>`).join("");
    const mx = Math.max(1, ...k.serie_usd.map(Math.abs));
    const ancla = POR[k.ancla];
    const ct = k.contingencia;
    let h = `<h3>${esc(k.nombre)}</h3><div class="sub">${k.origen === "cuenta" ? `Cuenta ${esc(k.cuenta)} · <b>estimación por cuenta contable</b> (≈ ${k.personas_est} personas)` : `Proveedor ${k.idprov}${k.cuit ? " · CUIT " + esc(k.cuit) : ""} · cuenta ${esc(k.cuenta)} ${esc(k.cuenta_nombre)}`}
      · ${esc((D.centros || {})[k.centro] || k.centro)} · depende de ${ancla ? `<a data-ir="${esc(ancla.id)}" style="color:var(--accent);cursor:pointer">${esc(ancla.nombre)}</a>` : "la Dirección"}</div>
      <div style="margin-top:6px"><span class="chip ${CLASE_CHIP[k.clase]}">${esc(MO.clases[k.clase])}</span> ${k.manual && k.manual.clase ? `<span class="mut">reclasificado a mano por ${esc(k.manual.usuario)} el ${f.fecha(k.manual.fecha)}: «${esc(k.manual.nota)}» (automático: ${esc(MO.clases[k.clase_auto])})</span>` : `<span class="mut">clase automática</span>`}</div>
      ${k.revisar ? `<div class="aviso" style="margin:8px 0 0"><b>A revisar:</b> ${esc(k.revisar)} RRHH o la Dirección deciden y lo reclasifican abajo.</div>` : ""}
      <div class="bl"><div class="bx"><h4>Criterios</h4><ul class="oe-crit">${crit}</ul>
        <h4 style="margin-top:10px">Facturado por mes (USD), ${f.mes(k.meses[0])} a ${f.mes(k.meses[k.meses.length - 1])}</h4>
        <div class="oe-spark">${k.serie_usd.map((s, i) => `<i class="${s < 0 ? "neg" : ""}" style="height:${Math.abs(s) / mx * 100}%" title="${f.mes(k.meses[i])}: ${f.N(s, 0)} USD"></i>`).join("")}</div></div>
      <div class="bx"><h4>Facturado contra costo como empleado</h4>${tablaMontos([["Facturado (mediana de los meses activos)", k.facturado_mes, k.facturado_anual],
        ["Costo si fuera empleado", k.costo_empleado_mes, k.costo_empleado_anual],
        ["Diferencia (cargas, SAC y vacaciones)", k.costo_empleado_mes - k.facturado_mes, k.diferencia_anual, "neg"]])}
        <p class="t2" style="margin:6px 0 0">Bruto equivalente ${M$(k.bruto_mes)} por mes; contribuciones ${f.P(k.tasa_contrib)} (tasa del centro), SAC y plus vacacional con los parámetros de Remuneraciones.</p></div>`;
    if (ct) h += `<div class="bx"><h4>Contingencia cuantificable (pesos de hoy, sin intereses)</h4><table class="mini">
        <tr><td>SAC y vacaciones no pagados (${ct.meses_sac_vac} meses)</td><td>${M$(ct.sac_vacaciones)}</td><td>${U$(ct.sac_vacaciones)}</td></tr>
        <tr><td>Contribuciones patronales no ingresadas (${ct.meses_seg_social} meses)</td><td>${M$(ct.contribuciones)}</td><td>${U$(ct.contribuciones)}</td></tr>
        <tr><td>Aportes personales no retenidos (${ct.meses_seg_social} meses)</td><td>${M$(ct.aportes)}</td><td>${U$(ct.aportes)}</td></tr>
        <tr><td>Indemnización por antigüedad, preaviso e integración si terminara hoy</td><td>${M$(ct.indemnizacion)}</td><td>${U$(ct.indemnizacion)}</td></tr>
        <tr><td><b>Total cuantificado</b></td><td><b>${M$(ct.total_cuantificado)}</b></td><td>${U$(ct.total_cuantificado)}</td></tr></table>
        <p class="t2" style="margin:6px 0 0">Desde ${f.mes(ct.inicio)} (${ct.meses_relacion} meses). ${esc(ct.nota)} Las multas y agravamientos los cuantifica el abogado.</p></div>`;
    if (MO.edita) h += `<div class="bx"><h4>Reclasificar (RRHH o Dirección)</h4><div class="oe-form">
        <label>Clase<select class="c" data-f="clase"><option value="">Automática (${esc(MO.clases[k.clase_auto])})</option>${Object.entries(MO.clases).map(([a, b]) => `<option value="${a}" ${k.manual && k.manual.clase === a ? "selected" : ""}>${esc(b)}</option>`).join("")}</select></label>
        <label>Depende de (opcional)<select class="c" data-f="reporta_a"><option value="">Según su centro de costo</option>${MO.personas.map(p => `<option value="${esc(p.id)}" ${k.manual && k.manual.reporta_a === p.id ? "selected" : ""}>${esc(p.nombre)} · ${esc(p.puesto)}</option>`).join("")}</select></label>
        <label style="grid-column:1/-1">Fundamento (queda registrado con tu usuario y la fecha)<textarea class="c" data-f="nota" rows="2">${esc((k.manual && k.manual.nota) || "")}</textarea></label></div>
        <button class="btn pri" style="margin-top:8px">Guardar</button></div>`;
    h += `</div>`;
    c.innerHTML = h;
    const a = c.querySelector("[data-ir]"); if (a && L) a.onclick = () => { c.cerrar(); L.ir(a.dataset.ir); };
    const b = c.querySelector(".btn.pri");
    if (b) b.onclick = async () => {
      const g = s => c.querySelector(`[data-f="${s}"]`).value;
      try { await api("/api/organizacion/monotributo/clase", { method: "POST", body: { clave: k.clave, clase: g("clase") || null, reporta_a: g("reporta_a") || null, nota: g("nota") } });
        toast("Reclasificación guardada."); c.cerrar(); UI.rutear(); } catch (e) { toast(e.message, 6000); }
    };
  }

  // ================================================================ secciones de monotributistas (sólo con remuneraciones)
  function seccionMono(root, L) {
    const T = MO.totales || {};
    if (MO.error) { root.append(el(`<div class="aviso">${esc(MO.error)}</div>`)); return; }
    const caja = el(`<div></div>`);
    const pintar = () => {
      const filas = MO.casos.filter(x => st.filtro === "todos" || (st.filtro === "revisar" ? x.revisar : x.clase === st.filtro));
      caja.innerHTML = "";
      caja.append(seg([["encubierto", `Empleados encubiertos (${T.encubiertos})`], ["servicio", `Servicios genuinos (${T.servicio})`], ["eventual", `Eventuales (${T.eventual})`], ["revisar", `A revisar (${T.revisar || 0})`], ["todos", "Todos"]], st.filtro, x => { st.filtro = x; pintar(); }));
      caja.append(tabla([
        { t: "Clase", k: "clase", fmt: (c, x) => `<span class="chip ${CLASE_CHIP[c]}">${esc(c)}</span>${x.manual && x.manual.clase ? " ✎" : ""}${x.revisar ? ` <span class="chip no" title="${esc(x.revisar)}">revisar</span>` : ""}` },
        { t: MO.fuente.tipo === "cuenta" ? "Cuenta contable" : "Proveedor", k: "nombre", x: 1, fmt: (s, x) => esc(s) + (x.origen === "cuenta" ? ` <span class="mut">${esc(x.cuenta)}</span>` : (x.cuit ? ` <span class="mut">${esc(x.cuit)}</span>` : "")) },
        { t: "Depende de", k: "ancla", fmt: a => esc((POR[a] || {}).nombre || "Dirección") },
        { t: "Meses", k: "meses_activos" }, { t: "Variación", k: "cv", fmt: c => c == null ? "–" : f.N(c, 2) },
        { t: "Pers.", k: "personas_est" }, { t: "USD/pers./mes", k: "por_persona_usd", fmt: x => f.N(x, 0) },
        { t: "Facturado/mes", k: "facturado_mes", fmt: M$ }, { t: "Como empleado/mes", k: "costo_empleado_mes", fmt: M$ },
        { t: "Diferencia/año", k: "diferencia_anual", fmt: x => `<span class="neg">${M$(x)}</span>` },
        { t: "Criterios", k: "criterios", fmt: cs => cs.map(c => `<span title="${esc(c.k + ": " + c.txt)}" class="${c.ok === true ? "pos" : c.ok === false ? "neg" : "mut"}">${c.ok === true ? "✓" : c.ok === false ? "✗" : "?"}</span>`).join(" ") }],
        filas, { alto: 460, clic: x => fichaCaso(x.clave, L) }));
    };
    pintar();
    root.append(card("Monotributistas: quién es empleado y quién presta un servicio", `${esc(MO.fuente.txt)} Ventana: ${f.mes(MO.meses[0])} a ${f.mes(MO.fin)}. Tocá una fila para ver los criterios, el costo como empleado y reclasificarla.`, caja));

    const C = T.contingencia || {};
    const ct = el(`<div><table class="t"><tbody>
      <tr><td>Diferencia por año si se regularizan (contribuciones, ART, SAC y vacaciones sobre lo facturado)</td><td class="neg">${M$(T.diferencia_anual)}</td><td>${U$(T.diferencia_anual)}</td></tr>
      <tr><td>SAC y vacaciones no pagados (hasta ${MO.umbrales.meses_dif_laborales} meses)</td><td>${M$(C.sac_vacaciones)}</td><td>${U$(C.sac_vacaciones)}</td></tr>
      <tr><td>Contribuciones patronales no ingresadas (hasta ${MO.umbrales.meses_seg_social} meses)</td><td>${M$(C.contribuciones)}</td><td>${U$(C.contribuciones)}</td></tr>
      <tr><td>Aportes personales no retenidos (ídem)</td><td>${M$(C.aportes)}</td><td>${U$(C.aportes)}</td></tr>
      <tr><td>Indemnización por antigüedad, preaviso e integración si las relaciones terminaran hoy</td><td>${M$(C.indemnizacion)}</td><td>${U$(C.indemnizacion)}</td></tr>
      <tr><td><b>Total cuantificado</b> (pesos de hoy, sin intereses ni multas)</td><td><b>${M$(C.total_cuantificado)}</b></td><td><b>${U$(C.total_cuantificado)}</b></td></tr></tbody></table>
      <h4 style="margin:14px 0 4px">Riesgos a cuantificar por el abogado laboralista</h4><ul style="margin:0;padding-left:18px">${MO.multas.map(m => `<li>${esc(m)}</li>`).join("")}</ul>
      <p class="t2">Base: los ${T.encubiertos} casos clasificados como empleados encubiertos (≈ ${f.N(T.personas_encubiertas, 0)} personas). ${MO.fuente.estimacion ? "Con la estimación por cuenta la antigüedad es la de la cuenta contable, no la de cada persona: la cifra es un orden de magnitud." : ""} No es un dictamen legal.</p></div>`);
    root.append(card("Contingencia laboral y previsional", "Lo que tiene base de cálculo se cuantifica; las multas y agravamientos quedan para el abogado.", ct));

    // ---------------- criterios editables y foto del ERP
    const U = MO.umbrales_def;
    const pr = el(`<div><div class="oe-form">${Object.entries(U).map(([k, p]) => `<label title="${esc(p.txt)}">${esc(p.txt)}${p.editado ? ` ✎ <span class="mut">${esc(p.usuario || "")} ${f.fecha(p.fecha)}</span>` : ""}<input class="c" data-k="${k}" value="${esc(p.v)}" ${MO.edita ? "" : "disabled"}></label>`).join("")}</div>
      ${MO.edita ? `<button class="btn pri" style="margin-top:8px">Guardar criterios</button> <button class="btn" data-x="def" style="margin-top:8px">Volver a los valores por defecto</button>` : ""}</div>`);
    const guardar = async def => {
      const b = {}; pr.querySelectorAll("input").forEach(i => b[i.dataset.k] = def ? null : i.value.trim());
      try { await api("/api/organizacion/monotributo/umbrales", { method: "POST", body: { umbrales: b } }); toast("Criterios guardados."); UI.rutear(); } catch (e) { toast(e.message, 6000); }
    };
    if (MO.edita) { pr.querySelector(".btn.pri").onclick = () => guardar(false); pr.querySelector("[data-x=def]").onclick = () => guardar(true); }
    const ex = el(`<div><p class="t2" style="margin-top:0">${MO.fuente.tipo === "proveedor" ? esc(MO.fuente.txt) + "." : "Todavía no hay foto por proveedor: se usa la estimación por cuenta contable."}
      La detección por proveedor lee del ERP (sólo lectura) lo imputado a honorarios y comisiones por proveedor y mes, su CUIT, su condición frente al IVA y la numeración de sus facturas. Necesita la red de DESAB o la VPN.
      También se corre desde la PC: <code>python -m organizacion.monotributo extraer</code>.</p>
      ${MO.edita ? `<button class="btn pri">Detectar por proveedor en el ERP</button>` : ""}<div class="res"></div></div>`);
    const res = ex.querySelector(".res");
    const mostrar = E => { if (!E || !E.inicio) return; res.innerHTML = `<div class="aviso ${E.error ? "" : "info"}" style="margin-top:8px">${E.corriendo ? "Leyendo el ERP…" : E.error ? "No se pudo leer el ERP." : "Lectura terminada."} ${esc(E.inicio || "")}${E.fin ? " → " + esc(E.fin) : ""}</div><div class="oe-log">${esc((E.log || []).join("\n"))}</div>`; };
    mostrar(MO.extraccion);
    const seguir = async () => { try { const m = await api("/api/organizacion/monotributo"); mostrar(m.extraccion); if (m.extraccion.corriendo) setTimeout(seguir, 4000); else if (!m.extraccion.error) { toast("Foto por proveedor lista."); UI.rutear(); } } catch (e) { toast(e.message); } };
    if (MO.extraccion && MO.extraccion.corriendo) setTimeout(seguir, 4000);
    const bx = ex.querySelector(".btn.pri");
    if (bx) bx.onclick = async () => { try { mostrar(await api("/api/organizacion/monotributo/extraer", { method: "POST", body: { meses: 24 } })); setTimeout(seguir, 4000); } catch (e) { toast(e.message, 6000); } };
    const fila = el(`<div class="fila f2"></div>`);
    fila.append(card("Criterios de la detección", "Editables por RRHH y Dirección; cada cambio queda registrado.", pr), card("Detección por proveedor", "", ex));
    root.append(fila);
  }

  // ================================================================ vista
  UI.vista({ id: "org-esquema", grupo: "Organización", modulo: "organizacion", despues: "org-mapa", titulo: "Organigrama en esquema", icono: "gente", filtros: [],
    sub: "Cajas y líneas por dependencia · abrí y cerrá cada rama · costo laboral propio y de la rama, con los monotributistas que en la práctica son empleados",
    render: async root => {
      D = await api("/api/organizacion/organigrama"); MO = D.monotributo;
      D.centros = {}; D.nodos.forEach(n => { if (n.centro) D.centros[n.centro] = n.centro_nombre; });
      indexar();
      const T = D.totales;
      if (D.ve_montos && T) {
        const MT = (MO && MO.totales) || {};
        root.insertAdjacentHTML("beforeend", kpis([
          { l: "Masa laboral registrada", v: M$(T.registrada_mes) + " /mes", s: `${U$(T.registrada_anual)} por año · ${f.N(T.dotacion_registrada, 0)} personas · ${f.mes(D.mes)}`, ayuda: "Personas del organigrama (Remuneraciones) más el costo de los centros que no tiene persona asignada. Incluye la provisión de SAC y vacaciones." },
          { l: "Monotributistas recurrentes", v: `${f.N(MT.encubiertos || 0, 0)} casos · ≈ ${f.N(T.dotacion_encubierta, 0)} pers.`, s: `facturan ${M$(T.encubierta_fact_mes)} /mes · ${U$(T.encubierta_fact_anual)} por año${MT.revisar ? ` · ${MT.revisar} casos a revisar` : ""}`, tono: (MT.encubiertos || 0) ? "av" : "" },
          { l: "Masa laboral real", v: M$(T.real_mes) + " /mes", s: `${U$(T.real_anual)} por año · regularizada ${U$(T.regularizada_anual)}`, ayuda: "Registrada + lo facturado por los monotributistas que en la práctica son empleados. Regularizada: con el costo que tendrían como empleados." },
          { l: "Contingencia cuantificable", v: U$((MT.contingencia || {}).total_cuantificado), s: `diferencia de ${U$(MT.diferencia_anual)} por año si se regularizan`, tono: "av", ayuda: "SAC y vacaciones, aportes y contribuciones no ingresados e indemnización por antigüedad; sin intereses ni multas." }]));
        if (MO && MO.aviso) root.append(el(`<div class="aviso" style="margin-bottom:10px"><b>Estimación.</b> ${esc(MO.aviso)}</div>`));
      } else root.append(el(`<div class="aviso info" style="margin-bottom:10px">Ves el esquema sin montos: el costo laboral y los monotributistas los ven quienes tienen acceso a las remuneraciones.</div>`));

      const barra = el(`<div class="oe-barra"><input class="c" list="oe-lista" placeholder="Buscar persona, puesto o sucursal y Enter…"><datalist id="oe-lista">${D.nodos.filter(n => n.tipo !== "raiz").map(n => `<option value="${esc(n.tipo === "vacante" ? "Vacante · " + n.puesto : n.nombre)}">${esc(n.puesto)}</option>`).join("")}</datalist></div>`);
      root.append(barra);
      const L = lienzo(root);
      const niveles = seg([["2", "Directores"], ["3", "Gerencias"], ["4", "Jefaturas"], ["9", "Todo"]], "", x => { abrirHasta(+x); L.dibujar(); L.ajustar(); });
      const per = seg([["mes", "Mensual"], ["anual", "Anual"]], st.per, x => { st.per = x; L.dibujar(); });
      barra.append(niveles);
      if (D.ve_montos) {
        barra.append(per);
        const mb = el(`<label class="mut" style="display:flex;gap:6px;align-items:center;font-size:12.5px"><input type="checkbox" ${st.mono ? "checked" : ""}> Monotributistas y costo sin persona</label>`);
        mb.querySelector("input").onchange = e => { st.mono = e.target.checked; L.dibujar(); }; barra.append(mb);
      }
      const imp = el(`<button class="btn">Imprimir</button>`); imp.onclick = () => window.print(); barra.append(imp);
      const inp = barra.querySelector("input");
      let t;
      const buscar = ir => {
        st.q = inp.value; L.resaltar();
        if (!ir || !st.q.trim()) return;
        const q = norm(st.q);
        const n = D.nodos.find(x => norm(x.nombre) === q || norm("Vacante · " + x.puesto) === q) || D.nodos.find(x => x.tipo !== "raiz" && norm([x.nombre, x.puesto, x.area, x.centro_nombre].join(" ")).includes(q));
        if (!n) return toast("Sin coincidencias.");
        L.ir(n.id); st.q = inp.value; L.resaltar();
      };
      inp.oninput = () => { clearTimeout(t); t = setTimeout(() => buscar(D.nodos.some(x => norm(x.nombre) === norm(inp.value))), 200); };
      inp.onkeydown = e => { if (e.key === "Enter") buscar(true); };
      root.append(el(`<p class="t2" style="margin:6px 2px 14px">Arrastrá para moverte · rueda para desplazarte y Ctrl + rueda para acercar · <b>+ / −</b> abre o cierra las dependencias · tocá una caja para ver el detalle.${D.ve_montos ? ` Los montos son de ${f.mes(D.mes)} (${esc(D.fuente_rem || "")}); en USD al tipo de cambio de la contabilidad del mes (${f.N(D.tc, 0)}). «Rama» = la persona más todas sus dependencias, incluidos los monotributistas recurrentes (●).` : ""}</p>`));
      if (D.ve_montos && MO) seccionMono(root, L);
    } });
})();
