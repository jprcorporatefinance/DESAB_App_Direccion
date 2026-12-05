"""Carpetas de datos que viven FUERA del repositorio, en un solo lugar (QA de la entrega 2.0.0, 05/12/2026).

Antes cada módulo tenía su ruta escrita a mano (C:/Users/.../desab-clarion-mcp/...), que sólo existía en la PC del consultor.
Ahora cada una sale de una variable de entorno y, si no está, de la carpeta hermana del repositorio (la disposición de la PC
de desarrollo). En el servidor (Docker) se define DESAB_BI_DATOS=/bi en la imagen; las demás son opcionales: si la carpeta
no existe, el módulo que la usa avisa o sigue sin ese dato, como antes.

    DESAB_BI_DATOS          series de desab_bi (métricas mensuales, macro, costo, predictivo)      ../desab-clarion-mcp/desab_bi/datos
    DESAB_LEGISLACION_DIR   RAG de legislación (desab-legislacion-mcp)                              ../desab-legislacion-mcp
    DESAB_EXTRACCIONES      extracciones de trabajo del consultor (flujo, política de precios)      ../DESAB_extracciones
    DESAB_ENTREGA_INTEGRAL  entregables de la consultoría (modelo de la sociedad en China)          ../DESAB_ENTREGA_INTEGRAL
    DESAB_DOCS              documentos de trabajo (propuesta de granos)                             ../DESAB/docs
"""
from __future__ import annotations

import os
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parent


def _ruta(var: str, *por_defecto: str) -> pathlib.Path:
    v = os.environ.get(var)
    return pathlib.Path(v) if v else RAIZ.parent.joinpath(*por_defecto)


BI = _ruta("DESAB_BI_DATOS", "desab-clarion-mcp", "desab_bi", "datos")
LEGISLACION = _ruta("DESAB_LEGISLACION_DIR", "desab-legislacion-mcp")
EXTRACCIONES = _ruta("DESAB_EXTRACCIONES", "DESAB_extracciones")
ENTREGA_INTEGRAL = _ruta("DESAB_ENTREGA_INTEGRAL", "DESAB_ENTREGA_INTEGRAL")
DOCS = _ruta("DESAB_DOCS", "DESAB", "docs")
