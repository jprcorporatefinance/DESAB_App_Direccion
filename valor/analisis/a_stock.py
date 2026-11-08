import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent)); from base import *
k=pd.read_pickle(R+"cierre.pkl"); A=pd.read_pickle(R+"articulos.pkl")[["art","rubro"]]
k=k.merge(A,on="art",how="left"); k["ej"]=k.anio+(k.mes>=7)
print(k.groupby(["anio","mes"]).total_usd.sum().tail(20)/1e6)
v=pd.read_pickle("ventas_k.pkl"); v["cogs"]=v.usd-v.mg
cg=v.groupby(["ej","rubro"]).agg(cogs=("cogs","sum"),mg=("mg","sum"),ventas=("usd","sum")).reset_index()
st2=k[k.mes==6].groupby(["ej","rubro"]).total_t.sum().rename("cyo").reset_index()
st=k[k.mes==6].groupby(["ej","rubro"]).total_p.sum().rename("stock").reset_index()
m=cg.merge(st,on=["ej","rubro"],how="left").merge(st2,on=["ej","rubro"],how="left")
m["dio"]=m.stock/m.cogs*365; m["gmroi"]=m.mg/m.stock
print(m[m.ej>=2019].round(2).to_string())
t=m.groupby("ej")[["cogs","mg","stock","cyo","ventas"]].sum(); t["dio"]=t.stock/t.cogs*365; t["gmroi"]=t.mg/t.stock
print(t.round(2).to_string())
out("stock",dict(rubro=m.to_dict("records"),total=t.reset_index().to_dict("records")))
