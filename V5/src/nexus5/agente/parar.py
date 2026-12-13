"""Cómo se le quita la palanca a V5 del todo sin ir a la consola (arquitectura.md § 6): con el
fichero `datos/PARAR`. Si aparece, V5 deja de mandar y no vuelve hasta arrancarlo otra vez.

Sin tecla: F11 no llegaba con el juego delante (J49) y sí con el navegador del panel, donde es la
pantalla completa (sesión 38). Para quitarle una frenada basta con mover el freno.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

FICHERO = "PARAR"


@dataclass(frozen=True, slots=True)
class Peticion:
    motivo: str


@dataclass
class Parar:
    """Se llama en cada vuelta del bucle, haya ciclo o no."""

    fichero: Path

    def __post_init__(self) -> None:
        self.fichero.unlink(missing_ok=True)  # uno de otro día no para nada

    def __call__(self) -> Peticion | None:
        if not self.fichero.exists():
            return None
        self.fichero.unlink(missing_ok=True)
        return Peticion(f"fichero {self.fichero.name}")
