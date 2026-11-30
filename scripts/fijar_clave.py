"""Fija la clave de un usuario de la plataforma escribiéndola en la consola (no queda en el historial de comandos).

    python -X utf8 scripts\\fijar_clave.py andres            # pide la clave dos veces; al entrar, la app pide cambiarla
    python -X utf8 scripts\\fijar_clave.py andres --sin-cambio  # no obliga a cambiarla al primer ingreso

Usa la misma base de usuarios que la instancia con ingreso (8790, iniciar_compartido.bat) y cierra sus sesiones abiertas.
"""
from __future__ import annotations

import getpass
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import acceso as A  # noqa: E402
import nucleo as N  # noqa: E402


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    fila = A.usuario_fila(args[0])
    if not fila:
        print(f"No existe el usuario {args[0]!r}. Usuarios: " + ", ".join(f["usuario"] for f in A.listar()))
        return 1
    c1 = getpass.getpass(f"Clave nueva para {fila['usuario']}: ")
    c2 = getpass.getpass("Repetila: ")
    if c1 != c2:
        print("No coinciden. No se cambió nada.")
        return 1
    msj = A.clave_valida(c1)
    if msj:
        print(msj)
        return 1
    cambiar = 0 if "--sin-cambio" in argv else 1
    with A._con() as c:
        c.execute("UPDATE usuarios SET hash=?, debe_cambiar=? WHERE usuario=?", (A._hash(c1), cambiar, fila["usuario"]))
        c.execute("DELETE FROM sesiones WHERE usuario=?", (fila["usuario"],))
    N.historial("consola", "acceso", "clave fijada por consola", "", fila["usuario"])
    print(f"Listo: clave de {fila['usuario']} cambiada" + (" (la app le pedirá cambiarla al entrar)." if cambiar else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
