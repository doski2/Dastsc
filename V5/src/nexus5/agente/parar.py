"""Cómo se le quita la palanca a V5 sin ir a la consola (arquitectura.md § 6).

- **Una tecla** (F11), que se ve aunque el juego tenga el foco. Alterna: una pulsación le quita la
  palanca y la siguiente se la devuelve. F8, la de TSW6, cambia el cartel de destino en la 323.
- **El fichero** `datos/PARAR`: si aparece, V5 deja de mandar y no vuelve hasta arrancarlo otra vez.

Adaptado de TSW6 V3 (`agente/parar.py`).
"""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

FICHERO = "PARAR"
TECLA = "F11"


def codigo_tecla(nombre: str) -> int:
    """El código de Windows de `F1`–`F12`."""
    n = nombre.strip().upper()
    if n.startswith("F") and n[1:].isdigit() and 1 <= int(n[1:]) <= 12:
        return 0x70 + int(n[1:]) - 1
    raise ValueError(f"tecla no admitida: {nombre!r} (de F1 a F12)")


def flanco(estado: Callable[[], int]) -> Callable[[], bool]:
    """Una vez por pulsación. `estado` es `GetAsyncKeyState`: el bit 0x8000 dice que está abajo; el
    1, que se pulsó desde la llamada anterior (un toque entre dos vueltas)."""
    abajo = bool(estado() & 0x8000)  # una pulsación de antes de arrancar no cuenta

    def pulsada() -> bool:
        nonlocal abajo
        e, antes = estado(), abajo
        abajo = bool(e & 0x8000)
        return not antes and bool(e & 0x8001)

    return pulsada


def lector_de_tecla(nombre: str) -> Callable[[], bool] | None:
    """Dice si hay una pulsación nueva; `None` fuera de Windows."""
    codigo = codigo_tecla(nombre)
    if sys.platform != "win32":
        return None
    estado = ctypes.windll.user32.GetAsyncKeyState
    return flanco(lambda: int(estado(codigo)))


@dataclass(frozen=True, slots=True)
class Peticion:
    motivo: str
    alterna: bool = False
    """La tecla: si V5 ya no mandaba por ella, vuelve a mandar."""


@dataclass
class Parar:
    """Se llama en cada vuelta del bucle, haya ciclo o no."""

    fichero: Path
    tecla: str = TECLA
    pulsada: Callable[[], bool] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.pulsada is None:
            self.pulsada = lector_de_tecla(self.tecla)
        self.fichero.unlink(missing_ok=True)  # uno de otro día no para nada

    def __call__(self) -> Peticion | None:
        tecla = self.pulsada is not None and self.pulsada()
        if self.fichero.exists():  # antes que la tecla: es el que no tiene vuelta
            self.fichero.unlink(missing_ok=True)
            return Peticion(f"fichero {self.fichero.name}")
        return Peticion(f"tecla {self.tecla}", alterna=True) if tecla else None
