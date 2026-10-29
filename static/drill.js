/* Explorador de composición: de cualquier monto a las operaciones que lo forman, sin salir de la pantalla.
   Nivel 1 grupos de centros de costo → 2 sucursal, negocio o área → 3 cuenta (o rubro) → 4 operaciones (tabla) → 5 ficha.
   Cada barra lleva el monto y el % de la venta del mismo período. Se usa dentro de una tarjeta (UI.drill.panel) o en una
   ventana encima de la pantalla (UI.drill.abrir). UI.drill.desdePaso(nombre) traduce un escalón de cascada a su apertura. */
"use strict";
(function () {
  const { api, el, f, esc, col, tabla, seg, toast } = UI;
  const css = `
  .dr-velo{position:fixed;inset:0;background:rgba(15,18,25,.38);backdrop-filter:blur(2px);z-index:80;display:flex;align-items:flex-start;justify-content:center;padding:3vh 2vw;overflow:auto}
  .dr-ventana{background:var(--surface);border:1px solid var(--line);border-radius:16px;box-shadow:0 24px 64px rgba(15,18,25,.25);width:min(1440px,96vw);min-height:60vh;padding:18px 22px 22px;position:relative}
  .dr-ventana.ficha{width:min(1180px,94vw);z-index:90}
  .dr-cerrar{position:absolute;top:12px;right:14px;border:0;background:var(--surface-3);border-radius:8px;width:32px;height:32px;cursor:pointer;font-size:16px;color:var(--text-2)}
  .dr-migas{display:flex;flex-wrap:wrap;gap:4px;align-items:center;font-size:12.5px;color:var(--muted);margin:0 40px 8px 0}
  .dr-migas a{color:var(--accent-2);cursor:pointer;text-decoration:none}.dr-migas a:hover{text-decoration:underline}
  .dr-cab{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end;justify-content:space-between;margin-bottom:10px}
  .dr-cab h3{margin:0;font-size:17px;font-weight:650;letter-spacing:-.015em}
  .dr-res{display:flex;gap:18px;flex-wrap:wrap;font-size:12.5px;color:var(--text-2)}.dr-res b{color:var(--text);font-size:15px;font-weight:650}
  .dr-graf{height:360px}
  .dr-campos{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px 18px;margin:8px 0 14px}
  .dr-campos div{border-bottom:1px solid var(--line);padding:4px 0}.dr-campos span{display:block;font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
  .dr-busca{min-width:260px}
  .dr-ayuda{font-size:12px;color:var(--muted);margin:6px 0 0}`;
  document.head.append(el(`<style>${css}</style>`));

  const ESTRUCTURA = "estructura";
  const NOM_FUENTE = { real: "Real", ppto: "Presupuesto", var: "Real − presupuesto" };
  const etqMonto = (v, pct) => `${f.usd(v)}${pct == null ? "" : " · " + f.P(Math.abs(pct), 1)}`;

  // ---------------------------------------------------------------- explorador (sirve en tarjeta y en ventana)
  function explorador(cont, spec) {
    const pila = [{ ...spec, nivel: spec.entidad ? "clave" : spec.gcc ? "entidad" : spec.por === "grupo" ? "grupo" : "gcc" }];
    const q = o => Object.entries({ grupos: Array.isArray(o.grupos) ? o.grupos.join("|") : (o.grupos || ESTRUCTURA), fuente: o.fuente, version: o.version || UI.ctx.version, desde: o.desde, hasta: o.hasta, gcc: o.gcc, entidad: o.entidad, cuenta: o.cuenta, rubro: o.rubro, por: o.nivel === "grupo" ? "grupo" : null })
      .filter(([, v]) => v != null && v !== "").map(([k, v]) => k + "=" + encodeURIComponent(v)).join("&");
    async function pintar() {
      const s = pila[pila.length - 1];
      cont.innerHTML = '<div class="cargando">Abriendo…</div>';
      const migas = pila.map((p, i) => i < pila.length - 1 ? `<a data-i="${i}">${esc(p._titulo || "Todos los centros de costo")}</a>` : `<b>${esc(p._titulo || "Todos los centros de costo")}</b>`).join(" › ");
      const fuenteSeg = seg([["real", "Real"], ["ppto", "Presupuesto"], ["var", "Real − presupuesto"]], s.fuente, v => { pila.forEach(p => p.fuente = v); pintar(); });
      const cab = el(`<div><div class="dr-migas">${migas}</div><div class="dr-cab"><div><h3></h3><div class="dr-res"></div></div><div class="dr-acc" style="display:flex;gap:8px;align-items:center"></div></div></div>`);
      cab.querySelector(".dr-acc").append(fuenteSeg);
      cab.querySelectorAll(".dr-migas a").forEach(a => a.onclick = () => { pila.length = +a.dataset.i + 1; pintar(); });
      const per = `${f.mes(s.desde)}${s.hasta !== s.desde ? " a " + f.mes(s.hasta) : ""}`;
      try {
        if (s.nivel === "operaciones") {
          const r = await api("/api/drill/operaciones?" + q(s));
          cont.innerHTML = ""; cont.append(cab);
          cab.querySelector("h3").textContent = s._titulo;
          cab.querySelector(".dr-res").innerHTML = `<span>${NOM_FUENTE[s.fuente]} · ${per}</span><span>Total <b>${f.usd(r.total)}</b></span><span>${r.n} ${r.tipo === "facturas" ? "facturas" : r.tipo === "presupuesto" ? "líneas del presupuesto" : "renglones contables"}${r.limite ? " (los 1.500 más grandes)" : ""}</span>`;
          if (r.aviso) { cont.append(el(`<div class="aviso info">${esc(r.aviso)}</div>`)); return; }
          tablaOperaciones(cont, r, s);
          return;
        }
        const r = await api("/api/drill/nivel?" + q(s));
        cont.innerHTML = ""; cont.append(cab);
        cab.querySelector("h3").textContent = r.titulo;
        cab.querySelector(".dr-res").innerHTML = `<span>${NOM_FUENTE[r.fuente]} · ${per}</span><span>Total <b>${f.usd(r.total)}</b></span><span>${f.P(Math.abs(r.pct_total || 0))} de la venta (${f.usd(r.venta)})</span>${r.venta_entidad ? `<span>venta de la entidad ${f.usd(r.venta_entidad)}</span>` : ""}`;
        const g = el('<div class="dr-graf"></div>'); cont.append(g);
        const pasos = r.items.map(x => ({ n: x.n, v: x.v, pct: x.pct, partes: x.partes, nota: (x.pct_entidad != null ? `${f.P(Math.abs(x.pct_entidad))} de la venta de la entidad · ` : "") + "Tocá la barra para abrirla" }));
        pasos.push({ n: "Total", v: r.total, total: true, pct: r.pct_total });
        const abrir = i => { const x = r.items[i]; if (!x) return;
          const nx = { ...s, _titulo: x.n };
          if (s.nivel === "grupo") Object.assign(nx, { nivel: "gcc", grupos: [x.clave], _titulo: x.n + " por centro de costo" });
          else if (x.abre === "entidad") Object.assign(nx, { nivel: "entidad", gcc: x.clave });
          else if (x.abre === "clave") Object.assign(nx, { nivel: "clave", entidad: x.clave });
          else Object.assign(nx, { nivel: "operaciones", cuenta: x.cuenta || null, rubro: x.cuenta ? null : (x.rubro || x.n) });
          pila.push(nx); pintar(); };
        // pocos conceptos: cascada (se ve cómo se llega al total); muchos: barras horizontales ordenadas, con el nombre completo y sin superponerse
        if (s.nivel === "grupo" || pasos.length <= 8) {
          if (s.nivel === "grupo") { const ven = r.items.find(x => x.n === "Ventas"); if (ven) ven.nota = "La venta del período: el punto de partida"; }
          G.cascada(g, pasos.map(p => ({ ...p, n: p.n.length > 22 ? p.n.slice(0, 21) + "…" : p.n, nombre: p.n })), { unidad: "M", etiqueta: p => etqMonto(p.v, p.pct), alClic: i => abrir(i),
            extra: { xAxis: { axisLabel: { rotate: pasos.length > 6 ? 24 : 0, width: 130, overflow: "truncate", fontSize: 11 } }, grid: { bottom: 14 } } });
        } else {
          const it = r.items.slice().sort((a, b) => a.v - b.v);
          g.style.height = Math.min(900, 46 + it.length * 26) + "px";
          G.barras(g, { cats: it.map(x => x.n.length > 46 ? x.n.slice(0, 45) + "…" : x.n), horizontal: true, unidad: "M", alClic: j => abrir(r.items.indexOf(it[j])),
            series: [{ n: NOM_FUENTE[s.fuente], d: it.map(x => x.v), colores: it.map(x => x.v >= 0 ? col("--s3") : col("--s8")), partes: it.map(x => (x.partes || []).map(p => ({ n: p.n, v: p.v })).sort((a, b) => Math.abs(b.v) - Math.abs(a.v))) }],
            nota: j => `${it[j].n}: ${f.usd(it[j].v)} · ${f.P(Math.abs(it[j].pct || 0), 2)} de la venta. Tocá la barra para abrirla.`,
            extra: { series: [{ label: { show: true, position: "right", fontSize: 11, color: col("--text-2"), formatter: q => etqMonto(q.value, it[q.dataIndex].pct) } }], grid: { right: 110 } } });
        }
        cont.append(tabla([{ t: "Concepto", k: "n", x: 1 }, { t: "Monto", k: "v", fmt: f.usd, signo: 1 }, { t: "% de la venta", k: "pct", fmt: v => v == null ? "–" : f.P(Math.abs(v), 2) }, ...(r.venta_entidad ? [{ t: "% venta entidad", k: "pct_entidad", fmt: v => v == null ? "–" : f.P(Math.abs(v), 1) }] : []), { t: "Se compone de", k: "partes", x: 1, fmt: v => (v || []).sort((a, b) => Math.abs(b.v) - Math.abs(a.v)).slice(0, 3).map(p => `${esc(p.n)} ${f.usd(p.v)}`).join(" · ") }],
          r.items, { clic: (x) => abrir(r.items.indexOf(x)), barras: ["v"] }));
        cont.append(el(`<p class="dr-ayuda">Tocá una barra o una fila para abrirla. ${r.siguiente === "operaciones" ? (s.fuente === "ppto" ? "En el presupuesto el último nivel muestra de dónde sale cada línea (fórmula y supuesto)." : "El próximo nivel son las operaciones, leídas de la base en el momento.") : ""}</p>`));
      } catch (e) { cont.innerHTML = ""; cont.append(cab); cont.append(el(`<div class="aviso err">${esc(e.message)}</div>`)); }
    }
    pila[0]._titulo = spec.titulo || (spec.entidad ? spec.entidad : spec.gcc || "Todos los centros de costo");
    pintar();
    return { volver: () => { if (pila.length > 1) { pila.pop(); pintar(); } } };
  }

  // ---------------------------------------------------------------- operaciones
  function tablaOperaciones(cont, r, s) {
    let cols;
    if (r.tipo === "facturas") cols = [{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Comprobante", k: "comprobante" }, { t: "Cliente", k: "cliente", x: 1 }, { t: "Vendedor", k: "vendedor" }, { t: "Condición", k: "condicion" }, { t: "Vence", k: "vence", fmt: f.fecha }, { t: "Venta USD", k: "usd", fmt: v => f.N(v) }, { t: "Costo USD", k: "costo", fmt: v => f.N(v) }, { t: "Margen", k: "margen", fmt: v => f.N(v), signo: 1 }, { t: "Margen %", k: "margen_pct", fmt: v => v == null ? "–" : f.P(v) }, { t: "Renglones", k: "renglones" }];
    else if (r.tipo === "presupuesto") cols = [{ t: "Concepto", k: "concepto", x: 1 }, { t: "Tipo", k: "tipo" }, { t: "Cómo se calcula", k: "formula", x: 1 }, { t: "Real del ejercicio base", k: "real_base", fmt: v => v == null ? "–" : f.N(v) }, { t: "Presupuesto del período", k: "usd", fmt: v => f.N(v), signo: 1 }, { t: "Fuente", k: "fuente", x: 1 }];
    else cols = [{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Asiento", k: "nro" }, { t: "Comprobante", k: "comprobante" }, { t: "Proveedor / cliente", k: "contraparte", x: 1 }, { t: "Concepto", k: "concepto", x: 1 }, { t: "Cuenta", k: "cuenta", x: 1 }, { t: "USD", k: "usd", fmt: v => f.N(v), signo: 1 }, { t: "Pesos", k: "ars", fmt: v => f.N(v), signo: 1 }, { t: "TC", k: "tc", fmt: v => f.N(v, 2) }, { t: "Cargó", k: "usuario" }, { t: "Cargado", k: "cargado" }];
    const barra = el(`<div style="display:flex;gap:8px;align-items:center;margin:4px 0 10px"><input class="c dr-busca" placeholder="Buscar por proveedor, cliente, concepto, comprobante…"><button class="btn chico">Descargar CSV</button><span class="t2" style="font-size:12px">${r.tipo === "presupuesto" ? "" : "Tocá una fila para ver la operación completa."}</span></div>`);
    cont.append(barra);
    const caja = el("<div></div>"); cont.append(caja);
    const pintarT = filas => { caja.innerHTML = ""; caja.append(tabla(cols, filas, { alto: 520, clic: r.tipo === "presupuesto" ? null : x => ficha(r.tipo === "facturas" ? "factura" : "asiento", r.tipo === "facturas" ? x.idtr : x.idasiento, x) })); };
    pintarT(r.filas);
    barra.querySelector("input").oninput = ev => { const t = ev.target.value.toLowerCase(); pintarT(t ? r.filas.filter(x => JSON.stringify(x).toLowerCase().includes(t)) : r.filas); };
    barra.querySelector("button").onclick = () => { const k = cols.map(c => c.k); const csv = [cols.map(c => c.t).join(";")].concat(r.filas.map(x => k.map(c => String(x[c] ?? "").replace(/;/g, ",")).join(";"))).join("\n");
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv" })); a.download = (s._titulo || "operaciones").replace(/[^\w]+/g, "_") + ".csv"; a.click(); };
  }

  // ---------------------------------------------------------------- ficha de una operación (ventana encima)
  async function ficha(tipo, id, fila) {
    const v = ventana(true);
    v.cuerpo.innerHTML = '<div class="cargando">Leyendo la operación en la base…</div>';
    try {
      const r = await api(`/api/drill/operacion?tipo=${tipo}&id=${id}`);
      v.cuerpo.innerHTML = "";
      const c = r.cabecera || {};
      const ETQ = { idasiento: "N.º interno del asiento", nro: "Asiento", fecha: "Fecha", tipo_asiento: "Tipo de asiento", tipo: "Clase", estado: "Estado", tipo_cbte: "Tipo de comprobante",
        suc_cbte: "Punto de venta", letra: "Letra", nro_cbte: "N.º de comprobante", idprov: "Código de proveedor", proveedor: "Proveedor", cuit_proveedor: "CUIT del proveedor",
        idcli: "Código de cliente", cliente: "Cliente", cuit_cliente: "CUIT del cliente", idtr: "Transacción de origen", sucursal: "Sucursal", tc: "Tipo de cambio",
        debitos: "Total debe (pesos)", creditos: "Total haber (pesos)", usuario: "Cargó (usuario)", usuario_mod: "Modificó (usuario)", cargado: "Fecha de carga", reversable: "Reversible",
        descripcion: "Descripción", total_ars: "Total en pesos", total_usd: "Total en USD", moneda: "Moneda", vence: "Vencimiento", cuit: "CUIT", tipo_cbte_: "Tipo",
        TipoCbte: "Tipo de comprobante", Letra_Cbte: "Letra", IdSucursal: "Sucursal", NroCbte: "N.º de comprobante", IdCliente: "Código de cliente", IdVendedor: "Vendedor", Condicion: "Condición",
        IdCondVta: "Condición de venta", IdMoneda: "Moneda", CotizacionM2: "Tipo de cambio", ImporteNeto: "Neto (pesos)", ImporteTotal: "Total (pesos)", ImporteTotalM2: "Total (USD)",
        Descripcion: "Descripción", Observaciones: "Observaciones" };
      const VAL = { estado: { 2: "registrado", 4: "cerrado en el ejercicio", 0: "anulado" }, moneda: { 1: "pesos", 2: "dólares" }, IdMoneda: { 1: "pesos", 2: "dólares" }, reversable: { 0: "no", 1: "sí" } };
      const campos = (o, excl = []) => `<div class="dr-campos">${Object.entries(o).filter(([k, x]) => x !== null && x !== "" && x !== 0 && !excl.includes(k)).map(([k, x]) => { const t = (VAL[k] && VAL[k][x]) || x;
        return `<div><span>${esc(ETQ[k] || k.replaceAll("_", " "))}</span>${esc(typeof t === "number" ? f.N(t, Math.abs(t) < 100 && t % 1 ? 2 : 0) : t)}</div>`; }).join("")}</div>`;
      if (r.tipo === "factura") {
        v.cuerpo.append(el(`<div><h3 style="margin:0 40px 4px 0">${esc(c.TipoCbte || "")} ${esc(c.Letra_Cbte || "")} ${String(c.IdSucursal || 0).padStart(4, "0")}-${String(c.NroCbte || 0).padStart(8, "0")} · ${esc(c.cliente || "")}</h3><p class="t2" style="margin:0">Factura del ${f.fecha(c.fecha)}${c.vence ? " · vence " + f.fecha(c.vence) : ""}</p>${campos(c)}</div>`));
        v.cuerpo.append(el("<h4 style='margin:10px 0 6px'>Renglones</h4>"));
        v.cuerpo.append(tabla([{ t: "#", k: "renglon" }, { t: "Artículo", k: "articulo" }, { t: "Descripción", k: "descripcion", x: 1 }, { t: "Rubro", k: "rubro" }, { t: "Cantidad", k: "cantidad", fmt: x => f.N(x, 2) }, { t: "Precio USD", k: "precio_usd", fmt: x => f.N(x, 2) }, { t: "Precio pesos", k: "precio_ars", fmt: x => f.N(x, 2) }, { t: "Costo unitario", k: "costo", fmt: x => f.N(x, 2) }, { t: "Subtotal USD", k: "sub", fmt: x => f.N(x) }, { t: "Margen", k: "mg", fmt: x => f.N(x), signo: 1 }],
          (r.renglones || []).map(x => ({ ...x, sub: (x.cantidad || 0) * (x.precio_usd || 0), mg: (x.cantidad || 0) * ((x.precio_usd || 0) - (x.costo || 0)) }))));
        if ((r.asientos || []).length) v.cuerpo.append(el(`<p class="t2">Asientos que generó: ${r.asientos.map(a => `<a style="cursor:pointer;color:var(--accent-2)" data-a="${a.idasiento}">N.º ${a.nro} del ${f.fecha(a.fecha)}</a>`).join(" · ")}</p>`));
        v.cuerpo.querySelectorAll("a[data-a]").forEach(a => a.onclick = () => ficha("asiento", a.dataset.a));
        return;
      }
      v.cuerpo.append(el(`<div><h3 style="margin:0 40px 4px 0">Asiento N.º ${esc(c.nro)} · ${esc(c.concepto || "")}</h3><p class="t2" style="margin:0">${f.fecha(c.fecha)} · ${esc(c.proveedor || c.cliente || "")}${c.tipo_cbte ? " · " + esc(c.tipo_cbte) + " " + String(c.suc_cbte || 0).padStart(4, "0") + "-" + String(c.nro_cbte || 0).padStart(8, "0") : ""}</p>${campos(c, ["concepto"])}</div>`));
      v.cuerpo.append(el("<h4 style='margin:10px 0 6px'>El asiento completo (todas sus cuentas)</h4>"));
      v.cuerpo.append(tabla([{ t: "#", k: "item" }, { t: "Cuenta", k: "cta" }, { t: "Descripción", k: "cuenta", x: 1 }, { t: "Concepto", k: "concepto", x: 1 }, { t: "Debe pesos", k: "debe", fmt: x => f.N(x, 2) }, { t: "Haber pesos", k: "haber", fmt: x => f.N(x, 2) }, { t: "Debe USD", k: "usd_debe", fmt: x => f.N(x, 2) }, { t: "Haber USD", k: "usd_haber", fmt: x => f.N(x, 2) }, { t: "Centro de costo", k: "cc" }],
        r.renglones || [], { tot: x => fila && x.cta === fila.cta }));
      const o = r.origen;
      if (o) {
        v.cuerpo.append(el(`<h4 style='margin:14px 0 6px'>Comprobante de origen: ${o.tipo === "compra" ? "compra" : "factura de venta"}</h4>`));
        v.cuerpo.append(el(campos(o.cabecera)));
        if (o.renglones && o.renglones.length) v.cuerpo.append(tabla([{ t: "#", k: "renglon" }, { t: "Descripción", k: "descripcion", x: 1 }, { t: "Cantidad", k: "cantidad", fmt: x => f.N(x, 2) }, { t: "Precio pesos", k: "precio_ars", fmt: x => f.N(x, 2) }, { t: "Precio USD", k: "precio_usd", fmt: x => f.N(x, 2) }, { t: "Neto pesos", k: "neto_ars", fmt: x => f.N(x, 2) }, { t: "Neto USD", k: "neto_usd", fmt: x => f.N(x, 2) }], o.renglones));
        if (o.tipo === "factura") { const b = el('<button class="btn chico" style="margin-top:8px">Abrir la factura</button>'); b.onclick = () => ficha("factura", o.id); v.cuerpo.append(b); }
      } else v.cuerpo.append(el('<p class="t2">Asiento manual o sin comprobante vinculado.</p>'));
    } catch (e) { v.cuerpo.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
  }

  function ventana(esFicha) {
    const velo = el(`<div class="dr-velo"><div class="dr-ventana ${esFicha ? "ficha" : ""}"><button class="dr-cerrar" title="Cerrar (Esc)">✕</button><div class="dr-cuerpo"></div></div></div>`);
    document.body.append(velo);
    const cerrar = () => { velo.remove(); document.removeEventListener("keydown", esc_); };
    const esc_ = e => { if (e.key === "Escape" && document.querySelectorAll(".dr-velo").length && document.querySelectorAll(".dr-velo")[document.querySelectorAll(".dr-velo").length - 1] === velo) cerrar(); };
    velo.querySelector(".dr-cerrar").onclick = cerrar;
    velo.onclick = e => { if (e.target === velo) cerrar(); };
    document.addEventListener("keydown", esc_);
    return { cuerpo: velo.querySelector(".dr-cuerpo"), cerrar };
  }

  // ---------------------------------------------------------------- traducción de un escalón de cascada a su apertura
  const MAPA = [
    [/^ventas?$/i, ["Ventas"]], [/^costo de ventas$/i, ["Costo de ventas"]],
    [/^gastos fijos/i, ["Gastos fijos"]], [/^(semifijos|gastos semifijos)/i, ["Gastos semifijos y no recurrentes"]], [/^gastos variables/i, ["Gastos variables"]],
    [/^(venta|costo|margen bruto|más o menos venta|precio y costo|mezcla|volumen)/i, ["Ventas", "Costo de ventas"]],
    [/^bonificaciones y recuperos/i, ["Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos"]],
    [/^bonificaciones/i, ["Bonificaciones de proveedores"]],
    [/^recuperos/i, ["Recuperos y servicios", "Otros ingresos operativos"]],
    [/^sueldos/i, ["Sueldos y cargas"]],
    [/^gasto fijo/i, ["Gastos fijos", "Gastos semifijos y no recurrentes"]],
    [/^(gasto variable|variable)/i, ["Gastos variables"]],
    [/^amortizaciones/i, ["Amortizaciones"]],
    [/^estructura central/i, "central"],
    [/^estructura/i, ESTRUCTURA],
    [/^(ebit|resultado|contribución|resultado propio)/i, "resultado", ["Ventas", "Costo de ventas", "Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos", "Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables", "Amortizaciones"]],
    [/^ajuste contable/i, "ajuste"],
  ];
  function desdePaso(nombre, base) {
    for (const [re, g0, g1] of MAPA) if (re.test(nombre)) {
      const g = g0 === "resultado" ? g1 : g0;
      if (g0 === "resultado" && !base.entidad) return { ...base, grupos: g, por: "grupo", titulo: nombre + ": de la venta al resultado" };
      if (g === "central") return { ...base, entidad: null, gcc: null, grupos: ESTRUCTURA, titulo: "Estructura central (áreas)" };
      if (g === "ajuste") return { ...base, grupos: ["Ventas", "Costo de ventas"], entidad: "Diferencia de costo contable", titulo: "Diferencia de costo contable" };
      return { ...base, grupos: g, titulo: base.entidad || nombre };
    }
    return null;
  }

  UI.drill = {
    panel: (cont, spec) => explorador(cont, spec),
    abrir: spec => { const v = ventana(false); explorador(v.cuerpo, spec); return v; },
    ficha, desdePaso, ESTRUCTURA,
    // período por defecto: el ejercicio de la versión (presupuesto) o los meses cerrados (real y diferencia)
    periodo: async (fuente) => { const s = await UI.ppto.estado(); const c = await UI.ppto.calc(); const M = c.meses; const cer = (s.foto && s.foto.cerrado) || M[0];
      const hasta = fuente === "ppto" ? M[M.length - 1] : (M.filter(m => m <= cer).slice(-1)[0] || M[0]); return { desde: M[0], hasta }; },
    // abre la apertura de un escalón de cascada (devuelve false si el escalón no tiene apertura)
    escalon: async (nombre, base) => { const per = await UI.drill.periodo(base.fuente); const spec = desdePaso(nombre, { ...per, ...base }); if (!spec) { toast("Este escalón es un cálculo (impuesto, costo del capital o intereses): no tiene operaciones detrás."); return false; } UI.drill.abrir(spec); return true; },
  };
})();
