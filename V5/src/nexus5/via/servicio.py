"""El servicio del jugador: sus paradas en orden y desde dónde sale (R-01).

Quién lo lee del juego: `nexus5.adaptadores.juego.escenario`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from nexus5.via.posicion import Punto


@dataclass(frozen=True)
class Parada:
    nombre: str
    entidad: str
    hora_s: float
    """Segundos desde el inicio del escenario (0 si no tiene)."""
    duracion_s: float
    paso: bool
    """Se pasa sin parar: `Waypoint` = 1, o `MinSpeed` > 0 (velocidad mínima de paso; 520 puntos en
    443 escenarios, ninguno de recoger pasajeros)."""
    tipo: str
    """Clase de la instrucción (`cStopAtDestinations`, `cPickupPassengers`, …)."""
    posicion: Punto | None = None


@dataclass(frozen=True)
class Servicio:
    nombre: str
    inicio_s: float
    """Hora del juego al empezar (segundos desde medianoche)."""
    rv_inicial: list[str]
    vehiculo: str
    blueprint: str
    posicion_inicial: Punto | None
    tile_inicial: tuple[int, int] | None
    paradas: list[Parada] = field(default_factory=lambda: list[Parada]())
    destino_final: str = ""
