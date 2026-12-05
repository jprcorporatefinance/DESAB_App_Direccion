/* Palancas de valor y verificación del plan (módulo valor/).
   Dirección y gobierno: plan y verificaciones independientes, palancas de valor con simulador.
   Rentabilidad y valor: historia del margen (precio, costo, volumen, mezcla), precio y elasticidades.
   Liquidez y caja: cobranza real contra condición de venta.
   Compras, stock y proveedores: bonificaciones devengadas (cuenta 4.1.06.01), proveedores, stock y rotación. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc } = UI;
  const M = x => x == null || x !== x ? "–" : f.N(x / 1e6, 2) + " M";
  const N0 = x => x == null || x !== x ? "–" : f.N(x, 0), N1 = x => x == null || x !== x ? "–" : f.N(x, 1), N2 = x => x == null || x !== x ? "–" : f.N(x, 2);
  const P1 = x => x == null || x !== x ? "–" : f.N(x * 100, 1) + " %";
  const EJN = e => "EJ" + String(e).slice(2);
  const C = k => UI.col(k);
  let cache = null;
  const datos = async () => cache || (cache = await api("/api/valor/datos"));
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const graf = (op, alto = 340) => { const d = grafDiv(); d.style.height = alto + "px"; setTimeout(() => UI.montar(d, op), 0); return d; };
  const nota = t => el(`<p class="t2" style="max-width:1000px;line-height:1.5">${t}</p>`);
  const OBJ = "Objetivo general: que DESAB sea rentable —ganar más que lo que cuesta su capital—, optimizando la liquidez y la solvencia, con un gobierno corporativo que administre eficientemente el riesgo, para que el valor creado sea sustentable y de largo plazo.";
  const MANUALES = [["Antonella", "MI-1 Impuestos", "https://claude.ai/artifact/TBmaDB3x86T1AEf3ykkSWS"], ["Antonella", "MC-1 Cierre mensual", "https://claude.ai/artifact/HxxvvMkFJd4zgT71DvuVgs"],
    ["Antonella", "PV-1 Validación", "https://claude.ai/artifact/BjNfcq5LdaPNgQ4NUXSydU"], ["Ramiro", "MR-1 Arquitectura", "https://claude.ai/artifact/CEAaPYNjsPksMEbYgbggSs"],
    ["Leandro", "ML-1 ROIC contra WACC", "https://claude.ai/artifact/STf5yct5QuvtnvhPeUShpc"], ["Leandro", "MT-1 Caja diaria", "https://claude.ai/artifact/3hMJAi3AFZNtvf6y3W4QPA"],
    ["Marcos", "MM-1 Cliente y EVA", "https://claude.ai/artifact/MGgUWunWjQXeBFmDzLoaWz"], ["Patricio", "MP-1 Sistemas y APIs", "https://claude.ai/artifact/CYHgFUqYvv2W2WeCRyvtFo"],
    ["Joaquín", "MG-1 Granos", "https://claude.ai/artifact/Sdf8WvB9oZHxvAKWguDAtq"], ["Andrés", "D-1 Lectura de Dirección", "https://claude.ai/artifact/DmDVJqALSvYv1ZNhAxXXzr"],
    ["Todos", "Gantt del plan", "https://claude.ai/artifact/YJ8YFuEp8Lg3tXxdzvmaz4"], ["Todos", "Paradigma de creación de valor", "https://claude.ai/artifact/LTpdh9QEknzHo32ZJtKqJi"]];

  // ================================================================ PLAN Y VERIFICACIONES
  UI.vista({ id: "valor-plan", grupo: "Dirección y gobierno", modulo: "valor", titulo: "Plan y verificaciones", sub: "Cada cifra que se presenta a la Dirección, recalculada por su responsable por otro camino", icono: "check", filtros: [],
    render: async root => {
      let r = await api("/api/valor/verificaciones");
      root.append(nota(`<b>${OBJ}</b> Ninguna cifra se da por buena porque la calculó la plataforma: el responsable la recalcula con otra fuente, otro método, una muestra a mano o la fórmula en su planilla, y anota si corrobora.`));
      const caja = el("<div></div>"); root.append(caja);
      const editable = UI.puede("valor", "C");
      const pintar = () => {
        const fs = r.filas, n = k => fs.filter(x => x.corrobora === k).length;
        caja.innerHTML = kpis([{ l: "Verificaciones", v: fs.length, s: "del plan de la semana 1" }, { l: "Corroboradas", v: n("si"), tono: "pos" },
          { l: "No corroboradas", v: n("no"), tono: n("no") ? "neg" : "" }, { l: "Pendientes", v: n("pendiente"), s: "a completar antes del sábado" }]);
        const t = tabla([{ t: "Código", k: "codigo" }, { t: "Responsable", k: "responsable" }, { t: "Cifra", k: "cifra", x: 1 }, { t: "Método independiente", k: "metodo", x: 1 },
          { t: "Tolerancia", k: "tolerancia" }, { t: "Valor obtenido", k: "valor", x: 1 }, { t: "¿Corrobora?", k: "corrobora", fmt: v => v === "si" ? "✔ sí" : v === "no" ? "✖ no" : "pendiente" },
          { t: "Quién y cuándo", k: "usuario", fmt: (v, x) => v ? `${esc(v)} · ${esc((x.momento || "").replace("T", " ").slice(0, 16))}` : "" }], fs,
          { alto: 640, clic: editable ? x => editar(x) : null });
        caja.append(card("Verificaciones independientes", editable ? "Tocá una fila para registrar el resultado. Queda guardado con tu usuario y la hora." : "Sólo lectura.", t));
      };
      const editar = x => {
        const velo = el(`<div class="dr-velo"><div class="dr-ventana"><button class="dr-cerrar">✕</button><div class="dr-cuerpo">
          <h3 style="margin:0 40px 8px 0">${esc(x.codigo)} · ${esc(x.cifra)}</h3><p class="t2">${esc(x.metodo)} · tolerancia ${esc(x.tolerancia)}</p>
          <label>Valor obtenido<br><input id="vv" style="width:100%" value="${esc(x.valor || "")}"></label><br><br>
          <label>¿Corrobora? <select id="vc"><option value="pendiente">pendiente</option><option value="si">sí</option><option value="no">no</option></select></label><br><br>
          <label>Explicación de la diferencia o nota<br><textarea id="vn" rows="4" style="width:100%">${esc(x.nota || "")}</textarea></label><br><br>
          <button class="btn" id="vg">Guardar</button></div></div></div>`);
        document.body.append(velo); velo.querySelector("#vc").value = x.corrobora || "pendiente";
        const cerrar = () => velo.remove(); velo.querySelector(".dr-cerrar").onclick = cerrar;
        velo.querySelector("#vg").onclick = async () => {
          try { r = await api("/api/valor/verificaciones", { method: "POST", body: JSON.stringify({ codigo: x.codigo, valor: velo.querySelector("#vv").value, corrobora: velo.querySelector("#vc").value, nota: velo.querySelector("#vn").value }) });
            UI.toast("Verificación guardada"); cerrar(); pintar(); } catch (e) { UI.toast(e.message); } };
      };
      pintar();
      root.append(card("Manuales y material de la semana", "Versión interactiva de cada manual, con el objetivo de cada persona y su tabla de verificaciones.",
        el(`<div class="tw"><table class="t"><thead><tr><th>Para</th><th>Material</th></tr></thead><tbody>${MANUALES.map(m => `<tr><td>${m[0]}</td><td><a class="lnk" target="_blank" rel="noopener" href="${m[2]}">${m[1]}</a></td></tr>`).join("")}</tbody></table></div>`)));
    } });

  // ================================================================ PALANCAS DE VALOR
  const R = [{ k: "COMB", n: "Combustibles", S: 12.91, m: .119, b: -.32 }, { k: "FERT", n: "Fertilizantes", S: 16.03, m: .105, b: -1.41 }, { k: "FITO", n: "Fitosanitarios", S: 44.42, m: .084, b: -2.84 }, { k: "SEMI", n: "Semillas", S: 20.67, m: .141, b: -2.13 }];
  UI.vista({ id: "valor-palancas", grupo: "Dirección y gobierno", modulo: "valor", titulo: "Palancas de valor", sub: "Del EVA a cada operación: qué palanca mueve cuánto, con elasticidades, días reales y WACC", icono: "grafico", filtros: [],
    render: async root => {
      const d = await datos(), b = d.base || {};
      const eva = b.eva ?? -5.63, w = b.wacc ?? .1715, K = b.K ?? 59.6, nop = b.nopat_aj ?? 2.32, sub = b.subsidio ?? 2.27;
      root.insertAdjacentHTML("beforeend", kpis([{ l: "EVA " + EJN(b.ej || 2026), v: N2(eva) + " M", tono: eva < 0 ? "neg" : "pos", s: `NOPAT ${N2(nop)} − WACC × capital ${N2(w * K)} + subsidio ${N2(sub)}` },
        { l: "ROIC contra WACC", v: P1(b.roic ?? .039) + " / " + P1(w), s: "ku − 35 % × kd × D/K" }, { l: "Capital", v: N2(K) + " M", s: `cobro ${N0((b.dias || {}).cobro)} d · stock ${N0((b.dias || {}).stock)} d` },
        { l: "Subsidio de proveedores", v: N2(sub) + " M", s: "(kd − tasa del proveedor) × (1 − t) × deuda" }]));
      root.append(nota("DESAB no es un negocio de volumen: es un negocio de diferencial (precio contra costo de reposición) y de días (cobrar antes de lo que se paga). Mové las palancas: el resultado es el EVA del año después de impuestos (35 %)."));
      const P = { COMB: 0, FERT: 0, FITO: 0, SEMI: 0, lp: 1, ctdo: 33.7, p30: 31.3, stk: 0, bon: 3.97, wacc: +(w * 100).toFixed(1) };
      const wacc0 = P.wacc;
      const CT = [["COMB", "Precio combustibles (%)", -5, 5, .5], ["FERT", "Precio fertilizantes (%)", -5, 5, .5], ["FITO", "Precio fitosanitarios (%)", -5, 5, .5], ["SEMI", "Precio semillas (%)", -5, 5, .5],
        ["lp", "Factor de largo plazo sobre la elasticidad", 1, 4, .5], ["ctdo", "Días reales de cobro del contado (hoy 33,7)", 3, 60, 1], ["p30", "Días reales de cobro a 30 días (hoy 31,3)", 24, 60, 1],
        ["stk", "Días de stock de fitosanitarios que se bajan", 0, 90, 5], ["bon", "Bonificaciones de proveedores, M USD (EJ26 3,97; promedio 6,5)", 2, 9, .1], ["wacc", "WACC (%)", 10, 25, .5]];
      const ctl = el(`<div></div>`), sal = el(`<div></div>`), g = grafDiv(); g.style.height = "320px";
      CT.forEach(([k, l, a, z, s]) => { const x = el(`<label style="display:block;margin:8px 0">${l}: <b data-o="${k}">${P[k]}</b><input type="range" min="${a}" max="${z}" step="${s}" value="${P[k]}" style="width:100%"></label>`);
        x.querySelector("input").oninput = e => { P[k] = +e.target.value; x.querySelector("b").textContent = P[k]; calc(); }; ctl.append(x); });
      root.append(fila(card("Palancas", "", ctl), card("Efecto en el EVA", "", el("<div></div>"))));
      const der = root.querySelectorAll(".card .cuerpo")[1]; der.append(g, sal);
      const calc = () => {
        const t = .35, W = P.wacc / 100; let dm = 0;
        R.forEach(r => { const x = P[r.k] / 100; dm += r.S * ((1 + r.b * P.lp * x) * (1 + x - (1 - r.m)) - r.m); });
        const e1 = dm * (1 - t), e2 = (P.bon - 3.97) * (1 - t), e3 = -W * (55.4 * (P.ctdo - 33.7) + 50.1 * (P.p30 - 31.3)) / 365, e4 = W * 40.69 * P.stk / 365, e5 = -(P.wacc - wacc0) / 100 * K;
        const ev = eva + e1 + e2 + e3 + e4 + e5;
        const it = [["EVA base", eva, 1], ["Precio y volumen", e1], ["Bonificaciones", e2], ["Días de cobro", e3], ["Stock", e4], ["WACC", e5], ["EVA simulado", ev, 1]];
        const cum = []; let run = 0;
        it.forEach(([n, v, tot]) => { if (tot) { cum.push([Math.min(0, v), Math.max(0, v)]); run = v; } else { cum.push([Math.min(run, run + v), Math.max(run, run + v)]); run += v; } });
        const off = Math.min(...cum.map(c => c[0])) - 0.5;
        const base = cum.map(c => +(c[0] - off).toFixed(3)), val = cum.map((c, i) => ({ value: +(c[1] - c[0]).toFixed(3), itemStyle: { color: it[i][2] ? C("--s1") : (it[i][1] >= 0 ? C("--s3") : C("--s8")) } }));
        UI.montar(g, { tooltip: { trigger: "axis", formatter: p => `${p[1].name}: ${N2(it[p[1].dataIndex][1])} M USD` }, grid: { left: 50, right: 16, top: 24, bottom: 30 },
          xAxis: { type: "category", data: it.map(x => x[0]) }, yAxis: { type: "value", axisLabel: { formatter: v => N1(v + off) } },
          series: [{ type: "bar", stack: "a", data: base, itemStyle: { color: "transparent" } }, { type: "bar", stack: "a", data: val, label: { show: true, position: "top", formatter: p => N2(it[p.dataIndex][1]) } }] });
        sal.innerHTML = `<p><b>EVA simulado: ${N2(ev)} M USD</b> (${ev - eva >= 0 ? "+" : ""}${N2(ev - eva)} contra la base).</p><p class="t2">Elasticidades estimadas de corto plazo (panel mensual por artículo desde 2013). Cobranza: FIFO por cliente sobre la cuenta corriente. Bonificaciones: cuenta 4.1.06.01.</p>`;
      };
      calc();
    } });

  // ================================================================ HISTORIA DEL MARGEN
  const EF = [["precio", "Precio", "--s8"], ["costo", "Costo de reposición", "--s3"], ["volumen", "Volumen", "--s2"], ["mix", "Mezcla", "--s4"], ["nuevos", "Nuevos", "--s1"], ["discont", "Discontinuados", "--s6"]];
  /* paleta del gráfico «Efectos por ejercicio» (03/12): azules y verdes contrastados por pares, sin rojo de datos, dorado ni celeste.
     Precio y costo (los dos grandes) van en el contraste más fuerte: azul marino contra verde azulado. */
  const EF_COL = { precio: "#1E4E79", costo: "#3E9C8F", volumen: "#6E93B8", mix: "#A9CDB8", nuevos: "#2F6B4F", discont: "#B7C0C8" };
  UI.vista({ id: "valor-historia", grupo: "Rentabilidad y valor", modulo: "valor", titulo: "Historia del margen: precio, costo y volumen", sub: "Variación del margen bruto de insumos de cada ejercicio, abierta artículo por artículo", icono: "grafico", filtros: [],
    render: async root => {
      const d = await datos(), T = (d.pvm || {}).total || [];
      const suma = k => T.reduce((s, r) => s + (r[k] || 0), 0);
      root.insertAdjacentHTML("beforeend", kpis(EF.map(([k, n]) => ({ l: n + " (acumulado)", v: M(suma(k)), tono: suma(k) < 0 ? "neg" : "pos" }))));
      root.append(nota("En trece ejercicios precio y costo movieron 126 M USD de margen; volumen y mezcla, 19 M. El margen se decide en el diferencial entre el precio de venta y el costo de reposición, no en la cantidad. Margen a costo kardex; los nuevos y discontinuados se separan de los artículos comunes."));
      // Efectos por ejercicio (03/12, pedido de JPR: «algo didáctico, una idea por gráfico, nada superpuesto»):
      //  1) cascada de UN ejercicio (selector; por defecto el último): margen anterior → seis causas → margen del ejercicio;
      //  2) barras horizontales con lo acumulado de los trece ejercicios por causa, en dos grupos (diferencial precio − costo; cantidad y mezcla);
      //  3) una sola línea: la variación neta de cada ejercicio con su promedio; clic en un ejercicio abre su cascada.
      const tinta = C("--text") || "#121212", grisT = C("--muted") || "#666";
      const F1 = v => (v < 0 ? "−" : v > 0 ? "+" : "") + f.N(Math.abs(v) / 1e6, 1) + " M";
      const COLC = { total: "#1E4E79", sube: "#1F7A5A", baja: "#5F6B73" };
      const nombreEJ = e => `${EJN(e)} (${e - 1}/${String(e).slice(2)})`;
      let iSel = T.length - 1;
      // --- 1. cascada de un ejercicio
      const selEj = el(`<select aria-label="Ejercicio">${T.map((r, i) => `<option value="${i}">${nombreEJ(r.ej)}</option>`).join("")}</select>`);
      const titC = el(`<p class="titular-graf" style="font-family:var(--serif,Georgia,serif);font-size:19px;line-height:1.35;margin:2px 0 10px;color:${tinta}"></p>`);
      const gC = grafDiv(); gC.style.height = "360px";
      const cuerpoC = el(`<div></div>`); cuerpoC.append(titC, gC);
      root.append(card("Qué movió el margen en un ejercicio", "Cascada: margen bruto de insumos del ejercicio anterior, el efecto de cada causa y el margen del ejercicio. M USD. Verde suma, gris resta; tocá un escalón para ver la cuenta.", cuerpoC, { acc: "" }));
      cuerpoC.parentNode.closest(".card").querySelector(".cab").append(selEj);
      const dibujarCascada = () => {
        const r = T[iSel]; if (!r) return;
        const dif = r.M - r.M_prev, causas = EF.map(([k, n]) => ({ k, n, v: r[k] || 0 }));
        const mayor = causas.slice().sort((a, b) => Math.abs(b.v) - Math.abs(a.v))[0];
        titC.innerHTML = `En ${EJN(r.ej)} el margen ${dif >= 0 ? "subió" : "bajó"} <b>${f.N(Math.abs(dif) / 1e6, 1)} M USD</b>, de ${f.N(r.M_prev / 1e6, 1)} a ${f.N(r.M / 1e6, 1)} M. ` +
          `La causa de mayor efecto fue <b>${esc(mayor.n.toLowerCase())}</b>, con ${F1(mayor.v)}.`;
        let acc = r.M_prev;
        const pasos = [{ n: "Margen " + EJN(r.ej - 1), v: r.M_prev, total: true, nota: "Margen bruto de insumos del ejercicio anterior, a costo kardex." }]
          .concat(causas.map(c => { const de = acc; acc += c.v; return { n: c.n, v: c.v, nota: `${f.N(de / 1e6, 2)} ${c.v >= 0 ? "+" : "−"} ${f.N(Math.abs(c.v) / 1e6, 2)} = ${f.N(acc / 1e6, 2)} M USD` }; }))
          .concat([{ n: "Margen " + EJN(r.ej), v: r.M, total: true, nota: `Margen anterior ${f.N(r.M_prev / 1e6, 2)} + suma de las causas ${f.N(dif / 1e6, 2)} = ${f.N(r.M / 1e6, 2)} M USD` }]);
        const ch = G.cascada(gC, pasos, { unidad: "M", colores: COLC });
        if (ch) ch.setOption({ etq: { lectura: false, reglas: false } });   // el titular de arriba ya dice la lectura
      };
      selEj.value = String(iSel); selEj.onchange = () => { iSel = +selEj.value; dibujarCascada(); dibujarLinea(); };
      setTimeout(dibujarCascada, 0);

      // --- 2. lo acumulado de trece ejercicios por causa, en dos grupos
      const GRP = [["Diferencial precio − costo", ["precio", "costo"], "#1E4E79"], ["Cantidad y mezcla", ["volumen", "mix", "nuevos", "discont"], "#1F7A5A"]];
      const filasA = [];
      GRP.forEach(([g, ks, c]) => { filasA.push({ n: g, v: ks.reduce((a, k) => a + suma(k), 0), grupo: true, c, mov: T.reduce((a, r) => a + ks.reduce((z, k) => z + Math.abs(r[k] || 0), 0), 0) });   // lo que movieron año por año, sin compensar
        ks.forEach(k => filasA.push({ n: "   " + EF.find(e => e[0] === k)[1], v: suma(k), c: c + "99" })); });
      const movPC = filasA[0].mov, movCM = filasA[3].mov, netoT = filasA[0].v + filasA[3].v;
      const titA = `En ${T.length} ejercicios, precio y costo movieron <b>${f.N(movPC / 1e6, 0)} M USD</b> de margen en sentidos opuestos; volumen, mezcla, nuevos y discontinuados, <b>${f.N(movCM / 1e6, 0)} M</b> (sumando lo que movió cada ejercicio). ` +
        `El margen se decide en el diferencial entre precio y costo de reposición.`;
      const gA = grafDiv(); gA.style.height = "320px";
      const cuerpoA = el(`<div><p style="font-family:var(--serif,Georgia,serif);font-size:17px;line-height:1.4;margin:2px 0 10px;color:${tinta}">${titA}</p></div>`); cuerpoA.append(gA);
      root.append(card(`Lo acumulado de ${T.length ? EJN(T[0].ej) + " a " + EJN(T[T.length - 1].ej) : ""}, por causa`, "Barras: efecto acumulado de cada causa sobre el margen, M USD. En negrita, cada grupo (la suma de sus causas). Referencia: la variación neta total, línea punteada.", cuerpoA));
      setTimeout(() => UI.montar(gA, {
        etq: { lectura: false, reglas: false },
        grid: { left: 8, right: 70, top: 16, bottom: 8, containLabel: true },
        tooltip: { trigger: "item", formatter: q => { const x = filasA[q.dataIndex]; return `<b>${esc(x.n.trim())}</b><br>${x.grupo ? "Suma de sus causas: " : "Acumulado " + EJN(T[0].ej) + "–" + EJN(T[T.length - 1].ej) + ": "}<b>${F1(x.v)}</b>` +
          (x.grupo ? `<br><span style="color:${grisT}">Movimiento año por año (suma de valores absolutos de cada ejercicio): ${f.N(x.mov / 1e6, 1)} M</span>` : `<br><span style="color:${grisT}">Σ de los ${T.length} ejercicios de la tabla de abajo</span>`); } },
        xAxis: { type: "value", axisLabel: { formatter: v => f.N(v / 1e6, 0) + " M", color: grisT }, splitLine: { lineStyle: { color: "#E6E3DD" } } },
        yAxis: { type: "category", inverse: true, data: filasA.map(x => x.n), axisTick: { show: false }, axisLine: { lineStyle: { color: tinta } },
          axisLabel: { color: tinta, fontSize: 12, formatter: (v, i) => filasA[i] && filasA[i].grupo ? `{g|${v}}` : v, rich: { g: { fontWeight: 700, fontSize: 12.5, color: tinta } } } },
        series: [{ type: "bar", barWidth: "58%", data: filasA.map(x => ({ value: x.v, itemStyle: { color: x.grupo ? x.c : (x.c.slice(0, 7)), opacity: x.grupo ? 1 : 0.55 } })),
          label: { show: true, position: "right", distance: 6, fontSize: 11, color: tinta, formatter: q => F1(q.value), fontWeight: 600 },
          labelLayout: { hideOverlap: true },
          markLine: { silent: true, symbol: "none", data: [{ xAxis: 0, lineStyle: { color: tinta, width: 1, type: "solid" }, label: { show: false } },
            { xAxis: netoT, lineStyle: { color: "#8C959C", type: "dotted", width: 1.4 }, label: { show: true, position: "start", formatter: `variación neta ${F1(netoT)}`, color: "#5F6B73", fontSize: 10, lineHeight: 12 } }] } }]
      }), 0);

      // --- 3. una sola línea: la variación neta de cada ejercicio
      const gL = grafDiv(); gL.style.height = "280px";
      root.append(card("La variación neta del margen, ejercicio por ejercicio", "Línea: margen del ejercicio menos margen del anterior, M USD. Referencia: el promedio de los ejercicios. Tocá un ejercicio para ver su cascada arriba.", gL));
      const dibujarLinea = () => G.lineas(gL, { x: T.map(r => EJN(r.ej)), unidad: "M", series: [{ n: "Variación neta del margen", d: T.map(r => r.M - r.M_prev), color: tinta }],
        hoy: iSel, hoyTxt: "elegido", nota: "Variación neta = margen del ejercicio − margen del anterior = suma de las seis causas.",
        alClic: i => { iSel = i; selEj.value = String(i); dibujarCascada(); dibujarLinea(); gC.scrollIntoView({ behavior: "smooth", block: "center" }); } });
      setTimeout(dibujarLinea, 0);
      root.append(card("Detalle", "", tabla([{ t: "Ejercicio", k: "ej", fmt: EJN }, { t: "Margen previo", k: "M_prev", fmt: M }].concat(EF.map(([k, n]) => ({ t: n, k, fmt: M, signo: 1 }))).concat([{ t: "Margen", k: "M", fmt: M }, { t: "Ventas", k: "S", fmt: M }]), T)));
    } });

  // ================================================================ PRECIO Y ELASTICIDADES
  UI.vista({ id: "valor-precio", grupo: "Rentabilidad y valor", modulo: "valor", titulo: "Precio y elasticidades", sub: "Dónde subir precio crea margen y dónde conviene bajarlo", icono: "etiqueta", filtros: [],
    render: async root => {
      const d = await datos(), e = d.elast || {}, ru = e.rubro || {};
      root.append(nota("ΔMargen ≈ Venta × Δp × (1 + β × m). Subir precio crea margen mientras la elasticidad β sea mayor que −1/m. Son elasticidades de corto plazo (variación dentro de cada año): no miden la reacción de la competencia a una suba pareja de la lista. Toda suba se prueba primero en una sucursal."));
      root.insertAdjacentHTML("beforeend", kpis(Object.entries(ru).map(([k, v]) => ({ l: k.charAt(0) + k.slice(1).toLowerCase(), v: "β " + N2(v.beta), s: `error ${N2(v.se)} · ${N0(v.arts)} artículos` }))));
      const P = (e.productos || []).map(p => Object.assign({}, p, { umbral: p.margen ? -1 / p.margen : null, uno: p.ventas * .01 * (1 + p.beta * p.margen),
        lect: (p.beta > 0 || p.se > Math.abs(p.beta)) ? "ruido" : p.beta > -1 ? "subir" : (p.margen && p.beta < -1 / p.margen) ? "bajar" : "probar suba" }));
      root.append(card("Por producto (ventas desde 2024)", "Lectura: subir = demanda poco sensible; bajar = margen alto y demanda sensible; ruido = no se decide sin prueba.", tabla([{ t: "Producto", k: "producto", x: 1 }, { t: "Rubro", k: "rubro" },
        { t: "Venta", k: "ventas", fmt: M }, { t: "Margen", k: "margen", fmt: P1 }, { t: "β", k: "beta", fmt: N2 }, { t: "Error", k: "se", fmt: N2 }, { t: "Umbral −1/m", k: "umbral", fmt: N1 },
        { t: "+1 % de precio → margen", k: "uno", fmt: N0, signo: 1 }, { t: "Lectura", k: "lect" }], P, { alto: 620 })));
    } });

  // ================================================================ COBRANZA
  UI.vista({ id: "valor-cobranza", grupo: "Liquidez y caja", modulo: "valor", titulo: "Cobranza real contra condición", sub: "Cuántos días tarda de verdad cada condición de venta (FIFO por cliente sobre la cuenta corriente)", icono: "calendario", filtros: [],
    render: async root => {
      const d = await datos(), B = (d.cobro || {}).bucket || [], T = (d.cobro || {}).total || [];
      const u = Math.max(...B.map(x => x.ej)), ct = B.find(x => x.ej === u && x.bb === "ctdo") || {}, W = (d.base || {}).wacc || .1715;
      const costo = ct.imp * 1e6 * (ct.dias_real - ct.dias_pact) / 365 * W;
      root.insertAdjacentHTML("beforeend", kpis([{ l: "Contado " + EJN(u), v: N0(ct.dias_real) + " días", s: `pactado ${N0(ct.dias_pact)} días`, tono: "neg" },
        { l: "Contado cobrado tarde", v: P1(ct.tarde), s: `a ${N0(ct.dias_tarde)} días promedio` }, { l: "Costo del atraso del contado", v: M(costo), s: "de EVA por año: venta × días de más ÷ 365 × WACC", tono: "neg" },
        { l: "Venta de contado", v: N1(ct.imp) + " M", s: "USD del ejercicio" }]));
      root.append(nota("El precio de contado vale sólo si se cobra en 7 días; desde el día 8, recargo automático. Herramientas: cobro al despachar, mora automática, límite de crédito por EVA del cliente, canje y descuento de cheques cuando la tasa sea menor que el WACC."));
      const bk = [["ctdo", "Contado"], ["p30", "30 días"], ["p90", "60 a 90 días"], ["cos", "A cosecha"]], ejs = [...new Set(B.map(x => x.ej))].sort();
      root.append(fila(card("Días reales por condición", "Línea llena: real; punteada: pactado.", graf({ tooltip: { trigger: "axis", valueFormatter: v => v == null ? "–" : N0(v) + " días" }, legend: { top: 0, left: 0, right: 0, itemGap: 12, itemWidth: 18, textStyle: { fontSize: 11 } },
        grid: { left: 8, right: 16, top: 70, bottom: 8, containLabel: true },
        xAxis: { type: "category", data: ejs.map(EJN), axisLabel: { interval: 0, hideOverlap: true } }, yAxis: { type: "value", axisLabel: { formatter: v => v + " d" } },
        series: bk.flatMap(([k, n], i) => [{ name: n, type: "line", data: ejs.map(e => (B.find(x => x.ej === e && x.bb === k) || {}).dias_real), itemStyle: { color: C("--s" + (i + 1)) },
            // contado y 30 días van pegados abajo: su etiqueta va debajo del punto; 60-90 y cosecha, arriba; las que chocan se ocultan
            label: { show: true, position: i < 2 ? "bottom" : "top", distance: 5, fontSize: 10, color: C("--s" + (i + 1)), backgroundColor: C("--surface"), padding: [1, 3], borderRadius: 3,
              formatter: q => q.value == null ? "" : N0(q.value) }, labelLayout: { hideOverlap: true } },
          { name: n + " pactado", type: "line", lineStyle: { type: "dashed" }, data: ejs.map(e => (B.find(x => x.ej === e && x.bb === k) || {}).dias_pact), itemStyle: { color: C("--s" + (i + 1)) }, showSymbol: false, label: { show: false } }]) })),
        card("Contado: parte cobrada tarde", "Porcentaje del contado cobrado más de 7 días después y días de esa parte.", graf({ tooltip: { trigger: "axis" }, legend: { top: 0 }, grid: { left: 8, right: 8, top: 44, bottom: 8, containLabel: true },
          xAxis: { type: "category", data: ejs.map(EJN), axisLabel: { interval: 0, hideOverlap: true } },
          yAxis: [{ type: "value", axisLabel: { formatter: v => v + " %" } }, { type: "value", axisLabel: { formatter: v => v + " d" }, splitLine: { show: false } }],
          series: [{ type: "bar", name: "% del contado cobrado tarde", data: ejs.map(e => +(((B.find(x => x.ej === e && x.bb === "ctdo") || {}).tarde || 0) * 100).toFixed(1)), itemStyle: { color: C("--s8") },
              label: { show: true, position: "insideTop", distance: 4, fontSize: 10, color: "#fff", formatter: q => f.N(q.value, 0) + " %" }, tooltip: { valueFormatter: v => f.N(v, 1) + " %" } },
            { type: "line", name: "días de la parte cobrada tarde", yAxisIndex: 1, data: ejs.map(e => +(((B.find(x => x.ej === e && x.bb === "ctdo") || {}).dias_tarde || 0)).toFixed(0)), itemStyle: { color: C("--s2") },
              label: { show: true, position: "top", distance: 6, fontSize: 10, color: C("--s2"), backgroundColor: C("--surface"), padding: [1, 3], borderRadius: 3, formatter: q => f.N(q.value, 0) + " d" }, labelLayout: { hideOverlap: true }, tooltip: { valueFormatter: v => f.N(v, 0) + " días" } }] }))));
      const cl = (d.cobro_clientes || []).slice(0, 150).map(x => Object.assign({}, x, { exceso: x.real - x.pact, cargo: x.imp * Math.max(0, x.real - x.pact) / 365 * W, cargo_anual: x.imp * Math.max(0, x.real - x.pact) / 365 * W / 2 }));   // la venta suma dos ejercicios (EJ25 y EJ26): el cargo de un año es la mitad (QA 2.0.0)
      cl.sort((a, b) => b.cargo - a.cargo);
      root.append(card("Clientes: cargo por capital del atraso (EJ25–EJ26)", "Venta de los dos ejercicios, días reales y pactados ponderados; cargo = venta × días de más ÷ 365 × WACC (de los dos ejercicios) y su mitad por año.", tabla([{ t: "Cliente", k: "cli" }, { t: "Venta", k: "imp", fmt: M },
        { t: "Días reales", k: "real", fmt: N0 }, { t: "Días pactados", k: "pact", fmt: N0 }, { t: "Exceso", k: "exceso", fmt: N0 }, { t: "Cargo EJ25–EJ26 (USD)", k: "cargo", fmt: N0 }, { t: "Cargo por año (USD)", k: "cargo_anual", fmt: N0 }], cl, { alto: 520, clic: x => UI.drill && UI.drill.ficha && UI.drill.ficha("cliente", x.cli) })));
    } });

  // ================================================================ BONIFICACIONES
  UI.vista({ id: "valor-bonificaciones", grupo: "Compras, stock y proveedores", modulo: "valor", titulo: "Bonificaciones de proveedores", sub: "Devengado contra liquidado: cuenta 4.1.06.01 (notas de crédito sin artículo + provisiones de rebate, DOA y planes)", icono: "check", filtros: [],
    render: async root => {
      const d = await datos(), F = ((d.bonif || {}).filas || []).map(x => Object.assign({}, x, { ej: +x.m.slice(0, 4) + (+x.m.slice(5, 7) >= 7 ? 1 : 0), mes: +x.m.slice(5, 7) }));
      const ejs = [...new Set(F.map(x => x.ej))].sort(), s = (ff, k) => ff.reduce((a, x) => a + (+x[k] || 0), 0);
      const porEj = ejs.map(e => { const ff = F.filter(x => x.ej === e), sig = F.filter(x => x.ej === e + 1 && x.mes >= 7 && x.mes <= 10);
        return { ej: e, ncc: s(ff, "ncc"), prov: s(ff, "prov"), total: s(ff, "ncc") + s(ff, "prov"), llegadas: s(sig, "ncc") }; });
      const cerr = porEj.filter(x => x.ej <= 2026), prom = cerr.slice(0, -1).reduce((a, x) => a + x.total, 0) / Math.max(1, cerr.length - 1), ult = cerr[cerr.length - 1] || {};
      root.insertAdjacentHTML("beforeend", kpis([{ l: "Bonificaciones " + EJN(ult.ej || 2026), v: M(ult.total), tono: "neg", s: `notas de crédito ${M(ult.ncc)} · provisiones ${M(ult.prov)}` },
        { l: "Promedio de los ejercicios anteriores", v: M(prom) }, { l: "Faltante contra el promedio", v: M(prom - ult.total), tono: "neg", s: "de margen antes de impuestos" },
        { l: "Llegadas jul–oct del ejercicio siguiente", v: M((porEj.find(x => x.ej === (ult.ej || 2026)) || {}).llegadas), s: "en años anteriores, 1,0 a 1,7 M" }]));
      root.append(nota(((d.bonif || {}).metodo || "") + ` Leído de Clarion: ${esc(((d.bonif || {}).leido || "").replace("T", " "))}.`));
      if (UI.puede("valor", "C")) { const b = el(`<button class="btn chico">Volver a leer de Clarion</button>`); b.onclick = async () => { b.disabled = true; b.textContent = "Leyendo…"; try { await api("/api/valor/bonificaciones", { method: "POST" }); cache = null; UI.rutear(); } catch (e) { UI.toast(e.message); b.disabled = false; } }; root.append(b); }
      root.append(card("Devengado por ejercicio", "Barras: notas de crédito y provisiones; línea: lo que llegó de julio a octubre después del cierre.", graf({ tooltip: { trigger: "axis" }, legend: { top: 0 }, grid: { left: 50, right: 16, top: 36, bottom: 28 },
        xAxis: { type: "category", data: porEj.map(x => EJN(x.ej)) }, yAxis: { type: "value" },
        series: [{ name: "Notas de crédito", type: "bar", stack: "b", data: porEj.map(x => +(x.ncc / 1e6).toFixed(2)), itemStyle: { color: C("--s1") } },
          { name: "Provisiones netas", type: "bar", stack: "b", data: porEj.map(x => +(x.prov / 1e6).toFixed(2)), itemStyle: { color: C("--s4") } },
          { name: "Llegadas jul–oct siguientes", type: "line", data: porEj.map(x => +(x.llegadas / 1e6).toFixed(2)), itemStyle: { color: C("--s8") } }] })));
      const pp = {}; F.forEach(x => { const k = x.prov_nombre || ("Proveedor " + x.idp); pp[k] = pp[k] || { prov: k }; pp[k]["e" + x.ej] = (pp[k]["e" + x.ej] || 0) + (+x.ncc || 0); });
      const L = Object.values(pp).sort((a, b) => ((b.e2025 || 0) + (b.e2026 || 0)) - ((a.e2025 || 0) + (a.e2026 || 0)));
      root.append(card("Notas de crédito de bonificación por proveedor", "Las provisiones no se registran por proveedor. Control mensual: devengado según el plan comercial contra lo liquidado.",
        tabla([{ t: "Proveedor", k: "prov", x: 1 }].concat(ejs.map(e => ({ t: EJN(e), k: "e" + e, fmt: N0 }))), L, { alto: 480 })));
    } });

  // ================================================================ PROVEEDORES
  UI.vista({ id: "valor-proveedores", grupo: "Compras, stock y proveedores", modulo: "valor", titulo: "Proveedores: concentración y margen", sub: "Compras, concentración, devoluciones y margen de reventa de los productos de cada proveedor", icono: "tabla", filtros: [],
    render: async root => {
      const d = await datos(), p = d.prov || {}, S = p.serie || [];
      const CIF = await api("/api/pentagono/cifras").catch(() => ({})), EJC = CIF.ej_cerrado || {};   // cifra calculada, no escrita a mano (auditoría 24/11/2026)
      const pctProv = EJC.K ? ((EJC.prov_con_costo || 0) + (EJC.prov_sin_costo || 0)) / EJC.K : null;
      root.append(nota((pctProv != null ? `Los proveedores financian el equivalente al ${f.P(pctProv, 0)} del capital invertido (EJ${String(EJC.ej % 100).padStart(2, "0")}), ${f.P(EJC.prov_con_costo / ((EJC.prov_con_costo || 0) + (EJC.prov_sin_costo || 0)), 0)} de ese saldo con costo a ${f.P(EJC.i_prov_con_costo, 2)}` : "Los proveedores financian la mayor parte del capital") + "; la dependencia de un grupo es el riesgo número uno. Las notas de crédito con artículo son devoluciones (no bonificaciones: ver Bonificaciones de proveedores)."));
      root.append(card("Compras y concentración", "Barras: compras de mercadería (M USD); línea: participación de los 5 principales.", graf({ tooltip: { trigger: "axis" }, grid: { left: 50, right: 50, top: 20, bottom: 28 },
        xAxis: { type: "category", data: S.map(x => EJN(x.ej)) }, yAxis: [{ type: "value" }, { type: "value", max: 1, axisLabel: { formatter: v => Math.round(v * 100) + " %" } }],
        series: [{ type: "bar", name: "Compras", data: S.map(x => +(x.compras / 1e6).toFixed(1)), itemStyle: { color: C("--s1") } }, { type: "line", name: "Top 5", yAxisIndex: 1, data: S.map(x => +x.top5.toFixed(3)), itemStyle: { color: C("--s8") } }] })));
      root.append(card("Por proveedor principal (EJ24–EJ26)", "Margen de reventa de los artículos que más se le compran a cada uno.", tabla([{ t: "Proveedor", k: "prov", x: 1 }, { t: "Venta de sus productos", k: "ventas", fmt: M },
        { t: "Margen", k: "mg_pct", fmt: P1, signo: 1 }, { t: "Compras", k: "compras", fmt: M }, { t: "Devoluciones / compras", k: "nc_pct", fmt: P1 }], p.prov || [], { alto: 520 })));
    } });

  // ================================================================ STOCK
  UI.vista({ id: "valor-stock", grupo: "Compras, stock y proveedores", modulo: "valor", titulo: "Stock y rotación", sub: "Días de stock propio al cierre de junio y GMROI (margen del año ÷ stock), por ejercicio y rubro", icono: "caja", filtros: [],
    render: async root => {
      const d = await datos(), s = d.stock || {}, T = (s.total || []).filter(x => x.stock > 0), Rb = (s.rubro || []).filter(x => x.stock > 0);
      const u = T[T.length - 1] || {};
      root.insertAdjacentHTML("beforeend", kpis([{ l: "Stock propio a junio " + EJN(u.ej || 2026), v: M(u.stock), s: "sin la mercadería facturada pendiente de entrega" }, { l: "Días de stock", v: N0(u.dio) },
        { l: "GMROI", v: N2(u.gmroi), s: "margen bruto ÷ stock" }, { l: "Facturado sin entregar", v: M(u.cyo), s: "anticipo de clientes: no es capital de DESAB" }]));
      root.append(nota("Junio es el pico previo a la campaña gruesa: los días de junio exageran el promedio del año. El stock es también una posición sobre el costo de reposición: comprar es una decisión de precio, no de logística."));
      root.append(card("Días de stock y GMROI", "", graf({ tooltip: { trigger: "axis" }, grid: { left: 50, right: 50, top: 20, bottom: 28 }, xAxis: { type: "category", data: T.map(x => EJN(x.ej)) },
        yAxis: [{ type: "value", name: "días" }, { type: "value", name: "GMROI" }],
        series: [{ type: "bar", name: "Días", data: T.map(x => Math.round(x.dio)), itemStyle: { color: C("--s1") } }, { type: "line", name: "GMROI", yAxisIndex: 1, data: T.map(x => +x.gmroi.toFixed(2)), itemStyle: { color: C("--s2") } }] })));
      root.append(card("Por rubro", "", tabla([{ t: "Ejercicio", k: "ej", fmt: EJN }, { t: "Rubro", k: "rubro" }, { t: "Stock", k: "stock", fmt: M }, { t: "Costo de ventas", k: "cogs", fmt: M },
        { t: "Días", k: "dio", fmt: N0 }, { t: "GMROI", k: "gmroi", fmt: N2 }], Rb.slice().reverse(), { alto: 480 })));
    } });
})();
