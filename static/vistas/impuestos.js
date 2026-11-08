/* Impuestos y cierre mensual: el gemelo digital de las tareas contables e impositivas de DESAB.
   Datos: /api/impuestos/* (impuestos/ en el servidor). La plataforma lee el ERP pero no escribe: los asientos salen como
   propuesta, se aprueban con cuatro ojos y se bajan a Excel para cargarlos en Clarion. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, f, esc, seg, toast, cls } = UI;
  const G = UI.G || window.G;
  const P = "/api/impuestos";
  const ar = x => x == null ? "–" : "$ " + f.N(x / 1e6, 1) + " M";
  const ar2 = x => x == null || !x ? "" : f.N(x, 2);
  const pct = (x, d = 2) => x == null ? "–" : f.P(x, d);
  const aviso = (t, c = "info") => el(`<div class="aviso ${c}">${t}</div>`);
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const JUR = { "902": "Buenos Aires", "904": "Córdoba", "911": "La Pampa", "919": "San Luis", "921": "Santa Fe" };
  const edita = () => !UI.yo.permisos || UI.puede("impuestos", "C");
  const S = { periodo: null, fuente: "planilla" };
  try { Object.assign(S, JSON.parse(localStorage.getItem("desab.impuestos") || "{}")); } catch (e) { }
  const guardarS = () => { try { localStorage.setItem("desab.impuestos", JSON.stringify(S)); } catch (e) { } };
  let ESTADO = null;
  async function estado(forzar) { if (!ESTADO || forzar) ESTADO = await api(P + "/estado"); if (!S.periodo && ESTADO.periodos.length) S.periodo = ESTADO.periodos[ESTADO.periodos.length - 1]; return ESTADO; }
  const sello = e => `<span class="chip ${e === "aprobado" || e === "ok" ? "ok" : e === "cargado" ? "neu" : e === "rechazado" ? "no" : e === "vencida" || e === "diferencia" ? "no" : "av"}">${esc(e)}</span>`;

  function barraPeriodo(root, conFuente, cambio) {
    const b = el(`<div class="fila" style="align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px"><span class="mut">Período</span></div>`);
    const sel = el(`<select class="sel">${ESTADO.periodos.slice().reverse().map(p => `<option value="${p}" ${p === S.periodo ? "selected" : ""}>${f.mes(p)}</option>`).join("")}<option value="otro">Otro mes…</option></select>`);
    sel.onchange = () => { let v = sel.value; if (v === "otro") { v = prompt("Mes a calcular desde el ERP (AAAA-MM)", new Date().toISOString().slice(0, 7)); if (!v) return; S.fuente = "erp"; } S.periodo = v; guardarS(); cambio(); };
    b.append(sel);
    if (conFuente) {
      b.append(el(`<span class="mut" style="margin-left:8px">Fuente</span>`));
      b.append(seg([["planilla", "Planilla presentada"], ["erp", "Contabilidad (ERP)"]], S.fuente, v => { S.fuente = v; guardarS(); cambio(); }));
    }
    root.append(b);
    return b;
  }

  // ---------------------------------------------------------------- 1 · tablero fiscal
  UI.vista({ id: "imp-tablero", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Tablero fiscal", icono: "grafico",
    sub: "Ingresos Brutos, IVA y tasas mes a mes: cuánto se paga, cuánto queda a favor y qué vence", filtros: [],
    render: async root => {
      const E = await estado(true), H = (await api(P + "/historico")).serie;
      if (!H.length) { root.append(card("Todavía no hay histórico", "", aviso("Importá las planillas presentadas (IIBB, tasas y DDJ IVA) en <a href='#/imp-reglas'>Reglas e histórico</a>. Con eso el tablero, la calibración y el optimizador arrancan con 2024–2026."))); return; }
      const iibb = H.filter(s => s.iibb_jur), iva = H.filter(s => s.iva_df != null), u = iibb[iibb.length - 1], ui = iva[iva.length - 1];
      root.insertAdjacentHTML("beforeend", kpis([
        { l: `IIBB determinado ${f.mes(u.periodo)}`, v: ar(u.iibb_impuesto), s: `${f.N(E.historico.meses)} meses en el histórico` },
        { l: "IIBB saldo a favor", v: ar(u.iibb_saldo_favor), s: `a pagar ${ar(u.iibb_a_pagar)}`, tono: u.iibb_saldo_favor > u.iibb_impuesto * 0.3 ? "neg" : "" },
        { l: `IVA libre disponibilidad ${ui ? f.mes(ui.periodo) : ""}`, v: ar(ui && ui.iva_sld_cierre), s: ui ? `débito ${ar(ui.iva_df)} · crédito ${ar(ui.iva_cf)}` : "" },
        { l: "Tasas municipales del mes", v: ar(u.tasas_total), s: "8 municipios" },
        { l: "Asientos por aprobar", v: f.N(E.asientos.propuesto || 0), s: `${f.N(E.asientos.aprobado || 0)} aprobados para cargar en Clarion` },
      ]));
      const g1 = grafDiv("alto");
      root.append(card("Ingresos Brutos: impuesto contra lo que ya cobraron los agentes de recaudación", "Barras: impuesto determinado y deducciones del mes (retenciones, percepciones, bancarias). Línea: saldo a favor que queda al cierre. Cuando las deducciones superan al impuesto, DESAB financia al fisco.", g1));
      G.barras(g1, { cats: iibb.map(s => f.mes(s.periodo)), unidad: "M", series: [
        { n: "Impuesto", d: iibb.map(s => s.iibb_impuesto), slot: 0 },
        { n: "Retenciones + percepciones + bancarias", d: iibb.map(s => (s.iibb_ret || 0) + (s.iibb_perc || 0) + (s.iibb_banc || 0) + (s.iibb_sirtac || 0) + (s.iibb_aduana || 0)), slot: 4 }],
        ref: { n: "Saldo a favor al cierre", d: iibb.map(s => s.iibb_saldo_favor) } });
      const g2 = grafDiv(), g3 = grafDiv();
      const jurs = Object.keys(JUR);
      root.append(fila(card("Saldo a favor de IIBB por provincia", "Dónde queda inmovilizado el dinero", g2),
        card("IVA: saldo de libre disponibilidad", "Lo que queda a favor después de computar retenciones (sobre todo de granos)", g3)));
      G.barras(g2, { cats: iibb.map(s => f.mes(s.periodo)), unidad: "M", apilado: true, etiquetas: false, series: jurs.map((j, i) => ({ n: JUR[j], d: iibb.map(s => (s.iibb_jur[j] || {}).saldo_favor || 0), slot: i })) });
      G.lineas(g3, { x: iva.map(s => s.periodo), xFmt: f.mes, xTip: f.mes, unidad: "M", series: [{ n: "Saldo de libre disponibilidad", d: iva.map(s => s.iva_sld_cierre ?? 0), slot: 0 }, { n: "Retenciones de IVA sufridas", d: iva.map(s => s.iva_ret || 0), slot: 4, punteada: true }] });
      root.append(card("Próximos vencimientos y tareas", "Del calendario del Departamento de Impuestos. El detalle del mes está en Calendario.",
        tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Tarea", k: "tarea", x: 1 }, { t: "Grupo", k: "grupo" }, { t: "Responsable", k: "responsable" }, { t: "Dónde", k: "pantalla" }, { t: "Estado", k: "estado", fmt: sello }], E.proximos, {})));
    } });

  // ---------------------------------------------------------------- 2 · Ingresos Brutos del mes
  UI.vista({ id: "imp-iibb", despues: "imp-tablero", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Ingresos Brutos y tasas del mes", icono: "tabla",
    sub: "Convenio Multilateral por jurisdicción y actividad, deducciones, saldos, prorrateo por sucursal y tasas municipales", filtros: [],
    render: async root => {
      await estado();
      barraPeriodo(root, true, () => UI.rutear());
      const cuerpo = el(`<div class="cargando">Calculando ${esc(f.mes(S.periodo))}…</div>`); root.append(cuerpo);
      let X; try { X = await api(`${P}/liquidacion?periodo=${S.periodo}&fuente=${S.fuente}`); } catch (e) { cuerpo.replaceWith(aviso(esc(e.message), "err")); return; }
      cuerpo.remove();
      (X.avisos || []).forEach(a => root.append(aviso(esc(a))));
      const T = X.cm.total;
      root.insertAdjacentHTML("beforeend", kpis([{ l: "Impuesto determinado", v: ar(T.impuesto), s: X.fuente === "planilla" ? "planilla presentada" : esc(X.origen || "") },
        { l: "Deducciones del mes", v: ar(T.ret + T.perc + T.banc + T.sirtac + T.aduana), s: `bancarias ${ar(T.banc)}` },
        { l: "Saldo a favor anterior", v: ar(T.saf_anterior) }, { l: "Saldo a favor al cierre", v: ar(T.saldo_favor), tono: T.saldo_favor > T.impuesto * .3 ? "neg" : "" },
        { l: "A pagar", v: ar(T.a_pagar) }]));
      const J = Object.entries(X.cm.jur).map(([j, x]) => ({ j, ...x }));
      root.append(card("Liquidación por jurisdicción", "Base imponible con el coeficiente unificado (Art. 2) o por origen (Art. 11), alícuota de cada actividad y deducciones. Saldo = impuesto − saldo anterior − deducciones.",
        tabla([{ t: "Jurisdicción", k: "nombre" }, { t: "Coef.", k: "coef", fmt: v => v == null ? "" : f.N(v, 4) }, { t: "Base", k: "base", fmt: ar }, { t: "Impuesto", k: "impuesto", fmt: ar },
          { t: "Saldo anterior", k: "saf_anterior", fmt: ar }, { t: "Retenciones", k: "ret", fmt: ar }, { t: "Percepciones", k: "perc", fmt: ar }, { t: "Bancarias", k: "banc", fmt: ar }, { t: "SIRTAC", k: "sirtac", fmt: ar },
          { t: "A favor", k: "saldo_favor", fmt: ar }, { t: "A pagar", k: "a_pagar", fmt: ar }], [...J, { nombre: "Total", tot: 1, ...T }], { tot: r => r.tot, barras: ["saldo_favor"] })));
      const A = X.cm.actividades.map(a => ({ ...a, base_t: Object.values(a.base).reduce((s, v) => s + v, 0), imp_t: Object.values(a.impuesto).reduce((s, v) => s + v, 0) })).filter(a => a.base_t || a.imp_t);
      root.append(card("Por actividad", "Régimen del Convenio y alícuota por provincia (Reglas). Sobre fondo: la actividad no gravada (diferencia compra–venta de granos).",
        tabla([{ t: "Actividad", k: "actividad" }, { t: "Nombre", k: "nombre", x: 1 }, { t: "Régimen", k: "regimen" }, { t: "Base", k: "base_t", fmt: ar },
          ...Object.keys(JUR).map(j => ({ t: "Alíc. " + JUR[j], k: "alic", fmt: v => v && v[j] != null ? pct(v[j]) : "" })), { t: "Impuesto", k: "imp_t", fmt: ar }], A, { sec: r => r.regimen === "no_gravada" })));
      if (X.fuente === "planilla") {
        const C = await api(`${P}/calibracion?periodo=${S.periodo}`);
        root.append(card("Control: el motor contra la planilla presentada", `Diferencia máxima: <b>$ ${f.N(C.max_dif, 2)}</b>. Si es cero, la plataforma reproduce exactamente la liquidación del Departamento de Impuestos.`,
          tabla([{ t: "Jurisdicción", k: "jur", fmt: v => JUR[v] || v }, { t: "Concepto", k: "concepto" }, { t: "Motor", k: "motor", fmt: ar }, { t: "Planilla", k: "planilla", fmt: ar }, { t: "Diferencia $", k: "dif", fmt: v => f.N(v, 2), signo: 1 }], C.control, {})));
      } else if (X.conceptos) {
        const acc = edita() ? `<button class="btn chico" id="cal">Calibrar con las planillas</button>` : "";
        const c = card("De la contabilidad a la base", "Cada cuenta de ingreso con la actividad y el tratamiento de las Reglas. «Calibrar» aprende de los meses presentados cuánto de cada grupo termina en cada actividad (fabricación propia, comisiones, etc.).",
          tabla([{ t: "Cuenta", k: "cta" }, { t: "Descripción", k: "descripcion", x: 1 }, { t: "Importe", k: "ars", fmt: ar }, { t: "Actividad", k: "actividad" }, { t: "Tratamiento", k: "trato" }], X.conceptos.filter(c => Math.abs(c.ars) > 1e5).sort((a, b) => Math.abs(b.ars) - Math.abs(a.ars)), { alto: 420 }), { acc });
        root.append(c);
        if (edita()) c.querySelector("#cal").onclick = async () => { const r = await api(P + "/calibracion/erp", { method: "POST", body: {} }); toast(`Calibrado con ${r.meses.length} meses.`); UI.rutear(); };
      }
      const pr = X.prorrateo.filter(p => p.importe).sort((a, b) => b.importe - a.importe);
      const g = grafDiv("alto");
      root.append(fila(card("Prorrateo del impuesto de agronomía por sucursal", "En proporción a la facturación en USD del mes (misma regla que la planilla). Es el debe del asiento de provisión.", g),
        card("Tasas municipales", "Monto por municipio y su alícuota efectiva sobre la venta de las sucursales del municipio.",
          tabla([{ t: "Municipio", k: "m" }, { t: "Base (venta)", k: "base", fmt: ar }, { t: "Tasa", k: "monto", fmt: ar }, { t: "Alíc. efectiva", k: "alicuota_efectiva", fmt: v => pct(v, 3) }, { t: "Vence", k: "vto_dia", fmt: v => v ? "día " + v : "" }, { t: "Origen", k: "origen" }],
            Object.entries(X.tasas).map(([m, x]) => ({ m, ...x })), {}))));
      G.barras(g, { cats: pr.map(p => p.sucursal), horizontal: true, unidad: "M", series: [{ n: "IIBB prorrateado", d: pr.map(p => p.importe), slot: 0 }] });
      if (X.iva) {
        const v = X.iva.entrada, p = X.iva.posicion;
        root.append(card("IVA del mes", "Saldo técnico (débito − crédito − crédito Decreto 814) y saldo de libre disponibilidad después de retenciones y percepciones.",
          el(kpis([{ l: "Débito fiscal", v: ar(v.df) }, { l: "Crédito fiscal", v: ar(v.cf) }, { l: "Saldo técnico", v: ar(p.tecnico) }, { l: "Retenciones y percepciones", v: ar((v.ret || 0) + (v.perc || 0)) },
            { l: "Libre disponibilidad al cierre", v: ar(p.sld_cierre) }, { l: "A pagar", v: ar(p.a_pagar) }]))));
      }
      if (edita()) {
        const b = el(`<div class="fila" style="flex-wrap:wrap;gap:8px"><button class="btn pri" id="prop">Proponer los asientos de ${esc(f.mes(S.periodo))}</button></div>`);
        root.append(b);
        b.querySelector("#prop").onclick = async () => { const r = await api(P + "/asientos/proponer", { method: "POST", body: { periodo: S.periodo, fuente: S.fuente, tipos: ["prov_iibb", "tasas", "iva"] } });
          const err = r.propuestas.filter(x => x.error); toast(`${r.propuestas.length - err.length} asientos propuestos.${err.length ? " " + err.map(x => x.error).join(" · ") : ""}`, 6000); location.hash = "#/imp-asientos"; };
      }
    } });

  // ---------------------------------------------------------------- 3 · asientos propuestos
  UI.vista({ id: "imp-asientos", despues: "imp-iibb", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Asientos del cierre (propuestos)", icono: "libro",
    sub: "Plantillas de registración: provisión de IIBB, tasas, IVA, reversos y reimputaciones. Se aprueban con cuatro ojos y se bajan a Excel para Clarion", filtros: [],
    render: async root => {
      await estado();
      barraPeriodo(root, true, () => UI.rutear());
      if (edita()) {
        const b = el(`<div class="fila" style="flex-wrap:wrap;gap:8px;margin-bottom:12px"></div>`);
        [["prov_iibb", "Provisión de IIBB"], ["tasas", "Tasas municipales"], ["iva", "IVA"], ["reverso", "Reverso del día 1 (ERP en línea)"]].forEach(([t, n]) => {
          const x = el(`<button class="btn chico">${n}</button>`); b.append(x);
          x.onclick = async () => { x.disabled = true; try { const r = await api(P + "/asientos/proponer", { method: "POST", body: { periodo: S.periodo, fuente: S.fuente, tipos: [t] } });
            const e = r.propuestas.find(p => p.error); toast(e ? e.error : "Asiento propuesto.", 6000); UI.rutear(); } catch (e) { toast(e.message, 6000); } x.disabled = false; };
        });
        b.append(el(`<a class="btn chico" href="${P}/asientos/excel?periodo=${S.periodo}">Excel del mes para Clarion</a>`));
        root.append(b);
      }
      const L = (await api(`${P}/asientos?periodo=${S.periodo}`)).asientos;
      if (!L.length) { root.append(aviso(`No hay asientos de ${esc(f.mes(S.periodo))}. Proponelos con los botones de arriba o desde «Ingresos Brutos y tasas del mes».`)); return; }
      const det = el("<div></div>");
      root.append(card("Asientos del período", "Una propuesta viva por tipo: si se vuelve a proponer, la anterior queda rechazada. Tocá una fila para ver los renglones.",
        tabla([{ t: "N°", k: "id" }, { t: "Tipo", k: "tipo_nombre" }, { t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Concepto", k: "concepto", x: 1 }, { t: "Debe", k: "debe", fmt: ar }, { t: "Haber", k: "haber", fmt: ar },
          { t: "Balancea", k: "balancea", fmt: v => v ? "sí" : "<b class='neg'>NO</b>" }, { t: "Estado", k: "estado", fmt: sello }, { t: "Propuso", k: "creado_por" }, { t: "Origen", k: "origen" }], L,
          { clic: r => abrir(r.id, det) })));
      root.append(det);
      const vivo = L.find(a => a.estado === "propuesto") || L[0];
      if (vivo) abrir(vivo.id, det);
    } });

  async function abrir(id, det) {
    const a = (await api(`${P}/asientos/${id}`)).asiento;
    det.innerHTML = "";
    const acc = edita() ? [a.estado === "propuesto" ? `<button class="btn chico pri" data-e="aprobado">Aprobar</button><button class="btn chico" data-e="rechazado">Rechazar</button>` : "",
      a.estado === "aprobado" ? `<button class="btn chico pri" data-e="cargado">Marcar como cargado en Clarion</button>` : "",
      `<a class="btn chico" href="${P}/asientos/excel?ids=${a.id}">Excel</a>`].join("") : `<a class="btn chico" href="${P}/asientos/excel?ids=${a.id}">Excel</a>`;
    const c = card(`#${a.id} · ${esc(a.concepto)}`, `${esc(a.tipo_nombre)} · fecha ${f.fecha(a.fecha)} · ${sello(a.estado)} · origen: ${esc(a.origen)}${a.tc ? ` · tipo de cambio ${f.N(a.tc, 2)}` : ""}. ` +
      (a.balancea ? "Balancea." : "<b class='neg'>No balancea.</b>") + (a.faltan_cuentas ? ` <b class='neg'>Faltan ${a.faltan_cuentas} cuentas: completalas en Reglas.</b>` : ""),
      tabla([{ t: "Cuenta", k: "cuenta" }, { t: "Nombre", k: "nombre", x: 1 }, { t: "Sucursal", k: "sucursal" }, { t: "Debe", k: "debe", fmt: ar2 }, { t: "Haber", k: "haber", fmt: ar2 }, { t: "USD", k: "usd", fmt: v => v == null ? "" : f.N(v, 2) }, { t: "Nota", k: "nota", x: 1 }],
        [...a.lineas, { nombre: "TOTALES", debe: a.debe, haber: a.haber, tot: 1 }], { tot: r => r.tot, alto: 560 }), { acc });
    det.append(c);
    c.querySelectorAll("[data-e]").forEach(b => b.onclick = async () => {
      const nota = b.dataset.e === "rechazado" ? (prompt("Motivo del rechazo") || "") : "";
      try { await api(`${P}/asientos/${a.id}/resolver`, { method: "POST", body: { estado: b.dataset.e, nota } }); toast("Listo."); UI.rutear(); } catch (e) { toast(e.message, 7000); }
    });
  }

  // ---------------------------------------------------------------- 4 · conciliación
  UI.vista({ id: "imp-conciliacion", despues: "imp-asientos", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Conciliación de retenciones y percepciones", icono: "check",
    sub: "Lo que informa el agente (Mis Retenciones, ARBA, API, DGR, SIRCREB) contra el mayor de cada cuenta", filtros: [],
    render: async root => {
      const R = (await api(P + "/reglas")).reglas, ctas = [];
      Object.entries(R.cuentas_deduccion).forEach(([t, d]) => Object.entries(d).forEach(([j, c]) => ctas.push([c, `${c} · ${t === "ret" ? "Retenciones" : t === "perc" ? "Percepciones" : "Bancarias"} ${JUR[j] || j}`])));
      ["iva_ret_4310", "iva_ret_2854", "iva_perc_3337"].forEach(k => ctas.push([R.cuentas[k][0], `${R.cuentas[k][0]} · ${R.cuentas[k][1]}`]));
      const frm = el(`<form class="form-grid" style="display:grid;gap:10px;grid-template-columns:repeat(2,minmax(0,1fr))">
        <label>Archivo del agente (Mis Retenciones de ARCA o padrón de la provincia, xls/xlsx/csv)<input type="file" name="externo" required></label>
        <label>Mayor de la cuenta exportado de Clarion (opcional si hay VPN)<input type="file" name="mayor"></label>
        <label>Cuenta (para leer el mayor del ERP)<select name="cuenta" class="sel">${ctas.map(([c, n]) => `<option value="${c}">${esc(n)}</option>`).join("")}</select></label>
        <label>Período (AAAA-MM)<input name="periodo" value="${S.periodo || ""}"></label>
        <div><button class="btn pri">Conciliar</button></div></form>`);
      const out = el("<div></div>");
      root.append(card("Archivos", "Empareja por número de certificado dentro del concepto del asiento y, si no hay, por importe y fecha cercana (45 días).", frm), out);
      frm.onsubmit = async ev => {
        ev.preventDefault(); out.innerHTML = '<div class="cargando">Conciliando…</div>';
        const r = await fetch(P + "/conciliacion", { method: "POST", body: new FormData(frm) }); const j = await r.json();
        if (!r.ok || j.error) { out.innerHTML = ""; out.append(aviso(esc(j.error || "Error"), "err")); return; }
        out.innerHTML = ""; const s = j.resumen;
        out.insertAdjacentHTML("beforeend", kpis([{ l: "Informado por los agentes", v: "$ " + f.N(s.informado, 2) }, { l: "Registrado en el mayor", v: "$ " + f.N(s.registrado, 2) },
          { l: "Conciliados", v: f.N(s.conciliados) }, { l: "Informado y no registrado", v: "$ " + f.N(s.informado_no_registrado, 2), s: f.N(s.n_informado_no_registrado) + " comprobantes", tono: s.n_informado_no_registrado ? "neg" : "" },
          { l: "Registrado y no informado", v: "$ " + f.N(s.registrado_no_informado, 2), s: f.N(s.n_registrado_no_informado) + " renglones", tono: s.n_registrado_no_informado ? "neg" : "" }]));
        out.append(card("Informado y no registrado", "Pedir la registración o la reimputación a la sucursal (fuente del mayor: " + esc(j.fuente_mayor) + ").",
          tabla([{ t: "Fecha", k: "fecha" }, { t: "Agente", k: "agente", x: 1 }, { t: "CUIT", k: "cuit" }, { t: "Certificado", k: "certificado" }, { t: "Régimen", k: "regimen", x: 1 }, { t: "Importe", k: "importe", fmt: v => f.N(v, 2) }], j.informado_no_registrado, { alto: 380 })));
        out.append(card("Registrado y no informado", "Reclamar el certificado al agente o revisar si está cargado en la jurisdicción equivocada.",
          tabla([{ t: "Fecha", k: "fecha" }, { t: "Asiento", k: "nro" }, { t: "Concepto", k: "concepto", x: 1 }, { t: "Importe", k: "neto", fmt: v => f.N(v, 2) }], j.registrado_no_informado, { alto: 380 })));
      };
    } });


  // ---------------------------------------------------------------- 4b · controles de consistencia
  UI.vista({ id: "imp-controles", despues: "imp-conciliacion", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Controles de consistencia", icono: "lupa",
    sub: "Clarion, ARCA y lo presentado tienen que decir lo mismo: Libro IVA contra Mis Comprobantes, Libro IVA contra la DDJJ y SIFERE contra la liquidación", filtros: [],
    render: async root => {
      const frm = el(`<form style="display:grid;gap:10px;grid-template-columns:repeat(2,minmax(0,1fr))">
        <label>Lado<select name="lado" class="sel"><option value="ventas">Ventas (Mis Comprobantes emitidos)</option><option value="compras">Compras (Mis Comprobantes recibidos)</option></select></label>
        <label>Mis Comprobantes de ARCA (xlsx o csv)<input type="file" name="arca" required></label>
        <label>LIBRO_IVA_DIGITAL_…_Cbte.TXT (lo genera Clarion)<input type="file" name="cbte" required></label>
        <label>LIBRO_IVA_DIGITAL_…_Alicuotas.TXT (opcional, suma el IVA)<input type="file" name="alicuotas"></label>
        <div><button class="btn pri">Cruzar comprobante por comprobante</button></div></form>`);
      const out = el("<div></div>");
      root.append(card("Libro IVA de Clarion contra lo que ve ARCA", "Empareja por tipo, punto de venta y número. Sólo compara los puntos de venta que trae el archivo de ARCA. Marca también los comprobantes que el libro informa en otra moneda.", frm), out);
      frm.onsubmit = async ev => {
        ev.preventDefault(); out.innerHTML = '<div class="cargando">Cruzando…</div>';
        const r = await fetch(P + "/controles/libro", { method: "POST", body: new FormData(frm) }); const j = await r.json();
        out.innerHTML = ""; if (!r.ok || j.error) { out.append(aviso(esc(j.error || "Error"), "err")); return; }
        const s = j.resumen;
        out.insertAdjacentHTML("beforeend", kpis([{ l: "Comprobantes en el libro", v: f.N(s.libro), s: "puntos de venta " + s.puntos_de_venta.join(", ") }, { l: "En ARCA", v: f.N(s.arca) },
          { l: "Coinciden", v: f.N(s.coinciden) }, { l: "Con diferencia de importe", v: f.N(s.con_diferencia), tono: s.con_diferencia ? "neg" : "" },
          { l: "Sólo en ARCA", v: f.N(s.solo_arca), tono: s.solo_arca ? "neg" : "" }, { l: "Sólo en el libro", v: f.N(s.solo_libro), tono: s.solo_libro ? "neg" : "" },
          { l: "Otra moneda en el libro", v: f.N(s.moneda_distinta), tono: s.moneda_distinta ? "neg" : "" }]));
        const t = (titulo, nota, filas, cols) => { if (filas.length) out.append(card(titulo, nota, tabla(cols, filas, { alto: 380 }))); };
        t("Con diferencia de importe", "", j.con_diferencia, [{ t: "Tipo", k: "tipo" }, { t: "PV", k: "pv" }, { t: "Número", k: "nro" }, { t: "Cliente", k: "nombre_libro", x: 1 }, { t: "Libro", k: "total_libro", fmt: v => f.N(v, 2) }, { t: "ARCA", k: "total_arca", fmt: v => f.N(v, 2) }, { t: "Diferencia", k: "dif_total", fmt: v => f.N(v, 2), signo: 1 }]);
        t("Sólo en ARCA (falta en el libro)", "Comprobantes emitidos o recibidos que no están en el Libro IVA de Clarion.", j.solo_arca, [{ t: "Fecha", k: "fecha_arca" }, { t: "Tipo", k: "tipo" }, { t: "PV", k: "pv" }, { t: "Número", k: "nro" }, { t: "Nombre", k: "nombre_arca", x: 1 }, { t: "Total", k: "total_arca", fmt: v => f.N(v, 2) }]);
        t("Sólo en el libro (ARCA no lo tiene)", "", j.solo_libro, [{ t: "Fecha", k: "fecha_libro" }, { t: "Tipo", k: "tipo" }, { t: "PV", k: "pv" }, { t: "Número", k: "nro" }, { t: "Nombre", k: "nombre_libro", x: 1 }, { t: "Total", k: "total_libro", fmt: v => f.N(v, 2) }]);
        t("Moneda distinta", "El libro de Clarion informa el comprobante en dólares con tipo de cambio, y ARCA lo tiene en pesos por el mismo importe. Revisar con Sistemas cómo arma Clarion el TXT antes de presentarlo.", j.moneda_distinta, [{ t: "Tipo", k: "tipo" }, { t: "PV", k: "pv" }, { t: "Número", k: "nro" }, { t: "Nombre", k: "nombre_libro", x: 1 }, { t: "Moneda libro", k: "moneda_libro" }, { t: "TC libro", k: "tc", fmt: v => f.N(v, 2) }, { t: "Moneda ARCA", k: "moneda_arca" }, { t: "Total", k: "total_libro", fmt: v => f.N(v, 2) }]);
      };
      const C = (await api(P + "/controles")).controles;
      const dif = C.filter(c => c.estado !== "ok");
      root.append(card("Controles mes a mes con lo presentado", `${f.N(C.length)} controles sobre el histórico importado; ${f.N(dif.length)} con diferencia mayor a $ 1.000.`,
        tabla([{ t: "Mes", k: "periodo", fmt: f.mes }, { t: "Control", k: "control", x: 1 }, { t: "Fuente", k: "a", fmt: v => f.N(v, 2) }, { t: "Presentado", k: "b", fmt: v => f.N(v, 2) }, { t: "Diferencia", k: "dif", fmt: v => f.N(v, 2), signo: 1 }, { t: "Estado", k: "estado", fmt: sello }, { t: "Nota", k: "nota", x: 1 }],
          C.slice().reverse(), { alto: 520 })));
    } });
  // ---------------------------------------------------------------- 5 · optimizador
  UI.vista({ id: "imp-optimizador", despues: "imp-controles", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Optimizador impositivo", icono: "riesgo",
    sub: "Dónde DESAB paga de más o antes de tiempo, cuánto vale cada palanca por año y cuál es el paso siguiente", filtros: [],
    render: async root => {
      const O = await api(P + "/optimizador");
      if (!O.palancas.length) { root.append(aviso(esc(O.aviso || "Sin palancas detectadas."))); return; }
      root.insertAdjacentHTML("beforeend", kpis([{ l: "Efecto anual estimado", v: ar(O.total_anual), s: O.total_anual_usd ? "≈ USD " + f.usd(O.total_anual_usd) : "" },
        { l: "Palancas detectadas", v: f.N(O.palancas.length) }, { l: "Histórico analizado", v: `${f.mes(O.desde)} a ${f.mes(O.hasta)}`, s: `${O.meses} meses` },
        { l: "Costo de oportunidad", v: pct(O.tasa_anual, 0), s: "anual en pesos (Reglas)" }]));
      root.append(aviso("Todas las palancas son caminos legales: exclusiones y reducciones de regímenes de recaudación, uso de saldos de libre disponibilidad, correcta asignación de ingresos y gastos en el Convenio y revisión de bases. Cada una se valida con el Estudio Mellana antes de aplicarla; el efecto es una estimación con el supuesto que se indica."));
      const g = grafDiv(), ps = O.palancas.filter(p => p.efecto_anual > 0);
      root.append(card("Efecto anual por palanca", "Pesos por año; las que no suman al total se muestran abajo como complemento.", g));
      G.barras(g, { cats: ps.map(p => p.titulo), horizontal: true, unidad: "M", series: [{ n: "Efecto anual", d: ps.map(p => p.efecto_anual), slot: 2 }] });
      O.palancas.forEach(p => {
        const cuerpo = el(`<div><p>${esc(p.evidencia)}</p><p><b>Qué hacer:</b> ${esc(p.accion)}</p><p class="mut">Supuesto: ${esc(p.supuesto)} · Confianza: ${esc(p.confianza)}</p></div>`);
        const c = card(`${esc(p.titulo)} <span class="chip">${esc(p.grupo)}</span>`, p.efecto_anual ? `Efecto anual estimado: <b>${ar(p.efecto_anual)}</b>` : "No suma al total", cuerpo);
        if (p.serie && p.serie.periodos) {
          const gg = grafDiv(); cuerpo.append(gg);
          if (p.serie.saldo_favor) G.barras(gg, { cats: p.serie.periodos.map(f.mes), unidad: "M", series: [{ n: "Impuesto", d: p.serie.impuesto, slot: 0 }, { n: "Percepciones", d: p.serie.perc, slot: 4 }, { n: "Bancarias", d: p.serie.banc, slot: 5 }, { n: "Retenciones", d: p.serie.ret, slot: 6 }], ref: { n: "Saldo a favor", d: p.serie.saldo_favor } });
          else if (p.serie.sld) G.lineas(gg, { x: p.serie.periodos, xFmt: f.mes, xTip: f.mes, unidad: "M", series: [{ n: "Libre disponibilidad", d: p.serie.sld, slot: 0 }, { n: "Retenciones", d: p.serie.ret, slot: 4, punteada: true }] });
        }
        if (p.id === "cm05" && p.detalle) cuerpo.append(tabla([{ t: "Mover 1 punto de", k: "a" }, { t: "a", k: "de" }, { t: "Impuesto anual", k: "impuesto_anual", fmt: v => f.S(v, 1) + " M", signo: 1 }], p.detalle.slice(0, 6), {}));
        root.append(c);
      });
      // simulador de coeficientes
      const E = await estado(); const per = E.periodos[E.periodos.length - 1];
      const coef = E.reglas.coeficientes.valores;
      const frm = el(`<div><div class="fila f5" style="display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px">${Object.keys(JUR).map(j => `<label>${JUR[j]}<input type="number" step="0.0001" data-j="${j}" value="${coef[j]}"></label>`).join("")}</div>
        <button class="btn chico" style="margin-top:8px">Simular ${esc(f.mes(per))}</button><div class="res" style="margin-top:8px"></div></div>`);
      root.append(card("Simulador de coeficientes (CM05)", "Recalcula el último mes presentado con otros coeficientes. Tienen que sumar 1.", frm));
      frm.querySelector("button").onclick = async () => {
        const c = {}; frm.querySelectorAll("input").forEach(i => c[i.dataset.j] = +i.value);
        const s = Object.values(c).reduce((a, b) => a + b, 0); if (Math.abs(s - 1) > 0.0005) { toast(`Los coeficientes suman ${f.N(s, 4)}`); return; }
        const r = await api(P + "/optimizador/simular", { method: "POST", body: { periodo: per, coef: c } });
        frm.querySelector(".res").innerHTML = ""; frm.querySelector(".res").append(tabla([{ t: "Jurisdicción", k: "j", fmt: v => JUR[v] }, { t: "Actual", k: "a", fmt: ar }, { t: "Simulado", k: "s", fmt: ar }, { t: "Diferencia", k: "d", fmt: v => f.S(v, 2) + " M", signo: 1 }],
          Object.keys(JUR).map(j => ({ j, a: r.actual[j], s: r.simulado[j], d: r.simulado[j] - r.actual[j] })), {}));
        toast(`Diferencia del mes: ${f.S(r.diferencia_mes, 2)} M; por año ≈ ${f.S(r.diferencia_mes * 12, 1)} M`, 7000);
      };
    } });

  // ---------------------------------------------------------------- 6 · calendario
  UI.vista({ id: "imp-calendario", despues: "imp-optimizador", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Calendario del cierre", icono: "calendario",
    sub: "Tareas contables e impositivas del mes, vencimientos y en qué pantalla se resuelve cada una", filtros: [],
    render: async root => {
      const hoy = new Date().toISOString().slice(0, 7);
      const T = (await api(`${P}/calendario?mes=${hoy}`)).tareas;
      root.append(card(`Mes de ${f.mes(hoy)}`, "Del «Descriptivo tareas impuestos» y los controles del departamento. Las tareas de asientos toman el estado de la propuesta.",
        tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Tarea", k: "tarea", x: 1 }, { t: "Grupo", k: "grupo" }, { t: "Responsable", k: "responsable" }, { t: "Dónde se resuelve", k: "pantalla" }, { t: "Estado", k: "estado", fmt: sello }], T, {})));
    } });

  // ---------------------------------------------------------------- 7 · reglas e histórico
  UI.vista({ id: "imp-reglas", despues: "imp-calendario", grupo: "Impuestos y cierre mensual", modulo: "impuestos", titulo: "Reglas e histórico", icono: "engranaje",
    sub: "Coeficientes, alícuotas, cuentas contables y sucursales; importación de las planillas presentadas", filtros: [],
    render: async root => {
      const { reglas: R } = await api(P + "/reglas");
      const up = el(`<form><input type="file" name="archivos" multiple accept=".zip,.xlsx,.xls,.txt"> <button class="btn chico pri">Importar</button><pre class="mut log" style="white-space:pre-wrap;margin-top:8px"></pre></form>`);
      root.append(card("Histórico: planillas presentadas", "Zip o archivos sueltos con la estructura AAAA/AAAA-MM: 6. Desab. IIBB, 7. Asientos tasas Municipales, DESAB - DDJ IVA y los TXT de SIFERE. Se puede repetir: el último archivo de cada mes reemplaza al anterior.", up));
      up.onsubmit = async ev => { ev.preventDefault(); up.querySelector(".log").textContent = "Importando…";
        const r = await fetch(P + "/historico/importar", { method: "POST", body: new FormData(up) }); const j = await r.json();
        up.querySelector(".log").textContent = j.error || (j.log || []).join("\n"); ESTADO = null; };
      const ed = edita();
      const inp = (v, k, w = 80) => ed ? `<input type="number" step="0.0001" data-k="${k}" value="${v}" style="width:${w}px">` : f.N(v, 4);
      const coef = el(`<div>${Object.entries(R.coeficientes.valores).map(([j, v]) => `<label style="margin-right:14px">${JUR[j]} ${inp(v, "coef." + j)}</label>`).join("")}</div>`);
      root.append(card(`Coeficientes unificados ${R.coeficientes.anio}`, `Del CM05. Versión de reglas ${R.version}${R.modificado ? ` · modificada el ${esc(R.modificado)} por ${esc(R.modificado_por)}` : ""}.`, coef));
      const t = el(`<div class="tw"><table class="t"><thead><tr><th>Actividad</th><th>Nombre</th><th>Régimen</th>${Object.values(JUR).map(n => `<th>${n}</th>`).join("")}</tr></thead><tbody>${R.actividades.map((a, i) =>
        `<tr><td>${a.cod}</td><td class="x">${esc(a.nombre)}</td><td>${a.regimen}</td>${Object.keys(JUR).map(j => `<td>${ed ? `<input type="number" step="0.0001" data-k="alic.${i}.${j}" value="${a.alic[j] ?? 0}" style="width:76px">` : pct(a.alic[j])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
      root.append(card("Alícuotas por actividad y jurisdicción", "Proporción (0,03 = 3 %). Revisar contra cada ley impositiva anual.", t));
      root.append(card("Sucursales y cuentas", "Sufijo de las cuentas de venta, cuenta de Ingresos Brutos, cuenta de tasas, provincia y municipio.",
        tabla([{ t: "Sucursal", k: "nombre" }, { t: "Sufijo", k: "sufijo" }, { t: "Cuenta IIBB", k: "cta_iibb" }, { t: "Cuenta tasas", k: "cta_tasa" }, { t: "Provincia", k: "jur", fmt: v => JUR[v] || v }, { t: "Municipio", k: "municipio" }], R.sucursales, { alto: 360 })));
      root.append(card("Cuentas de los asientos", "Las que dicen «verificar» hay que confirmarlas contra el plan de cuentas antes de aprobar el primer asiento.",
        tabla([{ t: "Uso", k: "k" }, { t: "Cuenta", k: "c" }, { t: "Nombre", k: "n", x: 1 }], Object.entries(R.cuentas).map(([k, v]) => ({ k, c: v[0], n: v[1] })), { alto: 360 })));
      const op = el(`<div>Costo de oportunidad anual en pesos ${inp(R.optimizador.tasa_anual_ars, "opt.tasa")} <span class="mut">(tasa de colocación o inflación esperada; se usa para valuar el dinero inmovilizado)</span></div>`);
      root.append(card("Optimizador", "", op));
      if (ed) {
        const b = el(`<div class="fila" style="flex-wrap:wrap;gap:8px"><button class="btn pri">Guardar reglas</button></div>`); root.append(b);
        b.querySelector("button").onclick = async () => {
          const cambios = { coeficientes: JSON.parse(JSON.stringify(R.coeficientes)), actividades: JSON.parse(JSON.stringify(R.actividades)), optimizador: { ...R.optimizador } };
          root.querySelectorAll("input[data-k]").forEach(i => { const p = i.dataset.k.split("."), v = +i.value;
            if (p[0] === "coef") cambios.coeficientes.valores[p[1]] = v; else if (p[0] === "alic") cambios.actividades[+p[1]].alic[p[2]] = v; else if (p[0] === "opt") cambios.optimizador.tasa_anual_ars = v; });
          const motivo = prompt("Motivo del cambio (queda en el historial)"); if (motivo === null) return;
          try { await api(P + "/reglas", { method: "POST", body: { cambios, motivo } }); toast("Reglas guardadas."); ESTADO = null; UI.rutear(); } catch (e) { toast(e.message, 7000); }
        };
      }
    } });
})();
