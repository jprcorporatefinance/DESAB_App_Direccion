/* Cierre y reporting mensual: lista de control y reportes de contabilidad, caja y bancos, sucursales, gestión y operaciones. */
"use strict";
(function () {
  const { $, api, el, card, grafDiv, kpis, tabla, f, cls, esc, col, seg } = UI;
  const C = UI.ctx, suma = a => (a || []).reduce((x, y) => x + (y || 0), 0);
  const cache = {};
  async function sec(s) { await UI.ppto.estado(); const k = `${s}|${C.mes}|${C.version}`; if (!cache[k]) cache[k] = await api(`/api/reporting/${s}?mes=${C.mes || ""}&version=${C.version || ""}`); return cache[k]; }
  const chip = e => ({ ok: '<span class="chip ok">✓ en orden</span>', av: '<span class="chip av">! revisar</span>', no: '<span class="chip no">✕ falla</span>', neu: '<span class="chip neu">· sin dato</span>' }[e] || e);
  const varP = (a, b) => b ? f.P(a / b - 1) : "–";
  const FILTROS = ["mes", "version", "actualizar"];
  const TODO = ["Ventas", "Costo de ventas", "Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos", "Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables", "Amortizaciones"];
  const inicioEj = ym => { const y = +ym.slice(0, 4), m = +ym.slice(5, 7); return (m >= 7 ? y : y - 1) + "-07"; };
  const acciones = () => `<a class="btn chico" target="_blank" href="/reporting/informe?mes=${C.mes || ""}&version=${C.version || ""}">Informe imprimible</a><a class="btn chico" href="/api/reporting/excel?mes=${C.mes || ""}&version=${C.version || ""}">Excel del mes</a>`;

  // ---------------------------------------------------------------- CIERRE DEL MES
  UI.vista({ id: "reporting", grupo: "Cierre y reporting", titulo: "Cierre del mes", sub: "Lista de control del cierre y lo principal del mes", icono: "check", filtros: FILTROS,
    render: async root => {
      const [c, co] = await Promise.all([sec("cierre"), sec("contabilidad")]);
      const er = {}; co.er.forEach(x => er[x.linea] = x);
      if (!c.cerrado) root.append(el(`<div class="aviso">El mes ${f.mes(c.mes)} todavía está abierto (se cierra alrededor del día 21 del mes siguiente): las cifras son provisorias.</div>`));
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Controles del cierre", v: `${c.ok} de ${c.total}`, s: "en orden", tono: c.ok === c.total ? "pos" : "av" },
        { l: "Venta del mes", v: f.M(er.Ventas.mes) + " M", s: "año anterior " + f.M(er.Ventas.mes_ly) + " M", d: varP(er.Ventas.mes, er.Ventas.mes_ly) + " interanual", dc: cls(er.Ventas.mes - er.Ventas.mes_ly) },
        { l: "Venta acumulada del ejercicio", v: f.M(er.Ventas.acum) + " M", s: er.Ventas.acum_ppto != null ? "presupuesto " + f.M(er.Ventas.acum_ppto) + " M" : "", d: er.Ventas.acum_ppto != null ? varP(er.Ventas.acum, er.Ventas.acum_ppto) + " contra el presupuesto" : "", dc: cls(er.Ventas.acum - (er.Ventas.acum_ppto || 0)) },
        { l: "EBIT acumulado", v: f.M(er.EBIT.acum) + " M", s: "año anterior " + f.M(er.EBIT.acum_ly) + " M", vc: cls(er.EBIT.acum), d: er.EBIT.acum_ppto != null ? "presupuesto " + f.M(er.EBIT.acum_ppto) + " M" : "", tono: er.EBIT.acum_ppto != null ? (er.EBIT.acum >= er.EBIT.acum_ppto ? "pos" : "neg") : "" },
        { l: "Resultado neto acumulado", v: f.M(er["Resultado neto"].acum) + " M", vc: cls(er["Resultado neto"].acum), s: "año anterior " + f.M(er["Resultado neto"].acum_ly) + " M" }]));
      const t = tabla([{ t: "Área", k: "area" }, { t: "Control", k: "item", x: 1 }, { t: "Estado", k: "estado", fmt: chip }, { t: "Detalle", k: "detalle", x: 1 }, { t: "Responsable", k: "responsable" }], c.items);
      root.append(card(`Lista de control del cierre · ${f.mes(c.mes)}`, `Foto de lo real del ${String(c.foto).replace("T", " ").slice(0, 16)}`, t, { acc: acciones() }));
      const f1 = el('<div class="fila f2"></div>'), g1 = grafDiv(), g2 = grafDiv();
      f1.append(card("Del EBIT del año anterior al de este año", "Acumulado del ejercicio contra el mismo período del ejercicio anterior (millones de USD)", g1), card("Resultado de cada mes", "Venta y EBIT de los últimos meses", g2));
      root.append(f1);
      const d = k => (er[k].acum || 0) - (er[k].acum_ly || 0);
      G.cascada(g1, [{ n: "EBIT año anterior", v: er.EBIT.acum_ly, total: true }, { n: "Margen bruto", v: d("Margen bruto"), nota: `Venta ${f.S(d("Ventas"))} M contra el año anterior` }, { n: "Bonificaciones y recuperos", v: d("Bonificaciones y recuperos") + d("Otros ingresos operativos") },
        { n: "Gasto fijo", v: d("Gastos: fijo") + d("Gastos: semifijo y no recurrente"), nota: `De esto, sueldos ${f.S(d("Sueldos y cargas"))} M` }, { n: "Gasto variable", v: d("Gastos: variable") }, { n: "Amortizaciones", v: d("Amortizaciones") }, { n: "EBIT este año", v: er.EBIT.acum, total: true }], { alClic: (i, p) => { if (p.total) return; const sp = UI.drill.desdePaso(p.n, { fuente: "real", desde: co.acum_meses[0], hasta: co.acum_meses.at(-1) }); if (sp) UI.drill.abrir({ ...sp, titulo: p.n + " · este ejercicio" }); } });
      const sm = co.serie_meses.map(f.mes);
      G.barras(g2, { alClic: j => UI.drill.abrir({ grupos: TODO, fuente: "real", desde: co.serie_meses[j], hasta: co.serie_meses[j], titulo: "Resultado de " + f.mes(co.serie_meses[j]) }), cats: sm, series: [{ n: "EBIT", d: co.serie.EBIT, colores: co.serie.EBIT.map(v => v >= 0 ? col("--s3") : col("--s8")) }], nota: j => `Venta ${f.M(co.serie.Ventas[j])} M · margen ${f.M(co.serie["Margen bruto"][j])} M · estructura ${f.M(-co.serie["Estructura total"][j])} M` });
    } });

  // ---------------------------------------------------------------- CONTABILIDAD
  UI.vista({ id: "reporting/contabilidad", grupo: "Cierre y reporting", titulo: "Contabilidad", sub: "Resultados, situación patrimonial y flujo del mes y del ejercicio", icono: "tabla", filtros: FILTROS,
    render: async root => {
      const co = await sec("contabilidad"), fuertes = ["Margen bruto", "Estructura", "EBITDA", "EBIT", "Resultado neto", "Activo", "Pasivo", "Patrimonio neto", "Flujo operativo", "Flujo libre", "Variación de caja"];
      const pp = co.con_ppto;
      root.append(card(`Estado de resultados · ${f.mes(co.mes)}`, "Miles de USD; signo de resultado. Var. = acumulado contra el año anterior y contra el presupuesto", tabla([{ t: "", k: "linea" }, { t: "Mes", k: "mes", fmt: f.K }, { t: "Mes anterior", k: "mes_ant", fmt: f.K }, { t: "Mismo mes año ant.", k: "mes_ly", fmt: f.K }, ...(pp ? [{ t: "Mes ppto", k: "mes_ppto", fmt: f.K }] : []), { t: "Acumulado", k: "acum", fmt: f.K }, { t: "Acum. año ant.", k: "acum_ly", fmt: f.K }, { t: "Var. año ant.", k: "vly", fmt: f.K, signo: 1 }, ...(pp ? [{ t: "Acum. ppto", k: "acum_ppto", fmt: f.K }, { t: "Var. ppto", k: "vpp", fmt: f.K, signo: 1 }] : [])],
        co.er.map(x => ({ ...x, vly: x.acum - x.acum_ly, vpp: x.acum_ppto != null ? x.acum - x.acum_ppto : null })), { tot: x => fuertes.includes(x.linea) }), { acc: acciones() }));
      const f1 = el('<div class="fila f2"></div>');
      f1.append(card("Situación patrimonial", "Millones de USD al cierre", tabla([{ t: "", k: "linea" }, { t: "Este mes", k: "mes", fmt: f.M }, { t: "Mes anterior", k: "mes_ant", fmt: f.M }, { t: "Cierre ej. anterior", k: "cierre_ej_ant", fmt: f.M }, { t: "Mismo mes año ant.", k: "mes_ly", fmt: f.M }, ...(pp ? [{ t: "Presupuesto", k: "ppto", fmt: f.M }] : [])], co.balance, { tot: x => fuertes.includes(x.linea) })));
      const gf = grafDiv("alto"); f1.append(card("Flujo de fondos del ejercicio", "Acumulado: de dónde vino y a dónde fue la caja (millones de USD)", gf)); root.append(f1);
      const fl = {}; co.flujo.forEach(x => fl[x.linea] = x.acum);
      G.cascada(gf, [{ n: "Resultado neto", v: fl["Resultado neto"] }, { n: "Amortizaciones", v: fl["Amortizaciones"] }, { n: "Deudores", v: fl["Créditos por ventas"] }, { n: "Inventario", v: fl["Bienes de cambio"] }, { n: "Otros créditos", v: fl["Otros créditos"] }, { n: "Proveedores", v: fl["Deudas comerciales"] }, { n: "Fiscales y otras", v: fl["Deudas fiscales y otras"] },
        { n: "Flujo operativo", v: fl["Flujo operativo"], total: true }, { n: "Inversiones", v: fl["Inversiones en bienes de uso"] }, { n: "Deuda bancaria", v: fl["Deudas financieras"] }, { n: "Remedición", v: fl["Remedición y conversión"], nota: "Saldos en pesos que cambian de valor en dólares con el tipo de cambio y el ajuste por inflación" }, { n: "Variación de caja", v: fl["Variación de caja"], total: true }]);
      root.append(card("Las cuentas que más cambiaron contra el mes anterior", "Miles de USD, signo de resultado", tabla([{ t: "Cuenta", k: "cuenta" }, { t: "Detalle", k: "detalle", x: 1 }, { t: "Entidad", k: "entidad" }, { t: "Este mes", k: "mes", fmt: f.K }, { t: "Mes anterior", k: "mes_ant", fmt: f.K }, { t: "Variación", k: "var", fmt: f.K, signo: 1 }], co.cuentas, { barras: ["var"] })));
    } });

  // ---------------------------------------------------------------- CAJA Y BANCOS
  UI.vista({ id: "reporting/caja", grupo: "Cierre y reporting", titulo: "Caja y bancos", sub: "Flujo del mes, caja, deuda y posición bancaria", icono: "caja", filtros: FILTROS,
    render: async root => {
      const c = await sec("caja"), ms = c.meses.map(f.mes), t = c.tesoreria || {}, b = c.bancos || {};
      const k = [{ l: "Caja al cierre", v: f.M(c.caja.at(-1)) + " M", s: c.ppto ? "presupuesto " + f.M(c.ppto.caja) + " M" : "" }, { l: "Deuda bancaria", v: f.M(c.deuda.at(-1)) + " M", s: c.ppto ? "presupuesto " + f.M(c.ppto.deuda) + " M" : "" }, { l: "Deuda neta de caja", v: f.M(c.deuda_neta.at(-1)) + " M", vc: cls(-c.deuda_neta.at(-1)) }];
      if (!t.error && t.posicion_neta != null) k.push({ l: "Posición financiera (tesorería)", v: f.M(t.posicion_neta) + " M", s: "foto " + (t.fecha || "") });
      if (!b.error && b.modo) k.push(b.demo ? { l: "Bancos", v: "modo demo", s: "conectar Interbanking o importar extractos", tono: "av" } : { l: "Bancos (" + b.modo + ")", v: f.M((b.saldo_total || {}).USD) + " M USD", s: f.M((b.saldo_total || {}).ARS) + " M de pesos · " + ((b.diferencias_abiertas || {}).cantidad || 0) + " partidas sin conciliar" });
      root.innerHTML = kpis(k);
      const f1 = el('<div class="fila f2"></div>'), g1 = grafDiv(), g2 = grafDiv("alto");
      f1.append(card("Caja y deuda bancaria · 13 meses", "Millones de USD al cierre de cada mes", g1), card(`Flujo de ${f.mes(c.mes)}`, "Cascada del mes: cómo se movió la caja", g2)); root.append(f1);
      G.lineas(g1, { x: ms, series: [{ n: "Caja", d: c.caja, slot: 3 }, { n: "Deuda bancaria", d: c.deuda, slot: 7, area: true }] });
      const fm = c.flujo_mes || {};
      G.cascada(g2, [{ n: "Caja inicial", v: (fm["Caja al cierre"] || 0) - (fm["Variación de caja"] || 0), total: true }, { n: "Resultado", v: fm["Resultado neto"] }, { n: "Amortizaciones", v: fm["Amortizaciones"] }, { n: "Deudores", v: fm["Créditos por ventas"] }, { n: "Inventario", v: fm["Bienes de cambio"] }, { n: "Proveedores", v: fm["Deudas comerciales"] }, { n: "Otros", v: (fm["Otros créditos"] || 0) + (fm["Deudas fiscales y otras"] || 0) }, { n: "Inversiones", v: fm["Inversiones en bienes de uso"] }, { n: "Deuda bancaria", v: fm["Deudas financieras"] }, { n: "Remedición", v: fm["Remedición y conversión"] }, { n: "Caja al cierre", v: fm["Caja al cierre"], total: true }]);
      const info = (titulo, o, link) => card(titulo, link ? `<a href="${link}">Abrir el módulo →</a>` : "", o.error ? `<div class="aviso">${esc(o.error)}</div>` : tabla([{ t: "Dato", k: "k" }, { t: "Valor", k: "v", x: 1 }], Object.entries(o).filter(([, v]) => typeof v !== "object" || v === null).map(([k2, v]) => ({ k: k2.replaceAll("_", " "), v: typeof v === "number" ? (Math.abs(v) > 1000 ? f.M(v) + " M" : f.N(v, 2)) : esc(v) }))));
      const f2 = el('<div class="fila f2"></div>'); f2.append(info("Tesorería", t, "#/tesoreria"), info("Bancos", b, "#/bancos")); root.append(f2);
    } });

  // ---------------------------------------------------------------- SUCURSALES
  UI.vista({ id: "reporting/sucursales", grupo: "Cierre y reporting", titulo: "Sucursales y negocios", sub: "Venta, margen, contribución, deudores, clientes y facturas", icono: "gente", filtros: FILTROS,
    render: async root => {
      const s = await sec("sucursales"), F = s.filas, pp = s.con_ppto;
      const f1 = el('<div class="fila f2"></div>'), g1 = grafDiv("alto"), g2 = grafDiv("alto");
      f1.append(card("Venta acumulada del ejercicio", "Contra el mismo período del año anterior" + (pp ? " y el presupuesto" : "") + " (millones de USD)", g1), card("Precio y plazo", "Margen bruto (y) contra días de cobro (x); el tamaño es la venta. ¿Se cobra el plazo?", g2)); root.append(f1);
      const ord = F.filter(x => x.venta_acum > 0).sort((a, b) => b.venta_acum - a.venta_acum);
      G.barras(g1, { alClic: j => UI.drill.abrir({ grupos: TODO, fuente: "real", desde: inicioEj(s.mes), hasta: s.mes, entidad: ord[j].entidad, titulo: ord[j].entidad + " · ejercicio a " + f.mes(s.mes) }), cats: ord.map(x => x.entidad), horizontal: true, series: [{ n: "Este ejercicio", d: ord.map(x => x.venta_acum), slot: 0 }, { n: "Año anterior", d: ord.map(x => x.venta_acum_ly), slot: 4 }], ...(pp ? { ref: { n: "Presupuesto", d: ord.map(x => x.venta_acum_ppto) } } : {}), nota: j => { const x = ord[j]; return `Contribución ${f.M(x.contribucion_acum)} M (año ant. ${f.M(x.contribucion_acum_ly)} M) · margen ${f.P(x.margen_pct)}`; } });
      const pts = F.filter(x => x.dias_cobro && x.margen_pct != null && x.venta_acum > 0);
      G.dispersion(g2, { puntos: pts.map(x => ({ n: x.entidad, x: x.dias_cobro, y: x.margen_pct, r: x.venta_acum, txt: `Deudores ${f.M(x.deudores)} M · ${x.clientes_mes ?? "–"} clientes y ${x.facturas_mes ?? "–"} facturas en el mes` })), ejes: { x: { t: "Días de cobro", u: "d" }, y: { t: "Margen bruto", u: "%" }, r: { t: "Venta", u: "M" } } });
      const g3 = grafDiv("alto"); root.append(card("Ranking de venta de las plazas · 13 meses", "Cintas: alto = venta del mes; el orden es el ranking", g3));
      G.cintas(g3, { cats: s.meses13.map(f.mes), series: Object.entries(s.venta13).map(([n, d]) => ({ n, d })) });
      root.append(card(`Detalle · ${f.mes(s.mes)}`, "Miles de USD", tabla([{ t: "Plaza / negocio", k: "entidad" }, { t: "Venta del mes", k: "venta_mes", fmt: f.K }, { t: "Venta acum.", k: "venta_acum", fmt: f.K }, { t: "Año ant.", k: "venta_acum_ly", fmt: f.K }, { t: "Var.", k: "v", fmt: v => v == null ? "–" : f.P(v), signo: 1 }, ...(pp ? [{ t: "Presupuesto", k: "venta_acum_ppto", fmt: f.K }] : []), { t: "Margen %", k: "margen_pct", fmt: f.P }, { t: "Contribución acum.", k: "contribucion_acum", fmt: f.K, signo: 1 }, ...(pp ? [{ t: "Contrib. ppto", k: "contribucion_acum_ppto", fmt: f.K }] : []), { t: "Deudores", k: "deudores", fmt: f.K }, { t: "Días de cobro", k: "dias_cobro", fmt: v => v == null ? "–" : f.N(v) }, { t: "Clientes del mes", k: "clientes_mes" }, { t: "Facturas del mes", k: "facturas_mes" }],
        F.map(x => ({ ...x, v: x.venta_acum_ly ? x.venta_acum / x.venta_acum_ly - 1 : null })), { barras: ["contribucion_acum"] })));
    } });

  // ---------------------------------------------------------------- GESTIÓN
  UI.vista({ id: "reporting/gestion", grupo: "Cierre y reporting", titulo: "Indicadores de gestión", sub: "13 meses de cada indicador contra su referencia", icono: "grafico", filtros: FILTROS,
    render: async root => {
      const g = await sec("gestion"), ms = g.meses.map(f.mes), I = g.indicadores;
      const u = x => x.unidad === "%" ? "%" : x.unidad === "M" ? "M" : x.unidad === "d" ? "d" : "x";
      const fmt = (v, x) => v == null ? "–" : x.unidad === "%" ? f.P(v) : x.unidad === "M" ? f.M(v) + " M" : x.unidad === "d" ? f.N(v) + " días" : f.N(v, 2);
      const fuera = (v, x) => x.limite == null || v == null ? null : (["estructura_venta", "pct_proveedores", "apalancamiento"].includes(x.k) ? v > x.limite : v < x.limite);
      Object.entries(I).forEach(([k, x]) => x.k = k);
      root.innerHTML = kpis(Object.values(I).filter(x => ["ciclo", "estructura_venta", "roic_12m", "eva_12m", "liq_acida", "pct_proveedores"].includes(x.k)).map(x => { const v = x.valores.at(-1), v0 = x.valores[0]; const fo = fuera(v, x); return { l: x.titulo, v: fmt(v, x), s: "hace 12 meses " + fmt(v0, x) + (x.nota ? " · " + x.nota : ""), tono: fo == null ? "" : fo ? "neg" : "pos" }; }));
      const fila = el('<div class="fila f3"></div>'); root.append(fila);
      Object.values(I).forEach(x => { const gd = grafDiv("bajo"); fila.append(card(x.titulo, x.nota || "", gd)); setTimeout(() => G.lineas(gd, { x: ms, unidad: x.unidad === "x" ? "n" : u(x), series: [{ n: x.titulo, d: x.valores, slot: 0, area: true }], ...(x.limite != null ? { limite: { n: "Referencia", v: x.limite } } : {}), extra: { legend: { show: false } } }), 0); });
    } });

  // ---------------------------------------------------------------- OPERACIONES
  UI.vista({ id: "reporting/operaciones", grupo: "Cierre y reporting", titulo: "Operaciones", sub: "Venta por rubro, clientes, facturas, ticket, vendedores y granos", icono: "grano", filtros: FILTROS,
    render: async root => {
      const o = await sec("operaciones"), ms = o.meses13.map(f.mes);
      root.innerHTML = kpis([{ l: "Facturas del mes", v: f.N(o.facturas13.at(-1)), s: "hace 12 meses " + f.N(o.facturas13[0]) }, { l: "Clientes atendidos", v: f.N(o.clientes13.at(-1)), s: "suma por sucursal y rubro" }, { l: "Ticket medio", v: f.N(o.ticket13.at(-1)) + " USD", s: "hace 12 meses " + f.N(o.ticket13[0]) + " USD" }, { l: "Vendedores que facturaron", v: f.N(o.vendedores13.at(-1)) }]);
      const f1 = el('<div class="fila f2"></div>'), g1 = grafDiv("alto"), g2 = grafDiv("alto");
      f1.append(card("Venta por rubro · 13 meses", "Barras apiladas en millones de USD (facturas; granos va aparte)", g1), card("Actividad comercial", "Facturas y clientes por mes", g2)); root.append(f1);
      G.barras(g1, { alClic: j => UI.drill.abrir({ grupos: ["Ventas"], fuente: "real", desde: o.meses13[j], hasta: o.meses13[j], titulo: "Venta de " + f.mes(o.meses13[j]) }), cats: ms, apilado: true, series: Object.entries(o.rubros13).map(([n, d], i) => ({ n, d, slot: i })) });
      G.lineas(g2, { x: ms, unidad: "n", series: [{ n: "Facturas", d: o.facturas13, slot: 0 }, { n: "Clientes", d: o.clientes13, slot: 1 }], nota: j => `Ticket medio ${f.N(o.ticket13[j])} USD · ${f.N(o.vendedores13[j])} vendedores` });
      {
        const P = v => v == null ? "–" : f.P(v), filas = o.rubros.map(x => ({ ...x, v: x.acum_ly ? x.acum / x.acum_ly - 1 : null }));
        const box = document.createElement("div");
        box.append(tabla([{ t: "Rubro", k: "rubro" }, { t: "Mes", k: "mes", fmt: f.K }, { t: "Acumulado", k: "acum", fmt: f.K }, { t: "Acum. año ant.", k: "acum_ly", fmt: f.K },
          { t: "Var. USD corrientes", k: "v", fmt: P, signo: 1 }, { t: "Var. USD constantes", k: "v_real", fmt: P, signo: 1 },
          { t: "Var. cantidad", k: "v_cant", fmt: P, signo: 1 }, { t: "Var. precio", k: "v_precio", fmt: P, signo: 1 }, { t: "Cobertura", k: "cobertura", fmt: v => v == null ? "–" : f.P(v) }], filas));
        box.insertAdjacentHTML("beforeend", `<p class="nota" style="margin-top:8px">USD corrientes: dólares de cada factura. USD constantes: descuenta la inflación del dólar entre los dos acumulados (CPI-U de EE. UU., BLS${o.inflacion_usd != null ? `: ${f.P(o.inflacion_usd)}` : ""}). Cantidad y precio: índices sobre los artículos vendidos en ambos períodos (cantidad = Σq₁·p₀ / Σq₀·p₀ − 1; precio = Σq₁·p₁ / Σq₁·p₀ − 1); cobertura = peso de esos artículos en la venta actual, el resto son artículos nuevos o discontinuados (efecto mezcla).</p>`);
        root.append(card(`Rubros · ${f.mes(o.mes)}`, "Miles de USD · mismo período del año anterior", box));
      }
      if (o.granos && !o.granos.error) root.append(card("Granos y cobertura", '<a href="#/granos">Abrir el módulo →</a>', tabla([{ t: "Dato", k: "k" }, { t: "Valor", k: "v", x: 1 }], Object.entries(o.granos).filter(([, v]) => typeof v !== "object").map(([k, v]) => ({ k: k.replaceAll("_", " "), v: typeof v === "number" ? f.N(v, 2) : esc(v) })))));
    } });
})();
