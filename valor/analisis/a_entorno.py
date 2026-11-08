import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent)); from base import *
import sqlite3
db=sqlite3.connect("file:" + str(MERCADO) + "?mode=ro&immutable=1", uri=True)
S=pd.read_sql("select * from series",db); S["fecha"]=pd.to_datetime(S.fecha)
v=pd.read_pickle("ventas_k.pkl"); v=v[(v.ej>=2013)&(v.ej<=EJC)]
v["mesd"]=pd.to_datetime(v.mes+"-01") if v.mes.dtype==object else v.mes
# ---------- 1) lluvia mensual por sucursal y anomalía
ll=S[S.id.str.startswith("clima_lluvia:")].copy(); ll["suc"]=ll.id.str.split(":").str[1]
ll["m"]=ll.fecha.dt.to_period("M").dt.to_timestamp()
lm=ll.groupby(["suc","m"]).valor.sum().reset_index()
lm["mo"]=lm.m.dt.month
lm["norm"]=lm.groupby(["suc","mo"]).valor.transform(lambda s: s[(lm.loc[s.index,"m"].dt.year<=2020)].mean())
lm["l2"]=lm.groupby("suc").valor.transform(lambda s:s.rolling(2).sum()); lm["n2"]=lm.groupby("suc").norm.transform(lambda s:s.rolling(2).sum())
lm["anom"]=lm.l2/lm.n2-1   # anomalía de lluvia del mes y el anterior
# ---------- 2) panel sucursal x mes x rubro
p=v.groupby(["sucn","rubro","mesd"]).agg(q=("q","sum"),s=("usd","sum")).reset_index()
p=p.merge(lm.rename(columns={"suc":"sucn","m":"mesd"})[["sucn","mesd","anom"]],on=["sucn","mesd"],how="inner")
p=p[(p.s>1000)&p.anom.notna()]
p["ls"]=np.log(p.s); p["yr"]=p.mesd.dt.year; p["mo"]=p.mesd.dt.month
res={}
for r,d in p.groupby("rubro"):
    if len(d)<150: continue
    d=d.copy()
    for c in ["ls","anom"]:
        d[c+"_d"]=d[c]-d.groupby(["sucn","yr"])[c].transform("mean")
        d[c+"_d"]=d[c+"_d"]-d.groupby(["sucn","mo"])[c+"_d"].transform("mean")
    w=d.s; x=d.anom_d; y=d.ls_d
    b=(w*x*y).sum()/(w*x*x).sum(); e=y-b*x
    se=np.sqrt((w*e*e).sum()/w.sum()/((w*x*x).sum()/w.sum())/len(d))
    res[r]=dict(beta=b,se=se,n=len(d))
print("lluvia → ventas (semi-elasticidad: +10% lluvia vs normal ⇒ beta×10% ventas)"); print(pd.DataFrame(res).T.round(3))
# ---------- 3) anual: ventas vs precios granos, lluvia campaña, relación insumo/grano
def ejm(s): 
    s=s.copy(); s["ej"]=s.fecha.dt.year+(s.fecha.dt.month>=7); return s
W=ejm(S[S.id.isin(["wb_soja","wb_maiz","wb_trigo","wb_urea","wb_dap","wb_brent"])]).groupby(["ej","id"]).valor.mean().unstack()
A=v.groupby(["ej","rubro"]).agg(ventas=("usd","sum"),q=("q","sum"),mg=("mg","sum")).reset_index()
Y=A.pivot(index="ej",columns="rubro",values="ventas")
lla=ejm(ll).groupby(["ej"]).valor.sum()/ll.suc.nunique()
D=pd.concat([Y.div(1e6),W,lla.rename("lluvia_mm")],axis=1).loc[2013:EJC]
D["urea_maiz"]=D.wb_urea/D.wb_maiz; D["soja_l1"]=D.wb_soja.shift(1)
print(D.round(2).to_string())
cor={}
for r in ["FITOSANITARIOS","FERTILIZANTES","SEMILLAS","total"]:
    y=np.log(D[Y.columns].sum(axis=1) if r=="total" else D[r])
    cor[r]={k:np.corrcoef(y[D[k].notna()],np.log(D[k].dropna()))[0,1] for k in ["wb_soja","soja_l1","wb_maiz","lluvia_mm","urea_maiz"]}
print(pd.DataFrame(cor).round(2))
# fertilizantes: toneladas vs relación urea/maíz
F=A[A.rubro=="FERTILIZANTES"].set_index("ej").q
print(pd.concat([F/1e3,D.urea_maiz],axis=1).round(2).to_string())
# ---------- 4) margen % por rubro vs variación de costo internacional (pass-through)
mm=v.groupby(["mesd","rubro"]).agg(s=("usd","sum"),mg=("mg","sum")).reset_index(); mm["mgp"]=mm.mg/mm.s
U=S[S.id=="wb_urea"].set_index("fecha").valor; U.index=U.index.to_period("M").to_timestamp()
f=mm[mm.rubro=="FERTILIZANTES"].set_index("mesd").join(U.rename("urea"))
f["du"]=f.urea.pct_change(3)
print("corr margen fert vs Δurea 3m", f[["mgp","du"]].corr().iloc[0,1].round(2), " vs Δurea 3m previo", f.mgp.corr(f.du.shift(3)).round(2))
# macro: brecha y riesgo país vs ventas mensuales (desde 2019)
mac=S[S.id.isin(["usd_blue","usd_oficial","riesgo_pais","bcra_inflacion_mensual"])].copy(); mac["m"]=mac.fecha.dt.to_period("M").dt.to_timestamp()
M=mac.groupby(["m","id"]).valor.mean().unstack(); M["brecha"]=M.usd_blue/M.usd_oficial-1
tv=v.groupby("mesd").usd.sum()
J=M.join(tv.rename("ventas")).dropna(); J["lv"]=np.log(J.ventas); J["mo"]=J.index.month
J["lv_d"]=J.lv-J.groupby("mo").lv.transform("mean")
print("corr ventas desestac. vs brecha", J.lv_d.corr(J.brecha).round(2), "vs riesgo país", J.lv_d.corr(J.riesgo_pais).round(2))
out("entorno",dict(lluvia=res,anual=D.reset_index().rename(columns={"index":"ej"}).to_dict("records"),corr=cor,
   macro=dict(brecha=float(J.lv_d.corr(J.brecha)),riesgo=float(J.lv_d.corr(J.riesgo_pais)))))
