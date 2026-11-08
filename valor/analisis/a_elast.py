import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent)); from base import *
v=pd.read_pickle("ventas_k.pkl"); v=v[(v.ej>=2013)&(v.ej<=EJC)]
v["anio"]=v.fecha.dt.year; v["m"]=v.fecha.dt.month
g=v.groupby(["rubro","art","articulo","producto","anio","m"]).agg(q=("cant","sum"),s=("usd","sum"),mg=("mg","sum")).reset_index()
g=g[(g.q>0)&(g.s>0)]
g["p"]=g.s/g.q; g["lq"]=np.log(g.q); g["lp"]=np.log(g.p)
# precio relativo al promedio del artículo en el año (quita inflación en USD y tendencia)
def demean(df, cols, keys):
    for c in cols: df[c+"_d"]=df[c]-df.groupby(keys)[c].transform("mean")
    return df
res={}; por_prod=[]
for r,d in g.groupby("rubro"):
    d=d.copy()
    n=d.groupby("art").lq.transform("size"); d=d[n>=12]
    # efectos fijos: artículo×año (precio y cantidad relativos dentro del año) y mes (estacionalidad) por iteración simple
    d=demean(d,["lq","lp"],["art","anio"])
    for c in ["lq_d","lp_d"]: d[c]=d[c]-d.groupby("m")[c].transform("mean")
    x=d.lp_d.values; y=d.lq_d.values; w=d.s.values
    b=(w*x*y).sum()/(w*x*x).sum(); e=y-b*x
    se=np.sqrt((w*e*e).sum()/w.sum()/((w*x*x).sum()/w.sum())/len(x))
    res[r]=dict(beta=b,se=se,n=len(x),arts=d.art.nunique())
    # por producto (artículos agrupados por producto con ventas importantes)
    for (prod),dp in d.groupby("producto"):
        if len(dp)<36 or dp.s.sum()<300000: continue
        x=dp.lp_d.values; y=dp.lq_d.values; w=dp.s.values
        if (w*x*x).sum()<=0: continue
        b=(w*x*y).sum()/(w*x*x).sum(); e=y-b*x
        se=np.sqrt((w*e*e).sum()/w.sum()/((w*x*x).sum()/w.sum())/len(x))
        mg=dp.mg.sum()/dp.s.sum(); sd=np.sqrt((w*x*x).sum()/w.sum())
        por_prod.append(dict(rubro=r,producto=prod,beta=b,se=se,n=len(x),ventas=dp[dp.anio>=EJC-2].s.sum(),margen=mg,disp_precio=sd))
pp=pd.DataFrame(por_prod).sort_values("ventas",ascending=False)
out("elast",dict(rubro=res,productos=pp.head(80).to_dict("records")))
print(res); print(pp.head(30)[["rubro","producto","beta","se","n","ventas","margen","disp_precio"]].round(3).to_string())
print("inelasticos (beta>-1, sig):", ((pp.beta>-1)).sum(), "de", len(pp))
