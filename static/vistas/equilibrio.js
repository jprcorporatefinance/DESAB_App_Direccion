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
    Rentabilidad: "¿La operación rinde por encima del WACC y crea valor económico (EVA > 0)?",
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
      // fórmula única (altman.py): la base es el Z″ oficial del mes; la simulación le suma la variación con los mismos pesos
      const AL = B.altman || { constante: 3.25, pesos: { X1: 6.56, X2: 3.26, X3: 6.72, X4: 1.05 } };
      const zpp = (ac, pas, act, pn, ebit) => AL.constante + AL.pesos.X1 * ((ac - pas) / act) + AL.pesos.X2 * (pn / act) + AL.pesos.X3 * (ebit / act) + AL.pesos.X4 * (pn / pas);
      const nc = B.creditos_nc || 0;
      const z2Crudo = zpp(B.caja + B.creditos + B.otros_cred - nc + B.stock, B.pasivo, B.activo, B.pn, B.ebit_12m);
      const z2Base = B.z2 != null ? B.z2 : z2Crudo;
      const z2Nuevo = z2Base + (zpp(acNuevo - nc, pasivoNuevo, activoNuevo, pnNuevo, ebitNuevo) - z2Crudo);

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
          <div class="mut" style="font-size:11px;margin-top:2px">Altman Z″ actual: ${f.N(z2Base, 2)} <span title="${(B.altman || {}).formula || ''}">(${(B.altman || {}).etiqueta || 'Altman Z″'})</span> · Prov/Activo actual: ${f.P(provActBase, 1)}</div>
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
      // el WACC del texto sale del cálculo (el del Pentágono, costo efectivo medido), no escrito a mano (auditoría 24/11/2026)
      if (A.base_simulador && A.base_simulador.wacc != null) DIMTXT.Rentabilidad = `¿La operación rinde por encima del WACC (${f.P(A.base_simulador.wacc, 2)}, EJ${String((A.base_simulador.ej_eva || 0) % 100).padStart(2, "0")}) y crea valor económico (EVA > 0)?`;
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

/* Plan de equilibrio en tres etapas (nov-26 → jun-27 → ene-28 → jun-28): el óptimo entre liquidez, rentabilidad y solvencia cargado
   en el presupuesto (versiones EJ27 y EJ28), el cash flow directo de 24 meses, las cantidades (unidades por rubro y medida, stock y
   compras), la dotación y el control de lo real contra el plan aprobado. «Actualizar» trae lo real; «Re-optimizar» vuelve a buscar el óptimo. */
(function () {
  const { api, el, card, grafDiv, kpis, tabla, pestanas, f, esc, toast } = UI;
  let P = null, tab = "resumen", filRub = "Todos";
  const NOM = { liq: "Liquidez corriente", acida: "Prueba ácida", caja_dias: "Caja en días de egresos", pn_activo: "Patrimonio / activo",
    prov_activo: "Proveedores / activo", deuda_ebitda: "Deuda financiera / EBITDA", z2: "Altman Z″", ebit_pct: "EBIT / ventas", dso: "Días de cobro (cuenta corriente)", spread: "ROIC − WACC (12 meses)", eva12: "EVA de 12 meses" };
  const U = { liq: "x", acida: "x", caja_dias: "d", pn_activo: "%", prov_activo: "%", deuda_ebitda: "x", z2: "x", ebit_pct: "%", dso: "d", spread: "%", eva12: "M" };
  const fx = (v, u) => v == null ? "–" : u === "%" ? f.P(v, 1) : u === "d" ? f.N(v, 0) + " d" : u === "M" ? f.M(v, 2) + " M" : f.N(v, 2);
  const MED = { "Lts.": "litros", "Kgs.": "kilos", "Tn.": "toneladas", "Bls.": "bolsas", "BBAG": "big bags", "Unid.": "unidades", "Pack": "packs", "KIT": "kits", "Caja": "cajas", "Sobre": "sobres", "VEJIG": "vejigas", "Grs.": "gramos" };
  const porMes = reg => { const o = {}; (reg || []).forEach(r => o[r.index || r.ym] = r); return o; };
  const sumaEn = (ms, e, fn) => ms.filter(m => m >= e.desde && m <= e.hasta).reduce((a, m) => a + (fn(m) || 0), 0);

  async function cargar(forzar) { if (!P || forzar) P = await api("/api/equilibrio/plan"); return P; }
  function vigilar(msg) {
    const t = setInterval(async () => { const e = (await api("/api/equilibrio/plan/estado")).estado; toast(e.paso || msg, 4500);
      if (!e.corriendo) { clearInterval(t); if (e.error) toast("Error: " + e.error, 8000); else { P = null; UI.rutear(); toast("Plan recalculado."); } } }, 6000);
  }
  function botones() {
    const w = el('<div style="display:flex;gap:8px;flex-wrap:wrap"></div>');
    const b1 = el('<button class="btn pri" title="Lee el ERP (sólo lectura): balance, resultados y kardex; rehace lo real de las versiones EJ27 y EJ28 y compara con el plan">Actualizar con lo real</button>');
    const b2 = el('<button class="btn" title="Vuelve a buscar el óptimo con lo real de hoy (5 a 10 minutos)">Re-optimizar</button>');
    b1.onclick = async () => { b1.disabled = true; toast("Leyendo el ERP y el kardex: unos minutos…", 8000);
      try { const r = await api("/api/equilibrio/plan/actualizar", { method: "POST" }); toast(r.pasos.map(p => (p.ok ? "✓ " : "✕ ") + p.paso + ": " + p.detalle).join(" · "), 9000); P = null; UI.rutear(); } catch (e) { toast(e.message); }
      b1.disabled = false; };
    b2.onclick = async () => { try { await api("/api/equilibrio/plan/optimizar", { method: "POST", body: {} }); toast("Buscando el óptimo…"); vigilar("Optimizando…"); } catch (e) { toast(e.message); } };
    w.append(b1, b2); return w;
  }

  // ---------------------------------------------------------------- Resumen
  function resumen(root) {
    const pl = P.plan, T = P.T, Tm = porMes(T), fin = P.meses[P.meses.length - 1], d = pl.decision;
    const ev = (m, k) => (Tm[m] || {})[k];
    const divTot = d.div[0] * P.meses.filter(m => m >= P.etapas[0].desde && m <= P.etapas[0].hasta).length / 12 + d.div[1] * 7 / 12 + d.div[2] * 5 / 12;
    root.innerHTML = kpis([
      { l: "EVA nov-26 → jun-28", v: f.M(pl.eva) + " M", s: "sin el plan " + f.M(pl.eva_sin_plan) + " M", vc: pl.eva >= 0 ? "pos" : "neg" },
      { l: "EVA de 12 meses a jun-28", v: f.M(ev(fin, "eva12")) + " M", s: "ROIC − WACC " + f.PP(ev(fin, "spread")) },
      { l: "Prueba ácida jun-28", v: f.N(ev(fin, "acida"), 2), s: "hoy " + f.N(pl.objetivos.acida.actual, 2) + " · meta ≥ 0,95" },
      { l: "Proveedores / activo jun-28", v: f.P(ev(fin, "prov_activo")), s: "hoy " + f.P(pl.objetivos.prov_activo.actual) + " · meta ≤ 55 %" },
      { l: "Patrimonio / activo jun-28", v: f.P(ev(fin, "pn_activo")), s: "hoy " + f.P(pl.objetivos.pn_activo.actual) + " · meta ≥ 28 %" },
      { l: "Deuda bancaria máxima", v: f.M(Math.max(...T.map(r => r["Deudas financieras"]))) + " M", s: "línea 8,10 M" },
      { l: "Dividendos del plan", v: f.M(divTot) + " M", s: "etapas 2 y 3" },
      { l: "Real hasta", v: f.mes(P.real_hasta), s: "base: " + esc(pl.base_nombre || "").slice(0, 40) }]);
    const f1 = el('<div class="fila f3"></div>');
    P.etapas.forEach((e, k) => {
      const pe = P.por_etapa[k];
      const dec = [`Días de cobro: −${f.N(d.cobro[k] * 10)} días sobre el perfil (acumulado)`, `Días de inventario: −${f.N(d.inventario[k] * 15)} días (acumulado)`,
        `Días de proveedores: ${d.prov[k] > 0 ? "+" : ""}${f.N(d.prov[k])} días (${d.prov[k] < 0 ? "pagar antes, a precio de contado" : d.prov[k] > 0 ? "más plazo" : "sin cambio"})`,
        `Dividendos: ${f.M(d.div[k])} M por año`,
        k === 0 ? "Palancas que no cuestan liquidez: precio por plazo, pedido mínimo, tasa del proveedor, tres plazas, estructura, mora, fiscal, capital no operativo, automatización y flexibilidad"
          : k === 1 ? "Prima de iliquidez: estados auditados y pacto de socios (−1 pp de WACC en 12 meses)" : `Crecimiento de la venta de EJ28: ${f.P(d.crec28, 1)}`];
      const ind = ["acida", "caja_dias", "prov_activo", "pn_activo", "deuda_ebitda", "z2"].map(i => {
        const o = pl.objetivos[i], v = ev(e.hasta, i), ok = o ? (o.sentido === ">=" ? v >= o.etapas[k] - 1e-9 : v <= o.etapas[k] + 1e-9) : true;
        return `<tr><td>${NOM[i]}</td><td class="${ok ? "pos" : "neg"}">${fx(v, U[i])}</td><td class="mut">${o ? (o.sentido === ">=" ? "≥ " : "≤ ") + fx(o.etapas[k], U[i]) : ""}</td></tr>`; }).join("");
      f1.append(card(esc(e.nombre), `${f.mes(e.desde)} → ${f.mes(e.hasta)} · ${esc(e.foco)}`,
        `<ul class="t2" style="margin:0 0 8px 16px;padding:0;font-size:12.5px">${dec.map(x => `<li>${esc(x)}</li>`).join("")}</ul>
         <table class="t"><thead><tr><th>Al cierre de ${f.mes(e.hasta)}</th><th>Plan</th><th>Objetivo</th></tr></thead><tbody>${ind}
         <tr><td>EVA de la etapa</td><td class="${pe.eva >= 0 ? "pos" : "neg"}">${f.M(pe.eva)} M</td><td></td></tr></tbody></table>`));
    });
    root.append(f1);
    const g = grafDiv("alto"), ms = P.meses;
    root.append(card("El triángulo mes a mes", "Cada vértice dividido por su meta: 1 = en la meta, arriba de 1 = mejor. Liquidez: prueba ácida ÷ 0,95; solvencia: 55 % ÷ proveedores/activo; rentabilidad: ROIC ÷ WACC de 12 meses.", g));
    setTimeout(() => G.lineas(g, { x: ms.map(f.mes), unidad: "x", etiquetas: false, hoy: P.real_hasta ? ms.indexOf(P.real_hasta) : null, hoyTxt: "último real",
      series: [{ n: "Liquidez", d: T.map(r => r.acida / 0.95), slot: 0 }, { n: "Solvencia", d: T.map(r => 0.55 / r.prov_activo), slot: 2 },
        { n: "Rentabilidad", d: T.map(r => r.spread == null ? null : (r.spread + r.wacc) / r.wacc), slot: 4 }], limite: { n: "Meta", v: 1 } }), 0);
    root.append(el(`<p class="mut" style="font-size:12px">Optimizado el ${String(pl.generado).replace("T", " ").slice(0, 16)} por ${esc(pl.usuario)} sobre «${esc(pl.base_nombre)}» (${pl.evaluaciones} evaluaciones del presupuesto de dos años). Versiones en Presupuesto: EJ27 n.º ${pl.versiones["2027"]} y EJ28 n.º ${pl.versiones["2028"]}. Supuesto de elasticidad: ${f.P(pl.elasticidad, 1)} de la venta de insumos por cada 10 días menos de plazo (a validar con Comercial).</p>`));
  }

  // ---------------------------------------------------------------- Triángulo
  function triangulo(root) {
    const T = P.T, ms = P.meses, pl = P.plan, sp = porMes(P.sin_plan_T);
    const fila = el('<div class="fila f2"></div>');
    ["acida", "liq", "caja_dias", "prov_activo", "pn_activo", "deuda_ebitda", "z2", "spread", "ebit_pct", "dso"].forEach(i => {
      const o = pl.objetivos[i], g = grafDiv();
      const fam = ["acida", "liq", "caja_dias"].includes(i) ? "Liquidez" : ["prov_activo", "pn_activo", "deuda_ebitda", "z2"].includes(i) ? "Solvencia" : i === "dso" ? "Riesgo" : "Rentabilidad";
      fila.append(card(`${fam} · ${NOM[i]}`, o ? `Objetivo por etapa: ${o.etapas.map((v, j) => "E" + (j + 1) + " " + (o.sentido === ">=" ? "≥ " : "≤ ") + fx(v, U[i])).join(" · ")} · meta ${fx(o.meta, U[i])}` : "Se informa: no es restricción del plan", g));
      setTimeout(() => G.lineas(g, { x: ms.map(f.mes), unidad: U[i] === "%" ? "%" : U[i] === "d" ? "d" : "x", etiquetas: false, hoy: P.real_hasta ? ms.indexOf(P.real_hasta) : null, hoyTxt: "último real",
        series: [{ n: "Con el plan", d: T.map(r => r[i]), slot: 0 }, { n: "Sin el plan", d: ms.map(m => (sp[m] || {})[i] ?? null), slot: 6, punteada: true }],
        limite: o ? { n: "Meta", v: o.meta } : null }), 0);
    });
    root.append(fila);
  }

  // ---------------------------------------------------------------- Presupuesto
  const ERL = ["Ventas", "Costo de ventas", "Margen bruto", "Bonificaciones y recuperos", "Estructura", "EBITDA", "Amortizaciones", "EBIT", "Resultados financieros", "Impuesto a las ganancias", "Resultado neto"];
  function presupuesto(root) {
    const pe = P.por_etapa, E = porMes(P.estados.er), T = porMes(P.T), ms = P.meses;
    root.append(card("Estado de resultados por etapa", "Millones de USD. La etapa 1 arranca en el primer mes que se puede decidir; jul–oct 26 son reales o están en curso.",
      tabla([{ t: "", k: "n" }, ...pe.map((e, j) => ({ t: esc(e.nombre) + `<br><span class="mut">${f.mes(e.desde)}–${f.mes(e.hasta)}</span>`, k: "e" + j, fmt: v => f.M(v), signo: true }))],
        [...ERL.map(k => ({ n: k, ...Object.fromEntries(pe.map((e, j) => ["e" + j, e.er[k]])) })), { n: "EVA", ...Object.fromEntries(pe.map((e, j) => ["e" + j, e.eva])) }],
        { tot: r => ["Margen bruto", "EBIT", "Resultado neto", "EVA"].includes(r.n) })));
    const cols = [{ t: "Millones de USD", k: "n" }, ...ms.map(m => ({ t: f.mes(m) + (P.real_hasta && m <= P.real_hasta ? " ✓" : ""), k: m, fmt: v => f.M(v, 1), signo: true }))];
    const filas = ERL.map(k => ({ n: k, ...Object.fromEntries(ms.map(m => [m, (E[m] || {})[k]])) }));
    filas.push({ n: "EVA", ...Object.fromEntries(ms.map(m => [m, (T[m] || {}).eva])) });
    root.append(card("Estado de resultados mes a mes (24 meses)", "✓ = mes real cerrado (costo de ventas por kardex). Son las versiones EJ27 y EJ28 del presupuesto.", tabla(cols, filas, { tot: r => ["Margen bruto", "EBIT", "Resultado neto", "EVA"].includes(r.n) })));
    const B = porMes(P.estados.balance), D = porMes(P.estados.dias);
    const BL = ["Disponibilidades", "Créditos por ventas", "Otros créditos", "Bienes de cambio", "Bienes de uso netos", "Inversiones", "Activo", "Deudas comerciales", "Deudas financieras", "Deudas fiscales", "Otras deudas", "Pasivo", "Patrimonio neto"];
    const cd = [{ t: "Días", k: "n" }, ...ms.map(m => ({ t: f.mes(m), k: m, fmt: v => f.N(v) }))];
    root.append(card("Situación patrimonial al cierre de cada mes", "Millones de USD.", tabla(cols, BL.map(k => ({ n: k, ...Object.fromEntries(ms.map(m => [m, (B[m] || {})[k]])) })), { tot: r => ["Activo", "Pasivo", "Patrimonio neto"].includes(r.n) })));
    root.append(card("Días de capital de trabajo", "Saldo ÷ 12 meses de venta (cobro) o de costo (inventario y proveedores) × 365.", tabla(cd, ["cobro", "inventario", "proveedores"].map(k => ({ n: "Días de " + k, ...Object.fromEntries(ms.map(m => [m, (D[m] || {})[k]])) })))));
  }

  // ---------------------------------------------------------------- Cash flow
  function flujo(root) {
    const F = P.flujo, ms = P.meses, Fm = porMes(F), g = grafDiv("alto");
    root.append(card("Cash flow directo: de dónde viene y a dónde va cada dólar", "Millones de USD por mes. Las barras son los movimientos; la línea, la caja al cierre. La deuda bancaria se toma sólo para sostener la caja mínima de 2,95 M.", g));
    const L = ["Cobranzas de clientes", "Pagos a proveedores", "Bonificaciones y otros ingresos cobrados", "Sueldos y gastos de estructura", "Impuestos pagados", "Inversiones en bienes de uso", "Intereses bancarios", "Otros (fiscales, otros créditos y deudas)", "Dividendos a los socios", "Toma (+) o cancelación (−) de deuda bancaria"];
    setTimeout(() => G.barras(g, { cats: ms.map(f.mes), apilado: true, etiquetas: false, series: L.map((k, i) => ({ n: k, d: ms.map(m => (Fm[m] || {})[k]), slot: i })), ref: { n: "Caja al cierre", d: ms.map(m => (Fm[m] || {})["Caja al cierre"]) } }), 0);
    const nombres = Object.keys(F[0] || {}).filter(k => k !== "index" && k !== "ym");
    const cols = [{ t: "Millones de USD", k: "n" }, ...P.etapas.map((e, j) => ({ t: esc(e.nombre), k: "e" + j, fmt: v => f.M(v), signo: true })), ...ms.map(m => ({ t: f.mes(m) + (P.real_hasta && m <= P.real_hasta ? " ✓" : ""), k: m, fmt: v => f.M(v, 1), signo: true }))];
    const filas = nombres.map(k => { const r = { n: k }; ms.forEach(m => r[m] = (Fm[m] || {})[k]);
      P.etapas.forEach((e, j) => r["e" + j] = k === "Caja al cierre" ? (Fm[e.hasta] || {})[k] : sumaEn(ms, e, m => (Fm[m] || {})[k])); return r; });
    root.append(card("Cash flow mes a mes y por etapa", "Directo: cobranzas y pagos salen de la venta y las compras del mes y de la variación de deudores y proveedores del presupuesto.", tabla(cols, filas, { tot: r => ["Flujo antes de financiamiento", "Variación de caja", "Caja al cierre"].includes(r.n) })));
  }

  // ---------------------------------------------------------------- Cantidades
  function cantidades(root) {
    const R = P.cantidades.rubro, rubs = ["Todos", ...new Set(R.map(r => r.rub))], ms = P.meses;
    root.append(pestanas(rubs.map(r => [r, r]), filRub, v => { filRub = v; UI.rutear(); }));
    const sel = R.filter(r => filRub === "Todos" || r.rub === filRub);
    const claves = [...new Set(sel.map(r => r.rub + "|" + r.medida))], filas = [];
    claves.forEach(c => { const [rub, med] = c.split("|"), by = {}; sel.filter(r => r.rub === rub && r.medida === med).forEach(r => by[r.ym] = r);
      [["vendidas", "Unidades a vender"], ["compras_u", "Unidades a comprar"], ["stock_u", "Stock al cierre"]].forEach(([k, q]) => {
        const o = { n: `${rub} · ${MED[med] || med}`, q };
        P.etapas.forEach((e, j) => o["e" + j] = k === "stock_u" ? (by[e.hasta] || {})[k] : sumaEn(ms, e, m => (by[m] || {})[k]));
        ms.forEach(m => o[m] = (by[m] || {})[k]); filas.push(o); }); });
    const cols = [{ t: "Rubro · medida", k: "n" }, { t: "", k: "q" }, ...P.etapas.map((e, j) => ({ t: esc(e.nombre), k: "e" + j, fmt: v => f.N(v) })), ...ms.map(m => ({ t: f.mes(m), k: m, fmt: v => f.N(v) }))];
    root.append(card("Plan de cantidades: vender, comprar y tener en stock", "Unidades físicas por rubro y unidad de medida. Venta del plan ÷ precio por unidad de cada plaza (kardex, 12 meses); stock = bienes de cambio del plan con la mezcla real del último cierre; compras = venta + variación del stock.", tabla(cols, filas, { alto: 560 })));
    const UN = P.cantidades.unitarios.filter(r => filRub === "Todos" || r.rub === filRub);
    root.append(card("Precios, costos y mezcla por unidad (últimos 12 meses del kardex)", "Lo que convierte dólares en unidades. Si cambian los precios en dólares, cambian las unidades, no el presupuesto en USD.",
      tabla([{ t: "Rubro", k: "rub" }, { t: "Medida", k: "medida", fmt: v => MED[v] || v }, { t: "Unidades 12 m", k: "cant", fmt: v => f.N(v) }, { t: "Venta 12 m (M)", k: "venta", fmt: v => f.M(v) },
        { t: "Precio USD/unidad", k: "precio", fmt: v => f.N(v, 2) }, { t: "Costo USD/unidad", k: "costo_u", fmt: v => f.N(v, 2) }, { t: "Margen", k: "precio", fmt: (v, r) => f.P(1 - r.costo_u / r.precio) }, { t: "Parte de la venta del rubro", k: "part", fmt: v => f.P(v) }], UN)));
    const V = P.cantidades.ventas.filter(r => filRub === "Todos" || r.rub === filRub), ents = [...new Set(V.map(r => r.ent))];
    const fp = ents.map(e => { const o = { ent: e }; P.etapas.forEach((et, j) => { const x = V.filter(r => r.ent === e && r.ym >= et.desde && r.ym <= et.hasta); o["e" + j] = x.reduce((a, r) => a + r.venta, 0); o["u" + j] = x.reduce((a, r) => a + r.unidades, 0); }); return o; });
    root.append(card("Venta por plaza y etapa", "M USD y unidades (todas las medidas del filtro sumadas: usar con un rubro elegido).",
      tabla([{ t: "Plaza o negocio", k: "ent" }, ...P.etapas.map((e, j) => ({ t: e.id + " M USD", k: "e" + j, fmt: v => f.M(v) })), ...P.etapas.map((e, j) => ({ t: e.id + " unidades", k: "u" + j, fmt: v => f.N(v) }))], fp)));
  }

  // ---------------------------------------------------------------- Estructura
  function estructura(root) {
    const D = P.dotacion, ms = P.meses, ents = [...new Set(D.map(r => r.ent))];
    const DR = P.dotacion_real || {}, ultR = Object.keys(DR).sort().pop(), real = ultR ? DR[ultR] : {};
    const filas = ents.map(e => { const by = {}; D.filter(r => r.ent === e).forEach(r => by[r.ym] = r); const o = { ent: e, tipo: (by[ms[0]] || {}).tipo || "", hoy: (by[ms[0]] || {}).personas, real: real[e] };
      P.etapas.forEach((et, j) => { o["p" + j] = (by[et.hasta] || {}).personas; o["c" + j] = sumaEn(ms, et, m => (by[m] || {}).costo_mes); o["v" + j] = sumaEn(ms, et, m => (by[m] || {}).venta); }); return o; });
    const tot = { ent: "Total", tipo: "" }; ["hoy", "real", "p0", "p1", "p2", "c0", "c1", "c2", "v0", "v1", "v2"].forEach(k => tot[k] = filas.reduce((a, r) => a + (r[k] || 0), 0)); filas.push(tot);
    root.append(card("Recursos de estructura: personas y costo por entidad", `Dotación del presupuesto (estimada desde sueldos ÷ costo por persona) menos las bajas de los ajustes al tope de estructura, contra la dotación real cargada${ultR ? " a " + f.mes(ultR) : ""} (Organización). Donde difieren, manda la real: corregir la versión del presupuesto. Costo en M USD por etapa, con aguinaldo.`,
      tabla([{ t: "Entidad", k: "ent" }, { t: "Tipo", k: "tipo" }, { t: "Personas reales" + (ultR ? " " + f.mes(ultR) : ""), k: "real", fmt: v => f.N(v) }, { t: "Personas del presupuesto jul-26", k: "hoy", fmt: v => f.N(v) }, ...P.etapas.map((e, j) => ({ t: "Personas a " + f.mes(e.hasta), k: "p" + j, fmt: v => f.N(v) })),
        ...P.etapas.map((e, j) => ({ t: "Costo " + e.id + " (M)", k: "c" + j, fmt: v => f.M(v) })), ...P.etapas.map((e, j) => ({ t: "Venta por persona " + e.id + " (mil)", k: "v" + j, fmt: (v, r) => r["p" + j] ? f.K(v / r["p" + j]) : "–" }))], filas, { tot: r => r.ent === "Total" })));
  }

  // ---------------------------------------------------------------- Real contra plan
  function control(root) {
    const C = P.real_vs_plan;
    if (!C.length) root.append(card("Real contra plan", "", `<p class="t2">Todavía no cerró ningún mes desde que se aprobó el plan. Cuando cierre uno, «Actualizar con lo real» lo trae y lo compara acá: ventas, EBIT, EVA, saldos, indicadores del triángulo y unidades.</p>`));
    else {
      const ks = [["ventas", "Ventas", "M"], ["ebit", "EBIT", "M"], ["eva", "EVA", "M"], ["Disponibilidades", "Caja", "M"], ["Créditos por ventas", "Deudores", "M"], ["Bienes de cambio", "Stock", "M"], ["Deudas comerciales", "Proveedores", "M"], ["Deudas financieras", "Bancos", "M"], ["acida", "Prueba ácida", "x"], ["prov_activo", "Proveedores/activo", "%"]];
      const filas = []; C.forEach(r => ks.forEach(([k, n, u]) => filas.push({ ym: r.ym, n, plan: r[k + "_plan"], real: r[k + "_real"], u })));
      root.append(card("Real contra plan, mes a mes", "Plan = foto congelada al optimizar. Real = ERP con el costo de ventas por kardex.",
        tabla([{ t: "Mes", k: "ym", fmt: v => f.mes(v) }, { t: "Concepto", k: "n" }, { t: "Plan", k: "plan", fmt: (v, r) => r.u === "M" ? f.M(v) : fx(v, r.u) }, { t: "Real", k: "real", fmt: (v, r) => r.u === "M" ? f.M(v) : fx(v, r.u) },
          { t: "Desvío", k: "real", fmt: (v, r) => v == null || r.plan == null ? "–" : r.u === "M" ? f.S(v - r.plan) : fx(v - r.plan, r.u), signo: true }], filas)));
    }
    const Q = (P.cantidades_real_vs_plan || []).filter(r => !r.error);
    if (Q.length) root.append(card("Unidades: real contra plan", "Vendidas, compradas y en stock por rubro y medida (kardex).",
      tabla([{ t: "Mes", k: "ym", fmt: v => f.mes(v) }, { t: "Rubro", k: "rub" }, { t: "Medida", k: "medida", fmt: v => MED[v] || v }, { t: "Vendidas plan", k: "vendidas_plan", fmt: v => f.N(v) }, { t: "Vendidas real", k: "vendidas_real", fmt: v => f.N(v) },
        { t: "Compradas plan", k: "compras_plan", fmt: v => f.N(v) }, { t: "Compradas real", k: "compras_real", fmt: v => f.N(v) }, { t: "Stock plan", k: "stock_plan", fmt: v => f.N(v) }, { t: "Stock real", k: "stock_real", fmt: v => f.N(v) }], Q, { alto: 520 })));
  }

  // ---------------------------------------------------------------- Por qué es un equilibrio
  function porque(root) {
    const pl = P.plan, s = pl.sombra || {}, fr = pl.frontera || [], Tf = P.T[P.T.length - 1];
    root.append(card("Por qué es un equilibrio y no un máximo", "",
      `<div class="t2" style="font-size:13px;line-height:1.55">
       <p><b>El objetivo es el valor; la liquidez y la solvencia son restricciones.</b> El plan maximiza el EVA de nov-26 a jun-28, menos el costo de la caja ociosa, sujeto a pisos de liquidez y de solvencia que suben etapa a etapa. Es la regla de Donaldson que recoge Van Horne: tomar riesgo de liquidez hasta que la probabilidad de quedarse sin caja iguala la tolerancia de la dirección.</p>
       <p><b>Maximizar uno solo destruye los otros.</b> Si se maximiza la liquidez, la caja ociosa rinde 3 % contra un WACC de ${A && A.base_simulador && A.base_simulador.wacc != null ? f.P(A.base_simulador.wacc, 2) : "todas las fuentes (ver Pentágono)"}. Si se maximiza la rentabilidad con crédito de proveedores, la mayor parte del capital queda en manos de un acreedor que lo retira primero. Si se maximiza la solvencia, no se reparte ni se crece aunque el capital ya rinda más que su costo.</p>
       <p><b>Lo que mejora los tres a la vez se hace primero</b> (etapa 1): cobrar antes, tener menos stock, cobrar el plazo y negociar la tasa. <b>Lo que obliga a elegir se dosifica</b> (etapas 2 y 3): la caja liberada paga proveedores a precio de contado, que suma solvencia y resta liquidez, o vuelve a los socios, que suma valor y resta patrimonio.</p></div>`));
    const fs = [["liquidez", "Sin las restricciones de liquidez"], ["solvencia", "Sin las restricciones de solvencia"], ["ambas", "Sin ninguna restricción (sólo rentabilidad)"]].filter(([k]) => s[k])
      .map(([k, n]) => ({ n, eva: s[k].eva, costo: s[k].costo, acida: s[k].T_fin.acida, prov: s[k].T_fin.prov_activo, caja: s[k].T_fin.caja_dias }));
    if (fs.length) root.append(card("Precio sombra de cada restricción", "Cuánto EVA (nov-26 → jun-28) se resigna por exigir cada familia de restricciones: el multiplicador de Lagrange de Hirschey, medido re-optimizando sin esa familia.",
      tabla([{ t: "Problema", k: "n" }, { t: "EVA", k: "eva", fmt: v => f.M(v) + " M" }, { t: "EVA que se gana sin la restricción", k: "costo", fmt: v => f.S(v) + " M", signo: true }, { t: "Ácida jun-28", k: "acida", fmt: v => f.N(v, 2) }, { t: "Proveedores/activo jun-28", k: "prov", fmt: v => f.P(v) }, { t: "Caja (días) jun-28", k: "caja", fmt: v => f.N(v) }],
        [{ n: "Plan (todas las restricciones)", eva: pl.eva, costo: 0, acida: Tf.acida, prov: Tf.prov_activo, caja: Tf.caja_dias }, ...fs])));
    if (fr.length) { const g = grafDiv(); root.append(card("Frontera: cuánto valor cuesta cada nivel de exigencia", "Objetivos de liquidez y solvencia al 0 %, 33 %, 67 % y 100 % del camino entre hoy y la meta. Cada punto es un óptimo.", g));
      setTimeout(() => G.lineas(g, { x: fr.map(r => f.P(r.escala, 0)), unidad: "M", series: [{ n: "EVA nov-26 → jun-28", d: fr.map(r => r.eva), slot: 0 }], xFmt: v => v, xTip: v => "Exigencia " + v,
        nota: j => `Prueba ácida jun-28 ${f.N(fr[j].acida, 2)} · proveedores/activo ${f.P(fr[j].prov_activo)} · patrimonio/activo ${f.P(fr[j].pn_activo)} · ${fr[j].brechas} objetivos sin cumplir` }), 0); }
    const B = pl.brechas || [];
    root.append(card("Objetivos que el óptimo no alcanza", "", B.length ? tabla([{ t: "Etapa", k: "etapa" }, { t: "Indicador", k: "id", fmt: v => NOM[v] || (v === "uso_linea" ? "Uso de la línea bancaria (máximo de la etapa)" : v === "linea_p10" ? "Deuda máxima en el escenario malo contra la línea" : v) },
      { t: "Plan", k: "valor", fmt: v => f.N(v, 3) }, { t: "Objetivo", k: "objetivo", fmt: v => f.N(v, 3) }], B) : "<p class='t2'>Ninguno: el plan cumple todos los objetivos de cada etapa.</p>"));
    const mc = pl.montecarlo || {};
    if (mc.s27) root.append(card("Riesgo de cada año del plan (Monte Carlo, 300 futuros)", "Venta ±14,6 %, margen ±0,6 pp, días de cobro ±10 % y de proveedores ±8 %.",
      tabla([{ t: "", k: "n" }, { t: "EJ27", k: "a" }, { t: "EJ28", k: "b" }], [["EVA P10", "eva_p10", "M"], ["EVA mediana", "eva_p50", "M"], ["Probabilidad de EVA > 0", "p_eva_pos", "%"], ["Deuda bancaria P90", "deuda_p90", "M"], ["Patrimonio mínimo P10", "pn_min_p10", "M"], ["Probabilidad de pasar la línea", "p_caja_min", "%"]]
        .map(([n, k, u]) => ({ n, a: u === "%" ? f.P(mc.s27[k]) : f.M(mc.s27[k]) + " M", b: u === "%" ? f.P(mc.s28[k]) : f.M(mc.s28[k]) + " M" })))));
  }

  UI.vista({
    id: "equilibrio/plan", grupo: "Dirección", modulo: "equilibrio", titulo: "Plan de equilibrio en tres etapas", icono: "calendario", filtros: [], despues: "equilibrio",
    sub: "El óptimo entre liquidez, rentabilidad y solvencia a jun-27, ene-28 y jun-28, cargado en el presupuesto y el cash flow con cantidades",
    render: async root => {
      await cargar();
      const cab = el('<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px"></div>');
      cab.append(pestanas([["resumen", "Resumen"], ["triangulo", "Triángulo"], ["presupuesto", "Presupuesto"], ["flujo", "Cash flow"], ["cantidades", "Cantidades"], ["estructura", "Estructura"], ["control", "Real vs plan"], ["porque", "Por qué es un equilibrio"]], tab, v => { tab = v; UI.rutear(); }), botones());
      root.append(cab);
      if (!P.plan) { root.append(card("Todavía no hay plan", "", "<p class='t2'>Tocá «Re-optimizar» para buscar el óptimo con lo real de hoy.</p>")); if (P.estado && P.estado.corriendo) vigilar("Optimizando…"); return; }
      const body = el("<div></div>"); root.append(body);
      ({ resumen, triangulo, presupuesto, flujo, cantidades, estructura, control, porque })[tab](body);
    }
  });
})();
