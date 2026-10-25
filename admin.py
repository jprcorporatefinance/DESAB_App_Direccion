"""Administración de usuarios por consola (para el primer usuario o si nadie puede entrar).

En el servidor, con Docker:
    docker compose exec desab-gestion python admin.py crear andres --nombre "Andrés ..." --perfil DIR
    docker compose exec desab-gestion python admin.py crear v89 --nombre "Juan Pérez" --perfil VEN --vendedor 89
    docker compose exec desab-gestion python admin.py clave andres          # blanquea y muestra una clave provisoria
    docker compose exec desab-gestion python admin.py baja usuario
    docker compose exec desab-gestion python admin.py listar
    docker compose exec desab-gestion python admin.py perfiles

Lo normal es hacerlo desde la pantalla Configuración → Usuarios y accesos; esto es el respaldo.
"""
from __future__ import annotations

import argparse
import json
import sys

import acceso as A


def main(argv=None):
    p = argparse.ArgumentParser(description="Usuarios de DESAB · Gestión integral")
    s = p.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("crear", help="alta o cambio de un usuario")
    c.add_argument("usuario"); c.add_argument("--nombre", default=""); c.add_argument("--correo", default="")
    c.add_argument("--perfil", default="DIR", help="DIR, AYF, CON, CYC, GRA, COM, VEN, SIS, AUD u otro creado en la pantalla")
    c.add_argument("--vendedor", default=None, help="número de vendedor del ERP (obligatorio con perfil VEN)")
    c.add_argument("--vence", default=None, help="AAAA-MM-DD: el acceso se corta después de esa fecha")
    c.add_argument("--clave", default=None, help="clave provisoria (si no, se genera una)")
    for n in ("clave", "baja", "alta"):
        x = s.add_parser(n); x.add_argument("usuario")
    s.add_parser("listar"); s.add_parser("perfiles")
    a = p.parse_args(argv)
    try:
        if a.cmd == "crear":
            f = A.usuario_fila(a.usuario)
            r = A.crear_o_cambiar({"usuario": a.usuario, "nombre": a.nombre or (f or {}).get("nombre") or a.usuario, "correo": a.correo,
                                   "perfil": a.perfil, "vence": a.vence, "activo": True,
                                   "vendedor": a.vendedor if a.vendedor is not None else (f or {}).get("vendedor"),
                                   "permisos_extra": json.loads((f or {}).get("permisos") or "{}")}, "consola", clave=a.clave)
            print(f"Usuario {r['usuario']} con perfil {a.perfil}." + (f"  Clave provisoria: {r['clave_temporal']}" if r.get("clave_temporal") else ""))
        elif a.cmd == "clave":
            print(f"Clave provisoria de {a.usuario}: {A.blanquear(a.usuario, 'consola')}  (la cambia al entrar)")
        elif a.cmd in ("baja", "alta"):
            f = A.usuario_fila(a.usuario)
            if not f:
                raise ValueError("No existe ese usuario.")
            A.crear_o_cambiar({**f, "permisos_extra": json.loads(f["permisos"] or "{}"), "activo": a.cmd == "alta"}, "consola")
            print(f"{a.usuario}: {'reactivado' if a.cmd == 'alta' else 'dado de baja'}.")
        elif a.cmd == "listar":
            for u in A.listar():
                print(f"{u['usuario']:24} {u['perfil']:5} {('v' + str(u['vendedor'])) if u.get('vendedor') else '':6} {'activo' if u['activo'] else 'baja  '}  último ingreso {u['ultimo_ingreso'] or '–'}")
        elif a.cmd == "perfiles":
            for k, v in A.perfiles().items():
                print(f"{k:5} {v['nombre']:28} " + " ".join(f"{m}={n}" for m, n in v["permisos"].items()))
    except ValueError as e:
        print("Error:", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
