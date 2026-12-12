"""Convierte los `.bin` del juego a XML con `serz.exe`, sin escribir nunca en `RailWorks`."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from nexus5.adaptadores.juego import rutas


def serz() -> Path:
    return rutas.railworks() / "serz.exe"


def convertir(binario: Path, destino: Path) -> Path:
    """`.bin` → `.xml` con `serz.exe`. Copia el `.bin` a `destino` para no escribir en el juego."""
    destino.mkdir(parents=True, exist_ok=True)
    copia = destino / binario.name
    shutil.copyfile(binario, copia)
    xml = copia.with_suffix(".xml")
    resultado = subprocess.run(
        [str(serz()), str(copia), f"/xml:{xml}"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if resultado.returncode != 0 or not xml.is_file():
        raise RuntimeError(f"serz falló con {binario}: {resultado.stdout} {resultado.stderr}")
    return xml


def convertir_una_vez(binario: Path, xml: Path) -> Path:
    """Como `convertir`, pero si el XML ya está no lo rehace (las vías de una ruta no cambian)."""
    if xml.is_file():
        return xml
    xml.parent.mkdir(parents=True, exist_ok=True)
    copia = xml.with_suffix(".bin")
    shutil.copyfile(binario, copia)
    subprocess.run(
        [str(serz()), str(copia), f"/xml:{xml}"], capture_output=True, timeout=120, check=False
    )
    if not xml.is_file():
        raise RuntimeError(f"serz no pudo convertir {binario}")
    return xml
