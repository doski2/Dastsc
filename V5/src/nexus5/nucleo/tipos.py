"""Los tipos que pasan de una etapa a otra (arquitectura.md § 8). Todo en SI.

Adaptado de TSW6 V3 (`nucleo/tipos.py`): aquí la familia de mando dice de qué es capaz el freno
(`Capacidad`) y los modos son los de arquitectura.md § 5.2.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True, slots=True)
class Objetivo:
    politica: str
    clave: str
    """Para reconocerlo en el ciclo siguiente: el nombre del andén, el límite del cartel…"""
    motivo: str
    v_ms: float = 0.0
    """A qué velocidad hay que llegar."""
    distancia_m: float = 0.0
    """Hasta el límite real: el cartel, la señal o el final del andén."""
    margen_m: float = 0.0
    """El plan es llegar estos metros antes."""
    holgura_ms: float = 0.0
    """Pasar así de rápido por encima de `v_ms` todavía no es fallar."""
    a_ms2: float | None = None
    """Una deceleración directa en vez de una distancia (pasarse del límite vigente)."""
    mantener: bool = False
    """Puede alargar una frenada, pero no empezarla."""

    @property
    def es_parada(self) -> bool:
        return self.a_ms2 is None and self.v_ms == 0.0


@dataclass(frozen=True, slots=True)
class Propuesta:
    politica: str
    objetivos: tuple[Objetivo, ...] = ()
    avisos: tuple[str, ...] = ()
    acciones: tuple[str, ...] = ()
    """Vacías en la v1: es el hueco para pulsar el AWS (0007, A4)."""


@dataclass(frozen=True, slots=True)
class Capacidad:
    """Lo que puede hacer el freno ahora. Deceleraciones del tren, ya con la pendiente."""

    a_minima_ms2: float
    """Lo menos que frena sin soltarlo."""
    a_confort_ms2: float
    """Con lo que se planifica."""
    a_max_ms2: float
    """Servicio máximo."""
    retardo_s: float
    """Hasta que el freno hace efecto, desde como está ahora."""
    a_ahora_ms2: float
    """Lo que decelera el tren en este momento."""
    frena_otro: bool = False
    """La palanca ya frena y no la puso V5."""
    retardo_minima_s: float | None = None
    """Como `retardo_s`, pero hasta el freno más suave; `None`: el mismo."""
    cuesta_adelante_ms2: tuple[float, ...] = ()
    """Lo que cambia todo esto por la cuesta tras avanzar 1, 2… veces `mundo.PASO_ADELANTE_M`."""


class Modo(StrEnum):
    LIBRE = "libre"
    """La palanca es del jugador."""
    FRENAR = "frenar"
    APURAR = "apurar"
    """Con la frenada normal ya no se llega: más freno, y se anota."""
    NO_LLEGA = "no_llega"
    """Ni con el servicio máximo: lo máximo y aviso fuerte (contrato, C2)."""
    PARADO = "parado"
    CEDER = "ceder"
    SIN_DATOS = "sin_datos"


MODOS_FRENANDO = frozenset({Modo.FRENAR, Modo.APURAR, Modo.NO_LLEGA, Modo.PARADO})


@dataclass(frozen=True, slots=True)
class Evaluado:
    objetivo: Objetivo
    a_plan_ms2: float
    """La que hace falta para llegar con margen: decide cuándo y cuánto frenar."""
    a_limite_ms2: float
    """La que hace falta para no pasarse de verdad: dice si todavía se llega."""


@dataclass(frozen=True, slots=True)
class Decision:
    modo: Modo
    a_ms2: float | None
    """Deceleración que se pide al mando; `None` si no manda V5."""
    motivo: str
    evaluados: tuple[Evaluado, ...] = ()
    """El que manda primero; los demás, de más a menos exigente."""
    justo: bool = False
    """Se empieza con lo justo, sin reserva: la frenada final, que se empieza cuando el freno más
    suave deja el tren en el punto. Con reserva frenaría de más y volvería a soltar (sesión 38)."""
    fuerte: bool = False
    """Se planifica con el servicio máximo y no con `a_confort_ms2`: se va muy tarde (ADR 0008)."""

    @property
    def ganador(self) -> Evaluado | None:
        return self.evaluados[0] if self.evaluados else None


@dataclass(frozen=True, slots=True)
class Orden:
    """Una orden para el plugin (contrato § 7). Solo existe cuando hay algo que mover."""

    seq: int
    caduca_s: float
    mandos: tuple[tuple[str, float], ...]
    """En el orden en que se escriben."""
