"""Corre agentes del mellizo a mano (razona Claude Code con el plan Team) usando las mismas herramientas y el mismo registro.
uso:
  python mellizo.py abrir <agente> "<tarea>" [padre]   -> crea la corrida, escribe la instrucción del puesto a sistema_<cid>.txt
  python mellizo.py h <cid> <herramienta> '<json>'     -> ejecuta la herramienta del agente y la registra
  python mellizo.py texto <cid> "<texto>"              -> registra un razonamiento
  python mellizo.py cerrar <cid> "<resultado>"         -> cierra la corrida
"""
import json
import os
import pathlib
import sys

RAIZ = pathlib.Path(r"C:\Users\j_p_r\jpr\DESAB_plataforma")
os.chdir(RAIZ)
sys.path.insert(0, str(RAIZ))

from agentes import almacen as A  # noqa: E402
from agentes import herramientas as H  # noqa: E402
from agentes import plantel as P  # noqa: E402

MODELO = "claude-code (plan Team) · " + P.MODELO
AQUI = pathlib.Path(os.environ.get("TEMP", ".")) / "mellizo_a_mano"; AQUI.mkdir(exist_ok=True)
USUARIO = "jpr"


def ctx_de(cid: int) -> dict:
    c = A.filas("SELECT agente, usuario FROM corridas WHERE id=?", (cid,))[0]
    doa = __import__("organizacion").doa()
    plan = P.plantel(doa)

    def delegar(sub, t):
        hija = A.nueva_corrida(sub, t, c["usuario"], cid, MODELO)
        A.paso(hija, "tarea", sub, t)
        return {"agente": sub, "corrida_hija": hija, "estado": "abierta: correla con mellizo.py h " + str(hija)}

    return {"agente": plan[c["agente"]], "plantel": plan, "doa": doa, "corrida": cid, "usuario": c["usuario"], "delegar": delegar}


cmd = sys.argv[1]
if cmd == "abrir":
    aid, tarea = sys.argv[2], sys.argv[3]
    padre = int(sys.argv[4]) if len(sys.argv) > 4 else None
    plan = P.plantel()
    a = plan[aid]
    cid = A.nueva_corrida(aid, tarea, USUARIO, padre, MODELO)
    A.paso(cid, "tarea", aid, tarea)
    f = AQUI / f"sistema_{cid}.txt"
    f.write_text(a["sistema"] + "\n\nHERRAMIENTAS: " + ", ".join(H.permitidas(a)) + f"\nJEFE: {a.get('jefe')}\nSUBORDINADOS: {a.get('subordinados')}"
                 + f"\nCONCEPTOS QUE AUTORIZA: {a.get('conceptos')}\nNIVEL: {a.get('nivel')}", encoding="utf-8")
    print(json.dumps({"corrida": cid, "agente": aid, "sistema": str(f)}, ensure_ascii=False))
elif cmd == "h":
    cid, nombre = int(sys.argv[2]), sys.argv[3]
    entrada = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
    ctx = ctx_de(cid)
    A.paso(cid, "herramienta", nombre, entrada)
    salida, err = H.ejecutar(ctx, nombre, entrada)
    A.paso(cid, "resultado", nombre, None, salida)
    print(("ERROR " if err else "") + salida)
elif cmd == "texto":
    A.paso(int(sys.argv[2]), "texto", "", None, sys.argv[3])
    print("ok")
elif cmd == "cerrar":
    A.cerrar_corrida(int(sys.argv[2]), "terminada", sys.argv[3])
    print("ok")
