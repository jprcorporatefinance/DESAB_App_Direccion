import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent)); from base import *
c=pd.read_pickle(R+"compras.pkl"); c["f"]=pd.to_datetime(c.fecha)
c["ej"]=c.f.dt.year+(c.f.dt.month>=7); c=c[(c.ej>=2013)&(c.ej<=EJC)&c.tipo.isin(["FC","NC","ND"])]
c["s"]=np.where(c.tipo=="NC",-1,1)*c.usd.abs()
A=pd.read_pickle(R+"articulos.pkl")[["art","rubro","producto"]]
c=c.merge(A,on="art",how="left")
c["prov"]=c.proveedor.str.strip().str.upper()
fc=c[c.tipo!="NC"].groupby(["ej","prov"]).s.sum(); nc=-c[c.tipo=="NC"].groupby(["ej","prov"]).s.sum()
p=pd.concat([fc.rename("fc"),nc.rename("nc")],axis=1).fillna(0).reset_index()
tot=p.groupby("ej").fc.sum()
p["sh"]=p.fc/p.ej.map(tot)
hhi=p.groupby("ej").sh.apply(lambda s:(s**2).sum()*1e4)
top5=p.sort_values("fc",ascending=False).groupby("ej").sh.apply(lambda s:s.head(5).sum())
ncr=p.groupby("ej").nc.sum()/tot
print(pd.DataFrame(dict(compras=tot/1e6,hhi=hhi,top5=top5,nc_ratio=ncr)).round(3).to_string())
# proveedor principal por artículo (últimos 3 ej)
r=c[(c.ej>=(EJC-2))&(c.tipo!="NC")].groupby(["art","prov"]).s.sum().reset_index().sort_values("s").drop_duplicates("art",keep="last")[["art","prov"]]
v=pd.read_pickle("ventas_k.pkl"); v=v[v.ej>=(EJC-2)]
v=v.merge(r,on="art",how="left"); v["prov"]=v.prov.fillna("SIN COMPRA DIRECTA")
g=v.groupby(["prov"]).agg(ventas=("usd","sum"),mg=("mg","sum")).reset_index()
pp=p[p.ej>=(EJC-2)].groupby("prov").agg(compras=("fc","sum"),nc=("nc","sum")).reset_index()
g=g.merge(pp,on="prov",how="outer").fillna(0)
g["mg_pct"]=g.mg/g.ventas.replace(0,np.nan); g["nc_pct"]=g.nc/g.compras.replace(0,np.nan)
g=g.sort_values("ventas",ascending=False)
print(g.head(25).round(3).to_string())
# rubro x proveedor top
rp=c[(c.ej==EJC)&(c.tipo!="NC")].groupby(["rubro","prov"]).s.sum().reset_index().sort_values("s",ascending=False)
print(rp.groupby("rubro").head(3).to_string())
out("prov",dict(serie=pd.DataFrame(dict(compras=tot,hhi=hhi,top5=top5,nc_ratio=ncr)).reset_index().to_dict("records"),
  prov=g.head(40).to_dict("records"), rubro_top=rp.groupby("rubro").head(5).to_dict("records")))
