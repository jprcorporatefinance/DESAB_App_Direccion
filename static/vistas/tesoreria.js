/* DESAB · Gestión integral — módulo Tesorería (vistas).
   Integra la app de flujo de fondos (posición, proyección diaria a 6 meses, grilla plegable, sucursales, conciliación,
   planificación editable, composición y evolución, granos y reporte) con el diseño de la plataforma.
   Datos: /api/tesoreria/flujo (proyección completa de la última foto) y /api/tesoreria/sucursales.
   Montos en USD por defecto (pesos con el filtro «Moneda»); el cálculo corre en pesos y se convierte al TC de la foto. */
"use strict";
(function () {
  const { $, $$, api, toast, el, card, grafDiv, kpis, tabla, seg, pestanas, f, esc, col, serie } = UI;

  // ---------------------------------------------------------------- estilos propios del módulo (grilla, diálogo, formularios)
  const css = `
  .tsw{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:-1px}
  .tbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px}
  .tbar .lbl{font-size:12px;color:var(--text-2)}
  .tform{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}
  .tform label{display:flex;flex-direction:column;gap:3px;font-size:12px;color:var(--text-2)}
  .tform input,.tform select,.tform textarea{background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:6px 10px;min-height:34px;color:var(--text)}
  .tform .ancho{grid-column:1/-1}
  dialog.tdlg{border:1px solid var(--line-2);border-radius:14px;background:var(--surface);color:var(--text);max-width:min(860px,96vw);width:100%;padding:0;box-shadow:0 18px 50px rgba(0,0,0,.25)}
  dialog.tdlg::backdrop{background:rgba(10,15,25,.42)}
  dialog.tdlg .hd{padding:13px 18px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;gap:10px}
  dialog.tdlg .bd{padding:14px 18px;max-height:70vh;overflow:auto}
  dialog.tdlg .ft{padding:10px 18px;border-top:1px solid var(--line);display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap}
  .tpill{display:inline-flex;align-items:center;gap:4px;border-radius:999px;padding:0 8px;font-size:11.5px;background:var(--surface-3);color:var(--text-2)}
  .g-wrap{overflow:auto;max-height:72vh;border:1px solid var(--line);border-radius:10px}
  .g-tabla{border-collapse:separate;border-spacing:0;font-size:12px;width:max-content;min-width:100%;font-variant-numeric:tabular-nums}
  .g-tabla th,.g-tabla td{padding:4px 7px;border-bottom:1px solid var(--line);border-right:1px solid var(--line);height:27px;white-space:nowrap}
  .g-tabla thead th{position:sticky;background:var(--surface-2);z-index:3;text-align:center;font-weight:600;color:var(--text-2);font-size:11.5px}
  .g-tabla thead tr:nth-child(1) th{top:0}.g-tabla thead tr:nth-child(2) th{top:27px}.g-tabla thead tr:nth-child(3) th{top:54px}.g-tabla thead tr:nth-child(4) th{top:81px}
  .g-tabla th.g-esq{left:0;z-index:5;text-align:left;min-width:330px;max-width:420px;white-space:normal;vertical-align:bottom}
  .g-tabla td.g-nom{position:sticky;left:0;background:var(--surface);z-index:2;min-width:330px;max-width:420px;overflow:hidden;text-overflow:ellipsis;text-align:left;cursor:default}
  .g-tabla td{text-align:right;cursor:pointer;background:var(--surface)}
  .g-tabla td:not(.g-nom):hover{outline:2px solid var(--accent-2);outline-offset:-2px}
  .g-tabla td.neg{color:var(--neg)}
  .g-u{font-weight:400;color:var(--muted);font-size:11px}
  .g-grupo{background:var(--surface)!important;text-align:left!important}.g-lbl{position:sticky;left:345px;padding:0 6px}
  .g-tg{display:inline-block;width:14px;cursor:pointer;color:var(--accent-2);user-select:none}.g-tg0{display:inline-block;width:14px}
  .g-n{color:var(--muted);font-size:11px;margin-left:4px}
  .g-aj{color:var(--warning)}
  .g-tabla td.g-tot,.g-tabla th.g-tot{background:var(--surface-2);font-weight:600}
  .g-finde{background:repeating-linear-gradient(45deg,transparent 0 4px,var(--surface-2) 4px 6px)!important}
  tr.g-d0 td{font-weight:700;background:var(--surface-2)}
  tr.g-d1 td{font-weight:600}tr.g-op td{color:var(--text-2)}
  tr.g-saldo_ini td,tr.g-saldo_fin td{font-weight:700;border-top:2px solid var(--text-2)}
  tr.g-ing td,tr.g-egr td,tr.g-neto td{font-weight:600}
  tr.g-nec td{font-weight:700}
  .g-tabla td.g-rojo{background:color-mix(in srgb,var(--critical) 16%,var(--surface))!important;color:var(--critical)}
  .g-tabla td.g-amar{background:color-mix(in srgb,var(--warning) 22%,var(--surface))!important}
  #t-tip{position:fixed;display:none;z-index:95;background:var(--surface);color:var(--text);border:1px solid var(--line-2);border-radius:9px;box-shadow:0 8px 26px rgba(0,0,0,.2);padding:10px 12px;font-size:12px;max-width:440px;pointer-events:none}
  #t-tip .tt-p{color:var(--muted);font-size:11px;margin-bottom:2px}#t-tip .tt-v{font-size:16px;font-weight:700;margin:2px 0;font-variant-numeric:tabular-nums}
  #t-tip .tt-h{margin-top:7px;color:var(--text-2);font-weight:600;border-top:1px solid var(--line);padding-top:5px}
  #t-tip .tt-r{display:flex;gap:10px;justify-content:space-between;font-variant-numeric:tabular-nums}#t-tip .tt-r span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#t-tip .tt-r i{color:var(--muted);font-style:normal;min-width:34px;text-align:right}
  #t-tip .tt-m{color:var(--text-2);margin-top:4px}#t-tip .tt-c{color:var(--accent-2);margin-top:6px;font-size:11px}
  .tinfo{font-size:11.5px;color:var(--text-2);max-width:260px;line-height:1.25}
  `;
  document.head.append(el(`<style id="teso-css">${css}</style>`));
  const tip = el(`<div id="t-tip"></div>`); document.body.append(tip);
  const dlg = el(`<dialog class="tdlg"><div class="hd"><b></b><button class="btn chico" data-x>✕</button></div><div class="bd"></div><div class="ft"></div></dialog>`);
  document.body.append(dlg); $("[data-x]", dlg).onclick = () => dlg.close();

  // ---------------------------------------------------------------- estado y datos
  const T = { D: null, carga: null, mon: "USD", sucD: null, g: { abF: new Set(), abC: new Set(), suc: "", sucNivel: "no", finde: false, listo: false } };
  try { T.mon = localStorage.getItem("desab.teso.mon") || "USD"; } catch (e) { }
  let CONC = {}, PART = {};
  const RUBROS = [   // 16 conceptos en 7 rubros con color fijo (orden de la app original)
    { id: "clientes", n: "Clientes", s: 0, conc: ["cobranza_clientes", "ventas_contado"] },
    { id: "valores", n: "Valores y tarjetas", s: 2, conc: ["cheques_cartera", "cheques_depositados", "tarjetas_transf"] },
    { id: "granos", n: "Granos", s: 3, conc: ["venta_granos"] },
    { id: "proveedores", n: "Proveedores y cheques propios", s: 1, conc: ["proveedores", "cheques_propios"] },
    { id: "personal", n: "Sueldos e impuestos", s: 6, conc: ["sueldos", "impuestos"] },
    { id: "gastos", n: "Gastos operativos", s: 4, conc: ["gastos_operativos", "otros_ingresos"] },
    { id: "financiero", n: "Financiero e inversión", s: 5, conc: ["prestamos_ingreso", "deuda_financiera", "inversiones", "retiros"] },
  ];
  const rubroDe = c => RUBROS.find(r => r.conc.includes(c)) || RUBROS[5];
  const CAPAS = { CB: "Bancos y caja", IN: "Comitentes e inversiones", CH: "Cheques de terceros en cartera", GC: "Granos a cobrar", GP: "Granos a pagar a productores", CP: "Cheques propios pendientes de débito" };
  const CAPA_S = { CB: 0, IN: 6, CH: 2, GC: 3, GP: 1, CP: 7 };
  const MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];

  async function datos(forzar) {
    if (T.D && !forzar) return T.D;
    if (!T.carga) T.carga = (async () => {
      const D = await api("/api/tesoreria/flujo");
      if (!D.vacio) preparar(D);
      T.D = D; T.sucD = null;
      return D;
    })().finally(() => T.carga = null);
    return T.carga;
  }
  function preparar(D) {
    CONC = {}; D.conceptos.forEach(c => CONC[c[0]] = { id: c[0], n: c[1], signo: c[2], grupo: c[3] });
    PART = {}; const di = {}; D.dias.forEach((d, i) => di[d.fecha] = i); D._di = di;
    const habI = D.habiles.map(h => di[h]);
    D.partidas.forEach(p => {
      const n = p.cuotas_n || 1;
      p._n = n;
      p._fechas = p.cuotas_f || (p.cuotas_n ? D.habiles.slice(0, n) : [p.fecha]);
      p._is = p.cuotas_f ? p.cuotas_f.map(f => di[f]).filter(i => i !== undefined)
        : p.cuotas_n ? habI.slice(0, n).filter(i => i !== undefined) : (di[p.fecha] !== undefined ? [di[p.fecha]] : []);
      p._v = p.importe * p.prob;          // ponderado por cuota
      p._tot = p._v * n;                   // ponderado total
      p.sucursal = String(p.sucursal ?? "0");
      PART[p.key] = p;
    });
  }
  async function sucursales() { if (!T.sucD) T.sucD = await api("/api/tesoreria/sucursales"); return T.sucD; }
  async function recargar() { await datos(true); UI.rutear(); }

  // ---------------------------------------------------------------- formatos
  const tc = () => (T.D && T.D.tc) || 1;
  const conv = v => T.mon === "USD" ? v / tc() : v;
  const NF = (d1, d2) => new Intl.NumberFormat("es-AR", { minimumFractionDigits: d1, maximumFractionDigits: d2 });
  function fm(v, dec) {
    if (v == null || isNaN(v)) return "–";
    v = conv(v); const a = Math.abs(v);
    if (T.mon === "USD") return a >= 1e6 ? NF(dec ?? 2, dec ?? 2).format(v / 1e6) + " M USD" : NF(0, 1).format(v / 1e3) + " mil USD";
    return "$ " + NF(dec ?? 1, dec ?? 1).format(v / 1e6) + " M";
  }
  const fp = v => v == null ? "–" : "$ " + Math.round(v).toLocaleString("es-AR");
  const fd = s => { const d = new Date(String(s).slice(0, 10) + "T12:00"); return d.toLocaleDateString("es-AR", { weekday: "short", day: "2-digit", month: "2-digit" }); };
  const fdc = s => String(s || "").slice(8, 10) + "/" + String(s || "").slice(5, 7);
  const uni = () => T.mon === "USD" ? "millones de USD" : "millones de pesos";
  const nomSuc = id => (T.D.sucursales && T.D.sucursales[id]) || ("Sucursal " + id);
  const nomCta = c => c + (T.D.plan && T.D.plan[c] ? " · " + T.D.plan[c] : "");
  const sw = slot => `<span class="tsw" style="background:${serie(slot)}"></span>`;
  const enRango = (p, a, z) => p._fechas.some(x => x >= a && x <= z);
  const vacio = () => `<div class="vacio">Todavía no hay foto del día de tesorería. Tocá <b>Actualizar</b> (arriba) para leer la base.</div>`;
  // la proyección a 6 meses todavía no concilia con el mayor (primera corrida real, 22/10/2026): se avisa en cada pantalla
  const avisoRevision = (_root, D) => { if (!D || D.vacio || (D.parametros && D.parametros.proyeccion_validada)) return;
    const poner = (n = 0) => { const c = document.getElementById("contenido"); if (!c || !c.firstElementChild || c.firstElementChild.classList.contains("cargando")) { if (n < 100) setTimeout(() => poner(n + 1), 150); return; }
      if (!c.querySelector(".aviso-revision")) c.insertAdjacentHTML("afterbegin",
    '<div class="aviso err"><b>Proyección en revisión.</b> La posición del día sale del mayor y es confiable. La proyección a 6 meses todavía no: los proveedores vencidos se suponen pagados en 10 días, y deudores, certificados de granos, cheques y préstamos del detalle no concilian con el mayor. No usar el saldo proyectado ni la necesidad de financiamiento para decidir hasta validarlos (ver tesoreria/LEEME.md); al validarlos se marca «proyeccion_validada» en Parámetros.</div>'.replace('class="aviso err"', 'class="aviso err aviso-revision"')); };
    poner(); };

  // ---------------------------------------------------------------- filtros del módulo (moneda y Actualizar)
  UI.filtro("teso_moneda", () => UI.selectFiltro("Moneda", [["USD", "Dólares"], ["ARS", "Pesos"]], T.mon, v => { T.mon = v; try { localStorage.setItem("desab.teso.mon", v); } catch (e) { } UI.rutear(); }));
  UI.filtro("teso_actualizar", () => {
    const D = T.D, e = el(`<div style="display:flex;gap:8px;align-items:center"><div class="tinfo"></div><button class="btn pri chico" title="Toma una foto nueva de la base (sólo lectura). Tarda 1 a 2 minutos.">↻ Actualizar</button></div>`);
    $(".tinfo", e).innerHTML = D && !D.vacio ? `Foto del ${f.fecha(D.fecha)} · TC ${D.tc.toLocaleString("es-AR")}${D.demo ? ' · <span class="demo">DEMO</span>' : ""}<br>${esc(String(D.foto.generada || "").replace("T", " ").slice(0, 16))} · ${esc(D.foto.usuario || "")}` : "Sin foto";
    const b = $("button", e);
    if (D && D.edita === false) b.hidden = true;
    b.onclick = async () => {
      b.disabled = true; b.textContent = "Leyendo la base…";
      try { const r = await api("/api/tesoreria/actualizar", { method: "POST", body: {} }); toast(`Foto del ${f.fecha(r.fecha)}: ${r.partidas.toLocaleString("es-AR")} partidas en ${r.segundos} s`, 6000); await recargar(); }
      catch (err) { toast(err.message, 9000); b.disabled = false; b.textContent = "↻ Actualizar"; }
    };
    return e;
  });
  const FILTROS = ["teso_moneda", "teso_actualizar"];
  function infoFoto() {   // la barra de filtros se arma antes de cargar los datos: se completa después
    const D = T.D, e = document.querySelector("#filtros .tinfo"); if (!e || !D) return;
    e.innerHTML = D.vacio ? "Sin foto" : `Foto del ${f.fecha(D.fecha)} · TC ${D.tc.toLocaleString("es-AR")}${D.demo ? ' · <span class="demo">DEMO</span>' : ""}<br>${esc(String(D.foto.generada || "").replace("T", " ").slice(0, 16))} · ${esc(D.foto.usuario || "")}`;
    const b = e.parentElement.querySelector("button"); if (b && D.edita === false) b.hidden = true;
  }

  // ---------------------------------------------------------------- piezas comunes
  function avisos(D) {
    let h = (D.foto.avisos || []).map(a => `<div class="aviso">${esc(a)}</div>`).join("");
    const cm = fm(D.parametros.colchon_minimo);
    h += D.dias_deficit.length ? `<div class="aviso err"><b>${D.dias_deficit.length} días sin fondos suficientes ni con la línea de crédito</b> (caja mínima ${cm}). El primero es el ${fd(D.dias_deficit[0])}.</div>`
      : D.dias_bajo_colchon.length ? `<div class="aviso"><b>${D.dias_bajo_colchon.length} días por debajo de la caja mínima</b>, cubiertos con la línea. Primero: ${fd(D.dias_bajo_colchon[0])}.</div>`
        : `<div class="aviso info"><b>Todos los días del horizonte quedan por encima de la caja mínima (${cm}).</b></div>`;
    return h;
  }
  function composicionDia(d, todo) {
    const filas = Object.entries(d.conceptos).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
    let h = `<b>${fd(d.fecha)}</b> · semana ${d.semana}${d.habil ? "" : " · no hábil"}<br>Saldo inicial <b>${fm(d.saldo_inicial)}</b><br>`;
    filas.slice(0, todo ? 99 : 7).forEach(([k, v]) => h += `${sw(rubroDe(k).s)}${esc(CONC[k].n)}: <b>${v > 0 ? "+" : ""}${fm(v)}</b><br>`);
    if (filas.length > 7 && !todo) h += `… y ${filas.length - 7} conceptos más<br>`;
    return h + `Saldo final <b>${fm(d.saldo_final)}</b>` + (d.necesidad > 0 ? `<br><span style="color:var(--critical)">Falta para la caja mínima: <b>${fm(d.necesidad)}</b></span>` : "");
  }
  function abrir(t, cuerpo, pie) {
    $(".hd b", dlg).textContent = t; const bd = $(".bd", dlg); bd.innerHTML = ""; if (typeof cuerpo === "string") bd.innerHTML = cuerpo; else bd.append(cuerpo);
    $(".ft", dlg).innerHTML = pie || ""; if (!dlg.open) dlg.showModal();
  }
  function tablaMini(ps) {
    if (!ps.length) return el(`<p class="mut">Sin partidas.</p>`);
    const lim = ps.slice(0, 600);
    const t = tabla([{ t: "Fecha", k: "fecha", fmt: (v, p) => fd(v) + (p._n > 1 ? ` <span class="tpill">${p._n} cuotas</span>` : "") }, { t: "Concepto", k: "concepto", fmt: v => esc(CONC[v].n) },
      { t: "Contraparte / detalle", k: "contraparte", x: true, fmt: (v, p) => `${esc(v || "")} <span class="mut">${esc(p.detalle || "")}</span>` },
      { t: "Sucursal", k: "sucursal", fmt: v => esc(nomSuc(v)) }, { t: "Ponderado", k: "_tot", fmt: v => fm(v, 2), signo: true }, { t: "", k: "ajustado", fmt: v => v ? "✎" : "" }],
      lim, { clic: p => editarPartida(p.key), alto: 470 });
    if (ps.length > lim.length) t.append(el(`<p class="mut">Se muestran ${lim.length} de ${ps.length.toLocaleString("es-AR")}; filtralas en Planificación › Partidas.</p>`));
    return t;
  }
  function panelPartidas(t, fil) {
    const ps = T.D.partidas.filter(fil).sort((a, b) => a.fecha.localeCompare(b.fecha));
    abrir(`${t} · ${ps.length.toLocaleString("es-AR")} partidas · ${fm(ps.reduce((s, p) => s + p._tot, 0))}`, tablaMini(ps));
  }
  function panelDia(d) {
    const ps = T.D.partidas.filter(p => p._fechas.includes(d.fecha)).sort((a, b) => a._v - b._v);
    const c = el(`<div><p style="margin-top:0">${composicionDia(d, true)}</p></div>`); c.append(tablaMini(ps));
    abrir("Composición del " + fd(d.fecha), c, T.D.edita ? `<button class="btn" id="t-nd">+ Partida en este día</button>` : "");
    const b = $("#t-nd"); if (b) b.onclick = () => nuevaManual("", d.fecha);
  }

  // ---------------------------------------------------------------- edición de partidas (como en la original)
  const post = (u, b) => api(u, { method: "POST", body: b });
  const fmtV = v => v == null ? "–" : typeof v === "number" ? v.toLocaleString("es-AR") : typeof v === "object" ? JSON.stringify(v) : String(v);
  function resumenCambio(h) {
    const a = h.antes || {}, d = h.despues || {};
    if (h.tipo === "actualizar") return "Foto del día";
    if (!h.despues) return "eliminó";
    if (typeof d !== "object") return `${esc(fmtV(h.antes))} → <b>${esc(fmtV(d))}</b>`;
    return Object.keys(d).filter(k => !["t", "usuario", "motivo"].includes(k) && JSON.stringify(a[k]) !== JSON.stringify(d[k])).map(k => `${esc(k)}: ${esc(fmtV(a[k]))} → <b>${esc(fmtV(d[k]))}</b>`).join(" · ") || "sin cambios de valor";
  }
  async function editarPartida(key) {
    const D = T.D, p = PART[key]; if (!p) return toast("La partida ya no está en la proyección.");
    const kb = key.split("#")[0], ro = !D.edita, esManual = p.origen === "manual", signo = CONC[p.concepto].signo;
    const H = await api("/api/tesoreria/historial?clave=" + encodeURIComponent(kb) + "&n=30").catch(() => ({ historial: [] }));
    const imp = Math.abs(p.ajuste?.importe ?? (esManual ? p.importe : (p.importe_sistema ?? p.importe)));
    const dis = ro ? "disabled" : "";
    const b = el(`<div><p style="margin-top:0"><b>${esc(p.contraparte || "")}</b> · ${esc(p.detalle || "")}<br><span class="t2">${esc(CONC[p.concepto].n)} · ${esc(nomSuc(p.sucursal))} · origen ${esc(p.origen)}${p.tabla ? " (" + esc(p.tabla) + ")" : ""} · clave ${esc(kb)}${p.cuenta ? " · cuenta " + esc(nomCta(p.cuenta)) : ""}</span>
      ${p.modelo ? `<br><span class="tpill">Modelo de cobranza (${esc(p.modelo === "factura" ? "por factura" : p.modelo === "cliente" ? "por cliente: factura posterior a los datos" : "promedio")}): se reparte en ${p._n} fechas de ${fm(p._v)} desde el ${fd(p.fecha)}, con ${Math.round(p.prob * 100)} % en caja. El ajuste aplica a la partida entera y deja de usar el modelo.</span>` : ""}
      ${p.reparto ? `<br><span class="tpill">Vencida: se reparte en ${p._n} cuotas de ${fm(p._v)} desde el ${fd(p.fecha)}. El ajuste aplica a la partida entera.</span>` : ""}
      ${!esManual ? `<br>Según el sistema: ${p.fecha_sistema ? fd(p.fecha_sistema) : fd(p.fecha)} · ${fp(p.importe_sistema ?? p.importe)}${p.moneda === "USD" && p.importe_usd != null ? ` (USD ${Math.round(Math.abs(p.importe_usd)).toLocaleString("es-AR")})` : ""}` : ""}</p>
      <div class="tform">
        <label>Fecha prevista<input id="e-fecha" type="date" value="${p.ajuste?.fecha || (p.reparto ? "" : p.fecha)}" ${dis}></label>
        <label>Importe en pesos (${signo > 0 ? "entra" : "sale"})<input id="e-imp" type="number" step="0.01" value="${imp.toFixed(2)}" ${dis}><span class="mut" id="e-usd"></span></label>
        <label>Probabilidad (0 a 1)<input id="e-prob" type="number" step="0.05" min="0" max="1" value="${p.prob}" ${dis}></label>
        <label>Nota<input id="e-nota" value="${esc(p.ajuste?.nota || p.nota || "")}" ${dis}></label>
        <label class="ancho">Motivo del cambio (queda en el historial)<input id="e-mot" placeholder="Ej.: el cliente avisó que paga el viernes" ${dis}></label>
      </div>
      <h3 style="font-size:13px;margin:14px 0 4px">Historial de esta partida</h3>${H.historial.length ? `<div class="tw"><table class="t">` + H.historial.map(h => `<tr><td>${esc(h.t.replace("T", " ").slice(0, 16))}</td><td>${esc(h.usuario)}</td><td class="x">${resumenCambio(h)}</td><td class="x">${esc(h.motivo || "")}</td></tr>`).join("") + `</table></div>` : "<p class='mut'>Sin cambios.</p>"}</div>`);
    const usd = () => { const v = parseFloat($("#e-imp", b).value); $("#e-usd", b).textContent = isNaN(v) ? "" : "≈ " + NF(0, 0).format(v / D.tc) + " USD"; };
    $("#e-imp", b).oninput = usd; usd();
    const pie = ro ? "" : (esManual ? `<button class="btn" data-a="borrar">Borrar partida</button>` :
      `${p.ajustado ? `<button class="btn" data-a="quitar">Volver al dato del sistema</button>` : ""}<button class="btn" data-a="anular">Anular (no va a ocurrir)</button>`) + `<button class="btn pri" data-a="guardar">Guardar</button>`;
    abrir("Editar partida", b, pie);
    $$(".ft [data-a]", dlg).forEach(x => x.onclick = async () => {
      const mot = $("#e-mot").value;
      try {
        if (x.dataset.a === "borrar") { if (!confirm("¿Borrar la partida?")) return; await post("/api/tesoreria/manual", { id: p.id, borrar: true, motivo: mot }); }
        else if (x.dataset.a === "quitar") await post("/api/tesoreria/ajuste", { key: kb, quitar: true, motivo: mot || "vuelve al sistema" });
        else if (x.dataset.a === "anular") { if (!confirm("¿Anular esta partida? Deja de sumar al flujo hasta que la vuelvas al dato del sistema.")) return; await post("/api/tesoreria/ajuste", { key: kb, anulado: true, motivo: mot || "anulada" }); }
        else {
          const v = parseFloat($("#e-imp").value);
          const body = { fecha: $("#e-fecha").value || null, importe: isNaN(v) ? null : signo * Math.abs(v), prob: parseFloat($("#e-prob").value), nota: $("#e-nota").value, motivo: mot };
          if (esManual) await post("/api/tesoreria/manual", { ...stripP(p), ...body, id: p.id, fecha: body.fecha || p.fecha });
          else {   // sólo se guardan los campos que cambiaron respecto del sistema
            const aj = { key: kb, motivo: body.motivo, nota: body.nota, prob: body.prob };
            const fs = p.fecha_sistema || (p.reparto ? null : p.fecha);
            if (body.fecha && body.fecha !== fs) aj.fecha = body.fecha;
            if (body.importe != null && Math.abs(body.importe - (p.importe_sistema ?? p.importe ?? 0)) > 0.5) aj.importe = body.importe;
            await post("/api/tesoreria/ajuste", aj);
          }
        }
        dlg.close(); toast("Guardado. Queda en el historial y se mantiene al actualizar."); await recargar();
      } catch (e) { toast("Error: " + e.message, 7000); }
    });
  }
  const stripP = p => { const o = {}; for (const k in p) if (!k.startsWith("_")) o[k] = p[k]; return o; };
  function nuevaManual(conc, fecha) {
    const D = T.D;
    const b = el(`<div class="tform">
      <label>Concepto<select id="n-conc">${D.conceptos.map(c => `<option value="${c[0]}" ${c[0] === conc ? "selected" : ""}>${esc(c[1])}</option>`).join("")}</select></label>
      <label>Fecha<input id="n-fecha" type="date" value="${fecha || D.fecha}"></label>
      <label>Importe en pesos (positivo)<input id="n-imp" type="number" step="0.01"></label>
      <label>o importe en USD<input id="n-usd" type="number" step="0.01"></label>
      <label>Probabilidad<input id="n-prob" type="number" step="0.05" value="1"></label>
      <label>Sucursal<select id="n-suc">${Object.entries(D.sucursales).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("")}</select></label>
      <label>Contraparte<input id="n-cp"></label><label>Detalle<input id="n-det"></label>
      <label>Cuenta contable<input id="n-cta" placeholder="para conciliar"></label>
      <label class="gr">Grano<select id="n-grano">${D.granos.granos.map(g => `<option>${esc(g)}</option>`).join("")}</select></label>
      <label class="gr">Toneladas<input id="n-tn" type="number" step="1"></label>
      <label class="ancho">Motivo<input id="n-mot"></label></div>`);
    const gv = () => $$(".gr", b).forEach(x => x.style.display = $("#n-conc", b).value === "venta_granos" ? "" : "none");
    $("#n-conc", b).onchange = gv;
    $("#n-tn", b).oninput = () => { const g = $("#n-grano", b).value, tn = parseFloat($("#n-tn", b).value) || 0; $("#n-usd", b).value = (tn * (D.granos.precios[g] || 0)).toFixed(2); $("#n-imp", b).value = ""; };
    abrir("Nueva partida", b, `<button class="btn pri" id="n-ok">Crear</button>`); gv();
    $("#n-ok").onclick = async () => {
      const c = $("#n-conc").value, s = CONC[c].signo; let imp = parseFloat($("#n-imp").value); const usd = parseFloat($("#n-usd").value);
      const body = { concepto: c, fecha: $("#n-fecha").value, prob: parseFloat($("#n-prob").value) || 1, contraparte: $("#n-cp").value, detalle: $("#n-det").value, cuenta: $("#n-cta").value, sucursal: $("#n-suc").value, motivo: $("#n-mot").value };
      if (isNaN(imp) && !isNaN(usd)) { body.moneda = "USD"; body.importe_usd = s * Math.abs(usd); imp = Math.abs(usd) * D.tc; }
      if (isNaN(imp)) return toast("Falta el importe");
      body.importe = s * Math.abs(imp);
      if (c === "venta_granos") { body.grano = $("#n-grano").value; body.tn = parseFloat($("#n-tn").value) || null; }
      try { await post("/api/tesoreria/manual", body); dlg.close(); toast("Partida creada"); await recargar(); } catch (e) { toast("Error: " + e.message, 7000); }
    };
  }

  // ---------------------------------------------------------------- gráfico propio: dispersión de partidas (sin etiquetas, muchos puntos)
  function baseOp() {
    const t2 = col("--text-2"), ln = col("--line");
    return {
      animation: false, textStyle: { fontFamily: getComputedStyle(document.body).fontFamily, color: t2 }, grid: { left: 8, right: 14, top: 40, bottom: 30, containLabel: true },
      tooltip: { backgroundColor: col("--surface"), borderColor: col("--line-2"), textStyle: { color: col("--text"), fontSize: 12 }, extraCssText: "box-shadow:0 6px 20px rgba(0,0,0,.14);border-radius:8px;max-width:380px;white-space:normal" },
      legend: { top: 0, icon: "roundRect", itemWidth: 10, itemHeight: 10, textStyle: { color: t2, fontSize: 12 } },
      xAxis: { axisLine: { lineStyle: { color: ln } }, axisTick: { show: false }, axisLabel: { color: t2, fontSize: 11.5 }, splitLine: { show: false } },
      yAxis: { axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: t2, fontSize: 11.5, formatter: v => NF(0, 1).format(v) }, splitLine: { lineStyle: { color: ln, type: [3, 3] } } },
    };
  }

  // ================================================================ (a) POSICIÓN DEL DÍA
  UI.vista({ id: "teso-posicion", grupo: "Tesorería", titulo: "Posición del día", icono: "caja", filtros: FILTROS,
    sub: "Capas de la posición al saldo del mayor, posición ampliada con fecha conocida y granos",
    render: async (root) => {
      const D = await datos(); infoFoto(); if (D.vacio) { root.innerHTML = vacio(); return; } avisoRevision(root, D);
      root.insertAdjacentHTML("beforeend", avisos(D));
      const cap = {}; Object.keys(CAPAS).forEach(k => cap[k] = 0); D.capas.forEach(c => cap[c.capa] = (cap[c.capa] || 0) + c.saldo);
      const neta = Object.values(cap).reduce((a, b) => a + b, 0), m = D.minimo;
      const tn = D.granos.granos.reduce((s, g) => s + (D.granos.stock_hoy[g] || 0), 0);
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Bancos y caja", v: fm(cap.CB), s: "disponible al cierre de la foto", ayuda: "Caja, bancos en pesos y dólares y fondos a rendir (1.1.01.01.001/007, 1.1.01.02.001/002, 1.1.01.03). Dólares al TC de la foto." },
        { l: "Inversiones", v: fm(cap.IN), s: "comitentes, FCI y plazos fijos", ayuda: "1.1.01.02.003/004, 1.1.02, 1.1.03.03.008" },
        { l: "Cheques de terceros", v: fm(cap.CH), s: "en cartera (mayor 1.1.01.01.002)" },
        { l: "Cheques propios a debitar", v: fm(cap.CP), s: "diferidos emitidos (2.1.01.01.004.005)", vc: cap.CP < 0 ? "neg" : "" },
        { l: "Posición financiera neta", v: fm(neta), s: "suma de las seis capas", tono: neta >= 0 ? "pos" : "neg", vc: neta < 0 ? "neg" : "" },
        { l: "Saldo mínimo a 6 meses", v: fm(m.saldo_final), s: "el " + fd(m.fecha), vc: m.saldo_final < 0 ? "neg" : "", tono: m.saldo_final < D.parametros.colchon_minimo ? "neg" : "pos" },
        { l: "Necesidad de financiamiento", v: fm(D.necesidad_maxima), s: "para sostener la caja mínima de " + fm(D.parametros.colchon_minimo), tono: D.necesidad_maxima > 0 ? "av" : "" },
        { l: "Granos", v: NF(0, 0).format(tn) + " tn", s: fm(D.granos.valor_hoy_ars) + " a precio de hoy" },
      ]));
      const cont = el(`<div></div>`);
      const tabs = pestanas([["capas", "Capas de la posición"], ["ampliada", "Posición ampliada"], ["granos", "Granos"]], T.posTab || "capas", v => { T.posTab = v; pintar(); });
      root.append(tabs, cont);
      function pintar() {
        cont.innerHTML = "";
        const t = T.posTab || "capas";
        if (t === "capas") posCapas(cont, D, cap, neta); else if (t === "ampliada") posAmpliada(cont, D); else posGranos(cont, D);
      }
      pintar();
    }
  });
  function posCapas(cont, D, cap, neta) {
    const fila = el(`<div class="fila f21"></div>`); cont.append(fila);
    const pasos = [{ n: "Bancos y caja", v: conv(cap.CB), total: true }, { n: "Inversiones", v: conv(cap.IN) }, { n: "Cheques de terceros", v: conv(cap.CH) },
      { n: "Granos a cobrar", v: conv(cap.GC) }, { n: "Granos a pagar", v: conv(cap.GP) }, { n: "Cheques propios", v: conv(cap.CP) }, { n: "Posición neta", v: conv(neta), total: true }];
    const clave = ["CB", "IN", "CH", "GC", "GP", "CP"];
    pasos.forEach((p, i) => { const k = clave[i]; if (k) { p.partes = D.capas.filter(c => c.capa === k).map(c => ({ n: c.nombre + " · " + c.cuenta, v: conv(c.saldo) })); p.nota = CAPAS[k]; } });
    const g1 = grafDiv("alto");
    fila.append(card("Posición del día por capas", `Bancos + inversiones + cheques de terceros + granos a cobrar − granos a pagar − cheques propios = posición neta. Saldo del mayor; ${uni()}. Pasá el mouse para ver las cuentas.`, g1));
    G.cascada(g1, pasos, { unidad: "M" });
    // barras por grupo (banco/capa)
    const grupos = {}; D.capas.forEach(c => { const g = c.grupo || CAPAS[c.capa]; (grupos[g] = grupos[g] || { v: 0, capa: c.capa, partes: [] }); grupos[g].v += c.saldo; grupos[g].partes.push({ n: c.nombre, v: conv(c.saldo) }); });
    const gl = Object.entries(grupos).sort((a, b) => b[1].v - a[1].v);
    const g2 = grafDiv("alto");
    fila.append(card("Por banco y capa", "Saldo de cada grupo de cuentas; el tooltip abre las cuentas.", g2));
    G.barras(g2, { cats: gl.map(x => x[0]), horizontal: true, unidad: "M", series: [{ n: "Saldo", d: gl.map(x => conv(x[1].v)), colores: gl.map(x => serie(CAPA_S[x[1].capa] ?? 0)), partes: gl.map(x => x[1].partes.sort((a, b) => Math.abs(b.v) - Math.abs(a.v))) }],
      nota: j => CAPAS[gl[j][1].capa] });
    // cuentas
    const cuentas = D.capas.slice().sort((a, b) => a.capa.localeCompare(b.capa) || Math.abs(b.saldo) - Math.abs(a.saldo));
    cont.append(card("Cuentas de la posición", "Caja, bancos e inversiones son el saldo inicial del flujo de fondos. Las cuentas en dólares se valúan al TC de la foto.",
      tabla([{ t: "Capa", k: "capa", fmt: v => sw(CAPA_S[v]) + esc(CAPAS[v]) }, { t: "Cuenta", k: "nombre", x: true, fmt: (v, r) => esc(v) + (r.moneda === "USD" && r.saldo_usd != null ? ` <span class="tpill">USD ${Math.round(r.saldo_usd).toLocaleString("es-AR")}</span>` : "") },
        { t: "Código", k: "cuenta" }, { t: "Saldo", k: "saldo", fmt: v => fm(v, 2), signo: true }], cuentas, { alto: 420, barras: ["saldo"] })));
  }
  function posAmpliada(cont, D) {
    const P = D.posicion;
    const def = [["Disponible", "disponible", null], ["Cheques y valores", "cheques_cartera", ["cheques_cartera", "cheques_depositados", "tarjetas_transf"]], ["Clientes a cobrar", "cobranza_clientes", ["cobranza_clientes"]],
      ["Granos valorizados", "granos_valorizados", null], ["Cheques propios", "cheques_propios", ["cheques_propios"]], ["Proveedores", "proveedores", ["proveedores"]], ["Deuda financiera", "deuda_financiera", ["deuda_financiera"]]];
    const pasos = def.map(([n, k, cs], i) => {
      const p = { n, v: conv(P[k] || 0), total: i === 0, cs };
      if (cs) p.partes = D.partidas.filter(x => cs.includes(x.concepto)).sort((a, b) => Math.abs(b._tot) - Math.abs(a._tot)).slice(0, 8).map(x => ({ n: `${fdc(x.fecha)} ${(x.contraparte || x.detalle || "").slice(0, 30)}`, v: conv(x._tot) }));
      if (k === "granos_valorizados") p.nota = "Stock de contratos vencidos y certificados CER a precio de pizarra o de Parámetros.";
      return p;
    });
    pasos.push({ n: "Posición ampliada", v: conv(P.neta), total: true });
    const g = grafDiv("alto");
    cont.append(card("Posición financiera ampliada", `Disponible más lo que entra y menos lo que sale con fecha conocida en el horizonte y después (ponderado por probabilidad); ${uni()}. Tocá una barra para ver y editar sus partidas.`, g));
    const ch = G.cascada(g, pasos, { unidad: "M" });
    if (ch) ch.on("click", q => { const p = pasos[q.dataIndex]; if (p && p.cs) panelPartidas(p.n, x => p.cs.includes(x.concepto)); });
    const disp = D.disponible.slice().sort((a, b) => b.saldo - a.saldo);
    cont.append(card("Disponible por cuenta", "Caja, bancos e inversiones líquidas: es el saldo inicial del flujo.",
      tabla([{ t: "Cuenta", k: "nombre", x: true, fmt: (v, r) => esc(v) + (r.moneda === "USD" ? ` <span class="tpill">USD ${Math.round(r.saldo_usd || 0).toLocaleString("es-AR")}</span>` : "") }, { t: "Código", k: "cuenta" }, { t: "Saldo", k: "saldo", fmt: v => fm(v, 2), signo: true }],
        [...disp, { nombre: "Total", cuenta: "", saldo: P.disponible, _tot: 1 }], { tot: r => r._tot, alto: 380 })));
  }
  function posGranos(cont, D) {
    const Gr = D.granos, gs = Gr.granos.filter(g => Gr.serie.some(s => s.tn[g]));
    const tot = gs.reduce((s, g) => s + (Gr.stock_hoy[g] || 0), 0), fin = Gr.serie[Gr.serie.length - 1];
    cont.insertAdjacentHTML("beforeend", kpis([
      { l: "Stock hoy", v: NF(0, 0).format(tot) + " tn", s: `${Gr.detalle.reduce((s, d) => s + (d.certificados || 0), 0)} certificados` },
      { l: "Valor hoy", v: fm(Gr.valor_hoy_ars), s: "a pizarra o precio de Parámetros" },
      { l: "Stock al fin del horizonte", v: NF(0, 0).format(gs.reduce((s, g) => s + (fin.tn[g] || 0), 0)) + " tn", s: "después de canjes y ventas" },
      { l: "Valor al fin del horizonte", v: fm(fin.valor_ars), s: "a precios de hoy" }]));
    const fila = el(`<div class="fila f2"></div>`); cont.append(fila);
    const g = grafDiv("alto");
    fila.append(card("Toneladas por grano, día a día", "Contratos con entrega vencida más canjes a recibir menos ventas planificadas.", g));
    if (gs.length) G.lineas(g, { x: Gr.serie.map(s => s.fecha), xFmt: fdc, unidad: "N", series: gs.map(gr => ({ n: gr, d: Gr.serie.map(s => s.tn[gr] || 0) })),
      nota: j => { const s = Gr.serie[j]; return "Valor total " + fm(s.valor_ars) + " · precios: " + gs.map(gr => `${gr} ${Gr.precios[gr] || 0} USD/tn`).join(", "); } });
    else g.innerHTML = `<div class="vacio">Sin toneladas en la posición.</div>`;
    const filas = [...Gr.detalle.map(d => ({ grano: d.grano, origen: (d.detalle || "") + (d.certificados ? ` (${d.certificados})` : ""), tn: d.tn, precio: d.valor_ars ? null : (Gr.precios[d.grano] || null), valor: d.valor_ars || d.tn * (Gr.precios[d.grano] || 0) * D.tc, fuente: Gr.fuente_precio?.[d.grano] })),
      ...(D.granos_a_recibir || []).map(d => ({ grano: d.grano, origen: `${d.detalle} · entrega ${fd(d.fecha)}`, tn: d.tn, precio: null, valor: d.tn * (Gr.precios[d.grano] || 0) * D.tc })),
      ...D.partidas.filter(p => p.concepto === "venta_granos" && p.grano).map(p => ({ grano: p.grano, origen: "Venta planificada " + fd(p.fecha), tn: -(p.tn || 0), precio: null, valor: p.importe, key: p.key }))];
    const c = card("Detalle de la posición de granos", "Precio: pizarra de la base si está al día; si no, el de Parámetros. Tocá una venta planificada para editarla.",
      tabla([{ t: "Grano", k: "grano" }, { t: "Origen", k: "origen", x: true }, { t: "Toneladas", k: "tn", fmt: v => NF(0, 0).format(v || 0), signo: true }, { t: "USD/tn", k: "precio", fmt: (v, r) => v == null ? "–" : `<span title="${esc(r.fuente || "")}">${v}</span>` }, { t: "Valor", k: "valor", fmt: v => fm(v) }],
        filas, { alto: 380, clic: r => r.key && editarPartida(r.key) }), { acc: T.D.edita ? `<button class="btn chico" data-vg>+ Planificar venta de granos</button>` : "" });
    fila.append(c); const bb = $("[data-vg]", c); if (bb) bb.onclick = () => nuevaManual("venta_granos");
  }

  // ================================================================ (b) PROYECCIÓN
  // 07/11/2026: la «Proyección» pasó a ser la de caja por causa (vistas/caja.js, tesoreria/caja_causal.py): un solo
  // número de caja. Esta proyección anterior (v3, saldos contables + ritmos) queda sólo con window.DESAB_PROYECCION_V3.
  if (window.DESAB_PROYECCION_V3) UI.vista({ id: "teso-proyeccion-v3", grupo: "Tesorería", titulo: "Proyección anterior (v3)", icono: "grafico", filtros: FILTROS,
    sub: "Saldo diario a 6 meses contra la caja mínima y grilla plegable del flujo de fondos",
    render: async (root) => {
      const D = await datos(); infoFoto(); if (D.vacio) { root.innerHTML = vacio(); return; } avisoRevision(root, D);
      root.insertAdjacentHTML("beforeend", avisos(D));
      const m = D.minimo, cm = D.parametros.colchon_minimo, lin = D.parametros.linea_credito;
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Saldo hoy", v: fm(D.cierre.saldo_inicial), s: "caja, bancos e inversiones líquidas" },
        { l: "Saldo mínimo", v: fm(m.saldo_final), s: "el " + fd(m.fecha), vc: m.saldo_final < 0 ? "neg" : "", tono: m.saldo_final < cm ? "neg" : "pos" },
        { l: "Necesidad máxima", v: fm(D.necesidad_maxima), s: "lo que falta para la caja mínima en el peor día", tono: D.necesidad_maxima > 0 ? "av" : "" },
        { l: "Días bajo la caja mínima", v: D.dias_bajo_colchon.length.toLocaleString("es-AR"), s: `${D.dias_deficit.length} sin cubrir ni con la línea` },
        { l: "Saldo al fin del horizonte", v: fm(D.cierre.saldo_final), s: "al " + fd(D.hasta), vc: D.cierre.saldo_final < 0 ? "neg" : "" },
        { l: "Caja mínima", v: fm(cm), s: D.parametros.colchon_fuente || "", ayuda: "Se cambia en Planificación › Parámetros (colchón en pesos o caja mínima en USD)." },
      ]));
      // saldo diario
      const g = grafDiv("alto"), fx = D.dias.map(d => d.fecha);
      const series = [{ n: "Saldo final del día", d: D.dias.map(d => conv(d.saldo_final)), area: true }];
      if (lin > 0) series.push({ n: "Saldo + línea de crédito", d: D.dias.map(d => conv(d.con_linea)), punteada: true, slot: 6 });
      root.append(card("Saldo acumulado diario a 6 meses", `Saldo al final de cada día (${uni()}) contra la caja mínima${lin > 0 ? " y contra lo que da la línea de crédito" : ""}. Tocá un día para ver cómo se compone.`, g));
      const ch = G.lineas(g, { x: fx, xFmt: fdc, xTip: fd, unidad: "M", series, limite: { n: "Caja mínima", v: conv(cm) }, nota: j => { const d = D.dias[j]; const top = Object.entries(d.conceptos).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 4); return (top.length ? "Movimientos: " + top.map(([k, v]) => `${CONC[k].n} ${v > 0 ? "+" : ""}${fm(v)}`).join(" · ") : "Sin movimientos") + (d.necesidad > 0 ? ` · Falta para la caja mínima: ${fm(d.necesidad)}` : ""); } });
      if (ch) ch.on("click", q => panelDia(D.dias[q.dataIndex]));
      // cascada del horizonte y necesidad diaria
      const fila = el(`<div class="fila f2"></div>`); root.append(fila);
      const pasos = [{ n: "Saldo hoy", v: conv(D.cierre.saldo_inicial), total: true }];
      D.conceptos.forEach(c => { const v = D.cierre.por_concepto[c[0]] || 0; if (Math.abs(v) > 0.5) pasos.push({ n: c[1].replace(/ \(.*\)/, ""), v: conv(v), conc: c[0], partes: D.partidas.filter(x => x.concepto === c[0]).sort((a, b) => Math.abs(b._tot) - Math.abs(a._tot)).slice(0, 8).map(x => ({ n: `${fdc(x.fecha)} ${(x.contraparte || x.detalle || "").slice(0, 30)}`, v: conv(x._tot) })) }); });
      pasos.push({ n: "Saldo final", v: conv(D.cierre.saldo_final), total: true });
      const g2 = grafDiv("alto");
      fila.append(card("Del saldo de hoy al del fin del horizonte", "Cada barra es un concepto del flujo y cierra contra el saldo final. Tocá una barra para ver y editar sus partidas.", g2));
      const ch2 = G.cascada(g2, pasos, { unidad: "M" });
      if (ch2) ch2.on("click", q => { const p = pasos[q.dataIndex]; if (p && p.conc) panelPartidas(CONC[p.conc].n, x => x.concepto === p.conc); });
      const g3 = grafDiv("alto");
      fila.append(card("Necesidad de fondos por día", "Lo que falta cada día para llegar a la caja mínima; la línea es el saldo final.", g3));
      const ch3 = G.barras(g3, { cats: fx.map(fdc), unidad: "M", series: [{ n: "Necesidad", color: col("--critical"), d: D.dias.map(d => conv(d.necesidad)), colores: D.dias.map(d => col(d.estado === "deficit" ? "--critical" : "--serious")) }], ref: { n: "Saldo final", d: D.dias.map(d => conv(d.saldo_final)) },
        nota: j => composicionDia(D.dias[j]).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").slice(0, 300), extra: { xAxis: { axisLabel: { interval: "auto", rotate: 0 } } } });
      if (ch3) ch3.on("click", q => panelDia(D.dias[q.dataIndex]));
      // grilla
      const gc = card("Flujo de fondos: grilla dinámica", "▸ / ▾ abren y cierran filas y columnas. Doble clic en un nombre abre o cierra todo lo de abajo. Pasá el mouse por un número para ver de qué se compone; con un clic ves y editás sus operaciones.", "", { acc: `<a class="btn chico" href="/api/tesoreria/csv/diario">⤓ CSV diario</a><a class="btn chico" href="/api/tesoreria/csv/partidas">⤓ CSV partidas</a><button class="btn chico" data-rep>Reporte para imprimir</button>` });
      root.append(gc);
      $("[data-rep]", gc).onclick = reporte;
      grillaMontar($(".cuerpo", gc));
    }
  });

  // ---------------------------------------------------------------- grilla (portada de static/grilla.js de la app original)
  const NIV_F = ["Rubro", "Subfamilia", "Concepto", "Cuenta contable", "Operación"];
  const MAX_OPS = 150;
  const Gs = T.g;
  function fmc(v) {   // celda compacta: miles de USD o millones de pesos
    if (!v || Math.abs(v) < 0.5) return "·";
    v = conv(v);
    return T.mon === "USD" ? (v / 1e3).toLocaleString("es-AR", { maximumFractionDigits: 0 }) : (v / 1e6).toLocaleString("es-AR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  }
  const unidadG = () => T.mon === "USD" ? "miles de USD" : "millones de $";
  function isoSemana(d) { const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())); const dia = t.getUTCDay() || 7; t.setUTCDate(t.getUTCDate() + 4 - dia); return Math.ceil(((t - Date.UTC(t.getUTCFullYear(), 0, 1)) / 864e5 + 1) / 7); }
  function gTiempo() {
    const D = T.D, raiz = { id: "T", hijos: [], depth: -1 }, porId = {};
    const nodo = (id, padre, depth, nombre, i) => { let n = porId[id]; if (!n) { n = porId[id] = { id, padre, depth, nombre, i0: i, i1: i, hijos: [] }; padre.hijos.push(n); } n.i1 = i; return n; };
    D.dias.forEach((x, i) => {
      const d = new Date(x.fecha + "T12:00"), a = d.getFullYear(), m = d.getMonth();
      const s = nodo(`S${a}-${m < 6 ? 1 : 2}`, raiz, 0, m < 6 ? `Ene–Jun ${a}` : `Jul–Dic ${a}`, i);
      const me = nodo(`M${a}-${m}`, s, 1, `${MESES[m]} ${a}`, i);
      const w = isoSemana(d);
      const se = nodo(`W${a}-${m}-${w}`, me, 2, `Sem. ${w}`, i);
      const di = nodo(`D${x.fecha}`, se, 3, fd(x.fecha), i); di.habil = x.habil; di.fecha = x.fecha;
    });
    Object.values(porId).forEach(n => { if (n.depth === 2) n.nombre += ` (${D.dias[n.i0].fecha.slice(8, 10)}–${D.dias[n.i1].fecha.slice(8, 10)}/${D.dias[n.i1].fecha.slice(5, 7)})`; });
    return { raiz, porId };
  }
  function presetColumnas(tipo) {
    Gs.abC.clear();
    Object.values(Gs.T.porId).forEach(n => {
      if (n.depth === 0 && tipo !== "semestre") Gs.abC.add(n.id);
      if (n.depth === 1 && (tipo === "semana" || (tipo === "defecto" && n.i0 < 60))) Gs.abC.add(n.id);
      if (n.depth === 2 && tipo === "defecto" && n.i0 < 30) Gs.abC.add(n.id);
    });
  }
  function hojasColumnas() {
    const out = [];
    const visita = n => {
      if (n.depth === 3) { if (Gs.finde || n.habil) out.push(n); return; }
      if (n.depth === 2 && !Gs.finde && !n.hijos.some(x => x.habil)) return;
      if (n.depth >= 0 && !Gs.abC.has(n.id)) { out.push(n); return; }
      const antes = out.length; n.hijos.forEach(visita);
      if (out.length === antes && n.depth >= 0 && n.depth < 2) out.push(n);
    };
    visita(Gs.T.raiz); return out;
  }
  const cadena = n => { const c = []; while (n && n.depth >= 0) { c[n.depth] = n; n = n.padre; } return c; };
  function gIndice() {
    const D = T.D, N = D.dias.length, C2 = {};
    D.jerarquia.forEach(([r, subs]) => subs.forEach(([s, cs]) => cs.forEach(c => C2[c] = [r, s])));
    const nodos = new Map(), raiz = { key: "", hijos: [], depth: -1 };
    const ing = new Float64Array(N), egr = new Float64Array(N);
    const PREF = { rubro: "R", subfamilia: "F", concepto: "C", cuenta: "A", sucursal: "S" };
    const mk = (key, padre, depth, tipo, id, nombre, orden) => { let n = nodos.get(key); if (!n) { n = { key, padre, depth, tipo, id, nombre, orden, hijos: [], arr: new Float64Array(N), cnt: new Uint32Array(N), ops: [] }; nodos.set(key, n); padre.hijos.push(n); } return n; };
    const ordR = {}, ordS = {}, ordC = {};
    D.jerarquia.forEach(([r, subs], a) => { ordR[r] = a; subs.forEach(([s, cs], b) => { ordS[s] = b; cs.forEach((c, k) => ordC[c] = k); }); });
    for (const p of D.partidas) {
      if (Gs.suc && p.sucursal !== Gs.suc) continue;
      if (!p._is.length) continue;
      const v = p._v;
      const [r, s] = C2[p.concepto] || ["Otros", "Otros"];
      const niveles = [["rubro", r, r, ordR[r]], ["subfamilia", s, s, ordS[s]], ["concepto", p.concepto, CONC[p.concepto].n, ordC[p.concepto]], ["cuenta", p.cuenta, nomCta(p.cuenta), p.cuenta]];
      const ns = ["sucursal", p.sucursal, nomSuc(p.sucursal), p.sucursal === "0" ? "" : nomSuc(p.sucursal)];
      if (Gs.sucNivel === "primero") niveles.unshift(ns); else if (Gs.sucNivel === "concepto") niveles.splice(3, 0, ns);
      let padre = raiz, key = ""; p._k = [];
      niveles.forEach(([tipo, id, nombre, orden], d) => {
        key += "|" + PREF[tipo] + ":" + id;
        const n = mk(key, padre, d, tipo, id, nombre, orden);
        for (const i of p._is) { n.arr[i] += v; n.cnt[i]++; }
        p._k.push(key); padre = n;
      });
      const kb = p.key.split("#")[0];
      if (!padre.opsMap) padre.opsMap = new Map();
      let op = padre.opsMap.get(kb);
      if (!op) { op = { key: kb, p, partes: [], v: 0 }; padre.opsMap.set(kb, op); padre.ops.push(op); }
      op.partes.push(p); op.v += p._tot;
      const dest = CONC[p.concepto].signo > 0 ? ing : egr;
      for (const i of p._is) dest[i] += v;
    }
    const pre = a => { const o = new Float64Array(a.length + 1); for (let i = 0; i < a.length; i++) o[i + 1] = o[i] + a[i]; return o; };
    for (const n of nodos.values()) {
      n.pre = pre(n.arr); n.cpre = pre(n.cnt);
      n.hijos.sort((a, b) => (a.orden < b.orden ? -1 : a.orden > b.orden ? 1 : 0));
      n.ops.sort((a, b) => a.p.fecha.localeCompare(b.p.fecha) || Math.abs(b.v) - Math.abs(a.v));
    }
    raiz.hijos.sort((a, b) => (a.orden < b.orden ? -1 : a.orden > b.orden ? 1 : 0));
    const S0 = D.disponible.filter(d => !Gs.suc || String(d.sucursal || "0") === Gs.suc).reduce((t, d) => t + d.saldo, 0);
    const neto = new Float64Array(N); for (let i = 0; i < N; i++) neto[i] = ing[i] + egr[i];
    const npre = pre(neto);
    const colchon = Gs.suc ? 0 : D.parametros.colchon_minimo, linea = Gs.suc ? 0 : D.parametros.linea_credito;
    const saldo = Array.from({ length: N }, (_, i) => S0 + npre[i + 1]);
    return { N, raiz, nodos, ing: pre(ing), egr: pre(egr), npre, S0, saldo, colchon, linea, nec: saldo.map(s => Math.max(0, colchon - s)) };
  }
  const rango = (n, h) => n.pre[h.i1 + 1] - n.pre[h.i0];
  const nOps = (n, h) => n.cpre[h.i1 + 1] - n.cpre[h.i0];
  const valorOp = (o, h) => o.partes.reduce((t, x) => t + x._is.reduce((s, i) => s + (i >= h.i0 && i <= h.i1 ? x._v : 0), 0), 0);
  function filasVisibles() {
    const I = Gs.idx, out = [{ t: "saldo_ini", nombre: "Saldo inicial" }];
    const visita = n => {
      out.push({ t: "nodo", n });
      if (!Gs.abF.has(n.key)) return;
      n.hijos.forEach(visita);
      if (!n.hijos.length) { n.ops.slice(0, MAX_OPS).forEach(o => out.push({ t: "op", o, p: o.p, n })); if (n.ops.length > MAX_OPS) out.push({ t: "mas", n }); }
    };
    I.raiz.hijos.forEach(visita);
    out.push({ t: "ing", nombre: "Total ingresos" }, { t: "egr", nombre: "Total egresos" }, { t: "neto", nombre: "Flujo neto" }, { t: "saldo_fin", nombre: "Saldo final" });
    if (!Gs.suc) out.push({ t: "colchon", nombre: "Caja mínima" }, { t: "linea", nombre: "Saldo + línea de crédito" });
    out.push({ t: "nec", nombre: Gs.suc ? "Necesidad de financiamiento de la sucursal" : "Necesidad de fondos" });
    return out;
  }
  function valor(fl, h) {
    const I = Gs.idx;
    switch (fl.t) {
      case "nodo": return rango(fl.n, h);
      case "op": return valorOp(fl.o, h);
      case "saldo_ini": return I.S0 + I.npre[h.i0];
      case "ing": return I.ing[h.i1 + 1] - I.ing[h.i0];
      case "egr": return I.egr[h.i1 + 1] - I.egr[h.i0];
      case "neto": return I.npre[h.i1 + 1] - I.npre[h.i0];
      case "saldo_fin": return I.saldo[h.i1];
      case "colchon": return I.colchon;
      case "linea": return I.saldo[h.i1] + I.linea;
      case "nec": { let m = 0; for (let i = h.i0; i <= h.i1; i++) m = Math.max(m, I.nec[i]); return m; }
      default: return 0;
    }
  }
  function grillaMontar(cuerpo) {
    const D = T.D;
    const sucOpts = `<option value="">Consolidado (todas las sucursales)</option>` + Object.entries(D.sucursales).sort((a, b) => a[0] === "0" ? -1 : b[0] === "0" ? 1 : a[1].localeCompare(b[1])).map(([k, v]) => `<option value="${esc(k)}" ${k === Gs.suc ? "selected" : ""}>${esc(v)}</option>`).join("");
    const bar = el(`<div><div class="tbar">
        <select class="c" data-g="suc" title="Sucursal">${sucOpts}</select>
        <span class="lbl">Sucursal en filas</span><select class="c" data-g="sucniv"><option value="no">no</option><option value="primero">como primer nivel</option><option value="concepto">debajo de cada concepto</option></select>
        <label class="lbl"><input type="checkbox" data-g="finde" ${Gs.finde ? "checked" : ""}> fines de semana y feriados</label>
        <button class="btn chico" data-g="csv">⤓ CSV de la vista</button><span class="sp" style="flex:1"></span><span class="lbl" data-g="info"></span></div>
      <div class="tbar"><span class="lbl">Filas hasta</span><span data-g="niv"></span><span class="lbl">Columnas</span><span data-g="cols"></span></div>
      <div class="g-wrap"><table class="g-tabla"></table></div></div>`);
    cuerpo.append(bar);
    $("[data-g=sucniv]", bar).value = Gs.sucNivel;
    $("[data-g=niv]", bar).append(seg([["0", "Rubro"], ["1", "Subfamilia"], ["2", "Concepto"], ["3", "Cuenta"], ["9", "Operación"]], null, v => {
      const hasta = +v; Gs.abF.clear(); for (const n of Gs.idx.nodos.values()) if (n.depth < hasta) Gs.abF.add(n.key); if (hasta === 0) Gs.abF.add("__nada__"); dibujar();
    }));
    $("[data-g=cols]", bar).append(seg([["defecto", "Día › semana › mes"], ["semana", "Semanas"], ["mes", "Meses"], ["semestre", "Semestres"]], null, v => { presetColumnas(v); dibujar(); }));
    $("[data-g=suc]", bar).onchange = e => { Gs.suc = e.target.value; Gs.abF.clear(); dibujar(); };
    $("[data-g=sucniv]", bar).onchange = e => { Gs.sucNivel = e.target.value; Gs.abF.clear(); dibujar(); };
    $("[data-g=finde]", bar).onchange = e => { Gs.finde = e.target.checked; dibujar(); };
    $("[data-g=csv]", bar).onclick = gCSV;
    const tb = $("table", bar);
    Gs.T = gTiempo();
    if (!Gs.listo || Gs.fecha !== D.fecha) { presetColumnas("defecto"); Gs.listo = true; Gs.fecha = D.fecha; }
    function dibujar() {
      Gs.idx = gIndice();
      if (!Gs.abF.size) Gs.idx.raiz.hijos.forEach(n => Gs.abF.add(n.key));
      Gs.hojas = hojasColumnas(); Gs.filas = filasVisibles();
      const H = Gs.hojas, tot = { i0: 0, i1: D.dias.length - 1, depth: -1, nombre: "Total del horizonte", id: "TOT" };
      let h = "";
      for (let L = 0; L < 4; L++) {
        h += "<tr>";
        if (L === 0) h += `<th class="g-esq" rowspan="4"><div>Rubro › subfamilia › concepto › cuenta › operación</div><div class="g-u">Importes en ${unidadG()}, ponderados por probabilidad</div></th>`;
        let k = 0;
        while (k < H.length) {
          const hj = H[k];
          if (hj.depth < L) { k++; continue; }
          if (hj.depth === L) {
            const plegable = hj.hijos && hj.hijos.length && hj.depth < 3, fin = hj.depth === 3 && !hj.habil ? " g-finde" : "";
            h += `<th class="${fin}" rowspan="${4 - L}">${plegable ? `<span class="g-tg" data-tc="${hj.id}">▸</span> ` : ""}${esc(hj.nombre)}</th>`; k++; continue;
          }
          const anc = cadena(hj)[L]; let span = 0;
          while (k + span < H.length && H[k + span].depth > L && cadena(H[k + span])[L] === anc) span++;
          h += `<th class="g-grupo" colspan="${span}"><span class="g-lbl"><span class="g-tg" data-tc="${anc.id}">▾</span> ${esc(anc.nombre)}</span></th>`; k += span;
        }
        if (L === 0) h += `<th class="g-tot" rowspan="4">Total<br><span class="g-u">${fd(D.dias[0].fecha)} a ${fd(D.dias[D.dias.length - 1].fecha)}</span></th>`;
        h += "</tr>";
      }
      let b = "";
      Gs.filas.forEach((fl, r) => {
        let nombre, cls = "g-" + fl.t, pad = 0;
        if (fl.t === "nodo") {
          pad = fl.n.depth; cls += ` g-d${Math.min(fl.n.depth, 4)}`;
          const abre = fl.n.hijos.length || fl.n.ops.length;
          const tg = abre ? `<span class="g-tg" data-tf="${esc(fl.n.key)}">${Gs.abF.has(fl.n.key) ? "▾" : "▸"}</span>` : `<span class="g-tg0"></span>`;
          nombre = `${tg}${fl.n.tipo === "concepto" ? sw(rubroDe(fl.n.id).s) : ""}${esc(fl.n.nombre)} <span class="g-n">${fl.n.cpre[fl.n.cpre.length - 1]}</span>`;
        } else if (fl.t === "op") {
          pad = fl.n.depth + 1; const p = fl.p;
          nombre = `<span class="g-tg0"></span>${fd(p.fecha)}${p._n > 1 ? `<span class="g-n">${p._n} cuotas</span>` : ""}${fl.o.partes.length > 1 ? `<span class="g-n">+${fl.o.partes.length - 1}</span>` : ""} · ${esc((p.contraparte || "").slice(0, 34))} <span class="g-n">${esc((p.detalle || "").slice(0, 38))}</span>${p.ajustado ? ' <span class="g-aj" title="Ajustada a mano">✎</span>' : ""}`;
        } else if (fl.t === "mas") { pad = fl.n.depth + 1; nombre = `<a href="#" data-mas="${esc(fl.n.key)}">… ${fl.n.ops.length - MAX_OPS} operaciones más: ver todas</a>`; }
        else nombre = `<b>${fl.nombre}</b>`;
        b += `<tr class="${cls}" data-r="${r}"><td class="g-nom" style="padding-left:${8 + pad * 16}px">${nombre}</td>`;
        if (fl.t === "mas") { b += `<td colspan="${H.length + 1}"></td></tr>`; return; }
        [...H, tot].forEach((hj, c) => {
          const v = valor(fl, hj); let x = "";
          if (fl.t === "saldo_fin" || fl.t === "saldo_ini") x = v < Gs.idx.colchon ? (v + Gs.idx.linea < Gs.idx.colchon ? " g-rojo" : " g-amar") : "";
          if (fl.t === "nec" && v > 0) x = " g-rojo";
          b += `<td class="${v < -0.5 ? "neg" : ""}${x}${c === H.length ? " g-tot" : ""}${hj.depth === 3 && !hj.habil ? " g-finde" : ""}" data-c="${c}">${fmc(v)}</td>`;
        });
        b += "</tr>";
      });
      tb.innerHTML = `<thead>${h}</thead><tbody>${b}</tbody>`;
      $("[data-g=info]", bar).textContent = `${Gs.hojas.length} columnas · ${Gs.filas.length} filas · ${Gs.suc ? "Sucursal " + nomSuc(Gs.suc) : "Consolidado"}` + (Gs.suc ? ` · disponible asignado ${fm(Gs.idx.S0)} (las cuentas bancarias son de la administración central)` : "");
    }
    // eventos
    const hojaDe = c => c >= Gs.hojas.length ? { i0: 0, i1: D.dias.length - 1, depth: -1, nombre: "Total del horizonte" } : Gs.hojas[c];
    const periodo = h => `${h.nombre}${h.depth === 3 ? "" : ` · ${fd(D.dias[h.i0].fecha)} a ${fd(D.dias[h.i1].fecha)}`}`;
    const ruta = n => { const r = []; while (n && n.depth >= 0) { r.unshift(n.nombre); n = n.padre; } return r.join(" › "); };
    function tipHtml(fl, h) {
      const I = Gs.idx, v = valor(fl, h);
      let t = `<div class="tt-p">${periodo(h)}${Gs.suc ? " · " + esc(nomSuc(Gs.suc)) : ""}</div>`;
      if (fl.t === "nodo") {
        const n = fl.n, k = nOps(n, h);
        t += `<b>${esc(ruta(n))}</b><div class="tt-v">${fm(v, 2)}</div><div class="tt-m">${k} movimientos en el período · ${NIV_F[Math.min(n.depth, 4)] || n.tipo}</div>`;
        const hijos = n.hijos.length ? n.hijos.map(x => [x.nombre, rango(x, h)]) : n.ops.map(o => [`${fdc(o.p.fecha)} ${o.p.contraparte || o.p.detalle || ""}`, valorOp(o, h)]);
        const vis = hijos.filter(x => Math.abs(x[1]) > 0.5).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
        if (vis.length) {
          t += `<div class="tt-h">Se compone de</div>` + vis.slice(0, 7).map(x => `<div class="tt-r"><span>${esc(String(x[0]).slice(0, 44))}</span><b>${fm(x[1])}</b><i>${v ? Math.round(x[1] / v * 100) : 0}%</i></div>`).join("");
          if (vis.length > 7) t += `<div class="tt-m">… y ${vis.length - 7} más (${fm(vis.slice(7).reduce((s, x) => s + x[1], 0))})</div>`;
        }
        if (h.depth >= 0 && h.depth < 3 && h.hijos) { const sub = h.hijos.map(x => [x.nombre, rango(n, x)]).filter(x => Math.abs(x[1]) > 0.5); if (sub.length > 1) t += `<div class="tt-h">Por subperíodo</div>` + sub.slice(0, 8).map(x => `<div class="tt-r"><span>${esc(x[0])}</span><b>${fm(x[1])}</b></div>`).join(""); }
        t += `<div class="tt-c">Clic: ver y editar las operaciones</div>`;
      } else if (fl.t === "op") {
        const p = fl.p;
        t += `<b>${esc(p.contraparte || "")}</b><div>${esc(p.detalle || "")}</div><div class="tt-v">${fm(v, 2)}</div>`;
        if (p._n > 1) t += `<div class="tt-m">En este período; la partida ${p.modelo ? "(modelo de cobranza)" : /vencida/.test(p.reparto || "") ? "vencida" : "(" + esc(p.reparto || "calendario propio") + ")"} suma ${fm(p._tot, 2)} repartida en ${p._n} ${p.cuotas_f ? "fechas" : "cuotas"} de ${fm(p._v)}:</div>` + p._fechas.slice(0, 6).map(x => `<div class="tt-r"><span>${fd(x)}</span><b>${fm(p._v)}</b></div>`).join("") + (p._n > 6 ? `<div class="tt-m">… ${p._n - 6} cuotas más</div>` : "");
        t += `<div class="tt-r"><span>Importe${p._n > 1 ? " de cada cuota" : ""}</span><b>${fm(p.importe, 2)}</b></div><div class="tt-r"><span>× probabilidad</span><b>${Math.round(p.prob * 100)}%</b></div>`;
        if (p.moneda === "USD" && p.importe_usd != null) t += `<div class="tt-r"><span>Original</span><b>USD ${Math.round(Math.abs(p.importe_usd)).toLocaleString("es-AR")} × TC ${D.tc}</b></div>`;
        t += `<div class="tt-m">${esc(CONC[p.concepto].n)} · cuenta ${esc(nomCta(p.cuenta))} · ${esc(nomSuc(p.sucursal))}<br>Fecha prevista ${fd(p.fecha)}${p.fecha_sistema ? ` (en el sistema: ${fd(p.fecha_sistema)})` : ""}${p.reparto ? " · " + esc(p.reparto) : ""}${p.parte ? " · " + esc(p.parte) : ""}<br>Origen: ${esc(p.origen)}${p.tabla ? " (" + esc(p.tabla) + ")" : ""}${p.ajustado ? `<br>✎ Ajustada por ${esc(p.ajuste?.usuario || "")}: ${esc(p.ajuste?.motivo || "")}` : ""}</div><div class="tt-c">Clic: editar</div>`;
      } else if (fl.t === "saldo_ini" || fl.t === "saldo_fin") {
        const ini = I.S0 + I.npre[h.i0], ing = I.ing[h.i1 + 1] - I.ing[h.i0], egr = I.egr[h.i1 + 1] - I.egr[h.i0];
        t += `<b>${fl.t === "saldo_ini" ? "Saldo al empezar el período" : "Saldo al terminar el período"}</b><div class="tt-v">${fm(v, 2)}</div>`;
        if (fl.t === "saldo_fin") t += `<div class="tt-r"><span>Saldo inicial</span><b>${fm(ini)}</b></div><div class="tt-r"><span>+ Ingresos</span><b>${fm(ing)}</b></div><div class="tt-r"><span>− Egresos</span><b>${fm(egr)}</b></div><div class="tt-r"><span>= Saldo final</span><b>${fm(v)}</b></div>`;
        else t += `<div class="tt-m">${h.i0 === 0 ? (Gs.suc ? "Disponible asignado a la sucursal" : "Caja, bancos e inversiones líquidas de la foto") : "Saldo final del día anterior"}</div>`;
        if (!Gs.suc) t += `<div class="tt-m">Caja mínima ${fm(I.colchon)} · línea ${fm(I.linea)}</div>`;
      } else if (["ing", "egr", "neto"].includes(fl.t)) {
        t += `<b>${fl.nombre}</b><div class="tt-v">${fm(v, 2)}</div><div class="tt-h">Por concepto</div>`;
        const pc = {}; for (const n of I.nodos.values()) if (n.tipo === "concepto") pc[n.id] = (pc[n.id] || 0) + rango(n, h);
        Object.entries(pc).filter(([c, x]) => Math.abs(x) > 0.5 && (fl.t === "neto" || (fl.t === "ing") === (CONC[c].signo > 0))).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
          .forEach(([c, x]) => t += `<div class="tt-r"><span>${sw(rubroDe(c).s)}${esc(CONC[c].n)}</span><b>${fm(x)}</b><i>${v ? Math.round(x / v * 100) : 0}%</i></div>`);
        if (fl.t === "neto") t += `<div class="tt-m">Flujo neto = ingresos − egresos del período</div>`;
      } else if (fl.t === "nec") {
        let m = 0, dm = h.i0; for (let i = h.i0; i <= h.i1; i++) if (I.nec[i] > m) { m = I.nec[i]; dm = i; }
        t += `<b>${fl.nombre}</b><div class="tt-v">${fm(v, 2)}</div>`;
        t += m > 0 ? `<div class="tt-m">El peor día del período es el ${fd(D.dias[dm].fecha)}: saldo ${fm(I.saldo[dm])} contra ${Gs.suc ? "cero (fondos propios de la sucursal)" : "una caja mínima de " + fm(I.colchon)}.<br>${Gs.suc ? "Es lo que la central tiene que financiarle hasta ese día." : (I.saldo[dm] + I.linea >= I.colchon ? "Se cubre con la línea de crédito." : "No alcanza ni con la línea: faltan " + fm(I.colchon - I.saldo[dm] - I.linea) + ".")}</div>`
          : `<div class="tt-m">Ningún día del período queda por debajo ${Gs.suc ? "de cero" : "de la caja mínima"}.</div>`;
      } else if (fl.t === "colchon" || fl.t === "linea") {
        t += `<b>${fl.nombre}</b><div class="tt-v">${fm(v, 2)}</div><div class="tt-m">${fl.t === "colchon" ? "Parámetro editable en Planificación › Parámetros (" + esc(D.parametros.colchon_fuente || "") + ")." : "Saldo final + línea de crédito disponible (" + fm(I.linea) + ")."}</div>`;
      }
      return t;
    }
    tb.addEventListener("mouseover", e => {
      const td = e.target.closest("td[data-c]"); if (!td) { tip.style.display = "none"; return; }
      const fl = Gs.filas[+td.parentElement.dataset.r], h = hojaDe(+td.dataset.c);
      if (!fl || fl.t === "mas") return;
      tip.innerHTML = tipHtml(fl, h); tip.style.display = "block";
    });
    tb.addEventListener("mousemove", e => {
      if (tip.style.display !== "block") return;
      const w = tip.offsetWidth, hh = tip.offsetHeight; let x = e.clientX + 16, y = e.clientY + 14;
      if (x + w > innerWidth - 8) x = e.clientX - w - 16; if (y + hh > innerHeight - 8) y = Math.max(8, innerHeight - hh - 8);
      tip.style.left = x + "px"; tip.style.top = y + "px";
    });
    tb.addEventListener("mouseleave", () => tip.style.display = "none");
    tb.addEventListener("click", e => {
      const tc_ = e.target.closest("[data-tc]"); if (tc_) { const id = tc_.dataset.tc; Gs.abC.has(id) ? Gs.abC.delete(id) : Gs.abC.add(id); dibujar(); return; }
      const tf = e.target.closest("[data-tf]"); if (tf) { const k = tf.dataset.tf; Gs.abF.has(k) ? Gs.abF.delete(k) : Gs.abF.add(k); dibujar(); return; }
      const mas = e.target.closest("[data-mas]"); if (mas) { e.preventDefault(); const n = Gs.idx.nodos.get(mas.dataset.mas); panelPartidas(ruta(n), x => x._k && x._k.includes(n.key) && (!Gs.suc || x.sucursal === Gs.suc)); return; }
      const td = e.target.closest("td[data-c]"); if (!td) return;
      const fl = Gs.filas[+td.parentElement.dataset.r], h = hojaDe(+td.dataset.c); tip.style.display = "none";
      const a = D.dias[h.i0].fecha, z = D.dias[h.i1].fecha;
      if (fl.t === "op") return editarPartida(fl.p.key);
      if (fl.t === "nodo") return panelPartidas(`${ruta(fl.n)} · ${periodo(h)}`, x => x._k && x._k.includes(fl.n.key) && (!Gs.suc || x.sucursal === Gs.suc) && enRango(x, a, z));
      if (["ing", "egr", "neto", "saldo_fin", "nec"].includes(fl.t)) return panelPartidas(`${fl.nombre} · ${periodo(h)}`, x => (!Gs.suc || x.sucursal === Gs.suc) && enRango(x, a, z) && (fl.t === "ing" ? CONC[x.concepto].signo > 0 : fl.t === "egr" ? CONC[x.concepto].signo < 0 : true));
    });
    tb.addEventListener("dblclick", e => {
      const td = e.target.closest("td.g-nom"); if (!td) return;
      const fl = Gs.filas[+td.parentElement.dataset.r]; if (!fl || fl.t !== "nodo") return;
      const abrirT = !Gs.abF.has(fl.n.key) || ![...Gs.abF].some(k => k !== fl.n.key && k.startsWith(fl.n.key + "|"));
      const rec = n => { abrirT ? Gs.abF.add(n.key) : Gs.abF.delete(n.key); n.hijos.forEach(rec); };
      rec(fl.n); if (!abrirT) Gs.abF.delete(fl.n.key); dibujar();
    });
    dibujar();
  }
  function gCSV() {
    const D = T.D, H = [...Gs.hojas, { i0: 0, i1: D.dias.length - 1, nombre: "Total" }];
    const filas = [["Fila", ...H.map(h => h.depth === 3 ? h.fecha : `${h.nombre} (${D.dias[h.i0].fecha} a ${D.dias[h.i1].fecha})`)]];
    Gs.filas.forEach(fl => {
      if (fl.t === "mas") return;
      const n = fl.t === "nodo" ? "  ".repeat(fl.n.depth) + fl.n.nombre : fl.t === "op" ? "  ".repeat(fl.n.depth + 1) + `${fl.p.fecha} ${fl.p.contraparte || ""} ${fl.p.detalle || ""}` : fl.nombre;
      filas.push([n, ...H.map(h => conv(valor(fl, h)).toFixed(2).replace(".", ","))]);
    });
    const txt = "﻿" + filas.map(r => r.map(x => `"${String(x).replace(/"/g, '""')}"`).join(";")).join("\r\n");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([txt], { type: "text/csv" }));
    a.download = `flujo_grilla_${D.fecha}${Gs.suc ? "_suc" + Gs.suc : ""}_${T.mon}.csv`; a.click();
  }

  // ---------------------------------------------------------------- reporte para imprimir (pestaña Reporte de la original)
  function porMes() {
    const out = []; T.D.dias.forEach(d => { const k = d.fecha.slice(0, 7); let m = out[out.length - 1];
      if (!m || m.k !== k) { m = { k, nombre: MESES[+k.slice(5) - 1] + " " + k.slice(0, 4), ini: d.saldo_inicial, ing: 0, egr: 0, min: Infinity, nec: 0 }; out.push(m); }
      m.ing += d.ingresos; m.egr += d.egresos; m.fin = d.saldo_final; m.min = Math.min(m.min, d.saldo_final); m.nec = Math.max(m.nec, d.necesidad); });
    return out;
  }
  function reporte() {
    const D = T.D, P = D.posicion, cap = {}; D.capas.forEach(c => cap[c.capa] = (cap[c.capa] || 0) + c.saldo);
    const fila = (a, b) => `<tr><td>${a}</td><td class="n">${b}</td></tr>`;
    const h = `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Tesorería DESAB · ${D.fecha}</title><style>
      body{font:12.5px/1.45 "Segoe UI",system-ui,sans-serif;color:#101828;margin:24px}h1{font-size:18px;margin:0 0 4px}h2{font-size:14px;margin:18px 0 6px}
      table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}td,th{border-bottom:1px solid #e3e6eb;padding:4px 8px;text-align:left}td.n,th.n{text-align:right}th{background:#f6f7f9}.s{color:#475467}</style></head><body>
      <h1>Reporte de tesorería · ${new Date(D.fecha + "T12:00").toLocaleDateString("es-AR", { dateStyle: "full" })}</h1>
      <div class="s">Foto tomada ${esc(String(D.foto.generada).replace("T", " ").slice(0, 16))} · TC ${D.tc} · importes en ${T.mon === "USD" ? "dólares" : "pesos"}${D.demo ? " · DATOS DE DEMOSTRACIÓN" : ""}</div>
      <h2>Posición del día (saldo del mayor)</h2><table>${Object.keys(CAPAS).map(k => fila(CAPAS[k], fm(cap[k] || 0, 2))).join("")}${fila("<b>Posición financiera neta</b>", "<b>" + fm(Object.values(cap).reduce((a, b) => a + b, 0), 2) + "</b>")}</table>
      <h2>Posición ampliada con fecha conocida</h2><table>${[["Disponible (caja y bancos)", P.disponible], ["Cheques y valores a acreditar", P.cheques_cartera], ["Clientes a cobrar", P.cobranza_clientes], ["Granos valorizados", P.granos_valorizados], ["Cheques propios a debitar", P.cheques_propios], ["Proveedores a pagar", P.proveedores], ["Deuda financiera (horizonte)", P.deuda_financiera], ["Posición ampliada", P.neta]].map(x => fila(x[0], fm(x[1], 2))).join("")}</table>
      <h2>Conclusión</h2><p>${D.dias_deficit.length ? `<b>No alcanzan los fondos</b> en ${D.dias_deficit.length} días aun usando la línea de crédito. El primer día es el ${fd(D.dias_deficit[0])}; la necesidad máxima es ${fm(D.necesidad_maxima)}.` : D.dias_bajo_colchon.length ? `Los fondos alcanzan usando la línea de crédito en ${D.dias_bajo_colchon.length} días; la necesidad máxima es ${fm(D.necesidad_maxima)}.` : "Los fondos alcanzan todo el horizonte sin usar la línea de crédito."}
       Saldo mínimo ${fm(D.minimo.saldo_final)} el ${fd(D.minimo.fecha)}; saldo al final del horizonte: ${fm(D.cierre.saldo_final)}. Caja mínima: ${fm(D.parametros.colchon_minimo)}.</p>
      <h2>Flujo por mes</h2><table><tr><th>Mes</th><th class="n">Saldo inicial</th><th class="n">Ingresos</th><th class="n">Egresos</th><th class="n">Saldo final</th><th class="n">Saldo mínimo</th><th class="n">Necesidad máx.</th></tr>
      ${porMes().map(m => `<tr><td>${m.nombre}</td><td class="n">${fm(m.ini)}</td><td class="n">${fm(m.ing)}</td><td class="n">${fm(-m.egr)}</td><td class="n">${fm(m.fin)}</td><td class="n">${fm(m.min)}</td><td class="n">${m.nec > 0 ? fm(m.nec) : "–"}</td></tr>`).join("")}</table>
      <h2>Conciliación</h2><table><tr><th>Rubro</th><th class="n">Contable</th><th class="n">Detalle</th><th class="n">Diferencia</th></tr>${D.conciliacion.rubros.map(r => `<tr><td>${esc(r.rubro)}</td><td class="n">${fm(r.contable, 2)}</td><td class="n">${fm(r.detalle, 2)}</td><td class="n">${fm(r.diferencia, 2)}</td></tr>`).join("")}</table>
      <p class="s">${D.conciliacion.cierra ? "El flujo cierra: saldo inicial más conceptos igual a saldo final." : "ATENCIÓN: el flujo no cierra."}</p><script>print()<\/script></body></html>`;
    const w = window.open("", "_blank"); if (!w) return toast("El navegador bloqueó la ventana del reporte."); w.document.write(h); w.document.close();
  }

  // ================================================================ (c) SUCURSALES
  UI.vista({ id: "teso-sucursales", grupo: "Tesorería", titulo: "Sucursales", icono: "tabla", filtros: FILTROS,
    sub: "Cuánto aporta cada sucursal y cuánto le tiene que financiar la central en su peor día",
    render: async (root) => {
      const D = await datos(); infoFoto(); if (D.vacio) { root.innerHTML = vacio(); return; } avisoRevision(root, D);
      const S = await sucursales(), lista = S.sucursales;
      const suc = lista.filter(s => s.id !== "0"), nec = suc.filter(s => s.necesidad > 0).sort((a, b) => b.necesidad - a.necesidad);
      const totNec = nec.reduce((t, s) => t + s.necesidad, 0), central = lista.find(s => s.id === "0");
      root.insertAdjacentHTML("beforeend", `<div class="aviso info">Las cuentas bancarias, los impuestos, la deuda, los cheques propios y los cobros de corredores son de la <b>administración central</b>. El saldo propio de una sucursal = disponible asignado + su flujo acumulado; si queda negativo, es lo que la central le financia.</div>`);
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Sucursales que necesitan fondos", v: `${nec.length} de ${suc.length}`, s: "en algún día del horizonte" },
        { l: "Financiamiento a sucursales", v: fm(totNec), s: "suma de los peores días de cada una", tono: totNec > 0 ? "av" : "" },
        { l: "La que más necesita", v: nec[0] ? esc(nec[0].nombre) : "–", s: nec[0] ? fm(nec[0].necesidad) + " el " + fd(nec[0].fecha_minimo) : "" },
        { l: "Administración central", v: fm(central ? central.neto : 0), s: "flujo neto del horizonte (bancos, impuestos, deuda)", vc: central && central.neto < 0 ? "neg" : "" },
      ]));
      const fila = el(`<div class="fila f2"></div>`); root.append(fila);
      const orden = suc.slice().sort((a, b) => b.necesidad - a.necesidad || a.neto - b.neto).slice(0, 20);
      const g1 = grafDiv("alto");
      fila.append(card("Financiamiento que necesita cada sucursal", `Peor saldo propio negativo del horizonte y flujo neto (${uni()}). Tocá una barra para abrir su grilla.`, g1));
      const ch1 = G.barras(g1, { cats: orden.map(s => s.nombre), horizontal: true, unidad: "M", series: [{ n: "Necesidad de financiamiento", d: orden.map(s => conv(s.necesidad)), slot: 7 }, { n: "Flujo neto del horizonte", d: orden.map(s => conv(s.neto)), slot: 0 }],
        nota: j => { const s = orden[j]; return s.necesidad > 0 ? `El peor día es el ${fd(s.fecha_minimo)}. Ingresos ${fm(s.ing)}, egresos ${fm(s.egr)}.` : "Se autofinancia en todo el horizonte."; } });
      if (ch1) ch1.on("click", q => irSucursal(orden[q.dataIndex].id));
      // cintas mensuales de la necesidad
      const top = nec.slice(0, 7), resto = nec.slice(7);
      const g2 = grafDiv("alto");
      fila.append(card("Necesidad mensual por sucursal", "Cintas: la mayor necesidad de cada mes (peor saldo propio negativo del mes). Se ve cuánto pesa cada sucursal y cómo cambia su posición mes a mes.", g2));
      if (top.length) {
        const ser = top.map(s => ({ n: s.nombre, d: s.necesidad_mes.map(conv) }));
        if (resto.length) ser.push({ n: `Resto (${resto.length})`, d: S.meses.map((_, j) => conv(resto.reduce((t, s) => t + s.necesidad_mes[j], 0))) });
        G.cintas(g2, { cats: S.meses.map(m => f.mes(m)), unidad: "M", series: ser });
      } else g2.innerHTML = `<div class="vacio">Ninguna sucursal necesita financiamiento en el horizonte.</div>`;
      // saldo propio acumulado
      const g3 = grafDiv("alto"), ver = nec.length ? nec.slice(0, 8) : suc.slice(0, 8);
      root.append(card("Saldo propio acumulado", "Disponible asignado + flujo acumulado de cada sucursal, día a día (las 8 que más necesitan).", g3));
      G.lineas(g3, { x: S.fechas, xFmt: fdc, xTip: fd, unidad: "M", cero: true, series: ver.map(s => ({ n: s.nombre, d: s.serie.map(conv) })) });
      // tabla
      const netoTot = lista.reduce((t, s) => t + s.neto, 0);
      const filas = lista.map(s => ({ ...s, pct: netoTot ? s.neto / netoTot : 0 }));
      filas.push({ nombre: "Consolidado", ing: lista.reduce((t, s) => t + s.ing, 0), egr: lista.reduce((t, s) => t + s.egr, 0), neto: netoTot, pct: 1, S0: lista.reduce((t, s) => t + s.S0, 0), _tot: true });
      root.append(card("Aporte y financiamiento de cada sucursal", "Tocá una fila para abrir la grilla de la sucursal.",
        tabla([{ t: "Sucursal", k: "nombre" }, { t: "Ingresos", k: "ing", fmt: v => fm(v) }, { t: "Egresos", k: "egr", fmt: v => fm(v), signo: true }, { t: "Flujo neto", k: "neto", fmt: v => fm(v), signo: true },
          { t: "% del neto", k: "pct", fmt: v => f.P(v, 0) }, { t: "Disponible asignado", k: "S0", fmt: v => fm(v) }, { t: "Saldo propio mínimo", k: "minimo", fmt: v => v == null ? "" : fm(v), signo: true },
          { t: "Día", k: "fecha_minimo", fmt: v => v ? fd(v) : "" }, { t: "A financiar", k: "necesidad", fmt: v => v > 0 ? `<b>${fm(v)}</b>` : "–" }], filas, { tot: r => r._tot, clic: r => r.id && irSucursal(r.id), barras: ["necesidad"], alto: 520 })));
    }
  });
  function irSucursal(id) { Gs.suc = id; Gs.abF.clear(); location.hash = "#/teso-proyeccion"; }

  // ================================================================ (d) CONCILIACIÓN
  UI.vista({ id: "teso-conciliacion", grupo: "Tesorería", titulo: "Conciliación", icono: "check", filtros: FILTROS,
    sub: "Saldo del mayor contra el detalle que usa el flujo y cierre del flujo por concepto",
    render: async (root) => {
      const D = await datos(); infoFoto(); if (D.vacio) { root.innerHTML = vacio(); return; } avisoRevision(root, D);
      const C = D.conciliacion, n = e => C.rubros.filter(r => r.estado === e).length;
      root.insertAdjacentHTML("beforeend", `<div class="aviso ${C.cierra ? "info" : "err"}">${C.cierra ? "<b>El flujo cierra</b>" : "<b>El flujo no cierra</b>"}: saldo inicial ${fm(C.cierre.saldo_inicial, 2)} + flujo ${fm(C.cierre.flujo, 2)} = saldo final ${fm(C.cierre.saldo_final, 2)} (diferencia ${fp(C.cierre.diferencia)}).</div>`);
      root.insertAdjacentHTML("beforeend", kpis([{ l: "Rubros que concilian", v: String(n("ok")), tono: "pos" }, { l: "A revisar (hasta 3 %)", v: String(n("revisar")), tono: n("revisar") ? "av" : "" }, { l: "Con diferencia", v: String(n("diferencia")), tono: n("diferencia") ? "neg" : "" }]));
      const est = { ok: ["ok", "concilia"], revisar: ["av", "revisar"], diferencia: ["no", "diferencia"] };
      root.append(card("Saldos contables contra el detalle del flujo", "Contable = saldo del mayor de las cuentas del rubro a la fecha de la foto. Detalle = suma de las partidas abiertas (cheques, cuenta corriente, etc.), sin ponderar. La diferencia es lo que no tiene fecha de cobro o pago. Montos en pesos.",
        tabla([{ t: "Rubro", k: "rubro" }, { t: "Cuentas", k: "cuentas", x: true }, { t: "Contable", k: "contable", fmt: v => fp(v) }, { t: "Detalle del flujo", k: "detalle", fmt: (v, r) => fp(v) + (r.solo_contable ? ' <span class="tpill">sólo mayor</span>' : "") },
          { t: "Diferencia", k: "diferencia", fmt: v => fp(v), signo: true }, { t: "%", k: "pct", fmt: v => f.P(v, 2) }, { t: "Estado", k: "estado", fmt: v => `<span class="chip ${est[v][0]}">${est[v][1]}</span>` }, { t: "Nota", k: "nota", x: true, fmt: v => `<span class="t2">${esc(v || "")}</span>` }],
          C.rubros, {})));
      const filas = [{ n: "Saldo inicial", g: "", v: C.cierre.saldo_inicial, k: null, _t: 1 }, ...D.conceptos.map(c => ({ n: c[1], g: c[3], v: C.cierre.por_concepto[c[0]] || 0, k: c[0], cnt: D.partidas.filter(p => p.concepto === c[0]).length })), { n: "Saldo final", g: "", v: C.cierre.saldo_final, _t: 1 }];
      root.append(card("Cierre del flujo por concepto", `Saldo inicial + suma de conceptos = saldo final del horizonte (${T.mon === "USD" ? "USD" : "pesos"}). Tocá un concepto para ver sus partidas.`,
        tabla([{ t: "Concepto", k: "n" }, { t: "Grupo", k: "g" }, { t: "Total del horizonte", k: "v", fmt: v => fm(v, 2), signo: true }, { t: "Partidas", k: "cnt", fmt: v => v == null ? "" : v.toLocaleString("es-AR") }],
          filas, { tot: r => r._t, clic: r => r.k && panelPartidas(CONC[r.k].n, x => x.concepto === r.k) })));
    }
  });

  // ================================================================ (e) PLANIFICACIÓN
  UI.vista({ id: "teso-planificacion", grupo: "Tesorería", titulo: "Planificación", icono: "tabla", filtros: FILTROS,
    sub: "Partidas, ajustes, reglas recurrentes, parámetros e historial de cambios",
    render: async (root) => {
      const D = await datos(); infoFoto(); if (D.vacio) { root.innerHTML = vacio(); return; } avisoRevision(root, D);
      const cont = el(`<div></div>`);
      root.append(pestanas([["partidas", "Partidas y ajustes"], ["reglas", "Reglas recurrentes"], ["parametros", "Parámetros"], ["historial", "Historial"]], T.planTab || "partidas", v => { T.planTab = v; pintar(); }), cont);
      async function pintar() { cont.innerHTML = ""; const t = T.planTab || "partidas"; if (t === "partidas") planPartidas(cont, D); else if (t === "reglas") planReglas(cont, D); else if (t === "parametros") planParametros(cont, D); else await planHistorial(cont); }
      await pintar();
    }
  });
  function planPartidas(cont, D) {
    const F = T.filtroP || (T.filtroP = { c: "", o: "", d: "", h: "", t: "", s: "" });
    const c = card("Partidas del flujo", "Todas las partidas de la proyección. Tocá una para cambiar fecha, importe o probabilidad, anularla o volverla al dato del sistema. Cada cambio pide un motivo y se conserva al actualizar.", "",
      { acc: D.edita ? `<button class="btn pri chico" data-np>+ Nueva partida</button>` : "" });
    const b = $(".cuerpo", c);
    const bar = el(`<div class="tbar">
      <select class="c" data-f="c"><option value="">Todos los conceptos</option>${D.conceptos.map(x => `<option value="${x[0]}">${esc(x[1])}</option>`).join("")}</select>
      <select class="c" data-f="o"><option value="">Todo origen</option><option value="sistema">Del sistema</option><option value="regla">De reglas</option><option value="manual">Cargadas a mano</option><option value="ajustado">Ajustadas</option><option value="vencida">Vencidas repartidas</option></select>
      <select class="c" data-f="s"><option value="">Todas las sucursales</option>${Object.entries(D.sucursales).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("")}</select>
      <input class="c" data-f="d" type="date" title="Desde"><input class="c" data-f="h" type="date" title="Hasta">
      <input class="c" data-f="t" placeholder="Buscar contraparte, detalle o clave" style="min-width:220px"></div>`);
    const res = el(`<p class="nota t2"></p>`), lugar = el(`<div></div>`);
    b.append(bar, res, lugar); cont.append(c);
    $$("[data-f]", bar).forEach(x => { x.value = F[x.dataset.f]; x.oninput = () => { F[x.dataset.f] = x.value; listar(); }; });
    const np = $("[data-np]", c); if (np) np.onclick = () => nuevaManual();
    function listar() {
      const t = F.t.toLowerCase();
      const ps = D.partidas.filter(p => (!F.c || p.concepto === F.c) && (!F.s || p.sucursal === F.s) && (!F.o || (F.o === "ajustado" ? p.ajustado : F.o === "vencida" ? p._n > 1 && !p.modelo && /vencida/.test(p.reparto || "") : p.origen === F.o)) &&
        (!F.d || p._fechas[p._fechas.length - 1] >= F.d) && (!F.h || p.fecha <= F.h) && (!t || (String(p.contraparte || "") + " " + String(p.detalle || "") + " " + p.key).toLowerCase().includes(t)));
      const tot = ps.reduce((s, p) => s + p._tot, 0);
      res.textContent = `${ps.length.toLocaleString("es-AR")} partidas · neto ponderado ${fm(tot)} · ${D.anuladas.length} anuladas · ${D.fuera_horizonte.toLocaleString("es-AR")} fuera del horizonte`;
      lugar.innerHTML = "";
      const lim = ps.slice(0, 1500);
      lugar.append(tabla([{ t: "Fecha", k: "fecha", fmt: (v, p) => fd(v) + (p._n > 1 ? ` <span class="tpill">${p._n} cuotas</span>` : "") }, { t: "Concepto", k: "concepto", fmt: v => esc(CONC[v].n) }, { t: "Contraparte", k: "contraparte", fmt: v => esc(String(v || "").slice(0, 40)) },
        { t: "Detalle", k: "detalle", x: true, fmt: v => esc(v || "") }, { t: "Sucursal", k: "sucursal", fmt: v => esc(nomSuc(v)) }, { t: "Importe", k: "importe", fmt: v => fm(v, 2), signo: true }, { t: "Prob.", k: "prob", fmt: v => Math.round(v * 100) + " %" },
        { t: "Ponderado total", k: "_tot", fmt: v => fm(v, 2), signo: true }, { t: "Cuenta", k: "cuenta" }, { t: "Origen", k: "origen", fmt: (v, p) => esc(v) + (p.ajustado ? ` <span class="tpill" title="${esc(p.ajuste?.motivo || "")}">✎ ajustada</span>` : "") }],
        lim, { clic: p => editarPartida(p.key), alto: 620 }));
      if (ps.length > lim.length) lugar.append(el(`<p class="mut">Se muestran 1.500 de ${ps.length.toLocaleString("es-AR")}; filtrá para ver el resto.</p>`));
    }
    listar();
    if (D.anuladas.length) cont.append(card("Partidas anuladas", "No suman al flujo. Tocá una para ver el motivo o volverla al dato del sistema (desde su historial).",
      tabla([{ t: "Fecha", k: "fecha", fmt: v => fd(v) }, { t: "Concepto", k: "concepto", fmt: v => esc(CONC[v].n) }, { t: "Contraparte", k: "contraparte" }, { t: "Importe", k: "importe", fmt: v => fm(v, 2), signo: true }, { t: "Motivo", k: "ajuste", x: true, fmt: v => esc((v && v.motivo) || "") + (v && v.usuario ? ` <span class="mut">(${esc(v.usuario)})</span>` : "") }],
        D.anuladas, { alto: 300, clic: p => quitarAnulacion(p) })));
  }
  async function quitarAnulacion(p) {
    if (!T.D.edita) return;
    if (!confirm("¿Volver esta partida al dato del sistema? Deja de estar anulada.")) return;
    try { await post("/api/tesoreria/ajuste", { key: p.key.split("#")[0], quitar: true, motivo: "se vuelve a considerar" }); toast("Volvió al dato del sistema"); await recargar(); } catch (e) { toast("Error: " + e.message, 7000); }
  }
  function planReglas(cont, D) {
    const tipoTxt = r => ({ mensual: r.dia_habil ? `mensual, ${r.dia_habil}.º día hábil` : `mensual, día ${r.dia}`, quincenal: `quincenal desde el día ${r.dia}`, semanal: `semanal (${["lun", "mar", "mié", "jue", "vie", "sáb", "dom"][r.dia_semana || 0]})`, diaria: "cada día hábil", unica: "única " + (r.fecha || "") }[r.tipo] || r.tipo) + (r.meses ? ` (meses ${r.meses.join(",")})` : "");
    const c = card("Reglas recurrentes", "Sueldos, impuestos, gastos y ventas de contado que no están en la base con fecha. Arrancan del promedio contable de los últimos 3 meses cerrados y se reparten entre sucursales.",
      tabla([{ t: "Regla", k: "nombre", x: true, fmt: (v, r) => `<span style="${r.activo === false ? "opacity:.5" : ""}">${esc(v)}</span>` }, { t: "Concepto", k: "concepto", fmt: v => esc(CONC[v]?.n || v) }, { t: "Frecuencia", k: "tipo", fmt: (v, r) => tipoTxt(r) },
        { t: "Importe por vez", k: "importe", fmt: v => fm(v) }, { t: "Prob.", k: "prob", fmt: v => Math.round((v ?? 1) * 100) + " %" }, { t: "Sucursales", k: "reparto", fmt: v => v ? Object.keys(v).length : 1 }, { t: "Base", k: "base", x: true, fmt: v => `<span class="mut">${esc(v || "")}</span>` }],
        D.reglas.slice().sort((a, b) => (a.concepto || "").localeCompare(b.concepto || "") || (b.importe || 0) - (a.importe || 0)), { clic: r => editarRegla(r.id), alto: 640 }),
      { acc: D.edita ? `<button class="btn pri chico" data-nr>+ Regla</button>` : "" });
    cont.append(c); const b = $("[data-nr]", c); if (b) b.onclick = () => editarRegla();
  }
  function editarRegla(id) {
    const D = T.D, r = D.reglas.find(x => x.id === id) || { concepto: "gastos_operativos", tipo: "mensual", dia: 10, prob: 1, activo: true, nombre: "" };
    const b = el(`<div class="tform">
      <label>Nombre<input id="r-n" value="${esc(r.nombre)}"></label>
      <label>Concepto<select id="r-c">${D.conceptos.map(c => `<option value="${c[0]}" ${c[0] === r.concepto ? "selected" : ""}>${esc(c[1])}</option>`).join("")}</select></label>
      <label>Frecuencia<select id="r-t">${["mensual", "quincenal", "semanal", "diaria", "unica"].map(t => `<option ${t === r.tipo ? "selected" : ""}>${t}</option>`).join("")}</select></label>
      <label>Día del mes<input id="r-d" type="number" value="${r.dia ?? ""}"></label>
      <label>o n.º de día hábil<input id="r-dh" type="number" value="${r.dia_habil ?? ""}"></label>
      <label>Día de la semana (0=lunes)<input id="r-ds" type="number" value="${r.dia_semana ?? ""}"></label>
      <label>Fecha (si es única)<input id="r-f" type="date" value="${r.fecha || ""}"></label>
      <label>Sólo estos meses (ej. 6,12)<input id="r-m" value="${(r.meses || []).join(",")}"></label>
      <label>Importe por vez ($)<input id="r-i" type="number" value="${r.importe ?? ""}"></label>
      <label>Probabilidad<input id="r-p" type="number" step="0.05" value="${r.prob ?? 1}"></label>
      <label>Desde<input id="r-de" type="date" value="${r.desde || ""}"></label><label>Hasta<input id="r-ha" type="date" value="${r.hasta || ""}"></label>
      <label>Cuenta contable<input id="r-cta" value="${esc(r.cuenta || "")}"></label>
      <label>Activa<select id="r-a"><option value="1">sí</option><option value="0" ${r.activo === false ? "selected" : ""}>no</option></select></label>
      ${r.reparto ? `<label class="ancho">Reparto por sucursal<span class="mut">${Object.entries(r.reparto).map(([k, v]) => `${esc(nomSuc(k))} ${f.P(v, 0)}`).join(" · ")}</span></label>` : ""}
      <label class="ancho">Motivo<input id="r-mot"></label></div>`);
    if (!D.edita) $$("input,select", b).forEach(x => x.disabled = true);
    abrir(id ? "Editar regla" : "Nueva regla", b, D.edita ? (id ? `<button class="btn" data-a="b">Borrar</button>` : "") + `<button class="btn pri" data-a="g">Guardar</button>` : "");
    $$(".ft [data-a]", dlg).forEach(x => x.onclick = async () => {
      try {
        if (x.dataset.a === "b") { if (!confirm("¿Borrar la regla?")) return; await post("/api/tesoreria/regla", { id, borrar: true, motivo: $("#r-mot").value }); }
        else {
          const n = v => v === "" ? null : Number(v);
          await post("/api/tesoreria/regla", { ...(D.reglas.find(z => z.id === id) || {}), id: id || undefined, nombre: $("#r-n").value, concepto: $("#r-c").value, tipo: $("#r-t").value, dia: n($("#r-d").value), dia_habil: n($("#r-dh").value),
            dia_semana: n($("#r-ds").value), fecha: $("#r-f").value || null, meses: $("#r-m").value ? $("#r-m").value.split(",").map(Number) : null, importe: n($("#r-i").value), prob: n($("#r-p").value) ?? 1,
            desde: $("#r-de").value || null, hasta: $("#r-ha").value || null, cuenta: $("#r-cta").value, activo: $("#r-a").value === "1", motivo: $("#r-mot").value });
        }
        dlg.close(); toast("Regla guardada"); await recargar();
      } catch (e) { toast("Error: " + e.message, 7000); }
    });
  }
  function planParametros(cont, D) {
    const P = D.parametros_todos;
    const campos = [["colchon_minimo", "Colchón mínimo de caja en pesos (0 = usar la caja mínima en USD)"], ["colchon_minimo_usd", "Caja mínima en USD (plataforma: 2.950.000)"], ["linea_credito", "Línea de crédito disponible ($)"],
      ["tc", "TC de respaldo ($/USD, si la base no trae)"], ["horizonte_meses", "Horizonte de la proyección (meses)"], ["atraso_clientes_dias", "Atraso habitual de clientes (días)"], ["dias_clearing", "Días de acreditación de cheques"],
      ["prob_cheques", "Probabilidad de cobro de cheques (0-1)"], ["prob_clientes", "Probabilidad de cobro de clientes (0-1)"], ["prob_corredores", "Probabilidad de cobro de corredores (0-1)"]];
    let h = campos.map(c => `<label>${c[1]}<input data-p="${c[0]}" type="number" step="any" value="${P[c[0]] ?? ""}"></label>`).join("");
    h += `<label>Fuente de deuda de clientes<select id="p-fcli"><option value="ctacte" ${P.fuente_clientes === "ctacte" ? "selected" : ""}>Cuenta corriente (ctacte)</option><option value="aplicaciones" ${P.fuente_clientes === "aplicaciones" ? "selected" : ""}>Facturas menos cobros aplicados (USD)</option></select></label>`;
    h += `<label>Inversiones líquidas en el disponible<select id="p-inv"><option value="1">sí (FCI, comitentes, plazos fijos)</option><option value="0" ${P.incluir_inversiones ? "" : "selected"}>no</option></select></label>`;
    h += `<label>Sentido de contratos de granos por TipoOperacion<input id="p-gop" value='${esc(JSON.stringify(P.granos_signo_operacion))}' title="1 suma toneladas, -1 resta"></label>`;
    const precios = { ...Object.fromEntries(D.granos.granos.filter(g => g !== "Certificados CER").map(g => [g, 0])), ...P.precios_granos_usd_tn };
    h += Object.entries(precios).map(([g, v]) => `<label>Precio ${esc(g)} (USD/tn)<input data-gr="${esc(g)}" type="number" value="${v}"></label>`).join("");
    h += Object.entries(P.recupero_vencidos).map(([k, v]) => `<label>Vencidas de ${esc(CONC[k]?.n || k)}: % que entra / días<span style="display:flex;gap:6px"><input data-rp="${k}" type="number" step="0.05" value="${v[0]}" style="width:50%"><input data-rd="${k}" type="number" value="${v[1]}" style="width:50%"></span></label>`).join("");
    h += `<label class="ancho">Feriados (AAAA-MM-DD, separados por coma)<textarea id="p-fer" rows="3">${esc((P.feriados || []).join(", "))}</textarea></label>`;
    const form = el(`<div><div class="tform">${h}</div><div class="tbar" style="margin-top:12px"><input class="c" id="par-mot" placeholder="Motivo del cambio" style="flex:1"><button class="btn pri" id="par-ok">Guardar parámetros</button></div>
      <p class="nota t2">La fuente de clientes, las inversiones y el sentido de los contratos se aplican en el próximo «Actualizar»; lo demás, al guardar. Caja mínima vigente: ${fm(D.parametros.colchon_minimo)} (${esc(D.parametros.colchon_fuente || "")}).</p></div>`);
    if (!D.edita) { $$("input,select,textarea,button", form).forEach(x => x.disabled = true); }
    cont.append(card("Parámetros", "Cada cambio queda en el historial con usuario y motivo.", form));
    $("#par-ok", form).onclick = async () => {
      const b = { _motivo: $("#par-mot", form).value };
      $$("[data-p]", form).forEach(e => { if (e.value !== "") b[e.dataset.p] = parseFloat(e.value); });
      if (b.horizonte_meses != null) b.horizonte_meses = Math.max(1, Math.round(b.horizonte_meses));
      b.fuente_clientes = $("#p-fcli", form).value; b.incluir_inversiones = $("#p-inv", form).value === "1";
      try { b.granos_signo_operacion = JSON.parse($("#p-gop", form).value); } catch (e) { return toast('El sentido de contratos tiene que ser JSON, ej. {"1":1,"2":-1}'); }
      b.precios_granos_usd_tn = { ...P.precios_granos_usd_tn }; $$("[data-gr]", form).forEach(e => b.precios_granos_usd_tn[e.dataset.gr] = parseFloat(e.value));
      b.recupero_vencidos = {}; $$("[data-rp]", form).forEach(e => b.recupero_vencidos[e.dataset.rp] = [parseFloat(e.value), parseInt($(`[data-rd="${e.dataset.rp}"]`, form).value)]);
      b.feriados = $("#p-fer", form).value.split(/[,\s]+/).filter(x => /^\d{4}-\d\d-\d\d$/.test(x));
      try { const r = await post("/api/tesoreria/parametros", b); toast(r.cambios ? `Parámetros guardados (${r.cambios} cambios)` : "No había cambios"); await recargar(); } catch (e) { toast("Error: " + e.message, 7000); }
    };
  }
  async function planHistorial(cont) {
    const [H, E] = await Promise.all([api("/api/tesoreria/historial?n=800"), api("/api/tesoreria/estado")]);
    const c = card("Cambios registrados", "Quién cambió qué, cuándo, con valor anterior, valor nuevo y motivo. También queda en el historial común de la plataforma.", "");
    const inp = el(`<input class="c" placeholder="Filtrar" style="min-width:240px;margin-bottom:10px">`), lugar = el(`<div></div>`);
    $(".cuerpo", c).append(inp, lugar); cont.append(c);
    const pintar = () => { const t = inp.value.toLowerCase(); lugar.innerHTML = "";
      lugar.append(tabla([{ t: "Cuándo", k: "t", fmt: v => esc(v.replace("T", " ").slice(0, 16)) }, { t: "Quién", k: "usuario" }, { t: "Tipo", k: "tipo" }, { t: "Partida / clave", k: "clave", fmt: v => esc(String(v || "").slice(0, 50)) }, { t: "Cambio", k: "despues", x: true, fmt: (v, h) => resumenCambio(h) }, { t: "Motivo", k: "motivo", x: true, fmt: v => esc(v || "") }],
        H.historial.filter(h => !t || JSON.stringify(h).toLowerCase().includes(t)), { alto: 640 })); };
    inp.oninput = pintar; pintar();
    const mg = (E.migraciones || []);
    cont.append(card("Datos traídos de la app de flujo de fondos", "Al instalar el módulo se copió una sola vez lo guardado en el SQLite de la app anterior (puerto 8780).",
      mg.length ? tabla([{ t: "Archivo", k: "origen", x: true }, { t: "Cuándo", k: "t", fmt: v => esc(String(v).replace("T", " ")) }, { t: "Filas copiadas", k: "filas", x: true, fmt: v => esc(Object.entries(v || {}).map(([k, n]) => `${k} ${n}`).join(" · ")) }], mg, {}) : `<p class="mut">No se encontró el SQLite de la app anterior.</p>`));
  }

  // ================================================================ (f) PROYECTADO VS REAL (composición y evolución)
  UI.vista({ id: "teso-real", grupo: "Tesorería", titulo: "Proyectado vs real", icono: "grafico", filtros: FILTROS,
    sub: "Composición del flujo por rubro y evolución de cada proyección contra el disponible real",
    render: async (root) => {
      const D = await datos(); infoFoto(); if (D.vacio) { root.innerHTML = vacio(); return; } avisoRevision(root, D);
      const cont = el(`<div></div>`);
      root.append(pestanas([["evolucion", "Evolución de la proyección"], ["composicion", "Composición por rubro"], ["dispersion", "Dispersión de partidas"]], T.realTab || "evolucion", v => { T.realTab = v; pintar(); }), cont);
      async function pintar() { cont.innerHTML = ""; const t = T.realTab || "evolucion"; if (t === "evolucion") await realEvolucion(cont, D); else if (t === "composicion") realComposicion(cont, D); else realDispersion(cont, D); }
      await pintar();
    }
  });
  async function realEvolucion(cont, D) {
    const V = await api("/api/tesoreria/versiones");
    const fechas = [...new Set(V.versiones.flatMap(v => v.dias.map(d => d.fecha)).concat(Object.keys(V.reales)))].sort();
    const cv = (x, t) => x == null ? null : (T.mon === "USD" ? x / (t || D.tc) : x);
    const series = V.versiones.slice(0, 6).map((v, i) => { const m = {}; v.dias.forEach(d => m[d.fecha] = d.saldo_final); return { n: "Proyección del " + fdc(v.fecha), d: fechas.map(x => cv(m[x], v.tc)), slot: i === 0 ? 0 : [6, 2, 1, 4, 3][i - 1] }; });
    series.push({ n: "Real (disponible de cada mañana)", d: fechas.map(x => cv(V.reales[x], V.tcs && V.tcs[x])), slot: 7 });
    const reales = Object.keys(V.reales).length;
    cont.insertAdjacentHTML("beforeend", `<div class="aviso info">${reales < 2 ? `Hay ${reales} foto guardada. La comparación se arma sola: cada «Actualizar» guarda la proyección del día y el disponible real de esa mañana.` : `${reales} fotos guardadas: la línea de cada proyección muestra lo que se esperaba; los puntos reales, lo que pasó.`}</div>`);
    const g = grafDiv("alto");
    cont.append(card("Evolución de la proyección", `Saldo proyectado por cada foto guardada (las 6 últimas) y saldo real de cada mañana; ${uni()}${T.mon === "USD" ? ", cada foto a su TC" : ""}.`, g));
    G.lineas(g, { x: fechas, xFmt: fdc, xTip: fd, unidad: "M", series });
    // error de cada proyección contra lo real
    const filas = V.versiones.map(v => { const m = {}; v.dias.forEach(d => m[d.fecha] = d.saldo_final); const pares = Object.keys(V.reales).filter(x => x > v.fecha && m[x] != null);
      const err = pares.map(x => V.reales[x] - m[x]); return { fecha: v.fecha, n: pares.length, medio: err.length ? err.reduce((a, b) => a + b, 0) / err.length : null, ultimo: err.length ? err[err.length - 1] : null, nec: v.necesidad_maxima, ini: v.saldo_inicial }; });
    cont.append(card("Proyecciones guardadas", "Error = real − proyectado en los días ya ocurridos (positivo: hubo más caja que la prevista).",
      tabla([{ t: "Foto", k: "fecha", fmt: v => fd(v) }, { t: "Disponible ese día", k: "ini", fmt: v => fm(v) }, { t: "Necesidad máxima proyectada", k: "nec", fmt: v => fm(v) }, { t: "Días comparables", k: "n" }, { t: "Error medio", k: "medio", fmt: v => v == null ? "–" : fm(v), signo: true }, { t: "Error del último día", k: "ultimo", fmt: v => v == null ? "–" : fm(v), signo: true }], filas, {})));
  }
  function realComposicion(cont, D) {
    const S = D.semanas, cats = S.map(s => "S" + s.semana + " · " + fdc(s.desde));
    const val = (s, r, sg) => r.conc.reduce((t, c) => { const v = s.conceptos[c] || 0; return t + ((sg > 0 && v > 0) || (sg < 0 && v < 0) ? v : 0); }, 0);
    const series = [];
    RUBROS.forEach(r => [1, -1].forEach(sg => { const d = S.map(s => conv(val(s, r, sg))); if (d.some(v => Math.abs(v) > 0)) series.push({ n: r.n + (sg > 0 ? " (entra)" : " (sale)"), d, slot: r.s }); }));
    const g = grafDiv("alto");
    cont.append(card("Ingresos y egresos por semana", `Barras apiladas por rubro: arriba lo que entra, abajo lo que sale; la línea es el saldo final de la semana (${uni()}). Tocá una barra para ver sus partidas.`, g));
    const ch = G.barras(g, { cats, apilado: true, unidad: "M", series, ref: { n: "Saldo final", d: S.map(s => conv(s.saldo_final)) }, nota: j => `Semana ${S[j].semana}: ${fd(S[j].desde)} a ${fd(S[j].hasta)} · saldo mínimo diario ${fm(S[j].saldo_minimo)}`, extra: { xAxis: { axisLabel: { rotate: 35 } } } });
    if (ch) ch.on("click", q => { const s = S[q.dataIndex], r = RUBROS.find(x => String(q.seriesName).startsWith(x.n)); panelPartidas(`${r ? r.n : "Todo"} · semana ${s.semana}`, x => enRango(x, s.desde, s.hasta) && (!r || r.conc.includes(x.concepto))); });
    const g2 = grafDiv("alto");
    cont.append(card("Peso de cada rubro, semana a semana", "Cintas: movimiento bruto (entradas más salidas) de cada rubro; se ordenan de mayor a menor en cada semana.", g2));
    G.cintas(g2, { cats: S.map(s => "S" + s.semana), unidad: "M", series: RUBROS.map(r => ({ n: r.n, d: S.map(s => conv(r.conc.reduce((t, c) => t + Math.abs(s.conceptos[c] || 0), 0))) })).filter(s => s.d.some(v => v > 0)) });
  }
  function realDispersion(cont, D) {
    const hoy = new Date(D.fecha + "T12:00");
    const ps = D.partidas.filter(p => Math.abs(p._tot) > 0).sort((a, b) => Math.abs(b._tot) - Math.abs(a._tot)).slice(0, 3000);
    const g = grafDiv("alto");
    cont.append(card("Dispersión de partidas", `Cada punto es una partida: fecha contra importe ponderado (${uni()}); el tamaño es la probabilidad. Las ${ps.length.toLocaleString("es-AR")} mayores de ${D.partidas.length.toLocaleString("es-AR")}. Tocá un punto para editarla.`, g));
    const o = baseOp();
    o.legend.data = RUBROS.map(r => r.n);
    o.grid = { ...o.grid, top: 44 };
    o.tooltip.trigger = "item";
    o.tooltip.formatter = q => { const x = PART[q.data.key]; if (!x) return ""; return `<b>${esc(x.contraparte || x.detalle)}</b><br>${esc(CONC[x.concepto].n)} · ${esc(nomSuc(x.sucursal))}<br>${fd(x.fecha)}${x._n > 1 ? ` · ${x._n} cuotas` : ""}<br>Importe ponderado <b>${fm(x._tot)}</b> · prob. ${Math.round(x.prob * 100)} %<br>${esc(x.detalle || "")}${x.ajustado ? "<br><i>Ajustada por " + esc(x.ajuste?.usuario || "") + "</i>" : ""}<br><i>Tocá para editar</i>`; };
    o.xAxis = { ...o.xAxis, type: "value", name: "días desde la foto", nameLocation: "middle", nameGap: 24, nameTextStyle: { color: col("--text-2") }, splitLine: { show: false } };
    o.yAxis = { ...o.yAxis, type: "value" };
    o.dataZoom = [{ type: "inside", xAxisIndex: 0 }, { type: "inside", yAxisIndex: 0 }];
    o.series = RUBROS.map(r => ({ name: r.n, type: "scatter", large: false, data: ps.filter(p => r.conc.includes(p.concepto)).map(p => ({ value: [Math.round((new Date(p.fecha + "T12:00") - hoy) / 864e5), conv(p._tot) / 1e6], key: p.key, symbolSize: Math.max(6, 4 + 10 * p.prob) })),
      itemStyle: { color: serie(r.s), borderColor: col("--surface"), borderWidth: 1, opacity: .8 } }));
    const ch = UI.montar(g, o); if (ch) ch.on("click", q => q.data && q.data.key && editarPartida(q.data.key));
  }
})();
