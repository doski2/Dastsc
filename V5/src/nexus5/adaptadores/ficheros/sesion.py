"""Los logs de una sesión: `datos/sesiones/<fecha>_<tren>/` (arquitectura.md § 9).

- `sesion.json`: qué tren, qué escenario y con qué configuración.
- `conduccion.jsonl`: una línea por segundo y los eventos. Para leerlo.
- `tecnico.jsonl.gz`: cada ciclo tal como llegó, con lo que decidió V5. Para repetirlo.

El técnico va comprimido porque son unos 2 kB por ciclo, 10 veces por segundo. Se vuelca cada
segundo: si el proceso muere, lo escrito hasta ahí se lee con `leer_tecnico`.
"""

from __future__ import annotations

import json
import zlib
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

SESION, CONDUCCION, TECNICO = "sesion.json", "conduccion.jsonl", "tecnico.jsonl.gz"
GZIP = 16 + zlib.MAX_WBITS
VOLCAR_S = 1.0


def _linea(datos: Mapping[str, Any]) -> str:
    return json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + "\n"


class Registro:
    def __init__(self, carpeta: Path) -> None:
        carpeta.mkdir(parents=True)
        self.carpeta = carpeta
        self._conduccion = (carpeta / CONDUCCION).open("w", encoding="utf-8", newline="\n")
        self._tecnico = (carpeta / TECNICO).open("wb")
        self._gzip = zlib.compressobj(6, zlib.DEFLATED, GZIP)
        self._volcado = 0.0

    def sesion(self, datos: Mapping[str, Any]) -> None:
        """Se reescribe entero cada vez que se sabe algo más."""
        texto = json.dumps(datos, ensure_ascii=False, indent=1, default=dict)
        (self.carpeta / SESION).write_text(texto + "\n", encoding="utf-8", newline="\n")

    def conduccion(self, datos: Mapping[str, Any]) -> None:
        self._conduccion.write(_linea(datos))
        self._conduccion.flush()

    def tecnico(self, datos: Mapping[str, Any], t_s: float) -> None:
        """`t_s`: cualquier reloj que avance; solo dice cuándo toca volcar."""
        self._tecnico.write(self._gzip.compress(_linea(datos).encode()))
        if not 0 <= t_s - self._volcado < VOLCAR_S:
            self._volcado = t_s
            self._tecnico.write(self._gzip.flush(zlib.Z_SYNC_FLUSH))
            self._tecnico.flush()

    def cerrar(self) -> None:
        self._conduccion.close()
        if not self._tecnico.closed:
            self._tecnico.write(self._gzip.flush())
            self._tecnico.close()


def leer_tecnico(carpeta: Path) -> Iterator[dict[str, Any]]:
    """Las líneas enteras del técnico, también si se quedó a medias."""
    d = zlib.decompressobj(GZIP)
    resto = b""
    with (carpeta / TECNICO).open("rb") as f:
        while bloque := f.read(1 << 20):
            *lineas, resto = (resto + d.decompress(bloque)).split(b"\n")
            for linea in lineas:
                yield json.loads(linea)
