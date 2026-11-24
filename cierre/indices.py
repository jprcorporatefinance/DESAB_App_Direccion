"""Índices para reexpresar a moneda de cierre (RT 54, segunda parte: unidad de medida).

De fábrica se usa la inflación mensual del IPC que publica el BCRA (idVariable 27, copia en datos/inflacion_mensual_bcra.csv).
Coincide con la serie oficial de la FACPCE desde enero de 2017 (IPC nacional). Antes, la FACPCE usa el IPIM mayorista y el IPC
del INDEC de 2007–2015 no es confiable: las partidas con origen anterior a 2017 quedan marcadas.

Si existe DESAB_DIR_TRABAJO/cierre/indices_facpce.csv (columnas mes=AAAA-MM, indice), se usa esa tabla oficial en su lugar.
Esa tabla la mantiene sola cierre/normativa.py desde el RAG de legislación (serie de facpce.org.ar, se baja cada lunes).
"""
from __future__ import annotations

import functools
import pathlib

import pandas as pd

import nucleo as N

AQUI = pathlib.Path(__file__).resolve().parent
SERIE_BCRA = AQUI / "datos" / "inflacion_mensual_bcra.csv"
OFICIAL = N.TRABAJO / "cierre" / "indices_facpce.csv"
DESDE_CONFIABLE = "2017-01"


@functools.lru_cache(maxsize=4)
def _indice(mtime_oficial: float | None) -> tuple[pd.Series, str]:
    if mtime_oficial is not None:
        t = pd.read_csv(OFICIAL)
        s = t.set_index(t.mes.astype(str).str[:7]).indice.astype(float).sort_index()
        try:
            from cierre import normativa as _NOR
            f = _NOR.fuente_indices()
        except Exception:  # noqa: BLE001
            f = {}
        return s, (f"Índices FACPCE Res. JG 539/18 (serie oficial publicada hasta {f['hasta']}, descargada el {f['fecha_descarga']})"
                   if f else "Índices de precios FACPCE (tabla oficial cargada)")
    inf = pd.read_csv(SERIE_BCRA).set_index("mes").valor.astype(float).sort_index() / 100
    idx = (1 + inf).cumprod()
    base = pd.Series([1.0], index=[(pd.Period(idx.index[0]) - 1).strftime("%Y-%m")])
    return pd.concat([base, idx]), "IPC (BCRA, idVariable 27); antes de 2017 no coincide con la serie FACPCE"


def indice() -> tuple[pd.Series, str]:
    try:   # la serie oficial FACPCE llega sola desde el RAG de legislación (cierre/normativa.py)
        from cierre import normativa as _NOR
        _NOR.sincronizar_si_toca()
    except Exception:  # noqa: BLE001
        pass
    return _indice(OFICIAL.stat().st_mtime if OFICIAL.exists() else None)


def coef(meses, cierre: str) -> pd.Series:
    """Coeficiente de reexpresión de cada mes de origen a la moneda del mes de cierre (índice del cierre ÷ índice del mes).

    Meses anteriores al inicio de la serie toman el primer índice disponible."""
    s, _ = indice()
    meses = pd.Index(meses).astype(str)
    v = s.reindex(s.index.union(meses)).sort_index().bfill().ffill()
    if cierre not in v.index:
        raise ValueError(f"No hay índice para el cierre {cierre}: cargá la tabla FACPCE o actualizá la serie")
    return pd.Series(v[cierre] / v.reindex(meses).values, index=meses)


def inflacion(desde: str, hasta: str) -> float:
    """Inflación acumulada entre dos meses (el índice de 'hasta' sobre el de 'desde')."""
    s, _ = indice()
    return float(s.reindex([hasta]).iloc[0] / s.reindex([desde]).iloc[0] - 1)


def contexto(cierre: str) -> dict:
    """Prueba de la norma: inflación de 3 años al cierre (si supera 100 %, la reexpresión es obligatoria)."""
    y, m = int(cierre[:4]), int(cierre[5:])
    hace3 = f"{y - 3}-{m:02d}"
    hace1 = f"{y - 1}-{m:02d}"
    _, fuente = indice()
    i3 = inflacion(hace3, cierre)
    return {"cierre": cierre, "inflacion_3_anios": i3, "inflacion_anual": inflacion(hace1, cierre), "obligatoria": i3 > 1.0,
            "fuente": fuente, "oficial": OFICIAL.exists(), "desde_confiable": DESDE_CONFIABLE}
