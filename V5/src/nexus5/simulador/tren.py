"""El tren simulado: `fisica.json` hacia delante (familia `curva`).

No comparte código con el mando a propósito: un fallo en la curva al revés no se puede tapar con el
mismo fallo aquí. La idea es la de TSW6 V3 (`simulador/tren.py`); cambia la respuesta del freno, que
en la 323 sube y baja en línea recta y sin retraso (R-07).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import cast

from nexus5.config.capas import ConfigResuelta


@dataclass(frozen=True, slots=True)
class Fisica:
    suelto: float
    """Posición de la palanca con el freno suelto."""
    sentido: int
    """Hacia dónde frena la palanca: +1 o −1."""
    bandas_ms: tuple[float, ...]
    curva: tuple[tuple[float, tuple[float, ...]], ...]
    """(cuánto se aparta la palanca de `suelto`, m/s² en cada banda), de menos a más freno."""
    apretar_ms3: float
    soltar_ms3: float
    c0_ms2: float
    c2_s2_m: float
    pendiente_ms2_por_pct: float
    umbral_pendiente_pct: float
    """Por debajo, el juego no aplica la pendiente de ese coche (J42)."""
    coche_m: float

    @classmethod
    def de_config(cls, config: ConfigResuelta) -> Fisica:
        sentido = int(config.numero("tren.mandos.freno.sentido"))
        suelto = config.numero("tren.mandos.freno.suelto")
        factor = config.numero("fisica.factor_freno")
        bandas = cast("tuple[float, ...]", config.valor("fisica.curva.bandas_ms"))
        muescas = cast("Mapping[str, tuple[float, ...]]", config.valor("fisica.curva.muescas"))
        curva = [(0.0, (0.0,) * len(bandas))]
        for posicion, decels in muescas.items():
            recorrido = (float(posicion) - suelto) * sentido
            curva.append((recorrido, tuple(a * factor for a in decels)))
        return cls(
            suelto=suelto,
            sentido=sentido,
            bandas_ms=tuple(float(b) for b in bandas),
            curva=tuple(sorted(curva)),
            apretar_ms3=config.numero("fisica.respuesta.apretar_ms3"),
            soltar_ms3=config.numero("fisica.respuesta.soltar_ms3"),
            c0_ms2=config.numero("fisica.resistencia.c0_ms2"),
            c2_s2_m=config.numero("fisica.resistencia.c2_s2_m"),
            pendiente_ms2_por_pct=config.numero("fisica.resistencia.pendiente_ms2_por_pct"),
            umbral_pendiente_pct=config.numero("fisica.resistencia.umbral_pendiente_pct"),
            coche_m=config.numero("fisica.resistencia.coche_m"),
        )

    def freno(self, palanca: float, v_ms: float) -> float:
        """Deceleración del freno cuando ya ha hecho todo su efecto. Entre muescas, en proporción;
        más allá de la última medida, la última."""
        recorrido = (palanca - self.suelto) * self.sentido
        puntos = [(x, interpolar(self.bandas_ms, a, v_ms)) for x, a in self.curva]
        return interpolar([x for x, _ in puntos], [a for _, a in puntos], recorrido)

    def pendiente(self, por_coche_pct: Sequence[float]) -> float:
        """Deceleración por la pendiente, con la de cada coche (+ = sube)."""
        cuentan = [g for g in por_coche_pct if abs(g) >= self.umbral_pendiente_pct]
        return self.pendiente_ms2_por_pct * sum(cuentan) / max(len(por_coche_pct), 1)

    def resistencia(self, v_ms: float, por_coche_pct: Sequence[float]) -> float:
        """Deceleración sin freno ni tracción."""
        rodar = self.c0_ms2 + self.c2_s2_m * v_ms * v_ms if v_ms > 0 else 0.0
        return rodar + self.pendiente(por_coche_pct)


def interpolar(xs: Sequence[float], ys: Sequence[float], x: float) -> float:
    """Entre dos puntos, en proporción; fuera de ellos, el del extremo."""
    if x <= xs[0]:
        return ys[0]
    for (x0, y0), (x1, y1) in pairwise(zip(xs, ys, strict=True)):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return ys[-1]


@dataclass(frozen=True, slots=True)
class Tren:
    """El tren en un momento."""

    x_m: float
    v_ms: float
    palanca: float
    freno_ms2: float = 0.0
    """Lo que frena ahora: persigue a lo que pide la palanca."""
    acel_ms2: float = 0.0
    """Aceleración del último paso, negativa al frenar."""


def avanzar(
    fisica: Fisica,
    tren: Tren,
    palanca: float,
    dt_s: float,
    por_coche_pct: Sequence[float] = (),
    traccion_ms2: float = 0.0,
    factor_real: float = 1.0,
) -> Tren:
    """El tren `dt_s` después.

    - `por_coche_pct`: la pendiente bajo cada coche; vacía, en llano.
    - `factor_real`: cuánto frena este tren respecto a lo medido, para probar que V5 no depende de
      que la física sea exacta.
    """
    pedido = fisica.freno(palanca, tren.v_ms) * factor_real
    if pedido > tren.freno_ms2:
        freno = min(pedido, tren.freno_ms2 + fisica.apretar_ms3 * dt_s)
    else:
        freno = max(pedido, tren.freno_ms2 - fisica.soltar_ms3 * dt_s)
    empuje = traccion_ms2 - fisica.resistencia(tren.v_ms, por_coche_pct)
    medio = (tren.freno_ms2 + freno) / 2
    if tren.v_ms <= 0 and empuje <= medio:
        # Parado, el freno aguanta. Cuesta arriba y suelto se iría hacia atrás: V5 no lo simula.
        return replace(tren, v_ms=0.0, palanca=palanca, freno_ms2=freno, acel_ms2=0.0)
    a = empuje - medio
    v = tren.v_ms + a * dt_s
    if v < 0:  # se para dentro del paso
        avance = tren.v_ms * tren.v_ms / (2 * -a)
        return Tren(tren.x_m + avance, 0.0, palanca, freno, a)
    return Tren(tren.x_m + (tren.v_ms + v) / 2 * dt_s, v, palanca, freno, a)
