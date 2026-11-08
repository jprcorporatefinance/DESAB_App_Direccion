/* Dirección: pantalla ejecutiva central conectada al Equilibrio Financiero, Riesgo y Gobernanza Corporativa. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, f, cls, esc, col } = UI;
  const C = UI.ctx;
  let cache = {};

  const linkDecision = q => {
    const s = (q || "").toLowerCase();
    if (s.includes("presupuesto")) return ["#/ppto-palancas", "Ir a Presupuesto"];
    if (s.includes("dotación") || s.includes("dotacion")) return ["#/ppto-dotacion", "Cargar dotación"];
    if (s.includes("resolver:")) return ["#/rep-cierre", "Ver control de cierre"];
    if (s.includes("financiamiento") || s.includes("deuda") || s.includes("proveedor")) return ["#/equilibrio", "Simular en Equilibrio"];
    return ["#/agentes", "Bandeja de decisiones"];
  };

  // ---------------------------------------------------------------- margen bruto por tipo de bien: kardex contra sistema y contable
  // Drill-down tipo de bien → familia → subfamilia → producto → artículo → facturas → kardex. Cada nivel muestra el margen con el
  // costo del kardex (promedio ponderado de lo comprado), con el costo que graba el sistema en la factura y, en el primer nivel, con la contabilidad.
  const MG = { pila: null, ej: null };
  function margenDrill(cont) {
    const { tabla, seg } = UI;
    const usd = x => x == null ? "–" : f.usd(x), pct = x => x == null ? "–" : f.P(x, 1), n0 = x => x == null ? "–" : f.N(x, 0), n2 = x => x == null ? "–" : f.N(x, 2);
    const SEM = { ok: ["--pos", "dentro de tolerancia"], av: ["--warning", "brecha a revisar"], no: ["--neg", "brecha grande"] };
    const sem = e => e ? `<span title="${SEM[e][1]}" style="color:${col(SEM[e][0])};font-size:15px">●</span>` : "";
    if (!MG.pila) MG.pila = [{ nivel: "rubro", f: {}, titulo: "Todos los tipos de bien" }];
    const qf = o => Object.entries(o).map(([k, v]) => `&${k}=${encodeURIComponent(v)}`).join("");
    async function pintar() {
      const pila = MG.pila, s = pila[pila.length - 1];
      cont.innerHTML = '<div class="cargando">Abriendo…</div>';
      try {
        let ejs = MG.ejs;
        const cab = () => {
          const c = el(`<div><div class="dr-migas">${pila.map((p, i) => i < pila.length - 1 ? `<a data-i="${i}" style="cursor:pointer">${esc(p.titulo)}</a>` : `<b>${esc(p.titulo)}</b>`).join(" › ")}</div>
            <div class="dr-cab"><div><div class="dr-res"></div></div><div class="acc-ej"></div></div></div>`);
          if (ejs) c.querySelector(".acc-ej").append(seg(ejs.map(e => [String(e), "EJ" + String(e).slice(2) + (e === MG.abierto ? " en curso" : "")]), String(MG.ej), v => { MG.ej = +v; pintar(); }));
          c.querySelectorAll(".dr-migas a").forEach(a => a.onclick = () => { pila.length = +a.dataset.i + 1; pintar(); });
          return c;
        };
        if (s.nivel === "kardex") {
          const r = await api(`/api/direccion/margen/kardex?clave=${encodeURIComponent(s.clave)}&ej=${MG.ej}`);
          cont.innerHTML = ""; const c = cab(); cont.append(c);
          const ini = r.inicial;
          c.querySelector(".dr-res").innerHTML = `<span>Kardex de <b>${esc(r.producto || s.clave)}</b></span>${ini ? `<span>Saldo al inicio del EJ${String(MG.ej).slice(2)}: ${n2(ini.stock)} u. a ${n2(ini.promedio)} USD</span>` : ""}`;
          const g = grafDiv(); cont.append(g);
          G.lineas(g, { x: r.filas.map(x => x.fecha), unidad: "u", xFmt: v => f.fecha(v), series: [{ n: "Costo promedio (USD por unidad)", d: r.filas.map(x => x.promedio) }, { n: "Precio de cada compra o producción", d: r.filas.map(x => x.precio), punteada: true }],
            nota: j => { const x = r.filas[j]; return `${x.linea} · ${x.contraparte || x.tipo || ""} · stock después ${n2(x.stock)}`; } });
          cont.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Movimiento", k: "linea", x: 1 }, { t: "Origen", k: "contraparte", x: 1 }, { t: "Entra", k: "entrada", fmt: n2 }, { t: "Precio", k: "precio", fmt: n2 },
            { t: "Sale", k: "salida", fmt: n2 }, { t: "Costo imputado", k: "costo", fmt: n0 }, { t: "Stock", k: "stock", fmt: n2 }, { t: "Promedio", k: "promedio", fmt: n2 }], r.filas.slice().reverse(),
            { alto: 460, clic: x => x.clase === "venta" && x.idtr ? UI.drill.ficha("factura", x.idtr) : null }));
          cont.append(el(`<p class="dr-ayuda">El promedio cambia con cada compra o producción; cada venta sale al promedio del momento. Si el promedio queda por debajo de lo que entra, hay entradas sin valor o stock viejo barato: el margen kardex de ese producto hay que revisarlo.</p>`));
          return;
        }
        if (s.nivel === "operaciones") {
          const r = await api(`/api/direccion/margen/operaciones?ej=${MG.ej}&art=${s.art}`);
          cont.innerHTML = ""; const c = cab(); cont.append(c);
          c.querySelector(".dr-res").innerHTML = `<span>EJ${String(MG.ej).slice(2)} · ${r.n} renglones de venta</span><span>Venta <b>${usd(r.venta)}</b></span><span>Margen kardex <b>${pct(1 - r.costo / r.venta)}</b></span><span>Margen del sistema ${pct(1 - r.costo_erp / r.venta)}</span>`;
          const b = el(`<button class="btn chico pri" style="margin:4px 0 10px">Ver el kardex: cómo se formó el costo</button>`);
          b.onclick = () => { pila.push({ nivel: "kardex", clave: r.clave, titulo: "Kardex" }); pintar(); }; cont.append(b);
          cont.append(tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Comprobante", k: "comprobante" }, { t: "Cliente", k: "cliente", x: 1 }, { t: "Cantidad", k: "cant", fmt: n2 }, { t: "Precio", k: "precio", fmt: n2 },
            { t: "Venta", k: "venta", fmt: n0 }, { t: "Costo unit. kardex", k: "costo_unit", fmt: n2 }, { t: "Costo kardex", k: "costo", fmt: n0 }, { t: "Costo del sistema", k: "costo_erp", fmt: n0 }, { t: "Margen kardex", k: "margen", fmt: n0, signo: 1 }],
            r.filas.slice().reverse(), { alto: 460, clic: x => UI.drill.ficha("factura", x.idtr) }));
          cont.append(el(`<p class="dr-ayuda">Tocá una venta para ver la factura con sus renglones y asientos.</p>`));
          return;
        }
        const r = await api(`/api/direccion/margen?nivel=${s.nivel}${MG.ej ? "&ej=" + MG.ej : ""}${qf(s.f)}`);
        MG.ej = r.ej; MG.ejs = ejs = r.ejs.slice(-6); MG.abierto = r.abierto;
        cont.innerHTML = ""; const c = cab(); cont.append(c);
        const N_ = r.nombre[s.nivel], T = r.totales, conRub = !!r.contable_por_rubro;
        c.querySelector(".dr-res").innerHTML = `<span>EJ${String(r.ej).slice(2)}${r.ej === r.abierto ? " (en curso)" : ""} · por ${N_.toLowerCase()}</span><span>Venta <b>${usd(r.ventas)}</b></span><span>Margen kardex <b>${pct(r.margen_pct)}</b></span><span>Margen del sistema ${pct(1 - r.costo_erp / r.ventas)}</span><span>Brecha sistema − kardex <b>${usd(r.costo_erp - r.costo)}</b></span>`;
        if (T) {
          const dk = T.costo_kardex - T.costo_contable, tolC = Math.abs(dk) / (T.ventas_contables || 1);
          cont.insertAdjacentHTML("beforeend", kpis([
            { l: "Margen bruto con kardex", v: pct(T.margen_kardex), s: `costo ${usd(T.costo_kardex)} · incluye ${usd(T.ajustes_kardex)} de ajustes de compras y mermas`, ayuda: "Costo de cada salida al promedio ponderado de lo comprado o producido." },
            { l: "Margen bruto contable", v: pct(T.margen_contable), s: `venta ${usd(T.ventas_contables)} · costo ${usd(T.costo_contable)}`, ayuda: "Cuentas de venta y costo de insumos de la contabilidad: el control independiente." },
            { l: "Margen con el costo del sistema", v: pct(T.margen_sistema), s: `costo ${usd(T.costo_sistema)}`, tono: "av", ayuda: "El costo que graba el ERP en cada renglón de la factura." },
            { l: "Control: kardex − contable", v: usd(dk), s: `${pct(tolC)} de la venta`, tono: tolC < 0.01 ? "pos" : tolC < 0.03 ? "av" : "neg", d: tolC < 0.01 ? "✓ el kardex cruza con la contabilidad" : "! revisar la diferencia", dc: tolC < 0.01 ? "pos" : "", ayuda: "Si el kardex y la contabilidad, armados por caminos distintos, dan lo mismo, el margen kardex es confiable." },
            { l: "Brecha: sistema − kardex", v: usd(T.costo_sistema - T.costo_kardex_ventas), s: `${pct((T.costo_sistema - T.costo_kardex_ventas) / T.ventas)} de la venta`, tono: "neg", ayuda: "Cuánto más (o menos) costo graba el sistema que el kardex en las mismas ventas." }]));
        }
        const top = r.items.slice(0, 16), g = grafDiv(); cont.append(g);
        const ser = [{ n: "Margen kardex", d: top.map(x => x.margen_pct), slot: 0 }, { n: "Margen del sistema", d: top.map(x => x.margen_erp_pct), slot: 4 }];
        if (conRub) ser.splice(1, 0, { n: "Margen contable", d: top.map(x => x.margen_contable_pct ?? null), slot: 2 });
        G.barras(g, { cats: top.map(x => x.n.length > 40 ? x.n.slice(0, 39) + "…" : x.n), unidad: "%", horizontal: true, series: ser, alClic: i => abrir(top[i]), extra: { grid: { left: 210 } },
          nota: j => { const x = top[j]; return `Venta ${usd(x.ventas)} · brecha sistema − kardex ${usd(x.dif)} (${pct(x.dif_parte)} del total)${x.senales.length ? " · " + x.senales[0] : ""} · Tocá para abrir.`; } });
        g.style.height = Math.max(240, 30 * top.length * (ser.length > 2 ? 1.25 : 1) + 70) + "px";
        const abrir = x => { const nx = { titulo: x.n };
          if (r.siguiente === "operaciones") Object.assign(nx, { nivel: "operaciones", art: x.art });
          else Object.assign(nx, { nivel: r.siguiente, f: { ...s.f, [s.nivel]: x.n } });
          pila.push(nx); pintar(); };
        const uni = ["producto", "articulo"].includes(s.nivel);
        const cols = [{ t: "", k: "estado", fmt: sem }, { t: N_, k: "n", x: 1 }, { t: "Venta", k: "ventas", fmt: usd }, { t: "Margen kardex", k: "margen_pct", fmt: pct }];
        if (conRub) cols.push({ t: "Margen contable", k: "margen_contable_pct", fmt: pct }, { t: "Costo kardex − contable", k: "dif_kardex_contable", fmt: usd, signo: 1 });
        cols.push({ t: "Margen del sistema", k: "margen_erp_pct", fmt: pct }, { t: "Brecha sistema − kardex", k: "dif", fmt: usd }, { t: "% de la brecha", k: "dif_parte", fmt: pct });
        if (uni) cols.push({ t: "Precio unit.", k: "u_venta", fmt: n2 }, { t: "Costo unit. kardex", k: "u_kardex", fmt: n2 }, { t: "Costo unit. sistema", k: "u_sistema", fmt: n2 });
        if (s.nivel === "articulo") cols.push({ t: "Última compra", k: "ult_compra", fmt: (v, x) => v == null ? "–" : `${n2(v)} <span class="mut">${f.fecha(x.ult_compra_fecha)}</span>` });
        cols.push({ t: "Por qué difiere", k: "senales", x: 1, fmt: v => v && v.length ? `<span class="t2" style="font-size:12px">${esc(v.join(" "))}</span>` : "" });
        cont.append(tabla(cols, r.items, { clic: abrir, barras: ["dif"], alto: 480 }));
        const notas = [`Semáforo: brecha entre el costo del sistema y el del kardex menor a ${pct(r.tolerancia[0])} de la venta (verde), hasta ${pct(r.tolerancia[1])} (ámbar) o mayor (rojo).`,
          "Las familias suman las ventas; los ajustes de compras y las mermas del kardex no se pueden asignar a una familia y van sólo en el total."];
        if (s.nivel === "rubro" && !s.f.rubro && !conRub) notas.push("El margen contable por tipo de bien aparece después de «Recalcular desde el ERP» en Costo de ventas, con la VPN: lee la venta y el costo de cada cuenta por rubro.");
        if (r.contable_sin_rubro && r.contable_sin_rubro.length) notas.push("En la contabilidad, sin tipo de bien: " + r.contable_sin_rubro.map(x => `${esc(x.n)} (costo ${usd(x.costo)})`).join(", ") + ".");
        cont.append(el(`<p class="dr-ayuda">${notas.join(" ")} Tocá una barra o una fila para bajar un nivel; en el artículo, cada venta abre su factura y el kardex muestra cómo se formó el costo.</p>`));
      } catch (e) { cont.innerHTML = `<div class="aviso err">${esc(e.message)}</div>`; }
    }
    pintar();
  }

  UI.vista({
    id: "direccion", grupo: "Dirección", titulo: "Resumen para la Dirección", sub: "Gobernanza corporativa, creación de valor (EVA) y equilibrio entre liquidez, rentabilidad y solvencia", icono: "casa", filtros: ["version", "actualizar"],
    render: async root => {
      await UI.ppto.estado();
      const k = C.version + "";
      if (!cache[k]) cache[k] = await api("/api/direccion?version=" + (C.version || ""));
      const d = cache[k], g = d.graficos;

      // 1. Titular ejecutivo con accesos rápidos de gobernanza
      root.append(el(`<div class="card" style="margin-bottom:14px;border-left:4px solid var(--accent-2)">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
          <div class="t2" style="font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;font-weight:680">
            Último mes cerrado · ${f.mes(d.mes)} · Cierre contable ${d.cierre.ok} de ${d.cierre.total} controles en orden
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <a href="#/equilibrio" class="btn chico">⚖ Equilibrio y Simulador</a>
            <a href="#/causas" class="btn chico">Árbol de Causas y Soluciones</a>
            <a href="#/valuacion" class="btn chico">Valuación CFROI · APV</a>
            <a href="#/agentes" class="btn chico">Gobernanza DoA</a>
          </div>
        </div>
        <p class="historia" style="margin:8px 0 0">${esc(d.titular)}</p>
      </div>`));

      // 2. Indicadores clave con semáforo
      const tono = { ok: "pos", av: "av", no: "neg" };
      root.insertAdjacentHTML("beforeend", kpis(d.kpis.map(x => ({
        l: x.l + ' <span class="mut" title="' + esc(x.ayuda) + '">ⓘ</span>',
        v: x.v, s: x.s, tono: tono[x.estado], ayuda: x.ayuda,
        d: x.estado === "ok" ? "✓ en meta" : x.estado === "av" ? "! en alerta" : "✕ desvío activo",
        dc: x.estado === "ok" ? "pos" : x.estado === "no" ? "neg" : ""
      }))));

      // 3. Tres mensajes clave y Decisiones de Gobernanza con enlace de ejecución
      const f1 = el('<div class="fila f2"></div>');
      f1.append(card("Diagnóstico Ejecutivo del Ejercicio", "Lo mejor, lo peor y el principal foco de riesgo e inmovilización de capital", `<div class="mensajes">${d.mensajes.map((m, i) => `<div class="mensaje ${m.tipo}"><div class="n">${i + 1}</div><div><b>${esc(m.titulo)}</b>${esc(m.texto)}</div></div>`).join("") || '<div class="vacio">Sin mensajes: no hay meses cerrados todavía.</div>'}</div>`));
      f1.append(card("Agenda de Decisiones del Directorio (Gobernanza)", "Decisiones pendientes con su responsable y acceso directo para ejecutarlas", `<div class="mensajes">${d.decisiones.map((x, i) => {
        const [href, lbl] = linkDecision(x.que);
        return `<div class="mensaje"><div class="n">${i + 1}</div><div style="flex:1"><div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start"><b>${esc(x.que)}</b><a href="${href}" class="btn chico" style="min-height:24px;padding:1px 8px;font-size:11px">${lbl} →</a></div>${esc(x.por_que)}<div class="mut" style="font-size:11.5px;margin-top:3px">Responsable: <b>${esc(x.quien)}</b></div></div></div>`;
      }).join("")}</div>`));
      root.append(f1);

      // 4. Venta acumulada | Cascada del EBIT
      const f2 = el('<div class="fila f2"></div>'), g1 = grafDiv(), g2 = grafDiv();
      f2.append(
        card("¿Vendemos lo que planeamos?", "Venta acumulada del ejercicio en millones de USD. Clic en un mes para abrir el desglose de comprobantes.", g1),
        card("¿Por qué ganamos más o menos que lo planeado?", "Puente del EBIT presupuestado al real de los meses cerrados. Clic en un escalón para abrir el detalle.", g2)
      );
      root.append(f2);
      const ms = g.venta.meses.map(f.mes), n = g.venta.real.length;
      G.lineas(g1, {
        alClic: j => UI.drill.abrir({ grupos: ["Ventas"], fuente: j < n ? "real" : "ppto", desde: g.venta.meses[0], hasta: g.venta.meses[j], titulo: "Venta acumulada a " + f.mes(g.venta.meses[j]) }),
        x: ms,
        series: [{ n: "Real", d: g.venta.meses.map((m, i) => i < n ? g.venta.real[i] : null), slot: 0 }, ...(g.venta.ppto ? [{ n: "Presupuesto", d: g.venta.ppto, slot: 1, punteada: true }] : []), { n: "Año anterior", d: g.venta.anterior, slot: 4, punteada: true }],
        nota: j => j < n && g.venta.ppto ? `Real ${f.P(g.venta.real[j] / g.venta.ppto[j] - 1)} contra el presupuesto acumulado` : ""
      });
      if (g.cascada) G.cascada(g2, g.cascada, { alClic: (i, p) => !p.total && UI.drill.escalon(p.n, { fuente: "var" }) }); else g2.innerHTML = '<div class="vacio">Todavía no hay meses cerrados del ejercicio.</div>';

      // 4 bis. Margen bruto por tipo de bien con drill-down: kardex contra sistema y contable
      const cm = el("<div></div>");
      root.append(card("¿Cuánto margen deja cada tipo de bien? Kardex, contabilidad y sistema", "Margen bruto con el costo del kardex (lo que se pagó por lo vendido), con la contabilidad (control independiente) y con el costo que graba el sistema en la factura. Bajá de tipo de bien a familia, subfamilia, producto, artículo y factura.", cm));
      margenDrill(cm);

      // 5. Plazas (EVA) | Estructura | Caja y Deuda
      const f3 = el('<div class="fila f3"></div>'), g3 = grafDiv("alto"), g4 = grafDiv("alto"), g5 = grafDiv("alto");
      f3.append(
        card("¿Dónde se crea y dónde se destruye valor?", `EVA real ${g.plazas_ej ? "del EJ" + String(g.plazas_ej).slice(2) : "del último ejercicio cerrado"} por plaza y negocio (miles de USD), con la misma definición que el EVA de la empresa. Verde crea valor; rojo lo destruye después de pagar el capital.`, g3),
        card("¿La estructura está en su tamaño?", "Estructura sobre venta de los últimos 12 meses contra el tope de gobernabilidad del 11 %.", g4),
        card("¿Cómo evolucionan la liquidez y la deuda?", "Caja disponible y deuda bancaria al cierre de cada mes (millones de USD).", g5)
      );
      root.append(f3);
      G.barras(g3, {
        alClic: j => UI.drill.periodo("real").then(per => UI.drill.abrir({ ...per, ...(g.plazas_ej ? { desde: `${g.plazas_ej - 1}-07`, hasta: `${g.plazas_ej}-06` } : {}), grupos: ["Ventas", "Costo de ventas", "Bonificaciones de proveedores", "Recuperos y servicios", "Otros ingresos operativos", "Sueldos y cargas", "Gastos fijos", "Gastos semifijos y no recurrentes", "Gastos variables", "Amortizaciones"], fuente: "real", entidad: g.plazas[j].n, titulo: g.plazas[j].n })),
        cats: g.plazas.map(x => x.n), horizontal: true, unidad: "K",
        series: [{ n: "EVA", d: g.plazas.map(x => x.eva), colores: g.plazas.map(x => x.eva >= 0 ? col("--s3") : col("--s8")) }],
        nota: j => { const x = g.plazas[j]; return `Venta ${f.M(x.ventas)} M · EBIT ${f.M(x.ebit)} M · ROIC ${x.roic == null ? "–" : f.P(x.roic)}`; }
      });
      G.lineas(g4, { x: g.estructura.meses.map(f.mes), unidad: "%", series: [{ n: "Estructura / venta", d: g.estructura.valores, slot: 0, area: true }], limite: { n: "Tope 11 %", v: 0.11 }, escala: true, nota: j => `EVA de 12 meses a ese mes: ${f.M(g.estructura.eva[j])} M` });
      G.lineas(g5, { x: g.caja.meses.map(f.mes), series: [{ n: "Caja", d: g.caja.caja, slot: 2 }, { n: "Deuda bancaria", d: g.caja.deuda, slot: 7, area: true }] });

      // 6. Conexión en vivo con Tesorería, Bancos y Granos
      const tiles = [];
      const t = d.tesoreria, b = d.bancos, gr = d.granos;
      if (t && !t.error && t.ok !== false) tiles.push({ l: "Tesorería · posición neta del día", v: f.M(t.posicion_neta) + " M", s: t.proyeccion_validada ? `saldo mínimo de 6 meses ${f.M(t.saldo_minimo)} M (${f.fecha(t.fecha_saldo_minimo)})` : `foto ${f.fecha(t.fecha_foto)} · proyección a 6 meses en revisión`, tono: t.proyeccion_validada ? "pos" : "av" });
      if (b && !b.error && b.ok !== false) tiles.push(b.demo ? { l: "Bancos", v: "sin conexión", s: "modo demo: faltan las credenciales de Interbanking o importar extractos", tono: "av" }
        : { l: "Bancos · " + b.modo, v: f.M((b.saldo_total || {}).USD) + " M USD", s: `${f.M((b.saldo_total || {}).ARS)} M de pesos · ${(b.diferencias_abiertas || {}).cantidad || 0} partidas sin conciliar`, tono: ((b.diferencias_abiertas || {}).cantidad || 0) > 0 ? "av" : "pos" });
      if (gr && !gr.error && gr.ok !== false) tiles.push({ l: "Granos · cubierto con futuros A3", v: gr.pct_cubierto != null ? f.P(gr.pct_cubierto, 0) : "–", s: `exposición abierta ${f.M(gr.exposicion_abierta_usd)} M · ±10 USD/t mueven ${f.K(gr.sensibilidad_10usd)} mil · ajuste A3 ${f.fecha(gr.fecha_ajuste)}`, tono: gr.pct_cubierto < 0.5 ? "av" : "pos" });
      if (tiles.length) root.append(card("Conexión Operativa Diaria: Tesorería, Bancos y Cobertura de Granos", "Estado en vivo de la liquidez inmediata y del riesgo de precio de granos", kpis(tiles)));

      root.append(el(`<p class="mut" style="font-size:12px">Foto de lo real del ${String(d.foto).replace("T", " ").slice(0, 16)}. Presupuesto ${d.version ? d.version.id + " · " + esc(d.version.nombre) + " (" + d.version.estado + ")" : "–"}. Todas las cifras están sincronizadas con el resto de la plataforma.</p>`));
    }
  });
  UI.onCtx(() => { cache = {}; });
})();
