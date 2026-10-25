/* Tesorería · Cash flow directo: conceptos × días para cada banco, la caja, la cartera de valores y el consolidado.
   Drill-down de lo más agrupado a lo más detallado: partida › rubro › familia › subfamilia (el medio de pago) › cuenta (cliente,
   proveedor, corredor o cuenta contable) › operación (clic en una celda: los comprobantes del sistema en los días pasados, las
   partidas proyectadas, las ediciones y las reasignaciones en los futuros). Los días pasados vienen del mayor y no se tocan;
   los futuros se editan o se reasignan (a otro día, otra cuenta propia u otro medio) en un banco, la caja o la cartera.
   Datos: /api/tesoreria/directo. USD. */
"use strict";
(function () {
  const { $, $$, api, toast, el, card, grafDiv, kpis, seg, f, esc, col } = UI;

  const css = `
  .cf-top{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center;margin-bottom:12px}
  .cf-top select,.cf-top input[type=month]{background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:5px 9px;min-height:32px;color:var(--text);font-size:13px;max-width:380px}
  .cf-top .lbl{font-size:11.5px;color:var(--text-2)}
  .cf-top label.chk{display:flex;gap:6px;align-items:center;font-size:12.5px;color:var(--text-2)}
  .cf-wrap{overflow:auto;max-height:78vh;border:1px solid var(--line);border-radius:12px;background:var(--surface)}
  .cf{border-collapse:separate;border-spacing:0;font-size:12px;width:max-content;min-width:100%;font-variant-numeric:tabular-nums}
  .cf th,.cf td{padding:4px 8px;border-bottom:1px solid var(--line);border-right:1px solid var(--line);height:27px;white-space:nowrap;text-align:right}
  .cf thead th{position:sticky;top:0;z-index:3;background:var(--surface-2);text-align:center;font-weight:600;color:var(--text-2);font-size:11px}
  .cf thead tr:nth-child(2) th{top:27px}
  .cf th.cf-esq{left:0;z-index:5;text-align:left;min-width:340px}
  .cf td.cf-nom{position:sticky;left:0;background:var(--surface);z-index:2;text-align:left;min-width:340px;max-width:420px;overflow:hidden;text-overflow:ellipsis}
  .cf tr.cf-c td.cf-nom{font-weight:550}
  .cf tr.cf-s td{color:var(--text-2);font-size:11.5px;height:24px}
  .cf tr.cf-s td.cf-nom{font-weight:400}
  .cf tr.cf-g td{background:var(--surface-2);font-weight:650;color:var(--text)}
  .cf tr.cf-g td.cf-nom{background:var(--surface-2)}
  .cf tr.cf-r td{font-weight:620}
  .cf tr.cf-f td.cf-nom{font-weight:580}
  .cf td.cf-aj{box-shadow:inset -3px 0 0 var(--accent-2)}
  .cf td.cf-edit.cf-aj{box-shadow:inset 3px 0 0 var(--warning),inset -3px 0 0 var(--accent-2)}
  .cf-niv{display:flex;gap:6px;align-items:center}
  dialog.cfdlg select{background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:6px 10px;min-height:34px;color:var(--text)}
  .cf-op td{vertical-align:top}.cf-op .dentro{opacity:.55}
  .cf-tag{display:inline-block;border-radius:999px;padding:0 7px;font-size:10.5px;white-space:nowrap}
  .cf-tag.real{background:var(--surface-2)}.cf-tag.proyectado{background:var(--accent-bg)}
  .cf-tag.edicion{background:color-mix(in srgb,var(--warning) 22%,transparent)}.cf-tag.ajuste{background:color-mix(in srgb,var(--accent-2) 22%,transparent)}
  .cf tr.cf-saldo td{font-weight:700;border-top:2px solid var(--text-2)}
  .cf tr.cf-memo td{color:var(--muted);font-style:italic}
  .cf .tg{display:inline-block;width:16px;cursor:pointer;color:var(--accent-2);user-select:none}
  .cf .tg0{display:inline-block;width:16px}
  .cf .nsub{color:var(--muted);font-size:11px;margin-left:5px;font-weight:400}
  .cf td.pas{background:color-mix(in srgb,var(--surface-2) 55%,var(--surface))}
  .cf tr.cf-s td.pas{background:color-mix(in srgb,var(--surface-2) 35%,var(--surface))}
  .cf td.clic{cursor:pointer}
  .cf td.clic:hover{outline:2px solid var(--accent-2);outline-offset:-2px}
  .cf td.cf-edit{box-shadow:inset 3px 0 0 var(--warning)}
  .cf td.neg{color:var(--neg)}
  .cf td.cero{color:var(--muted)}
  .cf td.finde{background:repeating-linear-gradient(45deg,transparent 0 4px,var(--surface-2) 4px 6px)}
  .cf td.hoy,.cf th.hoy{box-shadow:inset 0 -3px 0 var(--accent-2)}
  .cf td.bajo{background:color-mix(in srgb,var(--critical) 14%,var(--surface))!important;color:var(--critical)}
  .cf-leg{display:flex;gap:16px;flex-wrap:wrap;font-size:11.5px;color:var(--text-2);margin:8px 0 0}
  .cf-leg i{display:inline-block;width:12px;height:12px;border-radius:3px;vertical-align:-2px;margin-right:4px;border:1px solid var(--line)}
  #cf-tip{position:fixed;display:none;z-index:95;background:var(--surface);color:var(--text);border:1px solid var(--line-2);border-radius:9px;box-shadow:0 8px 26px rgba(0,0,0,.2);padding:10px 12px;font-size:12px;max-width:440px;pointer-events:none}
  #cf-tip .r{display:flex;justify-content:space-between;gap:12px}#cf-tip .r span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #cf-tip .h{color:var(--muted);font-size:11px}#cf-tip .v{font-size:15px;font-weight:700;margin:2px 0 4px}
  dialog.cfdlg{border:1px solid var(--line-2);border-radius:14px;background:var(--surface);color:var(--text);max-width:min(900px,96vw);width:100%;padding:0;box-shadow:0 18px 50px rgba(0,0,0,.25)}
  dialog.cfdlg.chico{max-width:480px}
  dialog.cfdlg::backdrop{background:rgba(10,15,25,.42)}
  dialog.cfdlg .bd{padding:16px 18px;display:grid;gap:10px;max-height:72vh;overflow:auto}
  dialog.cfdlg label{display:flex;flex-direction:column;gap:3px;font-size:12px;color:var(--text-2)}
  dialog.cfdlg input{background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:6px 10px;min-height:34px;color:var(--text)}
  dialog.cfdlg .ft{padding:10px 18px;border-top:1px solid var(--line);display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap}
  .cf-est{display:inline-block;border-radius:999px;padding:0 7px;font-size:10.5px;background:color-mix(in srgb,var(--warning) 22%,transparent);color:var(--text)}
  `;
  document.head.append(el(`<style id="cf-css">${css}</style>`));
  const tip = el(`<div id="cf-tip"></div>`); document.body.append(tip);
  const dlg = el(`<dialog class="cfdlg"><div class="bd"></div><div class="ft"></div></dialog>`); document.body.append(dlg);

  const NF = (a, b) => new Intl.NumberFormat("es-AR", { minimumFractionDigits: a, maximumFractionDigits: b });
  const fk = v => (v == null || Math.abs(v) < 0.5) ? "·" : NF(0, 0).format(v / 1e3);                    // miles de USD
  const fu = v => v == null || isNaN(v) ? "–" : Math.abs(v) >= 1e6 ? NF(2, 2).format(v / 1e6) + " M USD" : NF(0, 1).format(v / 1e3) + " mil USD";
  const fd = s => new Date(String(s).slice(0, 10) + "T12:00").toLocaleDateString("es-AR", { weekday: "short", day: "2-digit", month: "2-digit" });
  const DIAS = ["lu", "ma", "mi", "ju", "vi", "sá", "do"];
  const ABRE = { clientes: "por cliente", proveedores: "por proveedor", corredores: "por corredor", cuentas: "por cuenta" };
  const NIVELES = [[1, "Partida"], [2, "Rubro"], [3, "Familia"], [4, "Subfamilia"], [5, "Cuenta"]];
  const TIPO_OP = { real: "Real", proyectado: "Proyectado", edicion: "Edición", ajuste: "Reasignación" };

  const S = { modo: "semanas", mes: new Date().toISOString().slice(0, 7), ent: "consolidado", cartera: true, nivel: 4, tog: {}, D: null };
  try { Object.assign(S, JSON.parse(localStorage.getItem("desab.cfdirecto3") || "{}"), { D: null }); } catch (e) { }
  const guardar = () => { try { localStorage.setItem("desab.cfdirecto3", JSON.stringify({ modo: S.modo, mes: S.mes, ent: S.ent, cartera: S.cartera, nivel: S.nivel, tog: S.tog })); } catch (e) { } };
  // un nodo de profundidad d (1 partida … 4 subfamilia) muestra a sus hijos si se abrió a mano o si el nivel elegido es más profundo
  const abierto = (k, d) => (k in S.tog) ? S.tog[k] : d < S.nivel;

  const traer = () => api("/api/tesoreria/directo?" + (S.modo === "mes" ? "mes=" + S.mes : "semanas=4") + "&ent=" + encodeURIComponent(S.ent) + "&cartera=" + (S.cartera ? 1 : 0));

  function cabecera(D, root, repintar) {
    const c = el(`<div class="cf-top"></div>`);
    c.append(seg([["semanas", "Próximas 4 semanas"], ["mes", "Mes"]], S.modo, v => { S.modo = v; guardar(); repintar(); }));
    const mi = el(`<input type="month" value="${S.mes}" min="${String((D.directo || {}).apertura || "2024-07-01").slice(0, 7)}" title="Cualquier mes desde ${f.fecha((D.directo || {}).apertura || "2024-07-01")}: lo pasado viene del sistema, lo futuro es proyectado y editable">`);
    mi.onchange = () => { if (!mi.value) return; S.mes = mi.value; S.modo = "mes"; guardar(); repintar(); };
    const mover = k => { const [y, m] = (S.mes || D.hoy.slice(0, 7)).split("-").map(Number); const d = new Date(y, m - 1 + k, 1); S.mes = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0"); S.modo = "mes"; guardar(); repintar(); };
    const ant = el(`<button class="btn chico" title="Mes anterior">‹</button>`), sig = el(`<button class="btn chico" title="Mes siguiente">›</button>`);
    ant.onclick = () => mover(-1); sig.onclick = () => mover(1);
    c.append(ant, mi, sig);
    const sel = el(`<select></select>`);
    [["consolidado", "Consolidado"]].concat(D.entidades.map(e => [e.id, e.nombre])).forEach(([v, t]) => sel.append(el(`<option value="${esc(v)}" ${v === D.ent ? "selected" : ""}>${esc(t)}</option>`)));
    sel.onchange = () => { S.ent = sel.value; guardar(); repintar(); };
    c.append(el(`<span class="lbl">Cuenta</span>`), sel);
    if (D.ent === "consolidado") {
      const ch = el(`<label class="chk" title="Con la cartera, los cheques entran el día que se reciben y salen cuando se endosan o se depositan. Sin la cartera, el consolidado es sólo caja y bancos."><input type="checkbox" ${S.cartera ? "checked" : ""}>Incluir la cartera de valores</label>`);
      $("input", ch).onchange = ev => { S.cartera = ev.target.checked; guardar(); repintar(); };
      c.append(ch);
    }
    const niv = el(`<span class="cf-niv"><span class="lbl" title="Abre la grilla hasta ese nivel, de lo más agrupado a lo más detallado. ▸ abre o cierra una fila; clic en una celda muestra las operaciones">Abrir hasta</span></span>`);
    niv.append(seg(NIVELES.map(([v, t]) => [String(v), t]), String(S.nivel), v => { S.nivel = +v; S.tog = {}; guardar(); repintar(true); }));
    c.append(niv);
    const nc = Object.values(D.cambios || {}).reduce((a, x) => a + x.n, 0);
    if (D.edita) { const rb = el(`<button class="btn chico" ${nc ? "" : "disabled"} title="Vuelve lo futuro a lo que estima el sistema (borra ediciones y reasignaciones)">⟲ Restablecer${nc ? ` (${nc} ${nc === 1 ? "cambio" : "cambios"})` : ""}</button>`);
      rb.onclick = () => restablecer(D, repintar); c.append(rb); }
    if (D.edita) { const b = el(`<button class="btn chico" title="Relee del sistema lo real de bancos, caja y cartera (no toma una foto nueva)">↻ Releer lo real</button>`);
      b.onclick = async () => { b.disabled = true; b.textContent = "Leyendo…"; try { const r = await api("/api/tesoreria/directo/actualizar", { method: "POST", body: {} }); toast(`Lo real llega hasta el ${f.fecha(r.hasta)}`); repintar(); } catch (e) { toast(e.message, 8000); b.disabled = false; b.textContent = "↻ Releer lo real"; } };
      c.append(b); }
    c.append(el(`<span class="lbl">Del ${f.fecha(D.desde)} al ${f.fecha(D.hasta)} · hoy ${f.fecha(D.hoy)} · USD (TC ${Number(D.tc).toLocaleString("es-AR")})${D.demo ? ' · <span class="demo">DEMO</span>' : ""}</span>`));
    root.append(c);
  }

  function resumen(D, V, root) {
    const n = D.fechas.length, hoyI = D.fechas.indexOf(D.hoy), desdeI = hoyI < 0 ? (D.fechas[0] > D.hoy ? 0 : n) : hoyI;
    const fut = D.fechas.map((_, i) => i).filter(i => i >= desdeI);
    const sumG = g => D.conceptos.filter(c => c.grupo === g && V.filas[c.id]).reduce((a, c) => a + fut.reduce((b, i) => b + V.filas[c.id][i], 0), 0);
    const min = Math.min(...V.saldo), iMin = V.saldo.indexOf(min);
    root.insertAdjacentHTML("beforeend", kpis([
      { l: "Saldo al inicio del período", v: fu(V.saldo_inicial), s: "al " + f.fecha(D.fechas[0]) },
      { l: "Saldo mínimo del período", v: fu(min), s: "el " + fd(D.fechas[iMin]), vc: min < 0 ? "neg" : "", tono: min < 0 ? "neg" : "" },
      { l: "Saldo al final", v: fu(V.saldo[n - 1]), s: "al " + f.fecha(D.fechas[n - 1]), vc: V.saldo[n - 1] < 0 ? "neg" : "" },
      { l: "Entra (proyectado)", v: fu(sumG("ingresos")), s: `${fut.length} días hacia adelante` },
      { l: "Sale (proyectado)", v: fu(-sumG("egresos")), s: "sin movimientos internos" },
    ]));
  }

  // partida › rubro › familia › subfamilia (concepto): sólo lo que tiene movimiento en la vista
  function arbol(D, V) {
    return D.grupos.map(([gid, gn]) => {
      const cs = D.conceptos.filter(c => c.grupo === gid && V.filas[c.id]);
      const rubros = D.rubros.map(r => ({ ...r, fams: D.familias.filter(x => x.rubro === r.id).map(x => ({ ...x, cs: cs.filter(c => c.familia === x.id) })).filter(x => x.cs.length) })).filter(r => r.fams.length);
      return { id: gid, n: gn, cs, rubros };
    }).filter(g => g.cs.length);
  }

  function grilla(D, V, root, repintar) {
    const n = D.fechas.length, esCons = D.ent === "consolidado";
    const esPas = i => D.fechas[i] < D.hoy;
    const conc = Object.fromEntries(D.conceptos.map(c => [c.id, c]));
    const suma = cs => D.fechas.map((_, i) => cs.reduce((a, c) => a + V.filas[c.id][i], 0));
    const marcaAj = new Set(Object.keys(V.ajustado || {}).map(k => { const p = k.split("|"); return p[0] + "|" + p[p.length - 1]; }));
    const info = {};          // fila -> nombre y desglose para el tooltip de las filas agrupadas
    let nfila = 0;
    let h = `<div class="cf-wrap"><table class="cf"><thead><tr><th class="cf-esq" rowspan="2">Concepto (miles de USD)</th>`;
    D.fechas.forEach(fch => h += `<th class="${fch === D.hoy ? "hoy" : ""}" title="${fd(fch)}">${fch.slice(8, 10)}</th>`);
    h += `<th rowspan="2" style="background:var(--surface-2)">Total</th></tr><tr>`;
    D.fechas.forEach(fch => h += `<th style="font-weight:400">${DIAS[(new Date(fch + "T12:00").getDay() + 6) % 7]}</th>`);
    h += `</tr></thead><tbody>`;
    const celda = (v, i, c, sub, rid) => {
      const cls = [esPas(i) ? "pas" : "fut", D.habil[i] ? "" : "finde", D.fechas[i] === D.hoy ? "hoy" : "", v < -0.5 ? "neg" : "", Math.abs(v) < 0.5 ? "cero" : ""];
      if (c) {
        const editable = !esPas(i) && !esCons && D.edita && sub !== "Rotros" && sub !== "Rajuste";
        if (editable || Math.abs(v) >= 0.5) cls.push("clic");
        if (V.editado[`${c}|${sub || ""}|${D.fechas[i]}`]) cls.push("cf-edit");
        if (sub ? (V.ajustado || {})[`${c}|${sub}|${D.fechas[i]}`] : marcaAj.has(`${c}|${D.fechas[i]}`)) cls.push("cf-aj");
      }
      return `<td class="${cls.filter(Boolean).join(" ")}" ${c ? `data-c="${c}" data-s="${esc(sub || "")}"` : `data-r="${rid}"`} data-i="${i}">${fk(v)}</td>`;
    };
    const fila = (nombre, vals, cls, nivel, c = null, sub = null, hijos = null) => {
      const rid = "r" + (nfila++);
      if (hijos) info[rid] = { n: String(nombre).replace(/<[^>]+>/g, ""), hijos };
      return `<tr class="${cls}"><td class="cf-nom" style="padding-left:${8 + 15 * (nivel - 1)}px" title="${esc(String(nombre).replace(/<[^>]+>/g, ""))}">${nombre}</td>` +
        vals.map((v, i) => celda(v, i, c, sub, rid)).join("") + `<td style="font-weight:600">${fk(vals.reduce((a, b) => a + b, 0))}</td></tr>`;
    };
    const tg = (k, ab, hay) => hay ? `<span class="tg" data-tg="${esc(k)}" data-ab="${ab ? 1 : 0}">${ab ? "▾" : "▸"}</span>` : `<span class="tg0"></span>`;
    const filaConcepto = (c, nivel, nombre) => {      // subfamilia (o familia de un solo medio) y sus cuentas
      const subs = V.subs[c.id] || [], k = "c:" + c.id, ab = abierto(k, 4);
      h += fila(`${tg(k, ab, subs.length)}${esc(nombre || c.n)}${subs.length ? `<span class="nsub">${subs.length} ${ABRE[c.abre] || ""}</span>` : ""}`, V.filas[c.id], "cf-c", nivel, c.id, "");
      if (ab) subs.forEach(s => h += fila(esc(s.n), s.v, "cf-s", nivel + 1, c.id, s.k));
    };
    h += fila("Saldo inicial", D.fechas.map((_, i) => i === 0 ? V.saldo_inicial : V.saldo[i - 1]), "cf-saldo", 1);
    arbol(D, V).forEach(g => {
      const kg = "g:" + g.id, abg = abierto(kg, 1);
      h += fila(`${tg(kg, abg, true)}${esc(g.n)}`, suma(g.cs), "cf-g", 1, null, null, g.rubros.map(r => ({ n: r.n, v: suma(r.fams.flatMap(x => x.cs)) })));
      if (!abg) return;
      g.rubros.forEach(r => {
        const kr = `r:${g.id}:${r.id}`, abr = abierto(kr, 2), csr = r.fams.flatMap(x => x.cs);
        h += fila(`${tg(kr, abr, true)}${esc(r.n)}`, suma(csr), "cf-r", 2, null, null, r.fams.map(x => ({ n: x.n, v: suma(x.cs) })));
        if (!abr) return;
        r.fams.forEach(x => {
          if (x.cs.length === 1) { filaConcepto(x.cs[0], 3, x.cs[0].n); return; }     // un solo medio: la familia es la subfamilia
          const kf = `f:${g.id}:${x.id}`, abf = abierto(kf, 3);
          h += fila(`${tg(kf, abf, true)}${esc(x.n)}<span class="nsub">${x.cs.length} medios</span>`, suma(x.cs), "cf-f", 3, null, null, x.cs.map(c => ({ n: c.n, v: V.filas[c.id] })));
          if (abf) x.cs.forEach(c => filaConcepto(c, 4));
        });
      });
    });
    h += fila("Saldo final", V.saldo, "cf-saldo", 1);
    const memo = { memo_nocaja_cob: "Cobros que no son caja (certificados de granos y otros)", memo_nocaja_pag: "Pagos que no son caja (compensaciones, retenciones)" };
    Object.entries(memo).forEach(([k, t]) => { const v = (V.memo || {})[k] || []; if (v.some(x => Math.abs(x) > 0.5)) h += fila("<span class='mut'>Memo · " + t + "</span>", v, "cf-memo", 1); });
    h += `</tbody></table></div>`;
    const w = el(h);
    $$("tr.cf-saldo", w).forEach((tr, k) => { if (k === 1) $$("td", tr).forEach((td, i) => { if (i > 0 && i <= n && V.saldo[i - 1] < 0) td.classList.add("bajo"); }); });
    $$("[data-tg]", w).forEach(t => t.onclick = () => { S.tog[t.dataset.tg] = t.dataset.ab !== "1"; guardar(); repintar(true); });
    const ver = (ev, t) => { tip.innerHTML = t; tip.style.display = "block"; tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 460) + "px"; tip.style.top = Math.min(ev.clientY + 14, window.innerHeight - 220) + "px"; };
    $$("td[data-r]", w).forEach(td => {
      const x = info[td.dataset.r]; if (!x) return;
      const i = +td.dataset.i;
      td.onmousemove = ev => ver(ev, `<div class="h">${esc(x.n)} · ${fd(D.fechas[i])} · ${esPas(i) ? "real del sistema" : "proyectado"}</div><div class="v">${fu(x.hijos.reduce((a, y) => a + y.v[i], 0))}</div>` +
        x.hijos.filter(y => Math.abs(y.v[i]) >= 0.5).sort((a, b) => Math.abs(b.v[i]) - Math.abs(a.v[i])).map(y => `<div class="r"><span>${esc(y.n)}</span><b>${fu(y.v[i])}</b></div>`).join("") +
        `<div class="h" style="margin-top:6px">▸ abre la fila.</div>`);
      td.onmouseleave = () => tip.style.display = "none";
    });
    $$("td[data-c]", w).forEach(td => {
      const c = td.dataset.c, sub = td.dataset.s, i = +td.dataset.i;
      td.onmousemove = ev => {
        const fch = D.fechas[i], cc = conc[c];
        const val = sub ? ((V.subs[c] || []).find(s => s.k === sub) || { v: [] }).v[i] : V.filas[c][i];
        const nomSub = sub ? ((V.subs[c] || []).find(s => s.k === sub) || {}).n : "";
        let t = `<div class="h">${esc(cc.n)}${nomSub ? " · " + esc(nomSub) : ""} · ${fd(fch)} · ${esPas(i) ? "real del sistema" : "proyectado"}</div><div class="v">${fu(val)}</div>`;
        const ed = V.editado[`${c}|${sub || ""}|${fch}`];
        if (ed) t += `<div class="h">Editado por ${esc(ed.usuario || "")}${ed.nota ? ": " + esc(ed.nota) : ""}</div>`;
        const aj = sub ? (V.ajustado || {})[`${c}|${sub}|${fch}`] : null;
        if (aj) t += aj.map(a => `<div class="h">Reasignado por ${esc(a.usuario || "")}: ${fu(a.importe)}${a.nota ? " · " + esc(a.nota) : ""}</div>`).join("");
        if (!sub) { const top = (V.subs[c] || []).filter(s => Math.abs(s.v[i]) >= 0.5).sort((a, b) => Math.abs(b.v[i]) - Math.abs(a.v[i])).slice(0, 8);
          t += top.map(s => `<div class="r"><span>${esc(s.n)}</span><b>${fu(s.v[i])}</b></div>`).join(""); }
        if (td.classList.contains("clic")) t += `<div class="h" style="margin-top:6px">Clic: ver las operaciones${!esPas(i) && !esCons && D.edita ? ", editar o reasignar" : ""}.</div>`;
        ver(ev, t);
      };
      td.onmouseleave = () => tip.style.display = "none";
      if (td.classList.contains("clic")) td.onclick = () => { tip.style.display = "none"; detalle(D, V, c, sub, i, repintar); };
    });
    root.append(w);
    root.append(el(`<div class="cf-leg"><span><i style="background:color-mix(in srgb,var(--surface-2) 55%,var(--surface))"></i>Real del sistema (no se edita)</span><span><i style="background:var(--surface)"></i>Proyectado</span><span><i style="box-shadow:inset 3px 0 0 var(--warning)"></i>Editado a mano</span><span><i style="box-shadow:inset -3px 0 0 var(--accent-2)"></i>Reasignado</span><span><i style="background:color-mix(in srgb,var(--critical) 14%,var(--surface))"></i>Saldo negativo</span><span>▸ abre la fila · clic en una celda: operaciones, editar o reasignar</span></div>`));
  }

  // nivel operación: de qué comprobantes (pasado) o partidas (futuro) sale la celda, y desde acá se edita o se reasigna
  async function detalle(D, V, c, sub, i, repintar) {
    const fch = D.fechas[i], cc = D.conceptos.find(x => x.id === c), esCons = D.ent === "consolidado", pas = fch < D.hoy;
    const s = sub ? (V.subs[c] || []).find(x => x.k === sub) : null;
    const actual = s ? s.v[i] : V.filas[c][i];
    const ent = D.entidades.find(e => e.id === D.ent);
    const editable = !pas && !esCons && D.edita && sub !== "Rotros" && sub !== "Rajuste";
    dlg.classList.remove("chico");
    const cab = `<b>${esc(esCons ? (D.con_cartera ? "Consolidado" : "Consolidado sin la cartera") : ent.nombre)}</b><div class="mut" style="font-size:12.5px">${esc(cc.n)}${s ? " · <b>" + esc(s.n) + "</b>" : " · todas las cuentas"} · ${fd(fch)} · ${pas ? "real del sistema" : "proyectado"} · <b>${fu(actual)}</b></div>`;
    $(".bd", dlg).innerHTML = cab + `<div class="mut">Buscando las operaciones…</div>`;
    $(".ft", dlg).innerHTML = `${cc.cheques ? '<button class="btn chico" id="cf-ver" style="margin-right:auto">Ver cheques</button>' : ""}` +
      `${editable ? '<button class="btn chico" id="cf-ed">Editar el importe</button>' : ""}${editable && s ? '<button class="btn chico" id="cf-ra">Reasignar…</button>' : ""}<button class="btn chico pri" id="cf-cerrar">Cerrar</button>`;
    $("#cf-cerrar", dlg).onclick = () => dlg.close();
    const v = $("#cf-ver", dlg); if (v) v.onclick = () => verCheques(D, c, sub, i);
    const e1 = $("#cf-ed", dlg); if (e1) e1.onclick = () => editar(D, V, c, sub, i, repintar);
    const e2 = $("#cf-ra", dlg); if (e2) e2.onclick = () => reasignar(D, V, c, sub, i, repintar);
    if (!dlg.open) dlg.showModal();
    try {
      const r = await api(`/api/tesoreria/directo/operaciones?fecha=${fch}&concepto=${c}&ent=${encodeURIComponent(D.ent)}&cartera=${D.con_cartera ? 1 : 0}&desde=${D.desde}&hasta=${D.hasta}${sub ? "&sub=" + encodeURIComponent(sub) : ""}`);
      const nota = pas ? "Los asientos del sistema que mueven la cuenta ese día, con su comprobante." : "De dónde sale lo proyectado: la partida de la foto (factura, cheque, vencimiento) o la regla del ritmo real, más las ediciones y reasignaciones.";
      const dif = Math.abs((r.total || 0) - actual) >= 1 ? ` · <span class="neg">no suma la celda (${fu(r.total)})</span>` : "";
      $(".bd", dlg).innerHTML = cab + `<div class="mut" style="font-size:12px">${r.n} ${r.n === 1 ? "operación" : "operaciones"}${r.n ? " · suman " + fu(r.total) : ""}${dif}. ${nota}</div>` +
        (r.operaciones.length ? `<div class="tw"><table class="t cf-op"><thead><tr><th style="text-align:left">Tipo</th>${esCons ? '<th style="text-align:left">Cuenta propia</th>' : ""}${s ? "" : '<th style="text-align:left">Cuenta</th>'}<th style="text-align:left">Comprobante</th><th style="text-align:left">Detalle</th><th>Importe</th>${D.edita ? "<th></th>" : ""}</tr></thead><tbody>${r.operaciones.map(x =>
          `<tr class="${x.dentro ? "dentro" : ""}" title="${x.dentro ? "Está dentro del valor editado a mano: se muestra, no se suma" : ""}"><td><span class="cf-tag ${x.tipo}">${TIPO_OP[x.tipo] || x.tipo}</span></td>${esCons ? `<td style="text-align:left">${esc(x.entidad)}</td>` : ""}${s ? "" : `<td style="text-align:left;white-space:normal">${esc(x.cuenta)}</td>`}` +
          `<td style="text-align:left">${esc(x.comprobante || "")}${x.asiento ? ` <span class="mut">as. ${esc(x.asiento)}</span>` : ""}</td><td style="text-align:left;white-space:normal;max-width:430px">${esc(x.texto || "")}</td><td>${fu(x.usd)}</td>` +
          `${D.edita ? `<td>${x.grupo ? `<button class="btn chico" data-quitar="${esc(x.grupo)}" title="Deshace la reasignación entera (las dos puntas)">Deshacer</button>` : ""}</td>` : ""}</tr>`).join("")}</tbody></table></div>`
          : `<div class="vacio">${esc(r.mensaje || "No hay operaciones para esta celda.")}</div>`);
      $$("[data-quitar]", dlg).forEach(b => b.onclick = async () => {
        try { await api("/api/tesoreria/directo/quitar_ajuste", { method: "POST", body: { grupo: b.dataset.quitar } }); dlg.close(); toast("Reasignación deshecha"); repintar(); } catch (e) { toast(e.message, 7000); }
      });
    } catch (e) { $(".bd", dlg).innerHTML = cab + `<div class="vacio">${esc(e.message)}</div>`; }
  }

  function reasignar(D, V, c, sub, i, repintar) {
    const fch = D.fechas[i], cc = D.conceptos.find(x => x.id === c), ent = D.entidades.find(e => e.id === D.ent);
    const s = (V.subs[c] || []).find(x => x.k === sub), actual = s.v[i];
    const mismos = D.conceptos.filter(x => x.grupo === cc.grupo || x.id === c);
    dlg.classList.add("chico");
    $(".bd", dlg).innerHTML = `<b>Reasignar</b><div class="mut" style="font-size:12.5px">${esc(ent.nombre)} · ${esc(cc.n)} · <b>${esc(s.n)}</b> · ${fd(fch)} · ${fu(actual)}</div>
      <label>Cuánto se mueve, en miles de USD (con el signo de la celda)<input id="ra-imp" type="number" step="any" value="${(actual / 1e3).toFixed(1)}"></label>
      <label>A qué día<input id="ra-f" type="date" min="${D.hoy}" value="${fch}"></label>
      <label>A qué cuenta propia<select id="ra-e">${D.entidades.map(e => `<option value="${esc(e.id)}" ${e.id === D.ent ? "selected" : ""}>${esc(e.nombre)}</option>`).join("")}</select></label>
      <label>Con qué medio<select id="ra-c">${mismos.map(x => `<option value="${x.id}" ${x.id === c ? "selected" : ""}>${esc(x.n)}</option>`).join("")}</select></label>
      <label>Nota (por qué)<input id="ra-nota" type="text" maxlength="120"></label>
      <div class="mut" style="font-size:12px">Sale de esta celda y entra en la de destino, con la misma cuenta (${esc(s.n)}). Por ejemplo: pagar este proveedor tres días después, o desde otro banco. Queda registrado y se deshace desde el detalle de cualquiera de las dos celdas.</div>`;
    $(".ft", dlg).innerHTML = `<button class="btn chico" id="cf-cancel">Cancelar</button><button class="btn chico pri" id="cf-ok">Reasignar</button>`;
    $("#cf-cancel", dlg).onclick = () => dlg.close();
    $("#cf-ok", dlg).onclick = async () => {
      const imp = parseFloat($("#ra-imp", dlg).value);
      if (isNaN(imp) || Math.abs(imp) < 0.001) { toast("Poné cuánto se mueve."); return; }
      if (Math.sign(imp) !== Math.sign(actual) || Math.abs(imp * 1e3) > Math.abs(actual) + 1) { if (!confirm("El importe tiene otro signo o es mayor que la celda. ¿Seguir igual?")) return; }
      const body = { entidad: D.ent, fecha: fch, concepto: c, sub, importe: imp * 1e3, a_entidad: $("#ra-e", dlg).value, a_fecha: $("#ra-f", dlg).value, a_concepto: $("#ra-c", dlg).value, nota: $("#ra-nota", dlg).value };
      try { await api("/api/tesoreria/directo/reasignar", { method: "POST", body }); dlg.close(); toast("Reasignado"); repintar(); } catch (e) { toast(e.message, 7000); }
    };
    if (!dlg.open) dlg.showModal();
  }

  function editar(D, V, c, sub, i, repintar) {
    const fch = D.fechas[i], cc = D.conceptos.find(x => x.id === c), ent = D.entidades.find(e => e.id === D.ent);
    const s = sub ? (V.subs[c] || []).find(x => x.k === sub) : null;
    const actual = s ? s.v[i] : V.filas[c][i], ed = V.editado[`${c}|${sub || ""}|${fch}`];
    dlg.classList.add("chico");
    $(".bd", dlg).innerHTML = `<b>${esc(ent ? ent.nombre : "")}</b><div class="mut" style="font-size:12.5px">${esc(cc.n)}${s ? " · <b>" + esc(s.n) + "</b>" : " · total del concepto"} · ${fd(fch)}</div>
      <label>Importe en miles de USD (negativo si sale)<input id="cf-imp" type="number" step="any" value="${(actual / 1e3).toFixed(1)}"></label>
      <label>Nota (por qué)<input id="cf-nota" type="text" maxlength="120" value="${esc(ed ? ed.nota : "")}"></label>
      <div class="mut" style="font-size:12px">${s ? "Cambia sólo esta cuenta; el total del concepto se recalcula." : "Fija el total del concepto ese día; la diferencia con la suma de las cuentas queda como «Ajuste manual del total»."} Vale hasta que el día pasa y lo real lo reemplaza.</div>`;
    $(".ft", dlg).innerHTML = `${ed ? '<button class="btn chico" id="cf-quitar">Volver a lo proyectado</button>' : ""}<button class="btn chico" id="cf-cancel">Cancelar</button><button class="btn chico pri" id="cf-ok">Guardar</button>`;
    $("#cf-cancel", dlg).onclick = () => dlg.close();
    $("#cf-ok", dlg).onclick = async () => {
      const imp = parseFloat($("#cf-imp", dlg).value); if (isNaN(imp)) { toast("Poné un importe."); return; }
      try { await api("/api/tesoreria/directo/editar", { method: "POST", body: { entidad: D.ent, fecha: fch, concepto: c, sub: sub || "", importe: imp * 1e3, nota: $("#cf-nota", dlg).value } }); dlg.close(); toast("Guardado"); repintar(); } catch (e) { toast(e.message, 7000); }
    };
    const qb = $("#cf-quitar", dlg); if (qb) qb.onclick = async () => { try { await api("/api/tesoreria/directo/editar", { method: "POST", body: { entidad: D.ent, fecha: fch, concepto: c, sub: sub || "", importe: null } }); dlg.close(); toast("Vuelve lo proyectado"); repintar(); } catch (e) { toast(e.message, 7000); } };
    if (!dlg.open) dlg.showModal();
  }

  function restablecer(D, repintar) {
    const cam = D.cambios || {}, nc = Object.values(cam).reduce((a, x) => a + x.n, 0);
    const ent = D.entidades.find(e => e.id === D.ent), nEnt = (cam[D.ent] || {}).n || 0;
    const fut = D.hasta >= D.hoy, desde = D.desde > D.hoy ? D.desde : D.hoy;
    const nombre = id => (D.entidades.find(e => e.id === id) || { nombre: id }).nombre;
    dlg.classList.add("chico");
    $(".bd", dlg).innerHTML = `<b>Restablecer lo proyectado</b>
      <div style="font-size:12.5px;color:var(--text-2)">Borra tus cambios hacia adelante (ediciones y reasignaciones) y vuelve a lo que estima el sistema. Una reasignación entre dos cuentas se borra entera. Lo pasado no se toca (viene del sistema). Queda registrado en el historial.</div>
      <div style="font-size:12.5px">${nc ? `Cambios guardados: ${Object.entries(cam).map(([e, x]) => `<b>${esc(nombre(e))}</b>: ${x.n} (${f.fecha(x.desde)} a ${f.fecha(x.hasta)})`).join("<br>")}` : "No hay cambios guardados."}</div>
      <label style="flex-direction:row;gap:8px;align-items:center"><input type="radio" name="cf-alc" value="periodo" ${D.ent !== "consolidado" && fut ? "checked" : "disabled"}>${ent ? esc(ent.nombre) : "La cuenta elegida"}, sólo del ${f.fecha(desde)} al ${f.fecha(D.hasta)}</label>
      <label style="flex-direction:row;gap:8px;align-items:center"><input type="radio" name="cf-alc" value="cuenta" ${D.ent !== "consolidado" ? (fut ? "" : "checked") : "disabled"}>${ent ? esc(ent.nombre) : "La cuenta elegida"}, todo lo futuro (${nEnt} ${nEnt === 1 ? "cambio" : "cambios"})</label>
      <label style="flex-direction:row;gap:8px;align-items:center"><input type="radio" name="cf-alc" value="todas" ${D.ent === "consolidado" ? "checked" : ""}>Todas las cuentas, todo lo futuro (${nc} ${nc === 1 ? "cambio" : "cambios"})</label>`;
    $(".ft", dlg).innerHTML = `<button class="btn chico" id="cf-cancel">Cancelar</button><button class="btn chico pri" id="cf-ok">Restablecer</button>`;
    $("#cf-cancel", dlg).onclick = () => dlg.close();
    $("#cf-ok", dlg).onclick = async () => {
      const alc = ($("input[name=cf-alc]:checked", dlg) || {}).value; if (!alc) { toast("Elegí qué restablecer."); return; }
      const body = alc === "todas" ? {} : alc === "cuenta" ? { entidad: D.ent } : { entidad: D.ent, desde, hasta: D.hasta };
      try { const r = await api("/api/tesoreria/directo/restablecer", { method: "POST", body }); dlg.close(); toast(r.borrados ? `Listo: ${r.borrados} ${r.borrados === 1 ? "cambio borrado" : "cambios borrados"}, vuelve lo que estima el sistema` : "No había cambios para borrar"); repintar(); } catch (e) { toast(e.message, 7000); }
    };
    dlg.showModal();
  }

  async function verCheques(D, c, sub, i) {
    const fch = D.fechas[i], cc = D.conceptos.find(x => x.id === c);
    dlg.classList.remove("chico");
    $(".bd", dlg).innerHTML = `<b>${esc(cc.n)} · ${fd(fch)}</b><div class="mut">Buscando los cheques…</div>`;
    $(".ft", dlg).innerHTML = `<button class="btn chico" id="cf-cerrar">Cerrar</button>`;
    $("#cf-cerrar", dlg).onclick = () => dlg.close();
    if (!dlg.open) dlg.showModal();
    try {
      const r = await api(`/api/tesoreria/directo/cheques?fecha=${fch}&concepto=${c}&ent=${encodeURIComponent(D.ent)}${sub ? "&sub=" + encodeURIComponent(sub) : ""}`);
      const s = sub ? ((D.vista.subs[c] || []).find(x => x.k === sub) || {}).n : "";
      $(".bd", dlg).innerHTML = `<b>${esc(cc.n)}${s ? " · " + esc(s) : ""} · ${fd(fch)}</b><div class="mut" style="font-size:12.5px">${r.n} ${r.n === 1 ? "valor" : "valores"} · total ${fu(r.total)}${fch >= D.hoy ? " · proyectado: los cheques a recibir todavía no tienen número, y en los que se depositan o endosan se muestra la parte esperada" : ""}</div>` +
        (r.cheques.length ? `<div class="tw"><table class="t"><thead><tr><th>N°</th><th style="text-align:left">Cliente (lo dio)</th><th style="text-align:left">Proveedor (se endosó)</th><th style="text-align:left">Banco</th><th>Vence</th><th>Importe</th></tr></thead><tbody>${r.cheques.map(x =>
          `<tr><td>${esc(x.nro || "a recibir")}${x.fp === "TAR" ? " <span class='mut'>tarjeta</span>" : x.echeq ? " <span class='mut'>e-cheq</span>" : ""}${x.estimado ? ' <span class="cf-est">estimado</span>' : ""}</td><td style="text-align:left;white-space:normal">${esc(x.cliente)}</td><td style="text-align:left;white-space:normal">${esc(x.proveedor)}</td><td style="text-align:left">${esc(x.banco)}</td><td>${x.vence ? f.fecha(x.vence) : ""}</td><td>${fu(x.usd)}</td></tr>`).join("")}</tbody></table></div>`
          : `<div class="vacio">${esc(r.mensaje || "No hay cheques para esta celda.")}</div>`);
    } catch (e) { $(".bd", dlg).innerHTML = `<div class="vacio">${esc(e.message)}</div>`; }
  }

  function porSucursal(D, root) {
    if (!D.por_sucursal || !D.por_sucursal.length) return;
    let h = `<div class="cf-wrap" style="max-height:52vh"><table class="cf"><thead><tr><th class="cf-esq">Sucursal (miles de USD, neto de efectivo)</th>`;
    D.fechas.forEach(fch => h += `<th class="${fch === D.hoy ? "hoy" : ""}">${fch.slice(8, 10)}</th>`);
    h += `<th style="background:var(--surface-2)">Total</th></tr></thead><tbody>`;
    D.por_sucursal.forEach(r => { h += `<tr><td class="cf-nom">${esc(r.nombre)}</td>` + r.valores.map((v, i) => `<td class="${D.fechas[i] < D.hoy ? "pas" : "fut"} ${D.habil[i] ? "" : "finde"} ${v < -0.5 ? "neg" : ""} ${Math.abs(v) < 0.5 ? "cero" : ""}">${fk(v)}</td>`).join("") + `<td style="font-weight:600">${fk(r.valores.reduce((a, b) => a + b, 0))}</td></tr>`; });
    h += `</tbody></table></div>`;
    root.append(card("Efectivo por sucursal", "Lo que cobra y paga en efectivo cada local, por día (real hasta ayer, proyectado desde hoy). En DESAB cada local remesa el efectivo el mismo día, así que el saldo se lleva en la Caja.", el(h)));
  }

  function graficoSaldos(D, root) {
    const g = grafDiv("medio");
    root.append(card("Saldo diario por cuenta", "Cada línea es una cuenta; los días pasados son reales y los futuros, proyectados.", g));
    const ents = D.entidades.filter(e => e.id !== "otros_bancos");
    const bancos = ents.filter(e => e.tipo === "banco").sort((a, b) => Math.abs(D.saldos[b.id].saldo.at(-1)) - Math.abs(D.saldos[a.id].saldo.at(-1))).slice(0, 5);
    const series = bancos.map((e, k) => ({ n: e.nombre, d: D.saldos[e.id].saldo, slot: k }));
    if (D.saldos.cartera) series.push({ n: "Cartera de valores", d: D.saldos.cartera.saldo, punteada: true, slot: 5 });
    if (D.saldos.caja) series.push({ n: "Caja", d: D.saldos.caja.saldo, punteada: true, slot: 7 });
    G.lineas(g, { x: D.fechas, xFmt: s => s.slice(8, 10) + "/" + s.slice(5, 7), xTip: fd, unidad: "M", series, hoy: D.fechas.includes(D.hoy) ? D.hoy : null, cero: true });
  }

  const ayuda = () => card("Cómo se arma", "", `<div style="font-size:12.5px;color:var(--text-2);line-height:1.55">
    <b>Las cuentas:</b> cada banco, la Caja, y la <b>Cartera de valores</b> (cheques de terceros, cupones de tarjeta y transferencias en tránsito). Un cheque entra a la cartera como ingreso el día que se recibe del cliente; si se endosa, sale como egreso «Proveedores pagados con cheques de terceros» ese día; si se deposita, pasa al banco (movimiento interno). En el consolidado se ve bruto y se netea solo; el saldo de la cartera es lo que hay en cheques.<br>
    <b>Los días pasados</b> salen del mayor: cada movimiento de cada cuenta con su contrapartida y su tercero (el cliente del recibo, el proveedor de la orden de pago, el cheque del depósito). Cuadra con el saldo contable. Las cobranzas «sin especificar» (transferencias y e-cheqs que entran antes de imputarse a un cliente) se cruzan con el cheque para saber el cliente; si no se puede, quedan como «cliente a imputar».<br>
    <b>Los días futuros</b>, por medio de pago: los cheques en cartera se depositan al vencimiento más el clearing o se endosan antes (según lo que pasó el último año), las cobranzas a vencer según con qué paga cada cliente, los proveedores según cómo se le paga a cada uno, y lo vencido y las obligaciones mensuales al ritmo real de los últimos meses.<br>
    <b>Drill-down:</b> de lo más agrupado a lo más detallado: <b>partida</b> (ingresos, egresos, movimientos internos) › <b>rubro</b> (comercial, granos, personal, impuestos, financiero, estructura, tesorería) › <b>familia</b> (cobranzas, proveedores, productores, sueldos…) › <b>subfamilia</b> (el medio: efectivo, transferencia, cheque, tarjeta) › <b>cuenta</b> (el cliente, el proveedor, el corredor o la cuenta contable) › <b>operación</b>. «Abrir hasta» abre todo hasta un nivel; ▸ abre o cierra una fila. Un clic en una celda muestra las operaciones: en los días pasados, los asientos del sistema con su comprobante; en los futuros, la partida de la foto o la regla de la que sale cada importe. En los conceptos de cheques, desde ahí se ven los cheques uno por uno.<br>
    <b>Editar y reasignar:</b> en un banco, la Caja o la Cartera, clic en una celda futura. <i>Editar</i> cambia el importe; <i>reasignar</i> mueve una parte o todo a otro día, a otra cuenta propia o a otro medio (sale de una celda y entra en la otra). Se guarda con tu nombre, vale hasta que el día pasa y se deshace desde el detalle o con «Restablecer».</div>`);

  async function render(raiz) {
    const root = el(`<div></div>`); raiz.append(root);
    const pintar = async (soloGrilla) => {
      let D;
      if (soloGrilla && S.D) D = S.D; else { try { D = await traer(); } catch (e) { root.innerHTML = `<div class="vacio">${esc(e.message)}</div>`; return; } }
      const y = window.scrollY, gx = (root.querySelector(".cf-wrap") || {}).scrollLeft || 0, gy = (root.querySelector(".cf-wrap") || {}).scrollTop || 0;
      root.innerHTML = "";
      if (D.vacio) { root.innerHTML = `<div class="vacio">${esc(D.mensaje)}</div>`; return; }
      S.D = D; S.ent = D.ent;
      cabecera(D, root, pintar);
      const V = D.vista;
      resumen(D, V, root);
      const ent = D.entidades.find(e => e.id === D.ent);
      const tit = D.ent === "consolidado" ? (D.con_cartera ? "Consolidado: bancos, caja y cartera de valores" : "Consolidado: bancos y caja") : ent.nombre;
      const nota = D.ent === "consolidado" ? "Suma de las cuentas. Los movimientos entre cuentas propias (depósitos, acreditaciones, transferencias) quedan como internos. Para editar, elegí una cuenta." : "Clic en una celda futura para cambiarla. Las celdas grises son reales del sistema.";
      root.append(card(esc(tit), nota, ""));
      grilla(D, V, $(".cuerpo", root.lastElementChild), pintar);
      const w = root.querySelector(".cf-wrap"); if (w) { w.scrollLeft = gx; w.scrollTop = gy; }
      const r2 = el(`<div style="display:grid;gap:14px;margin-top:14px"></div>`); root.append(r2);
      if (D.ent === "caja") porSucursal(D, r2);
      graficoSaldos(D, r2); r2.append(ayuda());
      if (soloGrilla) window.scrollTo(0, y);
    };
    await pintar();
  }

  UI.vista({ id: "teso-directo", grupo: "Tesorería", titulo: "Cash flow directo", icono: "tabla", filtros: [],
    sub: "Cobros y pagos día por día, por banco, caja y cartera de valores: partida › rubro › familia › medio › cuenta › operación", render });
})();
