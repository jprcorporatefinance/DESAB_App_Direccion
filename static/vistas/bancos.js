/* DESAB · Bancos — posición bancaria (Interbanking), movimientos, conciliación contra libros y conexión.
   Usa la librería común (UI, G). Estado de cada pantalla en `st` (y la cuenta/mes elegidos en localStorage). */
"use strict";
(function () {
  const { el, card, kpis, tabla, seg, pestanas, api, toast, f, esc, col } = UI;
  const st = { mov: { tipo: "", sentido: "", q: "", cuenta: "" }, conc: { pestana: "sug", selB: new Set(), selL: new Set(), filtroB: "", filtroL: "" }, imp: {} };
  try { Object.assign(st.conc, JSON.parse(localStorage.getItem("desab.bancos.conc") || "{}"), { selB: new Set(), selL: new Set() }); } catch (e) { }
  const guardar = () => { try { localStorage.setItem("desab.bancos.conc", JSON.stringify({ cuenta: st.conc.cuenta, mes: st.conc.mes, pestana: st.conc.pestana })); } catch (e) { } };
  const hoy = new Date(), mesActual = hoy.toISOString().slice(0, 7);
  const N2 = x => f.N(x, 2), M = (x, mon) => mon === "USD" ? "U$S " + f.N(x, 0) : "$ " + f.M(x, 1) + " M";
  const sig = x => `<span class="${UI.cls(x)}">${N2(x)}</span>`;
  const ORIGEN = { api: ["ok", "Interbanking"], archivo: ["neu", "archivo"], erp: ["neu", "extracto ERP"], demo: ["av", "DEMO"], manual: ["neu", "manual"] };
  const chipOrigen = o => { const c = ORIGEN[o] || ["neu", o || "–"]; return `<span class="chip ${c[0]}">${c[1]}</span>`; };
  const MODO = { api: ["ok", "Modo API · en línea"], archivo: ["neu", "Modo archivo"], demo: ["av", "Modo DEMO"] };
  function avisoModo(r) {
    const m = MODO[r.modo] || ["neu", r.modo];
    return el(`<div class="aviso ${r.modo === "demo" ? "" : "info"}"><span class="chip ${m[0]}">${m[1]}</span> ${r.modo === "demo" ? '<span class="demo">DEMO</span> ' : ""}${esc(r.explica_modo || "")}${r.ultimo_error ? `<div style="margin-top:6px"><b>Último error:</b> ${esc(r.ultimo_error)}</div>` : ""}</div>`);
  }
  const fechaHora = s => s ? f.fecha(s) + " " + String(s).slice(11, 16) : "–";
  async function actualizar(btn) {
    btn.disabled = true; btn.textContent = "Actualizando…";
    try { const r = await api("/api/bancos/actualizar", { method: "POST", body: {} }); toast(r.archivo || (r.demo ? `Demo regenerado: ${r.demo.cuentas} cuentas` : `Leídas ${r.cuentas} cuentas y ${r.movimientos} movimientos${r.errores && r.errores.length ? " · con errores" : ""}`)); UI.rutear(); }
    catch (e) { toast(e.message, 7000); btn.disabled = false; btn.textContent = "Actualizar ahora"; }
  }

  // ================================================================ Posición bancaria
  UI.vista({ id: "bancos-posicion", grupo: "Bancos", titulo: "Posición bancaria", sub: "Saldos en línea por banco y moneda, proyectado a 24/48 h y comparación con libros", icono: "banco",
    render: async (root) => {
      const r = await api("/api/bancos/posicion");
      root.append(avisoModo(r));
      const T = r.totales, A = T.ARS || { saldo: 0, proy24: 0, proy48: 0, libros: 0 }, U = T.USD || { saldo: 0, proy24: 0, proy48: 0, libros: 0 }, tc = r.tc;
      const c = r.conciliacion || {};
      const difLib = r.cuentas.filter(x => x.moneda === "ARS" && x.diferencia != null).reduce((a, x) => a + x.diferencia, 0);
      if (r.sin_saldo_banco) { posicionSinSaldo(root, r, A, U, tc, c); return; }
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Saldo en pesos", v: "$ " + f.M(A.saldo, 1) + " M", s: `${A.cuentas || 0} cuentas · leído ${fechaHora(r.ultima_lectura)}`, ayuda: "Suma de los saldos contables informados por el banco en las cuentas en pesos (los saldos negativos son descubiertos)." },
        { l: "Saldo en dólares", v: "U$S " + f.N(U.saldo, 0), s: `${U.cuentas || 0} cuentas`, ayuda: "Suma de los saldos contables de las cuentas en dólares." },
        { l: "Total equivalente", v: tc ? "$ " + f.M(A.saldo + U.saldo * tc, 1) + " M" : "–", s: tc ? `dólar a $ ${f.N(tc, 2)} (mediana de las últimas cargas del ERP)` : "sin cotización", ayuda: "Pesos más dólares convertidos a la cotización del ERP." },
        { l: "Proyectado 24 h", v: "$ " + f.M(A.proy24, 1) + " M", d: "U$S " + f.N(U.proy24, 0), dc: "", ayuda: "Saldo proyectado a 24 h que informa el banco (incluye cheques depositados y débitos programados que se acreditan o debitan mañana)." },
        { l: "Proyectado 48 h", v: "$ " + f.M(A.proy48, 1) + " M", d: "U$S " + f.N(U.proy48, 0), ayuda: "Saldo proyectado a 48 h que informa el banco." },
        { l: "Banco − libros ($)", v: "$ " + f.M(difLib, 1) + " M", tono: Math.abs(difLib) > 1e6 ? "av" : "pos", s: "suma de las cuentas en pesos con cuenta contable asignada", ayuda: "Diferencia entre el saldo según banco y el saldo de la cuenta contable a hoy. La explica la conciliación de cada cuenta." },
        { l: "Partidas por conciliar", v: f.N(c.cantidad || 0), tono: (c.cantidad || 0) ? "av" : "pos", s: c.mas_antigua ? `la más antigua: ${f.fecha(c.mas_antigua.fecha)} (${c.mas_antigua.banco})` : "sin conciliaciones calculadas", ayuda: "Partidas sin pareja de la última conciliación calculada de cada cuenta (no incluye sugerencias por confirmar)." },
      ]));
      const b = el(`<button class="btn pri chico">Actualizar ahora</button>`); b.onclick = () => actualizar(b);
      // barras por banco y moneda (dólares convertidos a pesos para un solo eje)
      const fila1 = el(`<div class="fila f21"></div>`);
      const g1 = UI.grafDiv("alto"), pb = r.por_banco;
      const c1 = card("Saldo por banco y moneda", tc ? `En millones de pesos; los dólares, convertidos a $ ${f.N(tc, 2)}.` : "En millones de pesos (sin cotización para los dólares).", g1, { acc: "" });
      c1.querySelector(".acc") ? c1.querySelector(".acc").append(b) : c1.querySelector(".cab").append(b);
      fila1.append(c1);
      G.barras(g1, { cats: pb.map(x => x.banco), horizontal: true, apilado: true, unidad: "M",
        series: [{ n: "En pesos", d: pb.map(x => x.ARS) }, { n: "En dólares (equivalente en $)", d: pb.map(x => x.USD * (tc || 0)) }],
        nota: j => pb[j].USD ? `Dólares: U$S ${f.N(pb[j].USD, 0)}` : "" });
      const gP = UI.grafDiv();
      fila1.append(card("Proyectado del banco", "Saldo de hoy y proyectado a 24 y 48 horas, en millones de pesos (cuentas en pesos).", gP));
      G.barras(gP, { cats: ["Hoy", "24 h", "48 h"], unidad: "M", series: [{ n: "Pesos", d: [A.saldo, A.proy24, A.proy48] }],
        nota: j => ["Saldo contable informado por el banco.", "Incluye lo que se acredita o debita mañana.", "Incluye lo que se acredita o debita pasado mañana."][j] + (U.saldo ? ` Dólares: U$S ${f.N([U.saldo, U.proy24, U.proy48][j], 0)}.` : "") });
      root.append(fila1);
      // saldo diario
      const fila2 = el(`<div class="fila f2"></div>`);
      const gA = UI.grafDiv(), gU = UI.grafDiv();
      fila2.append(card("Saldo diario en pesos", "Suma de las cuentas en pesos al cierre de cada día (últimos 60 días), en millones.", gA));
      fila2.append(card("Saldo diario en dólares", "Suma de las cuentas en dólares al cierre de cada día.", gU));
      root.append(fila2);
      const sA = r.serie.ARS, sU = r.serie.USD;
      if (sA.x.length) G.lineas(gA, { x: sA.x, xFmt: v => f.fecha(v).slice(0, 5), xTip: v => f.fecha(v), unidad: "M", cero: true, series: [{ n: "Saldo en pesos", d: sA.y, area: true }] }); else gA.innerHTML = '<div class="vacio">Sin saldos diarios: el extracto no trae saldo o todavía no se leyó la API.</div>';
      if (sU.x.length) G.lineas(gU, { x: sU.x, xFmt: v => f.fecha(v).slice(0, 5), xTip: v => f.fecha(v), unidad: "N", series: [{ n: "Saldo en dólares", d: sU.y, area: true, slot: 1 }] }); else gU.innerHTML = '<div class="vacio">Sin cuentas en dólares con saldo diario.</div>';
      // tabla por cuenta
      root.append(card("Cuentas", "Saldo según banco y según libros (cuenta contable del ERP a hoy). Hacé clic en una cuenta para conciliarla.", tabla([
        { t: "Banco", k: "banco_nombre" }, { t: "Cuenta", k: "numero" }, { t: "Moneda", k: "moneda" },
        { t: "Saldo contable", k: "contable", fmt: sig }, { t: "Operativo", k: "operativo", fmt: N2 }, { t: "Proy. 24 h", k: "proy24", fmt: N2 }, { t: "Proy. 48 h", k: "proy48", fmt: N2 },
        { t: "Libros", k: "libros", fmt: v => v == null ? '<span class="mut">sin mapeo</span>' : N2(v) }, { t: "Banco − libros", k: "diferencia", fmt: v => v == null ? "–" : sig(v) },
        { t: "Cuenta contable", k: "cod" }, { t: "Fuente", k: "origen", fmt: chipOrigen }, { t: "Al", k: "fecha", fmt: f.fecha },
      ], r.cuentas, { alto: 520, clic: x => { st.conc.cuenta = x.cuenta; guardar(); location.hash = "#/bancos-conciliacion"; } })));
    } });

  // Posición con extractos reales del ERP pero sin el saldo que informa el banco (llega con Interbanking):
  // saldo según libros, movimientos del extracto de los últimos 30 días y la última fecha de extracto de cada cuenta.
  function posicionSinSaldo(root, r, A, U, tc, c) {
    const conExtracto = r.cuentas.filter(x => x.movs_30);
    root.append(el(`<div class="aviso"><b>Datos reales del ERP.</b> Los saldos son los de los libros (cuenta contable a hoy) y los movimientos son los del extracto que Tesorería cargó en el ERP (último: ${f.fecha(r.ultimo_extracto)}). El <b>saldo que informa el banco</b> y el proyectado a 24/48 h quedan sin dato hasta conectar Interbanking: el extracto del ERP no trae saldo.</div>`));
    root.insertAdjacentHTML("beforeend", kpis([
      { l: "Saldo en pesos según libros", v: "$ " + f.M(A.libros, 1) + " M", s: `${A.cuentas || 0} cuentas con cuenta contable`, ayuda: "Suma de los saldos de las cuentas contables de bancos en pesos a hoy (los negativos son giros en descubierto registrados)." },
      { l: "Saldo en dólares según libros", v: "U$S " + f.N(U.libros, 0), s: `${U.cuentas || 0} cuentas`, ayuda: "Suma de los saldos de las cuentas contables de bancos en dólares a hoy." },
      { l: "Total equivalente (libros)", v: tc ? "$ " + f.M(A.libros + U.libros * tc, 1) + " M" : "–", s: tc ? `dólar a $ ${f.N(tc, 2)}` : "sin cotización", ayuda: "Pesos más dólares convertidos a la cotización del ERP." },
      { l: "Créditos del extracto (30 días)", v: "$ " + f.M(A.creditos_30 || 0, 1) + " M", s: `${f.N(A.movs_30 || 0)} movimientos en ${conExtracto.length} cuentas`, ayuda: "Acreditaciones de los últimos 30 días según el extracto bancario cargado en el ERP (cuentas en pesos)." },
      { l: "Débitos del extracto (30 días)", v: "$ " + f.M(A.debitos_30 || 0, 1) + " M", s: "cuentas en pesos", ayuda: "Débitos de los últimos 30 días según el extracto bancario cargado en el ERP." },
      { l: "Saldo según banco", v: "sin dato", tono: "av", s: "llega con Interbanking", ayuda: "El extracto que se carga en el ERP no trae el saldo del banco. Con las credenciales de Interbanking se lee en línea y aparece acá la diferencia banco − libros." },
      { l: "Partidas por conciliar", v: f.N(c.cantidad || 0), tono: (c.cantidad || 0) ? "av" : "pos", s: c.mas_antigua ? `la más antigua: ${f.fecha(c.mas_antigua.fecha)} (${c.mas_antigua.banco})` : "sin conciliaciones calculadas", ayuda: "Partidas sin pareja de la última conciliación calculada de cada cuenta." },
    ]));
    const fila1 = el(`<div class="fila f2"></div>`);
    const g1 = UI.grafDiv("alto"), pb = r.por_banco.filter(x => x.ARS || x.USD);
    fila1.append(card("Saldo por banco según libros", tc ? `En millones de pesos; los dólares, convertidos a $ ${f.N(tc, 2)}.` : "En millones de pesos.", g1));
    const g2 = UI.grafDiv("alto"), fl = conExtracto.filter(x => x.moneda === "ARS").sort((a, b) => (b.creditos_30 + b.debitos_30) - (a.creditos_30 + a.debitos_30));
    fila1.append(card("Movimientos del extracto, últimos 30 días", "Créditos y débitos por cuenta en pesos, en millones, según el extracto cargado en el ERP.", g2));
    root.append(fila1);
    G.barras(g1, { cats: pb.map(x => x.banco), horizontal: true, apilado: true, unidad: "M",
      series: [{ n: "En pesos", d: pb.map(x => x.ARS) }, { n: "En dólares (equivalente en $)", d: pb.map(x => x.USD * (tc || 0)) }],
      nota: j => pb[j].USD ? `Dólares: U$S ${f.N(pb[j].USD, 0)}` : "" });
    if (fl.length) G.barras(g2, { cats: fl.map(x => `${x.banco_nombre} ${x.numero}`), horizontal: true, unidad: "M",
      series: [{ n: "Créditos", d: fl.map(x => x.creditos_30 || 0) }, { n: "Débitos", d: fl.map(x => -(x.debitos_30 || 0)) }] });
    else g2.innerHTML = '<div class="vacio">Sin movimientos de extracto en los últimos 30 días.</div>';
    root.append(card("Cuentas", "Saldo según libros y movimientos del extracto. Las cuentas sin extracto en el ERP se completan con Interbanking o importando el extracto. Hacé clic en una cuenta para conciliarla.", tabla([
      { t: "Banco", k: "banco_nombre" }, { t: "Cuenta", k: "numero" }, { t: "Moneda", k: "moneda" },
      { t: "Libros", k: "libros", fmt: v => v == null ? '<span class="mut">–</span>' : sig(v) },
      { t: "Créditos 30 d", k: "creditos_30", fmt: v => v == null ? "–" : N2(v) }, { t: "Débitos 30 d", k: "debitos_30", fmt: v => v == null ? "–" : N2(v) },
      { t: "Movs. 30 d", k: "movs_30", fmt: v => v ? f.N(v) : '<span class="mut">0</span>' },
      { t: "Último extracto", k: "fecha", fmt: v => v ? f.fecha(v) : '<span class="mut">sin extracto</span>' },
      { t: "Saldo banco", k: "contable", fmt: () => '<span class="mut">sin dato</span>' },
      { t: "Cuenta contable", k: "cod" }, { t: "Fuente", k: "origen", fmt: chipOrigen },
    ], r.cuentas, { alto: 560, clic: x => { st.conc.cuenta = x.cuenta; guardar(); location.hash = "#/bancos-conciliacion"; } })));
  }

  // ================================================================ Movimientos
  UI.vista({ id: "bancos-movimientos", grupo: "Bancos", titulo: "Movimientos", sub: "Movimientos del banco: del día, anteriores y diferidos", icono: "tabla",
    render: async (root) => {
      const m = st.mov;
      m.desde = m.desde || (UI.embed && UI.embed.desde("dia")) || new Date(Date.now() - 30 * 864e5).toISOString().slice(0, 10); m.hasta = m.hasta || (UI.embed && UI.embed.desde("dia") && UI.embed.hasta("dia")) || new Date(Date.now() + 5 * 864e5).toISOString().slice(0, 10);
      const qs = new URLSearchParams({ desde: m.desde, hasta: m.hasta }); ["cuenta", "tipo", "sentido", "q"].forEach(k => m[k] && qs.set(k, m[k]));
      const [r, e] = await Promise.all([api("/api/bancos/movimientos?" + qs), api("/api/bancos/estado")]);
      root.append(avisoModo({ ...e, ultimo_error: null }));
      const ctas = e.cuentas.filter(c => c.n_mov);
      const barra = el(`<div class="card" style="margin-bottom:16px"><div style="display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end">
        <div class="filtro"><label>Cuenta</label><select id="mC"><option value="">Todas</option>${ctas.map(c => `<option value="${esc(c.id)}" ${c.id === m.cuenta ? "selected" : ""}>${esc(c.banco_nombre)} ${esc(c.numero)} (${c.moneda})</option>`).join("")}</select></div>
        <div class="filtro"><label>Desde</label><input class="c" type="date" id="mD" value="${m.desde}"></div><div class="filtro"><label>Hasta</label><input class="c" type="date" id="mH" value="${m.hasta}"></div>
        <div class="filtro"><label>Buscar</label><input class="c" id="mQ" placeholder="texto, CUIT, comprobante o importe" value="${esc(m.q)}" style="min-width:240px"></div>
        <div class="filtro"><label>Tipo</label><span id="mT"></span></div><div class="filtro"><label>Sentido</label><span id="mS"></span></div>
        <button class="btn pri" id="mB">Buscar</button></div></div>`);
      barra.querySelector("#mT").append(seg([["", "Todos"], ["dia", "Del día"], ["anteriores", "Anteriores"], ["diferidos", "Diferidos"]], m.tipo, v => { m.tipo = v; UI.rutear(); }));
      barra.querySelector("#mS").append(seg([["", "Todo"], ["creditos", "Créditos"], ["debitos", "Débitos"]], m.sentido, v => { m.sentido = v; UI.rutear(); }));
      const ir = () => { m.cuenta = barra.querySelector("#mC").value; m.desde = barra.querySelector("#mD").value; m.hasta = barra.querySelector("#mH").value; m.q = barra.querySelector("#mQ").value.trim(); UI.rutear(); };
      barra.querySelector("#mB").onclick = ir; barra.querySelector("#mQ").onkeydown = ev => { if (ev.key === "Enter") ir(); };
      barra.querySelector("#mC").onchange = ir;
      root.append(barra);
      const t = r.totales, k = [];
      Object.entries(t).forEach(([mon, x]) => { k.push({ l: `Créditos (${mon})`, v: M(x.creditos, mon), s: `${x.n} movimientos` }); k.push({ l: `Débitos (${mon})`, v: M(x.debitos, mon) }); });
      const conc = r.movimientos.filter(x => x.conciliado).length;
      k.push({ l: "Conciliados", v: r.movimientos.length ? f.P(conc / r.movimientos.length) : "–", s: `${conc} de ${r.movimientos.length}`, ayuda: "Movimientos del banco que ya tienen pareja confirmada en libros." });
      root.insertAdjacentHTML("beforeend", kpis(k));
      if (r.limite) root.append(el(`<div class="aviso">Se muestran los primeros ${r.movimientos.length} movimientos: acotá las fechas o la búsqueda.</div>`));
      root.append(card("Movimientos", `${f.fecha(r.desde)} a ${f.fecha(r.hasta)} · el importe negativo es débito`, r.movimientos.length ? tabla([
        { t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Valor", k: "fecha_valor", fmt: f.fecha }, { t: "Banco", k: "banco_nombre" }, { t: "Cuenta", k: "numero" },
        { t: "Descripción", k: "descripcion", x: true, fmt: (v, x) => esc(v) + (x.desc_banco && x.desc_banco !== v ? `<div class="mut">${esc(x.desc_banco)}</div>` : "") + (x.depositante ? `<div class="mut">${esc(x.depositante)}</div>` : "") },
        { t: "Comprobante", k: "comprobante", fmt: esc }, { t: "CUIT", k: "cuit" }, { t: "Importe", k: "importe", fmt: sig }, { t: "Mon.", k: "moneda" },
        { t: "Tipo", k: "tipo", fmt: v => ({ dia: "del día", anteriores: "anterior", diferidos: '<span class="chip av">diferido</span>' }[v] || v) },
        { t: "Fuente", k: "origen", fmt: chipOrigen }, { t: "Conciliado", k: "conciliado", fmt: v => v ? '<span class="chip ok">sí</span>' : '<span class="chip neu">no</span>' },
      ], r.movimientos, { alto: 640 }) : '<div class="vacio">No hay movimientos con esos filtros.</div>'));
    } });

  // ================================================================ Conciliación
  UI.vista({ id: "bancos-conciliacion", grupo: "Bancos", titulo: "Conciliación", sub: "Banco contra libros por cuenta y mes: puente, sugerencias, emparejamiento manual y pendientes", icono: "check",
    render: async (root) => {
      const c = st.conc; c.mes = c.mes || mesActual;
      const lista = await api("/api/bancos/conciliacion");
      if (!lista.cuentas.length) { root.append(el(`<div class="aviso">No hay cuentas bancarias con cuenta contable asignada. Completá el mapeo en <a href="#/bancos-config">Conexión y configuración</a>.</div>`)); return; }
      if (!lista.cuentas.find(x => x.id === c.cuenta)) c.cuenta = lista.cuentas[0].id;
      const barra = el(`<div class="card" style="margin-bottom:16px"><div style="display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end">
        <div class="filtro"><label>Cuenta</label><select id="cC">${lista.cuentas.map(x => `<option value="${esc(x.id)}" ${x.id === c.cuenta ? "selected" : ""}>${esc(x.banco_nombre)} ${esc(x.numero)} (${x.moneda}) · ${esc(x.cod)}</option>`).join("")}</select></div>
        <div class="filtro"><label>Mes</label><input class="c" type="month" id="cM" value="${c.mes}" max="${mesActual}"></div>
        <button class="btn" id="cR" title="Relee los libros del ERP y recalcula">Releer libros y recalcular</button><span class="sp" style="flex:1"></span><span id="cEst"></span></div></div>`);
      root.append(barra);
      const ir = () => { c.cuenta = barra.querySelector("#cC").value; c.mes = barra.querySelector("#cM").value || mesActual; c.selB.clear(); c.selL.clear(); guardar(); UI.rutear(); };
      barra.querySelector("#cC").onchange = ir; barra.querySelector("#cM").onchange = ir;
      let r;
      try { r = await api(`/api/bancos/conciliacion?cuenta=${encodeURIComponent(c.cuenta)}&mes=${c.mes}${c.refrescar ? "&refrescar=1" : ""}`); }
      catch (e) { c.refrescar = false; root.append(el(`<div class="aviso err">${esc(e.message)}</div>`)); return; }
      c.refrescar = false;
      barra.querySelector("#cR").onclick = () => { c.refrescar = true; UI.rutear(); };
      const mon = r.moneda, U = mon === "USD" ? "N" : "M", fmtM = x => mon === "USD" ? "U$S " + f.N(x, 2) : (Math.abs(x) >= 1e7 ? "$ " + f.M(x, 1) + " M" : "$ " + f.N(x, 2));
      const cerrada = r.estado === "cerrada";
      const est = barra.querySelector("#cEst");
      est.innerHTML = cerrada ? `<span class="chip ok">Cerrada</span> <span class="mut">por ${esc(r.cerrada_por)} el ${fechaHora(r.cerrada_en)}</span> ` : `<span class="chip av">Abierta</span> `;
      const bc = el(`<button class="btn chico ${cerrada ? "" : "pri"}">${cerrada ? "Reabrir" : "Cerrar el mes"}</button>`);
      bc.onclick = () => accion(cerrada ? "reabrir" : "cerrar", {}, cerrada ? "Conciliación reabierta" : "Conciliación cerrada");
      est.append(bc);
      if (lista.modo === "demo") root.append(el(`<div class="aviso"><span class="demo">DEMO</span> Los movimientos del banco son sintéticos (armados a partir de los libros reales). Los libros sí son reales.</div>`));
      if (/SUPUESTO/.test(r.fuente_saldo_banco)) root.append(el(`<div class="aviso">${esc(r.fuente_saldo_banco)}</div>`));
      const s = r.resumen;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Saldo según banco", v: fmtM(r.saldo_banco), s: `al ${f.fecha(r.hasta)}`, ayuda: r.fuente_saldo_banco },
        { l: "Saldo según libros", v: fmtM(r.saldo_libros), s: `cuenta ${r.mapeo.cod}`, ayuda: "Apertura del ejercicio más los movimientos hasta la fecha, sin el asiento de cierre." },
        { l: "Diferencia", v: fmtM(r.saldo_banco - r.saldo_libros), s: "banco − libros" },
        { l: "Sugerencias por confirmar", v: f.N(s.sugerencias), tono: s.sugerencias ? "av" : "pos", s: `${f.N(s.por_confirmar_n)} partidas involucradas` },
        { l: "Sólo en banco", v: f.N(s.pend_banco_n), s: fmtM(s.pend_banco), tono: s.pend_banco_n ? "av" : "pos" },
        { l: "Sólo en libros", v: f.N(s.pend_libros_n), s: fmtM(s.pend_libros), tono: s.pend_libros_n ? "av" : "pos" },
        { l: "Sin explicar", v: fmtM(r.residual), tono: Math.abs(r.residual) > 1 ? "neg" : "pos", s: s.mas_antigua_fecha ? `partida más antigua: ${f.fecha(s.mas_antigua_fecha)} (${s.mas_antigua_dias} días)` : "", ayuda: "Lo que el puente no explica. Debería ser cero." },
      ]));
      // saldo del extracto informado a mano
      const sm = el(`<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"><span class="mut">Saldo del extracto al cierre:</span><input class="n" id="sM" style="width:150px" value="${r.saldo_banco_manual ?? ""}" placeholder="opcional"><button class="btn chico" id="sG">Guardar</button></div>`);
      sm.querySelector("#sG").onclick = () => accion("saldo", { saldo: sm.querySelector("#sM").value.replace(/\./g, "").replace(",", ".") }, "Saldo del extracto guardado");
      const gC = UI.grafDiv("alto");
      root.append(card(`Puente de conciliación · ${f.mes(r.mes)}`, `Del saldo según banco al saldo según libros. Ventana de partidas: ${f.fecha(r.desde)} a ${f.fecha(r.hasta)} · ${r.n_banco} líneas del banco y ${r.n_libros} renglones de libros.`, gC, { acc: "" }));
      root.lastChild.querySelector(".cab").append(sm);
      G.cascada(gC, r.puente.map(p => ({ ...p, n: p.n.replace("Sólo en ", "").replace(": ", ":\n") })), { unidad: U });
      // pestañas
      const P = [["sug", `Sugerencias (${r.sugerencias.length})`], ["banco", `Sólo en banco (${r.pendientes_banco.length})`], ["libros", `Sólo en libros (${r.pendientes_libros.length})`],
        ["asientos", `Asientos propuestos (${r.propuestas.length})`], ["manual", "Emparejamiento manual"], ["conc", `Conciliados (${r.conciliados.length})`], ["antig", "Antigüedad"]];
      const cont = el(`<div></div>`);
      root.append(pestanas(P, c.pestana, v => { c.pestana = v; guardar(); dibujar(); }));
      root.append(cont);
      async function accion(acc, extra, ok) {
        try { await api(`/api/bancos/conciliacion/${acc}`, { method: "POST", body: { cuenta: c.cuenta, mes: c.mes, ...extra } }); toast(ok); UI.rutear(); }
        catch (e) { toast(e.message, 8000); }
      }
      const det = xs => xs.map(x => `<div>${f.fecha(x.fecha)} · ${esc((x.texto || "").slice(0, 90))} · <b>${N2(x.importe)}</b></div>`).join("");
      const TIPOS = { "1-1": "1 a 1", "N-1": "varias del banco → 1", "1-N": "1 → varios de libros", "N-M": "grupo del día", compensa_libros: "compensación en libros", compensa_banco: "compensación en banco" };
      function dibujar() {
        cont.innerHTML = "";
        const v = c.pestana;
        if (v === "sug") {
          const umbral = 0.8, altas = r.sugerencias.filter(x => x.score >= umbral);
          const acc = el(`<div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn pri chico">Confirmar las ${altas.length} con puntaje ≥ ${f.N(umbral, 2)}</button><button class="btn chico">Confirmar todas (${r.sugerencias.length})</button></div>`);
          const [b1, b2] = acc.querySelectorAll("button");
          b1.disabled = !altas.length;
          b1.onclick = () => accion("confirmar_todas", { sugerencias: altas }, `${altas.length} emparejamientos confirmados`);
          b2.onclick = () => { if (confirm(`¿Confirmar las ${r.sugerencias.length} sugerencias, incluidas las de puntaje bajo?`)) accion("confirmar_todas", { sugerencias: r.sugerencias }, "Sugerencias confirmadas"); };
          const filas = r.sugerencias.slice(0, 400).map((x, i) => ({ ...x, _i: i }));
          const t = filas.length ? tabla([
            { t: "Puntaje", k: "score", fmt: v => `<b>${f.P(v, 0)}</b>` }, { t: "Tipo", k: "tipo", fmt: v => TIPOS[v] || v },
            { t: "Banco", k: "banco_det", x: true, fmt: v => det(v) || '<span class="mut">–</span>' }, { t: "Libros", k: "libros_det", x: true, fmt: v => det(v) || '<span class="mut">–</span>' },
            { t: "Motivo", k: "motivo", x: true }, { t: "", k: "_i", fmt: i => `<button class="btn chico pri" data-a="ok" data-i="${i}">Confirmar</button> <button class="btn chico" data-a="no" data-i="${i}">Rechazar</button>` },
          ], filas, { alto: 620 }) : el('<div class="vacio">No hay sugerencias pendientes.</div>');
          t.querySelectorAll && t.querySelectorAll("button[data-a]").forEach(bt => bt.onclick = () => { const x = filas[+bt.dataset.i];
            bt.dataset.a === "ok" ? accion("confirmar", { banco: x.banco, libros: x.libros, tipo: x.tipo, motivo: x.motivo, score: x.score }, "Emparejamiento confirmado")
              : accion("rechazar", { banco: x.banco, libros: x.libros }, "Sugerencia rechazada: no se vuelve a proponer"); });
          cont.append(card("Sugerencias del motor", "Ordenadas por puntaje: importe, n.º de comprobante/cheque, CUIT, concepto y cercanía de fechas." + (r.sugerencias.length > 400 ? " Se muestran las primeras 400." : ""), t, { acc: "" }));
          cont.lastChild.querySelector(".cab").append(acc);
        } else if (v === "banco" || v === "libros") {
          const xs = v === "banco" ? r.pendientes_banco : r.pendientes_libros;
          cont.append(card(v === "banco" ? "Partidas sólo en el banco" : "Partidas sólo en libros",
            v === "banco" ? "El banco las registró y libros todavía no (comisiones, impuestos, transferencias sin imputar…)." : "Libros las registró y el banco todavía no (cheques no debitados, depósitos en tránsito, asientos manuales…).",
            xs.length ? tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Concepto", k: "texto", x: true, fmt: (t, x) => esc(t) + (x.asiento_aceptado ? ' <span class="chip ok">asiento aceptado</span>' : "") },
              { t: "Comprobante", k: "comprobante", fmt: esc }, { t: "CUIT", k: "cuit" }, { t: "Categoría", k: "cat", fmt: x => x || "" }, { t: "Importe", k: "importe", fmt: sig },
              { t: "Días", k: "dias" }, { t: "Antigüedad", k: "antiguedad", fmt: a => `<span class="chip ${/más de 60|31/.test(a) ? "no" : /8 a/.test(a) ? "av" : "neu"}">${a}</span>` }], xs, { alto: 620, barras: ["importe"] })
              : '<div class="vacio">No hay partidas pendientes de este lado.</div>'));
        } else if (v === "asientos") {
          const xs = r.propuestas.map((p, i) => ({ ...p.detalle, _i: i, regla: p.regla, debe: p.asiento.renglones.find(x => x.debe).cod, haber: p.asiento.renglones.find(x => x.haber).cod }));
          const acc = el(`<div style="display:flex;gap:8px"><button class="btn chico pri">Aceptar todos (${xs.length})</button><button class="btn chico">Descargar CSV para cargar en el ERP</button></div>`);
          const [ba, bd] = acc.querySelectorAll("button");
          ba.disabled = !xs.length;
          ba.onclick = async () => { for (const p of r.propuestas) { try { await api("/api/bancos/conciliacion/asiento", { method: "POST", body: { cuenta: c.cuenta, mes: c.mes, banco: p.banco, asiento: p.asiento } }); } catch (e) { toast(e.message); break; } } toast("Asientos aceptados: quedan marcados hasta que se registren en el ERP"); UI.rutear(); };
          bd.onclick = () => { const L = [["fecha", "concepto", "cuenta", "debe", "haber"]]; r.propuestas.forEach(p => p.asiento.renglones.forEach(x => L.push([p.asiento.fecha, p.asiento.concepto.replace(/;/g, ","), x.cod, String(x.debe).replace(".", ","), String(x.haber).replace(".", ",")])));
            const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["﻿" + L.map(l => l.join(";")).join("\n")], { type: "text/csv" })); a.download = `asientos_propuestos_${c.cuenta.replace(/:/g, "_")}_${c.mes}.csv`; a.click(); };
          const t = xs.length ? tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Regla", k: "regla" }, { t: "Concepto del banco", k: "texto", x: true }, { t: "Importe", k: "importe", fmt: sig },
            { t: "Debe", k: "debe" }, { t: "Haber", k: "haber" }, { t: "", k: "_i", fmt: i => `<button class="btn chico" data-i="${i}">Aceptar</button>` }], xs, { alto: 620 }) : el('<div class="vacio">No hay partidas del banco que coincidan con las reglas automáticas.</div>');
          t.querySelectorAll && t.querySelectorAll("button[data-i]").forEach(bt => bt.onclick = () => { const p = r.propuestas[+bt.dataset.i]; accion("asiento", { banco: p.banco, asiento: p.asiento }, "Asiento aceptado: falta registrarlo en el ERP"); });
          cont.append(card("Asientos propuestos por las reglas automáticas", "Comisiones, impuesto ley 25.413, IIBB, IVA, sellos e intereses que el banco debitó y faltan en libros. La plataforma no escribe en el ERP: aceptarlos los marca y el CSV sirve para cargarlos.", t, { acc: "" }));
          cont.lastChild.querySelector(".cab").append(acc);
        } else if (v === "manual") {
          const box = el(`<div class="fila f2"></div>`);
          const lado = (xs, sel, filtro, titulo) => {
            const q = (filtro || "").toLowerCase(), vis = xs.filter(x => !q || (x.texto + " " + x.importe + " " + x.fecha).toLowerCase().includes(q)).slice(0, 300);
            const d = el(`<div><input class="c" placeholder="Filtrar ${titulo.toLowerCase()} por texto, importe o fecha" value="${esc(filtro || "")}" style="width:100%;margin-bottom:8px"><div class="tw" style="max-height:440px"><table class="t"><thead><tr><th></th><th>Fecha</th><th>Concepto</th><th>Importe</th></tr></thead><tbody>${vis.map(x => `<tr><td><input type="checkbox" data-id="${esc(x.id)}" ${sel.has(x.id) ? "checked" : ""}></td><td>${f.fecha(x.fecha)}</td><td class="x">${esc(x.texto)}</td><td>${sig(x.importe)}</td></tr>`).join("")}</tbody></table></div></div>`);
            d.querySelectorAll("input[type=checkbox]").forEach(ch => ch.onchange = () => { ch.checked ? sel.add(ch.dataset.id) : sel.delete(ch.dataset.id); total(); });
            return d;
          };
          const todosB = r.pendientes_banco.concat(r.sugerencias.flatMap(s => s.banco_det.map(x => ({ ...x, texto: x.texto + " (en sugerencia)" })))), todosL = r.pendientes_libros.concat(r.sugerencias.flatMap(s => s.libros_det.map(x => ({ ...x, texto: x.texto + " (en sugerencia)" }))));
          const dB = lado(todosB, c.selB, c.filtroB, "Banco"), dL = lado(todosL, c.selL, c.filtroL, "Libros");
          dB.querySelector("input.c").onchange = e => { c.filtroB = e.target.value; dibujar(); }; dL.querySelector("input.c").onchange = e => { c.filtroL = e.target.value; dibujar(); };
          box.append(card("Banco", "Elegí una o varias líneas.", dB), card("Libros", "Elegí uno o varios renglones.", dL));
          const pie = el(`<div class="card"><div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap"><span id="tot"></span><label><input type="checkbox" id="fz"> aceptar con diferencia</label><input class="c" id="mo" placeholder="motivo (obligatorio si hay diferencia)" style="min-width:280px"><button class="btn pri" id="em">Emparejar</button><button class="btn" id="li">Limpiar</button></div></div>`);
          const imp = (xs, sel) => xs.filter(x => sel.has(x.id)).reduce((a, x) => a + x.importe, 0);
          function total() { const a = imp(todosB, c.selB), b = imp(todosL, c.selL); pie.querySelector("#tot").innerHTML = `Banco: <b>${N2(a)}</b> (${c.selB.size}) · Libros: <b>${N2(b)}</b> (${c.selL.size}) · Diferencia: ${sig(a - b)}`; }
          total();
          pie.querySelector("#li").onclick = () => { c.selB.clear(); c.selL.clear(); dibujar(); };
          pie.querySelector("#em").onclick = async () => { const ok = await accionSilenciosa("manual", { banco: [...c.selB], libros: [...c.selL], forzar: pie.querySelector("#fz").checked, motivo: pie.querySelector("#mo").value });
            if (ok) { c.selB.clear(); c.selL.clear(); toast("Emparejamiento manual guardado"); UI.rutear(); } };
          cont.append(el(`<div class="aviso info">Emparejamiento manual 1-1, 1-N o N-1: marcá las partidas de cada lado; los importes tienen que coincidir (o aceptá la diferencia con un motivo, que queda en el historial). Para compensar dos partidas del mismo lado (p. ej. un asiento y su reverso), marcá sólo esas dos.</div>`), box, pie);
        } else if (v === "conc") {
          const xs = r.conciliados.slice().reverse().map(x => ({ ...x }));
          const t = xs.length ? tabla([{ t: "N.º", k: "id" }, { t: "Tipo", k: "tipo", fmt: v => TIPOS[v] || v }, { t: "Banco", k: "banco", x: true, fmt: det }, { t: "Libros", k: "libros", x: true, fmt: det },
            { t: "Diferencia", k: "diferencia", fmt: v => v ? sig(v) : "–" }, { t: "Motivo", k: "motivo", x: true, fmt: esc }, { t: "Usuario", k: "usuario" }, { t: "Fecha", k: "fecha_conf", fmt: fechaHora },
            { t: "", k: "id", fmt: i => `<button class="btn chico" data-id="${i}">Deshacer</button>` }], xs, { alto: 620 }) : el('<div class="vacio">Todavía no hay emparejamientos confirmados en esta ventana.</div>');
          t.querySelectorAll && t.querySelectorAll("button[data-id]").forEach(bt => bt.onclick = () => accion("deshacer", { id: +bt.dataset.id }, "Emparejamiento deshecho"));
          cont.append(card("Emparejamientos confirmados", "Con historial: quién y cuándo. Deshacer devuelve las partidas a pendientes.", t));
        } else if (v === "antig") {
          const B = ["0 a 7 días", "8 a 30 días", "31 a 60 días", "más de 60 días"], suma = (xs, b) => xs.filter(x => x.antiguedad === b).reduce((a, x) => a + Math.abs(x.importe), 0), cuenta = (xs, b) => xs.filter(x => x.antiguedad === b).length;
          const g = UI.grafDiv();
          cont.append(card("Antigüedad de las partidas pendientes", `Importe absoluto ${mon === "USD" ? "en dólares" : "en millones de pesos"} por tramo de antigüedad (al ${f.fecha(r.hasta)}).`, g));
          G.barras(g, { cats: B, unidad: U, series: [{ n: "Sólo en banco", d: B.map(b => suma(r.pendientes_banco, b)) }, { n: "Sólo en libros", d: B.map(b => suma(r.pendientes_libros, b)) }],
            nota: j => `Partidas: ${cuenta(r.pendientes_banco, B[j])} en banco y ${cuenta(r.pendientes_libros, B[j])} en libros.` });
        }
      }
      async function accionSilenciosa(acc, extra) {
        try { await api(`/api/bancos/conciliacion/${acc}`, { method: "POST", body: { cuenta: c.cuenta, mes: c.mes, ...extra } }); return true; } catch (e) { toast(e.message, 8000); return false; }
      }
      dibujar();
    } });

  // ================================================================ Conexión y configuración
  UI.vista({ id: "bancos-config", grupo: "Bancos", titulo: "Conexión y configuración", sub: "Interbanking, importación de extractos, mapeo de cuentas, frecuencia y reglas", icono: "engranaje",
    render: async (root) => {
      const [e, reg] = await Promise.all([api("/api/bancos/estado"), api("/api/bancos/reglas")]);
      let contables = null, erp = null;
      try { const x = await api("/api/bancos/cuentas_erp"); contables = x.contables; erp = x; } catch (er) { root.append(el(`<div class="aviso err">No se pudo leer el ERP (plan de cuentas): ${esc(er.message)}</div>`)); }
      root.append(avisoModo(e));
      const cfg = e.config;
      // estado de la conexión
      const cr = Object.entries(e.credenciales), org = e.origen_credenciales || {};
      const ORIGEN = { entorno: "variable de entorno del servidor", archivo: "archivo del servidor", plataforma: "guardada en la plataforma" };
      const CAMPOS = [
        ["IB_CLIENT_ID", "Client ID (API key)", "password", "Del portal de desarrolladores, en la aplicación creada"],
        ["IB_CLIENT_SECRET", "Client Secret", "password", "Del portal, junto al Client ID"],
        ["IB_CUSTOMER_ID", "Código de abonado (customer-id)", "text", "Ej.: E12345A · Interbanking web › Administración"],
        ["IB_SERVICE_URL", "Redirect URL registrada", "text", "https://… idéntica a la del portal"]];
      const est = el(`<div><table class="t"><tbody>${cr.map(([k, v]) => `<tr><td>${k}</td><td style="text-align:left">${v ? `<span class="chip ok">presente</span> <span class="nota">${ORIGEN[org[k]] || ""}</span>` : '<span class="chip no">falta</span>'}</td></tr>`).join("")}
        <tr><td>Actualización programada</td><td style="text-align:left">${e.hilo ? `<span class="chip ok">activa</span> cada ${cfg.frecuencia_min} min de ${cfg.hora_desde} a ${cfg.hora_hasta} h${cfg.solo_habiles ? ", días hábiles" : ""}` : '<span class="chip neu">inactiva</span> (se activa sola cuando están las cuatro credenciales)'}</td></tr>
        <tr><td>Última lectura</td><td style="text-align:left">${fechaHora(cfg.ultima_lectura)}${e.sincronizando ? ` · <span class="chip av">leyendo ${esc(e.paso || "")}</span>` : ""}</td></tr></tbody></table>
        <div style="display:flex;gap:8px"><button class="btn" id="pr">Probar conexión</button><button class="btn pri" id="ac">Actualizar ahora</button></div>
        <details class="d" style="margin-top:12px" ${cr.every(([, v]) => v) ? "" : "open"}><summary>Cargar o cambiar las credenciales de Interbanking</summary>
        <p class="nota">Se guardan en una carpeta privada del servidor (un archivo por credencial, sólo legible por el usuario que corre la plataforma), fuera de la base y de los respaldos. Nunca se vuelven a mostrar: un campo vacío deja la credencial como está. Sólo un usuario con permiso de administración puede cambiarlas.</p>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:8px">${CAMPOS.map(([k, t, ty, ph]) => `<div class="filtro"><label>${t}${org[k] ? ` · <span class="chip ok">${org[k] === "plataforma" ? "cargada" : "del servidor"}</span>` : ""}</label>
          <input type="${ty}" data-ib="${k}" autocomplete="off" spellcheck="false" placeholder="${esc(ph)}" ${org[k] === "entorno" || org[k] === "archivo" ? "disabled" : ""} style="width:100%"></div>`).join("")}</div>
        <details style="margin-top:8px"><summary class="nota">Avanzado: ambiente de pruebas (vacío = producción)</summary>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:8px;margin-top:6px">
          <div class="filtro"><label>URL del token</label><input type="text" data-ib="IB_TOKEN_URL" placeholder="https://auth.interbanking.com.ar/cas/oidc/accessToken" style="width:100%"></div>
          <div class="filtro"><label>URL base de la API</label><input type="text" data-ib="IB_API_BASE_URL" placeholder="https://api-gw.interbanking.com.ar/api/prod/v1" style="width:100%"></div></div></details>
        <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap"><button class="btn pri" id="gC">Guardar y probar</button><button class="btn" id="bC">Borrar las credenciales guardadas</button></div>
        <details style="margin-top:10px"><summary class="nota"><b>Cómo se obtienen</b> (lo hace el administrador de Interbanking de DESAB)</summary><ol class="nota" style="margin:6px 0 0;padding-left:18px">
          <li>Pedir al ejecutivo de Interbanking el alta del plan <b>«Información Financiera»</b> de la API para el abonado de DESAB. Sin ese plan la API responde 403.</li>
          <li>Entrar a <b>developers.interbanking.com.ar</b> con el usuario administrador de Interbanking, crear una <b>aplicación</b> y suscribirla a ese plan.</li>
          <li>Al crearla, registrar una <b>Redirect URL</b> con https:// (por ejemplo https://desab.com.ar/interbanking). No tiene que existir, pero acá va idéntica.</li>
          <li>Copiar el <b>Client ID</b> y el <b>Client Secret</b> de la aplicación.</li>
          <li>El <b>código de abonado</b> está en Interbanking web › Administración › Bancos y cuentas (formato E12345A).</li>
          <li>Verificar que cada cuenta esté <b>habilitada para Información Financiera</b> en cada banco.</li></ol>
          <p class="nota">La API no usa el usuario ni la clave de una persona en Interbanking web: con esos datos sólo se entra al portal para crear la aplicación, y no se cargan acá.</p></details>
        </details></div>`);
      const ibVals = () => { const o = {}; est.querySelectorAll("input[data-ib]").forEach(i => { if (i.value.trim()) o[i.dataset.ib] = i.value.trim(); }); return o; };
      est.querySelector("#gC").onclick = async ev => {
        const body = ibVals();
        if (!Object.keys(body).length) { toast("No hay nada para guardar: completá al menos un campo."); return; }
        ev.target.disabled = true;
        try {
          const r = await api("/api/bancos/credenciales", { method: "POST", body });
          est.querySelectorAll("input[data-ib]").forEach(i => { i.value = ""; });
          if (Object.values(r.credenciales).every(Boolean)) {
            try { const p = await api("/api/bancos/probar", { method: "POST", body: {} }); toast(`Credenciales guardadas. Conexión correcta: ${p.cuentas} cuentas en ${p.segundos} s`, 8000); }
            catch (er) { toast("Credenciales guardadas, pero la prueba falló: " + er.message, 12000); }
          } else toast("Guardadas. Faltan: " + Object.entries(r.credenciales).filter(([, v]) => !v).map(([k]) => k).join(", "), 8000);
          UI.rutear();
        } catch (er) { toast(er.message, 9000); ev.target.disabled = false; }
      };
      est.querySelector("#bC").onclick = async ev => {
        const guardadas = Object.entries(org).filter(([, o]) => o === "plataforma").map(([k]) => k);
        if (!guardadas.length) { toast("No hay credenciales guardadas en la plataforma."); return; }
        if (!confirm("¿Borrar las credenciales de Interbanking guardadas en la plataforma? La lectura en línea se detiene.")) return;
        ev.target.disabled = true;
        try { await api("/api/bancos/credenciales", { method: "POST", body: { borrar: guardadas } }); toast("Credenciales borradas."); UI.rutear(); }
        catch (er) { toast(er.message, 9000); ev.target.disabled = false; }
      };
      est.querySelector("#pr").onclick = async ev => { ev.target.disabled = true; try { const r = await api("/api/bancos/probar", { method: "POST", body: {} }); toast(`Conexión correcta: ${r.cuentas} cuentas en ${r.segundos} s`); } catch (er) { toast(er.message, 9000); } ev.target.disabled = false; };
      est.querySelector("#ac").onclick = ev => actualizar(ev.target);
      const fila = el(`<div class="fila f2"></div>`);
      fila.append(card("Interbanking", "Credenciales presentes (sí/no) y estado de la lectura en línea.", est));
      // importación
      const ctasOpt = e.cuentas.map(x => `<option value="${esc(x.id)}">${esc(x.banco_nombre)} ${esc(x.numero)} (${x.moneda})${x.cod ? " · " + x.cod : ""}</option>`).join("");
      const imp = el(`<div><div style="display:flex;gap:8px;flex-wrap:wrap;align-items:flex-end">
        <div class="filtro"><label>Cuenta del extracto</label><select id="iC">${ctasOpt}</select></div>
        <div class="filtro"><label>Archivo (CSV, TXT, XLSX, XLS, JSON)</label><input type="file" id="iF" accept=".csv,.txt,.xlsx,.xls,.xlsm,.json"></div>
        <label style="padding-bottom:6px"><input type="checkbox" id="iI"> invertir signo</label></div><div id="iP" style="margin-top:12px"></div>
        <details class="d" style="margin-top:10px"><summary>Traer los extractos que Tesorería ya cargó en el ERP</summary>
        <p class="nota">El ERP guarda las líneas de extracto importadas por Tesorería (tabla ban_movexcel, desde 2024). Se traen como fuente «extracto ERP», con id único por línea (no se duplican).</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:flex-end"><div class="filtro"><label>Cuenta</label><select id="eC"><option value="">Todas las vinculadas al ERP</option>${ctasOpt}</select></div>
        <div class="filtro"><label>Desde</label><input class="c" type="date" id="eD" value="${new Date(Date.now() - 90 * 864e5).toISOString().slice(0, 10)}"></div><div class="filtro"><label>Hasta</label><input class="c" type="date" id="eH" value="${hoy.toISOString().slice(0, 10)}"></div>
        <button class="btn" id="eB">Traer del ERP</button></div></details></div>`);
      const prev = imp.querySelector("#iP");
      async function previa(mapeo, filaEnc) {
        const fl = imp.querySelector("#iF").files[0]; if (!fl) return;
        if (!st.imp.contenido || st.imp.nombre !== fl.name) { st.imp.nombre = fl.name; st.imp.contenido = await new Promise(ok => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(",")[1]); rd.readAsDataURL(fl); }); }
        const body = { nombre: st.imp.nombre, contenido: st.imp.contenido, cuenta: imp.querySelector("#iC").value, invertir: imp.querySelector("#iI").checked };
        if (mapeo) { body.mapeo = mapeo; body.fila_encabezado = filaEnc; }
        prev.innerHTML = '<div class="cargando">Leyendo el archivo…</div>';
        let p;
        try { p = await api("/api/bancos/importar/previa", { method: "POST", body }); } catch (er) { prev.innerHTML = `<div class="aviso err">${esc(er.message)}</div>`; return; }
        st.imp.p = p;
        const sel = k => `<select data-k="${k}"><option value="">—</option>${p.columnas.map((cn, j) => `<option value="${j}" ${String(p.mapeo[k]) === String(j) ? "selected" : ""}>${esc(cn || "(col " + (j + 1) + ")")}</option>`).join("")}</select>`;
        prev.innerHTML = `<div class="aviso info">Formato detectado: <b>${esc(p.formato)}</b> · encabezados en la fila ${p.fila_encabezado + 1} · ${p.filas} movimientos del ${f.fecha(p.desde)} al ${f.fecha(p.hasta)} · <b>${p.nuevas} nuevos</b>, ${p.duplicadas} ya importados · créditos ${N2(p.creditos)}, débitos ${N2(p.debitos)}${p.saldos_dias ? ` · trae saldo de ${p.saldos_dias} días` : ""}${p.errores.length ? `<div style="margin-top:4px">Avisos: ${p.errores.slice(0, 5).map(esc).join("; ")}</div>` : ""}</div>
          <details class="d"><summary>Mapeo de columnas (corregilo si hace falta)</summary><div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:8px">${p.campos.map(k => `<div class="filtro"><label>${k}</label>${sel(k)}</div>`).join("")}</div>
          <div style="display:flex;gap:8px;margin-top:8px;align-items:flex-end"><div class="filtro"><label>Fila de encabezados</label><input class="c" id="fH" type="number" min="1" value="${p.fila_encabezado + 1}" style="width:90px"></div><button class="btn chico" id="rP">Aplicar mapeo</button>
          <div class="filtro"><label>Guardar como formato (opcional)</label><input class="c" id="gF" placeholder="p. ej. Credicoop CSV"></div></div></details>`;
        prev.append(tabla([{ t: "Fila", k: "fila" }, { t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Descripción", k: "descripcion", x: true, fmt: esc }, { t: "Comprobante", k: "comprobante", fmt: esc }, { t: "CUIT", k: "cuit" }, { t: "Importe", k: "importe", fmt: sig }, { t: "Saldo", k: "saldo", fmt: v => v == null ? "" : N2(v) }], p.muestra, { alto: 300 }));
        const bI = el(`<button class="btn pri" style="margin-top:10px" ${p.nuevas ? "" : "disabled"}>Importar ${p.nuevas} movimientos nuevos</button>`);
        prev.append(bI);
        const mapeoActual = () => { const m = {}; prev.querySelectorAll("select[data-k]").forEach(s => { if (s.value !== "") m[s.dataset.k] = +s.value; }); return m; };
        prev.querySelector("#rP").onclick = () => previa(mapeoActual(), +prev.querySelector("#fH").value - 1);
        bI.onclick = async () => { bI.disabled = true; try { const m = mapeoActual(), fh = +prev.querySelector("#fH").value - 1;
          const r = await api("/api/bancos/importar", { method: "POST", body: { ...body, mapeo: m, fila_encabezado: fh, guardar_formato: prev.querySelector("#gF").value.trim() || undefined } });
          toast(`Importados ${r.nuevas} movimientos (${r.duplicadas} ya estaban)`); st.imp = {}; UI.rutear(); } catch (er) { toast(er.message, 8000); bI.disabled = false; } };
      }
      imp.querySelector("#iF").onchange = () => { st.imp = {}; previa(); };
      imp.querySelector("#iC").onchange = () => previa(); imp.querySelector("#iI").onchange = () => previa();
      imp.querySelector("#eB").onclick = async ev => { ev.target.disabled = true; ev.target.textContent = "Trayendo…";
        try { const r = await api("/api/bancos/importar/erp", { method: "POST", body: { cuenta: imp.querySelector("#eC").value || undefined, desde: imp.querySelector("#eD").value, hasta: imp.querySelector("#eH").value } });
          const n = Object.values(r.cuentas).reduce((a, x) => a + (x.nuevas || 0), 0); toast(`Traídos ${n} movimientos nuevos del ERP`); UI.rutear(); } catch (er) { toast(er.message, 8000); ev.target.disabled = false; ev.target.textContent = "Traer del ERP"; } };
      fila.append(card("Importar extractos", "Exportaciones de Interbanking o del home banking. Detecta el formato y no duplica lo ya importado.", imp));
      root.append(fila);
      // cuentas y mapeo
      const opcC = cod => contables ? `<option value="">— sin asignar —</option>` + contables.map(x => `<option value="${x.idcuenta}" ${x.cod === cod ? "selected" : ""}>${x.cod} · ${esc(x.descripcion)}</option>`).join("") : "";
      const mp = el(`<div><div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px"><button class="btn chico" id="cE">Traer cuentas del ERP</button><button class="btn chico" id="cP">Proponer mapeo automáticamente</button></div>
        <div class="tw" style="max-height:520px"><table class="t"><thead><tr><th>Banco</th><th>Cuenta</th><th>Mon.</th><th>Nombre</th><th>Fuente</th><th>Movs.</th><th>Cuenta contable</th><th>Estado</th></tr></thead><tbody>
        ${e.cuentas.map(x => `<tr><td>${esc(x.banco_nombre)} <span class="mut">${esc(x.banco)}</span></td><td>${esc(x.numero)}</td><td>${x.moneda}</td><td class="x">${esc(x.nombre || "")}</td><td>${chipOrigen(x.origen)}</td><td>${f.N(x.n_mov)}</td>
          <td style="text-align:left">${contables ? `<select data-c="${esc(x.id)}" data-e="${esc(x.erp_id || "")}" style="max-width:380px">${opcC(x.cod)}</select>` : esc(x.cod || "")}</td>
          <td>${x.idcuenta ? (x.confirmado ? '<span class="chip ok">confirmado</span>' : '<span class="chip av">propuesto</span>') : '<span class="chip no">sin mapeo</span>'}</td></tr>`).join("")}</tbody></table></div>
        <details class="d" style="margin-top:10px"><summary>Agregar una cuenta a mano</summary><div style="display:flex;gap:8px;flex-wrap:wrap;align-items:flex-end">
        <div class="filtro"><label>Banco</label><select id="nB">${Object.entries(e.bancos).map(([k, v]) => `<option value="${k}">${k} · ${esc(v)}</option>`).join("")}</select></div>
        <div class="filtro"><label>Moneda</label><select id="nM"><option>ARS</option><option>USD</option></select></div><div class="filtro"><label>Número</label><input class="c" id="nN"></div>
        <div class="filtro"><label>CBU</label><input class="c" id="nCbu"></div><div class="filtro"><label>Nombre</label><input class="c" id="nNo"></div><button class="btn" id="nG">Agregar</button></div></details></div>`);
      mp.querySelectorAll("select[data-c]").forEach(s => s.onchange = async () => { try { await api("/api/bancos/mapeo", { method: "POST", body: { cuenta: s.dataset.c, idcuenta: s.value || null, erp_id: s.dataset.e || null } }); toast("Mapeo guardado"); UI.rutear(); } catch (er) { toast(er.message, 7000); } });
      mp.querySelector("#cE").onclick = async () => { try { const r = await api("/api/bancos/cuentas/desde_erp", { method: "POST", body: {} }); toast(`${r.cuentas} cuentas del ERP`); UI.rutear(); } catch (er) { toast(er.message, 7000); } };
      mp.querySelector("#cP").onclick = async () => { try { const r = await api("/api/bancos/mapeo/proponer", { method: "POST", body: {} }); toast(`${r.propuestas} propuestas`); UI.rutear(); } catch (er) { toast(er.message, 7000); } };
      mp.querySelector("#nG").onclick = async () => { try { await api("/api/bancos/cuentas", { method: "POST", body: { banco: mp.querySelector("#nB").value, moneda: mp.querySelector("#nM").value, numero: mp.querySelector("#nN").value, cbu: mp.querySelector("#nCbu").value, nombre: mp.querySelector("#nNo").value } }); toast("Cuenta agregada"); UI.rutear(); } catch (er) { toast(er.message, 7000); } };
      root.append(card("Cuentas bancarias y cuenta contable", "Cada cuenta del banco (banco + número) con su cuenta del plan (1.1.01.02…). La propuesta automática usa banco, moneda y número; elegir una cuenta la confirma.", mp));
      // frecuencia y parámetros
      const P = [["frecuencia_min", "Actualizar cada (min)"], ["hora_desde", "Desde (hora)"], ["hora_hasta", "Hasta (hora)"], ["dias_historia", "Historia inicial (días)"],
        ["tolerancia", "Tolerancia de importe"], ["ventana_dias", "Ventana de fechas (días)"], ["ventana_cheques", "Ventana cheques propios (días)"], ["meses_arrastre", "Meses de arrastre"],
        ["umbral_sugerencia", "Puntaje mínimo de sugerencia"], ["param_desde", "Parámetro fecha desde"], ["param_hasta", "Parámetro fecha hasta"]];
      const fp = el(`<div><div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:10px">${P.map(([k, t]) => `<div class="filtro"><label>${t}</label><input class="c" data-k="${k}" value="${esc(cfg[k])}"></div>`).join("")}
        <div class="filtro"><label>Sólo días hábiles</label><select data-k="solo_habiles"><option value="true" ${cfg.solo_habiles ? "selected" : ""}>sí</option><option value="false" ${cfg.solo_habiles ? "" : "selected"}>no</option></select></div>
        <div class="filtro"><label>Fijar modo</label><select data-k="modo_forzado"><option value="">automático</option><option value="demo" ${cfg.modo_forzado === "demo" ? "selected" : ""}>demo</option><option value="archivo" ${cfg.modo_forzado === "archivo" ? "selected" : ""}>archivo</option></select></div></div>
        <button class="btn pri" style="margin-top:10px">Guardar</button></div>`);
      fp.querySelector("button").onclick = async () => { const b = {}; fp.querySelectorAll("[data-k]").forEach(i => b[i.dataset.k] = i.value === "true" ? true : i.value === "false" ? false : i.value); try { await api("/api/bancos/config", { method: "POST", body: b }); toast("Configuración guardada"); UI.rutear(); } catch (er) { toast(er.message, 7000); } };
      const fila3 = el(`<div class="fila f2"></div>`);
      fila3.append(card("Frecuencia y parámetros", "Actualización programada (modo API), tolerancias del motor de conciliación y nombre de los parámetros de fecha de Interbanking.", fp));
      // reglas
      const rg = el(`<div><div class="tw" style="max-height:360px"><table class="t"><thead><tr><th>Categoría</th><th>Patrón (expresión regular)</th><th>Cuenta contrapartida</th><th>Activa</th></tr></thead><tbody>
        ${reg.reglas.map(x => `<tr data-id="${x.id}"><td><input class="c" data-k="categoria" value="${esc(x.categoria)}"></td><td><input class="c" data-k="patron" value="${esc(x.patron)}" style="min-width:260px"></td><td><input class="c" data-k="cod" value="${esc(x.cod || "")}" style="width:150px"></td><td><input type="checkbox" data-k="activa" ${x.activa ? "checked" : ""}></td></tr>`).join("")}
        <tr data-id=""><td><input class="c" data-k="categoria" placeholder="nueva categoría"></td><td><input class="c" data-k="patron" placeholder="p. ej. seguro|poliza"></td><td><input class="c" data-k="cod" placeholder="5.1…"></td><td><input type="checkbox" data-k="activa" checked></td></tr></tbody></table></div>
        <button class="btn pri" style="margin-top:10px">Guardar reglas</button></div>`);
      rg.querySelector("button").onclick = async () => { const L = []; rg.querySelectorAll("tr[data-id]").forEach(tr => { const g = k => tr.querySelector(`[data-k=${k}]`); if (!g("patron").value.trim() || !g("categoria").value.trim()) return; L.push({ id: tr.dataset.id ? +tr.dataset.id : null, categoria: g("categoria").value.trim(), patron: g("patron").value.trim(), cod: g("cod").value.trim(), activa: g("activa").checked, descripcion: g("categoria").value.trim() }); });
        try { await api("/api/bancos/reglas", { method: "POST", body: { reglas: L } }); toast("Reglas guardadas"); UI.rutear(); } catch (er) { toast(er.message, 7000); } };
      fila3.append(card("Reglas automáticas", "Partidas del banco que se clasifican solas y para las que se propone el asiento (la primera regla que coincide gana).", rg));
      root.append(fila3);
      // lotes e historial
      const h = await api("/api/bancos/historial");
      const fila4 = el(`<div class="fila f2"></div>`);
      fila4.append(card("Importaciones", "Cada archivo o extracto traído, con cuántos movimientos eran nuevos.", e.lotes.length ? tabla([{ t: "Fecha", k: "fecha", fmt: fechaHora }, { t: "Archivo", k: "archivo", x: true, fmt: esc }, { t: "Formato", k: "formato" }, { t: "Cuenta", k: "cuenta" }, { t: "Filas", k: "filas" }, { t: "Nuevas", k: "nuevas" }, { t: "Ya estaban", k: "duplicadas" }, { t: "Usuario", k: "usuario" }], e.lotes, { alto: 360 }) : '<div class="vacio">Todavía no se importó nada.</div>'));
      fila4.append(card("Historial", "Quién hizo qué en el módulo.", h.historial.length ? tabla([{ t: "Fecha", k: "fecha", fmt: fechaHora }, { t: "Usuario", k: "usuario" }, { t: "Acción", k: "accion" }, { t: "Detalle", k: "detalle", x: true, fmt: v => esc((v || "").slice(0, 220)) }], h.historial, { alto: 360 }) : '<div class="vacio">Sin movimientos.</div>'));
      root.append(fila4);
    } });
})();
