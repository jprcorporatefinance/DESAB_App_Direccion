"""Pruebas del módulo Bancos. Al importarse redirigen la carpeta de trabajo a una temporal, para no tocar datos/bancos.sqlite
ni el historial de la plataforma (el paquete `bancos` ya importó `nucleo`, por eso se cambia nucleo.TRABAJO)."""
import os
import pathlib
import tempfile

import nucleo

os.environ["DESAB_BANCOS_SIN_HILO"] = "1"
nucleo.TRABAJO = pathlib.Path(tempfile.mkdtemp(prefix="bancos_prueba_"))
