"""Que no haya dos V5 a la vez.

Los dos configurarían el mismo plugin, y cada uno le quitaría el permiso al otro: con uno mandando y
otro mirando, el plugin rechazó las órdenes del primero a media frenada (2026-12-13). El candado es
del sistema: se suelta solo aunque el programa se cierre de golpe.
"""

from __future__ import annotations

import sys
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path


def candado() -> Path:
    """Uno por usuario. No va en `datos/`: dos V5 con otra carpeta de datos usan el mismo plugin."""
    return Path(tempfile.gettempdir()) / "nexus5-agente.lock"


class YaHayOtro(Exception):
    """Hay otro V5 en marcha."""


@contextmanager
def unico(fichero: Path) -> Generator[None]:
    fichero.parent.mkdir(parents=True, exist_ok=True)
    with fichero.open("a+b") as f:
        f.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise YaHayOtro("ya hay otro V5 en marcha: usa ese, o ciérralo antes") from e
        yield
