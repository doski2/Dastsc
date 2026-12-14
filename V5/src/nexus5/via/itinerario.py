"""Qué parada del servicio es la siguiente y a qué distancia está por la vía (R-01, ADR 0004).

`seguir` lleva la cuenta de la parada siguiente con la posición y la velocidad. No guarda nada:
recibe el `Estado` del ciclo anterior y devuelve el nuevo.

- una parada queda hecha cuando el tren se para al menos 20 s con el punto de `getNearPosition`
  (centro del primer coche) dentro del andén o poco pasado, y luego arranca; o si lo deja atrás de
  largo. Las paradas de verdad de las capturas duran 48–93 s; las de arrimarse o la frenada de
  emergencia al pasarse, menos de 12 s;
- un punto de paso queda hecho al pasarlo;
- si la captura empieza a mitad de servicio, la primera parada es la más cercana por delante.

Si el tren dice cómo están las puertas, manda eso en vez de los 20 s: la parada queda hecha cuando
se han abierto y se han vuelto a cerrar (arquitectura.md § 4).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from nexus5.via.geometria import Anden
from nexus5.via.red import HastaAnden, PosicionEnVia, Red
from nexus5.via.servicio import Parada, Servicio

PARADO_MS = 0.02
EN_MARCHA_MS = 1.0
PASADO_DE_LARGO_M = 100.0
"""Una parada que queda tan atrás ya no se va a hacer (las paradas pasadas que valen, como la de
Duddeston con el primer coche fuera, quedan a menos de 30 m)."""
PASADO_PARADO_M = 60.0
"""Parado con el punto del tren hasta aquí más allá del final del andén cuenta como parada."""
PARADA_MINIMA_S = 20.0
DIA_S = 86400.0


@dataclass(frozen=True)
class Etapa:
    parada: Parada
    anden: Anden | None
    """El marcador de `Tracks.bin` con el nombre de la parada; `None` si no hay."""
    hora_s: float | None = None
    """Hora del juego a la que la pone el horario (s desde medianoche); `None` si no tiene."""


def etapas(servicio: Servicio, andenes: dict[str, Anden]) -> list[Etapa]:
    return [
        Etapa(
            p,
            andenes.get(p.nombre),
            (servicio.inicio_s + p.hora_s) % DIA_S if p.hora_s > 0 else None,
        )
        for p in servicio.paradas
    ]


@dataclass(frozen=True)
class Estado:
    """Lo que hay que recordar de un ciclo al siguiente."""

    indice: int
    """Etapa siguiente; `len(etapas)` cuando se acabó el servicio."""
    hasta: HastaAnden | None
    """Distancia por la vía a su andén (`None` si no se llega o no hay andén)."""
    parado_desde: float | None
    """Hora desde la que el tren está parado en el andén de la etapa."""
    abrio: bool = False
    """En esta parada ya se han abierto las puertas."""
    hecha: bool = False
    """La etapa siguiente ya está hecha: el tren solo tiene que arrancar."""


def _sincronizar(etapas: Sequence[Etapa], red: Red, pos: PosicionEnVia) -> int:
    """La etapa más cercana por delante (o en la que está el tren); a igual distancia, la
    primera."""
    mejor: tuple[float, int] | None = None
    for i, e in enumerate(etapas):
        if e.anden is None:
            continue
        h = red.hasta_anden(pos, e.anden, atras=0.0)
        if h is not None and (mejor is None or h.entrada < mejor[0]):
            mejor = (h.entrada, i)
    return mejor[1] if mejor is not None else 0


def seguir(
    etapas: Sequence[Etapa],
    red: Red,
    antes: Estado | None,
    pos: PosicionEnVia,
    v: float,
    t: float,
    puertas_cerradas: bool | None = None,
) -> Estado:
    """La parada siguiente en este ciclo. `antes` es el estado del anterior; `None`, al empezar.

    `puertas_cerradas`: `None` si el tren no lo dice."""
    abrio = antes is not None and antes.abrio
    hecha = antes is not None and antes.hecha
    indice = antes.indice if antes is not None else _sincronizar(etapas, red, pos)
    parado_desde = antes.parado_desde if antes is not None else None
    for i in range(indice, len(etapas)):
        if i != indice:
            parado_desde, abrio, hecha = None, False, False  # era del andén anterior
        etapa = etapas[i]
        if etapa.anden is None:
            continue
        h = red.hasta_anden(pos, etapa.anden, atras=PASADO_DE_LARGO_M + 50.0)
        if h is not None and h.fin < (0 if etapa.parada.paso else -PASADO_DE_LARGO_M):
            continue  # atrás: hecha o pasada de largo
        if not etapa.parada.paso:
            en_anden = h is not None and h.entrada <= 0 and h.fin > -PASADO_PARADO_M
            if abs(v) < PARADO_MS and en_anden:
                parado_desde = t if parado_desde is None else parado_desde
            elif abs(v) > EN_MARCHA_MS and parado_desde is not None:
                if hecha:
                    continue  # ha parado y arranca
                parado_desde = None
            if parado_desde is not None:
                abrio = abrio or puertas_cerradas is False
                if puertas_cerradas is None:
                    hecha = hecha or t - parado_desde >= PARADA_MINIMA_S
                else:
                    hecha = abrio and puertas_cerradas
        return Estado(i, h, parado_desde, abrio, hecha)
    return Estado(len(etapas), None, None)
