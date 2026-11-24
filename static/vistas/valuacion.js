/* Valuación de DESAB por dos métodos que se controlan entre sí:
   · CFROI (Madden / HOLT): retorno real sobre activos brutos, ciclo de vida, tasa real con diferenciales, existentes + futuras,
     fijar la línea y fuentes y usos de fondos (figura 3.2).
   · APV: operación sin deuda + escudo fiscal riesgoso + subsidio del proveedor − dificultades financieras, Merton y Finnerty.
   Los parámetros se cambian en la pantalla y el servidor recalcula; la base es la serie de Rentabilidad y la base del ERP. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, toast, col } = UI;
  const M = x => x == null ? null : x * 1e6, m = x => x == null ? "–" : f.N(x, 1), m2 = x => x == null ? "–" : f.N(x, 2), pct = (x, d = 1) => x == null ? "–" : f.P(x, d);
  const EJN = e => "EJ" + String(e).slice(2), EJL = e => `EJ ${e - 1}/${String(e).slice(2)}`;
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const NM = { igual: "Sigue igual", fade_holt: "Fade estándar HOLT", plan: "Plan «Quince campañas»" };
  const PC = {}, PA = {};                                      // parámetros que eligió el usuario (vacío = los de fábrica)
  const qs = o => Object.entries(o).filter(([, v]) => v !== "" && v != null).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");

  function formulario(campos, valores, alAplicar) {
    const c = el(`<div class="val-form" style="display:flex;flex-wrap:wrap;gap:10px 16px;align-items:flex-end"></div>`);
    campos.forEach(([k, t, def, paso, ayuda]) => c.append(el(`<label style="display:grid;gap:3px;font-size:12px;min-width:150px" title="${esc(ayuda || "")}"><span class="t2">${t}</span>
      <input id="val-${k}" type="number" step="${paso}" placeholder="${def}" value="${valores[k] ?? ""}" style="width:150px"></label>`)));
    const b = el(`<div style="display:flex;gap:8px"><button class="btn pri chico">Recalcular</button><button class="btn chico">Valores de fábrica</button></div>`);
    b.children[0].onclick = () => { campos.forEach(([k]) => { const v = c.querySelector("#val-" + k).value; valores[k] = v === "" ? "" : v; }); alAplicar(); };
    b.children[1].onclick = () => { campos.forEach(([k]) => valores[k] = ""); alAplicar(); };
    c.append(b);
    return c;
  }
  const ayudaPct = "En tanto por uno: 0,185 = 18,5 %";

  async function releer(btn) {
    btn.disabled = true;
    try {
      await api("/api/valuacion/releer", { method: "POST" });
      toast("Leyendo la base del ERP (2 a 3 minutos)…");
      for (let i = 0; i < 90; i++) {
        await new Promise(r => setTimeout(r, 4000));
        const s = await api("/api/valuacion/base");
        if (!s.lectura.corriendo) { if (s.lectura.error) throw new Error(s.lectura.error); toast("Base actualizada: " + s.leido); UI.rutear(); return; }
      }
    } catch (e) { toast(e.message, 7000); } finally { btn.disabled = false; }
  }
  function pieBase(b) {
    const d = el(`<p class="dr-ayuda">Datos: serie de Rentabilidad hasta ${EJL(b.ej)} y base del ERP leída el ${esc(b.leido)}${b.origen === "semilla" ? " (copia de fábrica: sin lectura propia del ERP)" : ""}. <button class="btn chico">Releer el ERP</button></p>`);
    const btn = d.querySelector("button"); if (UI.yo && UI.yo.edita === false) btn.remove(); else btn.onclick = () => releer(btn);
    return d;
  }

  // ======================================================================= CFROI
  UI.vista({ id: "valuacion-cfroi", grupo: "Análisis", modulo: "valuacion", titulo: "Valor por CFROI (Madden)", icono: "grafico", filtros: [],
    sub: "Retorno real sobre activos brutos contra la tasa real; valor de lo que ya está más lo que crean o destruyen las inversiones que vienen",
    render: async root => {
      const R = await api("/api/valuacion/cfroi?" + qs({ ...PC, ...PA }));
      const H = R.hist, x = H[H.length - 1], r0 = R.res.igual, sub = R.subsidio.igual;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: `CFROI real ${EJN(x.ej)}`, v: pct(R.C0), s: `flujo bruto ${m2(R.GCF0)} sobre activos brutos ${m(R.A0)} M USD · vida ${R.L} años` },
        { l: "Tasa real exigida", v: pct(R.DR, 2), s: `mercado ${pct(x.r_mkt)} + riesgo país ${pct(x.crp)} + tamaño ${pct(x.tamano)} + apalancamiento ${pct(x.dlev)}`, tono: "neg" },
        { l: "Valor de la firma · sigue igual", v: m(r0.firma) + " M", s: `contra deuda ${m(r0.deuda)} M: patrimonio ${m(r0.equity)} M; con subsidio del proveedor ${m(r0.equity + sub)} M`, tono: r0.equity + sub < 0 ? "neg" : "" },
        { l: "Plan «Quince campañas»", v: m(R.res.plan.equity + R.subsidio.plan) + " M", s: `patrimonio con subsidio; CFROI al año 5 ${pct(R.caminos.plan.c[4])}` },
        { l: "CFROI necesario al año 5", v: pct(R.linea.cero_sub), s: `patrimonio cero con subsidio · ${pct(R.linea.libros_sub)} para valer el contable`, tono: "neg" },
        { l: "Control", v: m(R.control_tasa_igual_cfroi) + " M", s: "patrimonio si la tasa fuera igual al CFROI: debe parecerse al contable (USD 12,5 M)" }]));

      root.append(card("Parámetros", "Vacío = valor de fábrica. Tasa vacía = la que se calcula con Rf, ERP y riesgo país de la serie de Rentabilidad. Los porcentajes van en tanto por uno.",
        formulario([["tasa", "Tasa real (forzar)", pct(R.DR_calculada, 2), 0.005, ayudaPct], ["cfroi_largo", "CFROI de largo plazo", "0.06", 0.005, "Madden: 6 % real, promedio de EE.UU."],
          ["g_largo", "Crecimiento real de largo plazo", "0.02", 0.005, ayudaPct], ["fade", "Fade por año", "0.10", 0.01, "Parte de la distancia al largo plazo que se cierra cada año"],
          ["tamano", "Prima por tamaño", "0.03", 0.005, ayudaPct], ["nonop", "Activos no operativos (M USD)", "6.5", 0.5, "Caja y otros"],
          ["plan_margen_final", "Plan: margen después de impuestos", "0.0371", 0.001, "Margen al que llega el plan en el año 3"],
          ["plan_capital_final", "Plan: capital / ventas", "0.3135", 0.005, "Capital invertido sobre ventas al que llega el plan en el año 3"]], { ...PC, ...PA }, () => {
            ["tasa", "cfroi_largo", "g_largo", "fade", "tamano", "nonop"].forEach(k => PC[k] = document.getElementById("val-" + k).value);
            ["plan_margen_final", "plan_capital_final"].forEach(k => PA[k] = document.getElementById("val-" + k).value); UI.rutear(); })));

      // el mapa de Madden
      const map = el(`<div class="fila f3"></div>`);
      const linea = (a, b, c) => `<tr><td>${a}</td><td style="text-align:right" class="${c || ""}">${b}</td></tr>`;
      map.append(card("Componentes del CFROI", "Figura 3.1 de Madden con los números de DESAB", `<table class="t"><tbody>
        ${linea("Planta bruta en USD corrientes", m2(x.bruto))}${linea("Alquileres capitalizados", m2(x.leasing))}${linea("No depreciables (capital de trabajo)", m2(x.nda))}
        ${linea("<b>Activos brutos</b>", "<b>" + m2(x.A) + "</b>")}${linea("Flujo bruto del año", m2(x.gcf))}${linea("Vida de los activos", R.L + " años")}${linea("<b>CFROI</b>", "<b>" + pct(R.C0, 2) + "</b>")}</tbody></table>`));
      map.append(card("Escalera del valor · sigue igual", "M USD", `<table class="t"><tbody>${linea("Activos existentes", m2(r0.pv_ex))}${linea("+ Inversiones futuras", m2(r0.pv_fut), r0.pv_fut < 0 ? "neg" : "")}
        ${linea("+ No operativos", m2(r0.nonop))}${linea("<b>Valor de la firma</b>", "<b>" + m2(r0.firma) + "</b>")}${linea("− Deuda", m2(-r0.deuda), "neg")}${linea("<b>Patrimonio</b>", "<b>" + m2(r0.equity) + "</b>", r0.equity < 0 ? "neg" : "")}
        ${linea("+ Subsidio de tasa del proveedor", m2(sub))}${linea("<b>Patrimonio con subsidio</b>", "<b>" + m2(r0.equity + sub) + "</b>", r0.equity + sub < 0 ? "neg" : "")}${linea("% Future", pct(r0.pct_future, 0))}</tbody></table>`));
      map.append(card("Tasa de descuento real", "Sin beta ni escudo fiscal (ya está en el flujo); la iliquidez va al final", `<table class="t"><tbody>
        ${linea("Mercado (25 % deuda, 75 % acciones)", pct(x.r_mkt, 2))}${linea("+ Riesgo país (EMBI × 1,52)", pct(x.crp, 2))}${linea("+ Tamaño", pct(x.tamano, 2))}${linea("+ Apalancamiento", pct(x.dlev, 2))}
        ${linea("<b>Tasa real calculada</b>", "<b>" + pct(R.DR_calculada, 2) + "</b>")}${R.DR !== R.DR_calculada ? linea("Tasa usada (forzada)", pct(R.DR, 2)) : ""}</tbody></table>`));
      root.append(map);

      // ciclo de vida
      const g1 = grafDiv(), g2 = grafDiv();
      root.append(fila(card("Ciclo de vida: CFROI contra la tasa real", "% real por ejercicio. La tasa de los años de crisis supera el 40 %.", g1), card("Flujo bruto que lo explica", `${EJN(x.ej)}, M USD`, g2)));
      G.lineas(g1, { x: H.map(h => EJN(h.ej)), unidad: "%", series: [{ n: "CFROI Madden", d: H.map(h => h.cfroi), color: col("--rt-rep") }, { n: "CFROI contabilizado", d: H.map(h => h.cfroi_tot), color: col("--rt-gris") },
        { n: "Tasa real", d: H.map(h => h.dr), color: col("--rt-baja"), punteada: true }, { n: "Promedio de largo plazo", d: H.map(() => R.params.cfroi_largo), color: col("--rt-norep"), punteada: true }] });
      G.cascada(g2, [{ n: "NOPAT repetible", v: M(x.nopat_rep), total: true, nota: "Resultado repetible × (1 − 35 %), con el interés implícito de proveedores fuera del costo" },
        { n: "Escudo fiscal", v: M(x.ts), nota: "35 % × mín(intereses; resultado operativo): queda en el flujo, no en la tasa" }, { n: "Amortizaciones", v: M(x.dep) },
        { n: "Alquileres", v: M(x.rent), nota: "El alquiler pasa a ser activo (capitalizado)" }, { n: "Rentas monetarias (tope)", v: M(x.monet_cap), nota: `Remedición, intereses en pesos y licuación: ${m2(x.monet)}; tope ±10 % del flujo. La tenencia de stock queda afuera.` },
        { n: "Flujo bruto", v: M(x.gcf), total: true }], { unidad: "M" });

      // fuentes y usos (figura 3.2)
      const FY = R.fuentes_usos; let fk = FY[FY.length - 1].ej;
      const cFY = card("Fuentes y usos de fondos", "Figura 3.2 de Madden. NCR = flujo bruto − inversión en bienes de uso − aumento del capital de trabajo = intereses + pago de deuda + dividendos − deuda nueva. «Otros» cierra la identidad: caja, otros saldos, tipo de cambio y retiros o aportes (la base no separa dividendos).", "");
      const gF = grafDiv(); gF.style.height = "380px";
      const nS = { gcf: "Flujo bruto", deuda_nueva: "Deuda nueva", baja_nwc: "Baja del capital de trabajo", venta_bu: "Venta de bienes de uso", otros: "Otros" };
      const nU = { capex: "Inversión en bienes de uso", aumento_nwc: "Aumento del capital de trabajo", pago_deuda: "Pago de deuda", intereses: "Intereses", otros: "Otros" };
      const colF = { gcf: "--rt-rep", deuda_nueva: "--rt-baja", baja_nwc: "--rt-sube", venta_bu: "--rt-gris", capex: "--s5", aumento_nwc: "--rt-norep", pago_deuda: "--s3", intereses: "--s8" };
      const dibF = () => { const d = fk === "acum" ? FY.reduce((a, y) => { for (const k in y.S) a.S[k] = (a.S[k] || 0) + y.S[k]; for (const k in y.U) a.U[k] = (a.U[k] || 0) + y.U[k]; a.ncr += y.ncr; return a; }, { S: {}, U: {}, ncr: 0 }) : FY.find(y => y.ej === fk);
        if (fk === "acum") { const o = (d.S.otros || 0) - (d.U.otros || 0); delete d.S.otros; delete d.U.otros; if (o > 0) d.S.otros = o; else d.U.otros = -o; }
        const ser = [...Object.keys(d.S).filter(k => d.S[k] > 0.005).map(k => ({ n: nS[k] + " (fuente)", d: [M(d.S[k]), null], color: k === "otros" ? col("--line-2") : col(colF[k]) })),
          ...Object.keys(d.U).filter(k => d.U[k] > 0.005).map(k => ({ n: nU[k] + " (uso)", d: [null, M(d.U[k])], color: k === "otros" ? col("--line-2") : col(colF[k]) }))];
        G.barras(gF, { cats: ["Fuentes", "Usos"], apilado: true, unidad: "M", series: ser, nota: `NCR del ${fk === "acum" ? "período" : "año"}: ${m2(d.ncr)} M USD` }); };
      const sel = UI.seg([...FY.map(y => [y.ej, EJN(y.ej)]), ["acum", "Acumulado"]], fk, v => { fk = v === "acum" ? "acum" : +v; dibF(); });
      cFY.querySelector(".cuerpo").append(sel, gF);
      cFY.querySelector(".cuerpo").append(tabla([{ t: "Ejercicio", k: "n" }, { t: "Flujo bruto", k: "gcf", fmt: m2 }, { t: "Deuda nueva", k: "dn", fmt: m2 }, { t: "Baja cap. trabajo", k: "bn", fmt: m2 },
        { t: "Inversión bs. uso", k: "cx", fmt: m2 }, { t: "Aumento cap. trabajo", k: "an", fmt: m2 }, { t: "Pago de deuda", k: "pd", fmt: m2 }, { t: "Intereses", k: "in", fmt: m2 }, { t: "Otros (neto)", k: "ot", fmt: m2, signo: 1 }, { t: "NCR", k: "ncr", fmt: m2, signo: 1 }],
        FY.map(y => ({ n: EJL(y.ej), gcf: y.S.gcf, dn: y.S.deuda_nueva, bn: y.S.baja_nwc, cx: y.U.capex, an: y.U.aumento_nwc, pd: y.U.pago_deuda, in: y.U.intereses, ot: (y.S.otros || 0) - (y.U.otros || 0), ncr: y.ncr }))));
      root.append(cFY); dibF();

      // existentes + futuras y la línea
      const g3 = grafDiv(), g4 = grafDiv(); g3.style.height = "340px";
      root.append(fila(card("Del valor de los activos al patrimonio", "M USD a la tasa real. Escenario: tocá abajo para cambiarlo.", g3), card("CFROI pronosticado a 40 años", "C1–C5 de los caminos del APV; después fade HOLT. La línea roja es la que haría falta para patrimonio cero con la deuda nominal.", g4)));
      let esc_ = "igual";
      const dibV = () => { const r = R.res[esc_], s = R.subsidio[esc_ === "fade_holt" ? "igual" : esc_];
        G.cascada(g3, [{ n: "Activos existentes", v: M(r.pv_ex), total: true, nota: `El flujo se apaga en ${R.RL} años y el capital de trabajo se libera por partes iguales` },
          { n: "Inversiones futuras", v: M(r.pv_fut), nota: "Reposición y crecimiento al CFROI pronosticado: si rinde menos que la tasa, resta" }, { n: "No operativos", v: M(r.nonop) },
          { n: "Valor de la firma", v: M(r.firma), total: true }, { n: "Deuda", v: M(-r.deuda), nota: "Proveedores con costo + bancos + alquileres" }, { n: "Patrimonio", v: M(r.equity), total: true },
          { n: "Subsidio del proveedor", v: M(s), nota: "La deuda del proveedor, a la tasa medida plan por plan (financiamiento/medir.py), vale menos que su nominal (del APV)" }, { n: "Patrimonio con subsidio", v: M(r.equity + s), total: true }], { unidad: "M" }); };
      const c0 = R.C0, c5 = R.linea.cero, lin = []; for (let t = 1; t <= 40; t++) lin.push(t <= 5 ? c0 + (c5 - c0) * (t - 1) / 4 : lin[t - 2] + R.params.fade * (R.params.cfroi_largo - lin[t - 2]));
      G.lineas(g4, { x: Array.from({ length: 40 }, (_, i) => "C" + (i + 1)), unidad: "%", series: [{ n: "Tasa real", d: Array(40).fill(R.DR), color: col("--rt-baja") }, { n: "Línea para patrimonio cero", d: lin, color: col("--rt-baja"), punteada: true },
        { n: NM.plan, d: R.caminos.plan.c, color: col("--rt-rep") }, { n: NM.fade_holt, d: R.caminos.fade_holt.c, color: col("--rt-norep") }, { n: NM.igual, d: R.caminos.igual.c, color: col("--rt-gris") }] });
      g3.parentElement.prepend(UI.seg(Object.entries(NM), esc_, v => { esc_ = v; dibV(); })); dibV();
      root.append(card("Escenarios y línea", "", tabla([{ t: "Escenario", k: "n" }, { t: "CFROI C1", k: "c1", fmt: pct }, { t: "CFROI C5", k: "c5", fmt: pct }, { t: "Existentes", k: "ex", fmt: m }, { t: "Futuras", k: "fu", fmt: m, signo: 1 },
        { t: "Firma", k: "fi", fmt: m }, { t: "Deuda", k: "de", fmt: m }, { t: "Patrimonio", k: "eq", fmt: m, signo: 1 }, { t: "Con subsidio", k: "es", fmt: m, signo: 1 }, { t: "% Future", k: "pf", fmt: x => pct(x, 0) }],
        Object.keys(NM).map(k => { const r = R.res[k], s = R.subsidio[k === "fade_holt" ? "igual" : k]; return { n: NM[k], c1: R.caminos[k].c[0], c5: R.caminos[k].c[4], ex: r.pv_ex, fu: r.pv_fut, fi: r.firma, de: r.deuda, eq: r.equity, es: r.equity + s, pf: r.pct_future }; }))));
      const L = R.linea;
      root.append(fila(card("Fijar la línea", "CFROI al año 5 que hace falta (recta desde el actual y después fade HOLT, crecimiento real de largo plazo)", tabla([{ t: "Objetivo", k: "n" }, { t: "Deuda nominal", k: "a", fmt: pct }, { t: "Con subsidio", k: "b", fmt: pct }],
          [{ n: "Patrimonio cero", a: L.cero, b: L.cero_sub }, { n: "Patrimonio contable (USD 12,5 M)", a: L.libros, b: L.libros_sub }, { n: "Lo que logra el plan", a: R.caminos.plan.c[4], b: R.caminos.plan.c[4] }])),
        card("Sensibilidad a la tasa", "Patrimonio (M USD, deuda nominal) y C5 necesario para patrimonio cero", tabla([{ t: "Tasa real", k: "tasa", fmt: x => pct(x) }, { t: NM.igual, k: "igual", fmt: m, signo: 1 }, { t: NM.plan, k: "plan", fmt: m, signo: 1 }, { t: "C5 para cero", k: "linea_cero", fmt: pct }], R.sens))));
      const sg = R.sostenible[R.sostenible.length - 1];
      root.append(card("Crecimiento sostenible y método", "", `<p>Crecimiento sostenible ${EJN(sg.ej)}: g = (P − R + ΔD) / [A − (P − R + ΔD)] con P = flujo bruto − intereses = ${m2(sg.P)}, R = retiros normales = ${m2(sg.R)}, ΔD = (D/E) × (P − R) = ${m2(sg.dD)} → <b>${pct(sg.g)}</b> contra un crecimiento real de ${pct(sg.g_real)}.</p><pre class="t2" style="white-space:pre-wrap;font-size:12px">${esc(R.metodo)}</pre>`));
      root.append(pieBase(R.base));
    } });

  // ======================================================================= APV
  UI.vista({ id: "valuacion-apv", grupo: "Análisis", modulo: "valuacion", titulo: "Valor presente ajustado (APV)", icono: "grafico", filtros: [],
    sub: "Qué vale la operación sola y qué agregan o quitan el fisco, el proveedor y el riesgo de crisis, con estructura de capital cambiante",
    render: async root => {
      const A = await api("/api/valuacion/apv?" + qs(PA));
      const I = A.res.igual, P = A.res.plan;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Ku (costo del negocio)", v: pct(A.ku), s: `sin iliquidez; plataforma ${pct(A.ku_plataforma)} · Kd ${pct(A.kd)}` },
        { l: "Patrimonio · sigue igual", v: m(I.E) + " M", s: `por flujos; como opción (Merton) ${m2(I.E_opcion)} M; después de iliquidez ${m2(I.E_liq)} M`, tono: "neg" },
        { l: "Patrimonio · plan", v: m(P.E) + " M", s: `después del descuento por iliquidez (${pct(P.dlom, 0)}) ${m(P.E_liq)} M`, tono: P.E > 0 ? "" : "neg" },
        { l: "Dependencia del proveedor", v: pct(I.dependencia_proveedor, 0), s: `parte del valor que es subsidio de tasa; con el plan ${pct(P.dependencia_proveedor, 0)}`, tono: "neg" }]));
      root.append(card("Parámetros", "Vacío = valor de fábrica (los de «Cuánto vale»). Porcentajes en tanto por uno.", formulario([["rf", "Tasa libre de riesgo", "0.042", 0.001, ayudaPct], ["erp", "Prima de mercado", "0.042", 0.001, ayudaPct],
        ["embi", "Riesgo país (EMBI)", "0.0652", 0.001, ayudaPct], ["tamano", "Prima por tamaño", "0.03", 0.005, ayudaPct], ["g_ventas", "Crecimiento de ventas (USD)", "0.03", 0.005, ayudaPct],
        ["g_term", "Crecimiento a perpetuidad", "0.03", 0.005, ayudaPct], ["nonop", "No operativos (M USD)", "6.5", 0.5, "Caja y otros"], ["plan_margen_final", "Plan: margen después de impuestos", "0.0371", 0.001, ""],
        ["plan_capital_final", "Plan: capital / ventas", "0.3135", 0.005, ""], ["plan_prov", "Plan: proveedores / capital", "0.75", 0.01, ""]], PA, () => UI.rutear())));
      const g1 = grafDiv(), g2 = grafDiv(); g1.style.height = g2.style.height = "340px";
      const pasos = (r, nom) => [{ n: "Operación sin deuda (Vu)", v: M(r.Vu), total: true, nota: `FCFF 5 años ${m2(r.pv_fcff)} + perpetuidad por generadores de valor ${m2(r.pv_tv)}` },
        { n: "Escudo fiscal", v: M(r.TS), nota: "35 % × mín(intereses; EBIT), descontado a ψ: a Ku si no hay cobertura, a Kd si la hay" },
        { n: "Subsidio del proveedor", v: M(r.SUB), nota: "(Kd − tasa del proveedor) × (1 − 35 %) × deuda, a Kd" }, { n: "Dificultades financieras", v: M(-r.CFD), nota: "Σ supervivencia × probabilidad × 25 % del valor, a Ku" },
        { n: "APV", v: M(r.APV), total: true }, { n: "No operativos", v: M(r.nonop) }, { n: "Deuda", v: M(-r.D0) }, { n: "Patrimonio", v: M(r.E), total: true }];
      root.append(fila(card("Sigue igual", "M USD", g1), card("Plan «Quince campañas»", "M USD", g2)));
      G.cascada(g1, pasos(I), { unidad: "M" }); G.cascada(g2, pasos(P), { unidad: "M" });
      const g3 = grafDiv(), g4 = grafDiv();
      root.append(fila(card("Resultado operativo contra intereses", "M USD por año. Si no cubre los intereses, una parte del escudo fiscal no existe.", g3), card("Probabilidad anual de dificultades", "Máximo entre el Z'' de Altman y la de liquidez de «La prueba de estrés»", g4)));
      const yrs = I.yrs.map(y => "Año " + y.t);
      G.barras(g3, { cats: yrs, unidad: "M", series: [{ n: "EBIT · igual", d: I.yrs.map(y => M(y.EBIT)), color: col("--rt-gris") }, { n: "EBIT · plan", d: P.yrs.map(y => M(y.EBIT)), color: col("--rt-rep") }], ref: { n: "Intereses · igual", d: I.yrs.map(y => M(y.Int)) } });
      G.lineas(g4, { x: yrs, unidad: "%", series: [{ n: "Sigue igual", d: I.yrs.map(y => y.PD), color: col("--rt-baja") }, { n: "Plan", d: P.yrs.map(y => y.PD), color: col("--rt-rep") }] });
      const cols = [{ t: "Año", k: "t" }, { t: "Ventas", k: "S", fmt: m }, { t: "NOPAT", k: "NOP", fmt: m2 }, { t: "Capital", k: "K", fmt: m }, { t: "FCFF", k: "FCFF", fmt: m2, signo: 1 }, { t: "Proveedores", k: "Dp", fmt: m },
        { t: "Intereses", k: "Int", fmt: m2 }, { t: "EBIT", k: "EBIT", fmt: m2 }, { t: "Cobertura", k: "cov", fmt: x => f.N(x, 2) }, { t: "Escudo", k: "TS", fmt: m2 }, { t: "ψ", k: "psi", fmt: pct }, { t: "Subsidio", k: "SUB", fmt: m2 },
        { t: "Z''", k: "Z", fmt: x => f.N(x, 2) }, { t: "PD", k: "PD", fmt: pct }, { t: "ROIC", k: "roic", fmt: pct }];
      root.append(fila(card("Sigue igual · año por año", "M USD nominales", tabla(cols, I.yrs)), card("Plan · año por año", "M USD nominales", tabla(cols, P.yrs))));
      const sc = A.sens.map(s => ({ ku: s.ku, ...Object.fromEntries(Object.entries(s).filter(([k]) => k !== "ku").flatMap(([g, v]) => [["i" + g, v.igual], ["p" + g, v.plan]])) }));
      const gs = Object.keys(A.sens[0]).filter(k => k !== "ku");
      root.append(card("Sensibilidad", "Patrimonio por flujos (M USD) según Ku y crecimiento a perpetuidad", tabla([{ t: "Ku", k: "ku", fmt: x => pct(x) }, ...gs.map(g => ({ t: "Igual g " + pct(+g, 0), k: "i" + g, fmt: m, signo: 1 })), ...gs.map(g => ({ t: "Plan g " + pct(+g, 0), k: "p" + g, fmt: m, signo: 1 }))], sc)));
      root.append(card("Cómo se mide", "", `<pre class="t2" style="white-space:pre-wrap;font-size:12px">${esc(A.metodo)}</pre><p class="t2">Ku = Rf + βu × (1 − R²) × ERP + EMBI × 1,52 + tamaño (la prima de iliquidez de la plataforma va al descuento final). Kd = Rf + EMBI + 3 %. Descuento por falta de liquidez de Finnerty con volatilidad del patrimonio acotada a 120 % y ${A.params.anios_venta} años para vender.</p>`));
      root.append(pieBase({ ...A.base, ej: A.base.ej }));
    } });
})();
