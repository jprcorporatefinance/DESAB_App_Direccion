/* Equilibrio financiero, Riesgo y Gobernanza Corporativa:
   - 18 indicadores conectados en vivo al ERP y a los módulos de la plataforma (Liquidez, Rentabilidad, Solvencia y Riesgo).
   - Simulador interactivo de equilibrio (Liquidez ↔ Rentabilidad ↔ Solvencia ↔ Riesgo) sobre el balance real del último cierre.
   - Conexión directa con la Escala de Autorizaciones (DoA), Puestos Responsables y Bandeja de Decisiones. */
"use strict";
(function () {
  const { api, el, card, grafDiv, kpis, tabla, pestanas, f, esc, col, toast, ctx } = UI;
  let A = null;
  const ESTADO = { ok: ["ok", "en meta"], av: ["av", "alerta"], no: ["no", "fuera de meta"], nd: ["neu", "sin dato"] };
  const fmt = (v, u) => v == null ? "–" : u === "%" ? f.P(v, 1) : u === "pp" ? f.PP(v, 1) : u === "d" ? f.N(v, 0) + " días" : u === "M" ? f.N(v, 2) + " M" : f.N(v, 2);
  const metaTxt = x => `${x.sentido === ">=" ? "≥" : "≤"} ${fmt(x.meta, x.unidad)}`;
  const chip = e => `<span class="chip ${ESTADO[e] ? ESTADO[e][0] : "neu"}">${ESTADO[e] ? ESTADO[e][1] : e}</span>`;
  const DIMTXT = {
    Liquidez: "¿Puede pagar lo que vence en término sin depender de que el proveedor renueve?",
    Rentabilidad: "¿La operación rinde por encima del WACC (12,48 %) y crea valor económico (EVA > 0)?",
    Solvencia: "¿Quién financia el activo y qué respaldo patrimonial tiene ante una mala campaña?",
    Riesgo: "¿La cartera se cobra en término, está diversificada y bien previsionada?"
  };

  function serieGraf(g, x) {
    const s = x.serie, anual = x.id === "spread" || x.id === "eva";
    const esc_ = x.unidad === "%" || x.unidad === "pp" ? "%" : x.unidad === "d" ? "d" : x.unidad === "M" ? "M" : "x";
    const k = x.unidad === "M" ? 1e6 : 1;
    G.lineas(g, {
      x: anual ? s.x : s.x.map(f.mes), unidad: esc_, escala: true,
      series: [{ n: x.nombre, d: s.v.map(v => v == null ? null : v * k), slot: 0, area: true }],
      limite: { n: "Meta " + metaTxt(x), v: x.meta * k },
      nota: j => s.v[j] == null ? "sin dato" : `${fmt(s.v[j], x.unidad)} · meta ${metaTxt(x)}`
    });
  }

  function extra(x) {
    const e = x.extra || {};
    if (x.id === "prov_top1" && e.top3 != null) return ` <span class="mut">Tres primeros: ${f.P(e.top3, 0)} de ${f.usd(e.deuda)} con ${e.proveedores} proveedores.</span>`;
    if ((x.id === "vencido" || x.id === "top10" || x.id === "prevision") && e.cartera) return ` <span class="mut">Corte ${f.fecha(e.fecha)}: cartera ${f.usd(e.cartera)}, vencido ${f.usd(e.vencido_usd)}, previsión ${f.usd(e.prevision_usd)}, ${e.deudores} deudores.</span>`;
    if (x.id === "spread" && e.roic != null) return ` <span class="mut">ROIC ${f.P(e.roic, 1)} contra WACC ${f.P(e.wacc, 1)}.</span>`;
    return "";
  }

  function bloque(dim, filas) {
    const g = grafDiv("bajo");
    const sel = el(`<div style="margin-top:10px;padding:12px 14px;border-radius:10px;background:var(--surface-2);border:1px solid var(--line);font-size:12.5px"></div>`);
    const mostrar = x => {
      const gb = x.gob || {};
      sel.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap">
          <div>
            <b style="font-size:13.5px">${esc(x.nombre)}</b> ${chip(x.estado)}
            <div class="t2" style="margin-top:3px">${esc(x.lectura)} <span class="mut">Fórmula: ${esc(x.formula)}.</span>${extra(x)}</div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            ${gb.vista ? `<a href="#/${esc(gb.vista)}" class="btn chico">${esc(gb.vista_lbl || "Abrir módulo")} →</a>` : ""}
            <a href="#/agentes" class="btn chico" title="Ver responsable en el Mellizo Digital">Gobernanza DoA</a>
          </div>
        </div>
        ${gb.puesto ? `<div style="margin-top:8px;padding-top:8px;border-top:1px solid var(--line);display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;font-size:12px">
          <div><span class="mut">Responsable:</span> <b>${esc(gb.puesto)}</b></div>
          <div><span class="mut">Regla de gobierno (DoA):</span> ${esc(gb.doa)}</div>
          <div><span class="mut">Palanca de valor:</span> <span class="pos">${esc(gb.palanca)}</span></div>
        </div>` : ""}`;
      setTimeout(() => serieGraf(g, x));
    };
    const t = tabla([
      { t: "Indicador", k: "nombre", x: true },
      { t: "Hoy", k: "hoy", fmt: (v, r) => `<b>${fmt(v, r.unidad)}</b>` },
      { t: "Hace 12 m", k: "hace12", fmt: (v, r) => fmt(v, r.unidad) },
      { t: "Meta Directorio", k: "meta", fmt: (v, r) => metaTxt(r) },
      { t: "Responsable", k: "gob", fmt: v => `<span class="mut" style="font-size:11.5px">${esc((v && v.puesto) || "–")}</span>` },
      { t: "Estado", k: "estado", fmt: v => chip(v) }
    ], filas, { clic: r => mostrar(r) });
    const cuerpo = el("<div></div>");
    cuerpo.append(t, g, sel);
    const r = A.resumen[dim];
    const k = card(`${dim} · ${r.ok} de ${filas.length} en meta`, esc(DIMTXT[dim]) + " Tocá cualquier fila para inspeccionar su evolución, su responsable y su regla DoA.", cuerpo);
    const prim = filas.find(x => x.estado === "no") || filas.find(x => x.estado === "av") || filas[0];
    if (prim) mostrar(prim);
    return k;
  }

  /* Simulador interactivo de Equilibrio: muestra cómo cada decisión mueve a la vez Liquidez, Rentabilidad, Solvencia y Riesgo */
  function armarSimulador(B) {
    if (!B || !B.ventas_12m) return el(`<div class="vacio">Sin base contable para simular.</div>`);
    const dsoBase = Math.round((B.creditos / B.ventas_12m) * 365);
    const dioBase = Math.round((B.stock / (B.costo_12m || B.ventas_12m * 0.8)) * 365);
    const dpoBase = Math.round((B.proveedores / (B.costo_12m || B.ventas_12m * 0.8)) * 365);
    const estBasePct = (B.estructura_12m / B.ventas_12m) * 100;

    const wrap = el(`<div>
      <div class="eq-sim-grid">
        <div id="sim-controles">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
            <b style="font-size:12.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--text-2)">Palancas de Decisión Ejecutiva</b>
            <button class="btn chico" id="sim-reset">Restaurar foto actual</button>
          </div>
          <div class="eq-slider-row">
            <div class="es-top"><span>1. Plazo de cobro a clientes (DSO)</span><b id="lbl-dso">${dsoBase} días</b></div>
            <input type="range" id="sl-dso" min="35" max="150" step="1" value="${dsoBase}">
            <div class="mut" style="font-size:11px">Meta Directorio: ≤ 80 días (actual ${dsoBase} d). Bajar días libera caja y reduce riesgo de incobrabilidad.</div>
          </div>
          <div class="eq-slider-row">
            <div class="es-top"><span>2. Días de inventario inmovilizado (DIO)</span><b id="lbl-dio">${dioBase} días</b></div>
            <input type="range" id="sl-dio" min="30" max="160" step="1" value="${dioBase}">
            <div class="mut" style="font-size:11px">Reducir stock ocioso convierte mercadería en disponibilidades y sube la prueba ácida.</div>
          </div>
          <div class="eq-slider-row">
            <div class="es-top"><span>3. Días de financiamiento con proveedores (DPO)</span><b id="lbl-dpo">${dpoBase} días</b></div>
            <input type="range" id="sl-dpo" min="45" max="240" step="1" value="${dpoBase}">
            <div class="mut" style="font-size:11px">El dilema clásico: pagar antes consume caja (Liquidez), pero permite ganar descuento por pronto pago (Rentabilidad) y bajar Proveedores/Activo (Solvencia).</div>
          </div>
          <div class="eq-slider-row">
            <div class="es-top"><span>4. Descuento obtenido por compra contado + interés cobrado por plazo</span><b id="lbl-mg">+0,0 pp margen</b></div>
            <input type="range" id="sl-mg" min="-2.0" max="6.0" step="0.2" value="0">
            <div class="mut" style="font-size:11px">Puntos porcentuales sobre ventas por separar precio contado de tasa financiera y comprar con descuento.</div>
          </div>
          <div class="eq-slider-row">
            <div class="es-top"><span>5. Estructura fija y semifija sobre ventas</span><b id="lbl-est">${f.N(estBasePct, 1)} %</b></div>
            <input type="range" id="sl-est" min="8.0" max="15.0" step="0.1" value="${estBasePct.toFixed(1)}">
            <div class="mut" style="font-size:11px">Tope de gobernabilidad corporativa: ≤ 11,0 % de la venta.</div>
          </div>
        </div>
        <div>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;flex-wrap:wrap;gap:8px">
            <b style="font-size:12.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--text-2)">Efecto Simultáneo en los 4 Pilares y en el Valor del Accionista</b>
            <button class="btn pri chico" id="sim-enviar-doa" title="Registra esta combinación de metas en la Bandeja de Decisiones para aprobación del Directorio">Elevar acuerdo al Directorio (DoA)</button>
          </div>
          <div class="eq-impacto-grid" id="sim-resultados"></div>
          <div id="sim-diagnostico" style="margin-top:10px"></div>
        </div>
      </div>
    </div>`);

    const sDso = UI.$("#sl-dso", wrap), sDio = UI.$("#sl-dio", wrap), sDpo = UI.$("#sl-dpo", wrap), sMg = UI.$("#sl-mg", wrap), sEst = UI.$("#sl-est", wrap);
    let ultSim = null;

    const recalcular = () => {
      const dso = +sDso.value, dio = +sDio.value, dpo = +sDpo.value, mgPp = +sMg.value / 100, estPct = +sEst.value / 100;
      UI.$("#lbl-dso", wrap).textContent = `${dso} días (${dso - dsoBase >= 0 ? "+" : ""}${dso - dsoBase} d)`;
      UI.$("#lbl-dio", wrap).textContent = `${dio} días (${dio - dioBase >= 0 ? "+" : ""}${dio - dioBase} d)`;
      UI.$("#lbl-dpo", wrap).textContent = `${dpo} días (${dpo - dpoBase >= 0 ? "+" : ""}${dpo - dpoBase} d)`;
      UI.$("#lbl-mg", wrap).textContent = `${mgPp >= 0 ? "+" : ""}${f.N(mgPp * 100, 1)} pp sobre venta`;
      UI.$("#lbl-est", wrap).textContent = `${f.N(estPct * 100, 1)} % de la venta`;

      const costoBase = B.costo_12m || B.ventas_12m * 0.80;
      const credNuevo = B.ventas_12m * (dso / 365);
      const stockNuevo = costoBase * (dio / 365);
      const provNuevo = costoBase * (dpo / 365);

      const libCred = B.creditos - credNuevo;
      const libStock = B.stock - stockNuevo;
      const varProv = provNuevo - B.proveedores; // si bajamos DPO, varProv es negativo (usa caja para desendeudarse con proveedores)

      // Ganancia operativa incremental (margen financiero/comercial + ahorro de estructura)
      const deltaMargen = B.ventas_12m * mgPp;
      const deltaEst = B.estructura_12m - (B.ventas_12m * estPct);
      const ebitNuevo = B.ebit_12m + deltaMargen + deltaEst;
      const nopatDelta = (deltaMargen + deltaEst) * 0.65;

      // Efecto neto en caja disponible y deuda
      const flujoCajaLibre = libCred + libStock + varProv + nopatDelta;
      const cajaNueva = Math.max(0, B.caja + flujoCajaLibre);
      const pasivoNuevo = Math.max(1e6, B.pasivo + varProv - (flujoCajaLibre < -B.caja ? 0 : 0));
      const acNuevo = cajaNueva + credNuevo + B.otros_cred + stockNuevo;
      const activoNuevo = Math.max(1e6, B.activo - libCred - libStock + (cajaNueva - B.caja));
      const pnNuevo = B.pn + nopatDelta;

      // 1. Liquidez
      const acidaBase = (B.caja + B.creditos + B.otros_cred) / B.pasivo;
      const acidaNueva = (cajaNueva + credNuevo + B.otros_cred) / pasivoNuevo;
      const egrDiario = (costoBase + B.ventas_12m * estPct) / 365;
      const diasCajaNuevo = cajaNueva / (egrDiario || 1);

      // 2. Rentabilidad y Valor
      // Mismo capital y mismo costo que la serie de Rentabilidad: EVA = NOPAT − WACC × capital + subsidio de proveedores,
      // o sea (ROIC − costo neto) × capital, con costo neto = WACC − subsidio / capital. Base y simulación sobre los 12 meses.
      const costoNeto = B.wacc - (B.subsidio || 0) / B.capital_inv;
      const capNuevo = Math.max(5e6, B.capital_inv - libCred - libStock - varProv);
      const nopatNuevo = ebitNuevo * 0.65;
      const roicNuevo = nopatNuevo / capNuevo;
      const evaBase = B.ebit_12m * 0.65 - costoNeto * B.capital_inv;
      const evaNuevo = nopatNuevo - costoNeto * capNuevo;
      const deltaEva = evaNuevo - evaBase;

      // 3. Solvencia
      const provActBase = B.proveedores / B.activo;
      const provActNuevo = provNuevo / activoNuevo;
      const z2Base = 3.25 + 6.56 * ((B.caja + B.creditos + B.otros_cred + B.stock - B.pasivo) / B.activo) + 3.26 * (B.pn / B.activo) + 6.72 * (B.ebit_12m / B.activo) + 1.05 * (B.pn / B.pasivo);
      const z2Nuevo = 3.25 + 6.56 * ((acNuevo - pasivoNuevo) / activoNuevo) + 3.26 * (pnNuevo / activoNuevo) + 6.72 * (ebitNuevo / activoNuevo) + 1.05 * (pnNuevo / pasivoNuevo);

      // 4. Riesgo
      const moraAhorrada = Math.max(0, libCred * 0.045); // menor exposición en calle reduce incobrables esperados

      ultSim = { dso, dio, dpo, mgPp, estPct, flujoCajaLibre, acidaNueva, diasCajaNuevo, roicNuevo, evaNuevo, deltaEva, provActNuevo, z2Nuevo, credNuevo, moraAhorrada };

      UI.$("#sim-resultados", wrap).innerHTML = `
        <div class="eq-imp-box" style="border-left:4px solid ${acidaNueva >= 0.95 ? col("--good") : acidaNueva >= 0.80 ? col("--warning") : col("--critical")}">
          <div class="ei-dim">1. Liquidez · Prueba ácida y Caja</div>
          <div class="ei-v">${f.N(acidaNueva, 2)}x <span class="chip ${acidaNueva >= 0.95 ? "ok" : acidaNueva >= 0.80 ? "av" : "no"}">Meta ≥ 0,95x</span></div>
          <div class="ei-d ${flujoCajaLibre >= 0 ? "pos" : "neg"}">Efecto caja neto: <b>${f.S(flujoCajaLibre)} M USD</b></div>
          <div class="mut" style="font-size:11px;margin-top:2px">Caja resultante: ${f.M(cajaNueva)} M (${f.N(diasCajaNuevo, 0)} días de egresos · antes ${f.N(acidaBase, 2)}x)</div>
        </div>
        <div class="eq-imp-box" style="border-left:4px solid ${evaNuevo >= 0 ? col("--good") : evaNuevo >= -2e6 ? col("--warning") : col("--critical")}">
          <div class="ei-dim">2. Rentabilidad · Creación de Valor (EVA)</div>
          <div class="ei-v">${f.S(evaNuevo)} M <span class="chip ${evaNuevo >= 0 ? "ok" : "no"}">ROIC ${f.P(roicNuevo, 1)}</span></div>
          <div class="ei-d ${deltaEva >= 0 ? "pos" : "neg"}">Mejora de EVA anual: <b>${f.S(deltaEva)} M USD/año</b></div>
          <div class="mut" style="font-size:11px;margin-top:2px">Spread ROIC − costo del capital: ${f.PP(roicNuevo - costoNeto, 1)} (WACC ${f.P(B.wacc, 1)}; ${f.P(costoNeto, 1)} neto del crédito sin costo de proveedores) · capital ${f.M(capNuevo)} M · hoy, 12 meses: EVA ${f.S(evaBase)} M</div>
        </div>
        <div class="eq-imp-box" style="border-left:4px solid ${z2Nuevo >= 5.85 ? col("--good") : z2Nuevo >= 4.35 ? col("--warning") : col("--critical")}">
          <div class="ei-dim">3. Solvencia · Altman Z″ y Fondeo</div>
          <div class="ei-v">${f.N(z2Nuevo, 2)} <span class="chip ${z2Nuevo >= 5.85 ? "ok" : z2Nuevo >= 4.35 ? "av" : "no"}">${z2Nuevo >= 5.85 ? "Zona segura" : z2Nuevo >= 4.35 ? "Zona gris" : "Zona crítica"}</span></div>
          <div class="ei-d ${provActNuevo <= 0.55 ? "pos" : "neg"}">Proveedores / Activo: <b>${f.P(provActNuevo, 1)}</b> (meta ≤ 55 %)</div>
          <div class="mut" style="font-size:11px;margin-top:2px">Altman Z″ actual: ${f.N(z2Base, 2)} · Prov/Activo actual: ${f.P(provActBase, 1)}</div>
        </div>
        <div class="eq-imp-box" style="border-left:4px solid ${dso <= 80 ? col("--good") : dso <= 95 ? col("--warning") : col("--critical")}">
          <div class="ei-dim">4. Riesgo de Crédito y Exposición</div>
          <div class="ei-v">${f.M(credNuevo)} M <span class="chip ${dso <= 80 ? "ok" : dso <= 95 ? "av" : "no"}">${dso} días</span></div>
          <div class="ei-d ${libCred >= 0 ? "pos" : "neg"}">Capital liberado de la calle: <b>${f.S(libCred)} M USD</b></div>
          <div class="mut" style="font-size:11px;margin-top:2px">Reducción estimada de incobrabilidad anual: +${f.K(moraAhorrada)} mil USD</div>
        </div>`;

      // Diagnóstico automático de gobernanza sobre tensiones entre pilares
      const avisos = [];
      if (flujoCajaLibre < -1.5e6) avisos.push(`<b>Tensión de Liquidez:</b> desendeudarse con proveedores tan rápido sin bajar antes DSO o stock consume ${f.M(-flujoCajaLibre)} M de caja. Acompañalo con reducción de inventario o cobranza.`);
      if (provActNuevo > 0.55) avisos.push(`<b>Alerta de Solvencia:</b> los proveedores siguen financiando el ${f.P(provActNuevo, 1)} del activo (por encima del tope de 55 %); eso encarece el costo implícito de compra.`);
      if (evaNuevo >= 0 && acidaNueva >= 0.95 && z2Nuevo >= 5.85 && dso <= 80) {
        avisos.push(`<b>Equilibrio Óptimo Alcanzado:</b> esta combinación cumple simultáneamente las metas de Liquidez (ácida ≥ 0,95x), Rentabilidad (EVA positivo), Solvencia (Z″ ≥ 5,85) y Riesgo (DSO ≤ 80 días), creando <b>${f.S(deltaEva)} M USD</b> de valor adicional para los dueños.`);
      }
      UI.$("#sim-diagnostico", wrap).innerHTML = avisos.length
        ? `<div class="aviso ${evaNuevo >= 0 && acidaNueva >= 0.95 && z2Nuevo >= 5.85 ? "info" : ""}" style="margin:0">${avisos.join("<br>")}</div>`
        : `<div class="nota">Mové los deslizadores para probar cómo una política comercial, de compras o de estructura impacta en simultáneo sobre la caja, el EVA y la solvencia.</div>`;
    };

    [sDso, sDio, sDpo, sMg, sEst].forEach(s => s.oninput = recalcular);
    UI.$("#sim-reset", wrap).onclick = () => {
      sDso.value = dsoBase; sDio.value = dioBase; sDpo.value = dpoBase; sMg.value = 0; sEst.value = estBasePct.toFixed(1);
      recalcular();
    };
    UI.$("#sim-enviar-doa", wrap).onclick = async () => {
      if (!ultSim) return;
      try {
        await api("/api/agentes/propuestas", {
          method: "POST",
          body: {
            puesto: "gaf",
            titulo: `Meta de Equilibrio: DSO ${ultSim.dso}d · Stock ${ultSim.dio}d · DPO ${ultSim.dpo}d · Estructura ${f.N(ultSim.estPct * 100, 1)}%`,
            detalle: `Simulación de Equilibrio Corporativo sobre cierre ${B.mes}: Prueba ácida proyectada ${f.N(ultSim.acidaNueva, 2)}x, EVA anual ${f.S(ultSim.evaNuevo)} M USD (mejora de ${f.S(ultSim.deltaEva)} M USD), Altman Z″ ${f.N(ultSim.z2Nuevo, 2)} y Proveedores/Activo ${f.P(ultSim.provActNuevo, 1)}.`,
            regla_doa: "Política de Equilibrio Liquidez-Rentabilidad-Solvencia (Directorio)",
            aprueba: "Directorio (Socios)",
            monto_usd: Math.abs(ultSim.flujoCajaLibre),
            impacto_eva_usd: ultSim.deltaEva
          }
        });
        toast("Propuesta enviada a la Bandeja de Decisiones (Gobernanza DoA).");
        if (UI.cargarPulso) UI.cargarPulso();
      } catch (e) { toast(e.message); }
    };
    recalcular();
    return wrap;
  }

  UI.vista({
    id: "equilibrio", grupo: "Dirección", modulo: "equilibrio", titulo: "Equilibrio financiero y riesgo", icono: "check", filtros: [],
    sub: "Balance continuo entre Liquidez, Rentabilidad y Solvencia administrando el riesgo con reglas de gobernabilidad (DoA)",
    render: async root => {
      if (!A) A = await api("/api/equilibrio/tablero");
      const I = A.indicadores, R = A.resumen;
      const tot = e => Object.values(R).reduce((s, d) => s + d[e], 0);
      const dimFiltro = ctx.eqDim || "Todas";

      // 1. Resumen ejecutivo de los 4 pilares (interactivo: permite filtrar por dimensión)
      const pilGrid = el(`<div class="eq-pilares"></div>`);
      A.dimensiones.forEach(d => {
        const rd = R[d], totalD = rd.ok + rd.av + rd.no + rd.nd;
        const estD = rd.no > 0 ? "no" : rd.av > 0 ? "av" : "ok";
        const c = el(`<div class="eq-pilar-card ${dimFiltro === d ? "activo" : ""}">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <span style="font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--text-2)">${esc(d)}</span>
            ${chip(estD)}
          </div>
          <div style="font-size:23px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums">${rd.ok} de ${totalD} <span class="mut" style="font-size:13px;font-weight:500">en meta</span></div>
          <div class="mut" style="font-size:11.5px;margin-top:3px">${esc(DIMTXT[d])}</div>
          <div style="margin-top:8px;font-size:11px;color:var(--accent);font-weight:600">${dimFiltro === d ? "✓ Filtrado (clic para ver todos)" : "Filtrar pilar →"}</div>
        </div>`);
        c.onclick = () => { ctx.eqDim = (ctx.eqDim === d ? null : d); UI.rutear(); };
        pilGrid.append(c);
      });
      root.append(pilGrid);

      if (A.aviso_erp) root.append(el(`<div class="aviso">${esc(A.aviso_erp)}</div>`));

      // 2. Simulador Interactivo de Equilibrio (Liquidez ↔ Rentabilidad ↔ Solvencia ↔ Riesgo)
      const simCard = card(
        "Simulador Interactivo de Equilibrio y Creación de Valor",
        `Conectado al último balance cerrado (${f.mes(A.cerrado)}). Probá cómo cada decisión operativa impacta simultáneamente en la Caja (Liquidez), el EVA (Rentabilidad), el Altman Z″ (Solvencia) y la Exposición (Riesgo), y elevá el acuerdo al Directorio.`,
        armarSimulador(A.base_simulador)
      );
      root.append(simCard);

      // 3. Tablero detallado de los 18 indicadores con su serie de 24 meses y su ficha de Gobernanza DoA
      const dimsMostrar = dimFiltro !== "Todas" && A.dimensiones.includes(dimFiltro) ? [dimFiltro] : A.dimensiones;
      const f2 = el(`<div class="fila ${dimsMostrar.length === 1 ? "" : "f2"}"></div>`);
      dimsMostrar.forEach(d => f2.append(bloque(d, I.filter(x => x.dim === d))));
      root.append(f2);

      root.append(el(`<p class="mut" style="font-size:12px">${esc(A.metodo)} ${esc(A.fuente_metas)} Foto de lo real del ${String(A.foto).replace("T", " ").slice(0, 16)}.</p>`));
    }
  });
  UI.onCtx(() => { A = null; });
})();
