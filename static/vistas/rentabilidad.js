/* Rentabilidad sobre el capital: ROIC repetible y no repetible contra el costo de capital de cada año, EVA, la cascada del año
   con cada escalón abierto en sus cuentas y asientos, y el estado de resultados con el costo contable reemplazado por el kardex. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, toast, col } = UI;
  const M = x => x == null ? null : x * 1e6, usd = x => f.usd(x), pct = x => x == null ? "–" : f.P(x, 1), n0 = x => f.N(x, 0);
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const EJN = e => "EJ" + String(e).slice(2);
  let S = null, EJ = null, KX = null;

  function ventana() {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); };
    const k = e => { if (e.key === "Escape") cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    return velo.querySelector(".dr-cuerpo");
  }

  async function asientos(ej, cta, nombre, saldo) {
    const w = ventana(); w.innerHTML = '<div class="cargando">Leyendo los asientos en la base…</div>';
    try {
      const a = await api(`/api/rentabilidad/asientos?ej=${ej}&cuenta=${cta}${saldo ? "&saldo=1" : ""}`);
      w.innerHTML = `<h3 style="margin:0 40px 6px 0">${esc(cta)} · ${esc(nombre)} · ${EJN(ej)}</h3><p class="t2">${a.n} renglones${a.limite ? " (los 1.500 más grandes)" : ""} · ${usd(a.total_usd)}. ${esc(a.aviso || "")} Tocá un renglón para ver el asiento completo, su comprobante de origen y quién lo cargó.</p>`;
      w.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Asiento", k: "nro" }, { t: "Cuenta", k: "cuenta", x: 1 }, { t: "Concepto", k: "concepto", x: 1 }, { t: "Proveedor / cliente", k: "contraparte", x: 1 },
        { t: "USD", k: "usd", fmt: n0, signo: 1 }, { t: "Pesos", k: "ars", fmt: n0, signo: 1 }, { t: "TC", k: "tc", fmt: x => f.N(x, 2) }, { t: "Usuario", k: "usuario" }], a.filas, { alto: 560, clic: y => UI.drill.ficha("asiento", y.idasiento) }));
    } catch (e) { w.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
  }

  async function cuentas(ej, concepto, intro) {
    const v = ventana(); v.innerHTML = '<div class="cargando">Leyendo las cuentas en la base (20 a 30 segundos)…</div>';
    try {
      const r = await api(`/api/rentabilidad/cuentas?ej=${ej}&concepto=${concepto}`);
      v.innerHTML = `<h3 style="margin:0 40px 6px 0">${esc(r.titulo)} · ${EJN(ej)} · ${usd(r.total_usd)}</h3>${intro ? `<p>${intro}</p>` : ""}<p class="t2">${esc(r.aviso)} ${r.filas.length} cuentas. Tocá una cuenta para ver sus asientos.</p>`;
      const top = r.filas.slice(0, 16); const g = grafDiv(); v.append(g);
      G.barras(g, { cats: top.map(x => x.cuenta), horizontal: true, unidad: "M", series: [{ n: "USD", d: top.map(x => x.usd) }], alClic: i => asientos(ej, top[i].cta, top[i].cuenta, r.saldo), extra: { grid: { left: 260 } } });
      g.style.height = Math.max(240, 24 * top.length + 50) + "px";
      v.append(tabla([{ t: "Cuenta", k: "cta" }, { t: "Descripción", k: "cuenta", x: 1 }, { t: "USD", k: "usd", fmt: n0, signo: 1 }, { t: "Pesos", k: "ars", fmt: n0, signo: 1 }, ...(r.saldo ? [] : [{ t: "Renglones", k: "n", fmt: n0 }])],
        r.filas, { alto: 420, clic: x => asientos(ej, x.cta, x.cuenta, r.saldo), barras: ["usd"] }));
    } catch (e) { v.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
  }

  function explicar(titulo, html) { const v = ventana(); v.innerHTML = `<h3 style="margin:0 40px 8px 0">${esc(titulo)}</h3>${html}`; return v; }

  // qué abre cada escalón de la cascada
  function abrirPaso(x, p) {
    const n = p.n, e = x.ej, r = x.rentas || {};
    if (/^Margen de insumos/.test(n)) {
      const v = explicar(n + " · " + EJN(e), `<p>Ventas de insumos ${usd(M(x.ventas_insumos))} − costo contable ${usd(M(x.costo_insumos))} = ${usd(M(x.ventas_insumos - x.costo_insumos))}, menos la ganancia por tenencia de stock (${usd(M(r.tenencia))}) que va a lo no repetible: queda el margen a costo de reposición.</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn chico pri" data-a="kx">Abrir el costo por kardex de ${EJN(e)} (producto por producto)</button><button class="btn chico" data-a="v">Cuentas de ventas</button><button class="btn chico" data-a="c">Cuentas de costo contable</button></div>`);
      v.querySelector('[data-a="kx"]').onclick = () => { try { sessionStorage.setItem("costo.ej", e); } catch (_) {} location.hash = "#/costo-kardex"; document.querySelectorAll(".dr-velo").forEach(d => d.remove()); };
      v.querySelector('[data-a="v"]').onclick = () => cuentas(e, "ventas_insumos");
      v.querySelector('[data-a="c"]').onclick = () => cuentas(e, "costo_insumos");
      return;
    }
    if (/^Margen de granos/.test(n)) return cuentas(e, "granos", "Ventas de granos en consignación, servicios y comisión, menos el costo de lo liquidado al productor y los egresos propios (fletes, secada, personal).");
    if (/^Servicios/.test(n)) return cuentas(e, "servicios_y_bonif", "Bonificaciones de proveedores, recuperos de fletes y manipuleos, servicios DESAT, agricultura de precisión y semillero.");
    if (/^Estructura/.test(n)) return cuentas(e, "estructura", `En la cascada la estructura va a dólar real de EJ26 (tipo de cambio real del año ${x.tcr ? f.N(x.tcr, 2) : "–"}); las cuentas muestran el gasto del año en dólares de cada renglón. Incluye la provisión de impuesto a las ganancias corporativo (cuenta 510604000003), que debería salir de la estructura.`);
    if (/^Interés implícito/.test(n)) return explicar(n, `<p>No es resultado del negocio: es una reclasificación. El crédito de proveedores con costo (${usd(M(x.Dprov))} promedio) se trata como deuda, así que su interés implícito (tasa ${pct(x.i_prov)}) sale del costo de mercadería y la deuda entra al capital y al costo de capital. El beneficio real de financiarse con proveedores es el <b>subsidio</b> (${usd(M(x.subsidio))}), que aparece después en el EVA.</p>`);
    if (/^(Tenencia|Remedición|Intereses|Licuación)/.test(n)) {
      const t = { "Tenencia de stock": "Diferencia entre el costo contable y el costo de reposición de lo vendido: ganancia (o pérdida) por haber comprado antes de una suba.", "Remedición en pesos": "Resultado de los saldos en pesos (clientes, proveedores, bancos) cuando se devalúa: diferencias de cambio.", "Intereses en pesos": "Intereses cobrados y pagados en pesos por encima o debajo de la devaluación.", "Licuación de estructura": "Gastos en pesos que en dólares bajan cuando el tipo de cambio real sube: estructura × (TCR del año ÷ TCR de EJ26 − 1)." };
      const v = explicar(n + " · " + EJN(e), `<p>${t[n] || ""}</p><p class="t2">Es una renta del contexto, no se puede planificar. Sus bases contables son los resultados financieros y por tenencia.</p><button class="btn chico pri">Ver las cuentas financieras y de tenencia</button>`);
      v.querySelector("button").onclick = () => cuentas(e, "financieros"); return;
    }
    if (/^Costo del capital/.test(n)) {
      const v = explicar(`Costo del capital · ${EJN(e)}`, `<p>Capital invertido ${usd(M(x.K))} × WACC ${pct(x.wacc)} = ${usd(M(x.cargo))}.</p>
        <table class="t"><tbody><tr><td>Tasa libre de riesgo (EE.UU.)</td><td>${pct(x.rf)}</td></tr><tr><td>Prima de mercado</td><td>${pct(x.erp)}</td></tr><tr><td>Riesgo país</td><td>${n0(x.embi * 1e4)} pb</td></tr>
        <tr><td>Costo del negocio sin deuda (ku)</td><td>${pct(x.ku)}</td></tr><tr><td>Costo de la deuda de mercado (kd)</td><td>${pct(x.kd)}</td></tr><tr><td>Peso proveedores / bancos / patrimonio</td><td>${pct(x.w_prov)} / ${pct(x.w_banco)} / ${pct(x.w_eq)}</td></tr>
        <tr><td>WACC</td><td><b>${pct(x.wacc)}</b></td></tr><tr><td>Costo neto del subsidio de proveedores</td><td>${pct(x.costo_neto)}</td></tr></tbody></table>
        <p class="t2">Tasa libre de riesgo y prima de mercado: estimaciones a confirmar con las series oficiales. Abrí cada componente del capital:</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap">${["deudores", "inventario", "bienes_uso", "proveedores", "deuda_bancaria"].map(k => `<button class="btn chico" data-k="${k}">${{ deudores: "Clientes", inventario: "Inventario", bienes_uso: "Bienes de uso", proveedores: "Proveedores", deuda_bancaria: "Bancos" }[k]} ${usd(M(x[k]))}</button>`).join("")}</div>`);
      v.querySelectorAll("button[data-k]").forEach(b => b.onclick = () => cuentas(e, b.dataset.k)); return;
    }
    if (/^Subsidio/.test(n)) return explicar(n, `<p>(kd ${pct(x.kd)} − tasa del proveedor ${pct(x.i_prov)}) × (1 − 35 %) × deuda con proveedores ${usd(M(x.Dprov))} = <b>${usd(M(x.subsidio))}</b>. Es lo que DESAB se ahorra por financiarse con proveedores a 6–7 % cuando el mercado le cobraría ${pct(x.kd)}.</p>`);
    toast("Este escalón es un cálculo (impuesto o subtotal).");
  }

  function pasos(x) {
    const r = x.rep_musd, nr = x.norep_musd, k = Object.keys(r), kn = Object.keys(nr);
    const P = [{ n: "Margen de insumos a reposición", v: r[k[0]] }, { n: "Margen de granos", v: r[k[1]] }, { n: "Servicios y bonificaciones", v: r[k[2]] }, { n: "Estructura (dólar real)", v: r[k[3]] },
      { n: "Interés implícito de proveedores (reclasificado)", v: r[k[4]] }, { n: "Tenencia de stock", v: nr[kn[0]] }, { n: "Remedición en pesos", v: nr[kn[1]] }, { n: "Intereses en pesos", v: nr[kn[2]] }, { n: "Licuación de estructura", v: nr[kn[3]] }]
      .filter(p => p.v != null && Math.abs(p.v) > 0.0005);
    const pre = P.reduce((a, p) => a + p.v, 0);
    return [...P.map(p => ({ ...p, v: M(p.v), nota: "Tocá para abrir de dónde sale" })), { n: "Resultado antes de impuestos", v: M(pre), total: true }, { n: "Impuesto (35 %)", v: M(-pre * 0.35) },
      { n: "NOPAT", v: M(x.nopat), total: true }, { n: "Costo del capital", v: M(-x.cargo), nota: "Tocá para ver el WACC y el capital" }, { n: "Subsidio de proveedores", v: M(x.subsidio) }, { n: "EVA", v: M(x.eva), total: true }];
  }

  UI.vista({ id: "rentabilidad", grupo: "Análisis", modulo: "rentabilidad", titulo: "ROIC repetible y no repetible", sub: "Cuánto rinde el negocio por sí solo sobre el capital, contra el costo de capital de cada año, con apertura hasta cada asiento", icono: "grafico", filtros: [],
    render: async root => {
      S = S || await api("/api/rentabilidad/serie");
      const F = S.filas.filter(x => x.ej >= 2013);
      EJ = EJ || F[F.length - 1].ej;
      const x = F.find(y => y.ej === EJ) || F[F.length - 1];
      const tot = (k, w) => F.reduce((a, y) => a + (y[k] || 0) * (w ? y.K : 1), 0);
      const sK = tot("K");
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "ROIC repetible EJ13–26", v: pct(tot("roic_rep", 1) / sK), s: "promedio ponderado por capital", tono: "neg" },
        { l: "Costo de capital neto", v: pct(F.reduce((a, y) => a + (y.costo_neto || 0) * y.K, 0) / sK), s: "WACC del año menos el subsidio de proveedores" },
        { l: "ROIC total (con rentas macro)", v: pct(tot("roic", 1) / sK), s: `no repetible ${pct(tot("roic_norep", 1) / sK)}` },
        { l: "EVA acumulado", v: usd(M(tot("eva"))), s: `sin las rentas macro ${usd(M(tot("eva_rep")))}`, tono: "neg" },
        { l: `ROIC ${EJN(x.ej)}`, v: pct(x.roic), s: `repetible ${pct(x.roic_rep)} · vara ${pct(x.costo_neto)}` },
        { l: `EVA ${EJN(x.ej)}`, v: usd(M(x.eva)), s: `capital ${usd(M(x.K))} · WACC ${pct(x.wacc)}` }]));
      const g1 = grafDiv(), g2 = grafDiv();
      const cats = F.map(y => EJN(y.ej));
      root.append(fila(card("ROIC por año: repetible y no repetible contra la vara", "Después de impuestos sobre el capital invertido. La línea es el costo de capital del año neto del subsidio de proveedores. Tocá un año para abrirlo.", g1),
        card("EVA por año", "M USD. Gris: lo que dejó sin las rentas macro.", g2)));
      G.barras(g1, { cats, unidad: "%", apilado: true, series: [{ n: "Repetible", d: F.map(y => y.roic_rep), color: col("--rt-rep") }, { n: "No repetible (macro)", d: F.map(y => y.roic_norep), color: col("--rt-norep") }],
        ref: { n: "Costo de capital neto", d: F.map(y => y.costo_neto), color: col("--rt-vara"), brecha: ["Crea valor (ROIC total − vara)", "Destruye valor (ROIC total − vara)"] },
        alClic: i => { EJ = F[i].ej; UI.rutear(); } });
      G.barras(g2, { cats, unidad: "M", series: [{ n: "EVA", d: F.map(y => M(y.eva)), color: col("--rt-rep") }, { n: "EVA sin rentas macro", d: F.map(y => M(y.eva_rep)), color: col("--rt-gris") }], alClic: i => { EJ = F[i].ej; UI.rutear(); } });

      // de qué está hecho el ROIC: los nueve componentes, año por año
      const COMP = [
        { k: "Margen insumos a reposición", n: "Margen de insumos a reposición", g: "rep", c: "#2f6db5",
          q: "Venta de agroquímicos, semillas y fertilizantes menos lo que cuesta reponer esa mercadería hoy (el costo de reposición del ERP en dólares). No incluye lo ganado por haber comprado más barato: eso va en Tenencia.",
          m: "Precio de lista, descuentos, mix de productos y que el plazo se cobre en el precio.",
          l: "Es el motor del negocio, pero se achicó: el margen a reposición bajó de 10–11 % a 8–9 % desde EJ24." },
        { k: "Margen granos", n: "Margen de granos", g: "rep", c: "#5ba3c9",
          q: "Venta de granos menos su costo: lo que dejan el acopio y el canje.",
          m: "El diferencial por tonelada y el volumen. Desde EJ17 casi todo se liquida en consignación.",
          l: "Casi cero en toda la historia: en EJ26 se movieron 136 mil toneladas y dejaron 0,34 M. La palanca del plan es cobrar 6 USD/t." },
        { k: "Servicios y bonificaciones", n: "Servicios y bonificaciones", g: "rep", c: "#1f9e74",
          q: "Recuperos de servicios cobrados a clientes (fletes, aplicaciones y otros) y bonificaciones de proveedores por cumplir objetivos de compra.",
          m: "Cumplir las metas con Corteva y los demás proveedores, y negociar el pronto pago.",
          l: "Pesa tanto como el margen de insumos: buena parte de lo que gana DESAB depende de que los proveedores bonifiquen." },
        { k: "Estructura (TC real de EJ26)", n: "Estructura (a dólar real de EJ26)", g: "rep", c: "#64748b",
          q: "Sueldos y gastos generales llevados al dólar real de EJ26: así un año con el dólar alto no parece más barato de lo que fue. Esa diferencia va en Licuación.",
          m: "Dotación, sueldos, alquileres y gastos. Se pagan en pesos.",
          l: "Es el componente que se come a los demás: −17,2 M en EJ26. Por eso el plan le pone un tope del 11 % de la venta." },
        { k: "Financiación de proveedores", n: "Financiación de proveedores", g: "rep", c: "#5b6fb8",
          q: "El interés que cobran los proveedores dentro del precio a plazo, medido plan por plan en el ERP (financiamiento/medir.py: los planes Z financiados de Corteva, la cuenta corriente y el canje de los demás; Z42 y la cuenta corriente de Corteva a 0 %). Se saca del costo de la mercadería porque esa deuda se trata como capital con costo: se paga en el WACC, no en el margen.",
          m: "Cuánto se compra a plazo y a qué tasa.",
          l: "No es una ganancia del negocio: es un reordenamiento para no contar dos veces el costo de financiarse con proveedores." },
        { k: "Tenencia de stock", n: "Tenencia de stock", g: "norep", c: "#e0a040",
          q: "Lo que se gana o se pierde por tener stock cuando cambia su precio: la diferencia entre el margen contable y el margen a reposición.",
          m: "Los precios internacionales y la devaluación, que cambian el valor de lo que ya está en el depósito.",
          l: "Grande en los años de salto cambiario (EJ16 y EJ18) y chica el resto. No se puede planificar." },
        { k: "Remedición en pesos", n: "Remedición en pesos", g: "norep", c: "#d1603d",
          q: "El efecto del tipo de cambio sobre los créditos y las deudas en pesos, medido en dólares (el equivalente del ajuste por inflación).",
          m: "La devaluación y la posición neta en pesos: con más créditos que deudas en pesos, una devaluación hace perder.",
          l: "Muy volátil: le restó mucho a EJ16 y EJ18, y le sumó a EJ24." },
        { k: "Intereses en pesos", n: "Intereses en pesos", g: "norep", c: "#d4b11f",
          q: "Intereses cobrados a clientes por financiarlos en pesos, netos del costo financiero comercial en pesos.",
          m: "La tasa real en pesos: cuando la tasa le gana a la devaluación, financiar en pesos deja ganancia.",
          l: "Positivo casi todos los años, pero depende de la macro, no de la eficiencia del negocio." },
        { k: "Licuación de estructura", n: "Licuación de estructura", g: "norep", c: "#b0558f",
          q: "Cuánto se abarató la estructura en dólares porque el dólar real estaba más alto que en EJ26: los sueldos y gastos se pagan en pesos.",
          m: "El tipo de cambio real. Se mide desde EJ17, porque el IPC anterior no es confiable.",
          l: "La mayor renta de la historia: 23,1 M entre EJ19 y EJ26. En EJ26 es cero por definición, porque es el año de referencia." }];
      const vpp = (y, c) => (c.g === "rep" ? y.rep_pp : y.norep_pp)[c.k] ?? 0;
      const vmu = (y, c) => M((c.g === "rep" ? y.rep_musd : y.norep_musd)[c.k] ?? 0);
      const g8 = grafDiv(), g9 = grafDiv();
      g8.style.height = "460px"; g9.style.height = "470px";
      let modo = "pp";
      const conm = el(`<div class="seg" style="margin-bottom:8px"><button data-v="pp" class="on">Puntos de ROIC</button><button data-v="mu">M USD antes de impuestos</button></div>`);
      const cuerpo8 = el("<div></div>"); cuerpo8.append(conm, g8);
      root.append(card("De qué está hecho el ROIC, año por año", "Cada componente apilado: arriba lo que suma, abajo lo que resta. Azules y verdes, lo repetible (depende de DESAB); cálidos, lo no repetible (lo puso la macro). La línea es el ROIC total y la punteada, la vara. Pasá el mouse por un año para verlo abierto; tocá un componente en la leyenda para sacarlo.", cuerpo8));
      const dibujar8 = () => {
        const pp = modo === "pp", fv = pp ? (v => f.N(v * 100, 1) + " pp") : (v => f.M(v, 2) + " M"), val = pp ? vpp : vmu;
        const ser = COMP.map(c => ({ name: c.n, type: "bar", stack: "r", stackStrategy: "samesign", barMaxWidth: 34, data: F.map(y => val(y, c)),
          itemStyle: { color: c.c, borderRadius: 2, borderColor: col("--surface"), borderWidth: .6 }, emphasis: { focus: "series" } }));
        ser.push({ name: pp ? "ROIC total" : "Resultado operativo", type: "line", z: 5, data: F.map(y => pp ? y.roic : COMP.reduce((a, c) => a + vmu(y, c), 0)), symbol: "circle", symbolSize: 9,
          lineStyle: { width: 2.5, color: col("--text") }, itemStyle: { color: col("--text"), borderColor: col("--surface"), borderWidth: 2 } });
        if (pp) ser.push({ name: "Costo de capital neto", type: "line", z: 4, data: F.map(y => y.costo_neto), symbol: "none", lineStyle: { width: 2, type: "dashed", color: col("--rt-baja") }, itemStyle: { color: col("--rt-baja") } });
        const punto = c => `<i style="display:inline-block;width:9px;height:9px;border-radius:3px;background:${c};margin-right:6px"></i>`;
        const o = G.merge(G.base(), {
          legend: { top: 0, bottom: "auto", type: "plain" }, grid: { top: 74, bottom: 28, left: 56, right: 14 },
          tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: ps => { const j = ps[0].dataIndex, y = F[j];
            let h = `<b>${EJN(y.ej)}</b>`;
            for (const [g, t] of [["rep", "Repetible"], ["norep", "No repetible (macro)"]]) {
              const cs = COMP.filter(c => c.g === g), st = cs.reduce((a, c) => a + val(y, c), 0);
              h += `<div style="margin-top:6px;color:${col("--text-2")};font-weight:650">${t}: ${fv(st)}</div>` +
                cs.map(c => `<div style="display:flex;justify-content:space-between;gap:14px"><span>${punto(c.c)}${esc(c.n)}</span><span style="font-variant-numeric:tabular-nums">${fv(val(y, c))}</span></div>`).join(""); }
            const tot = COMP.reduce((a, c) => a + val(y, c), 0);
            h += `<div style="display:flex;justify-content:space-between;gap:14px;font-weight:700;border-top:1px solid ${col("--line")};margin-top:4px;padding-top:4px"><span>${pp ? "ROIC total" : "Resultado operativo"}</span><span>${fv(tot)}</span></div>`;
            if (pp && y.costo_neto != null) { const b = y.roic - y.costo_neto;
              h += `<div style="color:${b >= 0 ? col("--pos") : col("--neg")};margin-top:3px">${b >= 0 ? "Crea" : "Destruye"} valor: ${f.N(b * 100, 1)} pp contra la vara de ${f.P(y.costo_neto, 1)}</div>`; }
            return h; } },
          xAxis: { type: "category", data: cats }, yAxis: { type: "value", axisLabel: { formatter: pp ? (v => f.N(v * 100, 0) + " pp") : (v => f.M(v, 0)) } }, series: ser });
        const ch = G.montar(g8, o);
        if (ch) { ch.off("click"); ch.on("click", q => { EJ = F[q.dataIndex].ej; UI.rutear(); }); }
      };
      conm.querySelectorAll("button").forEach(b => b.onclick = () => { modo = b.dataset.v; conm.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b)); dibujar8(); });
      dibujar8();

      // mapa de calor: cada componente contra cada año
      const filasH = [...COMP.map(c => ({ n: c.n, v: y => vpp(y, c) })), { n: "ROIC repetible", v: y => y.roic_rep, t: 1 }, { n: "ROIC no repetible", v: y => y.roic_norep, t: 1 },
        { n: "ROIC total", v: y => y.roic, t: 1 }, { n: "ROIC − vara", v: y => y.costo_neto == null ? null : y.roic - y.costo_neto, t: 1 }];
      const datH = []; filasH.forEach((r, i) => F.forEach((y, j) => { const v = r.v(y); const z = v == null ? null : +(v * 100).toFixed(1); datH.push({ value: [j, i, z], label: { color: z != null && Math.abs(z) >= 12 ? "#fff" : col("--text") } }); }));
      root.append(card("Cada componente a lo largo de la historia", "Puntos de ROIC después de impuestos. Verde suma, rojo resta; cuanto más intenso, más pesa. Las últimas cuatro filas son los totales. Tocá una celda para abrir ese año.", g9));
      const oH = G.merge(G.base(), {
        tooltip: { trigger: "item", formatter: q => `<b>${esc(filasH[q.value[1]].n)}</b> · ${EJN(F[q.value[0]].ej)}<br>${q.value[2] == null ? "sin dato" : f.N(q.value[2], 1) + " pp"}` },
        grid: { top: 26, bottom: 56, left: 220, right: 14 },
        xAxis: { type: "category", data: cats, position: "top", axisLine: { show: false }, splitArea: { show: false } },
        yAxis: { type: "category", data: filasH.map(r => r.n), inverse: true, axisLabel: { color: col("--text"), fontSize: 11.5, formatter: (v, i) => filasH[i].t ? `{b|${v}}` : v, rich: { b: { fontWeight: 700, color: col("--text") } } }, splitLine: { show: false } },
        visualMap: { min: -20, max: 20, calculable: false, orient: "horizontal", left: "center", bottom: 0, itemWidth: 12, itemHeight: 220, text: ["suma 20 pp o más", "resta 20 pp o más"],
          textStyle: { color: col("--text-2"), fontSize: 11 }, inRange: { color: [col("--rt-baja"), col("--surface-2"), col("--rt-sube")] } },
        series: [{ type: "heatmap", data: datH, label: { show: true, fontSize: 10.5, color: col("--text"), formatter: q => q.value[2] == null ? "" : f.N(q.value[2], 1) },
          itemStyle: { borderColor: col("--surface"), borderWidth: 2, borderRadius: 4 }, emphasis: { itemStyle: { borderColor: col("--text"), borderWidth: 1.5 } } }] });
      const chH = G.montar(g9, oH);
      if (chH) { chH.off("click"); chH.on("click", q => { EJ = F[q.value[0]].ej; UI.rutear(); }); }

      // en qué consiste cada componente, con su historia en miniatura
      const sK2 = F.reduce((a, y) => a + y.K, 0), ult = F[F.length - 1];
      const mini = c => { const vs = F.map(y => vpp(y, c)), mx = Math.max(...vs.map(Math.abs), 0.01), w = 12, h = 46, z = h / 2;
        return `<svg viewBox="0 0 ${vs.length * w} ${h}" width="100%" height="${h}" preserveAspectRatio="none" aria-hidden="true"><line x1="0" x2="${vs.length * w}" y1="${z}" y2="${z}" stroke="${col("--line-2")}" stroke-width="1"/>` +
          vs.map((v, i) => { const bh = Math.max(1, Math.abs(v) / mx * (z - 2)); return `<rect x="${i * w + 2}" y="${v >= 0 ? z - bh : z}" width="${w - 4}" height="${bh}" rx="1.5" fill="${c.c}" opacity="${i === vs.length - 1 ? 1 : .7}"><title>${EJN(F[i].ej)}: ${f.N(v * 100, 1)} pp</title></rect>`; }).join("") + "</svg>"; };
      const tarj = COMP.map(c => { const prom = F.reduce((a, y) => a + vpp(y, c) * y.K, 0) / sK2;
        const vs = F.map(y => vpp(y, c)), imx = vs.indexOf(Math.max(...vs)), imn = vs.indexOf(Math.min(...vs));
        return `<div style="border:1px solid ${col("--line")};border-top:4px solid ${c.c};border-radius:12px;padding:12px 14px;background:${col("--surface")};display:grid;gap:6px;align-content:start">
          <div style="display:flex;justify-content:space-between;gap:8px;align-items:baseline"><b style="font-size:14px">${esc(c.n)}</b><span class="chip ${c.g === "rep" ? "ok" : "av"}" style="white-space:nowrap">${c.g === "rep" ? "Repetible" : "No repetible"}</span></div>
          <div style="display:flex;gap:16px;font-variant-numeric:tabular-nums"><div><div class="mut" style="font-size:11px">Promedio EJ13–26</div><b style="font-size:18px">${f.N(prom * 100, 1)} pp</b></div><div><div class="mut" style="font-size:11px">${EJN(ult.ej)}</div><b style="font-size:18px">${f.N(vpp(ult, c) * 100, 1)} pp</b> <span class="mut" style="font-size:12px">${f.M(vmu(ult, c), 2)} M</span></div></div>
          ${mini(c)}<div class="mut" style="font-size:11px;margin-top:-4px">Mejor año ${EJN(F[imx].ej)} (${f.N(vs[imx] * 100, 1)} pp) · peor ${EJN(F[imn].ej)} (${f.N(vs[imn] * 100, 1)} pp)</div>
          <div style="font-size:13px;line-height:1.45"><b>Qué es.</b> ${esc(c.q)}</div>
          <div style="font-size:13px;line-height:1.45"><b>Qué lo mueve.</b> ${esc(c.m)}</div>
          <div style="font-size:13px;line-height:1.45;color:${col("--text-2")}"><b>En DESAB.</b> ${esc(c.l)}</div></div>`; }).join("");
      root.append(card("En qué consiste cada componente", "Repetible: lo que depende de cómo DESAB compra, vende y gasta; se puede planificar y exigir. No repetible: lo que puso la macro (devaluación, inflación, tasas); no se puede presupuestar. El ROIC repetible es la base de la tesis.",
        el(`<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:12px">${tarj}</div>`)));

      const g3 = grafDiv();
      root.append(card(`${EJN(x.ej)}: de los motores del negocio al EVA`, "M USD antes de impuestos hasta el resultado; después NOPAT, costo del capital y subsidio. Tocá un escalón para ver sus cuentas, sus asientos y, en el margen, el costo por kardex producto por producto.", g3));
      g3.style.height = "420px";
      G.cascada(g3, pasos(x), { unidad: "M", colores: { total: col("--rt-rep"), sube: col("--rt-sube"), baja: col("--rt-baja") }, alClic: (i, p) => abrirPaso(x, p), extra: { grid: { left: 70, bottom: 120 }, xAxis: { axisLabel: { rotate: 32, width: 150, overflow: "truncate" } } } });

      // estado de resultados con el costo por kardex
      const ck = el('<div class="cargando">Trayendo el costo por kardex…</div>');
      root.append(card("Si el costo de ventas se hubiera determinado por las operaciones (kardex)", "Se reemplaza el costo contable de insumos por el costo promedio ponderado del kardex; el resto del estado queda igual. ROIC y EVA se recalculan con la diferencia después de impuestos.", ck));
      try {
        KX = KX || await api("/api/costo/resumen");
        const kx = Object.fromEntries(KX.filas.map(y => [y.ej, y]));
        const T = F.filter(y => kx[y.ej] && y.ej >= 2014).map(y => { const k = kx[y.ej]; const d = (y.costo_insumos - k.costo_kardex);       // + = el kardex da menos costo
          const ebit = y.ebit, roicK = y.roic + d * (1 - S.t) / y.K, evaK = y.eva + d * (1 - S.t);
          return { n: EJN(y.ej), ej: y.ej, vi: M(y.ventas_insumos), cc: M(y.costo_insumos), ck: M(k.costo_kardex), mc: (y.ventas_insumos - y.costo_insumos) / y.ventas_insumos, mk: (y.ventas_insumos - k.costo_kardex) / y.ventas_insumos,
            ebit: M(ebit), ebitk: M(ebit + d), roic: y.roic, roick: roicK, eva: M(y.eva), evak: M(evaK), d: M(d) }; });
        ck.innerHTML = ""; ck.className = "";
        const g4 = grafDiv(); ck.append(g4);
        G.lineas(g4, { x: T.map(t => t.n), unidad: "%", series: [{ n: "ROIC con costo contable", d: T.map(t => t.roic), color: col("--rt-rep") }, { n: "ROIC con costo por kardex", d: T.map(t => t.roick), color: col("--rt-norep") }, { n: "Costo de capital neto", d: T.map(t => (F.find(y => y.ej === t.ej) || {}).costo_neto), punteada: true, color: col("--rt-vara") }] });
        ck.append(tabla([{ t: "Ejercicio", k: "n" }, { t: "Venta de insumos", k: "vi", fmt: usd }, { t: "Costo contable", k: "cc", fmt: usd }, { t: "Costo kardex", k: "ck", fmt: usd }, { t: "Margen contable", k: "mc", fmt: pct }, { t: "Margen kardex", k: "mk", fmt: pct },
          { t: "Diferencia en el resultado", k: "d", fmt: usd, signo: 1 }, { t: "EBIT contable", k: "ebit", fmt: usd, signo: 1 }, { t: "EBIT con kardex", k: "ebitk", fmt: usd, signo: 1 }, { t: "ROIC contable", k: "roic", fmt: pct }, { t: "ROIC con kardex", k: "roick", fmt: pct },
          { t: "EVA contable", k: "eva", fmt: usd, signo: 1 }, { t: "EVA con kardex", k: "evak", fmt: usd, signo: 1 }], T, { clic: t => { try { sessionStorage.setItem("costo.ej", t.ej); } catch (_) {} location.hash = "#/costo-kardex"; } }));
        const sd = T.reduce((a, t) => a + t.d, 0);
        ck.append(el(`<p class="dr-ayuda">EJ13 queda afuera: es el año de arranque del kardex (stock inicial a costo de reposición del sistema). En EJ14–26 el kardex da ${usd(Math.abs(sd))} ${sd > 0 ? "menos" : "más"} de costo que la contabilidad: la diferencia es sobre todo de timing (en qué año se reconoce el costo del stock), no de nivel. Tocá un año para abrir el costo por kardex.</p>`));
      } catch (e) { ck.innerHTML = `<div class="aviso">El costo por kardex no está disponible (${esc(e.message)}).</div>`; }

      // indicadores de valor y de solvencia, cada uno con su ayuda (concepto y fórmula)
      const TIP = {
        roic: ["ROIC", "Cuánto rinde todo el capital que usa el negocio (deudores, stock y bienes de uso), sin importar quién lo financia.", "ROIC = NOPAT ÷ capital invertido"],
        wacc: ["WACC", "La vara: lo mínimo que tiene que rendir el capital para pagar a bancos, proveedores y dueños según el riesgo del año.", "WACC = ku − 35 % × kd × D/K   (ku: costo sin deuda; kd: costo de la deuda)"],
        spread: ["Spread ROIC − WACC", "Si es positivo, el capital rinde más de lo que cuesta y se crea valor; si es negativo, se destruye.", "Spread = ROIC − WACC"],
        ronic: ["RONIC", "Lo que rindió el capital agregado en el año, no el viejo. Dice si crecer está sirviendo.", "RONIC = Δ NOPAT ÷ Δ capital invertido"],
        ronic3: ["RONIC a 3 años", "Lo mismo, sobre 3 años: un año solo es muy ruidoso. Si queda debajo del WACC, el capital nuevo destruye valor.", "RONIC₃ = (NOPATₜ − NOPATₜ₋₃) ÷ (Kₜ − Kₜ₋₃)"],
        eva: ["EVA", "El valor creado o destruido en el año, en dólares: lo que queda después de pagar todo el capital.", "EVA = NOPAT − WACC × capital + subsidio de proveedores"],
        em: ["Margen EVA", "Cuántos centavos de valor deja cada dólar vendido. Permite comparar años de distinto tamaño.", "Margen EVA = EVA ÷ ventas"],
        mo: ["EVA momentum", "La velocidad de mejora del valor, en proporción al tamaño del negocio, aunque el EVA siga negativo.", "Momentum = (EVAₜ − EVAₜ₋₁) ÷ ventasₜ₋₁"],
        roe: ["ROE", "Lo que ganó el dueño sobre su patrimonio, después de intereses e impuestos. Con mucha deuda puede ser alto aunque el negocio destruya valor.", "ROE = resultado neto ÷ patrimonio neto"],
        ke: ["Ke", "Lo que debería exigir el dueño: el rendimiento del negocio sin deuda (ku) más el riesgo de cobrar último, multiplicado por el endeudamiento.", "Ke = ku + (ku − kd) × D/E"],
        se: ["ROE − Ke", "El spread del accionista: si es positivo, el dueño gana más de lo que exige su riesgo.", "ROE − Ke"],
        de: ["Deuda / patrimonio", "Cuántos dólares de deuda con costo hay por cada dólar del dueño. Multiplica el riesgo del accionista.", "D/E = (proveedores con costo + bancos) ÷ patrimonio"],
        reinv: ["Tasa de reinversión (3 años)", "Qué parte de lo ganado volvió al negocio como capital nuevo. Más de 100 %: se invirtió más de lo que se ganó, con deuda.", "Reinversión = Δ capital en 3 años ÷ NOPAT de esos 3 años"],
        gf: ["Crecimiento fundamental", "Lo que puede crecer el NOPAT por lo que se reinvierte y lo que rinde el capital. Crecer sólo crea valor si el capital nuevo rinde más que el WACC.", "g = tasa de reinversión × ROIC promedio de 3 años"],
        gv: ["Crecimiento de las ventas", "Cuánto crecieron las ventas en dólares contra el año anterior.", "g ventas = ventasₜ ÷ ventasₜ₋₁ − 1"],
        div: ["Retener o distribuir", "Si el capital nuevo rinde más que el WACC, conviene retener y reinvertir. Si rinde menos, crecer destruye valor y la caja se devuelve: primero a la deuda con costo si la solvencia no es segura, después a los dueños.", "RONIC₃ ≥ WACC → retener · RONIC₃ < WACC y Z″ ≥ 5,85 → distribuir · RONIC₃ < WACC y Z″ < 5,85 → desendeudar"],
        z: ["Altman Z″", "Puntaje de solvencia para empresas de mercados emergentes: combina liquidez, capitalización, rentabilidad sobre activos y endeudamiento.", "Z″ = 3,25 + 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4 · segura ≥ 5,85 · gris 4,35–5,85 · crítica < 4,35"],
        x1: ["X1 · Liquidez", "Capital de trabajo sobre activo: cuánto del activo queda libre después de pagar las deudas de corto plazo.", "X1 = (activo corriente − pasivo corriente) ÷ activo · peso 6,56"],
        x2: ["X2 · Capitalización", "Patrimonio sobre activo: qué parte del activo es de los dueños (en lugar de resultados acumulados, que el balance de BI no separa).", "X2 = patrimonio ÷ activo · peso 3,26"],
        x3: ["X3 · Rentabilidad del activo", "EBIT sobre activo: cuánto genera la operación por cada dólar de activo. Es el factor de mayor peso.", "X3 = EBIT ÷ activo · peso 6,72"],
        x4: ["X4 · Endeudamiento", "Patrimonio sobre pasivo: cuánto respaldo tienen los acreedores con el capital de los dueños.", "X4 = patrimonio ÷ pasivo total · peso 1,05"],
        dd: ["Distancia al default (Merton)", "A cuántos desvíos de volatilidad está el valor de los activos de caer debajo de las deudas. Más chica, más cerca del distress.", "DD = [ln(V ÷ D) + (μ − σ²/2)·T] ÷ (σ·√T)"],
        pd1: ["Probabilidad de distress a 1 año (Merton)", "La probabilidad de que en un año los activos valgan menos que las deudas. Con activo contable: es un piso del valor de los activos.", "PD = N(−DD) · V = activo · D = pasivo · σ = 24,5 % · μ = tasa libre de riesgo · T = 1"],
        pd5: ["Probabilidad de distress a 5 años (Merton)", "Lo mismo a 5 años, sin cambios en el balance: muestra el riesgo acumulado si nada se corrige.", "PD₅ = N(−DD con T = 5)"]
      };
      const tip = (k, txt) => { const t = TIP[k]; return `<span class="tipi" data-tip-t="${esc(t[0])}" data-tip="${esc(t[1])}" data-tip-f="${esc(t[2])}">${txt || esc(t[0])}</span>`; };
      const tituloTip = (k, txt) => `${tip(k, txt)}`;
      const Fc = S.filas.filter(y => y.ej >= 2013);
      const cc = Fc.map(y => EJN(y.ej));
      const pp = x => x == null ? "–" : (x > 0 ? "+" : "") + f.N(x * 100, 1) + " pp", ve = x => x == null ? "–" : f.N(x, 1) + "×", n2 = x => x == null ? "–" : f.N(x, 2);
      const DIV = { retener: ["Retener y reinvertir", "ok"], distribuir: ["Distribuir dividendos", "av"], desendeudar: ["Desendeudar primero", "no"] };
      const g5 = grafDiv(), g6 = grafDiv(), g7 = grafDiv(), g10 = grafDiv(), g11 = grafDiv(), g12 = grafDiv(), g13 = grafDiv();
      root.append(fila(card("El negocio: ROIC, RONIC a 3 años y WACC", "ROIC: lo que rinde todo el capital. RONIC: lo que rindió el capital agregado en los últimos 3 años. Si quedan debajo del WACC, el capital destruye valor.", g5),
        card("El accionista: ROE contra Ke", "ROE: lo que ganó el dueño sobre su patrimonio. Ke: lo que debería exigir con este endeudamiento. Sin dato con patrimonio negativo.", g6)));
      G.lineas(g5, { x: cc, unidad: "%", cero: true, series: [{ n: "ROIC", d: Fc.map(y => y.roic), color: col("--rt-rep") }, { n: "RONIC a 3 años", d: Fc.map(y => y.ronic3), color: col("--rt-norep") }, { n: "WACC", d: Fc.map(y => y.wacc), punteada: true, color: col("--rt-vara") }] });
      G.lineas(g6, { x: cc, unidad: "%", cero: true, series: [{ n: "ROE", d: Fc.map(y => y.roe), color: col("--rt-rep") }, { n: "Ke (con el endeudamiento del año)", d: Fc.map(y => y.ke), punteada: true, color: col("--rt-vara") }] });
      root.append(card("Margen EVA y EVA momentum", "Margen EVA: valor creado por cada dólar vendido. EVA momentum: cuánto mejoró (o empeoró) el EVA en el año, en proporción a la venta del año anterior.", g7));
      G.barras(g7, { cats: cc, unidad: "%", series: [{ n: "Margen EVA", d: Fc.map(y => y.eva_margen), color: col("--rt-rep") }, { n: "EVA momentum", d: Fc.map(y => y.eva_momentum), color: col("--rt-norep") }] });

      // reinversión, crecimiento y la regla de dividendos
      root.append(fila(card("Cuánto se reinvierte", "Tasa de reinversión a 3 años: Δ capital ÷ NOPAT. Más de 100 % es invertir más de lo que se ganó: la diferencia la pusieron los proveedores y los bancos.", g10),
        card("A qué crecimiento lleva", "Crecimiento fundamental (reinversión × ROIC) contra el crecimiento real de las ventas. Crecer sólo vale si el RONIC supera al WACC.", g11)));
      G.barras(g10, { cats: cc, unidad: "%", series: [{ n: "Tasa de reinversión (3 años)", d: Fc.map(y => y.reinversion), colores: Fc.map(y => y.reinversion > 1 ? col("--rt-baja") : col("--rt-rep")) }] });
      G.lineas(g11, { x: cc, unidad: "%", cero: true, series: [{ n: "Crecimiento fundamental", d: Fc.map(y => y.g_fund), color: col("--rt-rep") }, { n: "Crecimiento de las ventas", d: Fc.map(y => y.g_ventas), color: col("--rt-norep") }] });
      const ult2 = Fc[Fc.length - 1];
      root.append(card("¿Retener o distribuir? La regla del RONIC", "",
        el(`<div style="display:grid;grid-template-columns:minmax(280px,1.1fr) minmax(280px,1fr);gap:16px">
          <div style="font-size:13.5px;line-height:1.55">
            <p style="margin:0 0 8px"><b>La regla.</b> Cada dólar que la empresa retiene para crecer vale lo que rinde el capital nuevo (RONIC) contra lo que cuesta (WACC). El valor del crecimiento se ve en la fórmula del valor de una empresa que crece a la tasa g:</p>
            <code style="display:block;padding:8px 10px;background:${col("--surface-2")};border-radius:8px;margin:0 0 8px">Valor = NOPAT × (1 − g ÷ RONIC) ÷ (WACC − g)</code>
            <p style="margin:0 0 8px">Si el RONIC es mayor que el WACC, más g sube el valor: conviene <b>retener y reinvertir</b>. Si el RONIC es igual al WACC, crecer no cambia nada. Si el RONIC es <b>menor</b> que el WACC, cada punto de crecimiento <b>baja</b> el valor: reinvertir destruye, y la caja vale más en manos de quien la puso.</p>
            <p style="margin:0 0 8px"><b>Por qué devolver.</b> Con RONIC &lt; WACC, el dueño puede ganar el WACC invirtiendo esa plata en otro lado con el mismo riesgo; dejarla en la empresa le rinde menos. Por eso se distribuye.</p>
            <p style="margin:0"><b>El orden importa.</b> Si la solvencia no es segura (Altman Z″ debajo de 5,85), primero se cancela la deuda que cobra más caro: baja el riesgo, baja el Ke y protege el negocio. Recién con la solvencia en zona segura se pagan dividendos. Es lo que pide la restricción R9 del plan: dividendos en 0 % hasta cerrar el EJ27 dentro de los objetivos.</p>
          </div>
          <div><div class="tw"><table class="t"><thead><tr><th>Ejercicio</th><th>${tip("ronic3")}</th><th>${tip("wacc")}</th><th>${tip("z", "Z″")}</th><th>${tip("div", "Qué conviene")}</th></tr></thead><tbody>
            ${Fc.filter(y => y.dividendos).map(y => `<tr><td>${EJN(y.ej)}</td><td class="${y.ronic3 >= y.wacc ? "pos" : "neg"}">${pct(y.ronic3)}</td><td>${pct(y.wacc)}</td><td>${n2(y.z)}</td><td style="text-align:left"><span class="chip ${DIV[y.dividendos][1]}">${DIV[y.dividendos][0]}</span></td></tr>`).join("")}
          </tbody></table></div>
          <p class="dr-ayuda" style="margin-top:6px">En ${EJN(ult2.ej)} el capital nuevo rindió ${pct(ult2.ronic3)} contra un WACC de ${pct(ult2.wacc)}: crecer destruyó valor. Con Z″ ${n2(ult2.z)} (zona ${ult2.z_zona}), lo que se libere va primero a bajar deuda con costo.</p></div>
        </div>`)));

      // solvencia: Altman Z″ descompuesto y Merton
      const AK = [["X1", "x1", "X1 · Liquidez", "#2f6db5"], ["X2", "x2", "X2 · Capitalización", "#1f9e74"], ["X3", "x3", "X3 · Rentabilidad del activo", "#e0a040"], ["X4", "x4", "X4 · Endeudamiento", "#b0558f"]];
      const Fz = Fc.filter(y => y.altman);
      root.append(fila(card("Altman Z″ descompuesto en sus factores", `${(S.altman_meta || {}).etiqueta || "Altman Z″"}. La base gris es la constante 3,25; encima, el aporte de cada factor (su ratio × su peso); lo negativo resta hacia abajo. La línea es el Z″. Franjas: verde, zona segura (≥ 5,85); ámbar, gris; roja, crítica (< 4,35).`, g12),
        card("Merton: probabilidad de distress financiero", "Probabilidad de que los activos valgan menos que las deudas, a 1 y a 5 años, con la volatilidad de los activos de la valuación (24,5 %). En el tooltip, la distancia al default y el balance de cada año.", g13)));
      const oZ = G.merge(G.base(), {
        legend: { top: 0, bottom: "auto" }, grid: { top: 52, bottom: 26, left: 44, right: 12 },
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: ps => { const y = Fz[ps[0].dataIndex], a = y.altman;
          return `<b>${EJN(y.ej)} · Z″ ${n2(y.z)} (zona ${y.z_zona})</b>` + `<div style="margin-top:4px">Constante: 3,25</div>` +
            AK.map(([k, , n, c]) => `<div style="display:flex;justify-content:space-between;gap:14px"><span><i style="display:inline-block;width:9px;height:9px;border-radius:3px;background:${c};margin-right:6px"></i>${n}: ratio ${f.N(a.x[k], 3)}</span><b>${a.aporte[k] >= 0 ? "+" : ""}${f.N(a.aporte[k], 2)}</b></div>`).join("") +
            `<div style="margin-top:4px;color:${col("--text-2")}">Activo ${f.N(y.balance_junio.A, 1)} M · pasivo ${f.N(y.balance_junio.P, 1)} M · patrimonio ${f.N(y.balance_junio.PN, 1)} M (30/6)</div>`; } },
        xAxis: { type: "category", data: Fz.map(y => EJN(y.ej)) }, yAxis: { type: "value" },
        series: [{ name: "Constante", type: "bar", stack: "z", stackStrategy: "samesign", barMaxWidth: 30, data: Fz.map(() => 3.25), itemStyle: { color: col("--line-2"), borderRadius: 2 } },
          ...AK.map(([k, , n, c]) => ({ name: n, type: "bar", stack: "z", stackStrategy: "samesign", barMaxWidth: 30, data: Fz.map(y => y.altman.aporte[k]), itemStyle: { color: c, borderRadius: 2 } })),
          { name: "Z″", type: "line", z: 5, data: Fz.map(y => y.z), symbol: "circle", symbolSize: 8, lineStyle: { width: 2.5, color: col("--text") }, itemStyle: { color: col("--text"), borderColor: col("--surface"), borderWidth: 2 },
            markArea: { silent: true, data: [[{ yAxis: 5.85, itemStyle: { color: col("--pos"), opacity: .08 } }, { yAxis: 9 }], [{ yAxis: 4.35, itemStyle: { color: col("--warning"), opacity: .10 } }, { yAxis: 5.85 }], [{ yAxis: -2, itemStyle: { color: col("--neg"), opacity: .07 } }, { yAxis: 4.35 }]] } }] });
      G.montar(g12, oZ);
      const oM = G.merge(G.base(), {
        legend: { top: 0, bottom: "auto" }, grid: { top: 52, bottom: 26, left: 48, right: 14 },
        tooltip: { trigger: "axis", formatter: ps => { const y = Fz[ps[0].dataIndex], m = y.merton;
          return `<b>${EJN(y.ej)}</b><div>Distress a 1 año: <b>${f.P(y.pd1, 1)}</b> · a 5 años: <b>${f.P(y.pd5, 1)}</b></div><div>Distancia al default: ${n2(y.dd)} desvíos</div>` +
            `<div style="margin-top:4px;color:${col("--text-2")}">V (activo) ${f.N(m.V, 1)} M · D (pasivo) ${f.N(m.D, 1)} M · V/D ${f.N(m.V / m.D, 2)} · σ ${f.P(m.sigma, 1)} · μ ${f.P(m.mu, 1)}</div>`; } },
        xAxis: { type: "category", data: Fz.map(y => EJN(y.ej)) },
        yAxis: { type: "value", max: 1, axisLabel: { formatter: v => f.P(v, 0) } },
        series: [{ name: "Distress a 1 año", type: "line", data: Fz.map(y => y.pd1), symbol: "circle", symbolSize: 8, lineStyle: { width: 2.5, color: col("--neg") }, itemStyle: { color: col("--neg") } },
          { name: "Distress a 5 años", type: "line", data: Fz.map(y => y.pd5), symbol: "none", lineStyle: { width: 2, type: "dashed", color: col("--rt-norep") }, itemStyle: { color: col("--rt-norep") } }] });
      G.montar(g13, oM);

      // la tabla completa, con la ayuda de cada columna
      const Tc = Fc.map(y => ({ n: EJN(y.ej), v: M(y.ventas), k: M(y.K), np: M(y.nopat), roic: y.roic, wacc: y.wacc, sp: y.spread, ron3: y.ronic3, eva: M(y.eva), em: y.eva_margen, mo: y.eva_momentum,
        roe: y.roe, ke: y.ke, se: y.spread_eq, de: y.de, reinv: y.reinversion, gf: y.g_fund, gv: y.g_ventas, div: y.dividendos, z: y.z, dd: y.dd, pd1: y.pd1, pd5: y.pd5 }));
      root.append(card("Los indicadores, ejercicio por ejercicio", "Pasá el mouse por el nombre de cada columna para ver qué mide y cómo se calcula. M USD y %.",
        tabla([{ t: "Ejercicio", k: "n" }, { t: "Ventas", k: "v", fmt: usd }, { t: "Capital", k: "k", fmt: usd }, { t: "NOPAT", k: "np", fmt: usd, signo: 1 },
          { t: tip("roic"), k: "roic", fmt: pct }, { t: tip("wacc"), k: "wacc", fmt: pct }, { t: tip("spread", "Spread"), k: "sp", fmt: pp, signo: 1 }, { t: tip("ronic3"), k: "ron3", fmt: pct, signo: 1 },
          { t: tip("eva"), k: "eva", fmt: usd, signo: 1 }, { t: tip("em"), k: "em", fmt: pct, signo: 1 }, { t: tip("mo"), k: "mo", fmt: pct, signo: 1 },
          { t: tip("roe"), k: "roe", fmt: pct, signo: 1 }, { t: tip("ke"), k: "ke", fmt: pct }, { t: tip("se"), k: "se", fmt: pp, signo: 1 }, { t: tip("de", "D/E"), k: "de", fmt: ve },
          { t: tip("reinv", "Reinversión"), k: "reinv", fmt: pct }, { t: tip("gf", "g fundamental"), k: "gf", fmt: pct, signo: 1 }, { t: tip("gv", "g ventas"), k: "gv", fmt: pct, signo: 1 },
          { t: tip("z", "Z″"), k: "z", fmt: n2 }, { t: tip("dd", "DD"), k: "dd", fmt: n2 }, { t: tip("pd1", "Distress 1 año"), k: "pd1", fmt: pct }, { t: tip("pd5", "Distress 5 años"), k: "pd5", fmt: pct },
          { t: tip("div", "Qué conviene"), k: "div", fmt: v => v ? `<span class="chip ${DIV[v][1]}">${DIV[v][0]}</span>` : "–" }], Tc)));

      // glosario: qué es, fórmula, qué muestra y cuándo se usa
      const GLOS = [
        ["roic", "Para juzgar el negocio y compararlo con el WACC, entre años y contra otras empresas. Es la base de la tesis: separa el negocio del financiamiento."],
        ["wacc", "Siempre junto al ROIC. Cambia con el riesgo país: un mismo ROIC puede crear valor un año y destruirlo otro."],
        ["ronic3", "Antes de crecer o invertir: crecer con RONIC menor al WACC destruye valor aunque suban las ventas."],
        ["eva", "La medida principal de gestión y del plan: suma entre unidades, clientes y meses, y se asigna a un responsable."],
        ["em", "Para comparar unidades, clientes o años de distinto tamaño, y para fijar pisos de margen."],
        ["mo", "Para fijar metas y premiar a la gestión mientras la empresa todavía destruye valor: lo que importa es que mejore cada año."],
        ["roe", "Para el accionista y los dividendos. Nunca solo: con endeudamiento o rentas de la macro engaña."],
        ["ke", "Siempre contra el ROE. Con D/E de 4, el dueño corre el riesgo del negocio multiplicado: por eso su Ke es tan alto."],
        ["reinv", "Para ver si el crecimiento se financia con lo que se gana o con deuda."],
        ["gf", "Para contrastar el plan de crecimiento con lo que el negocio puede sostener."],
        ["div", "Para decidir el destino de la caja libre: reinvertir, devolver deuda o pagar dividendos."],
        ["z", "Para medir la solvencia con el balance; los bancos y aseguradoras de crédito lo usan para calificar."],
        ["pd1", "Para traducir la solvencia a una probabilidad y fijar el apetito de riesgo (límite propuesto: default a 5 años ≤ 10 %)."]];
      root.append(card("Qué es cada uno, qué muestra y cuándo se usa", "Rendimiento (ROIC, ROE), vara (WACC, Ke), valor (EVA, margen, momentum), dirección (RONIC, reinversión, crecimiento) y solvencia (Altman, Merton): se leen juntos.",
        `<div class="tw"><table class="t"><thead><tr><th>Indicador</th><th>Fórmula</th><th>Qué muestra</th><th>Cuándo se usa</th></tr></thead><tbody>${GLOS.map(([k, u]) => `<tr><td class="x"><b>${tip(k)}</b></td><td style="white-space:normal;text-align:left;font-family:ui-monospace,Consolas,monospace;font-size:12px">${esc(TIP[k][2])}</td><td style="white-space:normal;text-align:left">${esc(TIP[k][1])}</td><td style="white-space:normal;text-align:left">${esc(u)}</td></tr>`).join("")}</tbody></table></div>`));

      // método
      root.append(card("Cómo se mide", "", `<ul class="t2" style="line-height:1.6;margin:0">${Object.entries({ "NOPAT": S.metodo.nopat, "Capital invertido": S.metodo.capital, "WACC del año": S.metodo.wacc, "Subsidio de proveedores": S.metodo.subsidio, "EVA": S.metodo.eva, "Repetible": S.metodo.repetible, "No repetible": S.metodo.no_repetible, "ROE": S.metodo.roe, "Ke": S.metodo.ke, "RONIC": S.metodo.ronic, "Margen EVA": S.metodo.eva_margen, "EVA momentum": S.metodo.eva_momentum, "Reinversión": S.metodo.reinversion, "Crecimiento": S.metodo.crecimiento, "Retener o distribuir": S.metodo.dividendos, "Altman Z″": S.metodo.altman, "Merton": S.metodo.merton }).map(([k, v]) => `<li><b>${k}:</b> ${esc(v)}</li>`).join("")}</ul>`));
    } });
})();

/* ROIC por unidad de negocio (Insumos agrícolas = las plazas, Combustibles, Granos): cuánto rinde cada una, cuánto pesa en el
   capital y en la venta, cuánto pone en el ROIC de la empresa, y la apertura plaza por plaza hasta su camino de la venta al EVA. */
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, col } = UI;
  const pct = x => x == null ? "–" : f.P(x, 1), usd = x => f.usd(x), EJN = e => "EJ" + String(e).slice(2);
  const COL = { "Insumos agrícolas": "--s1", Combustibles: "--s5", Granos: "--s4" };
  const cu = u => col(COL[u] || "--s6");
  let U = null, EJ = null, MED = "capital";
  function ventana() {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); };
    const k = e => { if (e.key === "Escape") cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    return velo.querySelector(".dr-cuerpo");
  }
  const pasosEVA = x => [{ n: "Margen bruto", v: x.margen_bruto }, { n: "Bonificaciones y recuperos", v: x.bonif }, { n: "Gastos propios", v: x.gastos },
    { n: "Estructura central asignada", v: x.central }, { n: "EBIT", v: x.ebit, total: true }, { n: "Financiación de proveedores", v: x.intereses },
    { n: "Impuesto (35 %)", v: x.nopat - x.ebit - x.intereses }, { n: "NOPAT", v: x.nopat, total: true }, { n: "Cargo por el capital", v: -x.cargo },
    { n: "Subsidio de proveedores", v: x.subsidio }, { n: "EVA", v: x.eva, total: true }];
  const resumen = (x, e) => kpis([
    { l: "ROIC", v: pct(x.roic), s: `WACC ${pct(e.wacc)}`, tono: x.roic >= e.wacc ? "pos" : "neg" },
    { l: "Margen NOPAT × rotación", v: `${pct(x.margen_nopat)} × ${f.N(x.rotacion, 2)}`, s: "cuánto deja cada dólar y cuántas veces gira el capital" },
    { l: "Peso en la empresa", v: pct(x.peso_capital), s: `del capital · ${pct(x.peso_ventas)} de la venta` },
    { l: "EVA", v: usd(x.eva), s: `aporta ${f.N(x.aporte_roic * 100, 2)} pp al ROIC`, tono: x.eva >= 0 ? "pos" : "neg" }]);
  function abrirPlaza(e, p) {
    const v = ventana();
    v.innerHTML = `<h3 style="margin:0 40px 8px 0">${esc(p.entidad)} · ${EJN(e.ej)}</h3>`;
    v.insertAdjacentHTML("beforeend", resumen(p, e));
    v.append(el(`<p class="t2">ROIC = ${pct(p.margen_nopat)} × ${f.N(p.rotacion, 2)} = <b>${pct(p.roic)}</b>. Capital ${usd(p.capital)}: deudores propios ${usd(p.deudores)}; el resto es stock y bienes de uso repartidos.</p>`));
    const g = grafDiv(); v.append(g);
    G.cascada(g, pasosEVA(p), { unidad: "M" });
    const b = el(`<button class="btn chico pri" style="margin-top:8px">Abrir su estructura cuenta por cuenta, hasta las operaciones del ERP</button>`); v.append(b);
    b.onclick = () => UI.drill.abrir({ grupos: ["Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables", "Amortizaciones"], fuente: "real",
      desde: `${e.ej - 1}-07`, hasta: `${e.ej}-06`, entidad: p.entidad, titulo: `${p.entidad} · estructura ${EJN(e.ej)}` });
  }
  function abrirUnidad(e, u) {
    if (u.plazas.length === 1) return abrirPlaza(e, { ...u.plazas[0], entidad: u.unidad });
    const v = ventana();
    v.innerHTML = `<h3 style="margin:0 40px 8px 0">${esc(u.unidad)} · ${EJN(e.ej)}</h3>`;
    v.insertAdjacentHTML("beforeend", resumen(u, e));
    const ps = u.plazas.slice().sort((a, b) => (b.roic ?? -9) - (a.roic ?? -9));
    v.append(el(`<h4 style="margin:10px 0 2px">ROIC de cada plaza contra el WACC</h4><p class="t2" style="margin:0">Tocá una plaza para ver de su venta a su EVA.</p>`));
    const g = grafDiv(); g.style.height = (70 + ps.length * 30) + "px"; v.append(g);
    G.barras(g, { cats: ps.map(p => p.entidad), horizontal: true, unidad: "%", series: [{ n: "ROIC", d: ps.map(p => p.roic), colores: ps.map(p => p.roic >= e.wacc ? col("--pos") : col("--neg")) }],
      ref: { n: "WACC", d: ps.map(() => e.wacc), color: col("--s8"), brecha: ["Crea valor", "Destruye valor"] }, alClic: i => abrirPlaza(e, ps[i]), extra: { grid: { left: 140 } } });
    v.append(el(`<h4 style="margin:12px 0 2px">De la venta al EVA de ${esc(u.unidad)}</h4>`));
    const g2 = grafDiv(); v.append(g2);
    G.cascada(g2, pasosEVA(u), { unidad: "M" });
  }
  UI.vista({ id: "rentabilidad-unidades", despues: "rentabilidad", grupo: "Análisis", modulo: "rentabilidad", titulo: "ROIC por unidad de negocio", sub: "Cuánto rinde cada unidad y cada plaza, cuánto pesa en el capital y en la venta, y cuánto pone en el ROIC de la empresa", icono: "grafico", filtros: [],
    render: async root => {
      U = U || await api("/api/rentabilidad/unidades");
      const E = U.ejercicios;
      if (!E.length) { root.append(card("Sin datos", "No hay ejercicios cerrados con resultados por entidad.")); return; }
      EJ = EJ || E[E.length - 1].ej;
      const e = E.find(x => x.ej === EJ) || E[E.length - 1];
      const sel = el(`<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">${E.map(x => `<button class="btn chico${x.ej === e.ej ? " pri" : ""}" data-ej="${x.ej}">${EJN(x.ej)}</button>`).join("")}</div>`);
      sel.querySelectorAll("button").forEach(b => b.onclick = () => { EJ = +b.dataset.ej; UI.rutear(); });
      root.append(sel);
      root.insertAdjacentHTML("beforeend", kpis([...e.unidades.map(u => ({ l: u.unidad, v: pct(u.roic), s: `${pct(u.peso_capital)} del capital · ${pct(u.peso_ventas)} de la venta`, tono: u.roic >= e.wacc ? "pos" : "neg" })),
        { l: "Empresa", v: pct(e.roic), s: `WACC ${pct(e.wacc)} · EVA ${usd(e.eva)}`, tono: e.roic >= e.wacc ? "pos" : "neg" }]));
      // cuánto pesa cada unidad
      const gs = grafDiv("alto");
      const bt = el(`<div style="display:flex;gap:6px;margin-bottom:6px">${[["capital", "Capital invertido"], ["ventas", "Venta"], ["margen_bruto", "Margen bruto"]].map(([k, t]) => `<button class="btn chico${k === MED ? " pri" : ""}" data-k="${k}">${t}</button>`).join("")}</div>`);
      const cpeso = card("Cuánto pesa cada unidad", "Anillo interior: unidad de negocio; exterior: sus plazas (más claras las que no llegan al WACC). Tocá un sector para abrirlo.", "");
      cpeso.querySelector(".cuerpo").append(bt, gs);
      let chS = null;
      const pinta = () => {
        const tot = e.unidades.reduce((a, u) => a + Math.max(0, u[MED]), 0) || 1;
        const data = e.unidades.map(u => ({ name: u.unidad, value: Math.max(0, u[MED]), itemStyle: { color: cu(u.unidad) }, _u: u,
          children: u.plazas.length > 1 ? u.plazas.map(p => ({ name: p.entidad, value: Math.max(0, p[MED]), _p: p, itemStyle: { color: cu(u.unidad), opacity: p.roic >= e.wacc ? 1 : .55 } })) : [] }));
        chS = G.montar(gs, G.merge(G.base(), { legend: { show: false }, tooltip: { trigger: "item", formatter: q => { const x = q.data._u || q.data._p;
            return `<b>${esc(q.name)}</b><br>Peso ${pct(q.value / tot)} · ${usd(q.value)}${x ? `<br>ROIC ${pct(x.roic)} · EVA ${usd(x.eva)}` : ""}`; } },
          series: [{ type: "sunburst", radius: ["14%", "92%"], sort: null, nodeClick: false, data, itemStyle: { borderColor: col("--surface"), borderWidth: 2, borderRadius: 4 },
            levels: [{}, { r0: "14%", r: "52%", label: { fontSize: 13, fontWeight: 700, color: "#fff", formatter: q => q.value / tot > .08 ? q.name + "\n" + pct(q.value / tot) : " " } }, { r0: "54%", r: "92%", label: { fontSize: 10.5, color: col("--text"), formatter: q => q.value / tot > .025 ? q.name : " " } }] }] }));
        if (chS) { chS.off("click"); chS.on("click", q => { if (q.data._u) abrirUnidad(e, q.data._u); else if (q.data._p) abrirPlaza(e, q.data._p); }); }
      };
      bt.querySelectorAll("button").forEach(b => b.onclick = () => { MED = b.dataset.k; bt.querySelectorAll("button").forEach(x => x.classList.toggle("pri", x === b)); pinta(); });
      // ROIC de cada unidad y aporte al ROIC de la empresa
      const gb = grafDiv(), ga = grafDiv();
      const us = e.unidades.slice().sort((a, b) => (b.roic ?? -9) - (a.roic ?? -9));
      const fila2 = el(`<div class="fila f2"></div>`);
      fila2.append(cpeso, card("ROIC de cada unidad contra el WACC", "Tocá una unidad para abrir sus plazas y su camino de la venta al EVA.", ""));
      fila2.lastElementChild.querySelector(".cuerpo").append(gb);
      root.append(fila2);
      pinta();
      G.barras(gb, { cats: us.map(u => u.unidad), horizontal: true, unidad: "%", series: [{ n: "ROIC", d: us.map(u => u.roic), colores: us.map(u => cu(u.unidad)) }], alClic: i => abrirUnidad(e, us[i]),
        ref: { n: "WACC", d: us.map(() => e.wacc), color: col("--s8"), brecha: ["Crea valor", "Destruye valor"] }, extra: { grid: { left: 140 } } });
      const cap = card("Cuánto pone cada unidad en el ROIC de la empresa", "Aporte = NOPAT de la unidad ÷ capital de toda la empresa. Suma el ROIC de la empresa.", "");
      cap.querySelector(".cuerpo").append(ga); root.append(cap);
      G.cascada(ga, [...e.unidades.map(u => ({ n: u.unidad, v: u.aporte_roic, nota: `ROIC ${pct(u.roic)} × peso ${pct(u.peso_capital)}` })), { n: "Rentas de la macro (sin asignar)", v: e.sin_asignar.aporte_roic }, { n: "ROIC de la empresa", v: e.roic, total: true }], { unidad: "%" });
      // historia
      const gh = grafDiv();
      root.append(card("ROIC por unidad y WACC por ejercicio", "Ejercicios con resultados por plaza en el ERP.", gh));
      const nombres = [...new Set(E.flatMap(x => x.unidades.map(u => u.unidad)))];
      G.lineas(gh, { x: E.map(x => EJN(x.ej)), unidad: "%", series: [...nombres.map(n => ({ n, d: E.map(x => (x.unidades.find(u => u.unidad === n) || {}).roic ?? null), color: cu(n) })),
        { n: "Empresa", d: E.map(x => x.roic), color: col("--text") }, { n: "WACC", d: E.map(x => x.wacc), color: col("--s8"), punteada: true }] });
      // todas las plazas
      const filas = e.unidades.flatMap(u => u.plazas.map(p => ({ ...p, unidad: u.unidad })));
      root.append(card("Todas las plazas y negocios", "Tocá una fila para abrirla.", tabla([{ t: "Unidad", k: "unidad" }, { t: "Plaza o negocio", k: "entidad", x: 1 }, { t: "Venta", k: "ventas", fmt: usd }, { t: "Capital", k: "capital", fmt: usd },
        { t: "Peso en el capital", k: "peso_capital", fmt: pct }, { t: "Margen NOPAT", k: "margen_nopat", fmt: pct }, { t: "Rotación", k: "rotacion", fmt: x => f.N(x, 2) },
        { t: "ROIC", k: "roic", fmt: pct }, { t: "EVA", k: "eva", fmt: usd, signo: 1 }], filas, { clic: p => abrirPlaza(e, p), barras: ["capital"] })));
      root.append(card("Cómo se mide", "", `<p class="t2" style="margin:0">${esc(U.metodo)}</p>`));
    } });
})();
