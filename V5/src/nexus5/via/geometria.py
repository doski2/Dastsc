"""Geometría de la vía y andenes de una ruta (R-01): solo cuentas, sin ficheros.

- `Tramo`: la curva de un tramo de vía, como segmentos (recta, arco y clotoide).
- `Anden`: los trozos de vía que ocupa un andén, y dónde quedan sus extremos y su centro.

Quién los lee del juego: `nexus5.adaptadores.juego.tracks`. La red está en `nexus5.via.red`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

TRAMO_NULO = "00000000-0000-0000-0000-000000000000"
Punto2 = tuple[float, float]
PARTES_CLOTOIDE = 8


# ---------------------------------------------------------------- geometría


@dataclass(frozen=True)
class Segmento:
    tipo: str
    """`cCurveStraight`, `cCurveArc` o `cCurveEasement`."""
    longitud: float
    inicio: Punto2
    tangente: Punto2
    giro: float = 0.0
    """Curvatura con signo al empezar (rad/m); el convenio se comprobó con los 651 arcos de
    Cross City (error máximo al empalmar con el segmento siguiente: 5 mm)."""
    cambio: float = 0.0
    """Lo que cambia la curvatura por metro en `cCurveEasement` (rad/m²). Comprobado con las 534
    clotoides de Cross City que tienen un segmento detrás: error mediano de 2 mm al empalmar, y
    95 de cada 100 por debajo de 0,27 m (lo peor, 1,1 m a lo largo de la vía)."""

    def punto(self, u: float) -> Punto2:
        """Posición a `u` metros de su principio."""
        (x, z), (tx, tz) = self.inicio, self.tangente
        if self.giro == 0 and self.cambio == 0:
            return x + tx * u, z + tz * u
        a0 = math.atan2(tz, tx)
        if self.cambio == 0:
            a = a0 + self.giro * u
            return x + (math.sin(a) - math.sin(a0)) / self.giro, z - (
                math.cos(a) - math.cos(a0)
            ) / self.giro
        # Clotoide: regla de Simpson sobre la dirección (giran menos de 10°).
        h = u / PARTES_CLOTOIDE
        sx = sz = 0.0
        for i in range(PARTES_CLOTOIDE + 1):
            v = i * h
            a = a0 + (self.giro + self.cambio * v / 2) * v
            peso = 1 if i in (0, PARTES_CLOTOIDE) else 4 if i % 2 else 2
            sx += peso * math.cos(a)
            sz += peso * math.sin(a)
        return x + sx * h / 3, z + sz * h / 3


@dataclass
class Tramo:
    """Un tramo de vía (ribbon) como lista de segmentos."""

    segmentos: list[Segmento] = field(default_factory=lambda: list[Segmento]())

    @property
    def longitud(self) -> float:
        return sum(s.longitud for s in self.segmentos)

    def punto(self, d: float) -> Punto2:
        """Posición en el mundo a `d` metros del principio del tramo."""
        acum = 0.0
        for i, s in enumerate(self.segmentos):
            ultimo = i == len(self.segmentos) - 1
            if d <= acum + s.longitud or ultimo:
                u = d - acum
                x, z = s.punto(u)
                if s.tipo == "cCurveEasement" and not ultimo and s.longitud > 0:
                    # Lo que falta hasta el segmento siguiente, repartido: exacta en los extremos.
                    (qx, qz), (fx, fz) = self.segmentos[i + 1].inicio, s.punto(s.longitud)
                    f = u / s.longitud
                    return x + (qx - fx) * f, z + (qz - fz) * f
                return x, z
            acum += s.longitud
        return self.segmentos[0].inicio if self.segmentos else (0.0, 0.0)


# ---------------------------------------------------------------- andenes


@dataclass(frozen=True)
class TrozoDeAnden:
    tramo: str
    desde: float
    hasta: float


@dataclass
class Anden:
    nombre: str
    trozos: list[TrozoDeAnden] = field(default_factory=lambda: list[TrozoDeAnden]())
    tipo: str = ""
    """Nombre de la entidad del marcador («Marker - platform»; los `[Railfan]` son otra cosa)."""
    extremos: tuple[Punto2, Punto2] | None = None
    """Los dos extremos del andén en el mundo (sin orden: el sentido lo da la marcha)."""
    centro: Punto2 | None = None
    """Punto medio a lo largo de la vía (no de la cuerda: en curva se separan metros). Es donde
    está el marcador de `scenarios.db`."""

    @property
    def longitud(self) -> float:
        return sum(abs(t.hasta - t.desde) for t in self.trozos)


def situar(andenes: dict[str, Anden], tramos: dict[str, Tramo]) -> None:
    """Rellena los extremos de cada andén: los dos puntos más alejados entre sus trozos."""
    for anden in andenes.values():
        puntos: list[Punto2] = []
        for t in anden.trozos:
            tramo = tramos.get(t.tramo)
            if tramo is not None:
                puntos += [tramo.punto(t.desde), tramo.punto(t.hasta)]
        if len(puntos) >= 2:
            anden.extremos = max(
                ((p, q) for p in puntos for q in puntos), key=lambda pq: math.dist(pq[0], pq[1])
            )
        anden.centro = _mitad_por_la_via(anden, tramos)


def _mitad_por_la_via(anden: Anden, tramos: dict[str, Tramo]) -> Punto2 | None:
    """El punto a media longitud recorriendo los trozos en el orden de `Tracks.bin` (el primero es
    el que lleva el nombre; con varios trozos se supone que siguen ese orden)."""
    mitad = anden.longitud / 2
    for t in anden.trozos:
        largo = abs(t.hasta - t.desde)
        tramo = tramos.get(t.tramo)
        if mitad <= largo and tramo is not None:
            paso = mitad if t.hasta >= t.desde else -mitad
            return tramo.punto(t.desde + paso)
        mitad -= largo
    return None
