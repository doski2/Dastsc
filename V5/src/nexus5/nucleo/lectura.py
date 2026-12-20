"""`Lectura`: un ciclo del juego tal como llega, en sus unidades (arquitectura.md § 8).

La construye un adaptador; aquí solo están los tipos. Un dato que el juego no da, o que falla, es
`None`: nunca 0. «Sin límite» también llega como `None`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

CARTELES_PEDIDOS = 8
"""Los que se le piden al plugin. Con tantos en la lista, detrás puede haber más."""


@dataclass(frozen=True, slots=True)
class CartelLeido:
    tipo: int
    """1 vía, 2 cartel, 3 señal (R-06)."""
    limite: float | None
    distancia: float | None
    """Metros desde la punta del tren."""


@dataclass(frozen=True, slots=True)
class SenalLeida:
    resultado: int
    basico: int | None
    pro: int | None
    distancia: float | None


@dataclass(frozen=True, slots=True)
class Eco:
    """Cómo va la última orden (contrato § 7.3)."""

    seq: int = -1
    """Última aplicada; -1 = ninguna."""
    t: float | None = None
    antes: tuple[float | None, ...] = ()
    """Cada mando justo antes de aplicarla, en el orden de la orden."""
    rechazada: int = -1
    motivo: str = ""


@dataclass(frozen=True, slots=True)
class Lectura:
    sesion: str
    gen: int
    """Configuración con la que trabaja el plugin; 0 = ninguna."""
    seq: int
    simt: float
    rv: str = ""
    datos: Mapping[str, float | None] = field(default_factory=dict[str, float | None])
    """Los datos comunes por su clave del contrato (`v`, `acel`, `grad`…)."""
    mandos: Mapping[str, float | None] = field(default_factory=dict[str, float | None])
    carteles: tuple[CartelLeido, ...] = ()
    senales: tuple[SenalLeida, ...] = ()
    en_paradas: tuple[int, ...] = ()
    """Paradas de la configuración (1, 2…) en cuya zona está el tren."""
    eco: Eco = Eco()
    script_err: str = ""
    """Último fallo del script de la locomotora (J37); vacío si no hay."""
    errores: int = 0
