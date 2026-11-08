import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent)); from base import *
import datetime as dt, glob
# la cuenta corriente leída por valor.calcular (datos/valor/ctacte_lotes.csv) o, si no hay, la última exportada a DESAB_extracciones
_cands = [pathlib.Path(p) for p in glob.glob(str(EXTR / "*ctacte_lotes_2012.csv"))] + ([OUT / "ctacte_lotes.csv"] if (OUT / "ctacte_lotes.csv").exists() else [])
f = str(max(_cands, key=lambda p: p.stat().st_mtime))
c=pd.read_csv(f,sep=";",encoding="utf-8-sig"); c=c[c.imp>0]
c["fecha"]=pd.to_datetime(c.per+"-01")+pd.to_timedelta(c.dia.fillna(15).round().clip(1,28)-1,unit="D")
c["plazo"]=c.plazo.fillna(0).clip(0,365)
c["o"]=(c.b=="C").astype(int)
c=c.sort_values(["cli","fecha","o"])
rows=[]
for cli,d in c.groupby("cli",sort=False):
    cola=[]; ant=[]   # ant: créditos a cuenta (anticipos) [fecha, saldo]
    for r in d.itertuples(index=False):
        if r.b!="C":
            imp=r.imp
            while imp>1e-6 and ant:
                a=ant[0]; u=min(imp,a[1])
                rows.append((cli,r.per,r.b,u,(a[0]-r.fecha).days,float(r.plazo),0)); a[1]-=u; imp-=u
                if a[1]<=1e-6: ant.pop(0)
            if imp>1e-6: cola.append([r.fecha, r.fecha+pd.Timedelta(days=float(r.plazo)), imp, r.b, r.per])
            continue
        cr=r.imp
        while cr>1e-6 and cola:
            l=cola[0]; u=min(cr,l[2])
            rows.append((cli,l[4],l[3],u,(r.fecha-l[0]).days,(l[1]-l[0]).days,max(0,(r.fecha-l[1]).days)))
            l[2]-=u; cr-=u
            if l[2]<=1e-6: cola.pop(0)
        if cr>1e-6: ant.append([r.fecha,cr])
    for l in cola:   # pendiente: días hasta hoy
        rows.append((cli,l[4],l[3]+"_pend",l[2],(pd.Timestamp.today().normalize()-l[0]).days,(l[1]-l[0]).days,max(0,(pd.Timestamp.today().normalize()-l[1]).days)))
x=pd.DataFrame(rows,columns=["cli","per","b","imp","real","pact","atraso"])
x["ej"]=pd.to_datetime(x.per+"-01").dt.year+(pd.to_datetime(x.per+"-01").dt.month>=7)
x.to_pickle("cobro_lotes.pkl")
y=x[~x.b.str.endswith("_pend")&(x.ej>=2013)&(x.ej<=EJC)]
wa=lambda d,c: (d[c]*d.imp).sum()/d.imp.sum()
t=y.groupby(["ej","b"]).apply(lambda d: pd.Series(dict(imp=d.imp.sum(),real=wa(d,"real"),pact=wa(d,"pact"),atraso=wa(d,"atraso")))).reset_index()
tot=y.groupby("ej").apply(lambda d: pd.Series(dict(imp=d.imp.sum(),real=wa(d,"real"),pact=wa(d,"pact"),atraso=wa(d,"atraso")))).reset_index()
# distribución de días reales del contado, último ejercicio cerrado
cd=y[(y.b=="ctdo")&(y.ej==EJC)]
hist=np.histogram(cd.real.clip(0,240),bins=[0,7,15,30,45,60,90,120,180,240],weights=cd.imp)
# por cliente: atraso del contado y peso
pc=y[(y.ej>=(EJC-1))].groupby("cli").apply(lambda d: pd.Series(dict(imp=d.imp.sum(),real=wa(d,"real"),pact=wa(d,"pact")))).reset_index()
pend=x[x.b.str.endswith("_pend")].groupby("b").imp.sum()
out("cobro",dict(por_bucket=t.to_dict("records"),total=tot.to_dict("records"),hist_ctdo=dict(bins=hist[1].tolist(),w=hist[0].tolist()),pendiente=pend.to_dict(),clientes=pc.sort_values("imp",ascending=False).head(300).to_dict("records")))
print(tot.round(1).tail(6).to_string()); print(t[t.ej>=(EJC-2)].round(1).to_string()); print(hist); print(pend/1e6)
