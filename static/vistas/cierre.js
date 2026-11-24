/* Cierre contable anual: el ejercicio medido de cuatro formas (libros, nominal, reexpresado según la RT 54 y en dólares) con
   sus puentes y la gestión (Etapa 1), y los estados contables RT 54 con comparativo, anexos, notas, ajustes de cierre y el
   Excel para el contador (Etapa 2). */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, seg, toast, col } = UI;
  const ar = x => x == null ? "–" : "$ " + f.N(x / 1e6, 0) + " M";            // pesos en millones
  const ard = x => x == null ? "–" : (x > 0 ? "+" : "") + f.N(x / 1e6, 0);
  const us = x => x == null ? "–" : "USD " + f.usd(x);
  const pct = x => x == null ? "–" : f.P(x, 1);
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const aviso = (t, c = "info") => el(`<div class="aviso ${c}">${t}</div>`);
  const tip = (t, d, fo) => `<span class="tipi" data-tip-t="${esc(t)}" data-tip="${esc(d)}" data-tip-f="${esc(fo || "")}">${esc(t)}</span>`;

  // ====================================================================== normativa con cita (RAG oficial desab-legislacion)
  // abrirNorma({clave}) usa los temas fijos de cierre/normativa.py (rubros, líneas del ER, estados); {q, dominio} busca libre.
  function ventanaN() {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ficha" style="max-width:980px"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", k); };
    const k = e => { if (e.key === "Escape") cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar; velo.onclick = e => { if (e.target === velo) cerrar(); }; document.addEventListener("keydown", k);
    return velo.querySelector(".dr-cuerpo");
  }
  const nd = (v, d) => v == null ? "–" : Number(v).toLocaleString("es-AR", { minimumFractionDigits: d, maximumFractionDigits: d });
  const etiquetaArt = a => /^(art|párr|parr|punto|pág|hoja|bloque|anexo|cap|resol|vistos|introd)/i.test(a) ? a : "art. " + a;
  function resultadosNorma(R, dest) {
    dest.innerHTML = "";
    if (R.disponible === false) { dest.append(aviso(esc(R.aviso || "El RAG de legislación no está instalado en este servidor."), "")); return; }
    const rs = R.resultados || [];
    if (!rs.length) { dest.append(aviso("No hay normas pertinentes en el RAG para esta consulta. Probá con otros términos.", "")); return; }
    rs.forEach(x => {
      const b = el(`<div class="card" style="padding:10px 12px;margin:6px 0">
        <div style="font-weight:600">${esc(x.norma)}${x.articulo ? ` · <span class="mut">${esc(etiquetaArt(x.articulo))}</span>` : ""}</div>
        <div class="mut" style="font-size:12px;margin:2px 0 6px">${esc(x.jurisdiccion || "")} · vigente desde ${esc(x.vigente_desde || "s/d")}${x.vigente_hasta ? " hasta " + esc(x.vigente_hasta) : ""} · descargado el ${esc(x.fecha_descarga || "s/d")}</div>
        <div style="font-size:13px;white-space:pre-wrap">${esc(x.extracto || "")}</div>
        <div style="display:flex;gap:10px;margin-top:6px;flex-wrap:wrap"><button class="btn">Leer completo</button>${x.url_oficial ? `<a class="btn" target="_blank" rel="noopener" href="${esc(x.url_oficial)}">Texto oficial</a>` : ""}
          <span class="mut" style="font-size:11px;align-self:center">Cita: ${esc(x.cita)}</span></div><div class="leer"></div></div>`);
      b.querySelector("button").onclick = async () => {
        const z = b.querySelector(".leer"); z.innerHTML = '<div class="cargando">Leyendo…</div>';
        try {
          const L = await api(`/api/cierre/normativa/leer?id=${encodeURIComponent(x.norma_id)}&articulo=${encodeURIComponent(x.articulo || "")}`);
          const t = L.texto || (L.fragmentos || []).map(q => (q.articulo ? etiquetaArt(q.articulo) + ". " : "") + (q.texto || "")).join("\n\n") || JSON.stringify(L.indice || L, null, 1);
          z.innerHTML = `<div style="white-space:pre-wrap;font-size:13px;border-top:1px solid #e3e6ea;margin-top:8px;padding-top:8px;max-height:420px;overflow:auto">${esc(t)}</div>`;
        } catch (e) { z.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; }
      };
      dest.append(b);
    });
  }
  async function abrirNorma(o) {
    const c = ventanaN();
    c.append(el(`<div><h3 style="margin:0 0 4px">${esc(o.titulo || o.clave || "Normativa")}</h3><p class="mut" style="margin:0 0 8px;font-size:12px">Texto oficial con cita (FACPCE, CPCE, LGS e impuestos) del RAG de legislación de DESAB. La norma vigente va primero; el material de apoyo y las copias de los consejos, después.</p></div>`));
    const z = el('<div class="cargando">Buscando la norma…</div>'); c.append(z);
    try {
      let R = o.clave ? await api(`/api/cierre/normativa/tema?clave=${encodeURIComponent(o.clave)}`) : null;
      if (!R || R.error) R = await api(`/api/cierre/normativa/buscar?q=${encodeURIComponent(o.q || "RT 54 " + (o.clave || ""))}&dominio=${encodeURIComponent(o.dominio || "contable")}`);
      z.className = ""; resultadosNorma(R, z);
    } catch (e) { z.className = ""; z.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; }
  }
  async function pintarNormativa(zona, cierre) {
    const T = await api("/api/cierre/normativa/temas");
    if (!T.disponible) zona.append(aviso("El RAG de legislación no está instalado en este servidor: los índices siguen con la última tabla cargada.", ""));
    // índices FACPCE
    const ic = el('<div class="cargando">Leyendo la serie FACPCE…</div>');
    zona.append(card("Índices FACPCE para reexpresar (Res. JG 539/18)", "La serie oficial que publica la FACPCE se baja cada lunes al RAG y la plataforma la toma sola.", ic));
    const pintarI = async (desde, hasta) => {
      const I = await api(`/api/cierre/indices?${desde ? "desde=" + desde + "&" : ""}${hasta ? "hasta=" + hasta : ""}`);
      ic.className = ""; ic.innerHTML = "";
      const d = el(`<input type="month" value="${I.desde}">`), h = el(`<input type="month" value="${I.hasta}">`);
      const b = el(`<button class="btn">Calcular</button>`); b.onclick = () => pintarI(d.value, h.value);
      const bar = el(`<div class="fila" style="gap:10px;align-items:end;flex-wrap:wrap;margin-bottom:8px"></div>`);
      bar.append(el('<span class="mut">Mes de origen</span>'), d, el('<span class="mut">Mes de cierre</span>'), h, b);
      ic.append(bar, el(kpis([
        { t: "Coeficiente", v: nd(I.coeficiente, 6), s: `índice ${I.hasta} ÷ índice ${I.desde}` },
        { t: "Inflación del período", v: I.coeficiente == null ? "–" : pct(I.coeficiente - 1), s: `${I.desde} a ${I.hasta}` },
        { t: "Inflación de 3 años al cierre", v: pct(I.contexto.inflacion_3_anios), s: I.contexto.obligatoria ? "supera el 100 %: reexpresión obligatoria" : "no supera el 100 %" },
        { t: "Último índice publicado", v: I.ultimo_publicado, s: "los meses posteriores quedan provisorios" }].map(k => ({ l: k.t, v: k.v, s: k.s })))));
      const fl = I.serie.slice(-13).reverse().map(x => ({ mes: x.mes, indice: x.indice, var: x.var_mensual }));
      ic.append(tabla([{ t: "Mes", k: "mes" }, { t: "Índice", k: "indice", fmt: v => nd(v, 4) }, { t: "Variación mensual", k: "var", fmt: pct }], fl));
      ic.append(el(`<p class="mut" style="font-size:11px;margin-top:6px">Fórmula: ${esc(I.formula)}. Fuente: ${esc(I.cita || I.fuente)}</p>`));
    };
    try { await pintarI(null, cierre || null); } catch (e) { ic.className = ""; ic.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; }
    // temas y búsqueda libre
    const res = el("<div></div>");
    const caja = el(`<input type="search" placeholder="Buscar en la normativa (p. ej. «RT 54 bienes de uso revaluación», «legalización CPCECABA»)" style="flex:1;min-width:280px">`);
    const dom = el(`<select><option value="contable">Normas contables (FACPCE y CPCE)</option><option value="societario">Sociedades (LGS, IGJ)</option><option value="impositivo_nacional">Impuestos nacionales</option><option value="">Todo</option></select>`);
    const ir = el(`<button class="btn pri">Buscar</button>`);
    const buscarL = async () => {
      if (!caja.value.trim()) return; res.innerHTML = '<div class="cargando">Buscando…</div>';
      try { resultadosNorma(await api(`/api/cierre/normativa/buscar?q=${encodeURIComponent(caja.value)}&dominio=${encodeURIComponent(dom.value)}&k=8`), res); } catch (e) { res.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; }
    };
    ir.onclick = buscarL; caja.onkeydown = e => { if (e.key === "Enter") buscarL(); };
    const bus = el(`<div class="fila" style="gap:8px;flex-wrap:wrap;margin-bottom:8px"></div>`); bus.append(caja, dom, ir);
    const chips = el(`<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px"></div>`);
    (T.temas || []).filter(t => /^[a-z_]+$/.test(t.clave)).forEach(t => {
      const b = el(`<button class="btn">${esc(t.titulo)}</button>`);
      b.onclick = async () => { res.innerHTML = '<div class="cargando">Buscando…</div>'; try { resultadosNorma(await api(`/api/cierre/normativa/tema?clave=${t.clave}`), res); } catch (e) { res.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; } };
      chips.append(b);
    });
    const cont = el("<div></div>"); cont.append(bus, chips, res);
    zona.append(card("Normativa del cierre", "Tocá un tema o buscá. Cada resultado trae la cita: norma, párrafo o artículo, vigencia, link oficial y fecha de descarga. En los estados, tocá un rubro para ver la norma que lo rige.", cont));
  }

  // rubros y líneas con los nombres y el orden de los estados contables de DESAB (RT 54); deben coincidir con cierre/rubros.py
  const RFT = "Resultados financieros y por tenencia (incluido el RECPAM)";
  const ER = ["Ventas netas de bienes y servicios", "Costo de bienes vendidos y servicios prestados", "Comisiones por operaciones de cuenta y orden",
    "Resultado bruto de ventas y servicios", "Otros resultados por ventas de bienes y servicios", "Ganancia bruta",
    "Gastos de comercialización", "Gastos de administración", "Gastos de logística",
    "Resultado por participaciones en subsidiarias, asociadas y negocios conjuntos", RFT, "Otros ingresos y egresos",
    "Resultado antes de impuestos", "Impuesto a las ganancias", "Resultado del ejercicio"];
  const ESP = [["AC", "Activo corriente", ["Caja y bancos", "Inversiones financieras", "Cuentas por cobrar a clientes en moneda", "Créditos impositivos",
      "Otras cuentas por cobrar en moneda", "Bienes de cambio"]],
    ["ANC", "Activo no corriente", ["Bienes de uso", "Activos intangibles", "Participaciones en subsidiarias, asociadas y negocios conjuntos",
      "Otras cuentas por cobrar no corrientes"]],
    ["PC", "Pasivo corriente", ["Proveedores de bienes y servicios", "Préstamos y otros pasivos financieros", "Deudas fiscales",
      "Deudas laborales y previsionales", "Otras deudas"]],
    ["PNC", "Pasivo no corriente", ["Préstamos y otros pasivos financieros no corrientes", "Deudas fiscales no corrientes", "Otras deudas no corrientes"]],
    ["PN", "Patrimonio neto", ["Capital suscripto", "Ajuste de capital", "Reserva legal", "Reserva voluntaria", "Resultados no asignados", "Resultado del ejercicio"]]];
  const TOT = l => /^(Resultado bruto|Ganancia bruta|Resultado antes|Resultado del ejercicio)/.test(l);
  let EJS = null, EJ = null, BASE = "reexpresado";

  async function ejercicios() {
    EJS = EJS || await api("/api/cierre/ejercicios");
    if (!EJ && EJS.ejercicios.length) { const c = EJS.ejercicios.filter(e => e.cerrado); EJ = (c.length ? c[c.length - 1] : EJS.ejercicios[EJS.ejercicios.length - 1]).ej; }
    return EJS;
  }
  function selector(onCambio) {
    const ops = EJS.ejercicios.slice(-8).map(e => [String(e.ej), `EJ${String(e.ej).slice(2)}${e.cerrado ? "" : " (abierto)"}`]);
    return seg(ops, String(EJ), v => { EJ = +v; onCambio(); });
  }
  function sinDatos(root) {
    root.append(card("Todavía no se leyó la contabilidad", "", el(`<div><p>${esc(EJS.mensaje || "")}</p><button class="btn pri" id="leer">Leer la contabilidad del ERP</button></div>`)));
    root.querySelector("#leer").onclick = leer;
  }
  async function leer() {
    await api("/api/cierre/extraer", { method: "POST", body: {} });
    toast("Leyendo la contabilidad del ERP: tarda de 2 a 15 minutos. Volvé a abrir la pantalla al terminar.");
  }
  const contexto = c => c ? aviso(`Inflación de los últimos 3 años al cierre: <b>${pct(c.inflacion_3_anios)}</b> (${c.obligatoria ? "supera el 100 %: la reexpresión es <b>obligatoria</b>" : "no supera el 100 %"}) · del último año: ${pct(c.inflacion_anual)} · índice: ${esc(c.fuente)}${c.oficial ? "" : ". Desde 2017 coincide con la serie de la FACPCE (IPC nacional); si alguna partida tiene origen anterior, cargá la tabla oficial en trabajo/cierre/indices_facpce.csv."}`, c.oficial ? "info" : "") : el("<div></div>");

  // ====================================================================== Etapa 1: el puente
  UI.vista({ id: "cierre-puente", grupo: "Cierre y reporting", modulo: "cierre", titulo: "Gestión y contabilidad: el puente",
    sub: "El mismo ejercicio medido en libros, en pesos reexpresados (RT 54) y en dólares, contra la gestión: qué explica cada diferencia", icono: "tabla", filtros: [],
    render: async root => {
      await ejercicios();
      if (!EJS.ejercicios.length) return sinDatos(root);
      const cab = el(`<div class="fila" style="align-items:center;gap:10px;margin-bottom:6px"><span class="mut">Ejercicio</span></div>`);
      root.append(cab);
      cab.append(selector(() => UI.rutear()));
      const cuerpo = el('<div class="cargando">Midiendo el ejercicio de cuatro formas… (10 a 20 segundos la primera vez)</div>');
      root.append(cuerpo);
      let P;
      try { P = await api(`/api/cierre/puente?ej=${EJ}`); } catch (e) { cuerpo.className = ""; cuerpo.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; return; }
      cuerpo.className = ""; cuerpo.innerHTML = "";
      const L = (m, k) => m && m.er ? m.er.lineas[k] : null;
      const reg = P.registrado, nom = P.nominal, rx = P.reexpresado, du = P.dolares.error ? null : P.dolares, ge = P.gestion || {}, gc = P.gestion_vs_contable || {}, pv = P.pesos_vs_dolares || {};
      cuerpo.append(contexto(P.contexto));
      cuerpo.insertAdjacentHTML("beforeend", kpis([
        { l: "Resultado en libros", v: ar(L(reg, "Resultado del ejercicio")), s: "con el ajuste por inflación que registró la empresa" },
        { l: "Resultado reexpresado (RT 54)", v: ar(L(rx, "Resultado del ejercicio")), s: `RECPAM ${ar(rx.recpam)} · moneda de ${f.mes(P.cierre)}`, tono: L(rx, "Resultado del ejercicio") < 0 ? "neg" : "" },
        { l: "Resultado en dólares", v: du ? us(L(du, "Resultado del ejercicio")) : "–", s: "método temporal (contabilidad)" },
        { l: "Resultado de gestión", v: us(ge.resultado_neto), s: `EVA ${us(ge.eva)}`, tono: (ge.eva || 0) < 0 ? "neg" : "" },
        { l: "Margen neto contable", v: pct(gc.margen_neto_contable), s: "resultado ÷ ventas, en dólares" },
        { l: "Margen EVA", v: pct(gc.margen_eva), s: "después de pagar todo el capital", tono: (gc.margen_eva || 0) < 0 ? "neg" : "" }]));

      // las cuatro mediciones
      const filas = ER.map(k => ({ n: k, reg: L(reg, k), nom: L(nom, k), rx: L(rx, k), us: du ? L(du, k) : null, tot: TOT(k) }));
      const T = (m, k) => m ? m.tot[k] : null;
      ["Activo", "Pasivo", "Patrimonio neto"].forEach(k => filas.push({ n: k, reg: T(reg, k), nom: T(nom, k), rx: T(rx, k), us: du ? T(du, k) : null, tot: true, sec: true }));
      cuerpo.append(card("El ejercicio medido de cuatro formas",
        "Libros: como está registrado, con el ajuste por inflación de la empresa. Nominal: los mismos asientos sin el ajuste por inflación. Reexpresado: la reexpresión propia de la plataforma a moneda de cierre (RT 54). Dólares: monetarias al cambio de cierre, no monetarias y resultados al dólar de cada asiento.",
        tabla([{ t: "Concepto", k: "n" }, { t: tip("Libros", "La contabilidad como está registrada en el ERP, incluido el ajuste por inflación que asentó la empresa.", "Asientos normales + ajuste por inflación (sin apertura ni cierre)"), k: "reg", fmt: ar, signo: 1 },
          { t: tip("Nominal", "Los mismos asientos sin el ajuste por inflación: pesos de cada mes, sin homogeneizar.", "Libros − asientos de ajuste por inflación"), k: "nom", fmt: ar, signo: 1 },
          { t: tip("Reexpresado RT 54", "Cada partida no monetaria y cada resultado llevados a la moneda del cierre con el índice; el RECPAM sale de la posición monetaria mes a mes.", "importe × índice del cierre ÷ índice del mes de origen"), k: "rx", fmt: ar, signo: 1 },
          { t: tip("Dólares", "Contabilidad en dólares por el método temporal: lo que da el negocio medido en la moneda en la que opera.", "monetarias ÷ cambio de cierre; no monetarias y resultados al dólar de cada asiento"), k: "us", fmt: us, signo: 1 }], filas, { tot: r => r.tot, sec: r => r.sec })));

      // control del ajuste registrado
      const ca = P.control_axi;
      const rr = Object.entries(ca.rubros).filter(([, v]) => Math.abs(v.registrado) > 1 || Math.abs(v.reexpresado) > 1)
        .map(([k, v]) => ({ n: k, reg: v.registrado, rx: v.reexpresado, d: v.reexpresado - v.registrado, p: v.registrado ? v.reexpresado / v.registrado - 1 : null }));
      cuerpo.append(fila(
        card("Control del ajuste por inflación registrado", "Libros contra la reexpresión propia, rubro por rubro. Una diferencia grande no es necesariamente un error de la empresa: es un punto para revisar con el contador.",
          tabla([{ t: "Rubro", k: "n" }, { t: "Libros", k: "reg", fmt: ar }, { t: "Reexpresado", k: "rx", fmt: ar }, { t: "Diferencia", k: "d", fmt: ard, signo: 1 }, { t: "%", k: "p", fmt: pct }], rr)),
        card("El RECPAM", "Resultado por exposición a la inflación: lo que gana una empresa con más deudas que créditos en pesos (y pierde la que tiene más créditos).",
          el(`<div style="display:grid;gap:8px;font-size:14px">
            <div class="kpi"><div class="l">${tip("RECPAM registrado por la empresa", "El RECPAM que figura en los libros del ejercicio.", "Cuentas RECPAM / reexpresión de los asientos de ajuste")}</div><div class="v">${ar(ca.recpam_registrado)}</div></div>
            <div class="kpi"><div class="l">${tip("RECPAM de la reexpresión propia", "Posición monetaria neta de cada mes × inflación del mes, llevada a moneda de cierre (método directo). Coincide con el que sale por diferencia del balance reexpresado.", "Σ − posición monetaria × inflación del mes × coeficiente al cierre")}</div><div class="v">${ar(ca.recpam_propio)}</div></div>
            <div class="mut">Patrimonio en libros ${ar(ca.pn_registrado)} · reexpresado ${ar(ca.pn_reexpresado)} · resultado en libros ${ar(ca.resultado_registrado)} · reexpresado ${ar(ca.resultado_reexpresado)}.</div></div>`))));

      // pesos contra dólares y gestión contra contabilidad
      cuerpo.append(fila(
        card("Pesos reexpresados contra dólares", "Los dos dan el mismo resultado sólo si el dólar acompaña a la inflación. Lo que los separa es el tipo de cambio real.",
          tabla([{ t: "Concepto", k: "n" }, { t: "Importe", k: "v", fmt: us, signo: 1 }], [
            { n: "Resultado reexpresado, en dólares de cierre", v: pv.resultado_pesos_al_cierre_en_usd },
            { n: "Resultado en dólares (método temporal)", v: pv.resultado_dolares },
            { n: "Efecto del tipo de cambio real", v: pv.efecto_tipo_de_cambio_real },
            { n: "RECPAM, en dólares", v: pv.recpam_en_usd },
            { n: "Remedición de las partidas en pesos (el «RECPAM» en dólares)", v: pv.remedicion_usd },
            { n: "Patrimonio reexpresado, en dólares", v: pv.pn_pesos_en_usd }, { n: "Patrimonio en dólares", v: pv.pn_dolares }])),
        card("Gestión contra contabilidad, en dólares", "La gestión mide el costo por kardex, separa las rentas de la macro y cobra el capital (EVA). El estado de resultados no ve el costo del capital propio ni cuánto capital hizo falta para vender.",
          tabla([{ t: "Concepto", k: "n" }, { t: "USD", k: "v", fmt: us, signo: 1 }], [
            { n: "Ventas (gestión)", v: gc.ventas_gestion }, { n: "Ventas (contabilidad en dólares)", v: gc.ventas_contables_usd },
            { n: "Resultado neto (gestión)", v: gc.resultado_gestion }, { n: "Resultado neto (contabilidad en dólares)", v: gc.resultado_contable_usd },
            { n: "Diferencia de método de conversión", v: gc.metodo_de_conversion },
            { n: "Costo contable − costo por kardex (antes de impuestos)", v: gc.ajuste_costo_kardex },
            { n: "Rentas de la macro dentro del resultado", v: gc.rentas_macro },
            { n: "Interés de proveedores reclasificado (no cambia el resultado)", v: gc.interes_proveedores_reclasificado },
            { n: "NOPAT", v: gc.nopat }, { n: "EVA", v: gc.eva }]))));

      // historia
      const hcuerpo = el(`<div><button class="btn" id="hist">Calcular la historia de todos los ejercicios</button><span class="mut" style="margin-left:8px">tarda unos minutos la primera vez</span></div>`);
      cuerpo.append(card("Historia: resultado en libros, reexpresado, en dólares y de gestión", "Todo en dólares (los pesos ÷ cambio de cierre de cada ejercicio).", hcuerpo));
      hcuerpo.querySelector("#hist").onclick = async () => {
        hcuerpo.innerHTML = '<div class="cargando">Calculando cada ejercicio…</div>';
        try {
          const H = (await api("/api/cierre/historia")).filas.filter(h => !h.error && h.tc);
          hcuerpo.innerHTML = "";
          const g = grafDiv(); hcuerpo.append(g);
          G.lineas(g, { x: H.map(h => "EJ" + String(h.ej).slice(2)), unidad: "M", cero: true, series: [
            { n: "Libros", d: H.map(h => h.rn_libros / h.tc) }, { n: "Reexpresado RT 54", d: H.map(h => h.rn_reexpresado / h.tc) },
            { n: "Dólares (temporal)", d: H.map(h => h.rn_usd) }, { n: "Gestión", d: H.map(h => h.rn_gestion) }, { n: "EVA", d: H.map(h => h.eva), punteada: true }] });
          hcuerpo.append(tabla([{ t: "Ejercicio", k: "n" }, { t: "Inflación", k: "inf", fmt: pct }, { t: "Libros", k: "a", fmt: us, signo: 1 }, { t: "Reexpresado", k: "b", fmt: us, signo: 1 },
            { t: "Dólares", k: "c", fmt: us, signo: 1 }, { t: "Gestión", k: "d", fmt: us, signo: 1 }, { t: "RECPAM", k: "e", fmt: us, signo: 1 }, { t: "Remedición", k: "r", fmt: us, signo: 1 }, { t: "Efecto TCR", k: "t", fmt: us, signo: 1 }, { t: "EVA", k: "v", fmt: us, signo: 1 }],
            H.map(h => ({ n: "EJ" + String(h.ej).slice(2), inf: h.inflacion, a: h.rn_libros / h.tc, b: h.rn_reexpresado / h.tc, c: h.rn_usd, d: h.rn_gestion, e: h.recpam / h.tc, r: h.remedicion_usd, t: h.efecto_tcr, v: h.eva }))));
        } catch (e) { hcuerpo.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; }
      };
      cuerpo.append(card("Cómo leer el puente", "", `<ul class="t2" style="line-height:1.6;margin:0">
        <li><b>Margen neto contra margen EVA.</b> El margen neto no cobra el capital del dueño ni ve cuánto capital hizo falta para vender; el EVA sí. En DESAB cada dólar vendido inmoviliza unos 42 centavos de capital por la cobranza a 105 días: esa diferencia es la que no aparece en el estado de resultados.</li>
        <li><b>RECPAM y dólares.</b> En pesos reexpresados, las partidas monetarias en pesos pierden la inflación (RECPAM). En dólares, las mismas partidas pierden la devaluación (remedición). Coinciden si el tipo de cambio real se mantiene; la diferencia es el efecto del tipo de cambio real.</li>
        <li><b>Pesos o dólares.</b> Los estados contables legales van en pesos reexpresados (RT 54); la gestión de un negocio en dólares se lee en dólares. Este puente es la conciliación entre las dos.</li></ul>`));
    } });

  // ====================================================================== Etapa 2: estados contables RT 54
  UI.vista({ id: "cierre-estados", grupo: "Cierre y reporting", modulo: "cierre", titulo: "Estados contables (RT 54)",
    sub: "Borrador del cierre anual en moneda de cierre con comparativo, anexos, notas, ajustes de cierre y controles, para el contador que firma", icono: "tabla", filtros: [],
    render: async root => {
      await ejercicios();
      if (!EJS.ejercicios.length) return sinDatos(root);
      const cab = el(`<div class="fila" style="align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px"></div>`);
      root.append(cab);
      cab.append(selector(() => UI.rutear()));
      cab.append(seg([["reexpresado", "Reexpresión RT 54 (plataforma)"], ["libros", "Libros de la empresa"]], BASE, v => { BASE = v; UI.rutear(); }));
      const xl = el(`<a class="btn pri" href="/api/cierre/excel?ej=${EJ}&base=${BASE}">Excel para el contador</a>`);
      const leerB = el(`<button class="btn">Volver a leer la contabilidad</button>`); leerB.onclick = leer;
      cab.append(xl, leerB);
      const cuerpo = el('<div class="cargando">Armando los estados…</div>');
      root.append(cuerpo);
      let E;
      try { E = await api(`/api/cierre/estados?ej=${EJ}&base=${BASE}`); } catch (e) { cuerpo.className = ""; cuerpo.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; return; }
      cuerpo.className = ""; cuerpo.innerHTML = "";
      cuerpo.append(contexto(E.contexto));
      const k = E.control;
      cuerpo.append(el(`<div class="fila" style="gap:8px;flex-wrap:wrap;margin:6px 0 10px">
        <span class="chip ${k.balance_cierra ? "ok" : "no"}">${k.balance_cierra ? "El balance cierra" : "El balance NO cierra"}</span>
        <span class="chip ${k.recpam_cuadra ? "ok" : "av"}">RECPAM por diferencia ${k.recpam_cuadra ? "=" : "≠"} RECPAM directo</span>
        <span class="chip ${Math.abs(k.dif_pn_pct || 0) < 0.05 ? "ok" : "av"}">Patrimonio libros ${ar(k.pn_libros)} · reexpresado ${ar(k.pn_reexpresado)}</span>
        <span class="chip av">Borrador: lo revisa y firma el contador público</span></div>`));
      const ant = E.anterior || { esp: {}, er: {} };
      const pes = [["esp", "Situación patrimonial"], ["er", "Resultados"], ["eepn", "Evolución del patrimonio"], ["efe", "Flujo de efectivo"], ["anexos", "Anexos"], ["notas", "Notas"], ["ajustes", "Ajustes de cierre"], ["impdif", "Impuesto diferido"], ["mapeo", "Mapeo de cuentas"], ["ind", "Indicadores"], ["norma", "Normativa e índices"]];
      const zona = el("<div></div>");
      const pintar = p => {
        zona.innerHTML = "";
        if (p === "norma") { pintarNormativa(zona, E.cierre); return; }
        if (p === "esp") {
          const fl = [];
          ESP.forEach(([s, nom, rs]) => {
            fl.push({ n: nom.toUpperCase(), sec: true });
            rs.forEach(r => fl.push({ n: r, a: E.esp[r], b: ant.esp[r] }));
            fl.push({ n: "Total " + nom.toLowerCase(), a: E.tot[nom], b: (E.tot_anterior || {})[nom], tot: true });
          });
          fl.push({ n: "TOTAL DEL ACTIVO", a: E.tot.Activo, b: (E.tot_anterior || {}).Activo, tot: true }, { n: "TOTAL DEL PASIVO Y PATRIMONIO", a: E.tot.Pasivo + E.tot["Patrimonio neto"], b: E.tot_anterior ? E.tot_anterior.Pasivo + E.tot_anterior["Patrimonio neto"] : null, tot: true });
          zona.append(card(`Estado de situación patrimonial al ${f.fecha(E.cierre + "-30")}`, "Pesos en moneda de cierre. El comparativo es el ejercicio anterior reexpresado a esta moneda.",
            tabla([{ t: "Rubro", k: "n" }, { t: "Ejercicio", k: "a", fmt: ar }, { t: "Anterior", k: "b", fmt: ar }], fl, { tot: r => r.tot, sec: r => r.sec,
              clic: r => { if (!r.sec && !r.tot) abrirNorma({ clave: r.n, titulo: "Norma aplicable · " + r.n }); } })));
          zona.append(el('<p class="mut" style="font-size:12px">Tocá un rubro para ver la norma que lo rige (RT 54 y normas FACPCE, con cita).</p>'));
        } else if (p === "er") {
          const fl = ER.map(l => ({ n: l, a: E.er[l], b: ant.er[l], tot: TOT(l) }));
          const fi = Object.entries(E.financieros || {}).filter(([, v]) => v != null && Math.abs(v) > 1).map(([n, v]) => ({ n, a: v }));
          zona.append(fila(card("Estado de resultados", "Por función. El RECPAM está dentro de los resultados financieros y por tenencia.",
            tabla([{ t: "Concepto", k: "n" }, { t: "Ejercicio", k: "a", fmt: ar, signo: 1 }, { t: "Anterior", k: "b", fmt: ar, signo: 1 }], fl, { tot: r => r.tot,
              clic: r => { if (!r.tot) abrirNorma({ clave: r.n, titulo: "Norma aplicable · " + r.n }); } })),
            card(RFT, "Apertura (para la nota).", tabla([{ t: "Concepto", k: "n" }, { t: "Importe", k: "a", fmt: ar, signo: 1 }], fi))));
        } else if (p === "eepn") {
          const ee = E.eepn;
          zona.append(card("Estado de evolución del patrimonio neto", "Moneda de cierre. «Reexpresión y diferencias de medición» muestra lo que no explican los movimientos ni el resultado: si no es cero, hay que revisarlo.",
            tabla([{ t: "Concepto", k: "concepto" }, ...ee.columnas.map(c => ({ t: c, k: c, fmt: ar })), { t: "Total", k: "Total", fmt: ar }], ee.filas, { tot: r => /^Saldos/.test(r.concepto) })));
        } else if (p === "efe") {
          const F = E.efe;
          if (!F) { zona.append(aviso("Sin ejercicio anterior para armar el flujo de efectivo.")); return; }
          const fl = [{ n: "Efectivo al inicio", a: F.efectivo_inicio }, { n: "Efectivo al cierre", a: F.efectivo_cierre }, { n: "Variación neta del efectivo", a: F.variacion, tot: true },
            { n: "ACTIVIDADES OPERATIVAS", sec: true }, ...Object.entries(F.operativas).map(([n, a]) => ({ n, a })), { n: "Total operativas", a: F.total_operativas, tot: true },
            { n: "ACTIVIDADES DE INVERSIÓN", sec: true }, ...Object.entries(F.inversion).map(([n, a]) => ({ n, a })), { n: "Total inversión", a: F.total_inversion, tot: true },
            { n: "ACTIVIDADES DE FINANCIACIÓN", sec: true }, ...Object.entries(F.financiacion).map(([n, a]) => ({ n, a })), { n: "Total financiación", a: F.total_financiacion, tot: true },
            { n: "Resultados financieros y por tenencia generados por el efectivo (incl. RECPAM)", a: F.resultados_del_efectivo, tot: true }];
          zona.append(card("Estado de flujo de efectivo (método indirecto)", esc(F.nota), tabla([{ t: "Concepto", k: "n" }, { t: "Importe", k: "a", fmt: ar, signo: 1 }], fl, { tot: r => r.tot, sec: r => r.sec })));
        } else if (p === "anexos") {
          const A = E.anexos;
          zona.append(card("Anexo · Bienes de uso", "Valores de origen y amortizaciones acumuladas por clase (altas y bajas: movimientos netos mensuales).",
            tabla([{ t: "Clase", k: "clase" }, { t: "Origen inicio", k: "origen_inicio", fmt: ar }, { t: "Altas", k: "altas", fmt: ar }, { t: "Bajas", k: "bajas", fmt: ar }, { t: "Origen cierre", k: "origen_cierre", fmt: ar },
              { t: "Amort. inicio", k: "amort_inicio", fmt: ar }, { t: "Amort. ejercicio", k: "amort_ejercicio", fmt: ar }, { t: "Amort. bajas", k: "amort_bajas", fmt: ar }, { t: "Amort. cierre", k: "amort_cierre", fmt: ar }, { t: "Neto", k: "neto_cierre", fmt: ar }], A.bienes_de_uso)));
          const c = A.costo_de_ventas;
          zona.append(fila(card("Anexo · Costo de las mercaderías vendidas", "", tabla([{ t: "Concepto", k: "n" }, { t: "Importe", k: "a", fmt: ar }], [
              { n: "Existencia al inicio", a: c.existencia_inicial }, { n: "Compras y producción (por diferencia)", a: c.compras_y_produccion }, { n: "Existencia al cierre", a: c.existencia_final == null ? null : -c.existencia_final }, { n: "Costo de las mercaderías vendidas", a: c.costo_de_ventas, tot: true }], { tot: r => r.tot })),
            card("Anexo · Moneda extranjera", `Cambio de cierre: ${f.N(A.tc_cierre, 2)}. Saldo contable en pesos ÷ cambio de cierre.`,
              tabla([{ t: "Rubro", k: "rubro" }, { t: "Sección", k: "seccion" }, { t: "USD", k: "usd", fmt: us }, { t: "Pesos", k: "pesos", fmt: ar }], A.moneda_extranjera))));
          zona.append(card("Anexo · Gastos por naturaleza y función (Ley 19.550, art. 64)", "La naturaleza sale del nombre de cada cuenta: revisar «Otros gastos».",
            tabla([{ t: "Naturaleza", k: "naturaleza" }, { t: "Comerciales", k: "Gastos de comercialización", fmt: ar }, { t: "Administrativos", k: "Gastos de administración", fmt: ar }, { t: "Logística", k: "Gastos de logística", fmt: ar }, { t: "Total", k: "total", fmt: ar }], A.gastos)));
        } else if (p === "notas") {
          pintarNotas(zona, E);
        } else if (p === "impdif") {
          pintarImpDif(zona);
        } else if (p === "mapeo") {
          pintarMapeo(zona);
        } else if (p === "ajustes") {
          pintarAjustes(zona, E);
        } else if (p === "ind") {
          const I = E.indicadores;
          zona.append(card("Indicadores de los estados contables", "", tabla([{ t: "Indicador", k: "n" }, { t: "Valor", k: "v" }], [
            { n: tip("Liquidez corriente", "Activo corriente sobre pasivo corriente.", "AC ÷ PC"), v: f.N(I.liquidez_corriente, 2) },
            { n: tip("Prueba ácida", "Liquidez sin los bienes de cambio.", "(AC − bienes de cambio) ÷ PC"), v: f.N(I.prueba_acida, 2) },
            { n: tip("Solvencia", "Patrimonio sobre pasivo.", "PN ÷ pasivo"), v: f.N(I.solvencia, 2) },
            { n: tip("Endeudamiento", "Pasivo sobre patrimonio.", "pasivo ÷ PN"), v: f.N(I.endeudamiento, 2) },
            { n: tip("Inmovilización", "Activo no corriente sobre activo total.", "ANC ÷ activo"), v: pct(I.inmovilizacion) },
            { n: tip("Rentabilidad del patrimonio", "Resultado del ejercicio sobre el patrimonio al inicio.", "resultado ÷ (PN − resultado)"), v: pct(I.rentabilidad_pn) },
            { n: tip("Margen neto", "Resultado del ejercicio sobre ventas.", "resultado ÷ ventas"), v: pct(I.margen_neto) }])));
        }
      };
      cuerpo.append(UI.pestanas(pes, "esp", pintar), zona);
      pintar("esp");
    } });

  // ---------------------------------------------------------------------- papeles de trabajo: notas, impuesto diferido, mapeo
  const papeles = () => api(`/api/cierre/papeles?ej=${EJ}&base=${BASE}`);
  const guardarPapel = (clave, valor) => api("/api/cierre/papeles", { method: "POST", body: { ej: EJ, clave, valor } });
  const cargando = (zona, t) => { const z = el(`<div class="cargando">${t}</div>`); zona.append(z); return z; };
  const fallo = (z, e) => { z.className = ""; z.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; };

  async function pintarNotas(zona, E) {
    const z = cargando(zona, "Armando las notas…");
    let P; try { P = await papeles(); } catch (e) { return fallo(z, e); }
    z.className = ""; z.innerHTML = "";
    const NT = P.notas;
    const auto = NT.automaticas.map((n, i) => `<p><b>${i + 1}. ${esc(n.titulo)}.</b> ${esc(n.texto)}</p>`).join("");
    const comp = Object.entries(E.anexos.composicion).map(([r, cs]) => `<h4 style="margin:10px 0 4px">${esc(r)}</h4><table class="t"><tbody>${cs.map(x => `<tr><td class="x">${esc(x.cuenta)} ${esc(x.nombre)}</td><td>${ar(x.saldo)}</td></tr>`).join("")}</tbody></table>`).join("");
    z.append(card("Notas que salen de los datos", "Se recalculan con cada cierre; el contador las revisa.", `<div style="line-height:1.6;font-size:14px">${auto}
      <p><b>${NT.automaticas.length + 1}. Composición de los principales rubros</b> (cuentas de mayor saldo):</p>${comp}</div>`));
    const ed = el("<div></div>");
    NT.editables.forEach(n => {
      const b = el(`<div style="margin-bottom:14px"><div class="fila" style="justify-content:space-between;align-items:center"><b>${esc(n.titulo)}</b>
        <span class="mut">${n.propia ? `escrita por ${esc(n.quien || "")} el ${esc((n.cuando || "").replace("T", " "))}` : "texto de base: reemplazalo"}</span></div>
        <textarea class="c" rows="4" style="width:100%;margin-top:4px">${esc(n.texto)}</textarea>
        <button class="btn chico" style="margin-top:4px">Guardar</button></div>`);
      b.querySelector("button").onclick = async () => { try { await guardarPapel("nota:" + n.clave, b.querySelector("textarea").value); toast("Nota guardada"); } catch (e) { toast(e.message); } };
      ed.append(b);
    });
    z.append(card("Notas que escriben la Dirección y el contador", "Quedan guardadas con quién y cuándo, y salen en el Excel.", ed));
    const pr = NT.partes_relacionadas;
    z.append(card("Partes relacionadas: lo que dicen las cuentas", "Cuentas cuyo nombre menciona directores, accionistas, aportes o dividendos. Base para la nota: completar con sociedades vinculadas y condiciones.",
      pr.length ? tabla([{ t: "Cuenta", k: "cuenta" }, { t: "Nombre", k: "nombre", x: true }, { t: "Concepto", k: "concepto" }, { t: "Rubro / línea", k: "rubro" }, { t: "Importe", k: "importe", fmt: ar, signo: 1 }], pr)
        : aviso("No hay cuentas que nombren partes relacionadas.")));
  }

  async function pintarImpDif(zona) {
    const z = cargando(zona, "Calculando el impuesto diferido…");
    let D; try { D = (await papeles()).impuesto_diferido; } catch (e) { return fallo(z, e); }
    z.className = ""; z.innerHTML = "";
    const val = v => v == null || v === "" ? "" : Math.round(+v);
    const t = el(`<div><table class="t"><thead><tr><th>Rubro</th>
      <th>${tip("Valor contable", "El de los estados (con los ajustes aprobados), en moneda de cierre.", "")}</th>
      <th>${tip("Nominal (ref.)", "Pesos históricos, sin reexpresión: ayuda a estimar la base fiscal si no está a mano.", "")}</th>
      <th>${tip("Base fiscal", "Valor del rubro para el impuesto a las ganancias, de la declaración jurada. Vacío: igual al contable (sin diferencia). En quebrantos: el quebranto acumulado computable.", "")}</th>
      <th>Diferencia</th>
      <th>${tip("Impuesto diferido", "Diferencia temporaria × tasa. Positivo: pasivo (se pagará más impuesto cuando se revierta).", "activos: (contable − fiscal) × t; pasivos y quebrantos: −(…) × t")}</th></tr></thead>
      <tbody>${D.filas.map(r => `<tr><td class="x">${esc(r.rubro)}</td><td>${r.contable == null ? "" : ar(r.contable)}</td><td>${r.nominal == null ? "" : ar(r.nominal)}</td>
        <td><input class="c" data-r="${esc(r.rubro)}" type="number" step="1" style="width:150px" value="${val(r.fiscal)}" placeholder="${r.tipo === "quebranto" ? "0" : "= contable"}"></td>
        <td>${ard(r.diferencia)}</td><td>${ard(r.impuesto)}</td></tr>`).join("")}</tbody></table>
      <div class="fila" style="gap:8px;align-items:center;flex-wrap:wrap;margin-top:8px">
        <label>Tasa <input class="c" id="id-t" type="number" step="0.01" min="0" max="0.5" style="width:80px" value="${D.tasa}"></label>
        <span class="mut">Escala de la Ley 27.630 (25 %, 30 % y 35 %): usar la tasa marginal esperada al revertirse.</span>
        <button class="btn pri" id="id-g">Guardar y recalcular</button></div></div>`);
    t.querySelector("#id-g").onclick = async () => {
      const fiscal = {}; t.querySelectorAll("input[data-r]").forEach(i => { if (i.value !== "") fiscal[i.dataset.r] = +i.value; });
      try { await guardarPapel("impuesto_diferido", { tasa: +t.querySelector("#id-t").value, fiscal }); toast("Guardado"); zona.innerHTML = ""; pintarImpDif(zona); } catch (e) { toast(e.message); }
    };
    z.append(card("Impuesto diferido (método del pasivo)", "Diferencias temporarias entre el valor contable y la base fiscal de cada rubro, más los quebrantos. La reexpresión cambia el valor contable de los bienes de cambio y de uso, y con él el impuesto diferido.", t));
    const res = el(`<div style="display:grid;gap:8px;font-size:14px">
      <div class="kpi"><div class="l">Pasivo neto requerido al cierre</div><div class="v">${D.cargado ? ar(D.pasivo_neto_requerido) : "–"}</div></div>
      <div class="kpi"><div class="l">Registrado (${D.cuentas_libros.map(c => esc(c.nombre)).join(", ") || "sin cuenta en libros"} + ajustes aprobados)</div><div class="v">${ar(D.registrado)}</div></div>
      <div class="kpi"><div class="l">Ajuste pendiente</div><div class="v">${D.cargado ? ard(D.ajuste) + " M" : "–"}</div></div></div>`);
    if (!D.cargado) res.append(aviso("Cargá las bases fiscales (de la declaración jurada) y guardá: recién ahí se calcula el ajuste. Sin bases, se mantiene lo que registró la empresa."));
    else if (D.propuesta) {
      const b = el(`<button class="btn pri">Proponer el ajuste: debe ${esc(D.propuesta.debe)} / haber ${esc(D.propuesta.haber)} por ${ar(D.propuesta.importe)}</button>`);
      b.onclick = async () => {
        try {
          await api("/api/cierre/ajustes", { method: "POST", body: { ej: EJ, concepto: D.propuesta.concepto, debe: D.propuesta.debe, haber: D.propuesta.haber,
            importe: Math.round(D.propuesta.importe), nota: `Tasa ${f.P(D.tasa, 0)}; bases fiscales cargadas por ${D.guardado_por || ""}` } });
          toast("Ajuste propuesto: lo aprueba otra persona en «Ajustes de cierre»");
        } catch (e) { toast(e.message); }
      };
      res.append(b);
    } else res.append(aviso("Lo registrado coincide con lo requerido: no hace falta ajuste.", "info"));
    z.append(card("Contra lo registrado", D.guardado ? `Bases cargadas por ${esc(D.guardado_por)} el ${esc(D.guardado.replace("T", " "))}.` : "", res));
  }

  async function pintarMapeo(zona) {
    const z = cargando(zona, "Leyendo el plan de cuentas…");
    let MP; try { MP = await api(`/api/cierre/mapeo?ej=${EJ}`); } catch (e) { return fallo(z, e); }
    z.className = ""; z.innerHTML = "";
    const destinos = [...MP.rubros, ...MP.lineas];
    const ctl = el(`<div class="fila" style="gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px">
      <input class="c" id="mp-q" placeholder="Buscar cuenta o nombre" style="min-width:260px">
      <select class="c" id="mp-d"><option value="">Todos los rubros y líneas</option>${destinos.map(d => `<option>${esc(d)}</option>`).join("")}</select>
      <label><input type="checkbox" id="mp-m"> sólo reasignadas a mano (<span id="mp-k">${MP.manuales}</span>)</label><span class="mut" id="mp-n"></span></div>`);
    const lista = el("<div></div>");
    z.append(card("Mapeo de cuentas a rubros y líneas", "Cada cuenta con importe en el ejercicio y dónde cae en los estados. Cambiá el destino y los estados se recalculan; queda registrado quién lo cambió. «Regla» = asignación automática por código y nombre.", ctl), lista);
    const opts = r => (r.tipo === "patrimonial" ? MP.rubros : MP.lineas).map(o => `<option${o === r.destino ? " selected" : ""}>${esc(o)}</option>`).join("");
    const subs = r => `<select class="c" data-s="${esc(r.cta)}"${r.destino === RFT ? "" : " hidden"}>${MP.subrubros.map(o => `<option${o === r.sub ? " selected" : ""}>${esc(o)}</option>`).join("")}</select>`;
    const pintar = () => {
      const q = ctl.querySelector("#mp-q").value.trim().toUpperCase(), d = ctl.querySelector("#mp-d").value, m = ctl.querySelector("#mp-m").checked;
      const fl = MP.filas.filter(r => (!q || (r.cta + " " + r.nombre).toUpperCase().includes(q)) && (!d || r.destino === d) && (!m || r.manual));
      ctl.querySelector("#mp-n").textContent = `${fl.length} cuentas${fl.length > 300 ? " (se muestran las 300 de mayor importe: filtrá para ver el resto)" : ""}`;
      ctl.querySelector("#mp-k").textContent = MP.manuales;
      const vis = fl.length > 300 ? [...fl].sort((a, b) => Math.abs(b.importe) - Math.abs(a.importe)).slice(0, 300) : fl;
      lista.innerHTML = `<table class="t"><thead><tr><th>Cuenta</th><th>Nombre</th><th>Importe</th><th>Destino</th><th></th><th></th></tr></thead><tbody>${vis.map(r => `<tr>
        <td>${esc(r.cta)}</td><td class="x">${esc(r.nombre || "")}</td><td>${ar(r.importe)}</td>
        <td><select class="c" data-c="${esc(r.cta)}">${opts(r)}</select> ${r.tipo === "resultado" ? subs(r) : ""}</td>
        <td>${r.manual ? '<span class="chip av">a mano</span>' : '<span class="mut">regla</span>'}</td>
        <td>${r.manual ? `<button class="btn chico" data-v="${esc(r.cta)}">Volver a la regla</button>` : ""}</td></tr>`).join("")}</tbody></table>`;
      const enviar = async (cta, body) => {
        try { await api("/api/cierre/mapeo", { method: "POST", body: { cta, ...body } }); toast("Mapeo guardado: los estados se recalculan"); MP = await api(`/api/cierre/mapeo?ej=${EJ}`); pintar(); }
        catch (e) { toast(e.message); }
      };
      lista.querySelectorAll("select[data-c]").forEach(sel => sel.onchange = () => {
        const r = MP.filas.find(x => x.cta === sel.dataset.c), sub = lista.querySelector(`select[data-s="${CSS.escape(r.cta)}"]`);
        enviar(r.cta, r.tipo === "patrimonial" ? { esp: sel.value }
          : { er: sel.value, sub: sel.value === RFT ? (sub ? sub.value : MP.subrubros[0]) : null });
      });
      lista.querySelectorAll("select[data-s]").forEach(sel => sel.onchange = () => enviar(sel.dataset.s, { er: RFT, sub: sel.value }));
      lista.querySelectorAll("button[data-v]").forEach(b => b.onclick = () => enviar(b.dataset.v, {}));
    };
    ["#mp-q", "#mp-d", "#mp-m"].forEach(id => ctl.querySelector(id).addEventListener(id === "#mp-q" ? "input" : "change", pintar));
    pintar();
  }

  function pintarAjustes(zona, E) {
    const opciones = [...ESP.flatMap(([, , rs]) => rs.filter(r => r !== "Resultado del ejercicio")), ...ER.filter(l => !TOT(l))];
    const sel = n => `<select class="c" id="${n}">${opciones.map(o => `<option>${esc(o)}</option>`).join("")}</select>`;
    const form = el(`<div style="display:grid;grid-template-columns:2fr 1fr 1fr 1fr;gap:8px;align-items:end">
      <label>Concepto<input class="c" id="aj-c" placeholder="Ej.: previsión para deudores incobrables"></label>
      <label>Debe${sel("aj-d")}</label><label>Haber${sel("aj-h")}</label>
      <label>Importe (pesos de cierre)<input class="c" id="aj-i" type="number" min="0" step="1"></label>
      <label style="grid-column:1/4">Nota (fundamento)<input class="c" id="aj-n"></label>
      <button class="btn pri" id="aj-ok">Proponer ajuste</button></div>`);
    const PRESETS = [["Previsión para deudores incobrables", "Gastos de comercialización", "Cuentas por cobrar a clientes en moneda", "Créditos vencidos de cobro dudoso, según el análisis de antigüedad y garantías"],
      ["Impuesto a las ganancias del ejercicio", "Impuesto a las ganancias", "Deudas fiscales", "Impuesto determinado según la declaración jurada, neto de lo ya registrado"],
      ["Honorarios a directores (art. 261)", "Gastos de administración", "Proveedores de bienes y servicios", "Honorarios a aprobar por la asamblea, devengados en el ejercicio"],
      ["Valor recuperable de bienes de cambio", "Costo de bienes vendidos y servicios prestados", "Bienes de cambio", "Mercadería con valor neto de realización menor que su costo reexpresado (vencida, obsoleta o con precio menor)"],
      ["Contingencia probable", "Otros ingresos y egresos", "Otras deudas", "Juicio o reclamo probable y cuantificable (ver la nota de contingencias)"]];
    const pre = el(`<div class="fila" style="gap:6px;flex-wrap:wrap;margin-bottom:8px;grid-column:1/-1"><span class="mut">Plantillas:</span>${PRESETS.map((x, i) => `<button class="btn chico" data-p="${i}">${esc(x[0])}</button>`).join("")}</div>`);
    pre.querySelectorAll("button[data-p]").forEach(b => b.onclick = () => {
      const [c, d, h, n] = PRESETS[+b.dataset.p];
      form.querySelector("#aj-c").value = c; form.querySelector("#aj-d").value = d; form.querySelector("#aj-h").value = h; form.querySelector("#aj-n").value = n;
      form.querySelector("#aj-i").focus();
    });
    form.prepend(pre);
    const lista = el("<div style='margin-top:12px'></div>");
    zona.append(card("Ajustes de cierre", "Cada ajuste se propone con su fundamento y lo aprueba otra persona. Sólo los aprobados entran en los estados; todo queda en el historial.", form), lista);
    form.querySelector("#aj-ok").onclick = async () => {
      try {
        await api("/api/cierre/ajustes", { method: "POST", body: { ej: EJ, concepto: form.querySelector("#aj-c").value, debe: form.querySelector("#aj-d").value,
          haber: form.querySelector("#aj-h").value, importe: +form.querySelector("#aj-i").value, nota: form.querySelector("#aj-n").value } });
        toast("Ajuste propuesto"); UI.rutear();
      } catch (e) { toast(e.message); }
    };
    const A = E.ajustes || [];
    api(`/api/cierre/ajustes?ej=${EJ}`).then(r => {
      lista.append(tabla([{ t: "#", k: "id" }, { t: "Concepto", k: "concepto", x: true }, { t: "Debe", k: "debe" }, { t: "Haber", k: "haber" }, { t: "Importe", k: "importe", fmt: ar },
        { t: "Estado", k: "estado", fmt: v => `<span class="chip ${v === "aprobado" ? "ok" : v === "rechazado" ? "no" : "av"}">${v}</span>` }, { t: "Propuso", k: "creado_por" }, { t: "Resolvió", k: "resuelto_por" },
        { t: "", k: "id", fmt: (v, r) => r.estado === "propuesto" ? `<button class="btn chico" data-a="${v}" data-e="aprobado">Aprobar</button> <button class="btn chico" data-a="${v}" data-e="rechazado">Rechazar</button>` : "" }], r.ajustes));
      lista.querySelectorAll("button[data-a]").forEach(b => b.onclick = async () => {
        try { await api("/api/cierre/ajustes/resolver", { method: "POST", body: { id: +b.dataset.a, estado: b.dataset.e } }); toast("Ajuste " + b.dataset.e); UI.rutear(); } catch (e) { toast(e.message); }
      });
      if (!r.ajustes.length) lista.append(aviso("Todavía no hay ajustes de cierre para este ejercicio."));
    });
  }

  // ====================================================================== Etapa 3: cotejo con la contabilidad cerrada
  const ar1 = x => x == null ? "–" : (x > 0 ? "+" : x < 0 ? "−" : "") + f.N(Math.abs(x) / 1e6, 1);   // diferencias en millones, con un decimal
  const cuadra = x => x != null && Math.abs(x) < 1;
  UI.vista({ id: "cierre-cotejo", grupo: "Cierre y reporting", modulo: "cierre", titulo: "Cotejo: app, libros y contabilidad cerrada",
    sub: "Cada cierre medido por la app de forma independiente contra la contabilidad cerrada y el balance firmado: la diferencia, compuesta línea por línea", icono: "tabla", filtros: [],
    render: async root => {
      await ejercicios();
      if (!EJS.ejercicios.length) return sinDatos(root);
      const cab = el(`<div class="fila" style="align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px"><span class="mut">Ejercicio</span></div>`);
      root.append(cab);
      cab.append(selector(() => UI.rutear()));
      const leerB = el(`<button class="btn">Actualizar: leer el ERP y proponer lo que falta</button>`); leerB.onclick = leer;
      cab.append(leerB);
      const cuerpo = el('<div class="cargando">Midiendo el ejercicio en la app, en libros y en la contabilidad cerrada… (10 a 30 segundos la primera vez)</div>');
      root.append(cuerpo);
      let K;
      try { K = await api(`/api/cierre/cotejo?ej=${EJ}`); } catch (e) { cuerpo.className = ""; cuerpo.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; return; }
      cuerpo.className = ""; cuerpo.innerHTML = "";
      const R = K.rai, inv = K.inventario || {}, cmp = K.compensacion, F = K.firmado;
      const venta = Math.abs(K.er[0].cerrada) || 1;
      cuerpo.append(el(`<div class="fila" style="gap:8px;flex-wrap:wrap;margin:6px 0 10px">
        <span class="chip ${F ? "ok" : "av"}">${F ? "Balance firmado: " + esc(F.fuente || "") : "Falta cargar el balance firmado de este ejercicio"}</span>
        ${F ? `<span class="chip ${K.er_cuadra ? "ok" : "av"}">${K.er_cuadra ? "El estado de resultados de la contabilidad cerrada es igual al firmado" : `Faltan ${K.faltan.length} ajustes para llegar al firmado`}</span>` : ""}
        ${K.pendientes.length ? `<span class="chip av">${K.pendientes.length} ajustes propuestos esperan aprobación</span>` : ""}</div>`));
      cuerpo.insertAdjacentHTML("beforeend", kpis([
        { l: "Resultado antes de impuestos · app", v: ar(R.app), s: "reexpresión propia RT 54, sin ajustes" },
        { l: "· contabilidad cerrada", v: ar(R.cerrada), s: `libros ${ar(R.libros)} + ajustes de cierre` },
        { l: "· balance firmado", v: F ? ar(R.firmado) : "–", s: F ? (cuadra(R.cerrada - R.firmado) ? "igual a la contabilidad cerrada" : `diferencia ${ar1(R.cerrada - R.firmado)} M`) : "sin cargar" },
        { l: "Diferencia app − cerrada", v: ar1(R.app - R.cerrada) + " M", s: `${f.P(Math.abs(R.app - R.cerrada) / venta, 2)} de la venta` },
        { l: "Explicada por el stock", v: inv.efecto_rai == null ? "–" : ar1(-inv.efecto_rai) + " M", s: "valuación del inventario: temporaria" },
        { l: "Resto: reexpresión contra RECPAM", v: inv.resto == null ? "–" : ar1(-inv.resto) + " M", s: `${inv.resto == null ? "" : f.P(Math.abs(inv.resto) / venta, 2) + " de la venta: "}se compensa` }]));

      // de la app a la contabilidad cerrada
      const pasos = [{ n: "Resultado de la app", v: R.app, total: true, nota: "Reexpresión propia: cada partida llevada a moneda de cierre con el índice y el RECPAM por la posición monetaria de cada mes." }];
      if (inv.stock_inicio != null) pasos.push({ n: "Stock al inicio", v: inv.stock_inicio, nota: `La app valuó el stock del cierre anterior ${ar1(inv.stock_inicio)} M por encima de la contabilidad (en moneda de este cierre, coeficiente ${f.N(inv.coef, 4)}). Ese stock se vendió en este ejercicio: en la app entró con más costo.` });
      pasos.push({ n: "Stock al cierre", v: -inv.stock_cierre, nota: `La app valúa el stock de este cierre ${ar1(inv.stock_cierre)} M por encima del inventario que fijó la Dirección: en la app el costo es menor. Vuelve a salir en el ejercicio siguiente.` });
      if (inv.resto != null) pasos.push({ n: "Reexpresión contra RECPAM", v: inv.resto, nota: "Lo que queda: la inflación que la app carga en cada partida y la empresa registra en bloque como RECPAM. Se compensa casi entera." });
      pasos.push({ n: "Contabilidad cerrada", v: R.cerrada, total: true, nota: "Libros del ERP más los ajustes de cierre aprobados." });
      const g1 = grafDiv();
      cuerpo.append(card("Del resultado de la app al de la contabilidad cerrada", "Lo que separa los dos resultados es la valuación del stock, que es temporaria: la diferencia de un cierre se revierte en el siguiente. La reexpresión de las demás partidas se compensa con el RECPAM.", g1));
      G.cascada(g1, pasos, { unidad: "M" });

      // composición línea por línea
      const comp = [];
      K.composicion.forEach(c => { comp.push({ n: c.n, med: c.medicion, aj: c.ajustes, v: c.v, tot: true });
        if (c.partes.length > 1) c.partes.forEach(p => comp.push({ n: "   " + p.n, med: p.medicion, aj: p.ajustes, v: p.v })); });
      comp.push({ n: "Resultado antes de impuestos", med: R.libros - R.app, aj: R.cerrada - R.libros, v: R.cerrada - R.app, tot: true, sec: true });
      cuerpo.append(card("Dónde registra cada uno la inflación: la diferencia compuesta línea por línea",
        `Contabilidad cerrada − app, abierta en <b>medición</b> (cómo registró la empresa el ajuste por inflación contra la reexpresión propia) y <b>ajustes del contador</b> (lo que agrega el cierre: inventario, aperturas por función, participaciones, exposición). Las líneas operativas suman ${ar1(cmp.lineas_operativas)} M y financieros y RECPAM ${ar1(cmp.financieros)} M: neto ${ar1(cmp.neto_rai)} M, que es la diferencia de stock.`,
        tabla([{ t: "Línea", k: "n" }, { t: tip("Medición", "Libros − app: la inflación que la empresa registró en esta línea contra la que carga la reexpresión propia.", "libros − app"), k: "med", fmt: ar1, signo: 1 },
          { t: tip("Ajustes del contador", "Ajustes de cierre aprobados: lo que el contador movió sobre los libros para llegar al balance firmado.", "cerrada − libros"), k: "aj", fmt: ar1, signo: 1 },
          { t: tip("Total", "Contabilidad cerrada − app.", "cerrada − app"), k: "v", fmt: ar1, signo: 1 }], comp, { tot: r => r.tot, sec: r => r.sec })));

      // el estado de resultados en las cuatro mediciones
      const vsF = v => v == null ? "–" : cuadra(v) ? "0" : ar1(v);
      cuerpo.append(card("Estado de resultados: app, libros, contabilidad cerrada y balance firmado", "Millones de pesos de la moneda del cierre.",
        tabla([{ t: "Línea", k: "linea" }, { t: "App (RT 54 propia)", k: "app", fmt: ar }, { t: "Libros", k: "libros", fmt: ar }, { t: "Ajustes", k: "ajustes", fmt: ar1, signo: 1 },
          { t: "Contabilidad cerrada", k: "cerrada", fmt: ar }, { t: "Balance firmado", k: "firmado", fmt: ar }, { t: "Cerrada − firmado", k: "vs_firmado", fmt: vsF, signo: 1 }],
          K.er, { tot: r => r.subtotal })));
      // situación patrimonial
      const esp = K.esp.concat(K.tot.map(t => ({ ...t, tot: true })));
      cuerpo.append(card("Situación patrimonial", "La app valúa el stock más alto: por eso su patrimonio es mayor. Lo que no cuadra con el firmado se explica en la última columna.",
        tabla([{ t: "Rubro", k: "rubro" }, { t: "App (RT 54 propia)", k: "app", fmt: ar }, { t: "Contabilidad cerrada", k: "cerrada", fmt: ar }, { t: "Balance firmado", k: "firmado", fmt: ar },
          { t: "Cerrada − firmado", k: "vs_firmado", fmt: vsF, signo: 1 }, { t: "Por qué", k: "nota", fmt: (v, r) => v ? `<span class="mut" title="${esc(r.hacer || "")}">${esc(v)}</span>` : "" }],
          esp, { tot: r => r.tot })));

      // ajustes
      const BASE_AJ = b => b === "libros" ? "sólo libros" : "todas";
      const aj = el("<div></div>");
      const filasAj = K.ajustes.map(a => ({ c: a.concepto, d: a.debe, h: a.haber, i: a.importe, b: BASE_AJ(a.base), e: "aprobado" }))
        .concat(K.pendientes.map(a => ({ c: a.concepto, d: a.debe, h: a.haber, i: a.importe, b: BASE_AJ(a.base), e: "propuesto" })));
      if (filasAj.length) aj.append(tabla([{ t: "Ajuste", k: "c" }, { t: "Debe", k: "d" }, { t: "Haber", k: "h" }, { t: "Importe (M)", k: "i", fmt: ar1 }, { t: "Se aplica a", k: "b" }, { t: "Estado", k: "e" }], filasAj));
      else aj.append(aviso("Todavía no hay ajustes de cierre para este ejercicio."));
      const acc = el(`<div class="fila" style="gap:8px;margin-top:8px;flex-wrap:wrap"></div>`);
      if (F && K.faltan.length) {
        const bp = el(`<button class="btn">Proponer los ${K.faltan.length} ajustes que faltan</button>`);
        bp.onclick = async () => { try { const r = await api("/api/cierre/cotejo/proponer", { method: "POST", body: { ej: EJ } }); toast(`${r.propuestos.length} ajustes propuestos`); UI.rutear(); } catch (e) { toast(e.message); } };
        acc.append(bp);
      }
      if (K.pendientes.length) {
        const ba = el(`<button class="btn pri">Aprobar los ${K.pendientes.length} propuestos</button>`);
        ba.onclick = async () => { try { const r = await api("/api/cierre/cotejo/aprobar", { method: "POST", body: { ej: EJ } }); toast(`${r.aprobados.length} ajustes aprobados`); UI.rutear(); } catch (e) { toast(e.message); } };
        acc.append(ba);
      }
      aj.append(acc);
      cuerpo.append(card("Ajustes de cierre del ejercicio", "«Sólo libros»: reasignaciones entre líneas sobre el ajuste por inflación que registró la empresa. «Todas»: impuesto y exposición, que valen también para la reexpresión propia. Los aprueba otra persona, no quien los propone.", aj));

      // todos los ejercicios
      const hz = el(`<div><button class="btn">Comparar todos los ejercicios con balance firmado</button></div>`);
      cuerpo.append(card("Todos los cierres", "Resultado antes de impuestos en las cuatro mediciones y si la contabilidad cerrada cuadra con el balance firmado.", hz));
      hz.querySelector("button").onclick = async () => {
        hz.innerHTML = '<div class="cargando">Midiendo cada ejercicio…</div>';
        try {
          const H = (await api("/api/cierre/cotejo/resumen")).filas.filter(h => !h.error);
          hz.innerHTML = "";
          hz.append(tabla([{ t: "Ejercicio", k: "n" }, { t: "App", k: "a", fmt: ar }, { t: "Libros", k: "l", fmt: ar }, { t: "Cerrada", k: "c", fmt: ar }, { t: "Firmado", k: "fi", fmt: ar },
            { t: "App − cerrada", k: "d", fmt: ar1, signo: 1 }, { t: "Resultado cerrada − firmado", k: "rn", fmt: vsF, signo: 1 }, { t: "Patrimonio cerrada − firmado", k: "pn", fmt: ar1, signo: 1 },
            { t: "Ajustes", k: "aj" }, { t: "Estado de resultados", k: "ok" }],
            H.map(h => ({ n: "EJ" + String(h.ej).slice(2), a: h.rai.app, l: h.rai.libros, c: h.rai.cerrada, fi: h.rai.firmado, d: h.rai.app - h.rai.cerrada,
              rn: h.rn.firmado == null ? null : h.rn.cerrada - h.rn.firmado, pn: h.pn.vs_firmado, aj: h.ajustes + (h.pendientes ? ` (+${h.pendientes} propuestos)` : ""), ok: h.er_cuadra ? "cuadra" : `faltan ${h.faltan}` }))));
        } catch (e) { hz.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; }
      };

      // cargar el balance firmado
      const fz = el(`<div><button class="btn">${F ? "Ver o corregir" : "Cargar"} el balance firmado del EJ${String(EJ).slice(2)}</button></div>`);
      cuerpo.append(card("Balance firmado", "Una vez por ejercicio, con las cifras en pesos del balance presentado ante el Consejo Profesional. Después, con «Actualizar», la app propone sola los ajustes que faltan.", fz));
      fz.querySelector("button").onclick = async () => {
        const d = (await api(`/api/cierre/firmado?ej=${EJ}`)).firmado || { er: {}, esp: {}, tot: {} };
        const inp = (g, k) => `<tr><td>${esc(k)}</td><td><input class="in" data-g="${g}" data-k="${esc(k)}" value="${d[g] && d[g][k] != null ? d[g][k] : ""}" style="width:200px;text-align:right" inputmode="decimal"></td></tr>`;
        fz.innerHTML = `<div class="fila f2"><div><b>Estado de resultados</b><table class="t">${ER.map(k => inp("er", k)).join("")}</table></div>
          <div><b>Situación patrimonial</b><table class="t">${ESP.flatMap(([, , rs]) => rs).map(k => inp("esp", k)).join("")}${["Activo", "Pasivo", "Patrimonio neto"].map(k => inp("tot", k)).join("")}</table></div></div>
          <div class="fila" style="gap:8px;margin-top:8px;align-items:center"><input class="in" id="fte" placeholder="Fuente (archivo y páginas)" value="${esc(d.fuente || "")}" style="flex:1">
          <button class="btn pri" id="gfirm">Guardar</button></div><div class="mut">Pesos con punto decimal (174746753018.53). Los subtotales se cargan para controlar.</div>`;
        fz.querySelector("#gfirm").onclick = async () => {
          const b = { ej: EJ, er: {}, esp: {}, tot: {}, fuente: fz.querySelector("#fte").value };
          fz.querySelectorAll("input[data-g]").forEach(i => { const v = i.value.trim(); if (v !== "") b[i.dataset.g][i.dataset.k] = +v; });
          try { await api("/api/cierre/firmado", { method: "POST", body: b }); toast("Balance firmado guardado"); UI.rutear(); } catch (e) { toast(e.message); }
        };
      };

      cuerpo.append(card("Cómo se lee", "", `<ul class="t2" style="line-height:1.6;margin:0">
        <li><b>Cuatro mediciones.</b> <i>App</i>: la reexpresión propia RT 54, calculada desde los movimientos del ERP sin mirar el ajuste de la empresa. <i>Libros</i>: el ERP con el ajuste por inflación que asentó DESAB. <i>Contabilidad cerrada</i>: libros más los ajustes de cierre del contador. <i>Firmado</i>: el balance presentado.</li>
        <li><b>La inflación no cambia el resultado antes de impuestos.</b> La app la carga partida por partida (ventas, costo, gastos); la empresa la registra en bloque como RECPAM. Es la misma inflación en distinta línea: por eso la diferencia de financieros compensa la de las demás líneas.</li>
        <li><b>Lo que sí separa los resultados es el stock.</b> La app lo valúa por antigüedad; el balance, con el inventario que fija la Dirección. Es una diferencia temporaria: lo que un cierre deja de más vuelve como costo en el siguiente.</li>
        <li><b>Con «Actualizar»</b> la app relee el ERP y, en cada ejercicio con balance firmado, propone los ajustes que faltan para que la contabilidad cerrada sea igual al firmado. Aprobados, «Libros» con sus ajustes es la contabilidad cerrada.</li></ul>`));
    } });
})();
