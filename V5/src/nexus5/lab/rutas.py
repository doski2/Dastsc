"""Dónde están el juego, sus ficheros de intercambio y los datos locales de V5."""

from __future__ import annotations

import os
from pathlib import Path

RAILWORKS_POR_DEFECTO = Path(r"C:\Program Files (x86)\Steam\steamapps\common\RailWorks")

V5 = Path(__file__).resolve().parents[3]
"""Carpeta `V5/` del repo."""


def railworks() -> Path:
    """`NEXUS_RAILWORKS_DIR` si está definida (como V4, F17); si no, la de Steam por defecto."""
    return Path(os.environ.get("NEXUS_RAILWORKS_DIR", str(RAILWORKS_POR_DEFECTO)))


def plugins() -> Path:
    return railworks() / "plugins"


def datos() -> Path:
    """`V5/datos/`: fuera de git (F.1). `NEXUS5_DATOS` la cambia (útil en tests)."""
    return Path(os.environ.get("NEXUS5_DATOS", str(V5 / "datos")))


CICLO = "NexusLab_ciclo.txt"
SALUDO = "NexusLab_saludo.txt"
CONFIG = "NexusLab_config.txt"
ORDEN = "NexusLab_orden.txt"
ERROR = "NexusLab_error.txt"
DIAG = "NexusLab_diag.txt"
"""Por qué un vehículo del jugador no escribe ciclos (la llave), una línea por lectura."""
MANDOS = "NexusLab_mandos.txt"
"""Nombres de mandos de la DLL, uno por línea (los escribe la captura)."""
PARADAS = "NexusLab_paradas.txt"
"""`servicio:<nombre>` y `parada:<nombre>` por línea (los escribe `escenario --lab`)."""
