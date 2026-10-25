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

      // método
      root.append(card("Cómo se mide", "", `<ul class="t2" style="line-height:1.6;margin:0">${Object.entries({ "NOPAT": S.metodo.nopat, "Capital invertido": S.metodo.capital, "WACC del año": S.metodo.wacc, "Subsidio de proveedores": S.metodo.subsidio, "EVA": S.metodo.eva, "Repetible": S.metodo.repetible, "No repetible": S.metodo.no_repetible }).map(([k, v]) => `<li><b>${k}:</b> ${esc(v)}</li>`).join("")}</ul>`));
    } });
})();
