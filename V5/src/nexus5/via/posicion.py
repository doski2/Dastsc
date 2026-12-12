"""Posición absoluta del tren a partir del tile inicial y de `NX/NZ` (R-01, vía A).

Hechos (R-01): `getNearPosition` da la posición **dentro del tile** (0–1024 m en X y Z) y
`getFarPosition` da 0 en la 323. El escenario guarda la posición inicial del tren como
`tile * 1024 + desplazamiento` (`cRouteCoordinate` + `cTileCoordinate`). Si se sabe el tile
inicial, basta con seguir los saltos de `NX/NZ` al cruzar el borde de un tile.

Comprobado con las capturas (ADR 0004): `NX/NZ` usan el mismo origen que `cTileCoordinate`, y entre
dos ciclos nunca se salta medio tile.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

TILE_M = 1024.0
MEDIO_TILE_M = TILE_M / 2


@dataclass(frozen=True)
class Punto:
    x: float
    z: float

    def distancia(self, otro: Punto) -> float:
        return math.hypot(self.x - otro.x, self.z - otro.z)


def mundo(tile: int, desplazamiento: float) -> float:
    """Coordenada del mundo de un `cFarCoordinate` (tile y desplazamiento dentro del tile)."""
    return tile * TILE_M + desplazamiento


def tile_de(coordenada: float) -> int:
    return math.floor(coordenada / TILE_M)


def tile_siguiente(tile: int, antes: float, ahora: float) -> int:
    """El tile tras pasar de `antes` a `ahora` (`NX` o `NZ` de dos ciclos seguidos)."""
    delta = ahora - antes
    if delta < -MEDIO_TILE_M:
        return tile + 1  # pasó de ~1024 a ~0: tile siguiente
    if delta > MEDIO_TILE_M:
        return tile - 1
    return tile


@dataclass(frozen=True, slots=True)
class EnTesela:
    """Dónde está el tren: su tesela y `NX/NZ` dentro de ella."""

    tesela: tuple[int, int]
    nx: float
    nz: float

    @property
    def punto(self) -> Punto:
        return Punto(mundo(self.tesela[0], self.nx), mundo(self.tesela[1], self.nz))

    def mover(self, nx: float, nz: float) -> EnTesela:
        """La posición del ciclo siguiente, en otra tesela si ha cruzado el borde."""
        tx, tz = self.tesela
        tesela = (tile_siguiente(tx, self.nx, nx), tile_siguiente(tz, self.nz, nz))
        return EnTesela(tesela, nx, nz)
