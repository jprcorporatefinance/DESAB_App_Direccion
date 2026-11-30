/* Tesorería · Planificador de caja.
   Responde tres preguntas con la caja de los próximos días: ¿cuándo hay que buscar fondos?, ¿cuánto puedo invertir hoy y por
   cuánto tiempo?, ¿qué tan confiable es la proyección? Todo en USD. Datos: /api/tesoreria/planificador.
   El centro del gráfico sale de lo ya comprometido (cheques, cobranzas, proveedores, deuda, reglas); la banda sale de la
   historia diaria de caja y banco, calibrada contra los últimos 12 meses. */
"use strict";
(function () {
  const { $, $$, api, toast, el, card, grafDiv, kpis, tabla, seg, f, esc, col } = UI;

  const css = `
  .pl-resp{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;margin-bottom:14px}
  .pl-r{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px 18px;display:flex;flex-direction:column;gap:6px}
  .pl-r .q{font-size:11.5px;letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
  .pl-r .a{font-size:19px;line-height:1.25;font-weight:600;color:var(--text)}
  .pl-r .d{font-size:12.5px;color:var(--text-2);line-height:1.4}
  .pl-r.mal{border-color:color-mix(in srgb,var(--critical) 45%,var(--line))}
  .pl-r.mal .a{color:var(--critical)}
  .pl-r.bien .a{color:var(--s3)}
  .pl-ctl{display:flex;flex-wrap:wrap;gap:14px 22px;align-items:end;margin:4px 0 14px}
  .pl-ctl label{display:flex;flex-direction:column;gap:3px;font-size:11.5px;color:var(--text-2)}
  .pl-ctl input{background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:5px 9px;min-height:32px;width:96px;color:var(--text)}
  .pl-ev{display:flex;flex-wrap:wrap;gap:8px;align-items:end}
  .pl-ev input.f{width:140px}.pl-ev input.n{width:150px}.pl-ev select{background:var(--surface);border:1px solid var(--line-2);border-radius:8px;min-height:32px;padding:0 8px;color:var(--text)}
  .pl-chip{display:inline-flex;gap:6px;align-items:center;border-radius:999px;padding:3px 10px;font-size:12px;background:var(--surface-3);color:var(--text)}
  .pl-chip b{cursor:pointer;color:var(--muted)}
  .pl-st{display:inline-block;border-radius:999px;padding:1px 9px;font-size:11.5px}
  .pl-st.ok{background:color-mix(in srgb,var(--s3) 18%,transparent);color:var(--s3)}
  .pl-st.alerta{background:color-mix(in srgb,var(--warning) 24%,transparent);color:var(--text)}
  .pl-st.falta{background:color-mix(in srgb,var(--critical) 18%,transparent);color:var(--critical)}
  tr.pl-fin td{color:var(--muted)}
  .pl-det{padding:8px 14px;background:var(--surface-2);font-size:12.5px;color:var(--text-2)}
  .pl-ayuda{font-size:12.5px;color:var(--text-2);line-height:1.55}.pl-ayuda b{color:var(--text)}
  .pl-2{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:14px}
  `;
  document.head.append(el(`<style id="pl-css">${css}</style>`));

  const NF = (a, b) => new Intl.NumberFormat("es-AR", { minimumFractionDigits: a, maximumFractionDigits: b });
  const fu = v => v == null || isNaN(v) ? "–" : Math.abs(v) >= 1e6 ? NF(2, 2).format(v / 1e6) + " M USD" : NF(0, 0).format(v / 1e3) + " mil USD";
  const fd = s => new Date(String(s).slice(0, 10) + "T12:00").toLocaleDateString("es-AR", { weekday: "short", day: "2-digit", month: "2-digit" });
  const fdc = s => String(s || "").slice(8, 10) + "/" + String(s || "").slice(5, 7);
  const pct = v => v == null ? "–" : Math.round(v * 100) + " %";

  const S = { dias: 28, criterio: "prudente", centro: "mixto", caja: null, inv: null, fin: null, eventos: [], D: null };
  try { Object.assign(S, JSON.parse(localStorage.getItem("desab.plan") || "{}"), { D: null, eventos: [] }); } catch (e) { }
  S.centro = "causal";   // 07/11/2026: un solo número de caja, el de Tesorería › Proyección (caja por causa)
  const guardarLocal = () => { try { localStorage.setItem("desab.plan", JSON.stringify({ dias: S.dias, criterio: S.criterio, centro: S.centro, caja: S.caja, inv: S.inv, fin: S.fin })); } catch (e) { } };

  async function traer() {
    const q = new URLSearchParams({ dias: S.dias, criterio: S.criterio, centro: S.centro });
    if (S.caja != null) q.set("caja_min", S.caja);
    if (S.inv != null) q.set("tna_inv", S.inv);
    if (S.fin != null) q.set("tna_fin", S.fin);
    if (S.eventos.length) q.set("eventos", JSON.stringify(S.eventos));
    return api("/api/tesoreria/planificador?" + q.toString());
  }

  function respuestas(D) {
    const k = D.kpis, pr = D.parametros, v = D.ventanas[0];
    const falta = D.ventanas.length
      ? { cls: "mal", a: `Hay que conseguir hasta ${fu(D.faltante_max)}`,
          d: `Entre el ${fdc(v.desde)} y el ${fdc(v.hasta)} la caja queda por debajo de ${fu(pr.caja_min)}${D.ventanas.length > 1 ? ` (y ${D.ventanas.length - 1} ventana${D.ventanas.length > 2 ? "s" : ""} más)` : ""}. Tenerlo antes del ${fd(v.buscar_antes_de)}. Costo estimado de financiarse: ${fu(D.costo_total)}.${v.segura ? "" : " Sólo pasa si el período sale peor que lo esperado."}` }
      : { cls: "bien", a: `No hace falta buscar fondos`,
          d: `En las próximas ${Math.round(D.dias_horizonte / 7)} semanas la caja no baja de ${fu(D.criterio === "prudente" ? k.minimo_prudente : k.minimo)} (${D.criterio === "prudente" ? "peor caso razonable" : "esperado"}), contra una caja mínima de ${fu(pr.caja_min)}.` };
    const e7 = D.escalera.find(e => e.plazo === 7), e28 = D.escalera[D.escalera.length - 1];
    const libre = D.escalera.filter(e => e.libre > 0);
    const inv = libre.length
      ? { cls: "bien", a: `Hoy hay ${fu(e7 && e7.libre > 0 ? e7.libre : libre[0].libre)} para invertir`,
          d: e7 && e7.libre > 0 ? `A 7 días rinde unos ${fu(e7.rendimiento)}${e28 && e28.libre > 0 ? `; a ${e28.plazo} días quedan libres ${fu(e28.libre)}` : ""}. Tasa supuesta ${pct(pr.tna_inversion)} anual.` : `Sólo por ${libre[libre.length - 1].plazo} días o menos. Tasa supuesta ${pct(pr.tna_inversion)} anual.` }
      : { cls: "", a: "Hoy no hay excedente libre",
          d: D.oportunidades.length ? `El mejor momento para colocar es el ${fd(D.oportunidades[0].fecha)}: ${fu(D.oportunidades[0].libre)} a ${D.oportunidades[0].plazo} días.` : "Toda la caja está comprometida contra la caja mínima en este horizonte." };
    const cal = D.riesgo.calibracion, mej = (cal.detalle || []).find(x => x.bloque === cal.bloque);
    const conf = D.riesgo.ok
      ? { cls: "", a: mej ? `La banda acierta ${pct(mej.cobertura_14)} de las veces` : "Banda de riesgo calculada",
          d: mej ? `Probada con los últimos 12 meses: de cada 10 veces, ${Math.round(mej.cobertura_14 * 10)} la caja real quedó dentro del rango P10–P90 a dos semanas (el objetivo es 8).` : esc(cal.motivo || "") }
      : { cls: "mal", a: "Falta historia para medir el riesgo", d: "Tocá «Actualizar» para cargar la historia diaria de caja y banco. Mientras tanto la banda no se muestra." };
    return `<div class="pl-resp">${[["¿Cuándo busco fondos?", falta], ["¿Cuánto puedo invertir?", inv], ["¿Qué tan confiable es?", conf]].map(([q, r]) =>
      `<div class="pl-r ${r.cls}"><div class="q">${q}</div><div class="a">${r.a}</div><div class="d">${r.d}</div></div>`).join("")}</div>`;
  }

  function controles(D, root, repintar) {
    const pr = D.parametros, c = el(`<div class="pl-ctl"></div>`);
    const num = (t, id, val, tit) => el(`<label title="${esc(tit)}">${t}<input id="${id}" type="number" step="any" value="${val}"></label>`);
    c.append(seg([["28", "4 semanas"], ["42", "6 semanas"], ["56", "8 semanas"]], String(S.dias), v => { S.dias = +v; guardarLocal(); repintar(); }));
    c.append(seg([["prudente", "Prudente"], ["esperado", "Esperado"]], S.criterio, v => { S.criterio = v; guardarLocal(); repintar(); }));
    c.append(el(`<span style="font-size:12px;color:var(--text-2);align-self:center" title="La línea esperada es el saldo de bancos de Tesorería › Proyección: comprobantes y comportamiento real de cada cliente y proveedor. La franja sale de cuánto se aparta la caja real día a día.">Línea esperada: <b>Proyección de Tesorería</b> (saldo de bancos)</span>`));
    const ci = num("Caja mínima (M USD)", "pl-caja", (pr.caja_min / 1e6).toFixed(2), "Piso de caja que no se quiere perforar. Por defecto es la caja mínima de la plataforma.");
    const ii = num("Rinde inversión (% anual)", "pl-inv", (pr.tna_inversion * 100).toFixed(1), "Tasa nominal anual a la que se colocaría el excedente (plazo fijo o fondo). Supuesto: cargá la vigente.");
    const fi = num("Cuesta financiarse (% anual)", "pl-fin", (pr.tna_financiamiento * 100).toFixed(1), "Tasa nominal anual de la financiación que se buscaría. Supuesto: cargá la vigente.");
    [ci, ii, fi].forEach(x => c.append(x));
    let t; const dif = () => { clearTimeout(t); t = setTimeout(() => {
      S.caja = +$("#pl-caja", c).value * 1e6; S.inv = +$("#pl-inv", c).value / 100; S.fin = +$("#pl-fin", c).value / 100; guardarLocal(); repintar(); }, 450); };
    $$("input", c).forEach(i => i.oninput = dif);
    if (D.edita) { const g = el(`<button class="btn chico" title="Deja la caja mínima y las tasas como parámetros de la plataforma para todos">Guardar como estándar</button>`);
      g.onclick = async () => { try { await api("/api/tesoreria/parametros", { method: "POST", body: { colchon_minimo_usd: +$("#pl-caja", c).value * 1e6, tna_inversion: +$("#pl-inv", c).value / 100, tna_financiamiento: +$("#pl-fin", c).value / 100, _motivo: "Desde el planificador de caja" } }); S.caja = S.inv = S.fin = null; guardarLocal(); toast("Guardado como parámetros"); repintar(); } catch (e) { toast(e.message, 6000); } };
      c.append(g); }
    // movimientos para probar
    const ev = el(`<div class="pl-ev"><label>Probar un movimiento<input class="f" type="date"></label><label>Importe (M USD)<input class="m" type="number" step="any" placeholder="1,5" style="width:100px"></label>
      <select class="s"><option value="1">Entra</option><option value="-1">Sale</option></select><label>Nota<input class="n" type="text" maxlength="60" placeholder="ej. cobro de un cliente grande"></label><button class="btn chico">Agregar</button></div>`);
    $(".f", ev).value = D.dias[Math.min(7, D.dias.length - 1)].fecha;
    $("button", ev).onclick = () => { const fch = $(".f", ev).value, m = parseFloat($(".m", ev).value), s = +$(".s", ev).value;
      if (!fch || !(m > 0)) { toast("Poné fecha e importe mayor que cero."); return; }
      S.eventos.push({ fecha: fch, importe: s * m * 1e6, nota: $(".n", ev).value }); repintar(); };
    c.append(ev);
    if (S.eventos.length) c.append(el(`<div style="flex-basis:100%;display:flex;flex-wrap:wrap;gap:8px;align-items:center"><span class="lbl" style="font-size:12px;color:var(--text-2)">Movimientos de prueba (no se guardan):</span>${S.eventos.map((e, i) =>
      `<span class="pl-chip">${fdc(e.fecha)} · ${e.importe > 0 ? "+" : "−"}${fu(Math.abs(e.importe))}${e.nota ? " · " + esc(e.nota) : ""} <b data-i="${i}" title="Quitar">✕</b></span>`).join("")}</div>`));
    $$("b[data-i]", c).forEach(b => b.onclick = () => { S.eventos.splice(+b.dataset.i, 1); repintar(); });
    root.append(c);
  }

  function grafico(D, root) {
    const g = grafDiv("alto"), x = D.dias.map(d => d.fecha), cm = D.parametros.caja_min, R = D.riesgo.ok;
    root.append(card("Caja día por día", `Saldo al cierre de cada día (USD). La línea es lo esperado con lo ya comprometido; la franja, el rango probable (P10–P90); la línea roja, la caja mínima. Las zonas rojas son los tramos en que hay que tener fondos.`, g));
    const ref = D.centro !== "historia", series = [{ n: "Saldo esperado", d: D.dias.map(d => d.saldo), area: !R }].concat(ref ? [{ n: "Sólo ritmo histórico (referencia)", d: D.dias.map(d => d.historico), punteada: true, color: col("--muted") }] : []);
    const ch = G.lineas(g, { x, xFmt: fdc, xTip: fd, unidad: "M", series, limite: { n: "Caja mínima", v: cm },
      nota: j => { const d = D.dias[j]; const top = d.top.map(t => `${t.n} ${t.v > 0 ? "+" : ""}${fu(t.v)}`).join(" · ");
        return (d.habil ? "" : "No hábil. ") + `Entra ${fu(d.ingresos)} · sale ${fu(d.egresos)}` + (R ? ` · Rango probable ${fu(d.p10)} a ${fu(d.p90)}` : "") + (top ? ` · Se espera: ${top}` : "") + (D.eventos.some(e => e.fecha === d.fecha) ? " · Incluye un movimiento de prueba." : ""); } });
    if (!ch) return ch;
    // franja P10–P90 dibujada como polígono (las áreas apiladas fallan cuando el borde bajo es negativo)
    const opt = { series: ref ? [{}, {}, {}] : [{}, {}], legend: { data: ["Saldo esperado"].concat(ref ? ["Sólo ritmo histórico (referencia)"] : [], ["Caja mínima"]) } };
    if (D.ventanas.length) opt.series[0].markArea = { silent: true, itemStyle: { color: col("--critical"), opacity: .09 }, data: D.ventanas.map(v => [{ xAxis: v.desde }, { xAxis: v.hasta }]) };
    const todo = D.dias.flatMap(d => R ? [d.p10, d.p90, d.saldo] : [d.saldo]).concat([cm]), mn = Math.min(...todo), mx = Math.max(...todo), pad = (mx - mn) * .06 || 1;
    opt.yAxis = { min: mn - pad, max: mx + pad, scale: true };
    if (R) {
      opt.series.push({ type: "custom", name: "Rango probable (P10–P90)", z: 1, silent: true, data: [0], tooltip: { show: false }, itemStyle: { color: col("--s1") },
        renderItem: (_, api) => { const pts = D.dias.map((d, i) => api.coord([i, d.p90])).concat(D.dias.map((d, i) => api.coord([i, d.p10])).reverse());
          return { type: "polygon", shape: { points: pts }, style: { fill: col("--s1"), opacity: .13 } }; } });
      opt.legend.data.push("Rango probable (P10–P90)");
    }
    ch.setOption(opt);
    return ch;
  }

  function ventanas(D) {
    if (!D.ventanas.length) return card("Cuándo buscar fondos", "", `<div class="vacio">Ninguna ventana en este horizonte${D.criterio === "prudente" ? ", ni siquiera en el peor caso razonable" : ""}.</div>`);
    const filas = D.ventanas.map(v => ({ ...v }));
    return card("Cuándo buscar fondos", "Cada fila es un tramo seguido en que la caja queda por debajo del mínimo. «Tenerlo antes» deja días hábiles de margen para tramitarlo.",
      tabla([{ t: "Tramo", k: "desde", fmt: (_, v) => `<b>${fdc(v.desde)} a ${fdc(v.hasta)}</b><br><span class="mut" style="font-size:11.5px">${v.dias} días · ${v.segura ? "se espera" : "si sale mal"}</span>` },
        { t: "Falta como máximo", k: "faltante_max", fmt: (_, v) => `<b>${fu(v.faltante_max)}</b><br><span class="mut" style="font-size:11.5px">el ${fd(v.pico_fecha)}${v.cubre_linea ? " · lo cubre la línea" : ""}</span>` },
        { t: "Tenerlo antes del", k: "buscar_antes_de", fmt: fd }, { t: "Costo estimado", k: "costo_estimado", fmt: fu }], filas));
  }

  function inversion(D) {
    const g = grafDiv("medio"), E = D.escalera, pr = D.parametros;
    const c = card("Cuánto puedo invertir", `Fondos que se pueden colocar hoy por cada plazo sin quedar por debajo de la caja mínima (${D.criterio === "prudente" ? "contando el peor caso razonable" : "con lo esperado"}).`, g);
    if (!E.some(e => e.libre > 0)) { g.replaceWith(el(`<div class="vacio">No hay excedente libre hoy en ningún plazo.</div>`)); }
    else G.barras(g, { cats: E.map(e => e.plazo === 1 ? "1 día" : e.plazo + " días"), unidad: "M", series: [{ n: "Libre para invertir", d: E.map(e => e.libre), color: col("--s3") }],
      nota: j => E[j].libre > 0 ? `Colocado hasta el ${fdc(E[j].vence)} a ${pct(pr.tna_inversion)} anual rinde unos ${fu(E[j].rendimiento)}.` : "No hay excedente libre para este plazo." });
    if (D.en_caja_bancos != null) $(".cuerpo", c).append(el(`<div class="pl-ayuda" style="margin-top:8px">El saldo de hoy (${fu(D.saldo_hoy)}) incluye lo que ya está en inversiones líquidas. En caja y bancos hay <b>${fu(D.en_caja_bancos)}</b>${D.en_inversiones ? ` y ya están invertidos ${fu(D.en_inversiones)}` : ""}: sólo se puede colocar lo que está en caja y bancos.</div>`));
    if (D.oportunidades.length) $(".cuerpo", c).append(el(`<div class="pl-ayuda" style="margin-top:8px"><b>Mejores momentos para colocar:</b> ${D.oportunidades.map(o => `${fd(o.fecha)}: ${fu(o.libre)} a ${o.plazo} días (≈ ${fu(o.rendimiento)})`).join(" · ")}.</div>`));
    return c;
  }

  function tablaDias(D) {
    const filas = D.dias.map(d => ({ ...d, rango: D.riesgo.ok ? `${fu(d.p10)} a ${fu(d.p90)}` : "–" }));
    const t = tabla([{ t: "Día", k: "fecha", fmt: (v, r) => fd(v) + (r.habil ? "" : " ·") }, { t: "Entra", k: "ingresos", fmt: v => v > 0.5 ? fu(v) : "·" }, { t: "Sale", k: "egresos", fmt: v => v > 0.5 ? fu(v) : "·" },
      { t: "Saldo esperado", k: "saldo", fmt: fu, signo: true }, { t: "Rango probable", k: "rango" },
      { t: "Estado", k: "estado", fmt: v => `<span class="pl-st ${v}">${{ ok: "Holgado", alerta: "En riesgo", falta: "Falta" }[v]}</span>` }], filas,
      { alto: 520, clic: (r, tr) => { const nx = tr.nextElementSibling; if (nx && nx.classList.contains("pl-detr")) { nx.remove(); return; }
        tr.insertAdjacentHTML("afterend", `<tr class="pl-detr"><td colspan="6"><div class="pl-det">${r.top.length ? r.top.map(x => `${esc(x.n)}: <b>${x.v > 0 ? "+" : ""}${fu(x.v)}</b>`).join(" · ") : "Sin movimientos"}</div></td></tr>`); } });
    return card("Día por día", "Tocá un día para ver qué lo compone. «En riesgo» es un día en que el esperado alcanza pero el peor caso razonable no.", t);
  }

  function confianza(D) {
    const R = D.riesgo, cal = R.calibracion || {}, mej = (cal.detalle || []).find(x => x.bloque === cal.bloque), S_ = D.seguimiento;
    const g = grafDiv("medio");
    const calTxt = mej ? `Con los últimos 12 meses (${mej.origenes} puntos de partida) la banda contuvo la caja real el <b>${pct(mej.cobertura_7)}</b> de las veces a 7 días, <b>${pct(mej.cobertura_14)}</b> a 14 y <b>${pct(mej.cobertura_28)}</b> a 28 (el objetivo es 80 %). El error medio fue ${fu(mej.mae_7)} a 7 días y ${fu(mej.mae_28)} a 28.` : esc(cal.motivo || "Sin calibración todavía.");
    const c = card("Qué tan confiable es", "Cuánto se aparta la caja real de la proyección, y cómo se está comportando día a día.", `<div class="pl-ayuda">${calTxt}<br><br>
      <b>Cómo se calcula.</b> La historia diaria de caja y banco (${R.historia.dias || 0} días, hasta el ${R.historia.hasta ? fdc(R.historia.hasta) : "–"}) está partida por tipo de movimiento (cobranzas, valores depositados, proveedores, cheques propios, impuestos, sueldos, deuda y otros). <b>La franja de riesgo</b> sale de remuestrear bloques de ${R.bloque || 10} días hábiles reales, ajustados por la intensidad del mes (junio y julio mueven 3 veces más que noviembre). <b>La línea esperada</b> en modo Mixto toma de Tesorería lo firme (cheques propios, deuda, sueldos, impuestos y gastos de las reglas) y del ritmo histórico lo que depende de la actividad futura (cobranzas, proveedores); los cheques de terceros salen de la cartera, sin bajar del ritmo habitual. Dato importante: en 12 meses de prueba el ritmo histórico no le ganó a «cero» para el saldo neto (las entradas y salidas de DESAB se compensan), por eso el nivel de cada día es incierto y lo que se puede medir con rigor es la franja. La franja es conservadora: incluye todo el movimiento.</div>`);
    const cu = $(".cuerpo", c);
    if (S_.n > 0) { cu.append(el(`<div class="pl-ayuda" style="margin-top:12px"><b>Lo proyectado contra lo que pasó:</b> en los últimos ${S_.n} días con foto, el saldo proyectado el día anterior se apartó en promedio ${fu(S_.mae)} del real.</div>`)); cu.append(g);
      G.barras(g, { cats: S_.puntos.map(p => fdc(p.fecha)), unidad: "M", series: [{ n: "Proyectado", d: S_.puntos.map(p => p.proyectado), color: col("--s1") }, { n: "Real", d: S_.puntos.map(p => p.real), color: col("--s3") }], nota: j => `Diferencia: ${fu(S_.puntos[j].error)}` }); }
    else cu.append(el(`<div class="pl-ayuda" style="margin-top:12px"><b>Lo proyectado contra lo que pasó:</b> todavía no hay días para comparar. Aparece cuando haya fotos de dos días seguidos (se toma una por día hábil).</div>`));
    return c;
  }

  const ayuda = () => card("Cómo leerlo", "", `<div class="pl-ayuda"><b>Prudente</b> usa el borde bajo de la franja (P10: un día de cada diez la caja es peor que eso) para decidir. Es lo recomendable para buscar fondos con tiempo y para invertir sólo lo que sobra aun en un mal momento. <b>Esperado</b> usa la línea central.<br>
    La <b>línea esperada</b> es la misma que Tesorería › Proyección (saldo de bancos desde los comprobantes y el comportamiento real); acá se le suma el rango de riesgo y las decisiones de inversión y financiamiento.<br>
    <b>Probar un movimiento</b> suma un ingreso o egreso puntual (un cobro grande, un pago adelantado) y muestra al instante cómo cambian las ventanas y el excedente. No se guarda.<br>
    Las tasas son supuestos: cargá las vigentes y tocá «Guardar como estándar» para que las use todo el equipo.</div>`);

  async function render(raiz) {
    raiz.append(el(`<div class="no-validada" style="border-left:4px solid #B3261E;padding:10px 14px;margin:0 0 14px;background:transparent"><b style="color:#B3261E;letter-spacing:.06em">NO VALIDADA</b> · <b>Esta proyección no se usa para decidir.</b> Tiene cinco diferencias abiertas con el mayor: deudores 40,6 contra 111,7 M USD; certificados de granos 290 contra 0; cheques 3,3 contra 12,1; préstamos; proveedores vencidos supuestos pagados a 10 días. Se valida cuando las cinco quedan debajo del 2 % y Tesorería firma. Para decidir: la posición del día y el flujo de bancos conciliado (Caja diaria).</div>`));   // revisión 30/11/2026, punto 11
    const root = el(`<div></div>`); raiz.append(root);   // la vista se mueve a la página después: se repinta este contenedor
    const pintar = async () => {
      let D;
      try { D = await traer(); } catch (e) { root.innerHTML = `<div class="vacio">${esc(e.message)}</div>`; return; }
      if (D.vacio) { root.innerHTML = `<div class="vacio">${esc(D.mensaje)} Usá <b>Actualizar</b> para leer la base.</div>`; return actualizador(root, pintar); }
      S.D = D; root.innerHTML = "";
      const cab = el(`<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px"><div class="mut" style="font-size:12.5px;color:var(--text-2)">Foto del ${f.fecha(D.fecha)} · TC ${D.tc.toLocaleString("es-AR")} · hasta el ${f.fecha(D.hasta)}${D.demo ? ' · <span class="demo">DEMO</span>' : ""}</div></div>`);
      if (D.edita) { const b = el(`<button class="btn pri chico" title="Toma una foto nueva de la base y carga el día anterior en la historia (1 a 2 minutos)">↻ Actualizar</button>`);
        b.onclick = async () => { b.disabled = true; b.textContent = "Leyendo la base…"; try { const r = await api("/api/tesoreria/actualizar", { method: "POST", body: {} }); toast(`Foto del ${f.fecha(r.fecha)} cargada`, 5000); pintar(); } catch (e) { toast(e.message, 9000); b.disabled = false; b.textContent = "↻ Actualizar"; } };
        cab.append(b); }
      root.append(cab);
      if (D.centro === "partidas" && !D.proyeccion_validada) root.append(el(`<div class="aviso err"><b>Proyección en revisión.</b> Con «Sólo compromisos» el centro usa la proyección de Tesorería tal cual, y esa todavía no concilia con el mayor: los proveedores vencidos suman más de 100 millones de USD a pagar en 6 meses, contra unos 16 millones de pagos reales en el mismo plazo. Usá «Mixto» o «Sólo historia» mientras se valida.</div>`));
      root.insertAdjacentHTML("beforeend", respuestas(D));
      controles(D, root, pintar);
      grafico(D, root);
      const fila = el(`<div style="display:grid;gap:14px;margin-top:14px"></div>`); fila.append(ventanas(D), inversion(D)); root.append(fila);
      const r2 = el(`<div style="display:grid;gap:14px;margin-top:14px"></div>`); r2.append(tablaDias(D), confianza(D), ayuda()); root.append(r2);
    };
    await pintar();
  }
  function actualizador() { }

  UI.vista({ id: "teso-planificador", grupo: "Tesorería", titulo: "Planificador de caja", icono: "calendario", filtros: [],
    sub: "Caja día por día a 4 semanas o más: cuándo buscar fondos y cuánto se puede invertir", render });
})();
