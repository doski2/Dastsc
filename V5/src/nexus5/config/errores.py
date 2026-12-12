"""El único error de la configuración: dice fichero, clave y motivo (estructura.md § 1, regla 5)."""

from __future__ import annotations

from pathlib import Path


class ErrorDeConfig(Exception):
    """Un dato que no vale. Nunca se cambia por un valor por defecto en silencio."""

    def __init__(self, fichero: Path | str | None, clave: str | None, motivo: str) -> None:
        self.fichero = None if fichero is None else str(fichero)
        self.clave = clave
        self.motivo = motivo
        super().__init__(": ".join([*(p for p in (self.fichero, clave) if p), motivo]))
