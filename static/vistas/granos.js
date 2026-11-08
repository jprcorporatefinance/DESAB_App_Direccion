/* Granos y cobertura: mercado de A3, posiciones del ERP, coberturas con resultado diario y propuesta, canje y cosecha. */
"use strict";
(function () {
  const { $, $$, api, el, card, grafDiv, kpis, tabla, f, cls, esc, col, seg, toast } = UI;
  const GR = "Granos y cobertura", CEREALES = ["Soja", "Maíz", "Trigo", "Girasol", "Sorgo", "Cebada"];
  const cache = {};
  async function dato(url, refrescar) { if (refrescar || !cache[url]) cache[url] = await api(url + (refrescar ? (url.includes("?") ? "&" : "?") + "refrescar=1" : "")); return cache[url]; }
  const limpiar = pref => Object.keys(cache).forEach(k => { if (!pref || k.startsWith(pref)) delete cache[k]; });
  const t0 = x => f.N(x, 0), u2 = x => f.N(x, 2), usd = x => f.usd(x), ut = x => x == null ? "–" : f.N(x, 1);
  const tn = x => x == null ? "–" : f.N(x, 0) + " t";
  const fila = (...c) => { const d = el(`<div class="fila f${c.length}"></div>`); c.forEach(x => d.append(x)); return d; };
  const aviso = (t, c = "") => el(`<div class="aviso ${c}">${t}</div>`);
  const mesTxt = ym => ym ? f.mes(ym) : "disp.";
  const lado = l => l === "V" ? '<span class="chip no">venta</span>' : '<span class="chip ok">compra</span>';

  function avisoPrimary(pr) {
    if (pr && pr.configurado) return el(`<div class="aviso info">Tiempo real conectado a Primary (${esc(pr.entorno)}). Los precios del día se refrescan desde la cuenta del agente.</div>`);
    return el(`<div class="aviso info"><b>Precios:</b> ajustes públicos de A3 (cierre de la rueda anterior). ${esc((pr && pr.aviso) || "")}</div>`);
  }

  // ================================================================ MERCADO
  UI.vista({ id: "granos", grupo: GR, titulo: "Mercado", sub: "Futuros de A3 Mercados (ex Matba Rofex): curvas, posición de cosecha, dólar futuro y ajustes", icono: "grano", filtros: [],
    render: async root => {
      const m = await dato("/api/granos/mercado");
      const est = m.estado, cv = m.curvas;
      const k = (g, n) => { const c = (m.cosecha[g] || {}); const s = c.serie || []; const u = s.length ? s[s.length - 1].ajuste : null, a = s.length > 1 ? s[s.length - 2].ajuste : null;
        return { l: `${g} · ${c.simbolo || "cosecha"}`, v: u2(u), s: "USD/t · posición de cosecha", d: a ? (u - a >= 0 ? "+" : "") + u2(u - a) + " en el día" : "", dc: cls(u - a) }; };
      const d0 = (m.dolar.curva || [])[0], d1 = (m.dolar.curva || []).find(x => x.dias >= 20);
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Último ajuste de A3", v: f.fecha(m.fecha), s: est.corriendo ? "actualizando: " + esc(est.paso) : `bajado ${String(est.ultima_descarga || "").replace("T", " ").slice(0, 16)}`, tono: est.ultima_descarga_error ? "neg" : "" },
        k("Soja"), k("Maíz"), k("Trigo"),
        { l: "Dólar contado implícito", v: u2(m.dolar.contado_implicito), s: d1 ? `${d1.simbolo}: ${u2(d1.ajuste)} · TNA ${f.P(d1.tna)}` : "", ayuda: "Contado que surge del primer DLR y su tasa implícita" }]));
      const btn = el(`<button class="btn chico pri">Actualizar A3</button>`);
      btn.onclick = async () => { btn.disabled = true; try { await api("/api/granos/mercado/actualizar", { method: "POST", body: {} }); toast("Bajando los ajustes de A3…");
        const esp = async () => { const e = await api("/api/granos/mercado/estado"); if (e.corriendo) return setTimeout(esp, 2000); limpiar(); toast(e.error ? "A3: " + e.error : `Listo: ${e.filas} filas`); UI.rutear(); }; setTimeout(esp, 1500); }
        catch (e) { toast(e.message); btn.disabled = false; } };
      root.append(avisoPrimary(m.primary));

      // curvas
      let cer = "Soja";
      const gC = grafDiv(), gH = grafDiv();
      const pintarCurva = () => {
        const hoy = cv[cer] || [], sem = (m.previas.semana.curvas || {})[cer] || [], mes = (m.previas.mes.curvas || {})[cer] || [];
        const xs = [...new Set([...hoy, ...sem, ...mes].map(x => x.ym || "0000-00"))].sort();
        const v = (arr, x) => { const r = arr.find(y => (y.ym || "0000-00") === x); return r ? r.ajuste : null; };
        G.lineas(gC, { x: xs, xFmt: x => x === "0000-00" ? "disp." : f.mes(x), xTip: x => x === "0000-00" ? "Disponible" : "Posición " + f.mes(x), unidad: "usd",
          series: [{ n: "Hoy " + f.fecha(m.fecha), d: xs.map(x => v(hoy, x)) }, { n: "Hace una semana " + f.fecha(m.previas.semana.fecha), d: xs.map(x => v(sem, x)), punteada: true }, { n: "Hace un mes " + f.fecha(m.previas.mes.fecha), d: xs.map(x => v(mes, x)), punteada: true }],
          escala: true, nota: j => { const r = hoy.find(y => (y.ym || "0000-00") === xs[j]); return r ? `${r.simbolo} · interés abierto ${t0(r.interes_abierto)} contratos · volumen ${t0(r.volumen)}` : "Sin cotización ese día"; } });
      };
      const pintarHist = () => {
        const c = m.cosecha[cer]; if (!c || !c.serie) { gH.innerHTML = '<div class="vacio">Sin posición de cosecha para este cereal</div>'; return; }
        const a = (c.anterior && c.anterior.serie) || [], s = c.serie, xs = [...new Set([...a.map(x => x.fecha), ...s.map(x => x.fecha)])].sort();
        const mp = arr => { const o = {}; arr.forEach(x => o[x.fecha] = x.ajuste); return o; }, ma = mp(a), ms = mp(s);
        G.lineas(gH, { x: xs, xFmt: x => f.fecha(x).slice(3), unidad: "usd", escala: true, series: [{ n: c.simbolo, d: xs.map(x => ms[x] ?? null) }, { n: (c.anterior || {}).simbolo || "año anterior", d: xs.map(x => ma[x] ?? null), punteada: true }],
          nota: "La posición de cosecha es la que se vende al firmar un canje (regla 1). La línea punteada es la misma posición un año antes." });
      };
      const sC = seg(["Soja", "Maíz", "Trigo", "Girasol"].map(x => [x, x]), cer, v => { cer = v; pintarCurva(); pintarHist(); });
      root.append(fila(card("Curva de futuros", "USD por tonelada, Rosario. Hoy, hace una semana y hace un mes", gC, { acc: " " }), card("Posición de cosecha en el tiempo", "Ajuste diario de los últimos dos años", gH)));
      root.lastChild.firstChild.querySelector(".acc").append(sC);
      pintarCurva(); pintarHist();

      // dólar
      const dc = m.dolar.curva || [], par = m.parametros || {};
      const gD = grafDiv(), gT = grafDiv();
      G.lineas(gD, { x: dc.map(x => x.ym), xFmt: f.mes, unidad: "usd", escala: true, series: [{ n: "Dólar futuro (DLR)", d: dc.map(x => x.ajuste) }],
        nota: j => `${dc[j].simbolo} · vence ${f.fecha(dc[j].vence)} · devaluación implícita del mes ${f.P(dc[j].deval_mes, 2)} · acumulada ${f.P(dc[j].deval_acum)} · interés abierto ${t0(dc[j].interes_abierto)}` });
      G.lineas(gT, { x: dc.map(x => x.ym), xFmt: f.mes, unidad: "%", series: [{ n: "Tasa implícita (TNA)", d: dc.map(x => x.tna) }, { n: "Devaluación implícita anualizada (TEA)", d: dc.map(x => x.tea), punteada: true }],
        limite: par.devaluacion_esperada != null ? { n: "Devaluación esperada (parámetro)", v: par.devaluacion_esperada } : null,
        nota: "Si la devaluación esperada queda por encima de la tasa implícita, cubrir los pesos con DLR es barato; si queda por debajo, se paga más de lo que se espera perder." });
      root.append(fila(card("Dólar futuro", `Curva de DLR del ${f.fecha(m.dolar.fecha)}; contado implícito ${u2(m.dolar.contado_implicito)}`, gD),
        card("Tasa implícita en pesos", (m.dolar.tasa_fecha && m.dolar.tasa_fecha !== m.dolar.fecha ? `Tasa de A3 del ${f.fecha(m.dolar.tasa_fecha)} (la última rueda no la publicó) · ` : "") + (par.devaluacion_esperada == null ? "Cargá la devaluación esperada en Coberturas › Parámetros para compararla" : `Devaluación esperada: ${f.P(par.devaluacion_esperada)} anual`), gT)));

      // carry
      const cy = m.carry || [];
      root.append(card("¿Conviene guardar? Carry contra la valla", `Regla 4: sólo se guarda si el carry (futuro − disponible) supera WACC ${f.P(par.wacc)} × días/365 + almacenaje ${f.P(par.almacenaje)} (≈ 7,5 % en 4 meses), y con el futuro vendido.`,
        tabla([{ t: "Posición", k: "simbolo" }, { t: "Días", k: "dias", fmt: t0 }, { t: "Disponible", k: "disponible", fmt: u2 }, { t: "Futuro", k: "futuro", fmt: u2 }, { t: "Carry", k: "carry", fmt: x => f.P(x), signo: 1 },
          { t: "Valla", k: "valla", fmt: x => f.P(x) }, { t: "Margen USD/t", k: "margen_usd_t", fmt: u2, signo: 1 }, { t: "¿Guardar?", k: "conviene", fmt: v => v ? '<span class="chip ok">sí, con el futuro vendido</span>' : '<span class="chip no">no: vender</span>' }], cy, { alto: 340 })));

      // ajustes
      let filtro = "granos";
      const tw = el("<div></div>");
      const pintarAj = () => { const fs = m.ajustes.filter(x => filtro === "todos" || /^(SOJ|MAI|TRI|GIR|SOR)\.(ROS|MIN)/.test(x.simbolo));
        tw.innerHTML = ""; tw.append(tabla([{ t: "Símbolo", k: "simbolo" }, { t: "Posición", k: "ym", fmt: x => x ? f.mes(x) : "disponible" }, { t: "Ajuste", k: "ajuste", fmt: u2 }, { t: "Variación", k: "variacion", fmt: u2, signo: 1 },
          { t: "Apertura", k: "apertura", fmt: u2 }, { t: "Máximo", k: "maximo", fmt: u2 }, { t: "Mínimo", k: "minimo", fmt: u2 }, { t: "Interés abierto", k: "interes_abierto", fmt: t0 }, { t: "Volumen", k: "volumen", fmt: t0 }], fs, { alto: 420 })); };
      const cA = card(`Ajustes del ${f.fecha(m.fecha)}`, `Fuente: API pública de A3 · tamaño de contrato verificado: ${Object.entries(m.tamanos).filter(([g, x]) => x.fuente.startsWith("A3")).map(([g, x]) => `${g} ${t0(x.t)} t`).join(" · ")}`, tw, { acc: " " });
      cA.querySelector(".acc").append(seg([["granos", "Granos Rosario"], ["todos", "Todo el segmento"]], filtro, v => { filtro = v; pintarAj(); }), btn);
      root.append(cA); pintarAj();
    } });

  // ================================================================ POSICIONES
  UI.vista({ id: "granos/posiciones", grupo: GR, titulo: "Posiciones", sub: "Físico, contratos y canje por cereal y mes contra las coberturas; exposición abierta y valuación a mercado", icono: "tabla", filtros: [],
    render: async root => {
      const p = await dato("/api/granos/posiciones");
      if (p.aviso) root.append(aviso(esc(p.aviso)));
      const pc = p.por_cereal, tot = k => Object.values(pc).reduce((a, x) => a + (x[k] || 0), 0);
      const bruta = p.filas.reduce((a, x) => a + Math.abs(x.bruta), 0), cub = p.filas.reduce((a, x) => a + (x.bruta * x.coberturas < 0 ? Math.min(Math.abs(x.bruta), Math.abs(x.coberturas)) : 0), 0);
      const comp = p.contratos.reduce((a, x) => a + x.t_pendientes, 0);
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Exposición abierta neta", v: usd(tot("valor_abierto_usd")), s: "USD a precios de A3 · larga (+) / corta (−)", vc: cls(tot("valor_abierto_usd")), tono: Math.abs(tot("valor_abierto_usd")) > 5e5 ? "av" : "" },
        { l: "Exposición abierta bruta", v: usd(tot("abierta_abs_usd")), s: "suma de cada cereal × mes sin netear", ayuda: "Lo que hay que cubrir si cada posición se cubre por separado" },
        { l: "Cubierto", v: f.P(bruta ? cub / bruta : null), s: `${t0(cub)} t de ${t0(bruta)} t`, tono: bruta && cub / bruta < .5 ? "neg" : "pos" },
        { l: "Sensibilidad ± 10 USD/t", v: usd(Math.abs(tot("sens_10"))), s: "resultado por cada 10 USD/t que se mueva el grano" },
        { l: "Canje esperado", v: usd(p.canje_usd), s: "deuda de clientes que se cobra en granos" },
        { l: "Comprometido sin entregar", v: tn(comp), s: `${p.contratos.length} contratos de venta abiertos · latente ${usd(p.latente_ventas_usd)}`, ayuda: "Resultado latente: (precio del contrato − futuro del mes) × toneladas con precio sin entregar" }]));

      // barras apiladas por mes de un cereal
      let cer = "Soja"; const gB = grafDiv("alto"), gCi = grafDiv();
      const pintar = () => {
        const fs = p.filas.filter(x => x.cereal === cer);
        G.barras(gB, { cats: fs.map(x => mesTxt(x.mes)), apilado: true, unidad: "t",
          series: [{ n: "Físico con precio", d: fs.map(x => Math.round(x.fisico_precio)) }, { n: "Canje esperado", d: fs.map(x => Math.round(x.canje)) },
            { n: "Ventas con precio sin entregar", d: fs.map(x => Math.round(x.ventas_precio)) }, { n: "Coberturas en A3", d: fs.map(x => Math.round(x.coberturas)) }],
          ref: { n: "Exposición abierta", d: fs.map(x => Math.round(x.abierta)) },
          nota: j => { const x = fs[j]; return `Se valúa con ${x.simbolo || "–"} a ${u2(x.futuro)} USD/t${x.referencia ? " (referencia: " + x.referencia + ")" : ""}: abierta ${usd(x.valor_abierto_usd)}; ±10 USD/t = ${usd(Math.abs(x.sens_10))}.`; } });
      };
      const sB = seg(CEREALES.filter(g => pc[g]).map(g => [g, g]), cer, v => { cer = v; pintar(); });
      const cB = card("Posición por mes de entrega", "Toneladas: lo que DESAB tiene con precio y el canje por cobrar (largo) contra las ventas con precio sin entregar y las coberturas (corto). La línea es lo que queda abierto.", gB, { acc: " " });
      cB.querySelector(".acc").append(sB);
      const meses = [...new Set(p.filas.map(x => x.mes))].sort(), cs = CEREALES.filter(g => pc[g]);
      G.cintas(gCi, { cats: meses.map(f.mes), unidad: "M", series: cs.map(g => ({ n: g, d: meses.map(m => { const x = p.filas.find(y => y.cereal === g && y.mes === m); return x ? Math.abs(x.valor_bruto_usd || 0) : 0; }) })) });
      root.append(fila(cB, card("Qué cereal pesa más cada mes", "Exposición bruta en millones de USD (sin las coberturas); el orden de las cintas cambia cuando un cereal pasa a otro", gCi)));
      pintar();

      // valuación por cereal
      const filasC = cs.map(g => ({ cereal: g, ...pc[g] }));
      root.append(card("Valuación a mercado por cereal", `Futuros de A3 del ${f.fecha(p.fecha_ajuste)} · ERP leído ${String(p.leido).replace("T", " ").slice(0, 16)}`,
        tabla([{ t: "Cereal", k: "cereal" }, { t: "Físico con precio (t)", k: "fisico_precio", fmt: t0, signo: 1 }, { t: "Canje (t)", k: "canje", fmt: t0 }, { t: "Ventas con precio (t)", k: "ventas_precio", fmt: t0, signo: 1 },
          { t: "Coberturas (t)", k: "coberturas", fmt: t0, signo: 1 }, { t: "Abierta (t)", k: "abierta", fmt: t0, signo: 1 }, { t: "Abierta (USD)", k: "valor_abierto_usd", fmt: usd, signo: 1 },
          { t: "± 10 USD/t", k: "sens_10", fmt: x => usd(Math.abs(x)) }, { t: "Cubierto", k: "pct_cubierto", fmt: x => f.P(x) }], filasC, { barras: ["valor_abierto_usd"] })));

      // detalle cereal × mes
      root.append(card("Exposición por cereal y mes", "Cada mes se valúa con el futuro de ese mes o el siguiente que cotice; lo vencido va al disponible.",
        tabla([{ t: "Cereal", k: "cereal" }, { t: "Mes", k: "mes", fmt: mesTxt }, { t: "Físico con precio", k: "fisico_precio", fmt: t0, signo: 1 }, { t: "Canje", k: "canje", fmt: t0 },
          { t: "Ventas con precio", k: "ventas_precio", fmt: t0, signo: 1 }, { t: "Coberturas", k: "coberturas", fmt: t0, signo: 1 }, { t: "Abierta (t)", k: "abierta", fmt: t0, signo: 1 },
          { t: "Futuro", k: "simbolo" }, { t: "USD/t", k: "futuro", fmt: u2 }, { t: "Abierta (USD)", k: "valor_abierto_usd", fmt: usd, signo: 1 }], p.filas, { alto: 420, barras: ["abierta"] })));

      // libro de acopio + base
      root.append(fila(
        card("Libro de acopio por cosecha (toneladas)", "Posición con precio = compras con precio − ventas con precio. La cosecha cerrada (calibración) mide el error del método: debería dar cerca de cero.",
          tabla([{ t: "Cereal", k: "cereal" }, { t: "Cosecha", k: "cosecha_txt", fmt: (v, r) => v + (r.calibracion ? ' <span class="chip neu">calibración</span>' : "") }, { t: "Recibido", k: "recibido", fmt: t0 },
            { t: "Compras con precio", k: "compras_precio", fmt: t0 }, { t: "Ventas con precio", k: "ventas_precio", fmt: t0 }, { t: "Ventas a fijar sin fijar", k: "ventas_sin_fijar", fmt: t0 },
            { t: "Pendiente de entrega", k: "pendiente_entrega", fmt: t0 }, { t: "Neto con precio", k: "neto_precio", fmt: t0, signo: 1 }, { t: "Desvío", k: "desvio_pct", fmt: x => x == null ? "" : f.P(x) }], p.libro, { alto: 380 })),
        card("Base: pizarra contra futuro", "Pizarra de la Cámara de Rosario (ERP, bcr_pizarra) menos el disponible y la posición más cercana de A3, en USD/t",
          tabla([{ t: "Cereal", k: "cereal" }, { t: "Pizarra", k: "pizarra_usd", fmt: (v, r) => u2(v) + (r.estimado ? ' <span class="chip av">estimada</span>' : "") }, { t: "Fecha", k: "fecha", fmt: f.fecha },
            { t: "Disponible A3", k: "disponible_a3", fmt: u2 }, { t: "Base disp.", k: "base_disponible", fmt: u2, signo: 1 }, { t: "Cercana", k: "cercana" }, { t: "Base cercana", k: "base_cercana", fmt: u2, signo: 1 }], p.base))));

      // contratos abiertos
      const cts = p.contratos.slice().sort((a, b) => b.t_pendientes - a.t_pendientes);
      root.append(card("Contratos de venta abiertos", `${cts.length} contratos · venta a exportadores; los a fijar muestran lo fijado y lo entregado sin fijar (riesgo de precio a favor de DESAB hasta fijar)`,
        tabla([{ t: "Contrato", k: "nro" }, { t: "Cereal", k: "cereal" }, { t: "Cosecha", k: "cosecha", fmt: v => String(v).replace(/(\d\d)(\d\d)/, "$1/$2") }, { t: "Tipo", k: "tipo" }, { t: "Comprador", k: "exportador", x: 1 },
          { t: "Entrega hasta", k: "entrega_hasta", fmt: f.fecha }, { t: "t", k: "t", fmt: t0 }, { t: "Fijadas", k: "t_fijadas", fmt: t0 }, { t: "Entregadas", k: "t_entregadas", fmt: t0 },
          { t: "Pendientes", k: "t_pendientes", fmt: t0 }, { t: "USD/t", k: "precio_usd", fmt: u2 }, { t: "Moneda", k: "moneda" }, { t: "Latente USD", k: "latente_usd", fmt: x => x == null ? "" : usd(x), signo: 1 }], cts, { alto: 460 })));
      const b = el(`<button class="btn chico">Releer el ERP</button>`); b.onclick = () => { limpiar(); dato("/api/granos/posiciones", true).then(() => UI.rutear()).catch(e => toast(e.message)); toast("Leyendo la base (20 s)…"); };
      root.append(el(`<div class="leyenda"></div>`)); root.lastChild.append(b);
    } });

  // ================================================================ COBERTURAS
  UI.vista({ id: "granos/coberturas", grupo: GR, titulo: "Coberturas", sub: "Operaciones en A3 con resultado diario, propuesta de cobertura y reglas", icono: "riesgo", filtros: [],
    render: async root => {
      let agrupar = "campaña";
      const [cb, pr, m] = await Promise.all([api("/api/granos/coberturas"), dato("/api/granos/propuesta?agrupar=campaña"), dato("/api/granos/mercado")]);
      const T = cb.totales, P = pr.parametros;
      root.append(avisoPrimary(cb.primary));
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Resultado del mes", v: usd(T.mes), vc: cls(T.mes), s: "a mercado, ajuste contra ajuste" }, { l: "Resultado acumulado", v: usd(T.acumulado), vc: cls(T.acumulado), s: "desde el precio pactado" },
        { l: "Resultado del último ajuste", v: usd(T.hoy), vc: cls(T.hoy) }, { l: "Garantías", v: usd(T.garantia), s: `${T.abiertas} operaciones abiertas · cargada o estimada ${f.P(P.garantia, 0)} del nocional` },
        { l: "Propuesta", v: `${pr.propuesta.totales.contratos} contratos`, s: `costo estimado ${usd(pr.propuesta.totales.costo)}`, tono: pr.propuesta.totales.contratos ? "av" : "pos" }]));

      // propuesta
      const wP = el("<div></div>");
      const pintarP = d => { wP.innerHTML = "";
        wP.append(el(`<p class="nota" style="margin:0 0 8px"><b>En una línea:</b> ${esc(d.propuesta.totales.linea)}</p>`));
        wP.append(tabla([{ t: "Cereal", k: "cereal" }, { t: "Meses que cubre", k: "meses", fmt: v => (v || []).map(mesTxt).join(", "), x: 1 }, { t: "Abierta (t)", k: "abierta", fmt: t0, signo: 1 },
          { t: "Operación", k: "lado", fmt: (v, r) => r.contratos ? lado(v) : "" }, { t: "Contratos", k: "contratos", fmt: t0 }, { t: "Símbolo", k: "simbolo" }, { t: "Futuro", k: "futuro", fmt: u2 },
          { t: "Queda (t)", k: "queda", fmt: t0 }, { t: "Garantía", k: "garantia", fmt: usd }, { t: "Costo", k: "costo", fmt: usd }, { t: "Detalle", k: "nota", x: 1 }], d.propuesta.filas, { alto: 420 })); };
      const cP = card("Propuesta de cobertura", `Contratos de ${t0(100)} t de A3 para que la exposición abierta quede en cero o en el límite de cada cereal. Costo = comisión ${f.P(P.comision, 2)} del nocional + garantía ${f.P(P.garantia, 0)} × WACC × días. «Por campaña» lleva cada mes a su posición de cosecha (regla 1); «por posición», al futuro de su mes.`, wP, { acc: " " });
      cP.querySelector(".acc").append(seg([["campaña", "Por campaña"], ["posición", "Por posición"]], agrupar, async v => { agrupar = v; pintarP(await dato("/api/granos/propuesta?agrupar=" + encodeURIComponent(v))); }));
      pintarP(pr);

      // reglas
      const R = [["Canje", "Al firmar un canje se vende el futuro de la posición de cosecha", "Por los kilos pactados. Así el valor en USD queda fijo y el riesgo es sólo de crédito."],
        ["Quintales", "Quintales = (contado + recargo) ÷ futuro de la posición neto de gastos", `Recargo = WACC × días/365 + mora × ${f.P(P.lgd, 0)}; gastos de flete, comisión y secada ${f.P(P.gastos_canje, 0)} (parámetro). Calculadora en Canje y cosecha.`],
        ["Cosecha", "A la cosecha se vende el grano", "O se entrega contra el futuro, y se cancela deuda con proveedores."],
        ["Guardar", "Sólo se guarda con carry > WACC × días/365 + almacenaje y con el futuro vendido", `Hoy: WACC ${f.P(P.wacc)} + almacenaje ${f.P(P.almacenaje)} ≈ ${f.P(P.wacc * 120 / 365 + P.almacenaje)} en 4 meses. Ver la tabla de carry en Mercado.`],
        ["Nunca", "Nunca grano sin cubrir", "Toda tonelada con precio o canje por cobrar tiene su futuro vendido (o una venta con precio)."],
        ["Pesos", "El residuo en pesos se cubre con DLR de A3", "Granos a cobrar y ventas en pesos sin entregar, netos de granos a pagar en pesos."]];
      const reg = el(`<div class="reglas">${R.map(r => `<div class="regla"><div class="a">${r[0]}</div><div class="r">${r[1]}</div><div class="p">${r[2]}</div></div>`).join("")}</div>`);
      root.append(fila(cP));
      root.append(card("Reglas de cobertura de la consultoría", "La propuesta las aplica; la exposición abierta es lo que las incumple hoy", reg));

      // dólar
      const D = pr.dolar, pe = D.pesos;
      root.append(fila(
        card("Pesos de granos y dólar futuro", `Tipo de cambio ${u2(pe.tc)} · ${pe.aviso ? esc(pe.aviso) : "saldos contables al día"}`,
          `${kpis([{ l: "Pesos netos de granos", v: usd(pe.neto_usd), s: `${f.M(pe.neto_ars, 1)} M de pesos`, vc: cls(pe.neto_usd) }, { l: "Cubierto con DLR", v: usd(D.cobertura_usd) }, { l: "Abierto", v: usd(D.abierto_usd), vc: cls(D.abierto_usd) }])}
           <p class="nota">${D.propuesta ? esc(D.propuesta.nota) : "Dentro del límite: no hace falta operar DLR."}</p>${D.comparacion ? `<p class="nota">${esc(D.comparacion.texto)}</p>` : '<p class="nota">Falta la devaluación esperada (parámetro) para comparar con la tasa implícita.</p>'}`),
        card("Composición de los pesos", "Cuentas de granos en pesos del mayor y ventas en pesos con precio sin entregar",
          tabla([{ t: "Cuenta", k: "cuenta" }, { t: "Descripción", k: "descripcion", x: 1 }, { t: "Saldo (pesos)", k: "saldo_ars", fmt: x => f.M(x, 1) + " M", signo: 1 }],
            [...pe.cuentas, { cuenta: "Contratos", descripcion: "Ventas en pesos con precio sin entregar", saldo_ars: pe.ventas_pesos_pend_ars }, { cuenta: "Total", descripcion: "Neto expuesto a devaluación", saldo_ars: pe.neto_ars }], { tot: r => r.cuenta === "Total" }))));

      // operaciones
      const sims = Object.values(m.curvas).flat().filter(x => !x.disponible).map(x => x.simbolo).concat((m.dolar.curva || []).map(x => x.simbolo));
      const ult = {}; Object.values(m.curvas).flat().forEach(x => ult[x.simbolo] = x.ajuste); (m.dolar.curva || []).forEach(x => ult[x.simbolo] = x.ajuste);
      const hoy = new Date().toISOString().slice(0, 10);
      const form = el(`<form class="filtros" style="align-items:flex-end;margin-bottom:12px">
        <div class="filtro"><label>Fecha</label><input class="c" name="fecha" type="date" value="${hoy}" required></div>
        <div class="filtro"><label>Símbolo</label><input class="c" name="simbolo" list="gr-sims" placeholder="SOJ.ROS/MAY27" required style="width:150px"><datalist id="gr-sims">${sims.map(s => `<option value="${esc(s)}">`).join("")}</datalist></div>
        <div class="filtro"><label>Operación</label><select name="lado"><option value="V">Venta</option><option value="C">Compra</option></select></div>
        <div class="filtro"><label>Contratos</label><input class="c" name="contratos" type="number" min="1" step="1" required style="width:90px"></div>
        <div class="filtro"><label>Precio</label><input class="c" name="precio" type="number" step="0.01" required style="width:100px"></div>
        <div class="filtro"><label>Agente</label><input class="c" name="agente" style="width:130px"></div>
        <div class="filtro"><label>Cuenta</label><input class="c" name="cuenta" style="width:90px"></div>
        <div class="filtro"><label>Garantía USD</label><input class="c" name="garantia" type="number" step="1" style="width:110px" placeholder="estimada"></div>
        <div class="filtro"><label>Nota</label><input class="c" name="nota" style="width:160px"></div>
        <button class="btn pri" type="submit">Registrar</button></form>`);
      form.simbolo.onchange = () => { if (ult[form.simbolo.value.toUpperCase()] && !form.precio.value) form.precio.value = ult[form.simbolo.value.toUpperCase()]; };
      form.onsubmit = async ev => { ev.preventDefault(); const b = Object.fromEntries(new FormData(form)); Object.keys(b).forEach(k => { if (b[k] === "") delete b[k]; });
        try { await api("/api/granos/coberturas", { method: "POST", body: b }); toast("Operación registrada"); limpiar("/api/granos/propuesta"); limpiar("/api/granos/posiciones"); UI.rutear(); } catch (e) { toast(e.message); } };
      const ops = cb.operaciones;
      const tOps = tabla([{ t: "Fecha", k: "fecha", fmt: f.fecha }, { t: "Símbolo", k: "simbolo" }, { t: "Op.", k: "lado", fmt: lado }, { t: "Contratos", k: "contratos", fmt: t0 }, { t: "t / USD", k: "t", fmt: t0 },
        { t: "Precio", k: "precio", fmt: u2 }, { t: "Último", k: "ultimo", fmt: u2 }, { t: "Resultado", k: "resultado", fmt: usd, signo: 1 }, { t: "Del mes", k: "resultado_mes", fmt: usd, signo: 1 }, { t: "Del día", k: "resultado_hoy", fmt: usd, signo: 1 },
        { t: "Garantía", k: "garantia_est", fmt: usd }, { t: "Agente / cuenta", k: "agente", fmt: (v, r) => esc([v, r.cuenta].filter(Boolean).join(" · ")) }, { t: "Estado", k: "estado", fmt: (v, r) => v === "abierta" ? '<span class="chip ok">abierta</span>' : `<span class="chip neu">cerrada ${f.fecha(r.fecha_cierre)}</span>` },
        { t: "", k: "id", fmt: (v, r) => (r.estado === "abierta" ? `<button class="btn chico" data-cerrar="${v}">Cerrar</button> ` : "") + `<button class="btn chico" data-baja="${v}">Baja</button>` }], ops, { alto: 420 });
      $$("[data-cerrar]", tOps).forEach(b => b.onclick = async () => { const o = ops.find(x => x.id == b.dataset.cerrar); const pc = prompt(`Precio de cierre de ${o.simbolo}`, o.ultimo); if (pc == null) return; const fc = prompt("Fecha de cierre (AAAA-MM-DD)", hoy); if (!fc) return;
        try { await api(`/api/granos/coberturas/${o.id}`, { method: "POST", body: { datos: { estado: "cerrada", precio_cierre: pc, fecha_cierre: fc }, motivo: "cierre" } }); limpiar("/api/granos/p"); UI.rutear(); } catch (e) { toast(e.message); } });
      $$("[data-baja]", tOps).forEach(b => b.onclick = async () => { const mo = prompt("Motivo de la baja (queda en el historial)"); if (mo == null) return;
        try { await api(`/api/granos/coberturas/${b.dataset.baja}`, { method: "POST", body: { accion: "baja", motivo: mo } }); limpiar("/api/granos/p"); UI.rutear(); } catch (e) { toast(e.message); } });
      const cO = card("Operaciones registradas", "Alta y baja con historial. El resultado se calcula con el ajuste diario de A3: venta gana si el futuro baja. El DLR liquida en pesos y se muestra en USD.", form);
      cO.querySelector(".cuerpo").append(ops.length ? tOps : el('<div class="vacio">Todavía no hay coberturas registradas.</div>'));
      root.append(cO);
      if (cb.serie.length) { const gR = grafDiv("bajo"); root.append(card("Resultado acumulado de las coberturas", "USD, día por día", gR));
        G.lineas(gR, { x: cb.serie.map(x => x.fecha), xFmt: x => f.fecha(x).slice(0, 5), unidad: "K", cero: true, series: [{ n: "Acumulado", d: cb.serie.map(x => x.acumulado), area: true }], nota: j => `Resultado del día ${usd(cb.serie[j].dia)}` }); }

      // parámetros
      const pf = el(`<form class="filtros" style="align-items:flex-end">
        ${CEREALES.map(g => `<div class="filtro"><label>Límite ${g} (t)</label><input class="c" name="lim_${g}" type="number" step="50" value="${(P.limite_t || {})[g] ?? 0}" style="width:100px"></div>`).join("")}
        <div class="filtro"><label>Gastos del canje</label><input class="c" name="gastos_canje" type="number" step="0.005" value="${P.gastos_canje}" style="width:90px"></div>
        <div class="filtro"><label>Almacenaje</label><input class="c" name="almacenaje" type="number" step="0.005" value="${P.almacenaje}" style="width:90px"></div>
        <div class="filtro"><label>Comisión</label><input class="c" name="comision" type="number" step="0.0005" value="${P.comision}" style="width:90px"></div>
        <div class="filtro"><label>Garantía</label><input class="c" name="garantia" type="number" step="0.01" value="${P.garantia}" style="width:90px"></div>
        <div class="filtro"><label>Devaluación esperada (TNA)</label><input class="c" name="devaluacion_esperada" type="number" step="0.01" value="${P.devaluacion_esperada ?? ""}" placeholder="sin cargar" style="width:120px"></div>
        <div class="filtro"><label>Límite pesos (USD)</label><input class="c" name="limite_pesos_usd" type="number" step="1000" value="${P.limite_pesos_usd}" style="width:110px"></div>
        <button class="btn" type="submit">Guardar parámetros</button></form>`);
      pf.onsubmit = async ev => { ev.preventDefault(); const b = Object.fromEntries(new FormData(pf)); const lim = {}; CEREALES.forEach(g => lim[g] = +b["lim_" + g] || 0);
        const body = { limite_t: lim }; ["gastos_canje", "almacenaje", "comision", "garantia", "limite_pesos_usd"].forEach(k => body[k] = +b[k]); body.devaluacion_esperada = b.devaluacion_esperada === "" ? null : +b.devaluacion_esperada;
        try { await api("/api/granos/parametros", { method: "POST", body }); toast("Parámetros guardados"); limpiar(); UI.rutear(); } catch (e) { toast(e.message); } };
      root.append(card("Parámetros", "Fracciones (0,06 = 6 %). Los cambios quedan en el historial con tu nombre.", pf));
      root.append(card("Historial del módulo", "Altas, cambios, bajas, parámetros y descargas de A3",
        tabla([{ t: "Fecha", k: "fecha", fmt: v => String(v).replace("T", " ").slice(0, 16) }, { t: "Usuario", k: "usuario" }, { t: "Acción", k: "accion" }, { t: "Ref.", k: "referencia" }, { t: "Detalle", k: "detalle", x: 1 }], cb.historial, { alto: 300 })));
    } });

  // ================================================================ CANJE Y COSECHA
  UI.vista({ id: "granos/canje", grupo: GR, titulo: "Canje y cosecha", sub: "Quintales a cobrar en granos por cosecha, cliente y plaza, contra los futuros vendidos", icono: "gente", filtros: [],
    render: async root => {
      const c = await dato("/api/granos/canje");
      if (c.aviso) root.append(aviso(esc(c.aviso)));
      const fs = c.filas, P = c.parametros;
      const porCer = {}; fs.forEach(x => { const a = porCer[x.cereal] = porCer[x.cereal] || { usd: 0, t: 0 }; a.usd += x.usd; a.t += x.t || 0; });
      const totU = fs.reduce((a, x) => a + x.usd, 0);
      const cubT = c.coberturas.filter(x => x.t < 0).reduce((a, x) => a - x.t, 0), canT = fs.reduce((a, x) => a + (x.t || 0), 0);
      root.insertAdjacentHTML("beforeend", kpis([
        { l: "Canje esperado", v: usd(totU), s: `${c.clientes.length} clientes · deuda al ${f.fecha(c.corte)}` },
        ...["Soja", "Maíz", "Trigo"].filter(g => porCer[g]).map(g => ({ l: g, v: f.N(porCer[g].t * 10, 0) + " qq", s: `${usd(porCer[g].usd)} · ${t0(porCer[g].t)} t` })),
        { l: "Futuros vendidos", v: tn(cubT), s: `contra ${t0(canT)} t de canje · ${f.P(canT ? cubT / canT : null)}`, tono: canT && cubT / canT < .8 ? "neg" : "pos" }]));
      root.append(aviso(`<b>Cómo se calcula.</b> Deuda en USD de cada cliente por vencimiento (foto Power BI del ERP) × parte que ese cliente pagó con granos en 24 meses (certificados CER sobre el total cobrado) × su mezcla de cereales (certificados de 24 meses). Cada tramo va a la cosecha que le toca; toneladas = USD ÷ (futuro de esa posición × (1 − ${f.P(P.gastos_canje, 0)} de gastos)). Supuesto: el canje se pactó en kilos fijos, por eso se cubre.`, "info"));

      const meses = [...new Set(fs.map(x => x.mes))].sort(), cs = CEREALES.filter(g => porCer[g]);
      const gM = grafDiv(), gP = grafDiv("alto");
      G.barras(gM, { cats: meses.map(f.mes), apilado: true, unidad: "t", series: cs.map(g => ({ n: g, d: meses.map(m => Math.round(fs.filter(x => x.cereal === g && x.mes === m).reduce((a, x) => a + (x.t || 0), 0))) })),
        nota: j => { const m = meses[j]; const s = [...new Set(fs.filter(x => x.mes === m).map(x => x.simbolo))].filter(Boolean); return `Se cubre con: ${s.join(", ")}. Lo vencido se cobra ya (disponible).`; } });
      const plazas = {}; fs.forEach(x => { plazas[x.plaza] = plazas[x.plaza] || {}; plazas[x.plaza][x.cereal] = (plazas[x.plaza][x.cereal] || 0) + x.usd; });
      const pl = Object.keys(plazas).sort((a, b) => Object.values(plazas[b]).reduce((s, v) => s + v, 0) - Object.values(plazas[a]).reduce((s, v) => s + v, 0));
      G.barras(gP, { cats: pl, horizontal: true, apilado: true, unidad: "M", series: cs.map(g => ({ n: g, d: pl.map(p => plazas[p][g] || 0) })) });
      root.append(fila(card("Toneladas a cobrar por mes de cosecha", "Por cereal; el futuro de cada mes está en el detalle", gM), card("Canje por plaza", "Millones de USD por cereal", gP)));

      // contra futuros
      const pos = {}; fs.forEach(x => { if (!x.simbolo) return; const k = x.cereal + "|" + x.simbolo; const a = pos[k] = pos[k] || { cereal: x.cereal, simbolo: x.simbolo, futuro: x.futuro, t: 0, usd: 0 }; a.t += x.t || 0; a.usd += x.usd; });
      const cobS = c.coberturas_simbolo || {};
      const filasF = Object.values(pos).map(a => { const vend = Math.max(-(cobS[a.simbolo] || 0), 0);
        return { ...a, quintales: a.t * 10, vendidas: vend, falta: a.t - vend, contratos: Math.round(Math.max(a.t - vend, 0) / 100) }; }).sort((a, b) => b.usd - a.usd);
      root.append(card("Canje contra futuros", "Regla 1: por cada tonelada de canje, un futuro vendido de su posición. «Falta» es lo que queda sin cubrir.",
        tabla([{ t: "Cereal", k: "cereal" }, { t: "Posición", k: "simbolo" }, { t: "Futuro USD/t", k: "futuro", fmt: u2 }, { t: "Canje USD", k: "usd", fmt: usd }, { t: "Quintales", k: "quintales", fmt: t0 },
          { t: "Toneladas", k: "t", fmt: t0 }, { t: "Futuros vendidos (t)", k: "vendidas", fmt: t0 }, { t: "Falta (t)", k: "falta", fmt: t0, signo: 1 }, { t: "Contratos a vender", k: "contratos", fmt: t0 }], filasF)));

      // calculadora
      const pos0 = c.posiciones_cosecha || {};
      const calc = el(`<form class="filtros" style="align-items:flex-end">
        <div class="filtro"><label>Contado USD</label><input class="c" name="contado" type="number" value="10000" style="width:110px"></div>
        <div class="filtro"><label>Días a la cosecha</label><input class="c" name="dias" type="number" value="210" style="width:90px"></div>
        <div class="filtro"><label>Grado</label><select name="grado">${Object.keys(P.mora).map(g => `<option ${g === "B" ? "selected" : ""}>${g}</option>`).join("")}</select></div>
        <div class="filtro"><label>Cereal</label><select name="cereal">${CEREALES.filter(g => pos0[g]).map(g => `<option>${g}</option>`).join("")}</select></div>
        <div class="filtro"><label>Gastos</label><input class="c" name="gastos" type="number" step="0.005" value="${P.gastos_canje}" style="width:80px"></div></form>`);
      const res = el(`<div class="regla" style="margin-top:10px"></div>`);
      const calcular = () => { const b = Object.fromEntries(new FormData(calc)); const p = pos0[b.cereal]; if (!p) { res.innerHTML = "Sin posición de cosecha"; return; }
        const rec = P.wacc * (+b.dias) / 365 + P.mora[b.grado] * P.lgd, tot = (+b.contado) * (1 + rec), neto = p.ajuste * (1 - (+b.gastos)), t = tot / neto;
        res.innerHTML = `<div class="a">Quintales a pactar</div><div class="r">${f.N(t * 10, 1)} qq de ${esc(b.cereal)} (${f.N(t, 2)} t)</div>
          <div class="v">(${u2(+b.contado)} + recargo ${f.P(rec, 2)} = ${u2(tot)} USD) ÷ (${esc(p.simbolo)} ${u2(p.ajuste)} × (1 − ${f.P(+b.gastos, 1)}) = ${u2(neto)} USD/t)</div>
          <div class="p">Recargo = WACC ${f.P(P.wacc)} × ${b.dias}/365 + mora ${f.P(P.mora[b.grado], 1)} × ${f.P(P.lgd, 0)}. Al firmar, vender ${f.N(t / 100, 2)} contratos de ${esc(p.simbolo)} (se redondea al contrato de 100 t juntando canjes).</div>`; };
      calc.oninput = calcular; calcular();
      const cK = card("Calculadora de quintales del canje", "Regla 2: quintales = (contado + recargo) ÷ futuro de la posición de cosecha neto de gastos", calc); cK.querySelector(".cuerpo").append(res);
      root.append(cK);

      // clientes
      root.append(card("Clientes con canje esperado", `${c.clientes.length} clientes; tocá para ver el detalle por tramo`,
        tabla([{ t: "Cliente", k: "cliente", x: 1 }, { t: "Plaza", k: "plaza" }, { t: "Grado", k: "categoria" }, { t: "Deuda USD", k: "deuda_usd", fmt: usd }, { t: "Parte en granos", k: "parte_granos", fmt: x => f.P(x, 0) },
          { t: "Canje USD", k: "canje_usd", fmt: usd }, { t: "Cereal principal", k: "cereal" }, { t: "Toneladas", k: "t", fmt: t0 }, { t: "Quintales", k: "t", fmt: x => t0(x * 10) }], c.clientes.slice(0, 300),
          { alto: 480, barras: ["canje_usd"], clic: r => { const d = fs.filter(x => x.cliente_id === r.cliente_id); toast(d.map(x => `${x.cereal} ${mesTxt(x.mes)}: ${f.N((x.t || 0) * 10, 0)} qq (${x.simbolo})`).join(" · "), 9000); } })));
    } });
})();
