"""Horario: cuánto se va tarde a la parada siguiente, y con eso, cuánto freno se usa (ADR 0008).

    retraso = hora del juego + lo que falta para llegar − hora del horario

Lo que falta se cuenta yendo al límite (o más rápido, si ya se va) y frenando con la frenada de
siempre: es la llegada más temprana razonable, así que en la duda se va «a tiempo» y se frena suave.
El límite es el de cada tramo hasta la parada, con los carteles que da el plugin: con solo el de
ahora, salir de un andén a 10 mph contaba 4 km a 10 mph y daba «muy tarde» (sesión 41). Y el
plugin quita el cartel en cuanto lo pasa la punta, pero el límite de la vía cambia cuando lo pasa la
cola: mientras, cuenta el del último cartel que pasó la punta (`MemoriaHorario.limite_punta_ms`).

Con el retraso se elige un nivel. Cada nivel solo cambia cuándo se empieza a frenar y si vale B3:
la regla del árbitro es la misma. Mientras V5 frena, el nivel no cambia: la frenada acaba como
empezó.

Función pura: el nivel de antes va en `MemoriaHorario`.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from nexus5.nucleo.mundo import EstadoMundo

DIA_S = 86400.0
V_MIN_MS = 1.0
"""Más despacio, lo que falta para llegar no dice nada (parado en un andén, arrancando)."""
PASADO_M = 50.0
"""Un cartel que estaba a menos de esto y ya no está en la lista lo ha pasado la punta."""


class Nivel(StrEnum):
    A_TIEMPO = "a tiempo"
    TARDE = "tarde"
    MUY_TARDE = "muy tarde"


@dataclass(frozen=True, slots=True)
class PerfilHorario:
    tarde_s: float
    """Desde este retraso se va `tarde`."""
    muy_tarde_s: float
    histeresis_s: float
    """Para volver al nivel de abajo, el retraso tiene que bajar esto más."""
    a_inicio_ms2: float
    """Se empieza a frenar cuando hace falta esto: a tiempo (`frenado.decel_inicio_ms2`)."""
    a_inicio_tarde_ms2: float
    a_inicio_muy_tarde_ms2: float


@dataclass(frozen=True, slots=True)
class MemoriaHorario:
    nivel: Nivel = Nivel.A_TIEMPO
    retraso_s: float | None = None
    """El último que se pudo calcular."""
    cartel_cerca: tuple[float, float] | None = None
    """(distancia, límite) del cartel de vía más cercano en el ciclo anterior."""
    limite_punta_ms: float | None = None
    """El del último cartel que pasó la punta: el límite de la vía cambia cuando pasa la cola."""


@dataclass(frozen=True, slots=True)
class Horario:
    """Lo que el horario dice en este ciclo."""

    nivel: Nivel
    retraso_s: float | None
    a_inicio_ms2: float
    fuerte: bool
    """Vale B3 para planificar (ADR 0007, A5, enmendada por la 0008)."""


def falta_s(
    v_ms: float,
    distancia_m: float,
    v_crucero_ms: float,
    a_ms2: float,
    carteles: Sequence[tuple[float, float]] = (),
) -> float:
    """Segundos hasta parar a `distancia_m`, yendo al límite y frenando con `a_ms2`.

    Hasta el primer cartel se va a `v_crucero_ms` (o a `v_ms`, si es más); desde cada cartel
    `(distancia, límite)`, a su límite. Los cambios de velocidad, al momento: la llegada más
    temprana. En cada punto, como mucho la velocidad desde la que aún se para con `a_ms2`.
    """
    if v_ms * v_ms / (2 * a_ms2) >= distancia_m:
        return 2 * distancia_m / max(v_ms, V_MIN_MS)
    tramos = [(0.0, max(v_ms, v_crucero_ms))]
    tramos += sorted((x, lim) for x, lim in carteles if 0.0 < x < distancia_m and lim > 0.0)
    total = 0.0
    for k, (x0, vel) in enumerate(tramos):
        x1 = tramos[k + 1][0] if k + 1 < len(tramos) else distancia_m
        # Desde aquí manda la frenada: a menos de vel²/2a de la parada.
        xb = min(max(distancia_m - vel * vel / (2 * a_ms2), x0), x1)
        total += (xb - x0) / max(vel, V_MIN_MS)
        total += (
            math.sqrt(2 * a_ms2 * (distancia_m - xb)) - math.sqrt(2 * a_ms2 * (distancia_m - x1))
        ) / a_ms2
    return total


def _carteles(mundo: EstadoMundo) -> list[tuple[float, float]]:
    """(distancia, límite) de los carteles de vía (tipos 1 y 2; el 3 es de señal), por distancia."""
    return [
        (c.distancia, c.limite)
        for c in mundo.medidas.carteles
        if c.tipo in (1, 2) and c.distancia is not None and c.limite is not None
    ]


def _limite_punta(
    carteles: list[tuple[float, float]], memoria: MemoriaHorario
) -> tuple[tuple[float, float] | None, float | None]:
    cerca = carteles[0] if carteles else None
    punta = memoria.limite_punta_ms
    antes = memoria.cartel_cerca
    if antes is not None and antes[0] < PASADO_M and (cerca is None or cerca[0] > antes[0]):
        punta = antes[1]
    return cerca, punta


def retraso_s(
    mundo: EstadoMundo, a_ms2: float, limite_punta_ms: float | None = None
) -> float | None:
    """Segundos de retraso a la parada siguiente (negativo: adelantado); `None` si no se sabe."""
    p, v, hora = mundo.situacion.parada, mundo.v_ms, mundo.medidas.valores.get("hora_s")
    if p is None or p.hora_s is None or hora is None or v is None or v < V_MIN_MS:
        return None
    if not math.isfinite(p.distancia_fin_m) or p.distancia_fin_m <= 0:
        return None
    crucero = max(mundo.limite_ms or v, limite_punta_ms or 0.0)
    llegada = hora + falta_s(v, p.distancia_fin_m, crucero, a_ms2, _carteles(mundo))
    # La diferencia más corta en el reloj: el servicio puede pasar por medianoche.
    return (llegada - p.hora_s + DIA_S / 2) % DIA_S - DIA_S / 2


def _nivel(retraso: float, antes: Nivel, perfil: PerfilHorario) -> Nivel:
    h = perfil.histeresis_s
    if retraso >= perfil.muy_tarde_s or (
        antes is Nivel.MUY_TARDE and retraso > perfil.muy_tarde_s - h
    ):
        return Nivel.MUY_TARDE
    if retraso >= perfil.tarde_s or (antes is not Nivel.A_TIEMPO and retraso > perfil.tarde_s - h):
        return Nivel.TARDE
    return Nivel.A_TIEMPO


def mirar(
    mundo: EstadoMundo, perfil: PerfilHorario, memoria: MemoriaHorario, frenando: bool
) -> tuple[Horario, MemoriaHorario]:
    cerca, punta = _limite_punta(_carteles(mundo), memoria)
    retraso = retraso_s(mundo, perfil.a_inicio_ms2, punta)
    nivel = memoria.nivel
    if retraso is not None and not frenando:
        nivel = _nivel(retraso, nivel, perfil)
    a = {
        Nivel.A_TIEMPO: perfil.a_inicio_ms2,
        Nivel.TARDE: perfil.a_inicio_tarde_ms2,
        Nivel.MUY_TARDE: perfil.a_inicio_muy_tarde_ms2,
    }[nivel]
    guardado = retraso if retraso is not None else memoria.retraso_s
    horario = Horario(nivel, guardado, a, nivel is Nivel.MUY_TARDE)
    return horario, MemoriaHorario(nivel, guardado, cerca, punta)
