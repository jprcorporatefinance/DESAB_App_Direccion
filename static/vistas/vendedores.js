/* Comercial · vendedores: ranking y eficiencia, ficha de cada vendedor con sus clientes, clientes nuevos y perdidos por zona
   y ejercicio (cohortes, NRR y GRR), y las zonas con su EVA y sus vendedores. Datos: /api/comercial/*.
   Un usuario vendedor ve sólo su cartera (el servidor filtra). */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, f, esc, seg, col } = UI;
  const usd = x => x == null ? "–" : "USD " + f.usd(x);
  const pct = (x, d = 1) => x == null ? "–" : f.P(x, d);
  const num = (x, d = 0) => x == null ? "–" : f.N(x, d);
  const sgn = x => x == null ? "–" : (x > 0 ? "+" : "") + f.P(x, 1);
  const MED = ["🥇", "🥈", "🥉"];
  let RES = null, RES_t = 0;
  const S = { per: "ltm", met: "venta", mat: "ret", ej: null, zona: "Total", vend: null, est: "todos", buscar: "", orden: { k: "venta", d: -1 } };

  // ---------------------------------------------------------------- estilos propios (tema claro y oscuro)
  if (!document.getElementById("com-css")) {
    const st = document.createElement("style"); st.id = "com-css";
    st.textContent = `
:root{--cm-ret:#2563eb;--cm-nue:#0f8a66;--cm-rec:#6d54c4;--cm-per:#d95d39;--cm-oro:#c88a14;--cm-plata:#8a96a8;--cm-bronce:#b0683a}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--cm-ret:#5889f7;--cm-nue:#22a07c;--cm-rec:#917be0;--cm-per:#dd6440;--cm-oro:#d49b24;--cm-plata:#9ba6b8;--cm-bronce:#c98552}}
:root[data-theme="dark"]{--cm-ret:#5889f7;--cm-nue:#22a07c;--cm-rec:#917be0;--cm-per:#dd6440;--cm-oro:#d49b24;--cm-plata:#9ba6b8;--cm-bronce:#c98552}
.cm-barra{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:12px}.cm-barra .mut{font-size:12px;color:var(--text-2)}
.cm-podio{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:14px}
.cm-p{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:14px 16px;cursor:pointer;position:relative;overflow:hidden;transition:transform .14s,border-color .14s}
.cm-p:hover{transform:translateY(-2px);border-color:var(--line-2)}.cm-p::before{content:"";position:absolute;inset:0 0 auto 0;height:4px;background:var(--c)}
.cm-p .md{font-size:26px;line-height:1}.cm-p .nm{font-weight:680;font-size:15px;margin-top:6px}.cm-p .zn{color:var(--text-2);font-size:12px}
.cm-p .vv{font-size:22px;font-weight:700;letter-spacing:-.02em;margin-top:8px;font-variant-numeric:tabular-nums}
.cm-p .mini{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:10px;font-size:11.5px;color:var(--text-2)}.cm-p .mini b{display:block;color:var(--text);font-size:13px;font-variant-numeric:tabular-nums}
.cm-hall{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-bottom:14px}
.cm-h{border:1px solid var(--line);border-left:4px solid var(--c);border-radius:10px;padding:10px 13px;background:var(--surface);font-size:12.5px;line-height:1.45}.cm-h b{display:block;margin-bottom:3px;font-size:13px}
.cm-t{width:100%;border-collapse:collapse;font-size:12.3px}.cm-t th{position:sticky;top:0;background:var(--surface-2);text-align:right;padding:6px 8px;font-weight:620;color:var(--text-2);border-bottom:1px solid var(--line-2);white-space:nowrap;cursor:pointer;user-select:none}
.cm-t th:first-child,.cm-t th:nth-child(2),.cm-t td:nth-child(2),.cm-t td:nth-child(3),.cm-t th:nth-child(3){text-align:left}
.cm-t td{padding:5px 8px;border-bottom:1px solid var(--line);text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.cm-t tr.clic{cursor:pointer}.cm-t tr.clic:hover td{background:var(--surface-2)}
.cm-t th.ord::after{content:" ▾";color:var(--accent)}.cm-t th.ord.asc::after{content:" ▴"}
.cm-tw{overflow:auto;max-height:620px;border:1px solid var(--line);border-radius:10px}
.cm-chip{display:inline-block;border-radius:999px;padding:1px 8px;font-size:11px;font-weight:650;white-space:nowrap}
.cm-e-tradicional{background:color-mix(in srgb,var(--cm-ret) 16%,transparent);color:var(--cm-ret)}.cm-e-nuevo{background:color-mix(in srgb,var(--cm-nue) 16%,transparent);color:var(--cm-nue)}
.cm-e-recuperado{background:color-mix(in srgb,var(--cm-rec) 16%,transparent);color:var(--cm-rec)}.cm-e-perdido{background:color-mix(in srgb,var(--cm-per) 18%,transparent);color:var(--cm-per)}
.cm-e-en-riesgo{background:color-mix(in srgb,var(--warning) 20%,transparent);color:color-mix(in srgb,var(--warning) 75%,var(--text))}.cm-e-activo,.cm-e-sin-compras-12-m{background:var(--surface-3);color:var(--text-2)}
.cm-cab{display:flex;gap:18px;align-items:center;flex-wrap:wrap}.cm-av{width:56px;height:56px;border-radius:14px;display:grid;place-items:center;font-weight:750;font-size:20px;color:#fff;background:linear-gradient(135deg,var(--accent-2),var(--cm-ret))}
.cm-cab h2{font-size:20px !important}.cm-gauge{min-width:220px;flex:1;max-width:380px}.cm-gauge .tr{height:10px;border-radius:6px;background:var(--surface-3);overflow:hidden}.cm-gauge .tr i{display:block;height:100%;border-radius:6px;background:linear-gradient(90deg,var(--cm-per),var(--cm-oro),var(--cm-nue))}
.cm-flujo{display:grid;grid-template-columns:1fr 70px 1fr;gap:6px;align-items:stretch;min-height:260px}
.cm-col{display:flex;flex-direction:column;gap:3px}.cm-blk{border-radius:8px;color:#fff;padding:6px 10px;display:flex;flex-direction:column;justify-content:center;min-height:30px;font-size:12px;line-height:1.25}
.cm-blk b{font-size:15px;font-variant-numeric:tabular-nums}.cm-flecha{display:grid;place-items:center;color:var(--muted);font-size:28px}
.cm-zonas{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:12px}
.cm-z{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:14px 16px;display:grid;gap:8px}
.cm-z .top{display:flex;justify-content:space-between;align-items:baseline;gap:8px}.cm-z h3{margin:0;font-size:15px}.cm-z .big{font-size:20px;font-weight:700;font-variant-numeric:tabular-nums}
.cm-z .g3{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;font-size:11.5px;color:var(--text-2)}.cm-z .g3 b{display:block;font-size:13.5px;color:var(--text);font-variant-numeric:tabular-nums}
.cm-vb{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) auto;gap:6px;align-items:center;font-size:12px;cursor:pointer}.cm-vb:hover{color:var(--accent)}
.cm-vb .b{height:7px;border-radius:4px;background:var(--surface-3);overflow:hidden}.cm-vb .b i{display:block;height:100%;background:var(--cm-ret);border-radius:4px}
.cm-chips{display:flex;gap:6px;flex-wrap:wrap}.cm-chips button{border:1px solid var(--line-2);background:var(--surface);border-radius:999px;padding:3px 10px;font-size:12px;cursor:pointer;color:var(--text-2)}
.cm-chips button.on{background:var(--accent-bg);border-color:var(--accent-2);color:var(--text);font-weight:620}
.cm-ley{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--text-2);margin-top:8px}.cm-ley i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
@media (max-width:760px){.cm-podio{grid-template-columns:1fr}.cm-flujo{grid-template-columns:1fr 36px 1fr}}`;
    document.head.append(st);
  }
  // tooltip de cantidades enteras (G.barras formatea con 2 decimales)
  const tipN = cats => ({ tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: ps => `<b>${esc(cats[ps[0].dataIndex])}</b>` +
    ps.map(p => `<div style="display:flex;justify-content:space-between;gap:14px;min-width:180px"><span><i style="display:inline-block;width:9px;height:9px;border-radius:3px;background:${p.color};margin-right:6px"></i>${esc(p.seriesName)}</span><b>${f.N(Math.abs(p.value))}</b></div>`).join("") } });
  const C_FLUJO = () => ({ ret: col("--cm-ret"), nue: col("--cm-nue"), rec: col("--cm-rec"), per: col("--cm-per") });

  // ---------------------------------------------------------------- datos y piezas
  async function res(forzar) {
    if (!RES || forzar || Date.now() - RES_t > 120000) { RES = await api("/api/comercial/resumen"); RES_t = Date.now(); }
    if (!S.ej) S.ej = String(RES.ej_ult);
    return RES;
  }
  const tip = (D, k, txt) => { const d = D.def[k]; return d ? `<span class="tipi" data-tip-t="${esc(d.t)}" data-tip="${esc(d.d)}" data-tip-f="${esc(d.f)}">${txt || esc(d.t)}</span>` : (txt || k); };
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const aviso = (t, c = "info") => el(`<div class="aviso ${c}">${t}</div>`);
  const irFicha = id => { S.vend = id; if (location.hash === "#/vendedor-ficha") UI.rutear(); else location.hash = "#/vendedor-ficha"; };
  const ejNom = D => `EJ${D.ej_ult % 100}`, ejAct = D => `EJ${D.ej_act % 100}`;
  const metVal = (o, m, per) => m === "indice" ? o.indice : (o[per] || {})[m];
  const fmtMet = (m, v) => m === "indice" ? (v == null ? "–" : f.N(v, 0)) : usd(v);
  const metNom = { venta: "Venta", contrib: "Contribución después del crédito", eva: "EVA aproximado", indice: "Índice de eficiencia" };
  const metDef = { venta: "venta", contrib: "contrib", eva: "eva", indice: "indice" };
  const cabecera = (D, extra) => {
    const b = el(`<div class="cm-barra"></div>`);
    b.append(seg(Object.entries(D.periodos).map(([k, t]) => [k, k === "ltm" ? "Últimos 12 meses" : k === "ytd" ? `${ejAct(D)} a la fecha` : ejNom(D)]), S.per, v => { S.per = v; UI.rutear(); }));
    if (extra) b.append(extra);
    b.append(el(`<span class="mut">${esc(D.periodos[S.per])} · cierre ${f.mes(D.cerrado)} · vendedor por cliente: ${D.fuente_vendedor === "erp" ? "ERP, comprobante por comprobante" : "propuesta del presupuesto por organigrama"}</span>`));
    return b;
  };

  // ---------------------------------------------------------------- gráfico de ranking (barras horizontales con puesto y medalla)
  function ranking(div, filas, m, per, D) {
    const vals = filas.map(o => metVal(o, m, per) ?? 0);
    const cats = filas.map((o, i) => `${i < 3 ? MED[i] + " " : (i + 1) + ". "}${o.nombre}`);
    const ac = col("--s1"), oro = [col("--cm-oro"), col("--cm-plata"), col("--cm-bronce")], neg = col("--cm-per");
    const o = G.merge(G.base(), {
      grid: { left: 8, right: 74, top: 6, bottom: 6, containLabel: true },
      tooltip: { trigger: "item", formatter: q => { const x = filas[q.dataIndex], p = x[per] || {};
        return `<b>${esc(cats[q.dataIndex])}</b> <span style="color:${col("--muted")}">${esc(x.plaza || "")}</span>` +
          [["Venta", usd(p.venta)], ["Crecimiento mismos meses", sgn(x.ytd.crec)], ["Margen bruto", pct(p.mb_pct)], ["Contribución después del crédito", `${usd(p.contrib)} · ${pct(p.contrib_pct)}`],
           ["EVA aproximado", usd(p.eva)], ["Clientes activos", num(p.activos)], ["NRR mismos meses", pct(x.rel.nrr, 0)], ["Índice de eficiencia", x.indice == null ? "cartera chica" : f.N(x.indice, 0) + " / 100"]]
            .map(([a, b]) => `<div style="display:flex;justify-content:space-between;gap:14px;min-width:250px"><span>${a}</span><b style="font-variant-numeric:tabular-nums">${b}</b></div>`).join("") +
          `<div style="margin-top:6px;color:${col("--muted")}">Clic: ficha del vendedor</div>`; } },
      xAxis: { type: "value", axisLabel: { formatter: v => m === "indice" ? f.N(v) : f.M(v, Math.abs(v) < 1e6 ? 1 : 0) } },
      yAxis: { type: "category", inverse: true, data: cats, axisLabel: { fontSize: 11.5, color: col("--text"), width: 190, overflow: "truncate" } },
      series: [{ type: "bar", barMaxWidth: 15, barCategoryGap: "28%", data: vals.map((v, i) => ({ value: v, itemStyle: { color: v < 0 ? neg : i < 3 ? oro[i] : ac, borderRadius: v < 0 ? [4, 0, 0, 4] : [0, 4, 4, 0] } })),
        label: { show: true, position: "right", color: col("--text-2"), fontSize: 11, formatter: q => fmtMet(m, q.value) } }],
    });
    const ch = G.montar(div, o);
    if (ch) { ch.off("click"); ch.on("click", q => irFicha(filas[q.dataIndex].id)); }
  }

  // ---------------------------------------------------------------- tabla ordenable de indicadores
  function tablaInd(D, filas, per) {
    const E = D.ej_ult % 100;
    const cols = [
      ["pos", "#", null, o => o.pos, x => x], ["nombre", "Vendedor", null, o => o.nombre, esc], ["plaza", "Zona", null, o => o.plaza || "", esc],
      ["venta", "Venta", "venta", o => o[per].venta, usd], ["crec", "Crec. mismos meses", "crec", o => o.ytd.crec, sgn],
      ["mb_pct", "MB %", "mb_pct", o => o[per].mb_pct, pct], ["credito", "Costo crédito", "credito", o => o[per].credito, usd],
      ["contrib_pct", "Contrib. %", "contrib_pct", o => o[per].contrib_pct, pct], ["eva", "EVA", "eva", o => o[per].eva, usd],
      ["activos", "Activos", "activos", o => o[per].activos, num], ["vpc", "Venta/cliente", "vpc", o => o[per].vpc, usd],
      ["meses", "Meses c/compra", "meses", o => o[per].meses, x => num(x, 1)], ["fac", "Fact./cliente", "fac", o => o[per].fac, x => num(x, 1)],
      ["rubros", "Rubros/cliente", "rubros", o => o[per].rubros, x => num(x, 2)], ["multi", "Venta cruzada", "multi", o => o[per].multi, x => pct(x, 0)],
      ["n80", "Pareto 80 %", "n80", o => o[per].n80, num], ["hhi", "HHI", "hhi", o => o[per].hhi, num], ["top1", "Mayor cliente", "top1", o => o[per].top1, x => pct(x, 0)],
      ["trad", "Tradicionales", "trad", o => o.rel.trad, num], ["ret_trad", "Ret. trad.", "ret_trad", o => o.rel.ret_trad, x => pct(x, 0)],
      ["nrr_trad", "Venta ret. trad.", "nrr_trad", o => o.rel.nrr_trad, x => pct(x, 0)],
      ["nuevos", `Nuevos EJ${E}`, "nuevos", o => o.rel.nuevos_eu, num], ["renov", "Renovación", "renov", o => o.rel.renov, x => pct(x, 0)],
      ["nuevos_ytd", `Nuevos ${ejAct(D)}`, "nuevos", o => o.rel.nuevos_ytd, num], ["recup", `Recup. EJ${E}`, "recuperados", o => o.rel.recup_eu, num],
      ["perdidos", "Perdidos", "perdidos", o => o.rel.perdidos, num], ["riesgo", "En riesgo", "riesgo", o => o.rel.riesgo, num],
      ["nrr", "NRR", "nrr", o => o.rel.nrr, x => pct(x, 0)], ["grr", "GRR", "grr", o => o.rel.grr, x => pct(x, 0)],
      ["plazo", "Plazo", "plazo", o => o[per].plazo, x => x == null ? "–" : f.N(x) + " d"], ["riesgo_alto", "Riesgo alto", "riesgo_alto", o => o.rel.riesgo_alto, x => pct(x, 0)],
      ["atraso", "Atraso", "atraso", o => o.rel.atraso, x => x == null ? "–" : f.N(x) + " d"], ["cyo", "Cuenta y orden", "cyo", o => o[per].cyo, x => pct(x, 0)],
      ["indice", "Índice", "indice", o => o.indice, x => x == null ? "–" : f.N(x)]];
    const w = el(`<div class="cm-tw"></div>`);
    const pinta = () => {
      const c = cols.find(x => x[0] === S.orden.k) || cols[3];
      const fs = filas.slice().sort((a, b) => { const va = c[3](a), vb = c[3](b); if (va == null) return 1; if (vb == null) return -1; return (va > vb ? 1 : va < vb ? -1 : 0) * S.orden.d; });
      w.innerHTML = `<table class="cm-t"><thead><tr>${cols.map(x => `<th data-k="${x[0]}" class="${x[0] === S.orden.k ? "ord" + (S.orden.d > 0 ? " asc" : "") : ""}">${x[2] ? tip(D, x[2], esc(x[1])) : esc(x[1])}</th>`).join("")}</tr></thead><tbody>` +
        fs.map(o => `<tr class="clic" data-id="${o.id}">${cols.map(x => { const v = x[3](o); const neg = typeof v === "number" && v < 0 && ["crec", "eva", "contrib_pct"].includes(x[0]); return `<td${neg ? ' class="neg"' : ""}>${x[4](v)}</td>`; }).join("")}</tr>`).join("") + "</tbody></table>";
      w.querySelectorAll("th").forEach(th => th.onclick = () => { const k = th.dataset.k; S.orden = { k, d: S.orden.k === k ? -S.orden.d : -1 }; pinta(); });
      w.querySelectorAll("tr.clic").forEach(tr => tr.onclick = () => irFicha(+tr.dataset.id));
    };
    pinta();
    return w;
  }

  // ====================================================================== 1. Ranking y eficiencia
  UI.vista({ id: "vendedores", grupo: "Comercial", modulo: "comercial", titulo: "Vendedores: ranking y eficiencia", icono: "gente",
    sub: "Cuánto vende cada uno, con qué margen, cuánto le cuesta el crédito, cómo atiende, retiene y renueva su cartera",
    render: async root => {
      const D = await res();
      const V = D.vendedores, per = S.per, E = D.ej_ult % 100;
      root.append(cabecera(D, seg([["venta", "Venta"], ["contrib", "Contribución"], ["eva", "EVA"], ["indice", "Índice"]], S.met, v => { S.met = v; UI.rutear(); })));
      if (!V.length) { root.append(aviso("No hay vendedores con cartera en el período.")); return; }
      const tv = V.reduce((a, o) => a + o[per].venta, 0) + (D.sin_vendedor ? D.sin_vendedor[per].venta : 0);
      const tva = V.reduce((a, o) => a + o[per].venta_ant, 0);
      const mb = V.reduce((a, o) => a + o[per].mb, 0), cr = V.reduce((a, o) => a + o[per].credito, 0);
      const ev = V.reduce((a, o) => a + (o[per].eva || 0), 0);
      const fy = D.flujos.find(x => x.ej === "ytd" && x.plaza === "Total") || {}, fe = D.flujos.find(x => x.ej === D.ej_ult && x.plaza === "Total") || {};
      const vt = V.reduce((a, o) => a + o[per].venta, 0);
      root.insertAdjacentHTML("beforeend", kpis([
        { l: tip(D, "venta", "Venta del período"), v: usd(tv), s: D.solo_vendedor ? "tu cartera" : `${num(D.n_vendedores)} vendedores · ${pct((D.cobertura.venta_ltm_con_vendedor) / (D.cobertura.venta_ltm || 1), 0)} de la venta 12 m con vendedor`, d: per === "ytd" ? `${sgn(tva ? vt / tva - 1 : null)} contra los mismos meses` : "", dc: vt >= tva ? "pos" : "neg" },
        { l: tip(D, "mb_pct"), v: pct(mb / (vt || 1)), s: `margen bruto ${usd(mb)}` },
        { l: tip(D, "contrib_pct"), v: pct((mb - cr) / (vt || 1)), s: `crédito al ${pct(D.wacc)} anual: ${usd(cr)}`, tono: mb - cr < 0 ? "neg" : "pos" },
        { l: tip(D, "eva", "EVA de las carteras"), v: usd(ev), s: "aproximado, con la estructura de la plaza y central", tono: ev < 0 ? "neg" : "pos" },
        { l: tip(D, "nrr", `NRR ${ejNom(D)}`), v: pct(fe.nrr, 0), s: `GRR ${pct(fe.grr, 0)} · en lo que va NRR ${pct(fy.nrr, 0)}`, tono: (fe.nrr || 0) >= 1 ? "pos" : "av" },
        { l: tip(D, "nuevos", `Nuevos y perdidos ${ejNom(D)}`), v: `+${num(fe.nuevos)} / −${num(fe.perdidos)}`, s: `ganada ${usd(fe.venta_nuevos)} · perdida ${usd(fe.venta_perdida)}`, tono: (fe.nuevos || 0) >= (fe.perdidos || 0) ? "pos" : "neg" }]));
      if (D.hallazgos && D.hallazgos.length) {
        const h = el(`<div class="cm-hall"></div>`);
        const cc = { ok: col("--good"), no: col("--critical"), av: col("--warning") };
        D.hallazgos.forEach(x => h.append(el(`<div class="cm-h" style="--c:${cc[x.tipo] || col("--line-2")}"><b>${esc(x.t)}</b>${esc(x.d)}</div>`)));
        root.append(h);
      }
      if (D.solo_vendedor) {
        const o = V[0];
        root.append(card("Tu posición", "", el(`<div style="font-size:15px">Puesto <b>${o.pos}</b> de ${D.n_vendedores} por venta de 12 meses${o.pos_indice ? ` · puesto <b>${o.pos_indice}</b> en el índice de eficiencia (${f.N(o.indice)} / 100)` : ""}. <a href="#/vendedor-ficha" class="lnk">Ver tu ficha →</a></div>`)));
        return;
      }
      const m = S.met;
      const orden = V.filter(o => metVal(o, m, per) != null && (m === "indice" || Math.abs(o[per].venta) > 1)).sort((a, b) => metVal(b, m, per) - metVal(a, m, per));
      // podio
      const pod = el(`<div class="cm-podio"></div>`);
      const cP = [col("--cm-oro"), col("--cm-plata"), col("--cm-bronce")];
      orden.slice(0, 3).forEach((o, i) => {
        const p = o[per], x = el(`<div class="cm-p" style="--c:${cP[i]}"><div class="md">${MED[i]}</div><div class="nm">${esc(o.nombre)}</div><div class="zn">${esc(o.plaza || "")}${o.region ? " · región " + o.region : ""}</div>
          <div class="vv">${fmtMet(m, metVal(o, m, per))}</div><div class="mini"><span>${tip(D, "contrib_pct", "Contrib.")}<b>${pct(p.contrib_pct)}</b></span><span>${tip(D, "nrr", "NRR")}<b>${pct(o.rel.nrr, 0)}</b></span><span>${tip(D, "activos", "Clientes")}<b>${num(p.activos)}</b></span></div></div>`);
        x.onclick = () => irFicha(o.id); pod.append(x);
      });
      root.append(pod);
      const gR = grafDiv(); gR.style.height = Math.max(320, orden.length * 21 + 30) + "px";
      const cola = orden.slice(-5).reverse().map(o => esc(o.nombre)).join(", ");
      root.append(fila(card(`Ranking por ${metNom[m].toLowerCase()} · ${esc(D.periodos[per])}`, `${tip(D, metDef[m], metNom[m])}. Clic en una barra para abrir la ficha. Los cinco de abajo: ${cola}.`, gR)));
      ranking(gR, orden, m, per, D);
      // matriz
      const rel = V.filter(o => o.ltm.venta >= D.min_rank);
      const gM = grafDiv("alto");
      const mats = { ret: ["Crecimiento × venta retenida de tradicionales", "crec", "nrr_trad"], val: ["Venta × contribución después del crédito", "venta", "contrib_pct"], nrr: ["NRR × renovación", "nrr", "renov"] };
      const mm = mats[S.mat];
      const gx = { crec: o => o.ytd.crec, venta: o => o[per].venta, nrr: o => o.rel.nrr }, gy = { nrr_trad: o => o.rel.nrr_trad, contrib_pct: o => o[per].contrib_pct, renov: o => o.rel.renov };
      const ux = { crec: "%", venta: "M", nrr: "%" }, tx = { crec: "Crecimiento mismos meses", venta: "Venta", nrr: "NRR mismos meses" }, ty = { nrr_trad: "Venta retenida de tradicionales", contrib_pct: "Contribución % después del crédito", renov: "Renovación (nuevos ÷ activos)" };
      const pts = rel.filter(o => gx[mm[1]](o) != null && gy[mm[2]](o) != null).map(o => ({ n: o.nombre, x: gx[mm[1]](o), y: gy[mm[2]](o), r: o[per].venta, g: o.region ? "Región " + o.region : "Sin región", id: o.id,
        txt: `${o.plaza || ""} · ${o[per].activos} clientes · índice ${o.indice == null ? "–" : f.N(o.indice)}` }));
      // los extremos se dibujan en el borde (el tooltip da el valor real) para que no aplasten al resto
      const lim = a => { const v = a.slice().sort((p, q) => p - q); if (v.length < 6) return [null, null]; const q = k => v[Math.min(v.length - 1, Math.max(0, Math.round(k * (v.length - 1))))]; const r = q(.9) - q(.1); return [q(.1) - .6 * r, q(.9) + .6 * r]; };
      const [xa, xb] = mm[1] === "venta" ? [null, null] : lim(pts.map(p => p.x)), [ya, yb] = lim(pts.map(p => p.y));
      const fv = { "%": v => pct(v, 0), M: usd };
      pts.forEach(p => { const fx = (v, a, b) => a == null ? v : Math.min(b, Math.max(a, v));
        const nx = fx(p.x, xa, xb), ny = fx(p.y, ya, yb);
        if (nx !== p.x || ny !== p.y) p.txt += ` · fuera de escala: ${fv[ux[mm[1]]](p.x)} / ${pct(p.y, 0)}`; p.x = nx; p.y = ny; });
      const medn = a => { const s = a.filter(v => v != null).sort((p, q) => p - q); return s.length ? s[Math.floor(s.length / 2)] : 0; };
      const x0 = medn(pts.map(p => p.x)), y0 = medn(pts.map(p => p.y));
      const txts = { ret: ["Crece y retiene: referentes", "Retiene pero no crece: falta desarrollo", "Ni crece ni retiene: revisar", "Crece perdiendo la base: atención"],
        val: ["Grande y rentable: proteger", "Chico y rentable: hacer crecer", "Chico y poco rentable: revisar", "Grande con poco margen: precio y plazo"],
        nrr: ["Retiene y renueva", "Renueva pero pierde la base", "Ni retiene ni renueva", "Retiene sin renovar: cartera que envejece"] }[S.mat];
      const cm = card("Matriz de eficiencia", `Cada burbuja es un vendedor con más de ${usd(D.min_rank)} en 12 meses; el tamaño es su venta. Las líneas cortan en la mediana: el cuadrante dice qué hacer.`, el("<div></div>"),
        { acc: "" });
      cm.querySelector(".acc") || cm.querySelector(".cab").append(el(`<div class="acc"></div>`));
      cm.querySelector(".acc").append(seg(Object.entries(mats).map(([k, v]) => [k, v[0]]), S.mat, v => { S.mat = v; UI.rutear(); }));
      cm.querySelector(".cuerpo").append(gM);
      root.append(fila(cm));
      const chM = G.dispersion(gM, { puntos: pts, ejes: { x: { t: tx[mm[1]], u: ux[mm[1]] }, y: { t: ty[mm[2]], u: "%" }, r: { t: "Venta", u: "M" } }, cuadrantes: { x0, y0, textos: txts } });
      if (chM) { chM.off("click"); chM.on("click", q => q.data && q.data.p && irFicha(q.data.p.id)); }
      // tabla completa
      root.append(fila(card("Indicadores de cada vendedor", `Pasá el mouse por cada título para ver el concepto y la fórmula. Clic en el título ordena; clic en la fila abre la ficha. Retención y renovación: cartera de ${ejNom(D)} y lo que va de ${ejAct(D)}.`, tablaInd(D, V, per))));
      // conciliación
      const cc = D.conciliacion.filter(x => !x.error);
      root.append(fila(card("Conciliación con la foto de lo real", `La venta de insumos (rubros 1 a 4) por factura concilia con R["ventas"] de la plataforma; la suma de las carteras más los clientes sin vendedor da la venta de las plazas, y la suma del EVA de las carteras da el EVA de las plazas. Vendedor de cada cliente: ${D.fuente_vendedor === "erp" ? "ERP" : `propuesta del presupuesto (${esc(D.propuesta || "")}); ${num(D.cobertura.conciliados)} clientes nuevos de ${ejAct(D)} asignados conciliando los importes de cada vendedor`}.`,
        UI.tabla([{ t: "Período", k: "periodo" }, { t: "Foto de lo real", k: "real", fmt: usd }, { t: "Facturas", k: "facturas", fmt: usd }, { t: "Fuera de plazas", k: "fuera_plazas", fmt: usd },
          { t: "Carteras de vendedores", k: "vendedores", fmt: usd }, { t: "Sin vendedor", k: "sin_vendedor", fmt: usd }, { t: "Diferencia", k: "dif_real", fmt: x => f.N(x, 2) },
          { t: "EVA de las carteras", k: "eva_carteras", fmt: usd }, { t: "EVA de las plazas", k: "eva_plazas", fmt: usd }], cc))));
    } });

  // ====================================================================== 2. Ficha del vendedor
  UI.vista({ id: "vendedor-ficha", grupo: "Comercial", modulo: "comercial", titulo: "Ficha del vendedor", icono: "lupa",
    sub: "Sus indicadores contra la mediana, su perfil, la venta mes a mes y sus clientes uno por uno",
    render: async root => {
      const D = await res();
      const sel = el(`<div class="cm-barra"></div>`);
      if (!D.solo_vendedor) {
        const ops = D.vendedores.slice().sort((a, b) => a.nombre.localeCompare(b.nombre)).map(o => [String(o.id), `${o.nombre} (${o.pos}.º)`]);
        if (D.sin_vendedor) ops.push(["0", "Clientes sin vendedor identificable"]);
        if (S.vend == null) S.vend = D.vendedores[0] && D.vendedores[0].id;
        sel.append(UI.selectFiltro("Vendedor", ops, String(S.vend), v => { S.vend = +v; S.est = "todos"; UI.rutear(); }));
      } else S.vend = D.solo_vendedor;
      root.append(sel);
      const F = await api(`/api/comercial/vendedor?id=${S.vend}`);
      const o = F.vendedor, Md = F.mediana, l = o.ltm, y = o.ytd, r = o.rel, E = F.ej_ult % 100;
      const ini = (o.nombre || "?").split(" ").map(s => s[0]).slice(0, 2).join("");
      const cab = el(`<div class="card" style="margin-bottom:14px"><div class="cm-cab"><div class="cm-av">${esc(ini)}</div>
        <div style="flex:1;min-width:220px"><h2 style="margin:0">${esc(o.nombre)}</h2><div class="mut" style="color:var(--text-2);font-size:12.5px;margin-top:3px">${o.id ? `Vendedor ${o.id}` : ""}${o.region ? ` · región comercial ${o.region}` : ""} · zona principal <b>${esc(o.plaza || "–")}</b> · ${num(o.clientes)} clientes en la cartera</div>
        <div style="margin-top:6px">${o.pos ? `<span class="chip neu">${o.pos <= 3 ? MED[o.pos - 1] + " " : ""}${o.pos}.º de ${F.n_vendedores} por venta</span> ` : ""}${o.pos_indice ? `<span class="chip ok">${o.pos_indice}.º de ${F.n_rank} en eficiencia</span>` : `<span class="chip neu">cartera chica: sin índice</span>`}</div></div>
        <div class="cm-gauge">${o.indice != null ? `<div style="display:flex;justify-content:space-between;font-size:12px;color:var(--text-2)"><span>${tip(F, "indice")}</span><b style="font-size:20px;color:var(--text)">${f.N(o.indice)}<span style="font-size:12px;color:var(--muted)"> / 100</span></b></div><div class="tr"><i style="width:${o.indice}%"></i></div>` : ""}</div></div></div>`);
      root.append(cab);
      const cmp = (v, m, mejorAlto = true, fm = pct) => { if (v == null || m == null) return {}; const b = mejorAlto ? v >= m : v <= m; return { d: `mediana ${fm(m)}`, dc: b ? "pos" : "neg", tono: b ? "pos" : "neg" }; };
      root.insertAdjacentHTML("beforeend", kpis([
        { l: tip(F, "venta", "Venta 12 meses"), v: usd(l.venta), s: `${ejAct(F)} a la fecha ${usd(y.venta)} (${sgn(y.crec)} mismos meses)`, tono: (y.crec || 0) >= 0 ? "pos" : "neg" },
        { l: tip(F, "mb_pct"), v: pct(l.mb_pct), ...cmp(l.mb_pct, Md.mb_pct) },
        { l: tip(F, "contrib_pct"), v: pct(l.contrib_pct), s: `costo del crédito ${usd(l.credito)} (${num(l.plazo)} días)`, ...cmp(l.contrib_pct, Md.contrib_pct) },
        { l: tip(F, "eva"), v: usd(l.eva), s: `${ejNom(F)}: ${usd(o[`ej${E}`].eva)}`, tono: (l.eva || 0) >= 0 ? "pos" : "neg" },
        { l: tip(F, "nrr", "NRR mismos meses"), v: pct(r.nrr, 0), s: `GRR ${pct(r.grr, 0)}`, ...cmp(r.nrr, Md.nrr) },
        { l: tip(F, "ret_trad"), v: pct(r.ret_trad, 0), s: `${num(r.trad_ret)} de ${num(r.trad)} · venta ${pct(r.nrr_trad, 0)}`, ...cmp(r.ret_trad, Md.ret_trad) },
        { l: tip(F, "renov", `Renovación ${ejNom(F)}`), v: pct(r.renov, 0), s: `${num(r.nuevos_eu)} nuevos (${usd(r.venta_nuevos_eu)}) · ${num(r.nuevos_ytd)} en ${ejAct(F)}`, ...cmp(r.renov, Md.renov) },
        { l: tip(F, "meses"), v: num(l.meses, 1), s: `${num(l.fac, 1)} facturas por cliente`, ...cmp(l.meses, Md.meses, true, x => num(x, 1)) },
        { l: tip(F, "rubros"), v: num(l.rubros, 2), s: `${pct(l.multi, 0)} compra 2 rubros o más`, ...cmp(l.rubros, Md.rubros, true, x => num(x, 2)) },
        { l: tip(F, "riesgo", "En riesgo y perdidos"), v: `${num(r.riesgo)} / ${num(r.perdidos)}`, s: `compraban ${usd(r.venta_riesgo)} · perdida ${usd(r.venta_perdida)}`, tono: r.riesgo + r.perdidos > 0 ? "av" : "pos" },
        { l: tip(F, "riesgo_alto"), v: pct(r.riesgo_alto, 0), s: `PD ${pct(r.pd, 1)} · atraso ${r.atraso == null ? "–" : f.N(r.atraso) + " d"}`, ...cmp(r.riesgo_alto, Md.riesgo_alto, false, x => pct(x, 0)) },
        { l: tip(F, "hhi"), v: num(l.hhi), s: `${num(l.n80)} clientes hacen el 80 % · el mayor ${pct(l.top1, 0)}`, ...cmp(l.hhi, Md.hhi, false, num) }]));
      // perfil por percentiles y venta mensual
      const gP = grafDiv(), gL = grafDiv();
      const nomP = { contrib_pct: "Contribución %", crec: "Crecimiento", nrr: "NRR", nrr_trad: "Venta ret. tradicionales", renov: "Renovación", meses: "Frecuencia", rubros: "Amplitud", riesgo_alto: "Riesgo (invertido)" };
      root.append(fila(card("Perfil del vendedor", `Percentil en cada indicador del índice contra los ${F.n_rank} vendedores con cartera relevante: 50 es la mediana; más es mejor.`, gP),
        card("Venta mensual de su cartera", `La cartera actual en ${["EJ" + (E - 1), "EJ" + E, ejAct(F)].join(", ")}: en qué meses compra su gente.`, gL)));
      if (o.pct) {
        const ks = Object.keys(nomP).filter(k => o.pct[k] != null);
        G.montar(gP, G.merge(G.base(), { grid: { left: 8, right: 30, top: 6, bottom: 8, containLabel: true },
          tooltip: { trigger: "item", formatter: q => `<b>${esc(nomP[ks[q.dataIndex]])}</b><br>Percentil ${f.N(q.value)}: mejor que el ${f.N(q.value)} % de los vendedores` },
          xAxis: { type: "value", min: 0, max: 100 }, yAxis: { type: "category", inverse: true, data: ks.map(k => nomP[k]), axisLabel: { color: col("--text") } },
          series: [{ type: "bar", barMaxWidth: 14, data: ks.map(k => ({ value: Math.round(o.pct[k]), itemStyle: { color: o.pct[k] >= 50 ? col("--cm-nue") : col("--cm-per"), borderRadius: [0, 4, 4, 0] } })),
            label: { show: true, position: "right", color: col("--text-2"), fontSize: 11 }, markLine: { silent: true, symbol: "none", lineStyle: { color: col("--muted"), type: "dashed" }, label: { formatter: "mediana", color: col("--muted") }, data: [{ xAxis: 50 }] } }] }));
      } else gP.innerHTML = `<div class="vacio" style="padding:30px;color:var(--muted)">Cartera de menos de ${usd(D.min_rank)} en 12 meses: no entra al índice.</div>`;
      const meses = ["jul", "ago", "sep", "oct", "nov", "dic", "ene", "feb", "mar", "abr", "may", "jun"];
      G.lineas(gL, { x: meses, unidad: "M", series: Object.entries(F.serie).map(([k, d], i) => ({ n: k, d, area: i === 2, punteada: i === 0 })) });
      // zonas, rubros y plazos
      const gZ = grafDiv("bajo"), gR = grafDiv("bajo"), gPl = grafDiv("bajo");
      root.append(fila(card("Dónde vende", "Venta de 12 meses por plaza.", gZ), card("Qué vende", "Venta de 12 meses por rubro.", gR), card("A qué plazo", tip(F, "plazo", "Venta de 12 meses por plazo pactado"), gPl)));
      const zz = Object.entries(o.plazas || {}).slice(0, 8);
      G.barras(gZ, { cats: zz.map(z => z[0]), series: [{ n: "Venta", d: zz.map(z => z[1]) }], horizontal: true });
      const rr = Object.entries(o.rubros || {}).sort((a, b) => b[1] - a[1]);
      G.barras(gR, { cats: rr.map(z => z[0]), series: [{ n: "Venta", d: rr.map(z => z[1]), slot: 2 }], horizontal: true });
      const pl = Object.entries(o.plazos || {});
      G.barras(gPl, { cats: pl.map(z => z[0]), series: [{ n: "Venta", d: pl.map(z => z[1]), slot: 3 }], horizontal: true });
      // clientes
      const ests = [["todos", "Todos"], ["tradicional", "Tradicionales"], ["nuevo", "Nuevos"], ["recuperado", "Recuperados"], ["en riesgo", "En riesgo"], ["perdido", "Perdidos"], ["activo", "Otros activos"]];
      const cnt = k => k === "todos" ? F.clientes.length : F.clientes.filter(c => c.estado === k).length;
      const ch = el(`<div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:8px"><div class="cm-chips">${ests.map(([k, t]) => `<button data-k="${k}" class="${S.est === k ? "on" : ""}">${t} <b>${cnt(k)}</b></button>`).join("")}</div><input type="search" placeholder="Buscar cliente…" value="${esc(S.buscar)}" style="padding:5px 10px;border:1px solid var(--line-2);border-radius:8px;background:var(--surface);color:var(--text);min-width:200px"></div>`);
      const tb = el(`<div class="cm-tw"></div>`);
      const pintaCli = () => {
        const q = S.buscar.trim().toLowerCase();
        const L = F.clientes.filter(c => (S.est === "todos" || c.estado === S.est) && (!q || c.nombre.toLowerCase().includes(q)));
        const est = s => `<span class="cm-chip cm-e-${s.replace(/ /g, "-")}">${esc(s)}</span>`;
        tb.innerHTML = `<table class="cm-t"><thead><tr><th>Cliente</th><th>Plaza</th><th>Estado</th><th>${tip(F, "venta", "Venta 12 m")}</th><th>12 m ant.</th><th>Var.</th><th>${ejAct(F)} a la fecha</th><th>Mismos meses ant.</th><th>${tip(F, "mb_pct", "MB %")}</th><th>${tip(F, "plazo", "Plazo")}</th><th>${tip(F, "credito", "Costo crédito")}</th><th>Grado</th><th>${tip(F, "atraso", "Atraso")}</th><th>${tip(F, "meses", "Meses")}</th><th>${tip(F, "rubros", "Rubros")}</th><th>Últ. compra</th><th>Cliente desde</th></tr></thead><tbody>` +
          L.slice(0, 500).map(c => `<tr title="${esc(c.motivo || "")}"><td style="text-align:left;max-width:260px;overflow:hidden;text-overflow:ellipsis">${esc(c.nombre)}</td><td style="text-align:left">${esc(c.plaza || "")}</td><td style="text-align:left">${est(c.estado)}${c.motivo ? ` <span class="mut" style="font-size:11px">${esc(c.motivo)}</span>` : ""}</td>
            <td>${usd(c.v_ltm)}</td><td>${usd(c.v_p1)}</td><td class="${c.v_p1 > 0 && c.v_ltm < c.v_p1 ? "neg" : "pos"}">${c.v_p1 > 0 ? sgn(c.v_ltm / c.v_p1 - 1) : "–"}</td><td>${usd(c.v_ytd)}</td><td>${usd(c.va_ytd)}</td>
            <td>${pct(c.mb_pct)}</td><td>${f.N(c.plazo)} d${c.plazo_est ? "*" : ""}</td><td>${usd(c.credito)}</td><td>${c.grado ?? "–"}</td><td>${c.atraso == null ? "–" : f.N(c.atraso) + " d"}</td><td>${c.meses}</td><td>${c.rubros}</td><td>${f.mes(c.ultima)}</td><td>${f.mes(c.desde)}</td></tr>`).join("") + "</tbody></table>";
      };
      ch.querySelectorAll("button").forEach(b => b.onclick = () => { S.est = b.dataset.k; ch.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b)); pintaCli(); });
      ch.querySelector("input").oninput = ev => { S.buscar = ev.target.value; pintaCli(); };
      pintaCli();
      const cc = card("Sus clientes", `Estado a ${f.mes(F.cerrado)}: perdido = 12 meses o más sin comprar; en riesgo = venta en caída o sin compras contra su costumbre; nuevo = primera compra de su historia en los últimos 12 meses; tradicional = compró en EJ${E - 1} y EJ${E - 2}. * plazo estimado con el de su plaza (cliente sin plazo en 2025/26).`, el("<div></div>"));
      cc.querySelector(".cuerpo").append(ch, tb);
      root.append(fila(cc));
    } });

  // ====================================================================== 3. Clientes nuevos y perdidos por zona
  UI.vista({ id: "clientes-flujo", grupo: "Comercial", modulo: "comercial", titulo: "Clientes nuevos y perdidos", icono: "flecha",
    sub: "Cohortes por zona y ejercicio: cuántos se retienen, se pierden, se ganan y se recuperan, con la venta de cada flujo, NRR y GRR",
    render: async root => {
      const D = await res();
      const ejs = [...new Set(D.flujos.map(x => x.ej))];
      if (!ejs.map(String).includes(S.ej)) S.ej = String(D.ej_ult);
      const b = el(`<div class="cm-barra"></div>`);
      b.append(seg(ejs.map(e => [String(e), e === "ytd" ? `${ejAct(D)} a la fecha` : "EJ" + (e % 100)]), S.ej, v => { S.ej = v; UI.rutear(); }));
      b.append(UI.selectFiltro("Zona", [["Total", "Todas las zonas"], ...D.zonas.map(z => [z.plaza, z.plaza])], S.zona, v => { S.zona = v; UI.rutear(); }));
      root.append(b);
      const ejK = S.ej === "ytd" ? "ytd" : +S.ej;
      const fx = D.flujos.find(x => x.ej === ejK && x.plaza === S.zona);
      if (!fx) { root.append(aviso("Sin datos para esa combinación.")); return; }
      const ytd = ejK === "ytd";
      if (ytd) root.append(aviso(`En el ejercicio en curso la comparación es contra los mismos meses del anterior (${esc(D.periodos.ytd)}): «no compraron en estos meses» no es lo mismo que perdido. Perdidos son los que cumplieron 12 meses sin comprar dentro del período.`));
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Clientes al inicio", v: num(fx.activos_ini), s: ytd ? "compraron en los mismos meses del año anterior" : `activos en EJ${(ejK - 1) % 100}` },
        { l: "Retenidos", v: num(fx.retenidos), s: `${pct(fx.retenidos / (fx.activos_ini || 1), 0)} de la base` },
        { l: tip(D, "perdidos"), v: num(fx.perdidos), s: `compraban ${usd(fx.venta_perdida)}`, tono: "neg" },
        { l: tip(D, "nuevos"), v: num(fx.nuevos), s: `venta ganada ${usd(fx.venta_nuevos)}`, tono: "pos" },
        { l: tip(D, "recuperados"), v: num(fx.recuperados), s: `venta ${usd(fx.venta_recuperados)}` },
        { l: tip(D, "nrr"), v: pct(fx.nrr, 0), s: `${tip(D, "grr", "GRR")} ${pct(fx.grr, 0)}`, tono: (fx.nrr || 0) >= 1 ? "pos" : "av" },
        { l: tip(D, "renov"), v: pct(fx.renov, 0), s: `${num(fx.activos)} activos al final` }]));
      // embudo de clientes
      const C4 = C_FLUJO(), tot = Math.max(fx.activos_ini, fx.activos, 1);
      const blk = (n, t, c, v) => n > 0 ? `<div class="cm-blk" style="background:${c};flex:${n}"><b>${num(n)}</b><span>${t}${v != null ? " · " + usd(v) : ""}</span></div>` : "";
      const emb = el(`<div><div class="cm-flujo">
        <div class="cm-col" style="height:${Math.round(260 * fx.activos_ini / tot)}px">${blk(fx.retenidos, "retenidos", C4.ret, null)}${blk(fx.bajas, ytd ? "no compraron en estos meses" : "perdidos", C4.per, fx.venta_bajas)}</div>
        <div class="cm-flecha">→</div>
        <div class="cm-col" style="height:${Math.round(260 * fx.activos / tot)}px">${blk(fx.retenidos, "retenidos", C4.ret, null)}${blk(fx.otros, "compraron el año anterior en otros meses", col("--s5"), fx.venta_otros)}${blk(fx.recuperados, "recuperados", C4.rec, fx.venta_recuperados)}${blk(fx.nuevos, "nuevos", C4.nue, fx.venta_nuevos)}</div></div>
        <div class="cm-ley"><span><i style="background:${C4.ret}"></i>Retenidos</span><span><i style="background:${C4.per}"></i>${ytd ? "No compraron en estos meses" : "Perdidos"}</span><span><i style="background:${C4.rec}"></i>Recuperados</span><span><i style="background:${C4.nue}"></i>Nuevos</span></div></div>`);
      const gC = grafDiv();
      root.append(fila(card(`La base de clientes: de ${num(fx.activos_ini)} a ${num(fx.activos)}`, "Izquierda: los que compraban al inicio. Derecha: los que compran ahora. La altura es la cantidad de clientes.", emb),
        card("De la venta anterior a la actual", `${tip(D, "nrr", "Puente de la venta")}: lo que se pierde con las bajas y las caídas, y lo que se gana con ampliaciones, recuperados y nuevos.`, gC)));
      const pasos = [{ n: ytd ? "Mismos meses año ant." : `Venta EJ${(ejK - 1) % 100}`, v: fx.venta_base, total: true }, { n: ytd ? "No compraron" : "Perdidos", v: -fx.venta_bajas },
        { n: "Compraron menos", v: fx.contraccion }, { n: "Compraron más", v: fx.ampliacion }, { n: "Recuperados", v: fx.venta_recuperados }, { n: "Nuevos", v: fx.venta_nuevos }];
      if (fx.venta_otros) pasos.push({ n: "Otros meses", v: fx.venta_otros });
      pasos.push({ n: ytd ? `${ejAct(D)} a la fecha` : `Venta EJ${ejK % 100}`, v: pasos.reduce((a, p) => a + p.v, 0), total: true, nota: "Venta de los clientes de la zona (la base se mide por la plaza donde más compraban; los nuevos, donde compran)." });
      G.cascada(gC, pasos, { colores: { sube: col("--cm-nue"), baja: col("--cm-per"), total: col("--cm-ret") } });
      // por zona
      const fz = D.flujos.filter(x => x.ej === ejK && x.plaza !== "Total").sort((a, b) => b.venta - a.venta);
      const gZ = grafDiv("alto"), gN = grafDiv("alto");
      root.append(fila(card("Ganados y perdidos por zona", "Cantidad de clientes: nuevos y recuperados hacia arriba, perdidos hacia abajo.", gZ),
        card("Retención de la venta por zona", `${tip(D, "nrr", "NRR")} y ${tip(D, "grr", "GRR")}: la línea marca el 100 %.`, gN)));
      G.barras(gZ, { cats: fz.map(z => z.plaza), apilado: true, unidad: "N", series: [{ n: "Nuevos", d: fz.map(z => z.nuevos), color: C4.nue }, { n: "Recuperados", d: fz.map(z => z.recuperados), color: C4.rec }, { n: "Perdidos", d: fz.map(z => -z.perdidos), color: C4.per }],
        extra: { yAxis: { axisLabel: { formatter: v => f.N(Math.abs(v)) } }, ...tipN(fz.map(z => z.plaza)) } });
      G.barras(gN, { cats: fz.map(z => z.plaza), unidad: "%", series: [{ n: "NRR", d: fz.map(z => z.nrr), color: C4.ret }, { n: "GRR", d: fz.map(z => z.grr), color: C4.rec }], ref: { n: "100 %", d: fz.map(() => 1) } });
      // historia
      const hist = D.flujos.filter(x => x.plaza === S.zona && x.ej !== "ytd");
      const gH = grafDiv(), gH2 = grafDiv();
      root.append(fila(card(`Historia de ${S.zona === "Total" ? "la empresa" : esc(S.zona)}`, "Clientes ganados y perdidos por ejercicio.", gH), card("NRR y GRR por ejercicio", "Cuánto de la venta del año anterior se sostiene con los mismos clientes.", gH2)));
      G.barras(gH, { cats: hist.map(h => h.etq), unidad: "N", series: [{ n: "Nuevos", d: hist.map(h => h.nuevos), color: C4.nue }, { n: "Recuperados", d: hist.map(h => h.recuperados), color: C4.rec }, { n: "Perdidos", d: hist.map(h => h.perdidos), color: C4.per }], extra: tipN(hist.map(h => h.etq)) });
      G.lineas(gH2, { x: hist.map(h => h.etq), unidad: "%", series: [{ n: "NRR", d: hist.map(h => h.nrr), color: C4.ret }, { n: "GRR", d: hist.map(h => h.grr), color: C4.rec }] });
      // listas
      const E = D.ej_ult % 100;
      const lk = ejK === "ytd" ? ["perdidos_ytd", "nuevos_ytd"] : ejK === D.ej_ult ? [`perdidos_ej${E}`, `nuevos_ej${E}`] : null;
      const tablaCli = (L, col_v) => UI.tabla([{ t: "Cliente", k: "nombre", x: 1 }, { t: "Zona", k: "plaza" }, { t: "Vendedor", k: "vend_nombre", fmt: (v, r) => v ? esc(v) + (r.vfuente === "conciliado" ? " *" : "") : '<span class="mut">sin vendedor</span>' },
        { t: col_v, k: "venta", fmt: usd }, { t: "Última compra", k: "ultima", fmt: f.mes }, { t: "Cliente desde", k: "desde", fmt: f.mes }, { t: "Grado", k: "grado", fmt: v => v ?? "–" }], L, { alto: 440 });
      if (lk) {
        const zq = S.zona === "Total" ? "" : `&plaza=${encodeURIComponent(S.zona)}`;
        const [LP, LN] = await Promise.all(lk.map(k => api(`/api/comercial/clientes?lista=${k}${zq}`)));
        root.append(fila(card(`Clientes perdidos más importantes (${num(LP.n)} · ${usd(LP.total)})`, ejK === "ytd" ? "Cumplieron 12 meses sin comprar en lo que va del ejercicio. Venta: la de sus últimos 12 meses de compra." : `Compraban en EJ${E - 1} y no compraron en EJ${E}. Venta: la de EJ${E - 1}. Si la última compra es posterior, volvió en ${ejAct(D)}. Los que se fueron antes de EJ26 no tienen vendedor hasta leer el ERP con vendedor por comprobante.`, tablaCli(LP.clientes, "Venta perdida")),
          card(`Clientes nuevos (${num(LN.n)} · ${usd(LN.total)})`, "Primera compra de su historia en el período. * vendedor asignado conciliando los importes de la propuesta.", tablaCli(LN.clientes, "Venta ganada"))));
      } else root.append(aviso(`Las listas de clientes están para EJ${E} y para ${ejAct(D)} a la fecha.`));
      const zq = S.zona === "Total" ? "" : `&plaza=${encodeURIComponent(S.zona)}`;
      const LR = await api(`/api/comercial/clientes?lista=riesgo${zq}`);
      root.append(fila(card(`Clientes en riesgo hoy (${num(LR.n)})`, `${tip(D, "riesgo", "En riesgo")}: activos con la venta en caída o sin compras contra su costumbre. Venta: la de los 12 meses anteriores.`,
        UI.tabla([{ t: "Cliente", k: "nombre", x: 1 }, { t: "Zona", k: "plaza" }, { t: "Vendedor", k: "vend_nombre", fmt: v => v ? esc(v) : "–" }, { t: "Motivo", k: "motivo" }, { t: "12 m anteriores", k: "v_p1", fmt: usd }, { t: "Últimos 12 m", k: "v_ltm", fmt: usd },
          { t: "Meses sin compra", k: "sin_compra" }, { t: "Grado", k: "grado", fmt: v => v ?? "–" }], LR.clientes, { alto: 420 }))));
    } });

  // ====================================================================== 4. Zonas
  UI.vista({ id: "zonas-comerciales", grupo: "Comercial", modulo: "comercial", titulo: "Zonas: venta, EVA y vendedores", icono: "mundo",
    sub: "Cada plaza con su venta, su EVA, la retención de clientes y el desempeño de los vendedores que la atienden",
    render: async root => {
      const D = await res();
      const Z = D.zonas.filter(z => Math.abs(z.venta) > 1).slice().sort((a, b) => b.venta - a.venta);
      const E = D.ej_ult % 100, C4 = C_FLUJO();
      const tev = Z.reduce((a, z) => a + (z.eva || 0), 0);
      const mejor = Z.filter(z => z.eva != null).sort((a, b) => b.eva - a.eva);
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Zonas con venta", v: num(Z.length), s: `${num(Z.reduce((a, z) => a + z.clientes, 0))} clientes activos` },
        { l: tip(D, "venta", "Venta 12 meses"), v: usd(Z.reduce((a, z) => a + z.venta, 0)), s: `${ejAct(D)} a la fecha ${usd(Z.reduce((a, z) => a + z.venta_ytd, 0))}` },
        { l: "EVA de las plazas (12 m)", v: usd(tev), s: "lo real con el método de rentabilidad por entidad", tono: tev < 0 ? "neg" : "pos" },
        { l: "La que más valor crea", v: mejor.length ? esc(mejor[0].plaza) : "–", s: mejor.length ? usd(mejor[0].eva) : "", tono: "pos" },
        { l: "La que más destruye", v: mejor.length ? esc(mejor[mejor.length - 1].plaza) : "–", s: mejor.length ? usd(mejor[mejor.length - 1].eva) : "", tono: "neg" }]));
      const gE = grafDiv(), gD = grafDiv();
      root.append(fila(card("EVA de cada plaza", "Últimos 12 meses: resultado propio, estructura central repartida, Ganancias y cargo por el capital (deudores, stock neto de proveedores y bienes de uso).", gE),
        card("Retención contra valor", `Eje x: ${tip(D, "nrr", "NRR")} de EJ${E}; eje y: EVA 12 meses; tamaño: venta.`, gD)));
      const ze = Z.filter(z => z.eva != null).sort((a, b) => b.eva - a.eva);
      G.barras(gE, { cats: ze.map(z => z.plaza), series: [{ n: "EVA 12 meses", d: ze.map(z => z.eva), colores: ze.map(z => z.eva >= 0 ? col("--cm-nue") : col("--cm-per")) }],
        nota: j => { const d = ze[j].eva_det || {}; return `Margen ${usd(d.mb)} · bonif. ${usd(d.bonif)} · gastos propios ${usd(d.gastos)} · estructura central ${usd(d.central)} · capital ${usd(d.capital)}`; } });
      G.dispersion(gD, { puntos: Z.filter(z => z.flujo.ej && z.flujo.ej.nrr != null && z.eva != null).map(z => ({ n: z.plaza, x: Math.min(z.flujo.ej.nrr, 1.6), y: z.eva, r: z.venta,
          txt: `${num(z.flujo.ej.nuevos)} nuevos · ${num(z.flujo.ej.perdidos)} perdidos en EJ${E}` + (z.flujo.ej.nrr > 1.6 ? ` · NRR real ${pct(z.flujo.ej.nrr, 0)} (base chica, dibujado en el borde)` : "") })),
        ejes: { x: { t: `NRR EJ${E}`, u: "%" }, y: { t: "EVA 12 meses", u: "M" }, r: { t: "Venta", u: "M" } }, cuadrantes: { x0: 1, y0: 0, textos: ["Retiene y crea valor", "Crea valor perdiendo clientes", "Pierde clientes y valor", "Retiene sin crear valor"] } });
      const g = el(`<div class="cm-zonas"></div>`);
      Z.forEach(z => {
        const fe = z.flujo.ej || {}, vmax = Math.max(...z.vendedores.map(v => v.venta), 1);
        const c = el(`<div class="cm-z"><div class="top"><h3>${esc(z.plaza)}</h3><span class="chip ${z.eva == null ? "neu" : z.eva >= 0 ? "ok" : "no"}">EVA ${usd(z.eva)}</span></div>
          <div class="top"><span class="big">${usd(z.venta)}</span><span class="${(z.crec || 0) >= 0 ? "pos" : "neg"}" style="font-size:12px;font-weight:650">${sgn(z.crec)} mismos meses</span></div>
          <div class="g3"><span>${tip(D, "mb_pct", "MB %")}<b>${pct(z.mb_pct)}</b></span><span>${tip(D, "activos", "Clientes")}<b>${num(z.clientes)}</b></span><span>${tip(D, "ret_trad", "Ret. trad.")}<b>${pct(z.ret_trad, 0)}</b></span>
            <span>EJ${E} ${tip(D, "nuevos", "nuevos")}<b style="color:${C4.nue}">+${num(fe.nuevos)}</b></span><span>${tip(D, "perdidos", "perdidos")}<b style="color:${C4.per}">−${num(fe.perdidos)}</b></span><span>${tip(D, "nrr", "NRR")} / GRR<b>${pct(fe.nrr, 0)} / ${pct(fe.grr, 0)}</b></span>
            <span>${tip(D, "riesgo", "En riesgo")}<b>${num(z.riesgo)}</b></span><span>Sin vendedor<b>${usd(Math.abs(z.venta_sin_vendedor) < 500 ? 0 : z.venta_sin_vendedor)}</b></span><span>Vendedores<b>${num(z.vendedores.length)}</b></span></div>
          <div style="font-size:11.5px;color:var(--muted);margin-top:2px">Vendedores (venta 12 m en la plaza · índice)</div><div class="vs" style="display:grid;gap:5px"></div>
          <div><a href="#/clientes-flujo" class="lnk" style="font-size:12px">Ver nuevos y perdidos de ${esc(z.plaza)} →</a></div></div>`);
        z.vendedores.slice(0, 6).forEach(v => {
          const x = el(`<div class="cm-vb" title="Clic: ficha del vendedor"><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(v.nombre)}</span><span class="b"><i style="width:${Math.max(3, 100 * v.venta / vmax)}%"></i></span><span style="font-variant-numeric:tabular-nums">${f.usd(v.venta)} · ${v.indice == null ? "–" : f.N(v.indice)}</span></div>`);
          x.onclick = () => irFicha(v.id); c.querySelector(".vs").append(x);
        });
        c.querySelector("a").onclick = () => { S.zona = z.plaza; };
        g.append(c);
      });
      root.append(fila(card("Las zonas una por una", "Venta y crecimiento, margen, clientes, el flujo del último ejercicio cerrado y sus vendedores. Clic en un vendedor para abrir su ficha.", g)));
    } });
})();
