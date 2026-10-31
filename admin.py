"""Administración de usuarios por consola (para el primer usuario o si nadie puede entrar).

En el servidor, con Docker:
    docker compose exec desab-gestion python admin.py crear andres --nombre "Andrés ..." --perfil DIR
    docker compose exec desab-gestion python admin.py crear v89 --nombre "Juan Pérez" --perfil VEN --vendedor 89
    docker compose exec desab-gestion python admin.py clave andres          # blanquea y muestra una clave provisoria
    docker compose exec desab-gestion python admin.py baja usuario
    docker compose exec desab-gestion python admin.py listar
    docker compose exec desab-gestion python admin.py perfiles
    docker compose exec desab-gestion python admin.py importar /trabajo/accesos_desab.xlsx            # prueba
    docker compose exec desab-gestion python admin.py importar /trabajo/accesos_desab.xlsx --aplicar  # alta en tanda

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
    im = s.add_parser("importar", help="alta en tanda desde la planilla accesos_desab.xlsx completada por la Dirección")
    im.add_argument("planilla"); im.add_argument("--aplicar", action="store_true", help="sin esto sólo muestra lo que haría")
    a = p.parse_args(argv)
    try:
        if a.cmd == "importar":
            importar(a.planilla, a.aplicar)
        elif a.cmd == "crear":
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


def _norm(s) -> str:
    import unicodedata
    return unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()


def _excepciones(txt) -> dict:
    """«Tesorería: L; Explorador: –» → {"tesoreria": "L", "explorador": "-"}. Acepta la clave del módulo o el comienzo de su descripción."""
    out = {}
    for parte in [x for x in str(txt or "").replace("\n", ";").split(";") if x.strip()]:
        if ":" not in parte:
            raise ValueError(f"excepción sin «:» ({parte.strip()}): se escribe «sección: C», «sección: L» o «sección: –»")
        sec, niv = [x.strip() for x in parte.rsplit(":", 1)]
        niv = {"–": "-", "—": "-", "c": "C", "l": "L"}.get(niv if niv in ("–", "—") else niv.lower(), niv)
        if niv not in ("C", "L", "-"):
            raise ValueError(f"nivel inválido en «{parte.strip()}»: C, L o –")
        q = _norm(sec)
        m = next((k for k in A.MODULOS if _norm(k) == q), None) or next((k for k, d in A.MODULOS.items() if _norm(d).startswith(q)), None)
        if not m:
            raise ValueError(f"no reconozco la sección «{sec}» (secciones: {', '.join(A.MODULOS)})")
        out[m] = niv
    return out


def importar(ruta: str, aplicar: bool):
    """Hoja «Personas» de accesos_desab.xlsx (scripts/planilla_accesos.py): da de alta a quienes tienen «¿Accede?» = Sí con el
    perfil final (o el sugerido), las excepciones por sección y la fecha de «Acceso hasta». Vendedores: «vendedor 89» en
    Observaciones. Las claves provisorias quedan en un CSV en la carpeta de trabajo: se reparten por un canal privado y se borra."""
    import csv
    import datetime as dt
    import os
    import re
    from openpyxl import load_workbook
    import nucleo as N
    if not os.path.exists(ruta):
        raise ValueError(f"No encuentro la planilla {ruta}. Copiala en /opt/desab/trabajo y usá /trabajo/<nombre>.xlsx dentro del contenedor.")
    ws = load_workbook(ruta, data_only=True)["Personas"]
    filas = list(ws.iter_rows(values_only=True))
    cab = [_norm(c) for c in filas[0]]

    def col(*nombres):
        for n in nombres:
            for i, c in enumerate(cab):
                if c.startswith(_norm(n)):
                    return i
        raise ValueError(f"falta la columna «{nombres[0]}» en la hoja Personas")
    iN, iU, iS, iA, iF, iE, iH, iO = (col("Nombre"), col("Usuario sugerido"), col("Perfil sugerido"), col("¿Accede", "accede"),
                                      col("Perfil final"), col("Excepciones"), col("Acceso hasta"), col("Observaciones"))
    perfiles = A.perfiles()
    hechos, errores, claves = [], [], []
    for n, f in enumerate(filas[1:], start=2):
        if not f or not f[iN] or _norm(f[iA]) not in ("si", "s", "yes", "x"):
            continue
        try:
            perfil = str(f[iF] or "").strip().upper() or str(f[iS] or "").split("·")[0].strip()
            if perfil not in perfiles:
                raise ValueError(f"perfil «{perfil}» inexistente")
            vence = f[iH]
            if isinstance(vence, (dt.date, dt.datetime)):
                vence = vence.strftime("%Y-%m-%d")
            elif vence:
                v = str(vence).strip()
                vence = dt.datetime.strptime(v, "%d/%m/%Y").strftime("%Y-%m-%d") if "/" in v else v
            m = re.search(r"vendedor\D{0,3}(\d+)", str(f[iO] or ""), re.I)
            datos = {"usuario": str(f[iU] or "").strip().lower(), "nombre": str(f[iN]).strip(), "perfil": perfil, "vence": vence or None,
                     "activo": True, "vendedor": m.group(1) if m else None, "permisos_extra": _excepciones(f[iE]),
                     "nota": "alta desde la planilla de accesos"}
            if perfil == "VEN" and not datos["vendedor"]:
                raise ValueError("perfil VEN sin número de vendedor (escribir «vendedor 89» en Observaciones)")
            existe = bool(A.usuario_fila(datos["usuario"]))
            if existe:                         # un cambio no pisa la fila: conserva clave, correo y vendedor si no vienen
                fila = A.usuario_fila(datos["usuario"])
                datos["vendedor"] = datos["vendedor"] or fila.get("vendedor")
                datos["correo"] = fila.get("correo")
            if aplicar:
                r = A.crear_o_cambiar(datos, "planilla")
                if r.get("clave_temporal"):
                    claves.append((datos["usuario"], datos["nombre"], perfil, r["clave_temporal"]))
            hechos.append(f"fila {n}: {datos['usuario']:18} {perfil:4} {'cambio' if existe else 'alta  '} {datos['nombre']}"
                          + (f" · excepciones {datos['permisos_extra']}" if datos["permisos_extra"] else "") + (f" · hasta {vence}" if vence else ""))
        except Exception as e:
            errores.append(f"fila {n} ({f[iN]}): {e}")
    print(("Aplicado" if aplicar else "PRUEBA: no se cambió nada (para aplicar, agregar --aplicar)") + f" · {len(hechos)} usuarios, {len(errores)} errores")
    for h in hechos:
        print("  " + h)
    for e in errores:
        print("  ERROR " + e)
    if aplicar and claves:
        sal = N.TRABAJO / f"claves_provisorias_{dt.datetime.now():%Y%m%d_%H%M}.csv"
        with open(sal, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["usuario", "nombre", "perfil", "clave provisoria (se cambia al entrar)"])
            w.writerows(claves)
        try:
            os.chmod(sal, 0o600)
        except OSError:
            pass
        print(f"Claves provisorias de las {len(claves)} altas: {sal}  (repartirlas por un canal privado y borrar el archivo)")
        try:                                   # vincula cada usuario con su persona del organigrama («Mi puesto», presupuesto)
            import organizacion as O
            por = {_norm(p["nombre"]): p["id"] for p in O.personas()}
            with O._con() as c:
                for u, nom, *_ in claves:
                    if _norm(nom) in por:
                        c.execute("UPDATE personas SET usuario=? WHERE id=? AND (usuario IS NULL OR usuario='')", (u, por[_norm(nom)]))
        except Exception as e:
            print(f"(No se pudo vincular con el organigrama: {e})")
    if errores:
        sys.exit(1)


if __name__ == "__main__":
    main()
