"""Normalizar: `Lectura` → `Medidas` (arquitectura.md § 3.1).

Es la única etapa que sabe de unidades y de nombres del juego, y los saca de `campos.json`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import isfinite

from nexus5.nucleo.lectura import CARTELES_PEDIDOS, CartelLeido, Lectura, SenalLeida

LIMITE_MIN_MS, LIMITE_MAX_MS = 1.0, 150.0
"""Fuera de aquí no es un límite: con una señal en rojo da velocidades imposibles (R-06)."""


@dataclass(frozen=True, slots=True)
class Campo:
    """De dónde sale un dato genérico y por cuánto se multiplica para tenerlo en SI."""

    origen: str
    es_mando: bool
    factor: float = 1.0


@dataclass(frozen=True, slots=True)
class Medidas:
    t_s: float
    v_ms: float | None
    """Siempre positiva: el sentido lo pone `situar`."""
    palanca: float | None
    """Posición de la palanca de freno, en las unidades del juego."""
    limite_ms: float | None
    """El menor de vía y señal."""
    carteles: tuple[CartelLeido, ...]
    """Los que tienen un límite y una distancia que valen, de más cerca a más lejos."""
    senales: tuple[SenalLeida, ...]
    valores: Mapping[str, float | None] = field(default_factory=dict[str, float | None])
    """Todos los de `campos.json`, en SI."""
    carteles_llenos: bool = False
    """Han llegado todos los que se piden: detrás del último puede haber más."""


def _limite(x: float | None) -> float | None:
    return x if x is not None and LIMITE_MIN_MS <= x <= LIMITE_MAX_MS else None


def normalizar(lectura: Lectura, campos: Mapping[str, Campo]) -> Medidas:
    valores: dict[str, float | None] = {}
    for nombre, c in campos.items():
        x = (lectura.mandos if c.es_mando else lectura.datos).get(c.origen)
        valores[nombre] = x * c.factor if x is not None and isfinite(x) else None
    v = valores.get("velocidad_ms")
    limites = [_limite(lectura.datos.get(k)) for k in ("lim_via", "lim_senal")]
    carteles = [c for c in lectura.carteles if _limite(c.limite) is not None]
    return Medidas(
        t_s=lectura.simt,
        v_ms=None if v is None else abs(v),
        palanca=valores.get("mando_freno"),
        limite_ms=min((x for x in limites if x is not None), default=None),
        carteles=tuple(
            sorted(
                (c for c in carteles if c.distancia is not None),
                key=lambda c: c.distancia or 0.0,
            )
        ),
        senales=lectura.senales,
        valores=valores,
        carteles_llenos=len(lectura.carteles) >= CARTELES_PEDIDOS,
    )
