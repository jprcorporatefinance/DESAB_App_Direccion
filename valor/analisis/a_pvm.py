import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent)); from base import *
L=pd.read_pickle(str(RAIZ / "datos" / "costo" / "libro.pkl"))
lv=L[L.clase=="venta"][["idtr","ren","costo","cant"]].copy(); lv["idtr"]=lv.idtr.astype("int64")
v=ventas().merge(lv.rename(columns={"costo":"ck","cant":"cant_k"}),on=["idtr","ren"],how="left")
v["cant"]=v.cant_k.fillna(v.cant)
v["mg"]=v.usd-v.ck.fillna(v.costo_erp)
v.to_pickle("ventas_k.pkl")
v=v[v.ej<=EJC]
g=v.groupby(["ej","rubro","art"]).agg(q=("cant","sum"),s=("usd","sum"),m=("mg","sum")).reset_index()
g=g[g.q>0]
res=[]; rub=[]
for e in range(2014,EJC+1):
    a=g[g.ej==e-1].set_index(["rubro","art"]); b=g[g.ej==e].set_index(["rubro","art"])
    com=a.index.intersection(b.index)
    rr=(b.loc[com].s/b.loc[com].q)/(a.loc[com].s/a.loc[com].q)
    com=com[(rr>0.4)&(rr<2.5)&(a.loc[com].s>0)&(b.loc[com].s>0)]
    A=a.loc[com]; B=b.loc[com]
    p0=A.s/A.q; p1=B.s/B.q; c0=(A.s-A.m)/A.q; c1=(B.s-B.m)/B.q; m0=p0-c0
    def blk(mask_r=None):
        sel=(slice(None) if mask_r is None else (B.index.get_level_values(0)==mask_r))
        q1=B.q[sel]; q0=A.q[sel]
        precio=((p1-p0)[sel]*q1).sum(); costo=-((c1-c0)[sel]*q1).sum()
        M0=(m0[sel]*q0).sum(); Mst=(m0[sel]*q1).sum(); V0=(p0[sel]*q0).sum(); Vst=(p0[sel]*q1).sum()
        vol=M0*(Vst/V0-1) if V0 else 0; mix=(Mst-M0)-vol
        return dict(precio=precio,costo=costo,volumen=vol,mix=mix,V0=V0,Vst=Vst,M0=M0)
    nuevos=b.loc[b.index.difference(com)]; disc=a.loc[a.index.difference(com)]
    d=blk(); d.update(ej=e,nuevos=nuevos.m.sum(),discont=-disc.m.sum(),M_prev=g[g.ej==e-1].m.sum(),M=g[g.ej==e].m.sum(),S_prev=g[g.ej==e-1].s.sum(),S=g[g.ej==e].s.sum(),
        dprecio_pct=((p1*B.q).sum()/(p0*B.q).sum()-1), dvol_pct=(d["Vst"]/d["V0"]-1))
    d["check"]=d["M"]-d["M_prev"]-(d["precio"]+d["costo"]+d["volumen"]+d["mix"]+d["nuevos"]+d["discont"])
    res.append(d)
    for r in sorted(set(B.index.get_level_values(0))):
        x=blk(r); 
        nr=nuevos[nuevos.index.get_level_values(0)==r].m.sum(); dr=-disc[disc.index.get_level_values(0)==r].m.sum()
        x.update(ej=e,rubro=r,nuevos=nr,discont=dr,M=g[(g.ej==e)&(g.rubro==r)].m.sum(),M_prev=g[(g.ej==e-1)&(g.rubro==r)].m.sum(),S=g[(g.ej==e)&(g.rubro==r)].s.sum())
        rub.append(x)
# niveles por año y rubro
niv=v.groupby(["ej","rubro"]).agg(s=("usd","sum"),m=("mg","sum"),q=("cant","sum")).reset_index().to_dict("records")
# precio y margen unitario por producto top (rubro) en el tiempo: índice de precio Paasche por rubro
out("pvm",dict(total=res,rubro=rub,niveles=niv))
for d in res: print(d["ej"],{k:round(d[k]/1e6,2) for k in ["M_prev","M","precio","costo","volumen","mix","nuevos","discont","check"]}, round(d["dprecio_pct"]*100,1), round(d["dvol_pct"]*100,1))
