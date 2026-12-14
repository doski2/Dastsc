"""Horario: cuánto se va tarde a la parada siguiente, y con eso, cuánto freno se usa (ADR 0008).

    retraso = hora del juego + lo que falta para llegar − hora del horario

Lo que falta se cuenta yendo al límite (o más rápido, si ya se va) y frenando con la frenada de
siempre: es la llegada más temprana razonable, así que en la duda se va «a tiempo» y se frena suave.

Con el retraso se elige un nivel. Cada nivel solo cambia cuándo se empieza a frenar y si vale B3:
la regla del árbitro es la misma. Mientras V5 frena, el nivel no cambia: la frenada acaba como
empezó.

Función pura: el nivel de antes va en `MemoriaHorario`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from nexus5.nucleo.mundo import EstadoMundo

DIA_S = 86400.0
V_MIN_MS = 1.0
"""Más despacio, lo que falta para llegar no dice nada (parado en un andén, arrancando)."""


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


@dataclass(frozen=True, slots=True)
class Horario:
    """Lo que el horario dice en este ciclo."""

    nivel: Nivel
    retraso_s: float | None
    a_inicio_ms2: float
    fuerte: bool
    """Vale B3 para planificar (ADR 0007, A5, enmendada por la 0008)."""


def falta_s(v_ms: float, distancia_m: float, v_crucero_ms: float, a_ms2: float) -> float:
    """Segundos hasta parar a `distancia_m`, yendo a `v_crucero_ms` y frenando con `a_ms2`."""
    v = max(v_ms, v_crucero_ms)
    frenada = v * v / (2 * a_ms2)
    if distancia_m <= frenada:
        return 2 * distancia_m / max(v_ms, V_MIN_MS)
    return (distancia_m - frenada) / v + v / a_ms2


def retraso_s(mundo: EstadoMundo, a_ms2: float) -> float | None:
    """Segundos de retraso a la parada siguiente (negativo: adelantado); `None` si no se sabe."""
    p, v, hora = mundo.situacion.parada, mundo.v_ms, mundo.medidas.valores.get("hora_s")
    if p is None or p.hora_s is None or hora is None or v is None or v < V_MIN_MS:
        return None
    if not math.isfinite(p.distancia_fin_m) or p.distancia_fin_m <= 0:
        return None
    llegada = hora + falta_s(v, p.distancia_fin_m, mundo.limite_ms or v, a_ms2)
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
    retraso = retraso_s(mundo, perfil.a_inicio_ms2)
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
    return horario, MemoriaHorario(nivel, guardado)
