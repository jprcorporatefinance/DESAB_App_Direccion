/* Tesorería · Caja por causa.
   Saldo de BANCOS día por día, armado desde los documentos de cada módulo (cheques, cuentas corrientes, subdiario de
   bancos, deuda, granos) y el comportamiento real de cada cliente y proveedor. Tres capas: cierto, comprometido,
   estimado. Cada número se abre hasta el comprobante con su «por qué». Datos: /api/tesoreria/causal. */
"use strict";
(function () {
  const { $, $$, api, toast, el, card, kpis, seg, f, esc, col } = UI;

  const css = `
  .cc-top{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px}
  .cc-top .mut{font-size:12.5px;color:var(--text-2)}
  .cc-ctl{display:flex;flex-wrap:wrap;gap:12px 20px;align-items:end;margin:4px 0 14px}
  .cc-ctl label,.cc-ctl .cc-l{display:flex;flex-direction:column;gap:3px;font-size:11.5px;color:var(--text-2)}
  .cc-ctl input[type=number]{background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:5px 9px;min-height:32px;width:110px;color:var(--text)}
  .cc-dias{display:inline-flex;gap:4px}.cc-dias button{border:1px solid var(--line-2);background:var(--surface);border-radius:7px;min-width:30px;min-height:30px;cursor:pointer;color:var(--text-2);font-size:12px}
  .cc-dias button.on{background:var(--s1);border-color:var(--s1);color:#fff;font-weight:600}
  .cc-chk{flex-direction:row!important;align-items:center;gap:6px!important;min-height:32px}
  .cc-capas{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;margin-bottom:14px}
  .cc-capa{border:1px solid var(--line);border-radius:12px;padding:12px 14px;background:var(--surface);font-size:12.5px;color:var(--text-2);line-height:1.5}
  .cc-capa b{color:var(--text)} .cc-capa .t{font-size:11px;letter-spacing:.05em;text-transform:uppercase;font-weight:700;margin-bottom:4px}
  .cc-capa.cierto .t{color:var(--s3)} .cc-capa.comprometido .t{color:var(--s1)} .cc-capa.estimado .t{color:var(--s4)} .cc-capa.memo .t{color:var(--muted)}
  .cc-grid{overflow:auto;max-height:72vh;border:1px solid var(--line);border-radius:12px;background:var(--surface)}
  .cc-grid table{border-collapse:separate;border-spacing:0;font-size:12px;font-variant-numeric:tabular-nums;min-width:100%}
  .cc-grid th,.cc-grid td{padding:5px 9px;white-space:nowrap;text-align:right;border-bottom:1px solid var(--line)}
  .cc-grid thead th{position:sticky;top:0;background:var(--surface-2);z-index:2;font-weight:600;color:var(--text-2);font-size:11.5px}
  .cc-grid th:first-child,.cc-grid td:first-child{position:sticky;left:0;background:var(--surface);text-align:left;z-index:1;min-width:330px;max-width:420px;overflow:hidden;text-overflow:ellipsis}
  .cc-grid thead th:first-child{z-index:3;background:var(--surface-2)}
  .cc-grid tr.sec td{background:var(--surface-3);font-weight:700;font-size:11px;letter-spacing:.05em;text-transform:uppercase}
  .cc-grid tr.sec td:first-child{background:var(--surface-3)}
  .cc-grid tr.sec.cierto td:first-child{color:var(--s3)} .cc-grid tr.sec.comprometido td:first-child{color:var(--s1)} .cc-grid tr.sec.estimado td:first-child{color:var(--s4)}
  .cc-grid tr.n1 td:first-child{padding-left:12px;font-weight:600} .cc-grid tr.n2 td:first-child{padding-left:30px;color:var(--text-2)}
  .cc-grid tr.n3 td:first-child{padding-left:48px;color:var(--text-2);font-size:11.5px}
  .cc-grid tr.n2 td,.cc-grid tr.n3 td{background:var(--surface-2)} .cc-grid tr.n2 td:first-child,.cc-grid tr.n3 td:first-child{background:var(--surface-2)}
  .cc-grid tr.clic{cursor:pointer} .cc-grid tr.clic:hover td{background:color-mix(in srgb,var(--s1) 7%,var(--surface))}
  .cc-grid tr.tot td{font-weight:700;border-top:2px solid var(--line-2)} .cc-grid tr.saldo td{font-weight:700;background:color-mix(in srgb,var(--s1) 8%,var(--surface))}
  .cc-grid tr.saldo td:first-child{background:color-mix(in srgb,var(--s1) 8%,var(--surface))}
  .cc-grid td.neg{color:var(--critical)} .cc-grid td.bajo{background:color-mix(in srgb,var(--critical) 14%,var(--surface))!important;color:var(--critical)}
  .cc-grid tr.memo td{color:var(--muted);font-style:italic}
  .cc-grid .car{display:inline-block;width:14px;color:var(--muted)}
  .cc-por{position:fixed;right:18px;bottom:18px;max-width:520px;background:var(--surface);border:1px solid var(--line-2);border-radius:12px;padding:14px 16px;
    box-shadow:0 18px 40px -12px rgba(16,24,40,.35);font-size:12.8px;line-height:1.55;color:var(--text-2);z-index:50}
  .cc-por b{color:var(--text)} .cc-por .x{float:right;cursor:pointer;color:var(--muted);margin-left:10px}
  .cc-2{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:14px;margin-top:14px}
  .cc-mix{display:flex;height:9px;border-radius:5px;overflow:hidden;min-width:120px;background:var(--surface-3)}
  .cc-mix i{display:block;height:100%}
  .cc-ley{display:flex;gap:12px;flex-wrap:wrap;font-size:11.5px;color:var(--text-2);margin:6px 0}
  .cc-ley span::before{content:"";display:inline-block;width:9px;height:9px;border-radius:3px;margin-right:5px;background:var(--c)}
  .cc-t{width:100%;border-collapse:collapse;font-size:12.3px;font-variant-numeric:tabular-nums}
  .cc-t th{text-align:left;font-weight:600;color:var(--text-2);font-size:11.5px;padding:6px 8px;border-bottom:1px solid var(--line-2);position:sticky;top:0;background:var(--surface)}
  .cc-t td{padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top} .cc-t td.r,.cc-t th.r{text-align:right}
  .cc-t tr.clic{cursor:pointer} .cc-t tr.clic:hover td{background:var(--surface-2)} .cc-t tr.det td{background:var(--surface-2);font-size:12px}
  .cc-sug{font-size:11.8px;color:var(--text-2);line-height:1.45} .cc-sug div::before{content:"› ";color:var(--s1)}
  .cc-clase{display:inline-block;border-radius:999px;padding:1px 8px;font-size:11px;background:var(--surface-3)}
  .cc-clase.tolera{background:color-mix(in srgb,var(--s3) 18%,transparent);color:var(--s3)} .cc-clase.sensible,.cc-clase.adelantado{background:color-mix(in srgb,var(--critical) 15%,transparent);color:var(--critical)}
  .cc-bancos input{width:120px;background:var(--surface);border:1px solid var(--line-2);border-radius:7px;padding:4px 7px;text-align:right;color:var(--text)}
  .cc-alerta{border:1px solid color-mix(in srgb,var(--critical) 45%,var(--line));background:color-mix(in srgb,var(--critical) 6%,var(--surface));border-radius:12px;padding:12px 16px;margin-bottom:14px;font-size:13px;line-height:1.55}
  .cc-alerta b{color:var(--critical)}
  .cc-cargando{padding:40px;text-align:center;color:var(--text-2)}
  .cc-grid tr.n4 td{background:var(--surface-2);font-size:11.5px;color:var(--text-2)} .cc-grid tr.n4 td:first-child{background:var(--surface-2)}
  .cc-grid tr.pool td{background:color-mix(in srgb,var(--s3) 8%,var(--surface));font-weight:700} .cc-grid tr.pool td:first-child{background:color-mix(in srgb,var(--s3) 8%,var(--surface))}
  .cc-grid tr.sec.banco td:first-child{color:var(--s1)} .cc-grid tr.sec.cartera td:first-child{color:var(--s3)} .cc-grid tr.sec.info td:first-child{color:var(--s4)}
  .cc-grid th.sub{font-size:10.5px;font-weight:500;color:var(--muted)} .cc-grid td.dif{font-weight:600}
  .cc-grid td.est{color:var(--text-2)} .cc-grid th.par,.cc-grid td.par{border-left:1px solid var(--line-2)}
  .cc-modo{margin:4px 0 12px} .cc-grid thead tr:nth-child(2) th{top:27px}
  .cc-end{display:grid;grid-template-columns:repeat(auto-fit,minmax(440px,1fr));gap:14px}
  .cc-end .lst{max-height:430px;overflow:auto;border:1px solid var(--line);border-radius:10px}
  .cc-end tr.inc td{color:var(--muted);text-decoration:line-through;text-decoration-color:color-mix(in srgb,var(--muted) 50%,transparent)}
  .cc-end tr.sel td{background:color-mix(in srgb,var(--s1) 9%,var(--surface))}
  .cc-end h4{margin:0 0 6px;font-size:12.5px;color:var(--text-2);font-weight:600}
  .cc-endbar{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;margin:0 0 12px;font-size:12.3px;color:var(--text-2)}
  .cc-endbar select,.cc-endbar input[type=search]{background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:5px 9px;min-height:32px;color:var(--text)}
  .cc-endres{font-size:12.5px;margin:10px 0;color:var(--text-2)} .cc-endres b{color:var(--text)}
  `;
  document.head.append(el(`<style id="cc-css">${css}</style>`));

  const NF0 = new Intl.NumberFormat("es-AR", { maximumFractionDigits: 0 });
  const NF2 = new Intl.NumberFormat("es-AR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const K = v => v == null || Math.abs(v) < 500 ? "" : NF0.format(v / 1e3);                    // miles de USD
  const MU = v => v == null || isNaN(v) ? "–" : NF2.format(v / 1e6) + " M";
  const fdc = s => String(s || "").slice(8, 10) + "/" + String(s || "").slice(5, 7);
  const MES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const CAPAS = { cierto: "Cierto: instrumento con fecha", comprometido: "Comprometido: comprobante abierto × comportamiento real", estimado: "Estimado: sin comprobante todavía", memo: "No pasa por el banco (para entender la caja)" };
  const S = { p: {}, vista: "semana", modo: "todos", abiertos: new Set(), D: null, est: null,
    end: { mes: null, ch: new Set(), fc: new Set(), acepta: true, q: "" } };
  try { Object.assign(S.p, JSON.parse(localStorage.getItem("cc-p") || "{}")); S.vista = localStorage.getItem("cc-vista") || "semana"; S.modo = localStorage.getItem("cc-modo") || "todos"; S.puente = localStorage.getItem("cc-puente") || "proy"; } catch (e) { }
  const guardarLocal = () => { try { localStorage.setItem("cc-p", JSON.stringify(S.p)); localStorage.setItem("cc-vista", S.vista); localStorage.setItem("cc-modo", S.modo); } catch (e) { } };
  const masDia = (s, k = 1) => { const x = new Date(s + "T12:00"); x.setDate(x.getDate() + k); return x.toISOString().slice(0, 10); };
  const endosable = (vch, vfc) => masDia(vch) <= vfc;      // regla: vencimiento del cheque + 1 día ≤ vencimiento de la factura

  async function traer() { return api("/api/tesoreria/causal?p=" + encodeURIComponent(JSON.stringify(S.p))); }

  function periodos(D) {
    const key = d => S.vista === "dia" ? d : S.vista === "mes" ? d.slice(0, 7) : lunes(d);
    const cols = [], idx = {};
    D.dias.forEach(d => { const k = key(d); if (!(k in idx)) { idx[k] = cols.length; cols.push({ k, dias: [] }); } cols[idx[k]].dias.push(d); });
    cols.forEach(c => c.t = S.vista === "dia" ? `${["do", "lu", "ma", "mi", "ju", "vi", "sá"][new Date(c.k + "T12:00").getDay()]} ${fdc(c.k)}`
      : S.vista === "mes" ? `${MES[+c.k.slice(5, 7) - 1]}-${c.k.slice(2, 4)}` : `sem ${fdc(c.dias[0])}`);
    return { cols, key };
  }
  function lunes(d) { const x = new Date(d + "T12:00"); const w = (x.getDay() + 6) % 7; x.setDate(x.getDate() - w); return x.toISOString().slice(0, 10); }
  const sumar = (dias, cols, key) => { const out = new Array(cols.length).fill(0), idx = {}; cols.forEach((c, i) => idx[c.k] = i); for (const [d, v] of Object.entries(dias || {})) { const i = idx[key(d)]; if (i != null) out[i] += v; } return out; };

  function grilla(D) {
    const { cols, key } = periodos(D);
    const fin = cols.map(c => c.dias[c.dias.length - 1]);
    const filas = [];
    const celdas = (vals, cls = "") => vals.map(v => `<td class="${cls} ${v < 0 ? "neg" : ""}">${K(v)}</td>`).join("");
    const tot = a => a.reduce((x, y) => x + y, 0);
    filas.push(`<tr class="saldo"><td>Saldo inicial de bancos</td>${cols.map((c, i) => `<td>${K(i === 0 ? D.saldo_inicial.usado : D.saldo[fin[i - 1]])}</td>`).join("")}<td></td></tr>`);
    const neto = new Array(cols.length).fill(0);
    for (const capa of ["cierto", "comprometido", "estimado", "memo"]) {
      const fs = D.filas.filter(x => x.capa === capa);
      if (!fs.length) continue;
      const sub = new Array(cols.length).fill(0);
      const cuerpo = [];
      for (const r of fs) {
        const v = sumar(r.dias, cols, key); v.forEach((x, i) => sub[i] += x);
        const ab = S.abiertos.has(r.id);
        cuerpo.push(`<tr class="n1 clic ${capa === "memo" ? "memo" : ""}" data-a="${esc(r.id)}"><td title="${esc(r.nombre)}"><span class="car">${r.hijos.length ? (ab ? "▾" : "▸") : ""}</span>${esc(r.nombre)}</td>${celdas(v)}<td>${K(tot(v))}</td></tr>`);
        if (!ab) continue;
        r.hijos.forEach((g, gi) => {
          const id2 = r.id + "|" + gi, ab2 = S.abiertos.has(id2), v2 = sumar(g.dias, cols, key);
          cuerpo.push(`<tr class="n2 clic" data-a="${esc(id2)}"><td title="${esc(g.nombre)}"><span class="car">${(g.hijos || []).length ? (ab2 ? "▾" : "▸") : ""}</span>${esc(g.nombre)}</td>${celdas(v2)}<td>${K(tot(v2))}</td></tr>`);
          if (ab2) (g.hijos || []).forEach((h, hi) => {
            const v3 = sumar(h.dias, cols, key);
            cuerpo.push(`<tr class="n3 clic" data-p="${esc(r.id)}|${gi}|${hi}"><td title="Ver por qué">${esc(h.nombre)} <span style="color:var(--s1)">ⓘ</span></td>${celdas(v3)}<td>${K(tot(v3))}</td></tr>`);
          });
        });
      }
      if (capa !== "memo") sub.forEach((x, i) => neto[i] += x);
      filas.push(`<tr class="sec ${capa}"><td>${CAPAS[capa]}</td>${capa === "memo" ? cols.map(() => "<td></td>").join("") + "<td></td>" : celdas(sub) + `<td>${K(tot(sub))}</td>`}</tr>`);
      filas.push(...cuerpo);
      if (capa === "estimado") {
        filas.push(`<tr class="tot"><td>Neto del período (banco)</td>${celdas(neto)}<td>${K(tot(neto))}</td></tr>`);
        const min = D.caja_minima;
        filas.push(`<tr class="saldo"><td>Saldo de bancos al cierre</td>${fin.map(d => `<td class="${D.saldo[d] < min ? "bajo" : ""}">${K(D.saldo[d])}</td>`).join("")}<td></td></tr>`);
        filas.push(`<tr><td style="color:var(--text-2)">  sólo con lo cierto</td>${fin.map(d => `<td class="${D.saldo_cierto[d] < 0 ? "neg" : ""}" style="color:var(--text-2)">${K(D.saldo_cierto[d])}</td>`).join("")}<td></td></tr>`);
        filas.push(`<tr><td style="color:var(--text-2)">  cierto + comprometido</td>${fin.map(d => `<td class="${D.saldo_comprometido[d] < 0 ? "neg" : ""}" style="color:var(--text-2)">${K(D.saldo_comprometido[d])}</td>`).join("")}<td></td></tr>`);
        filas.push(`<tr><td style="color:var(--text-2)">  Exceso (+) o faltante (−) contra la caja mínima de ${MU(min)}</td>${fin.map(d => { const x = D.saldo[d] - min; return `<td class="${x < 0 ? "neg" : ""}">${K(x)}</td>`; }).join("")}<td></td></tr>`);
      }
    }
    const h = `<div class="cc-grid"><table><thead><tr><th>Miles de USD · ${S.vista === "dia" ? "por día hábil" : S.vista === "mes" ? "por mes" : "por semana (lunes a viernes)"}</th>${cols.map(c => `<th>${c.t}</th>`).join("")}<th>Total</th></tr></thead><tbody>${filas.join("")}</tbody></table></div>`;
    const e = el(h);
    $$("tr[data-a]", e).forEach(tr => tr.onclick = () => { const a = tr.dataset.a; S.abiertos.has(a) ? S.abiertos.delete(a) : S.abiertos.add(a); repintarGrilla(); });
    $$("tr[data-p]", e).forEach(tr => tr.onclick = () => { const [c, g, h] = tr.dataset.p.split("|"); const r = D.filas.find(x => x.id === c), gg = r.hijos[+g], hh = gg.hijos[+h]; porque(r, gg, hh); });
    return e;
  }
  // ------------------------------------------------------------------ todos los conceptos, sin netear
  // Cada renglón es un tipo de movimiento; se abre en los conceptos del motor, después por contraparte y comprobante.
  const GRUPOS = [
    { sec: "Bancos: ingresos", cls: "banco", filas: [
      ["Clientes: transferencias", ["cob_banco", "vta_nueva"]],
      ["Granos: liquidaciones de corredores", ["granos"]],
      ["Cheques y cupones de terceros depositados", ["cartera_dep", "cob_cheque_dep", "vta_nueva_chq"]]] },
    { sec: "Bancos: egresos", cls: "banco", filas: [
      ["Proveedores: transferencias", ["prov_transf", "cpra_nueva"]],
      ["Cheques propios que se debitan", ["chp", "prov_cheque", "cpra_nueva_chp"]],
      ["Deuda financiera", ["deuda"]], ["Sueldos y cargas sociales", ["sue"]], ["Impuestos", ["fis"]], ["Gastos", ["gas"]], ["Otros movimientos", ["otr"]]] },
    { sec: "Cartera de cheques de terceros", cls: "cartera", filas: [
      ["Entran: cheques de clientes", ["m_cartera_in"]], ["Entran: cupones de tarjeta agro", ["m_cupon_in"]],
      ["Salen: endosos a facturas de proveedores", ["m_endoso"]], ["Salen: endosos a compras que todavía no tienen factura", ["m_endoso_nuevas"]],
      ["Salen: endosos aplicados a mano", ["m_endoso_aplicado"]], ["Salen: depósitos en el banco", ["m_deposito"]]] },
    { sec: "Pagos a proveedores, por medio de pago", cls: "info", filas: [
      ["Transferencias", ["prov_transf", "cpra_nueva"]], ["Cheques propios (a la fecha de débito)", ["chp", "prov_cheque", "cpra_nueva_chp"]],
      ["Endosos de cheques y cupones de terceros", ["m_endoso", "m_endoso_nuevas", "m_endoso_aplicado"]],
      ["Sin caja: notas de crédito, compensación, canje", ["m_sincaja"]]] },
    { sec: "Cobranzas de clientes, por medio de pago", cls: "info", filas: [
      ["Transferencias", ["cob_banco", "vta_nueva"]], ["Cheques recibidos (de facturas ya emitidas)", ["m_cartera_in"]],
      ["Cheques de ventas nuevas (al depositarse)", ["vta_nueva_chq"]], ["Cupones de tarjeta agro", ["m_cupon_in"]],
      ["Granos: certificados de clientes", ["m_granos"]], ["Granos: liquidaciones de corredores", ["granos"]]] },
  ];
  let HOJAS = {};
  function grillaConceptos(D) {
    const { cols, key } = periodos(D);
    const fin = cols.map(c => c.dias[c.dias.length - 1]);
    const F = Object.fromEntries(D.filas.map(r => [r.id, r]));
    const tot = a => a.reduce((x, y) => x + y, 0);
    const cel = vals => vals.map(v => `<td class="${v < 0 ? "neg" : ""}">${K(v)}</td>`).join("");
    const out = []; HOJAS = {};
    const nodo = (nombre, ids) => {
      const rs = ids.map(i => F[i]).filter(Boolean), dias = {};
      rs.forEach(r => { for (const [d, v] of Object.entries(r.dias)) dias[d] = (dias[d] || 0) + v; });
      return { nombre, dias, hijos: rs.length === 1 ? rs[0].hijos : rs.map(r => ({ nombre: r.nombre, dias: r.dias, hijos: r.hijos })) };
    };
    const arbol = (n, path, nivel) => {
      const v = sumar(n.dias, cols, key), hs = n.hijos || [], ab = S.abiertos.has(path), hoja = !hs.length && n.porque;
      if (hoja) HOJAS[path] = n;
      out.push(`<tr class="n${Math.min(nivel, 4)} clic" ${hoja ? `data-h="${esc(path)}"` : `data-a="${esc(path)}"`}><td style="padding-left:${10 + 18 * (nivel - 1)}px" title="${esc(n.nombre)}"><span class="car">${hs.length ? (ab ? "▾" : "▸") : ""}</span>${esc(n.nombre)}${hoja ? ` <span style="color:var(--s1)">ⓘ</span>` : ""}</td>${cel(v)}<td>${K(tot(v))}</td></tr>`);
      if (ab) hs.forEach((h, i) => arbol(h, path + "|" + i, nivel + 1));
    };
    const saldoFila = (t, ini, serie, bajo, cls = "saldo") => `<tr class="${cls}"><td>${t}</td>${cols.map((c, i) => { const x = ini ? (i === 0 ? ini.v0 : serie[fin[i - 1]]) : serie[fin[i]]; return `<td class="${bajo && x < bajo ? "bajo" : x < 0 ? "neg" : ""}">${K(x)}</td>`; }).join("")}<td></td></tr>`;
    const neto = new Array(cols.length).fill(0);
    GRUPOS.forEach((G, gi) => {
      const ns = G.filas.map(([n, ids]) => nodo(n, ids)).filter(x => Object.keys(x.dias).length);
      if (!ns.length && G.cls !== "cartera") return;
      if (gi === 0) out.push(saldoFila("Saldo inicial de bancos", { v0: D.saldo_inicial.usado }, D.saldo));
      if (G.cls === "cartera") out.push(saldoFila("Cartera al inicio (cheques y cupones en mano)", { v0: D.cartera_saldo_inicial }, D.cartera_saldo, null, "pool"));
      const sub = new Array(cols.length).fill(0);
      ns.forEach(n => sumar(n.dias, cols, key).forEach((x, i) => sub[i] += x));
      if (G.cls === "banco") sub.forEach((x, i) => neto[i] += x);
      out.push(`<tr class="sec ${G.cls}"><td>${esc(G.sec)}</td>${cel(sub)}<td>${K(tot(sub))}</td></tr>`);
      ns.forEach((n, fi) => arbol(n, `t${gi}|${fi}`, 1));
      if (gi === 1) {
        out.push(`<tr class="tot"><td>Neto del período (bancos)</td>${cel(neto)}<td>${K(tot(neto))}</td></tr>`);
        out.push(saldoFila("Saldo de bancos al cierre", null, D.saldo, D.caja_minima));
        out.push(`<tr><td style="color:var(--text-2)">  Exceso (+) o faltante (−) contra la caja mínima de ${MU(D.caja_minima)}</td>${fin.map(d => { const x = D.saldo[d] - D.caja_minima; return `<td class="${x < 0 ? "neg" : ""}">${K(x)}</td>`; }).join("")}<td></td></tr>`);
      }
      if (G.cls === "cartera") out.push(saldoFila("Cartera al cierre", null, D.cartera_saldo, null, "pool"));
    });
    const e = el(`<div class="cc-grid"><table><thead><tr><th>Miles de USD · ${S.vista === "dia" ? "por día hábil" : S.vista === "mes" ? "por mes" : "por semana (lunes a viernes)"} · sin netear</th>${cols.map(c => `<th>${c.t}</th>`).join("")}<th>Total</th></tr></thead><tbody>${out.join("")}</tbody></table></div>`);
    $$("tr[data-a]", e).forEach(tr => tr.onclick = () => { const a = tr.dataset.a; S.abiertos.has(a) ? S.abiertos.delete(a) : S.abiertos.add(a); repintarGrilla(); });
    $$("tr[data-h]", e).forEach(tr => tr.onclick = () => porqueNodo(HOJAS[tr.dataset.h]));
    return e;
  }
  function porqueNodo(h) {
    if (!h) return;
    $$(".cc-por").forEach(x => x.remove());
    const total = Object.values(h.dias || {}).reduce((a, b) => a + b, 0);
    const fechas = Object.entries(h.dias || {}).sort().slice(0, 8).map(([d, v]) => `${fdc(d)}: ${K(v)}`).join(" · ");
    const p = el(`<div class="cc-por"><span class="x" title="Cerrar">✕</span><b>${esc(h.nombre)}</b> · ${MU(total)}<div style="margin:8px 0">${esc(h.porque || "")}</div>
      <div style="font-size:11.5px;color:var(--muted)">Fechas (miles de USD): ${fechas}${Object.keys(h.dias || {}).length > 8 ? " …" : ""}</div></div>`);
    $(".x", p).onclick = () => p.remove();
    document.body.append(p);
  }

  // ------------------------------------------------------------------ puente: por qué el saldo termina donde termina
  // Sólo se suman los renglones con signo; los subtotales (=) y el detalle (de los cuales) ya están adentro.
  const PUENTE = [
    { k: "cli", t: "Cobros de clientes", s: "+", ids: ["cob_banco", "vta_nueva", "granos", "cob_cheque_dep", "cartera_dep", "vta_nueva_chq"], fam: ["CLI", "VAL", "VTA", "GC", "CER"],
      det: [["facturas ya emitidas", ["cob_banco", "cob_cheque_dep", "cartera_dep"]], ["ventas nuevas (sin factura todavía)", ["vta_nueva", "vta_nueva_chq"]], ["granos de corredores", ["granos"]]] },
    { k: "prv", t: "Pagos a proveedores por banco", s: "−", ids: ["prov_transf", "prov_cheque", "chp", "cpra_nueva", "cpra_nueva_chp"], fam: ["PRO", "CPR", "GP"],
      det: [["facturas ya cargadas (corridas)", ["prov_transf", "prov_cheque"]], ["cheques propios ya emitidos", ["chp"]], ["compras nuevas (sin factura todavía)", ["cpra_nueva", "cpra_nueva_chp"]]] },
    { k: "mar", t: "Margen que deja la operación en el banco", sub: ["cli", "prv"] },
    { k: "est", t: "Impuestos, sueldos, gastos y otros", s: "−", ids: ["fis", "sue", "gas", "otr"], fam: ["FIS", "SUE", "GAS", "OTR"],
      det: [["impuestos", ["fis"]], ["sueldos y cargas", ["sue"]], ["gastos", ["gas"]], ["otros movimientos", ["otr"]]] },
    { k: "deu", t: "Deuda financiera (vencimientos, sin renovar)", s: "−", ids: ["deuda"], fam: ["FIN"] },
  ];
  function puenteCard(D) {
    const c = card("Puente del saldo de bancos: de dónde sale el número",
      "Se suman sólo los renglones con + o −. El margen (=) es un subtotal de cobros menos proveedores y el detalle en gris («de los cuales») ya está adentro de su renglón: no se vuelven a sumar. Millones de USD.", "");
    const cu = $(".cuerpo", c);
    const meses = [...new Set(D.dias.map(d => d.slice(0, 7)))];
    const fin = meses.map(m => D.dias.filter(d => d.slice(0, 7) === m).pop());
    const F = Object.fromEntries(D.filas.filter(r => r.banco).map(r => [r.id, r]));
    const usados = new Set(PUENTE.flatMap(p => p.ids || []));
    const porMes = ids => meses.map(m => ids.reduce((a, id) => a + Object.entries((F[id] || {}).dias || {}).reduce((b, [d, v]) => b + (d.slice(0, 7) === m ? v : 0), 0), 0));
    const tot = a => a.reduce((x, y) => x + y, 0);
    const M2 = v => v == null ? "" : Math.abs(v) < 5000 ? "–" : NF2.format(v / 1e6);
    const td = (v, cls = "") => `<td class="${cls} ${v < -5000 ? "neg" : ""}">${M2(v)}</td>`;
    const tmes = m => `${MES[+m.slice(5, 7) - 1]}-${m.slice(2, 4)}`;
    const menos12 = m => `${+m.slice(0, 4) - 1}${m.slice(4)}`;
    const H = D.puente_hist && D.puente_hist.meses ? D.puente_hist : null;
    // ---- proyección
    const V = {}; PUENTE.forEach(p => { if (p.ids) V[p.k] = porMes(p.ids); });
    V.mar = meses.map((_, i) => V.cli[i] + V.prv[i]);
    V.otr = porMes(Object.keys(F).filter(id => !usados.has(id)));
    const sf = fin.map(d => D.saldo[d]);
    const ini = meses.map((_, i) => i === 0 ? D.saldo_inicial.usado : D.saldo[fin[i - 1]]);
    // ---- año anterior real (caja real de bancos por familia, los mismos meses 12 atrás)
    const mesesA = meses.map(menos12);
    const conocidas = new Set([...PUENTE.flatMap(p => p.fam || []), "INV", "INT"]);
    const famA = fams => mesesA.map(m => fams.reduce((a, k) => a + ((H && H.meses[m]) ? (H.meses[m][k] || 0) : 0), 0));
    const DET_A = { cli: [["transferencias y recibos de clientes", ["CLI", "VTA"]], ["valores depositados (cheques, cupones y transferencias por recibo)", ["VAL"]], ["granos", ["GC", "CER"]]],
      prv: [["transferencias", ["PRO", "GP"]], ["cheques propios debitados", ["CPR"]]],
      est: [["impuestos", ["FIS"]], ["sueldos y cargas", ["SUE"]], ["gastos", ["GAS"]], ["otros movimientos", ["OTR"]]] };
    const A = {};
    if (H) {
      PUENTE.forEach(p => { if (p.fam) A[p.k] = famA(p.fam); });
      A.mar = mesesA.map((_, i) => A.cli[i] + A.prv[i]);
      A.otr = famA([...new Set(Object.values(H.meses).flatMap(o => Object.keys(o)))].filter(k => !conocidas.has(k)));
      A.inv = famA(["INV"]);
    }
    // lo real ya ocurrido en el mes en curso antes de la foto (para comparar meses completos)
    const ym0 = H ? H.mes_en_curso : null, R0 = H && H.meses[ym0] ? H.meses[ym0] : {};
    const r0 = fams => fams.reduce((a, k) => a + (R0[k] || 0), 0);

    const tabla = (cols, vals, proy) => {
      const fl = [];
      if (proy) fl.push(`<tr class="saldo"><td>Saldo de bancos al inicio</td>${ini.map(v => td(v)).join("")}${td(ini[0])}</tr>`);
      for (const p of PUENTE) {
        const v = vals.V[p.k];
        if (p.sub) { fl.push(`<tr class="memo"><td>= ${esc(p.t)} <span style="font-size:11px">(subtotal, no se suma)</span></td>${v.map(x => td(x)).join("")}${td(tot(v))}</tr>`); continue; }
        const t = proy ? p.t : p.t.replace(" (vencimientos, sin renovar)", " (neto de tomas y pagos)");
        fl.push(`<tr class="n1"><td>${p.s} ${esc(t)}</td>${v.map(x => td(x)).join("")}${td(tot(v))}</tr>`);
        (vals.det[p.k] || []).forEach(([dt, w]) => { if (Math.abs(tot(w)) > 5000) fl.push(`<tr class="n2"><td style="padding-left:34px">de los cuales: ${esc(dt)}</td>${w.map(x => td(x)).join("")}${td(tot(w))}</tr>`); });
      }
      if (Math.abs(tot(vals.V.otr)) > 5000) fl.push(`<tr class="n1"><td>± Otros conceptos de banco</td>${vals.V.otr.map(x => td(x)).join("")}${td(tot(vals.V.otr))}</tr>`);
      const res = cols.map((_, i) => vals.V.cli[i] + vals.V.prv[i] + vals.V.est[i] + vals.V.deu[i] + vals.V.otr[i]);
      if (proy) {
        const fal = sf.map(x => x - D.caja_minima);
        fl.push(`<tr class="saldo"><td>Saldo de bancos al cierre</td>${sf.map(x => td(x, x < D.caja_minima ? "bajo" : "")).join("")}${td(sf[sf.length - 1])}</tr>`);
        fl.push(`<tr><td style="color:var(--text-2)">Exceso (+) o faltante (−) contra la caja mínima de ${MU(D.caja_minima)}</td>${fal.map(x => td(x)).join("")}${td(fal[fal.length - 1])}</tr>`);
      } else {
        let acc = 0; const acu = res.map(x => acc += x);
        const net = res.map((x, i) => x + vals.V.inv[i]);
        fl.push(`<tr class="tot"><td>= Resultado de caja del mes, sin inversiones</td>${res.map(x => td(x)).join("")}${td(tot(res))}</tr>`);
        fl.push(`<tr><td style="color:var(--text-2)">  acumulado</td>${acu.map(x => td(x)).join("")}<td></td></tr>`);
        fl.push(`<tr class="n1"><td>+ Rescate (−: colocación) de inversiones</td>${vals.V.inv.map(x => td(x)).join("")}${td(tot(vals.V.inv))}</tr>`);
        fl.push(`<tr class="saldo"><td>= Variación del saldo de bancos</td>${net.map(x => td(x)).join("")}${td(tot(net))}</tr>`);
      }
      return `<div class="cc-grid" style="max-height:none"><table><thead><tr><th>Millones de USD · por mes</th>${cols.map(m => `<th>${tmes(m)}</th>`).join("")}<th>Total</th></tr></thead><tbody>${fl.join("")}</tbody></table></div>`;
    };
    const detP = Object.fromEntries(PUENTE.filter(p => p.det).map(p => [p.k, p.det.map(([t, ids]) => [t, porMes(ids)])]));
    const detA = H ? Object.fromEntries(Object.entries(DET_A).map(([k, xs]) => [k, xs.map(([t, fs]) => [t, famA(fs)])])) : {};

    const n = Math.max(1, (new Date(D.hasta + "T12:00") - new Date(D.fecha + "T12:00")) / (86400000 * 30.44));
    const mar = tot(V.mar), est = tot(V.est), deu = tot(V.deu), sfin = sf[sf.length - 1];
    const lectP = `<p style="margin:10px 2px 4px;font-size:12.8px;line-height:1.6;color:var(--text-2)">La operación deja <b>${MU(mar)}</b> en el banco (≈ ${MU(mar / n)} por mes) y la estructura se lleva <b>${MU(-est)}</b> (≈ ${MU(-est / n)} por mes)`
      + `${deu < -5000 ? `; además vencen <b>${MU(-deu)}</b> de préstamos` : ""}. Con ${MU(D.saldo_inicial.usado)} de saldo inicial, el banco termina en <b>${MU(sfin)}</b>`
      + `${sfin < D.caja_minima ? `: para cerrar con la caja mínima faltan <b>${MU(D.caja_minima - sfin)}</b>` : ""}. Las inversiones (${MU(D.saldo_inicial.inversiones)}) no están sumadas: son cobertura.</p>`;

    const comparar = () => {
      // proyección (+ lo real del mes en curso antes de la foto) contra los mismos meses completos del año anterior
      const FC = [["cli", "+ Cobros de clientes", PUENTE[0].fam, PUENTE[0].ids], ["prv", "− Pagos a proveedores por banco", PUENTE[1].fam, PUENTE[1].ids], ["mar", "= Margen de la operación (subtotal, no se suma)"],
        ["est", "− Impuestos, sueldos, gastos y otros", PUENTE[3].fam, PUENTE[3].ids], ["fis", "de los cuales: impuestos", ["FIS"], ["fis"]], ["sue", "de los cuales: sueldos y cargas", ["SUE"], ["sue"]],
        ["gas", "de los cuales: gastos", ["GAS"], ["gas"]], ["ot2", "de los cuales: otros movimientos", ["OTR"], ["otr"]],
        ["deu", "− Deuda financiera", PUENTE[4].fam, PUENTE[4].ids], ["otr", "± Otros conceptos de banco"], ["res", "= Resultado de caja sin inversiones"],
        ["inv", "+ Rescate (−: colocación) de inversiones", ["INV"], []], ["var", "= Variación del saldo de bancos"]];
      const P = {}, Q = {};
      FC.forEach(([k, , fams, ids]) => { if (fams) { P[k] = tot(porMes(ids)) + r0(fams); Q[k] = tot(famA(fams)); } });
      P.otr = tot(V.otr); Q.otr = tot(A.otr);
      P.mar = P.cli + P.prv; Q.mar = Q.cli + Q.prv;
      P.res = P.mar + P.est + P.deu + P.otr; Q.res = Q.mar + Q.est + Q.deu + Q.otr;
      P.var = P.res + P.inv; Q.var = Q.res + Q.inv;
      const pc = (a, b) => Math.abs(b) < 5000 ? "" : `${((a - b) / Math.abs(b) * 100).toFixed(0)} %`;
      const cl = k => k === "mar" ? "memo" : ["res", "var"].includes(k) ? "tot" : ["fis", "sue", "gas", "ot2"].includes(k) ? "n2" : "n1";
      const t1 = `<div class="cc-grid" style="max-height:none"><table><thead><tr><th>Millones de USD · ${tmes(meses[0])} a ${tmes(meses[meses.length - 1])}</th><th>Proyección</th><th>Año anterior (real) · ${tmes(mesesA[0])} a ${tmes(mesesA[mesesA.length - 1])}</th><th>Diferencia</th><th>Variación</th></tr></thead><tbody>
        ${FC.map(([k, t]) => `<tr class="${cl(k)}"><td${cl(k) === "n2" ? ` style="padding-left:34px"` : ""}>${esc(t)}</td>${td(P[k])}${td(Q[k])}${td(P[k] - Q[k], "dif")}<td>${pc(P[k], Q[k])}</td></tr>`).join("")}</tbody></table></div>`;
      const famOp = [...PUENTE[0].fam, ...PUENTE[1].fam], famEst = PUENTE[3].fam, famDeu = PUENTE[4].fam;
      const marP = meses.map((m, i) => V.mar[i] + (m === ym0 ? r0(famOp) : 0));
      const estP = meses.map((m, i) => V.est[i] + (m === ym0 ? r0(famEst) : 0));
      const resP = meses.map((m, i) => marP[i] + estP[i] + V.deu[i] + V.otr[i] + (m === ym0 ? r0(famDeu) : 0));
      const resA = mesesA.map((_, i) => A.mar[i] + A.est[i] + A.deu[i] + A.otr[i]);
      const fila = (t, a, cls = "") => `<tr class="${cls}"><td>${t}</td>${a.map(x => td(x)).join("")}${td(tot(a))}</tr>`;
      const dif = (a, b) => a.map((x, i) => x - b[i]);
      const t2 = `<h4 style="margin:14px 0 6px;font-size:12.5px;color:var(--text-2);font-weight:600">Mes por mes</h4><div class="cc-grid" style="max-height:none"><table><thead><tr><th>Millones de USD</th>${meses.map((m, i) => `<th>${tmes(m)} vs ${tmes(mesesA[i])}</th>`).join("")}<th>Total</th></tr></thead><tbody>
        ${fila("Margen de la operación · proyección", marP)}${fila("Margen de la operación · año anterior", A.mar)}${fila("diferencia", dif(marP, A.mar), "memo")}
        ${fila("Impuestos, sueldos, gastos y otros · proyección", estP)}${fila("Impuestos, sueldos, gastos y otros · año anterior", A.est)}${fila("diferencia", dif(estP, A.est), "memo")}
        ${fila("Resultado sin inversiones · proyección", resP, "tot")}${fila("Resultado sin inversiones · año anterior", resA, "tot")}${fila("diferencia", dif(resP, resA), "memo")}
        </tbody></table></div>`;
      const lect = `<p style="margin:10px 2px 0;font-size:12.8px;line-height:1.6;color:var(--text-2)">En los mismos meses del año anterior el resultado de caja sin inversiones fue <b>${MU(Q.res)}</b> y las inversiones aportaron <b>${MU(Q.inv)}</b>; ahora se proyecta <b>${MU(P.res)}</b>, sin rescates. `
        + `El margen de la operación pasa de ${MU(Q.mar)} a ${MU(P.mar)} (${MU(P.mar - Q.mar)}), la estructura de ${MU(Q.est)} a ${MU(P.est)} (${MU(P.est - Q.est)}) y la deuda de ${MU(Q.deu)} a ${MU(P.deu)} (${MU(P.deu - Q.deu)}).</p>`
        + `<div style="font-size:11.5px;color:var(--muted);margin:6px 2px 0">La proyección de ${tmes(ym0)} incluye lo real del 1 al ${f.fecha(H.foto).slice(0, 5)} para comparar meses completos. El año anterior es caja real de las cuentas bancarias por familia (sin movimientos entre cuentas propias); la deuda es neta de tomas y pagos.</div>`;
      return t1 + t2 + lect;
    };

    const host = el(`<div></div>`);
    const pintarP = () => {
      host.innerHTML = S.puente === "ant" && H ? tabla(mesesA, { V: A, det: detA }, false)
        + `<div style="font-size:11.5px;color:var(--muted);margin:6px 2px 0">Caja real de las cuentas bancarias por familia, los mismos meses del año anterior. «Valores depositados» incluye las transferencias que entran por recibo; la deuda es neta de tomas y pagos.</div>`
        : S.puente === "comp" && H ? comparar()
        : tabla(meses, { V, det: detP }, true) + lectP;
    };
    if (H) {
      const sg = seg([["proy", "Proyección"], ["ant", "Año anterior (real)"], ["comp", "Proyección contra año anterior"]], S.puente || "proy",
        v => { S.puente = v; try { localStorage.setItem("cc-puente", v); } catch (e) { } pintarP(); });
      const w = el(`<div style="margin-bottom:10px"></div>`); w.append(sg); cu.append(w);
    }
    cu.append(host); pintarP();
    const chk = D.saldo_inicial.usado + tot(V.cli) + tot(V.prv) + tot(V.est) + tot(V.deu) + tot(V.otr) - sfin;
    if (Math.abs(chk) > 1000) cu.append(el(`<div class="aviso" style="margin-top:8px">El puente no cierra con el saldo por ${MU(chk)}: revisar conceptos sin clasificar.</div>`));
    return c;
  }

  // ------------------------------------------------------------------ endosos a mano: cheque de cartera → factura de proveedor
  function endososCard(D, recalc) {
    const c = card("Endosos: cheques de terceros → pagos a proveedores",
      "Regla: un cheque se puede endosar a una factura si su vencimiento + 1 día es igual o anterior al vencimiento de la factura; si no, el proveedor no cobra a término. Lo aplicado sale del cash flow: el cheque ya no se deposita ni se endosa solo, y esa parte de la factura ya no se paga por banco. Importes en USD.", "");
    const cu = $(".cuerpo", c);
    cu.innerHTML = `<div class="cc-cargando">Leyendo la cartera y las facturas abiertas…</div>`;
    const E0 = S.end;
    const NF = v => NF0.format(Math.round(v || 0));
    (async () => {
      let E;
      try { E = await api("/api/tesoreria/causal/endosos"); } catch (e) { cu.innerHTML = `<div class="vacio">${esc(e.message)}</div>`; return; }
      if (E.vacio) { cu.innerHTML = `<div class="vacio">${esc(E.mensaje)}</div>`; return; }
      const estado = Object.fromEntries((D.endosos || []).map(a => [a.id, a]));
      const meses = [...new Set(E.cheques.filter(x => x.libre >= 1).map(x => x.vence.slice(0, 7)))].sort();
      if (!E0.mes || !meses.includes(E0.mes)) E0.mes = meses[0] || null;
      const CH = Object.fromEntries(E.cheques.map(x => [x.key, x])), FC = Object.fromEntries(E.facturas.map(x => [x.key, x]));
      const pintarE = () => {
        const mes = E0.mes || "";
        const finMes = mes ? masDia(new Date(+mes.slice(0, 4), +mes.slice(5, 7), 0, 12).toISOString().slice(0, 10), 0) : "";
        const chs = E.cheques.filter(x => x.libre >= 1 && x.vence.slice(0, 7) === mes);
        const selCh = [...E0.ch].map(k => CH[k]).filter(Boolean);
        const maxV = selCh.reduce((a, x) => x.vence > a ? x.vence : a, "");
        const q = E0.q.trim().toLowerCase();
        const fcs = E.facturas.filter(x => x.libre >= 1 && !x.vencida && x.vence >= mes + "-01" && x.vence <= masDia(finMes, 60)
          && (!E0.acepta || x.acepta_endosos >= 0.1 || E0.fc.has(x.key)) && (!q || (x.proveedor + " " + x.doc).toLowerCase().includes(q))).slice(0, 400);
        const sCh = selCh.reduce((a, x) => a + x.libre, 0), selFc = [...E0.fc].map(k => FC[k]).filter(Boolean), sFc = selFc.reduce((a, x) => a + x.libre, 0);
        cu.innerHTML = "";
        const bar = el(`<div class="cc-endbar"><label>Cheques que vencen en <select>${meses.map(m => `<option value="${m}" ${m === mes ? "selected" : ""}>${MES[+m.slice(5, 7) - 1]}-${m.slice(2, 4)} (${E.cheques.filter(x => x.libre >= 1 && x.vence.slice(0, 7) === m).length})</option>`).join("")}</select></label>
          <label class="cc-chk"><input type="checkbox" ${E0.acepta ? "checked" : ""}> sólo proveedores que aceptan endosos (≥ 10 % en 12 meses)</label>
          <input type="search" placeholder="Buscar proveedor o factura" value="${esc(E0.q)}"></div>`);
        $("select", bar).onchange = e => { E0.mes = e.target.value; E0.ch.clear(); pintarE(); };
        $("input[type=checkbox]", bar).onchange = e => { E0.acepta = e.target.checked; pintarE(); };
        const qs = $("input[type=search]", bar); qs.oninput = () => { E0.q = qs.value; clearTimeout(qs._t); qs._t = setTimeout(() => { pintarE(); const n = $(".cc-endbar input[type=search]", cu); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }, 300); };
        cu.append(bar);
        const dos = el(`<div class="cc-end"><div><h4>Cheques de terceros en cartera · ${chs.length} · ${NF(chs.reduce((a, x) => a + x.libre, 0))} USD libres</h4><div class="lst"><table class="cc-t"><thead><tr><th></th><th>Cheque</th><th>Librador</th><th>Vence</th><th class="r">Libre</th></tr></thead><tbody>${chs.map(x =>
          `<tr class="clic ${E0.ch.has(x.key) ? "sel" : ""}" data-k="${esc(x.key)}"><td><input type="checkbox" ${E0.ch.has(x.key) ? "checked" : ""}></td><td>${esc(x.doc)}</td><td>${esc(x.librador || "")}</td><td>${fdc(x.vence)}</td><td class="r">${NF(x.libre)}${x.aplicado ? `<div style="font-size:11px;color:var(--muted)">aplicado ${NF(x.aplicado)}</div>` : ""}</td></tr>`).join("") || `<tr><td colspan="5" style="color:var(--muted)">No hay cheques libres que venzan en este mes.</td></tr>`}</tbody></table></div></div>
          <div><h4>Facturas de proveedores que vencen desde ${mes ? fdc(mes + "-01") : ""} hasta 60 días después del fin del mes · ${fcs.length}${fcs.length === 400 ? "+" : ""}</h4><div class="lst"><table class="cc-t"><thead><tr><th></th><th>Proveedor</th><th>Factura</th><th>Vence</th><th class="r">Libre</th><th class="r">Endosos</th></tr></thead><tbody>${fcs.map(x => {
            const ok = !maxV || endosable(maxV, x.vence);
            return `<tr class="${ok ? "clic" : "inc"} ${E0.fc.has(x.key) ? "sel" : ""}" data-f="${esc(x.key)}" title="${ok ? "" : `El cheque seleccionado que vence más tarde (${fdc(maxV)}) + 1 día queda después del vencimiento de esta factura`}"><td><input type="checkbox" ${E0.fc.has(x.key) ? "checked" : ""} ${ok ? "" : "disabled"}></td><td>${esc(x.proveedor)}</td><td>${esc(x.doc)}</td><td>${fdc(x.vence)}</td><td class="r">${NF(x.libre)}</td><td class="r">${Math.round(100 * x.acepta_endosos)} %</td></tr>`;
          }).join("") || `<tr><td colspan="6" style="color:var(--muted)">No hay facturas en ese rango.</td></tr>`}</tbody></table></div></div></div>`);
        $$("tr[data-k]", dos).forEach(tr => tr.onclick = () => { const k = tr.dataset.k; E0.ch.has(k) ? E0.ch.delete(k) : E0.ch.add(k); [...E0.fc].forEach(f => { if (FC[f] && ![...E0.ch].every(c => endosable(CH[c].vence, FC[f].vence))) E0.fc.delete(f); }); pintarE(); });
        $$("tr[data-f].clic", dos).forEach(tr => tr.onclick = () => { const k = tr.dataset.f; E0.fc.has(k) ? E0.fc.delete(k) : E0.fc.add(k); pintarE(); });
        cu.append(dos);
        // reparto: cada cheque (del que vence antes al que vence después) a la primera factura compatible con saldo
        const repartir = (chq, fac) => {
          const fs = fac.map(x => ({ ...x, r: x.libre })).sort((a, b) => a.vence < b.vence ? -1 : 1), pares = [];
          chq.slice().sort((a, b) => a.vence < b.vence ? -1 : 1).forEach(ch => { let r = ch.libre; for (const fx of fs) { if (r < 1) break; if (fx.r < 1 || !endosable(ch.vence, fx.vence)) continue; const u = Math.min(r, fx.r); pares.push({ cheque: ch.key, factura: fx.key, usd: u, _c: ch, _f: fx }); r -= u; fx.r -= u; } });
          return pares;
        };
        const enviar = async (pares, txt) => {
          if (!pares.length) { toast("No hay ningún par cheque → factura que cumpla la regla", 6000); return; }
          const tot = pares.reduce((a, p) => a + p.usd, 0);
          if (!confirm(`${txt}\n\n${pares.length} aplicaciones por ${NF(tot)} USD:\n` + pares.slice(0, 12).map(p => `· ${p._c.doc} (vence ${fdc(p._c.vence)}) → ${p._f.proveedor} ${p._f.doc} (vence ${fdc(p._f.vence)}): ${NF(p.usd)}`).join("\n") + (pares.length > 12 ? `\n… y ${pares.length - 12} más` : "") + "\n\n¿Aplicar? El cash flow se recalcula (≈ 12 s).")) return;
          try { const r = await api("/api/tesoreria/causal/endosos", { method: "POST", body: { pares: pares.map(({ cheque, factura, usd }) => ({ cheque, factura, usd })) } }); toast(`Aplicados ${r.aplicados.length}${r.errores.length ? ` · ${r.errores.length} rechazados: ${r.errores[0]}` : ""}`, 8000); E0.ch.clear(); E0.fc.clear(); recalc(); } catch (e) { toast(e.message, 9000); }
        };
        const res = el(`<div class="cc-endres">Seleccionado: <b>${selCh.length} cheques</b> por ${NF(sCh)} USD · <b>${selFc.length} facturas</b> por ${NF(sFc)} USD${selCh.length && selFc.length ? ` · se aplicarían ${NF(Math.min(sCh, sFc))} USD` : ""}</div>`);
        const bts = el(`<div style="display:flex;gap:8px;flex-wrap:wrap"></div>`);
        if (D.edita) {
          const b1 = el(`<button class="btn pri chico" ${selCh.length && selFc.length ? "" : "disabled"}>Aplicar seleccionados</button>`); b1.onclick = () => enviar(repartir(selCh, selFc), "Endosar los cheques seleccionados a las facturas seleccionadas.");
          const b2 = el(`<button class="btn chico" title="Reparte todos los cheques libres del mes entre las facturas que se ven en la lista (las que vencen antes primero)">Sugerir para el mes</button>`); b2.onclick = () => enviar(repartir(chs, fcs), "Sugerencia para el mes: cada cheque, del que vence antes al que vence después, va a la primera factura compatible con saldo.");
          const b3 = el(`<button class="btn chico">Limpiar selección</button>`); b3.onclick = () => { E0.ch.clear(); E0.fc.clear(); pintarE(); };
          bts.append(b1, b2, b3);
        }
        cu.append(res, bts);
        const ap = E.aplicados || [];
        if (ap.length) {
          const t = el(`<div style="margin-top:16px"><h4 style="margin:0 0 6px;font-size:12.5px;color:var(--text-2)">Aplicados · ${ap.length} · ${NF(ap.reduce((a, x) => a + x.usd, 0))} USD</h4><div class="lst" style="max-height:320px;overflow:auto"><table class="cc-t"><thead><tr><th>Cheque</th><th>Vence</th><th>Proveedor · factura</th><th>Vence</th><th class="r">USD</th><th>Estado</th><th></th></tr></thead><tbody>${ap.map(a => { const s = estado[a.id] || {}; return `<tr><td>${esc(a.cheque_doc)}<div style="font-size:11px;color:var(--muted)">${esc(a.librador || "")}</div></td><td>${fdc(a.vence_cheque)}</td><td>${esc(a.proveedor)}<div style="font-size:11px;color:var(--muted)">${esc(a.factura_doc)}</div></td><td>${fdc(a.vence_factura)}</td><td class="r">${NF(a.usd)}</td><td style="font-size:11.5px">${esc(s.estado || "")}${s.fecha_endoso ? ` · corrida ${fdc(s.fecha_endoso)}` : ""}${s.motivo ? `<div style="color:var(--muted)">${esc(s.motivo)}</div>` : ""}</td><td>${D.edita ? `<button class="btn chico" data-q="${esc(a.id)}">Quitar</button>` : ""}</td></tr>`; }).join("")}</tbody></table></div></div>`);
          $$("button[data-q]", t).forEach(b => b.onclick = async () => { try { await api("/api/tesoreria/causal/endosos", { method: "POST", body: { accion: "quitar", id: b.dataset.q } }); toast("Quitado"); recalc(); } catch (e) { toast(e.message, 8000); } });
          if (D.edita && ap.length > 1) { const bq = el(`<button class="btn chico" style="margin-top:8px">Quitar todos</button>`); bq.onclick = async () => { if (!confirm(`¿Quitar los ${ap.length} endosos aplicados?`)) return; try { await api("/api/tesoreria/causal/endosos", { method: "POST", body: { accion: "quitar", todos: true } }); toast("Quitados"); recalc(); } catch (e) { toast(e.message, 8000); } }; t.append(bq); }
          cu.append(t);
        }
      };
      pintarE();
    })();
    return c;
  }

  // ------------------------------------------------------------------ estimado contra real
  function contraste(host) {
    const w = el(`<div></div>`); host.append(w);
    (async () => {
      w.innerHTML = `<div class="cc-cargando">Buscando estimaciones congeladas…</div>`;
      let L;
      try { L = (await api("/api/tesoreria/causal/estimaciones")).estimaciones; } catch (e) { w.innerHTML = `<div class="vacio">${esc(e.message)}</div>`; return; }
      if (!L.length) { w.innerHTML = `<div class="vacio">Todavía no hay estimaciones congeladas: usá «Congelar estimación» arriba a la derecha.</div>`; return; }
      if (!S.est || !L.some(x => x.id === S.est)) S.est = L[0].id;
      const cargar = async () => {
        w.innerHTML = `<div class="cc-cargando">Comparando con el movimiento real de los bancos…</div>`;
        let X;
        try { X = await api("/api/tesoreria/causal/contraste?id=" + encodeURIComponent(S.est)); } catch (e) { w.innerHTML = `<div class="vacio">${esc(e.message)}</div>`; return; }
        w.innerHTML = "";
        const sel = el(`<div class="cc-ctl"><label>Estimación congelada<select style="min-height:32px;border-radius:8px;border:1px solid var(--line-2);background:var(--surface);color:var(--text);padding:4px 8px">${L.map(x => `<option value="${esc(x.id)}" ${x.id === S.est ? "selected" : ""}>${esc(x.id)} · foto ${fdc(x.foto)} · hasta ${fdc(x.hasta)}</option>`).join("")}</select></label></div>`);
        $("select", sel).onchange = e => { S.est = e.target.value; cargar(); };
        const vs = seg([["dia", "Días"], ["semana", "Semanas"], ["mes", "Meses"]], S.vista, v => { S.vista = v; guardarLocal(); cargar(); });
        const wv = el(`<div class="cc-l">Columnas</div>`); wv.append(vs); sel.append(wv);
        w.append(sel);
        const ult = X.dias_reales ? Object.keys(X.saldo_real).sort().pop() : null;
        if (!X.dias_reales) w.append(el(`<div class="aviso" style="margin-bottom:12px">Todavía no hay movimiento real de bancos posterior a la foto del ${f.fecha(X.foto)} (lo real llega hasta el ${f.fecha(X.hasta_real)}). La comparación se llena sola con cada foto diaria; abajo se ve lo estimado.</div>`));
        else {
          const se = X.saldo_est[ult], sr = X.saldo_real[ult];
          w.insertAdjacentHTML("beforeend", kpis([
            { l: "Días comparados", v: String(X.dias_reales), s: `del ${fdc(X.dias[0])} al ${fdc(ult)}` },
            { l: "Saldo estimado", v: MU(se), s: f.fecha(ult) }, { l: "Saldo real", v: MU(sr), s: "mayor de las cuentas de bancos" },
            { l: "Diferencia", v: MU(sr - se), s: sr >= se ? "real mejor que lo estimado" : "real peor que lo estimado", tono: sr < se ? "neg" : "" }]));
        }
        w.append(grillaContraste(X));
        w.append(el(`<div style="font-size:12px;color:var(--text-2);margin:6px 2px 12px">${esc(X.nota)} En los períodos ya pasados se ve estimado · real · diferencia (real − estimado), sólo con los días que ya tienen dato real; tocá una familia para ver qué conceptos del modelo la forman.</div>`));
        const g = el(`<div class="graf alto"></div>`);
        w.append(card("Saldo de bancos: estimado contra real", "Miles de USD.", g));
        const b = G.base(), xs = X.dias;
        G.montar(g, G.merge ? G.merge(b, { tooltip: { trigger: "axis", valueFormatter: v => v == null ? "–" : K(v) + " mil" }, grid: { left: 8, right: 16, top: 24, bottom: 44, containLabel: true },
          legend: { data: ["Estimado", "Real"] }, xAxis: { type: "category", data: xs, axisLabel: { formatter: fdc } }, yAxis: { type: "value", axisLabel: { formatter: v => NF0.format(v / 1e3) } },
          series: [{ name: "Estimado", type: "line", data: xs.map(d => X.saldo_est[d]), symbol: "none", lineStyle: { width: 1.8, type: "dashed", color: col("--s1") }, itemStyle: { color: col("--s1") } },
            { name: "Real", type: "line", data: xs.map(d => X.saldo_real[d] ?? null), symbol: "circle", symbolSize: 4, lineStyle: { width: 2.4, color: col("--s3") }, itemStyle: { color: col("--s3") } }] }) : b);
      };
      cargar();
    })();
  }
  function grillaContraste(X) {
    const { cols, key } = periodos({ dias: X.dias });
    const fin = cols.map(c => c.dias[c.dias.length - 1]);
    const conReal = cols.map(c => X.dias_reales > 0 && c.dias[0] <= X.hasta_real);
    const hastaR = d => d <= X.hasta_real;
    const filtra = (dias, ok) => Object.fromEntries(Object.entries(dias || {}).filter(([d]) => ok(d)));
    const tot = a => a.reduce((x, y) => x + y, 0);
    const out = [];
    const celdas = (est, real, estC) => cols.map((c, i) => conReal[i]
      ? `<td class="est par ${estC[i] < 0 ? "neg" : ""}">${K(estC[i])}</td><td class="${real[i] < 0 ? "neg" : ""}">${K(real[i])}</td><td class="dif ${real[i] - estC[i] < 0 ? "neg" : ""}">${K(real[i] - estC[i])}</td>`
      : `<td class="est par ${est[i] < 0 ? "neg" : ""}">${K(est[i])}</td>`).join("");
    const netoE = new Array(cols.length).fill(0), netoR = new Array(cols.length).fill(0), netoC = new Array(cols.length).fill(0);
    X.filas.forEach((r, ri) => {
      const est = sumar(r.est, cols, key), real = sumar(r.real, cols, key), estC = sumar(filtra(r.est, hastaR), cols, key);
      est.forEach((v, i) => { netoE[i] += v; netoR[i] += real[i]; netoC[i] += estC[i]; });
      const id = "x" + ri, ab = S.abiertos.has(id);
      out.push(`<tr class="n1 clic" data-a="${id}"><td><span class="car">${r.conceptos.length ? (ab ? "▾" : "▸") : ""}</span>${esc(r.nombre)}</td>${celdas(est, real, estC)}<td>${K(tot(est))}</td></tr>`);
      if (ab) r.conceptos.forEach(cn => { const e2 = sumar(cn.dias, cols, key), c2 = sumar(filtra(cn.dias, hastaR), cols, key); out.push(`<tr class="n2"><td style="padding-left:30px">${esc(cn.nombre)} <span style="color:var(--muted);font-size:11px">${esc(cn.capa)}</span></td>${cols.map((c, i) => conReal[i] ? `<td class="est par">${K(c2[i])}</td><td></td><td></td>` : `<td class="est par">${K(e2[i])}</td>`).join("")}<td>${K(tot(e2))}</td></tr>`); });
    });
    out.push(`<tr class="tot"><td>Neto del período (bancos)</td>${celdas(netoE, netoR, netoC)}<td>${K(tot(netoE))}</td></tr>`);
    const ultR = Object.keys(X.saldo_real).sort().pop();
    out.push(`<tr class="saldo"><td>Saldo de bancos al cierre</td>${cols.map((c, i) => { const de = conReal[i] && fin[i] > X.hasta_real ? ultR : fin[i]; const e = X.saldo_est[de], r = X.saldo_real[de]; return conReal[i] ? `<td class="est par">${K(e)}</td><td>${K(r)}</td><td class="dif ${r - e < 0 ? "neg" : ""}">${K(r - e)}</td>` : `<td class="est par ${e < 0 ? "neg" : ""}">${K(e)}</td>`; }).join("")}<td></td></tr>`);
    if (Object.keys(X.saldo_foto || {}).length) {
      const fotoEn = i => { const ds = cols[i].dias.filter(d => d in X.saldo_foto); return ds.length ? ds[ds.length - 1] : null; };
      out.push(`<tr><td style="color:var(--text-2)">  Control: saldo contable de bancos en la foto del día</td>${cols.map((c, i) => { const d = fotoEn(i); return conReal[i] ? `<td class="par"></td><td>${d ? K(X.saldo_foto[d]) : ""}</td><td></td>` : `<td class="par"></td>`; }).join("")}<td></td></tr>`);
      out.push(`<tr><td style="color:var(--text-2)">  Diferencia sin explicar (foto − saldo armado con el mayor)</td>${cols.map((c, i) => { const d = fotoEn(i); const x = d && X.saldo_real[d] != null ? X.saldo_foto[d] - X.saldo_real[d] : null; return conReal[i] ? `<td class="par"></td><td class="${x != null && Math.abs(x) > 50000 ? "bajo" : ""}">${x != null ? K(x) || "0" : ""}</td><td></td>` : `<td class="par"></td>`; }).join("")}<td></td></tr>`);
    }
    const h1 = cols.map((c, i) => conReal[i] ? `<th colspan="3" class="par">${c.t}${fin[i] > X.hasta_real ? ` (al ${fdc(X.hasta_real)})` : ""}</th>` : `<th rowspan="2" class="par">${c.t}</th>`).join("");
    const h2 = cols.map((c, i) => conReal[i] ? `<th class="sub par">estim.</th><th class="sub">real</th><th class="sub">dif.</th>` : "").join("");
    const e = el(`<div class="cc-grid"><table><thead><tr><th rowspan="2">Miles de USD · familia de la contrapartida en el banco</th>${h1}<th rowspan="2">Total estimado</th></tr><tr>${h2}</tr></thead><tbody>${out.join("")}</tbody></table></div>`);
    $$("tr[data-a]", e).forEach(tr => tr.onclick = () => { const a = tr.dataset.a; S.abiertos.has(a) ? S.abiertos.delete(a) : S.abiertos.add(a); const host = e.parentElement; e.replaceWith(grillaContraste(X)); });
    return e;
  }

  let gridHost = null;
  function repintarGrilla() { if (!gridHost || !S.D) return; const sl = $(".cc-grid", gridHost); const x = sl ? sl.scrollLeft : 0, y = sl ? sl.scrollTop : 0; gridHost.innerHTML = ""; gridHost.append(S.modo === "capas" ? grilla(S.D) : grillaConceptos(S.D)); const n = $(".cc-grid", gridHost); n.scrollLeft = x; n.scrollTop = y; }

  function porque(r, g, h) {
    $$(".cc-por").forEach(x => x.remove());
    const total = Object.values(h.dias || {}).reduce((a, b) => a + b, 0);
    const fechas = Object.entries(h.dias || {}).sort().slice(0, 8).map(([d, v]) => `${fdc(d)}: ${K(v)}`).join(" · ");
    const p = el(`<div class="cc-por"><span class="x" title="Cerrar">✕</span><div style="font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)">${esc(CAPAS[r.capa])}</div>
      <b>${esc(r.nombre)}</b><br>${esc(g.nombre)} › <b>${esc(h.nombre)}</b> · ${MU(total)}<div style="margin:8px 0">${esc(h.porque || "")}</div>
      <div style="font-size:11.5px;color:var(--muted)">Fechas (miles de USD): ${fechas}${Object.keys(h.dias || {}).length > 8 ? " …" : ""}</div></div>`);
    $(".x", p).onclick = () => p.remove();
    document.body.append(p);
  }

  function capasCard(D) {
    const c = D.comportamiento, pg = (c.prov_global || {}).mix || {}, cg = (c.cli_global || {}).mix || {}, ab = D.abiertos, car = D.cartera;
    const pct = x => Math.round(100 * (x || 0)) + " %";
    return el(`<div class="cc-capas">
      <div class="cc-capa cierto"><div class="t">Cierto</div>Instrumentos con fecha: <b>cheques propios emitidos</b> (subdiario de bancos, fecha de débito), <b>cheques de terceros en cartera</b> (hoy ${MU(car.hoy_usd)}, ${car.hoy_n}), <b>deuda financiera</b> y <b>granos a cobrar</b>. De la cartera se deposita sólo lo que históricamente se deposita (cheques ${pct(car.cuota_deposito && car.cuota_deposito.cheque)}, cupones ${pct(car.cuota_deposito && car.cuota_deposito["cupón"])}); el resto se endosa a proveedores.</div>
      <div class="cc-capa comprometido"><div class="t">Comprometido</div>Facturas abiertas, después de imputar los cobros y anticipos sin aplicar. Clientes: <b>${MU(ab.clientes_usd)}</b>, de los que ${MU(ab.clientes_no_se_cobra_usd)} no se cobran según la curva real de cada cliente. Pagan: transferencia ${pct(cg.banco)}, cheque ${pct(cg.cheque)}, tarjeta ${pct(cg.tarjeta)}, granos ${pct(cg.granos)}. Proveedores: <b>${MU(ab.proveedores_usd)}</b>, de los que ${MU(ab.proveedores_sin_orden_de_pago_usd)} se cancelan sin orden de pago (NC, anticipos, ajustes). Lo que sí se paga va en las <b>corridas</b>: endosos ${pct(pg.cartera)}, sin caja ${pct(pg.sin_caja)}, transferencia ${pct(pg.banco)}, cheque propio ${pct(pg.cheque)}.</div>
      <div class="cc-capa estimado"><div class="t">Estimado</div>Lo que todavía no tiene comprobante: ventas y compras nuevas, sueldos, impuestos y gastos. Cada mes = ½ (mismo mes del año anterior × tendencia de 12 meses) + ½ (promedio de los últimos 3 meses) de la <b>caja real</b>, menos lo que ya explican los comprobantes. Es el método con menor error contra 22 meses de caja real. Las ventas nuevas arrancan en cero y llegan a su ritmo en ${D.parametros.rampa_ventas_dias} días.</div>
      <div class="cc-capa memo"><div class="t">No pasa por el banco</div>Endosos, NC y compensaciones dentro de las órdenes de pago, cobros en granos. Se muestran abajo para entender por qué la deuda con proveedores no sale toda del banco.</div></div>`);
  }

  function alerta(D) {
    if (!D.dias_bajo_minimo) return null;
    const cob = D.cobertura.map(x => `${esc(x.opcion)}: <b style="color:var(--text)">${MU(x.usd)}</b> (${esc(x.nota)})`).join(" · ");
    return el(`<div class="cc-alerta"><b>El saldo de bancos queda por debajo de la caja mínima (${MU(D.caja_minima)}) ${D.dias_bajo_minimo} días hábiles</b>, desde el ${f.fecha(D.primer_dia_bajo)}. Lo peor: ${MU(D.minimo.usd)} el ${f.fecha(D.minimo.fecha)} (faltan ${MU(D.faltante_max)}).
      ${D.acciones.length ? `<br>Se corrieron ${D.acciones.length} pagos de proveedores que ya aceptaron atrasos (ver «Corridas de pago»).` : ""}${cob ? `<br>Para cubrirlo: ${cob}.` : ""}</div>`);
  }

  function grafico(D, host) {
    const g = el(`<div class="graf alto"></div>`);
    host.append(card("Saldo de bancos día por día", "Total (las tres capas) · sólo lo cierto · cierto + comprometido · caja mínima. Miles de USD.", g));
    const x = D.dias, b = G.base();
    G.montar(g, G.merge ? G.merge(b, {
      tooltip: { trigger: "axis", valueFormatter: v => K(v) + " mil" }, grid: { left: 8, right: 16, top: 24, bottom: 44, containLabel: true },
      legend: { data: ["Saldo esperado", "Sólo cierto", "Cierto + comprometido", "Caja mínima"] },
      xAxis: { type: "category", data: x, axisLabel: { formatter: fdc } }, yAxis: { type: "value", axisLabel: { formatter: v => NF0.format(v / 1e3) } },
      series: [
        { name: "Saldo esperado", type: "line", data: x.map(d => D.saldo[d]), symbol: "none", lineStyle: { width: 2.4, color: col("--s1") }, itemStyle: { color: col("--s1") }, areaStyle: { opacity: .06 } },
        { name: "Sólo cierto", type: "line", data: x.map(d => D.saldo_cierto[d]), symbol: "none", lineStyle: { width: 1.4, type: "dashed", color: col("--s3") }, itemStyle: { color: col("--s3") } },
        { name: "Cierto + comprometido", type: "line", data: x.map(d => D.saldo_comprometido[d]), symbol: "none", lineStyle: { width: 1.4, type: "dotted", color: col("--s7") }, itemStyle: { color: col("--s7") } },
        { name: "Caja mínima", type: "line", data: x.map(() => D.caja_minima), symbol: "none", lineStyle: { width: 1.2, color: col("--critical") }, itemStyle: { color: col("--critical") } },
      ] }) : { ...b, xAxis: { ...b.xAxis, type: "category", data: x }, yAxis: { ...b.yAxis, type: "value" }, series: [{ type: "line", data: x.map(d => D.saldo[d]) }] });
  }

  function controles(D, host, recalc) {
    const P = D.parametros;
    const c = el(`<div class="cc-ctl"></div>`);
    const vista = seg([["dia", "Días"], ["semana", "Semanas"], ["mes", "Meses"]], S.vista, v => { S.vista = v; guardarLocal(); repintarGrilla(); });
    const w1 = el(`<div class="cc-l">Columnas</div>`); w1.append(vista); c.append(w1);
    const dp = new Set(P.dias_pago || [1, 3]);
    const dias = el(`<div class="cc-l" title="Días de la semana en que se arman las corridas de pago (cheques y transferencias)">Corridas de pago<div class="cc-dias">${["L", "M", "X", "J", "V"].map((t, i) => `<button type="button" data-i="${i}" class="${dp.has(i) ? "on" : ""}">${t}</button>`).join("")}</div></div>`);
    $$("button", dias).forEach(b => b.onclick = () => { const i = +b.dataset.i; dp.has(i) ? dp.delete(i) : dp.add(i); if (!dp.size) dp.add(i); S.p.dias_pago = [...dp].sort(); recalc(); });
    c.append(dias);
    const w2 = el(`<div class="cc-l" title="Realidad: los proveedores se pagan como se les viene pagando (curva real de cada uno). Política: todo lo que vence se paga en la corrida anterior; lo vencido dentro de lo que el proveedor tolera se regulariza en ${P.plan_vencidas_semanas} semanas y lo demás va a negociar.">Pagos a proveedores</div>`);
    w2.append(seg([["realidad", "Como se viene pagando"], ["politica", "Política: al vencimiento"]], P.modo_pagos, v => { S.p.modo_pagos = v; recalc(); })); c.append(w2);
    const w3 = el(`<div class="cc-l" title="Historia: el método con menor error contra la caja real. Presupuesto: presupuesto × cumplimiento real contra el año anterior.">Lo que no tiene comprobante</div>`);
    w3.append(seg([["historia", "Según la caja real"], ["presupuesto", "Presupuesto × cumplimiento"]], P.crecimiento, v => { S.p.crecimiento = v; recalc(); })); c.append(w3);
    const num = (k, t, v, ayuda, esc_ = 1) => { const l = el(`<label title="${esc(ayuda)}">${t}<input type="number" step="any" value="${v == null ? "" : +(v / esc_).toFixed(3)}"></label>`); $("input", l).onchange = e => { const x = e.target.value; S.p[k] = x === "" ? null : +x * esc_; recalc(); }; return l; };
    c.append(num("caja_minima_usd", "Caja mínima (M USD)", P.caja_minima_usd, "Saldo de bancos por debajo del cual se marca faltante y se corren pagos", 1e6));
    if (P.crecimiento === "presupuesto") c.append(num("cumplimiento", `Cumplimiento (auto ${Math.round(100 * (D.cumplimiento.auto || 0))} %)`, P.cumplimiento, "Facturado real contra presupuesto. Vacío = automático (últimos 3 meses cerrados)", 1));
    c.append(num("horizonte_dias", "Horizonte (días)", P.horizonte_dias, "Días corridos desde la foto"));
    const chk = (k, t, ayuda) => { const l = el(`<label class="cc-chk" title="${esc(ayuda)}"><input type="checkbox" ${P[k] ? "checked" : ""}> ${t}</label>`); $("input", l).onchange = e => { S.p[k] = e.target.checked; recalc(); }; return l; };
    c.append(chk("cheque_al_vencimiento", "Cheque propio al vencimiento en vez de transferencia", "Lo que hoy se paga por transferencia en la corrida pasa a un cheque propio fechado al vencimiento de la factura"));
    c.append(chk("ajustar_liquidez", "Correr pagos si falta caja", "Si el saldo cae bajo la caja mínima, los pagos a proveedores que ya aceptaron atrasos se corren los días que toleraron"));
    c.append(chk("incluir_caja", "Sumar caja y fondos", "Suma efectivo, caja de seguridad y fondos a rendir al saldo de bancos"));
    const rs = el(`<button class="btn chico" title="Volver a los valores por defecto">Restablecer</button>`); rs.onclick = () => { S.p = {}; recalc(); }; c.append(rs);
    host.append(c);
  }

  const MIXC = { banco: "--s1", cheque: "--s7", cartera: "--s3", sin_caja: "--muted" };
  const mixBar = m => `<div class="cc-mix">${["banco", "cheque", "cartera", "sin_caja"].map(k => `<i style="width:${Math.round(100 * ((m || {})[k] || 0))}%;background:${col(MIXC[k])}" title="${k} ${Math.round(100 * ((m || {})[k] || 0))} %"></i>`).join("")}</div>`;
  const leyenda = `<div class="cc-ley"><span style="--c:${col("--s1")}">transferencia</span><span style="--c:${col("--s7")}">cheque propio</span><span style="--c:${col("--s3")}">endoso de cheques y cupones</span><span style="--c:${col("--muted")}">sin caja (NC, compensación, canje)</span></div>`;

  function corridas(D) {
    const filas = D.corridas.slice(0, 40);
    const t = el(`<div style="max-height:520px;overflow:auto"><table class="cc-t"><thead><tr><th>Corrida</th><th class="r">Total</th><th class="r">Transferencia</th><th class="r">Cheque propio</th><th class="r">Endosos</th><th class="r">Sin caja</th><th class="r">Vencidas</th><th class="r">Prov.</th></tr></thead><tbody>${filas.map((c, i) =>
      `<tr class="clic" data-i="${i}"><td><b>${c.dia} ${fdc(c.fecha)}</b></td><td class="r">${K(c.total)}</td><td class="r">${K(c.banco)}</td><td class="r">${K(c.cheque)}</td><td class="r">${K(c.cartera)}</td><td class="r">${K(c.sin_caja)}</td><td class="r">${K(c.vencidas)}</td><td class="r">${c.n_proveedores}</td></tr>`).join("")}</tbody></table></div>`);
    $$("tr.clic", t).forEach(tr => tr.onclick = () => {
      const sig = tr.nextElementSibling; if (sig && sig.classList.contains("det")) { sig.remove(); return; }
      const c = filas[+tr.dataset.i];
      const d = el(`<tr class="det"><td colspan="8"><table class="cc-t"><tbody>${c.proveedores.slice(0, 30).map(p => `<tr><td>${esc(p.nombre)}</td><td class="r">${K(p.total)}</td><td class="r">${K(p.banco)}</td><td class="r">${K(p.cheque)}</td><td class="r">${K(p.cartera)}</td><td class="r">${K(p.sin_caja)}</td></tr>`).join("")}${c.n_proveedores > 30 ? `<tr><td colspan="6" style="color:var(--muted)">y ${c.n_proveedores - 30} proveedores más</td></tr>` : ""}</tbody></table></td></tr>`);
      tr.after(d);
    });
    const acc = D.acciones.length ? `<div style="margin-top:10px;font-size:12.3px"><b>Pagos corridos por liquidez (${D.acciones.length})</b>${D.acciones.slice(0, 12).map(a => `<div style="color:var(--text-2)">${esc(a.contraparte)} · ${esc(a.doc)}: del ${fdc(a.de)} al ${fdc(a.a)} (${K(-a.usd)} mil)</div>`).join("")}</div>` : "";
    const c = card("Corridas de pago", `Dos días por semana se arman los pagos: cada proveedor con los instrumentos que acepta (12 meses de órdenes de pago). Sólo la transferencia y el cheque propio (a su fecha) salen del banco. ${D.parametros.modo_pagos === "politica" ? "Política: se paga en la corrida previa al vencimiento." : "Como se viene pagando: cada factura según la curva real de pago de su proveedor."} Tocá una corrida para ver los proveedores. Miles de USD.`, "");
    $(".cuerpo", c).append(t); if (acc) $(".cuerpo", c).append(el(`<div>${acc}</div>`));
    return c;
  }

  function negociacion(D) {
    const filas = D.negociacion.slice(0, 60);
    const t = el(`<div style="max-height:560px;overflow:auto">${leyenda}<table class="cc-t"><thead><tr><th>Proveedor</th><th class="r">Abierto</th><th class="r">Vencido</th><th class="r">Se paga en el horizonte</th><th class="r">Por OP (hist.)</th><th>Cómo se le paga</th><th>Trato</th><th>Qué hacer</th></tr></thead><tbody>${filas.map(p =>
      `<tr><td><b>${esc(p.nombre)}</b>${p.usd_12m ? `<div style="font-size:11px;color:var(--muted)">${MU(p.usd_12m)} pagados en 12 meses${p.plazo_cheque ? ` · cheques a ${p.plazo_cheque} d` : ""}</div>` : ""}</td>
        <td class="r">${K(p.abierto)}</td><td class="r">${K(p.vencido)}</td><td class="r">${K(p.a_pagar_horizonte)}</td><td class="r">${Math.round(100 * p.op_historico)} %</td>
        <td>${mixBar(p.mix)}</td><td><span class="cc-clase ${esc(p.clase)}">${esc(p.clase)}</span>${p.dias_tolerados ? `<div style="font-size:11px;color:var(--muted)">tolera ${p.dias_tolerados} d</div>` : ""}</td>
        <td class="cc-sug">${p.sugerencias.map(s => `<div>${esc(s)}</div>`).join("")}</td></tr>`).join("")}</tbody></table></div>`);
    const c = card("Proveedores: condiciones y negociación", "Lo que se les debe, cuánto de eso históricamente se cancela con orden de pago, con qué instrumentos y cómo reaccionaron a los atrasos. Sirve para negociar plazo o endosos sin romper la relación ni la liquidez. Miles de USD.", "");
    $(".cuerpo", c).append(t); return c;
  }

  function bancos(D, recalc) {
    const b = D.saldo_inicial;
    const t = el(`<div class="cc-bancos"><table class="cc-t"><thead><tr><th>Cuenta</th><th class="r">Contable (USD)</th><th class="r">Homebanking (USD)</th></tr></thead><tbody>${b.bancos.filter(x => Math.abs(x.contable_usd) >= 1 || x.editado).map(x =>
      `<tr><td>${esc(x.nombre)}<div style="font-size:11px;color:var(--muted)">${esc(x.cuenta)} · ${esc(x.moneda)}</div></td><td class="r">${NF0.format(x.contable_usd)}</td><td class="r"><input data-c="${esc(x.cuenta)}" type="number" step="any" placeholder="${NF0.format(x.contable_usd)}" value="${x.editado ? x.usd : ""}"></td></tr>`).join("")}
      <tr class="tot"><td><b>Bancos</b></td><td class="r"><b>${NF0.format(b.total_bancos)}</b></td><td></td></tr>
      <tr><td style="color:var(--text-2)">Caja, caja de seguridad y fondos a rendir ${D.parametros.incluir_caja ? "(sumados)" : "(no sumados)"}</td><td class="r">${NF0.format(b.caja)}</td><td></td></tr>
      <tr><td style="color:var(--text-2)">Inversiones (comitentes, colocaciones): reserva, no se suma</td><td class="r">${NF0.format(b.inversiones)}</td><td></td></tr></tbody></table></div>`);
    const c = card("Saldo de bancos de partida", "El sistema propone el saldo contable de cada cuenta a la fecha de la foto. Si cargás el del homebanking, la proyección parte de ése (se guarda para todos).", "", { acc: D.edita ? `<button class="btn pri chico">Guardar saldos</button>` : "" });
    $(".cuerpo", c).append(t);
    const bt = $(".acc button", c);
    if (bt) bt.onclick = async () => { const s = {}; $$("input[data-c]", t).forEach(i => { if (i.value !== "") s[i.dataset.c] = +i.value; }); try { await api("/api/tesoreria/causal/parametros", { method: "POST", body: { saldos_banco: s } }); toast("Saldos guardados"); recalc(); } catch (e) { toast(e.message, 8000); } };
    return c;
  }

  function revisar(D) {
    if (!D.revisar.length) return null;
    const c = card("Fuera de la proyección: revisar", `Comprobantes que no se cuentan porque los datos dicen que no son caja en las fechas del sistema (${MU(D.revisar_total)}). Confirmar con Tesorería y, si corresponde, cargarlos a mano.`, "");
    $(".cuerpo", c).append(el(`<div style="max-height:360px;overflow:auto"><table class="cc-t"><thead><tr><th>Tipo</th><th>Contraparte</th><th>Comprobante</th><th>Fecha</th><th class="r">USD</th><th>Por qué</th></tr></thead><tbody>${D.revisar.slice(0, 120).map(r =>
      `<tr><td>${esc(r.tipo)}</td><td>${esc(r.contraparte)}</td><td>${esc(r.doc)}</td><td>${fdc(r.fecha)}</td><td class="r">${NF0.format(r.usd)}</td><td style="font-size:11.5px;color:var(--text-2)">${esc(r.motivo)}</td></tr>`).join("")}</tbody></table></div>`));
    return c;
  }

  async function render(raiz) {
    const root = el(`<div></div>`); raiz.append(el(`<div class="no-validada" style="border-left:4px solid #B3261E;padding:10px 14px;margin:0 0 14px;background:transparent"><b style="color:#B3261E;letter-spacing:.06em">NO VALIDADA</b> · <b>Esta proyección no se usa para decidir.</b> Tiene cinco diferencias abiertas con el mayor: deudores 40,6 contra 111,7 M USD; certificados de granos 290 contra 0; cheques 3,3 contra 12,1; préstamos; proveedores vencidos supuestos pagados a 10 días. Se valida cuando las cinco quedan debajo del 2 % y Tesorería firma. Para decidir: la posición del día y el flujo de bancos conciliado (Caja diaria).</div>`)); raiz.append(root);   // revisión 30/11/2026, punto 11: hasta validarla contra el mayor
    const pintar = async () => {
      guardarLocal();
      $$(".cc-por").forEach(x => x.remove());
      root.innerHTML = `<div class="cc-cargando">Calculando la caja con los comprobantes y el comportamiento de cada cliente y proveedor (≈ 10 s)…</div>`;
      let D;
      try { D = await traer(); } catch (e) { root.innerHTML = `<div class="vacio">${esc(e.message)}</div>`; return; }
      if (D.vacio) {
        root.innerHTML = `<div class="vacio">${esc(D.mensaje)}</div>`;
        if (D.edita !== false) { const b = el(`<button class="btn pri" style="margin-top:12px">Actualizar comportamiento</button>`); b.onclick = () => medir(b); root.append(b); }
        return;
      }
      S.D = D; root.innerHTML = "";
      const top = el(`<div class="cc-top"><div class="mut">Foto del ${f.fecha(D.fecha)} · TC ${NF0.format(D.tc)} · comportamiento medido el ${f.fecha(D.comportamiento.calculado)} (${D.comportamiento.clientes} clientes, ${D.comportamiento.proveedores} proveedores) · hasta el ${f.fecha(D.hasta)}</div><div style="display:flex;gap:8px"></div></div>`);
      if (D.edita) {
        const b1 = el(`<button class="btn chico" title="Vuelve a leer del ERP cómo cobra cada cliente y cómo se paga a cada proveedor (≈ 40 s, con VPN)">↻ Actualizar comportamiento</button>`); b1.onclick = () => medir(b1);
        const b2 = el(`<button class="btn chico" title="Guarda esta proyección para compararla con lo real más adelante">Congelar estimación</button>`);
        b2.onclick = async () => { const id = prompt("Nombre de la estimación", "est_" + D.fecha.replaceAll("-", "") + "_causal"); if (!id) return; try { const r = await api("/api/tesoreria/causal/congelar", { method: "POST", body: { id, p: S.p } }); toast("Guardada: " + r.archivo, 7000); } catch (e) { toast(e.message, 8000); } };
        $("div:last-child", top).append(b1, b2);
      }
      root.append(top);
      const fm = D.dias.filter(d => d.slice(0, 7) === D.fecha.slice(0, 7)).pop();
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Bancos hoy", v: MU(D.saldo_inicial.usado), s: `contable${D.saldo_inicial.bancos.some(b => b.editado) ? " + homebanking" : ""} · inversiones ${MU(D.saldo_inicial.inversiones)} aparte` },
        { l: "Al cierre del mes", v: MU(D.saldo[fm]), s: f.fecha(fm), tono: D.saldo[fm] < D.caja_minima ? "neg" : "" },
        { l: "Mínimo del horizonte", v: MU(D.minimo.usd), s: f.fecha(D.minimo.fecha), tono: D.minimo.usd < D.caja_minima ? "neg" : "" },
        { l: "Días bajo la caja mínima", v: String(D.dias_bajo_minimo), s: `mínima ${MU(D.caja_minima)}`, tono: D.dias_bajo_minimo ? "neg" : "" },
        { l: "Falta como máximo", v: MU(D.faltante_max), s: D.faltante_max > 0 ? "para no bajar del mínimo" : "no falta" },
        { l: "Cartera de valores hoy", v: MU(D.cartera.hoy_usd), s: `${D.cartera.hoy_n} cheques · se endosan ${MU(D.cartera.endosado_usd)} en el horizonte` },
      ]));
      const al = alerta(D); if (al) root.append(al);
      const wm = el(`<div class="cc-modo"></div>`);
      wm.append(seg([["todos", "Todos los conceptos"], ["capas", "Banco por capas"], ["contraste", "Estimado contra real"]], S.modo, v => { S.modo = v; guardarLocal(); pintar(); }));
      root.append(wm);
      if (S.modo === "contraste") { contraste(root); return; }
      if (S.modo === "capas") root.append(capasCard(D));
      controles(D, root, pintar);
      grafico(D, root);
      const wp = el(`<div style="margin-top:14px"></div>`); wp.append(puenteCard(D)); root.append(wp);
      gridHost = el(`<div style="margin-top:14px"></div>`); root.append(gridHost); repintarGrilla();
      root.append(el(`<div style="font-size:12px;color:var(--text-2);margin:6px 2px 0">${S.modo === "todos" ? "Cada renglón es un tipo de movimiento, sin netear: bancos, cartera de cheques de terceros, pagos a proveedores y cobranzas por medio de pago. " : ""}Tocá un renglón para abrirlo en sus conceptos, contrapartes y comprobantes; en el comprobante, ⓘ muestra por qué cae ese día y por ese importe.</div>`));
      const we = el(`<div style="margin-top:14px"></div>`); we.append(endososCard(D, pintar)); root.append(we);
      const dos = el(`<div class="cc-2"></div>`); dos.append(corridas(D), bancos(D, pintar)); root.append(dos);
      const w3 = el(`<div style="margin-top:14px"></div>`); w3.append(negociacion(D)); root.append(w3);
      const rv = revisar(D); if (rv) { const w = el(`<div style="margin-top:14px"></div>`); w.append(rv); root.append(w); }
      if (D.avisos && D.avisos.length) root.append(el(`<div class="aviso" style="margin-top:12px">${D.avisos.map(esc).join("<br>")}</div>`));
    };
    async function medir(b) { b.disabled = true; b.textContent = "Leyendo el ERP…"; try { const r = await api("/api/tesoreria/causal/comportamiento", { method: "POST", body: {} }); toast(`Comportamiento medido: ${r.clientes} clientes, ${r.proveedores} proveedores (${r.segundos} s)`, 6000); pintar(); } catch (e) { toast(e.message, 9000); b.disabled = false; b.textContent = "↻ Actualizar comportamiento"; } }
    await pintar();
  }

  // Es la «Proyección» de Tesorería (un solo número de caja); #/teso-caja queda como alias.
  UI.vista({ id: "teso-proyeccion", grupo: "Tesorería", titulo: "Proyección", icono: "grafico", filtros: [], despues: "teso-posicion",
    sub: "Saldo de bancos día a día desde los comprobantes y el comportamiento real de cada cliente y proveedor", render });
  window.addEventListener("hashchange", () => { if (location.hash === "#/teso-caja") location.hash = "#/teso-proyeccion"; });
  if (location.hash === "#/teso-caja") location.hash = "#/teso-proyeccion";
})();
