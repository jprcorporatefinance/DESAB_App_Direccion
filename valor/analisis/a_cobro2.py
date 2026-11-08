import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent)); from base import *
x=pd.read_pickle("cobro_lotes.pkl"); x=x[(x.ej>=2016)&(x.ej<=EJC)]
x["pend"]=x.b.str.endswith("_pend"); x["bb"]=x.b.str.replace("_pend","")
x["r"]=x.real.clip(lower=0)
def st(d):
    I=d.imp.sum(); p=d[~d.pend]
    late=p[p.real>p.pact+7]
    return pd.Series(dict(imp=I/1e6, anticip=d[d.real<0].imp.sum()/I, en_plazo=p[(p.real>=0)&(p.real<=p.pact+7)].imp.sum()/I,
        tarde=late.imp.sum()/I, pend=d[d.pend].imp.sum()/I,
        dias_real=(d.r*d.imp).sum()/I, dias_pact=(d.pact*d.imp).sum()/I,
        dias_tarde=(late.r*late.imp).sum()/max(late.imp.sum(),1)))
t=x.groupby(["ej","bb"]).apply(st).reset_index()
tt=x.groupby("ej").apply(st).reset_index()
pd.set_option("display.width",200)
print(t[t.ej>=2022].round(2).to_string()); print(tt.round(2).to_string())
out("cobro2",dict(bucket=t.to_dict("records"),total=tt.to_dict("records")))
