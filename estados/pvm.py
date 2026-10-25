"""Precio, volumen y elasticidad de las ventas, desde las facturas del ERP (cbtes / cbtesitems).

Ventas en dólares de cada artículo y mes:
  - facturas en dólares: cantidad × precio unitario en dólares (ImporteUnitarioM2);
  - facturas en pesos: importe neto (o cantidad × precio unitario) ÷ tipo de cambio del comprobante.
Las notas de crédito restan (vienen con cantidad o importe negativo).

Descomposición del cambio de ventas entre dos períodos (exacta, artículo por artículo):
  precio   = Σ (p1 − p0) × q1          artículos que se vendieron en los dos períodos
  volumen  = Σ (q1 − q0) × p0          ídem (incluye el cambio de mezcla entre artículos)
  nuevos   = Σ ventas1                 artículos que no se vendieron en el período base
  bajas    = − Σ ventas0               artículos que dejaron de venderse
  ajustes  = Δ notas de crédito y conceptos sin artículo, y artículos con cantidad neta negativa
Precio + volumen + nuevos + bajas + ajustes = cambio de las ventas facturadas.

Elasticidad precio (log-log, ln q = β ln p + ...):
  - por familia: panel mensual de artículos con efectos fijos de artículo y de mes calendario
    (cada mes de cada año): β mide cuánto cambia la cantidad de un artículo cuando su precio
    cambia frente al resto de la familia en el mismo mes. Se estima por MCO y por variables
    instrumentales usando el costo unitario de reposición como instrumento (mueve el precio por el
    lado de la oferta).
  - por producto: serie mensual del artículo con estacionalidad, tendencia y la venta del resto
    de la familia como control de demanda; MCO y variables instrumentales con el costo.
"""
import datetime as dt

import numpy as np
import pandas as pd

FAM = {1: 'Fitosanitarios', 2: 'Fertilizantes', 3: 'Semillas', 4: 'Varios', 5: 'Combustibles y lubricantes'}

SQL_VENTAS = (
    "SELECT DATE_FORMAT(i.Fecha,'%Y-%m') ym, i.IdArticulo art, i.Rubro rub, "
    "ROUND(SUM(i.Cantidad),3) q, "
    "ROUND(SUM(CASE WHEN c.IdMoneda=2 THEN i.Cantidad*i.ImporteUnitarioM2 "
    "ELSE IF(i.ImporteNeto<>0,i.ImporteNeto,i.Cantidad*i.ImporteUnitario)/NULLIF(i.CotizacionM2,0) END),2) usd, "
    "ROUND(SUM(i.Cantidad*CASE WHEN c.IdMoneda=2 THEN i.Costo ELSE i.Costo/NULLIF(i.CotizacionM2,0) END),2) costo "
    "FROM cbtesitems i JOIN cbtes c ON c.IdTransaccion=i.IdTransaccion "
    "WHERE c.TipoCbte IN ('FC','NC','LCV') AND c.IDStatus IN (2,4) AND i.Fecha>='2010-07-01' GROUP BY 1,2,3")
SQL_ART = "SELECT Codigo art, Descripcion d, Medida medida FROM articulos"


def leer(q):
    v = pd.DataFrame(**_df(q(SQL_VENTAS)))
    a = pd.DataFrame(**_df(q(SQL_ART)))
    return v, a


def _df(r):
    return {'data': r['filas'], 'columns': r['columnas']}


def _prep(v):
    v = v.copy()
    for c in ('q', 'usd', 'costo'):
        v[c] = pd.to_numeric(v[c], errors='coerce').fillna(0.0)
    v['art'] = pd.to_numeric(v.art, errors='coerce').fillna(0).astype(int)
    v['rub'] = pd.to_numeric(v.rub, errors='coerce').fillna(0).astype(int)
    v['ym'] = v.ym.astype(str)
    v['fy'] = v.ym.str[:4].astype(int) + (v.ym.str[5:7].astype(int) >= 7)
    v['mo'] = v.ym.str[5:7].astype(int)
    v['fam'] = v.rub.map(FAM).fillna('Sin rubro')
    return v


# ------------------------------------------------------------------ precio y volumen
def _efectos(b0, b1):
    """b0, b1: ventas por artículo (index art) con q, usd, fam. Devuelve efectos por familia y detalle."""
    j = b0.join(b1, how='outer', lsuffix='0', rsuffix='1').fillna({'q0': 0, 'q1': 0, 'usd0': 0, 'usd1': 0})
    j['fam'] = j.fam1.fillna(j.fam0)
    sin = j.index == 0
    cont = (~sin) & (j.q0 > 0) & (j.q1 > 0) & (j.usd0 > 0) & (j.usd1 > 0)
    p0 = np.where(cont, j.usd0 / j.q0.where(j.q0 > 0, 1), 0.0)
    p1 = np.where(cont, j.usd1 / j.q1.where(j.q1 > 0, 1), 0.0)
    rat = np.where(cont, p1 / np.where(p0 > 0, p0, 1), 1.0)
    raro = cont & ((rat > 5) | (rat < 0.2))  # cambio de presentación o de unidad: no se separa precio de volumen
    cont = cont & ~raro
    nuevo = (~sin) & ~cont & ~raro & (j.q0 <= 0) & (j.q1 > 0) & (j.usd1 > 0)
    baja = (~sin) & ~cont & ~raro & (j.q1 <= 0) & (j.q0 > 0) & (j.usd0 > 0)
    j['precio'] = np.where(cont, (p1 - p0) * j.q1, 0.0)
    j['volumen'] = np.where(cont, (j.q1 - j.q0) * p0, 0.0)
    j['nuevos'] = np.where(nuevo, j.usd1, 0.0)
    j['bajas'] = np.where(baja, -j.usd0, 0.0)
    j['ajustes'] = (j.usd1 - j.usd0) - j.precio - j.volumen - j.nuevos - j.bajas
    j['p0'] = p0; j['p1'] = p1
    return j


def _resumen(j, a, top=40):
    ef = {}
    for f, g in j.groupby('fam'):
        ef[f] = {k: round(float(g[k].sum()), 2) for k in ('usd0', 'usd1', 'precio', 'volumen', 'nuevos', 'bajas', 'ajustes')}
        c = g[(g.p0 > 0)]
        ef[f]['idx_precio'] = round(float((c.p1 * c.q1).sum() / (c.p0 * c.q1).sum() - 1), 4) if (c.p0 * c.q1).sum() > 0 else None
    d = j[j.index != 0].copy()
    d['tot'] = d.usd1 - d.usd0
    d = d.reindex(d.tot.abs().sort_values(ascending=False).index).head(top)
    desc = a.set_index('art')['d'].to_dict() if len(a) else {}
    med = a.set_index('art')['medida'].to_dict() if len(a) else {}
    det = [[int(i), str(desc.get(i, i)).strip(), r.fam, round(r.usd0), round(r.usd1), round(r.precio), round(r.volumen), round(r.nuevos),
            round(r.bajas), round(r.ajustes), round(float(r.q0), 1), round(float(r.q1), 1), round(float(r.p0), 2), round(float(r.p1), 2),
            str(med.get(i, '')).strip()] for i, r in d.iterrows()]
    return ef, det


def precio_volumen(v, a, hoy=None):
    hoy = hoy or dt.date.today()
    ult = (pd.Timestamp(hoy.year, hoy.month, 1) - pd.offsets.MonthBegin(1 if hoy.day < 28 else 0))
    ultk = ult.strftime('%Y-%m')
    v = v[v.ym <= ultk]
    fy_abierto = hoy.year + 1 if hoy.month >= 7 else hoy.year
    base = lambda d: d.groupby('art').agg(q=('q', 'sum'), usd=('usd', 'sum'), fam=('fam', 'first'))
    out = {}
    for y in range(int(v.fy.min()) + 1, fy_abierto + 1):
        if y == fy_abierto:
            meses = sorted(v[v.fy == y].ym.unique())
            if not meses:
                continue
            mm = [m[5:] for m in meses]
            b1 = v[(v.fy == y)]
            b0 = v[(v.fy == y - 1) & (v.ym.str[5:].isin(mm))]
            tipo = 'comparable'
        else:
            b1 = v[v.fy == y]; b0 = v[v.fy == y - 1]; meses = sorted(b1.ym.unique()); tipo = 'anual'
        if b0.usd.sum() <= 0:
            continue
        j = _efectos(base(b0), base(b1))
        ef, det = _resumen(j, a)
        out[str(y)] = {'tipo': tipo, 'desde': meses[0], 'hasta': meses[-1], 'ef': ef, 'top': det}
    return out, ultk


# ------------------------------------------------------------------ elasticidades
def _within(M, g, w):
    Mw = M.mul(w, axis=0)
    return M - Mw.groupby(g).transform('sum').div(w.groupby(g).transform('sum'), axis=0)


def _tsls(Y, X, Z, C):
    """Y, X, Z vectores; C controles (matriz). Devuelve beta, se (heterocedástico) y F de la primera etapa."""
    F1 = np.column_stack([Z, C]); b1, *_ = np.linalg.lstsq(F1, X, rcond=None); xh = F1 @ b1
    br, *_ = np.linalg.lstsq(C, X, rcond=None); rr = X - C @ br; r1 = X - xh
    n, k = F1.shape
    F = float(((rr ** 2).sum() - (r1 ** 2).sum()) / ((r1 ** 2).sum() / max(n - k, 1)))
    R = np.column_stack([xh, C]); b, *_ = np.linalg.lstsq(R, Y, rcond=None)
    e = Y - np.column_stack([X, C]) @ b
    return float(b[0]), e, R, F


def _se(R, e, grp=None):
    A = np.linalg.pinv(R.T @ R)
    if grp is None:
        S = (R * e[:, None]).T @ (R * e[:, None])
    else:
        S = np.zeros((R.shape[1], R.shape[1]))
        for ix in pd.Series(np.arange(len(e))).groupby(grp).indices.values():
            s = (R[ix] * e[ix][:, None]).sum(0)[:, None]; S += s @ s.T
    V = A @ S @ A
    return float(np.sqrt(max(V[0, 0], 0)))


def _clase(b, se, F=None, sd=None):
    if sd is not None and sd < 0.05:
        return 'sin variación de precio'
    if b is None or not np.isfinite(b):
        return 'sin datos'
    if b >= 0:
        return 'no identificable'
    t = abs(b) / se if se > 0 else 0
    if t < 1.65:
        return 'no significativa'
    return 'elástica' if b < -1 else 'inelástica'


def elasticidades(v, a, desde_fy=2013, top=25):
    x = v[(v.art > 0) & (v.rub.isin(list(FAM)))].groupby(['ym', 'fy', 'mo', 'art', 'rub'], as_index=False)[['q', 'usd', 'costo']].sum()
    fam_m = x[x.usd > 0].groupby(['ym', 'rub']).usd.sum().rename('famv').reset_index()
    x = x.merge(fam_m, on=['ym', 'rub'], how='left')
    x = x[(x.q > 0) & (x.usd > 0) & (x.costo > 0) & (x.fy >= desde_fy)].copy()
    x['lp'] = np.log(x.usd / x.q); x['lq'] = np.log(x.q); x['lc'] = np.log(x.costo / x.q)
    x = x[(x.lp - x.groupby('art').lp.transform('median')).abs() < 1.0]
    x = x[x.groupby('art').ym.transform('count') >= 6]
    out = {'fam': {}, 'prod': []}
    for r, nom in FAM.items():
        d = x[x.rub == r].reset_index(drop=True)
        if len(d) < 200 or d.art.nunique() < 5:
            continue
        w = d.groupby('art').usd.transform('mean')
        D = pd.get_dummies(d.ym, drop_first=True).astype(float)
        M = pd.concat([d[['lq', 'lp', 'lc']], D], axis=1)
        Md = _within(M, d.art, w); sw = np.sqrt(w.values)
        Y = Md.lq.values * sw; X = Md.lp.values * sw; Z = Md.lc.values * sw; C = Md[D.columns].values * sw[:, None]
        R0 = np.column_stack([X, C]); b0, *_ = np.linalg.lstsq(R0, Y, rcond=None); e0 = Y - R0 @ b0
        biv, e1, R1, F = _tsls(Y, X, Z, C)
        s0 = _se(R0, e0, d.art.values); s1 = _se(R1, e1, d.art.values)
        out['fam'][nom] = {'ols': round(float(b0[0]), 3), 'ols_se': round(s0, 3), 'iv': round(biv, 3), 'iv_se': round(s1, 3), 'F': round(F, 1),
                           'n': int(len(d)), 'arts': int(d.art.nunique()), 'desde': d.ym.min(), 'hasta': d.ym.max(),
                           'clase': _clase(biv if F > 10 else float(b0[0]), s1 if F > 10 else s0)}
    # productos con más venta en los últimos tres ejercicios cerrados
    fyc = int(v.fy.max()) - 1
    tops = v[(v.fy > fyc - 3) & (v.fy <= fyc) & (v.art > 0) & (v.rub.isin(list(FAM)))].groupby('art').usd.sum().nlargest(top)
    desc = a.set_index('art')['d'].to_dict() if len(a) else {}
    for art, ventas in tops.items():
        d = x[x.art == art].copy()
        d['lo'] = np.log((d.famv - d.usd).clip(lower=1))
        if len(d) < 24:
            out['prod'].append({'art': int(art), 'd': str(desc.get(art, art)).strip(), 'fam': FAM.get(int(d.rub.iloc[0]) if len(d) else 0, ''),
                                'ventas': round(float(ventas)), 'n': int(len(d)), 'clase': 'pocos meses'}); continue
        X = pd.get_dummies(d.mo.astype(str), drop_first=True).astype(float)
        X['t'] = (d.fy - d.fy.min()).values; X['dem'] = d.lo.values; X['c'] = 1.0
        C = X.values; Y = d.lq.values; P = d.lp.values
        R0 = np.column_stack([P, C]); b0, *_ = np.linalg.lstsq(R0, Y, rcond=None); e0 = Y - R0 @ b0
        biv, e1, R1, F = _tsls(Y, P, d.lc.values, C)
        s0 = _se(R0, e0); s1 = _se(R1, e1); sd = float(d.lp.std())
        usa_iv = F > 10
        b, s = (biv, s1) if usa_iv else (float(b0[0]), s0)
        out['prod'].append({'art': int(art), 'd': str(desc.get(art, art)).strip(), 'fam': FAM.get(int(d.rub.iloc[0]), ''), 'ventas': round(float(ventas)),
                            'n': int(len(d)), 'ols': round(float(b0[0]), 3), 'ols_se': round(s0, 3), 'iv': round(biv, 3), 'iv_se': round(s1, 3),
                            'F': round(F, 1), 'sd_p': round(sd, 3), 'dem': round(float(b0[-2]), 3), 'b': round(b, 3), 'se': round(s, 3),
                            'metodo': 'VI' if usa_iv else 'MCO', 'clase': _clase(b, s, F, sd)})
    return out


def calcular(v, a, hoy=None):
    v = _prep(v)
    a = a.copy()
    if len(a):
        a['art'] = pd.to_numeric(a.art, errors='coerce').fillna(0).astype(int)
    pares, ultk = precio_volumen(v, a, hoy)
    return {'hasta': ultk, 'pares': pares, 'elas': elasticidades(v[v.ym <= ultk], a),
            'fuente': 'Facturas y notas de crédito del ERP (cbtes, cbtesitems), en dólares'}
