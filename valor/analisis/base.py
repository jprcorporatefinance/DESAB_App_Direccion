"""Base común de los análisis de palancas de valor: rutas relativas a la plataforma y salida en datos/valor/."""
import pandas as pd, numpy as np, json, os, pathlib
RAIZ = pathlib.Path(__file__).resolve().parents[2]
R = str(RAIZ / "datos" / "costo" / "raw") + os.sep
OUT = RAIZ / "datos" / "valor"; OUT.mkdir(parents=True, exist_ok=True)
EXTR = __import__("rutas_datos").EXTRACCIONES
MERCADO = RAIZ / "datos" / "mercado.sqlite"
import datetime as _dt
_h = _dt.date.today()
EJC = _h.year + (_h.month >= 7) - 1   # último ejercicio cerrado (jul-jun)
os.chdir(OUT)   # los pickles intermedios (ventas_base, ventas_k, cobro_lotes) quedan junto a las salidas
SUC = {1:"Piedritas",20:"Piedritas",38:"Piedritas",40:"Piedritas",2:"Rufino",36:"Rufino",39:"Rufino",3:"General Villegas",12:"General Villegas",17:"General Villegas",4:"Venado Tuerto",5:"Arias",6:"Teodelina",7:"Marcos Juárez",11:"Canals",10:"Neg. especiales"}
def ventas():
    p = "ventas_base.pkl"
    if os.path.exists(p): return pd.read_pickle(p)
    v = pd.read_pickle(R+"ventas.pkl"); a = pd.read_pickle(R+"articulos.pkl")
    v["fecha"] = pd.to_datetime(v.fecha); v["ej"] = v.fecha.dt.year + (v.fecha.dt.month >= 7)
    v = v[(v.ej >= 2013)]
    v = v.merge(a[["art","articulo","producto","idprod","subtipo","tipo","rubro","medida","relacion"]].rename(columns={"tipo":"tipo_art"}), on="art", how="left")
    v["rel"] = v.relacion.fillna(1).replace(0,1)
    v["q"] = v.cant * v.rel
    v["mg"] = v.usd - v.costo_erp
    v["mes"] = v.fecha.dt.to_period("M").astype(str)
    v["sucn"] = v.suc.map(SUC).fillna("Otras")
    v.to_pickle(p); return v
def out(name, obj):
    json.dump(obj, open(OUT / f"out_{name}.json","w",encoding="utf-8"), ensure_ascii=False, default=lambda x: float(x) if isinstance(x,(np.floating,)) else int(x) if isinstance(x,(np.integer,)) else str(x))
