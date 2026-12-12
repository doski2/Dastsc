"""En qué tesela está el tren, a partir de `NX/NZ` (R-01, J31)."""

from __future__ import annotations

import math

from nexus5.via.geometria import Punto2
from nexus5.via.posicion import Seguidor, SeguidorTile
from nexus5.via.red import Red, unitario

PASO_RUMBO_M = 3.0
"""La marcha se mide entre dos puntos separados al menos esto."""
RADIO_TESELA_M = 3.0
MIN_COSENO_VIA = 0.97
"""La marcha de una tesela buena va por la vía (±14°); la de una falsa, a menudo, la cruza."""


class BuscadorDeTesela:
    """Encuentra la tesela del tren llevando todas las posibles a la vez.

    `NX/NZ` caben sobre la vía en varias teselas (el 57 % de los puntos de Washington–Baltimore y el
    14 % de los de Cross City). Al moverse el tren, las falsas se salen de la vía o la cruzan."""

    def __init__(self, red: Red) -> None:
        self.red = red
        self._vivas: list[tuple[tuple[int, int], Seguidor, Punto2]] = []

    @property
    def posibles(self) -> int:
        return len(self._vivas)

    def paso(self, nx: float, nz: float) -> tuple[tuple[int, int], Seguidor] | None:
        """La tesela de partida (la del primer ciclo desde que empezó a buscar) y su seguidor,
        cuando solo queda una."""
        if not self._vivas:
            for tx, tz in self.red.teselas_posibles(nx, nz, RADIO_TESELA_M):
                seguidor = Seguidor(SeguidorTile(tx), SeguidorTile(tz))
                p = seguidor.paso(nx, nz)
                self._vivas.append(((tx, tz), seguidor, (p.x, p.z)))
        else:
            quedan: list[tuple[tuple[int, int], Seguidor, Punto2]] = []
            for tesela, seguidor, antes in self._vivas:
                p = seguidor.paso(nx, nz)
                pos = self.red.situar((p.x, p.z), radio=RADIO_TESELA_M)
                if pos is None:
                    continue
                if math.dist(antes, (p.x, p.z)) >= PASO_RUMBO_M:
                    mx, mz = unitario((p.x - antes[0], p.z - antes[1]))
                    tx, tz = self.red.rumbo(pos.tramo, pos.d)
                    if abs(mx * tx + mz * tz) < MIN_COSENO_VIA:
                        continue
                    antes = (p.x, p.z)
                quedan.append((tesela, seguidor, antes))
            self._vivas = quedan
        if len(self._vivas) == 1:
            return self._vivas[0][0], self._vivas[0][1]
        return None
