"""
tsc_paths.py — Carpeta de instalación de Train Simulator Classic (RailWorks).

Por defecto, la ruta estándar de Steam. Si RailWorks está en otra biblioteca de Steam, definir
`NEXUS_RAILWORKS_DIR` (p. ej. en Iniciar_Nexus_V4.bat) antes de arrancar el backend.
"""
from __future__ import annotations

import os

DEFAULT_RAILWORKS_DIR = r"C:\Program Files (x86)\Steam\steamapps\common\RailWorks"


def railworks_dir() -> str:
    return os.environ.get("NEXUS_RAILWORKS_DIR", "").strip() or DEFAULT_RAILWORKS_DIR


def railworks_path(*parts: str) -> str:
    return os.path.join(railworks_dir(), *parts)
