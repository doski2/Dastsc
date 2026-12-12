"""El formato de los ficheros de intercambio: `clave:valor` separados por `|` o saltos de línea."""

from __future__ import annotations

ENTERO_EXACTO_LUA = 2**24
"""El Lua del juego guarda los números en float de 32 bits (J24: una orden con seq 1031966337
volvió como 1031966336). Los enteros solo son exactos por debajo de 2**24."""


def leer_pares(linea: str) -> dict[str, str]:
    """Separa una línea `a:1|b:x:y` en `{"a": "1", "b": "x:y"}`. Ignora trozos sin `:`."""
    pares: dict[str, str] = {}
    for trozo in linea.replace("\r", "").replace("\n", "|").split("|"):
        clave, sep, valor = trozo.partition(":")
        if sep and clave:
            pares[clave] = valor
    return pares
