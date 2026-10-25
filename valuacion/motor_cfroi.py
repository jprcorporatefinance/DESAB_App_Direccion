"""Valuación por CFROI, el mapa de Bartley Madden (HOLT): informe «El mapa de Madden».

CFROI = TIR real que iguala los activos brutos en dólares corrientes con L flujos brutos y la liberación de los no depreciables:
    0 = − activos brutos + Σ(t=1..L) flujo bruto / (1 + CFROI)^t + no depreciables / (1 + CFROI)^L
Activos brutos = planta bruta en USD corrientes (stock inicial + altas en USD del día + revalúo, indexado por la inflación de EE.UU.)
               + alquileres capitalizados (VP del alquiler en L años a la tasa real de deuda) + no depreciables (capital invertido − bienes de uso netos).
Flujo bruto = NOPAT repetible + T × mín(intereses; EBIT) + amortizaciones + alquileres ± rentas monetarias acotadas a ±10 % (regla HOLT);
la tenencia de stock (ganancia FIFO) queda afuera.
Tasa real = tasa de mercado (25 % deuda, 75 % acciones, sin escudo fiscal) + riesgo país + tamaño + apalancamiento.
Valor = activos existentes (flujo que se apaga en la vida remanente + liberación del capital de trabajo) + inversiones futuras (reposición
y crecimiento, cada una al CFROI pronosticado con fade HOLT hacia el promedio de largo plazo) + no operativos − deuda.
Montos en millones de USD constantes del último cierre.
"""
from __future__ import annotations

from . import base as B

T = 0.35
DEF = dict(pi_e=0.023, spread_deuda=0.013, w_deuda=0.25, r2=0.30, lambda_vol=1.52, tamano=0.03, lev_max=0.013, lev_base=0.27, lev_tope=0.50,
           i_banco=0.07, cfroi_largo=0.06, g_largo=0.02, fade=0.10, nonop=6.5, horizonte=40, tasa=None, tope_monetario=0.10)


def ann(r, n):
    return (1 - (1 + r) ** -n) / r if abs(r) > 1e-12 else n


def cfroi(A, gcf, nda, L):
    f = lambda c: -A + gcf * ann(c, L) + nda / (1 + c) ** L
    lo, hi = -0.5, 1.0
    if f(lo) < 0:
        return None
    for _ in range(120):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if f(m) > 0 else (lo, m)
    return (lo + hi) / 2


def historia(R: dict, b: dict, p: dict) -> dict:
    vidas = {e: (v[1] / v[0]) for e, v in b["vida_obs"].items() if v[0]}
    L = max(3, round(sum(vidas.values()) / len(vidas))) if vidas else 12
    ejs = sorted(e for e in R if e >= 2013 and e in b["cierre"] and R[e]["K"] > 0.5)
    tc = b["tc_junio"]; c11 = b["cierre"][2011]
    rollG = (c11[0] + c11[2]) / tc[2011]
    rev = b["especiales"]["revaluo_2018_ars"][0] / tc.get(2018, 27.12)
    for e in range(2012, ejs[0]):
        rollG = rollG * (1 + B.PI_US.get(e, 0.02)) + b["altas_usd"].get(e, 0) + (rev if e == 2018 else 0)
    out, prevA = [], None
    for ej in ejs:
        x, c = R[ej], b["cierre"][ej]
        rollG = rollG * (1 + B.PI_US.get(ej, p["pi_e"])) + b["altas_usd"].get(ej, 0) + (rev if ej == 2018 else 0)
        bruto_ars, acum_ars = c[0] + c[2], c[1] + c[3]
        neto_ratio = (bruto_ars + acum_ars) / bruto_ars if bruto_ars else 0.5
        bu_usd = x["dias"]["bu"] * x["ventas"] / 365
        rent = b["alq_usd"].get(ej, 0.0)
        dep = b["amort_usd"].get(ej, 0.0) - (b["especiales"]["amort_acelerada_2020_ars"] / tc[2020] if ej == 2020 else 0)
        kd_real = (1 + x["kd"]) / (1 + p["pi_e"]) - 1
        leas = rent * ann(kd_real, L)
        nda = x["K"] - bu_usd
        A = rollG + leas + nda
        I = x["i_prov"] * x["Dprov"] + p["i_banco"] * max(x["banco"], 0)
        ebit = x["nopat_rep_aj"] / (1 - T)
        ts = T * max(0.0, min(I, ebit))
        base = x["nopat_rep_aj"] + ts + dep + rent
        K, nr = x["K"], x["norep"]
        monet = sum((nr.get(k) or 0) for k in ("Remedición en pesos", "Intereses en pesos", "Licuación de estructura")) * K
        tope = p["tope_monetario"] * abs(base)
        mcap = max(-tope, min(tope, monet))
        gcf = base + mcap
        gtot = x["nopat_aj"] + ts + dep + rent
        r_eq = (1 + x["rf"] + (1 - p["r2"]) * x["erp"]) / (1 + p["pi_e"]) - 1
        r_dt = (1 + x["rf"] + p["spread_deuda"]) / (1 + p["pi_e"]) - 1
        r_mkt = p["w_deuda"] * r_dt + (1 - p["w_deuda"]) * r_eq
        crp = x["embi"] * p["lambda_vol"]
        lev = (x["Dprov"] + max(x["banco"], 0)) / K
        dlev = p["lev_max"] * min(1, max(0, (lev - p["lev_base"]) / (p["lev_tope"] - p["lev_base"])))
        dr = r_mkt + crp + p["tamano"] + dlev
        out.append(dict(ej=ej, ventas=x["ventas"], K=K, Dprov=x["Dprov"], banco=x["banco"], bruto=rollG, neto_ratio=neto_ratio, leasing=leas, nda=nda, A=A,
                        dep_depr=rollG + leas, dep=dep, rent=rent, I=I, ts=ts, nopat_rep=x["nopat_rep_aj"], nopat=x["nopat_aj"], monet=monet, monet_cap=mcap,
                        tenencia=(nr.get("Tenencia de stock") or 0) * K, gcf=gcf, gcf_base=base, gcf_tot=gtot,
                        cfroi=cfroi(A, gcf, nda, L), cfroi_base=cfroi(A, base, nda, L), cfroi_tot=cfroi(A, gtot, nda, L),
                        roic=x["roic"], roic_rep=x["roic_rep"], eva=x["eva"], wacc=x["wacc"], ku=x["ku"], kd=x["kd"], i_prov=x["i_prov"], embi=x["embi"], rf=x["rf"], erp=x["erp"],
                        r_eq=r_eq, r_dt=r_dt, r_mkt=r_mkt, crp=crp, tamano=p["tamano"], dlev=dlev, lev=lev, dr=dr,
                        g_real=(A / prevA / (1 + B.PI_US.get(ej, p["pi_e"])) - 1) if prevA else None))
        prevA = A
    return dict(L=L, vidas=vidas, hist=out)


def fuentes_usos(H: list, b: dict) -> list:
    """Figura 3.2 de Madden: de dónde vino y a dónde fue la plata de cada ejercicio."""
    out = []
    for p_, h in zip(H, H[1:]):
        alt = b["altas_usd"].get(h["ej"], 0.0)
        gcf = h["nopat"] + h["ts"] + h["dep"]
        dnwc = h["nda"] - p_["nda"]; dprov = h["Dprov"] - p_["Dprov"]; dban = max(h["banco"], 0) - max(p_["banco"], 0)
        S = {"gcf": gcf, "deuda_nueva": max(dprov, 0) + max(dban, 0), "baja_nwc": max(-dnwc, 0), "venta_bu": max(-alt, 0)}
        U = {"capex": max(alt, 0), "aumento_nwc": max(dnwc, 0), "pago_deuda": max(-dprov, 0) + max(-dban, 0), "intereses": h["I"]}
        r = sum(S.values()) - sum(U.values())
        (U if r >= 0 else S)["otros"] = abs(r)
        out.append(dict(ej=h["ej"], S=S, U=U, ncr=gcf - alt - dnwc))
    return out


def valuar(R: dict, b: dict, caminos: dict, subsidio: dict, params: dict | None = None) -> dict:
    p = {**DEF, **{k: v for k, v in (params or {}).items() if v is not None}}
    if params and params.get("tasa") is not None:
        p["tasa"] = params["tasa"]
    Hd = historia(R, b, p); H = Hd["hist"]; L = Hd["L"]; x0 = H[-1]
    dep0, nda0, A0 = x0["dep_depr"], x0["nda"], x0["A"]; nsh = nda0 / A0
    RL = max(1, round(L * x0["neto_ratio"]))
    GCF0, C0 = x0["gcf"], x0["cfroi"]
    DR = p["tasa"] if p.get("tasa") is not None else x0["dr"]
    N = int(p["horizonte"])
    deuda = x0["Dprov"] + max(x0["banco"], 0) + x0["leasing"] * x0["neto_ratio"]
    uf = lambda c: (1 - nsh * (1 + c) ** -L) * c / (1 - (1 + c) ** -L) if abs(c) > 1e-9 else (1 - nsh) / L

    def motor(cp, gp, dr, detalle=False):
        pv_ex, fl = 0.0, []
        for t in range(1, RL + 1):
            f = GCF0 * (1 - (t - 1) / RL) * uf(cp[t]) / uf(C0) + nda0 / RL
            fl.append(f); pv_ex += f / (1 + dr) ** t
        GA, vint, pv_fut, filas = A0, [], 0.0, []
        for t in range(1, N + 1):
            GA *= 1 + gp[t]
            I = GA - A0 * max(0, 1 - t / RL) - sum(i for s, i in vint if t - s < L)
            pvp = sum(I * uf(cp[min(N, t + k)]) / (1 + dr) ** k for k in range(1, L + 1)) + I * nsh / (1 + dr) ** L
            npv = pvp - I; pv_fut += npv / (1 + dr) ** t; vint.append((t, I))
            if detalle:
                filas.append(dict(t=t, c=cp[t], g=gp[t], GA=GA, I=I, npv=npv, pv=npv / (1 + dr) ** t))
        firma = pv_ex + pv_fut + p["nonop"]
        r = dict(pv_ex=pv_ex, pv_fut=pv_fut, nonop=p["nonop"], firma=firma, deuda=deuda, equity=firma - deuda,
                 pct_future=(pv_fut / (firma - p["nonop"])) if abs(firma - p["nonop"]) > 1e-9 else None)
        if detalle:
            r.update(filas=filas, flujos_existentes=fl)
        return r

    def fade(c5, desde):
        d, c = {}, c5
        for t in range(desde, N + 2):
            c += p["fade"] * (p["cfroi_largo"] - c); d[t] = c
        return d

    def camino(cl, gl, con_fade=True, gfin=None):
        cp = {i + 1: c for i, c in enumerate(cl)}; gp = {i + 1: g for i, g in enumerate(gl)}
        cp.update(fade(cl[-1], len(cl) + 1) if con_fade else {t: cl[-1] for t in range(len(cl) + 1, N + 2)})
        g = gl[-1]
        for t in range(len(gl) + 1, N + 2):
            if gfin is None:
                g += p["fade"] * (p["g_largo"] - g)
            gp[t] = g if gfin is None else gfin
        return cp, gp

    # C1–C5 desde los caminos del APV (USD nominales → dólares de hoy)
    TR = {}
    for k, filas in caminos.items():
        tr, Ap = [], A0
        for f in filas:
            infl = (1 + p["pi_e"]) ** f["t"]
            A = dep0 + (f["K"] / infl - (x0["K"] - nda0))
            nda = A - dep0
            gcf = (f["NOP"] + T * max(0, min(f["Int"], f["EBIT"]))) / infl + x0["dep"] + x0["rent"]
            tr.append(dict(t=f["t"], A=A, nda=nda, gcf=gcf, c=cfroi(A, gcf, nda, L), g=A / Ap - 1)); Ap = A
        TR[k] = tr
    ig, pl = TR["igual"], TR["plan"]
    casos = {"igual": camino([y["c"] for y in ig], [y["g"] for y in ig], False, ig[-1]["g"]),
             "fade_holt": camino([y["c"] for y in ig], [y["g"] for y in ig]),
             "plan": camino([y["c"] for y in pl], [y["g"] for y in pl])}
    res = {k: motor(*v, DR, True) for k, v in casos.items()}

    def linea(c5, dr):
        cl = [C0 + (c5 - C0) * i / 4 for i in range(5)]
        return motor(*camino(cl, [p["g_largo"]] * 5), dr)["equity"]

    def resolver(obj, dr=DR):
        lo, hi = -0.05, 0.8
        for _ in range(60):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if linea(m, dr) < obj else (lo, m)
        return (lo + hi) / 2
    sub = subsidio.get("igual", 0.0)
    pn_libros = p.get("pn_libros", 12.5)
    lin = {"cero": resolver(0), "libros": resolver(pn_libros), "cero_sub": resolver(-sub), "libros_sub": resolver(pn_libros - sub)}
    sens = []
    for d in (-0.085, -0.065, -0.045, -0.025, 0.0, 0.015, 0.035):
        dr = DR + d
        sens.append(dict(tasa=dr, **{k: motor(*v, dr)["equity"] for k, v in casos.items()}, linea_cero=resolver(0, dr)))
    control = motor({t: C0 for t in range(1, N + 2)}, {t: 0.0 for t in range(1, N + 2)}, C0)["equity"]
    # crecimiento sostenible del último ejercicio (Madden, cap. 7); sin dividendos relevados
    sg = []
    for h in H[-2:]:
        P = h["gcf"] - h["I"]; Rr = h["dep_depr"] / L
        d = h["Dprov"] + max(h["banco"], 0) + h["leasing"] * h["neto_ratio"]
        E = h["bruto"] * h["neto_ratio"] + h["leasing"] * h["neto_ratio"] + h["nda"] - d
        DE = d / E if E > 0 else None
        dD = DE * (P - Rr) if DE else 0.0
        sg.append(dict(ej=h["ej"], P=P, R=Rr, dD=dD, E=E, DE=DE, g=(P - Rr + dD) / (h["A"] - (P - Rr + dD)), g_real=h["g_real"]))
    return dict(L=L, RL=RL, vidas=Hd["vidas"], A0=A0, dep0=dep0, nda0=nda0, GCF0=GCF0, C0=C0, DR=DR, DR_calculada=x0["dr"], deuda=deuda, params=p,
                hist=H, trayectorias=TR, res=res, linea=lin, sens=sens, control_tasa_igual_cfroi=control, sostenible=sg,
                fuentes_usos=fuentes_usos(H, b), caminos={k: {"c": [v[0][t] for t in range(1, N + 1)], "g": [v[1][t] for t in range(1, N + 1)]} for k, v in casos.items()},
                subsidio=subsidio, metodo=__doc__.strip())
