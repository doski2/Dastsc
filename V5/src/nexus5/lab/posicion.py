"""Posición absoluta del tren a partir del tile inicial y de `NX/NZ` (R-01, vía A).

Hechos (R-01): `getNearPosition` da la posición **dentro del tile** (0–1024 m en X y Z) y
`getFarPosition` da 0 en la 323. El escenario guarda la posición inicial del tren como
`tile * 1024 + desplazamiento` (`cRouteCoordinate` + `cTileCoordinate`). Si se sabe el tile
inicial, basta con seguir los saltos de `NX/NZ` al cruzar el borde de un tile.

Hipótesis que hay que comprobar en el juego (por eso esto vive en el laboratorio): que `NX/NZ`
usan el mismo origen que `cTileCoordinate` y que nunca se salta más de medio tile entre ciclos.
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


@dataclass
class SeguidorTile:
    """Sigue el tile del tren con los saltos de `NX/NZ` (un eje)."""

    tile: int
    anterior: float | None = None
    saltos: int = 0

    def paso(self, local: float) -> float:
        """Recibe el `NX` (o `NZ`) del ciclo y devuelve la coordenada del mundo."""
        if self.anterior is not None:
            delta = local - self.anterior
            if delta < -MEDIO_TILE_M:
                self.tile += 1  # pasó de ~1024 a ~0: tile siguiente
                self.saltos += 1
            elif delta > MEDIO_TILE_M:
                self.tile -= 1
                self.saltos += 1
        self.anterior = local
        return mundo(self.tile, local)


@dataclass
class Seguidor:
    """Los dos ejes a la vez."""

    x: SeguidorTile
    z: SeguidorTile

    @classmethod
    def desde_mundo(cls, inicial: Punto) -> Seguidor:
        return cls(SeguidorTile(tile_de(inicial.x)), SeguidorTile(tile_de(inicial.z)))

    def paso(self, nx: float, nz: float) -> Punto:
        return Punto(self.x.paso(nx), self.z.paso(nz))
