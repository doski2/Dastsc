"""En qué tesela está el tren, a partir de `NX/NZ` (R-01, J31).

`NX/NZ` caben sobre la vía en varias teselas (el 57 % de los puntos de Washington–Baltimore y el
14 % de los de Cross City). Se llevan todas las posibles a la vez: al moverse el tren, las falsas se
salen de la vía o la cruzan.

    candidatas = ()
    candidatas = buscar_tesela(red, candidatas, nx, nz)   # en cada ciclo
    if len(candidatas) == 1: ...                          # ya se sabe
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from nexus5.via.geometria import Punto2
from nexus5.via.posicion import EnTesela
from nexus5.via.red import Red, unitario

PASO_RUMBO_M = 3.0
"""La marcha se mide entre dos puntos separados al menos esto."""
RADIO_TESELA_M = 3.0
MIN_COSENO_VIA = 0.97
"""La marcha de una tesela buena va por la vía (±14°); la de una falsa, a menudo, la cruza."""


@dataclass(frozen=True, slots=True)
class Candidata:
    """Una tesela en la que puede estar el tren."""

    partida: tuple[int, int]
    """La tesela al empezar a buscar."""
    ahora: EnTesela
    marcha_desde: Punto2
    """Desde dónde se mide la marcha."""


def _sigue(red: Red, c: Candidata, nx: float, nz: float) -> Candidata | None:
    """La candidata tras moverse, o `None` si ya no puede ser."""
    ahora = c.ahora.mover(nx, nz)
    p = (ahora.punto.x, ahora.punto.z)
    pos = red.situar(p, radio=RADIO_TESELA_M)
    if pos is None:
        return None
    if math.dist(c.marcha_desde, p) < PASO_RUMBO_M:
        return Candidata(c.partida, ahora, c.marcha_desde)
    mx, mz = unitario((p[0] - c.marcha_desde[0], p[1] - c.marcha_desde[1]))
    tx, tz = red.rumbo(pos.tramo, pos.d)
    if abs(mx * tx + mz * tz) < MIN_COSENO_VIA:
        return None
    return Candidata(c.partida, ahora, p)


def buscar_tesela(
    red: Red, candidatas: tuple[Candidata, ...], nx: float, nz: float
) -> tuple[Candidata, ...]:
    """Las teselas que siguen siendo posibles. Con una sola, es esa; sin ninguna, el ciclo siguiente
    empieza de nuevo."""
    if candidatas:
        quedan = (_sigue(red, c, nx, nz) for c in candidatas)
        return tuple(c for c in quedan if c is not None)
    nuevas = (EnTesela(t, nx, nz) for t in red.teselas_posibles(nx, nz, RADIO_TESELA_M))
    return tuple(Candidata(e.tesela, e, (e.punto.x, e.punto.z)) for e in nuevas)
