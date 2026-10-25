/* Informes para el Directorio con datos del ERP: granos (posiciones, cobertura y rentabilidad, con backtest de mercado)
   y personal (carga operativa por área y proceso, dotación justificada y con automatización). */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc } = UI;
  const usd = x => f.usd(x), pct = x => x == null || x !== x ? "–" : f.P(x, 1), n0 = x => x == null || x !== x ? "–" : f.N(x, 0), n1 = x => x == null || x !== x ? "–" : f.N(x, 1), n2 = x => x == null || x !== x ? "–" : f.N(x, 2);
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const EJN = e => "EJ" + String(e).slice(2);
  const cache = {};
  const dato = async u => cache[u] || (cache[u] = await api(u));

  // markdown mínimo (títulos, listas, negritas, código, tablas) para mostrar el informe completo
  function md(t) {
    const inl = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`(.+?)`/g, "<code>$1</code>");
    const L = t.split(/\r?\n/); let h = "", lista = 0, tab = null;
    const cerrar = () => { if (lista) { h += "</ul>".repeat(lista); lista = 0; } if (tab) { h += "</tbody></table></div>"; tab = null; } };
    for (const l of L) {
      if (/^\s*\|/.test(l)) { const c = l.trim().replace(/^\||\|$/g, "").split("|").map(x => x.trim());
        if (c.every(x => /^:?-{2,}:?$/.test(x))) continue;
        if (!tab) { cerrar(); tab = 1; h += `<div class="tw"><table class="t"><thead><tr>${c.map(x => `<th>${inl(x)}</th>`).join("")}</tr></thead><tbody>`; } else h += `<tr>${c.map(x => `<td class="x">${inl(x)}</td>`).join("")}</tr>`; continue; }
      const m = l.match(/^(#{1,4})\s+(.*)/); if (m) { cerrar(); h += `<h${m[1].length + 1} style="margin:14px 0 6px">${inl(m[2])}</h${m[1].length + 1}>`; continue; }
      const b = l.match(/^(\s*)(?:[-*]|\d+\.)\s+(.*)/); if (b) { if (tab) cerrar(); const niv = Math.floor(b[1].length / 3) + 1; while (lista < niv) { h += "<ul>"; lista++; } while (lista > niv) { h += "</ul>"; lista--; } h += `<li>${inl(b[2])}</li>`; continue; }
      if (!l.trim()) { cerrar(); continue; }
      cerrar(); h += `<p>${inl(l)}</p>`;
    }
    cerrar(); return `<div class="t2" style="line-height:1.55;max-width:1100px">${h}</div>`;
  }
  function ventana() {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); };
    const k = e => { if (e.key === "Escape") cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    return velo.querySelector(".dr-cuerpo");
  }
  async function cuentasGranos(ej) {
    const v = ventana(); v.innerHTML = '<div class="cargando">Leyendo las cuentas de granos (20 a 30 segundos)…</div>';
    try {
      const r = await api(`/api/rentabilidad/cuentas?ej=${ej}&concepto=granos`);
      v.innerHTML = `<h3 style="margin:0 40px 6px 0">Granos · ${EJN(ej)} · resultado ${usd(r.total_usd)}</h3><p class="t2">Ventas en consignación, servicios y comisión (+) menos lo liquidado al productor y los egresos propios (−). Tocá una cuenta para ver sus asientos.</p>`;
      v.append(tabla([{ t: "Cuenta", k: "cta" }, { t: "Descripción", k: "cuenta", x: 1 }, { t: "USD", k: "usd", fmt: n0, signo: 1 }, { t: "Renglones", k: "n", fmt: n0 }], r.filas, { alto: 520, clic: async x => {
        const w = ventana(); w.innerHTML = '<div class="cargando">Leyendo asientos…</div>';
        const a = await api(`/api/rentabilidad/asientos?ej=${ej}&cuenta=${x.cta}`);
        w.innerHTML = `<h3 style="margin:0 40px 6px 0">${esc(x.cta)} · ${esc(x.cuenta)} · ${EJN(ej)}</h3><p class="t2">${a.n} renglones · ${usd(a.total_usd)}</p>`;
        w.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Asiento", k: "nro" }, { t: "Concepto", k: "concepto", x: 1 }, { t: "Contraparte", k: "contraparte", x: 1 }, { t: "USD", k: "usd", fmt: n0, signo: 1 }, { t: "Pesos", k: "ars", fmt: n0, signo: 1 }],
          a.filas, { alto: 560, clic: y => UI.drill.ficha("asiento", y.idasiento) })); } }));
    } catch (e) { v.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
  }

  // ================================================================ GRANOS
  UI.vista({ id: "informe-granos", grupo: "Análisis", modulo: "informes", titulo: "Granos: cobertura y rentabilidad", sub: "¿Están calzadas las posiciones? ¿Gana algo el 30 % de la venta? Verificado con las operaciones del ERP y precios de mercado", icono: "grano", filtros: [],
    render: async root => {
      const g = await dato("/api/informes/granos");
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Ventas de granos EJ13–26", v: usd(g.ventas_granos_M_EJ13_26 * 1e6), s: `${pct(g.pct_ventas_medio)} de la venta total` },
        { l: "Resultado de granos en 14 años", v: usd(g.resultado_granos_M_EJ13_26 * 1e6), s: "con personal, fletes y servicios propios", tono: "neg" },
        { l: "Resultado por tonelada", v: n2(g.usd_por_t_EJ16_26) + " USD/t", s: `${n0(g.t_vendidas_con_precio_EJ16_26)} t vendidas con precio (EJ16–26)` },
        { l: "Desvío compra − venta con precio", v: pct(g.desvio_cierre_cosecha_ponderado), s: "por cosecha cerrada: está calzado" },
        { l: "Guardar grano con futuro vendido", v: `${g.carry_casos_positivos} de ${g.carry_casos}`, s: `casos que le ganan al costo de capital · neto medio ${n1(g.carry_neto_medio_usd_t)} USD/t`, tono: "neg" },
        { l: "Canje en kilos fijos", v: usd(g.canje_kilos_fijos_sin_cobertura_M_EJ16_26 * 1e6), s: `sin cobertura EJ16–26 · con futuro ${usd(g.canje_kilos_fijos_con_futuro_M_EJ21_26 * 1e6)} (EJ21–26)` }]));
      const S = g.series_por_ej.filter(x => x.ej >= 2013);
      const g1 = grafDiv(), g2 = grafDiv();
      root.append(fila(card("Granos por ejercicio: venta y resultado", "M USD. Tocá un año para abrir sus cuentas contables y llegar a cada asiento.", g1), card("EVA de granos según el capital que consume", "M USD, con 5 y 15 días de venta inmovilizados al WACC del año.", g2)));
      G.barras(g1, { cats: S.map(x => EJN(x.ej)), unidad: "M", series: [{ n: "Resultado de granos", d: S.map(x => x.resultado_granos_M * 1e6) }], ref: { n: "Venta (escala ÷ 100)", d: S.map(x => x.ventas_granos_M * 1e4) },
        nota: j => `Venta ${usd(S[j].ventas_granos_M * 1e6)} (${pct(S[j].pct_ventas_totales)} del total) · ${n2(S[j].usd_por_t)} USD/t · cobros en granos ${pct(S[j].pct_cobros_en_granos)}`, alClic: i => cuentasGranos(S[i].ej) });
      G.barras(g2, { cats: S.map(x => EJN(x.ej)), unidad: "M", series: [{ n: "EVA con 5 días", d: S.map(x => x.eva_M_cap5d == null ? null : x.eva_M_cap5d * 1e6) }, { n: "EVA con 15 días", d: S.map(x => x.eva_M_cap15d == null ? null : x.eva_M_cap15d * 1e6) }] });
      root.append(card("Calce por cosecha: compras con precio contra ventas con precio", "Toneladas por cereal y cosecha cerrada. Un desvío chico confirma que la posición con precio está calzada.",
        tabla([{ t: "Cereal", k: "cereal" }, { t: "Cosecha", k: "cos", fmt: c => String(c).replace(/(\d\d)(\d\d)/, "$1/$2") }, { t: "Compras t", k: "compras_t", fmt: n0 }, { t: "Ventas t", k: "ventas_t", fmt: x => n0(Math.abs(x)) }, { t: "Neto t", k: "neto_t", fmt: n0, signo: 1 }, { t: "Desvío", k: "desvio_pct", fmt: pct }], g.cierre_por_cosecha, { alto: 360 })));
      root.append(fila(card("Fijaciones: compra a productor contra venta a exportador", "Por cereal y ejercicio. Margen = precio de venta fijado − precio de compra fijado.",
          tabla([{ t: "Cereal", k: "cereal" }, { t: "EJ", k: "ej", fmt: EJN }, { t: "t compra", k: "t_compra_fijada", fmt: n0 }, { t: "t venta", k: "t_venta_fijada", fmt: n0 }, { t: "Desfase semana t", k: "desfase_semana_t", fmt: n0 }, { t: "USD/t margen", k: "margen_usd_t", fmt: n1, signo: 1 }], g.calce_fijaciones, { alto: 380 })),
        card("Backtest: guardar grano y vender el futuro (carry)", "Curvas de A3 2020–2026. Neto = diferencia de precio − financiación al WACC − almacenaje − costos del futuro.",
          tabla([{ t: "Cereal", k: "cereal" }, { t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Cerca", k: "cerca", fmt: n1 }, { t: "Diferido", k: "diferido", fmt: n1 }, { t: "Meses", k: "meses" }, { t: "Carry USD/t", k: "carry_usd_t", fmt: n1 }, { t: "Financiación", k: "financiacion", fmt: n1 }, { t: "Neto USD/t", k: "neto_usd_t", fmt: n1, signo: 1 }], g.carry, { alto: 380 }))));
      const CK = g.canje_kilos_por_ej; const g3 = grafDiv();
      root.append(card("Backtest: pactar el canje en kilos fijos (quintales)", "Resultado si el insumo se hubiera pactado en toneladas de grano al precio del día, sin cobertura y vendiendo el futuro al pactar. M USD por ejercicio.", g3));
      G.barras(g3, { cats: CK.map(x => EJN(x.ej)), unidad: "M", series: [{ n: "Sin cobertura", d: CK.map(x => x.res_sin_cobertura) }, { n: "Con futuro vendido", d: CK.map(x => x.res_con_futuro) }], nota: j => `Canje del año ${usd(CK[j].usd)}` });
      const ev = g.evidencia || {};
      const vic = (ev.vicentin_abiertos || []).map(r => ({ tr: r[0], nro: r[1], fecha: r[2], t: r[6] ? +r[6] / 1000 : null, precio: r[7] }));
      const cob = (ev.asientos_cobertura || []).map(r => ({ id: r[0], nro: r[1], fecha: r[2], concepto: r[3], cuenta: r[4], ars: +r[5] }));
      root.append(fila(card("Evidencia: contratos abiertos con Vicentín", `${vic.length} contratos a fijar. Falta confirmar si lo entregado está cobrado.`,
          tabla([{ t: "Transacción", k: "tr" }, { t: "Contrato", k: "nro" }, { t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Toneladas", k: "t", fmt: n0 }, { t: "Precio", k: "precio" }], vic, { alto: 300 })),
        card("Evidencia: todas las coberturas registradas en la contabilidad", "Asientos en las cuentas de resultado de coberturas y garantías Rofex. Tocá uno para verlo completo.",
          tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Asiento", k: "nro" }, { t: "Cuenta", k: "cuenta" }, { t: "Concepto", k: "concepto", x: 1 }, { t: "Pesos", k: "ars", fmt: n0, signo: 1 }], cob, { alto: 300, clic: x => UI.drill.ficha("asiento", x.id) }))));
      root.append(card("Informe completo para el Directorio", "Conclusiones, verificación de cada afirmación de la entrevista, propuesta de política y supuestos.", md(g.informe_md || "")));
    } });

  // ================================================================ PERSONAL
  UI.vista({ id: "informe-personal", grupo: "Análisis", modulo: "informes", titulo: "Personal y automatización", sub: "Operaciones del ERP por área y proceso contra la dotación actual, y la dotación necesaria con el reporting automatizado", icono: "gente", filtros: [],
    render: async root => {
      const p = await dato("/api/informes/personal");
      const R = p.final.resumen, T = p.final.tabla, E = p.final.escenarios;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Personas en tareas administrativas", v: n0(R.personas_adm), s: `más ${n0(R.personas_fisico)} en depósitos y combustibles` },
        { l: "Dotación que justifica el volumen", v: n1(R.fte_justificado_adm), s: `ocupación ${pct(R.fte_justificado_adm / R.personas_adm)}` },
        { l: "Con automatización", v: n1(R.fte_auto_adm), s: "procesamiento puro, con control de calidad" },
        { l: "Equipo objetivo", v: n0(R.objetivo_adm), s: "con respaldo de cada rol clave y un analista de datos" },
        { l: "Ahorro neto por año", v: usd(R.ahorro_neto_usd_anual), s: `bruto ${usd(R.ahorro_usd_anual)} − herramientas ${usd(R.herramientas_usd_anual)}` },
        { l: "Sueldos EJ26", v: usd(p.totales.sueldos_ej26_usd), s: `costo medio por persona ${usd(p.totales.costo_fte)}` }]));
      const g1 = grafDiv();
      root.append(card("Por área: personas, dotación justificada hoy y con automatización", "Personas = usuarios con actividad administrativa sustancial en el ERP. Justificada = el mayor entre volumen × tiempo estándar y horas medidas en el sistema × 1,6.", g1));
      G.barras(g1, { cats: T.map(x => x.nombre.split("(")[0].trim()), unidad: "u", series: [{ n: "Personas", d: T.map(x => x.personas) }, { n: "Justificada hoy", d: T.map(x => x.fte_justificado) }, { n: "Con automatización", d: T.map(x => x.fte_auto) }, { n: "Objetivo", d: T.map(x => x.objetivo) }],
        nota: j => `Ocupación ${pct(T[j].ocupacion_hoy)} · horas en el ERP ${n0(T[j].erp_h_mes)} por mes`, extra: { xAxis: { axisLabel: { rotate: 25, width: 140, overflow: "truncate" } }, grid: { bottom: 90 } } });
      root.append(card("Tabla por área", "", tabla([{ t: "Área", k: "nombre", x: 1 }, { t: "Personas", k: "personas", fmt: n0 }, { t: "Horas ERP/mes", k: "erp_h_mes", fmt: n0 }, { t: "FTE por estándar", k: "fte_estandar", fmt: n1 }, { t: "FTE medido", k: "fte_medido", fmt: n1 },
        { t: "FTE justificado", k: "fte_justificado", fmt: n1 }, { t: "Ocupación", k: "ocupacion_hoy", fmt: pct }, { t: "FTE con automatización", k: "fte_auto", fmt: n1 }, { t: "Objetivo", k: "objetivo", fmt: n1 }], T)));
      const pr = p.procesos.slice().sort((a, b) => b.horas - a.horas);
      root.append(card("Procesos: volumen, tiempo estándar y cuánto se automatiza", `${pr.length} procesos medidos con las operaciones de los últimos 12 meses.`,
        tabla([{ t: "Área", k: "area" }, { t: "Proceso", k: "proceso", x: 1 }, { t: "Operaciones", k: "ops", fmt: n0 }, { t: "Min. estándar", k: "min_std", fmt: n1 }, { t: "Horas/año", k: "horas", fmt: n0 }, { t: "% automatizable", k: "auto", fmt: pct }, { t: "Horas con automatización", k: "horas_auto", fmt: n0 }, { t: "Herramienta", k: "herramienta", x: 1 }], pr, { alto: 460, barras: ["horas"] })));
      const VA = p.volumen_anual, anios = Object.keys(VA).sort(); const tipos = Object.keys(VA[anios[anios.length - 2]]).sort((a, b) => VA[anios[anios.length - 2]][b] - VA[anios[anios.length - 2]][a]).slice(0, 10);
      const g2 = grafDiv();
      root.append(fila(card("Volumen de operaciones por ejercicio", "Los 10 tipos más frecuentes. El último ejercicio está en curso.", g2),
        card("Calidad: comprobantes anulados", "Proporción anulada por tipo de comprobante; alta = reproceso.", tabla([{ t: "Tipo", k: "tipo" }, { t: "Tabla", k: "tabla" }, { t: "Cantidad", k: "n", fmt: n0 }, { t: "Anulados", k: "anulados", fmt: n0 }, { t: "%", k: "pct", fmt: pct }], p.calidad_anulaciones.slice().sort((a, b) => b.pct - a.pct), { alto: 360 }))));
      g2.style.height = "380px";
      G.lineas(g2, { x: anios.map(a => EJN(a)), unidad: "u", series: tipos.map(t => ({ n: t, d: anios.map(a => VA[a][t] || 0) })), extra: { legend: { type: "scroll", bottom: 0 }, grid: { bottom: 56 } } });
      root.append(fila(card("Escenarios", "", tabla([{ t: "Escenario", k: "n", x: 1 }, { t: "Equipo objetivo", k: "objetivo_adm", fmt: n0 }, { t: "Puestos liberados", k: "liberables", fmt: n0 }, { t: "Ahorro bruto", k: "ahorro_bruto_usd", fmt: usd }, { t: "Ahorro neto", k: "ahorro_neto_usd", fmt: usd, signo: 1 }],
          Object.entries(E).map(([k, v]) => ({ n: k.replace(/_/g, " "), ...v })))),
        card("Herramientas y su costo anual", "", tabla([{ t: "Herramienta", k: "n", x: 1 }, { t: "USD por año", k: "v", fmt: n0 }], Object.entries(p.final.herramientas).map(([n, v]) => ({ n, v }))))));
      root.append(card("Informe completo", "Carga por área, dotación justificada, automatización, hoja de ruta, riesgos y supuestos a validar.", md(p.informe_md || "")));
    } });
})();
