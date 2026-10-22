"""Números en castellano rioplatense dentro de los textos: coma decimal y punto de miles."""
from __future__ import annotations

import re

# sólo números en formato inglés: miles con coma (1,234 o 1,234.5) o decimales con punto (12.5); «7,9» y «30, 60» quedan igual
_NUM = re.compile(r"(?<![\w.,-])[+-]?(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+)(?![\w-]|[.,]\d)")


def es(texto: str) -> str:
    """Convierte los números escritos con formato inglés (1,234.5) a castellano (1.234,5). No toca fechas AAAA-MM."""
    def cambio(m):
        s = m.group(0)
        return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return _NUM.sub(cambio, texto)
