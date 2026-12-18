"""Mundo: `Medidas` + `Situacion` + memoria → `EstadoMundo` (arquitectura.md § 3.3).

Añade lo que necesita memoria o reglas del tren: deceleración filtrada, pendiente coche a coche,
rojos vistos varias veces y si está frenando el propio tren. Parte de TSW6 V3 (`nucleo/mundo.py`);
aquí no hace falta mirar la pausa, porque en pausa el plugin calla.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from nexus5.nucleo.lectura import Lectura, SenalLeida
from nexus5.nucleo.medidas import Medidas

HUECO_S = 0.5
"""Si `simt` salta más, los filtros empiezan de nuevo."""
CICLOS_SEGUIDOS = 3
"""Los que hay que ver un rojo, o al tren frenando solo, para creérselo (R-08)."""
TAU_FILTRO_S = 0.3
TOLERANCIA_INTERNO = 0.05
SALTO_ROJO_M = 30.0
"""Un rojo que cambia más que esto de distancia es otro."""
BASICO_ROJO, PRO_ROJO = 2, 3
PASO_ADELANTE_M = 10.0
"""Cada cuánto se mira la pendiente que pisará el tren al avanzar (`Situacion.adelante_pct`)."""
ALCANCE_ADELANTE_M = 160.0
"""Hasta dónde: algo más que la frenada final (`arbitro.FINAL_DESDE_M`)."""


class Calidad(StrEnum):
    BUENA = "buena"
    DUDOSA = "dudosa"
    NINGUNA = "ninguna"


@dataclass(frozen=True, slots=True)
class Parada:
    nombre: str
    distancia_fin_m: float
    """Por la vía, de la punta del tren al final del andén en el sentido de la marcha."""
    anden_m: float
    calidad: Calidad
    de_paso: bool = False
    hora_s: float | None = None
    """Hora del juego a la que la pone el horario (s desde medianoche); `None` si no tiene."""


@dataclass(frozen=True, slots=True)
class Situacion:
    """Lo que dice `via/`: dónde está el tren y qué parada toca (§ 3.2)."""

    parada: Parada | None = None
    por_coche_pct: tuple[float, ...] = ()
    """Pendiente bajo cada coche (+ = sube). Vacía si no se sabe."""
    adelante_pct: tuple[tuple[float, ...], ...] = ()
    """Pendiente bajo cada coche tras avanzar 1, 2… veces `PASO_ADELANTE_M`. Lo que la punta aún
    no ha leído se supone como la de la punta ahora. Vacía si no se sabe."""


@dataclass(frozen=True, slots=True)
class FrenoInterno:
    """El mando interno que dice si frena el propio tren: pide más que la palanca (R-08)."""

    sistema: str
    mando: str
    normal: tuple[tuple[float, float], ...] = ()
    """(lo que pide la palanca, lo que marca el interno) en cada muesca, de menos a más freno, si lo
    normal no es que marquen lo mismo. Vacía: marcan lo mismo."""

    def espera(self, pide: float) -> float:
        """Lo que marca si solo frena la palanca. Entre dos muescas, lo de la más fuerte: al aflojar
        no cambia hasta llegar a la siguiente (377/2)."""
        if not self.normal or pide <= 0:
            return max(pide, 0.0)
        return next((y for x, y in self.normal if pide <= x + 1e-3), self.normal[-1][1])

    def de_mas(self, marca: float, pide: float) -> bool:
        return marca > self.espera(pide) + TOLERANCIA_INTERNO


@dataclass(frozen=True, slots=True)
class PerfilMundo:
    c0_ms2: float
    c2_s2_m: float
    pendiente_ms2_por_pct: float
    umbral_pendiente_pct: float
    """Por debajo, el juego no aplica la pendiente de ese coche (J42)."""
    suelto: float
    sentido: int
    """Hacia dónde frena la palanca: +1 o −1."""
    seguridad: tuple[FrenoInterno, ...] = ()


@dataclass(frozen=True, slots=True)
class EstadoMundo:
    t_s: float
    dt_s: float | None
    """Desde el ciclo anterior; `None` en el primero o tras un hueco."""
    v_ms: float | None
    decel_ms2: float | None
    """Lo que baja la velocidad de un ciclo a otro, filtrado; positiva al frenar. No sale de la
    aceleración que da el juego: en una de las dos cabinas llega con el signo al revés (J46)."""
    resistencia_ms2: float
    """Lo que decelera el tren sin freno ni tracción. Negativa: la cuesta empuja."""
    palanca: float | None
    limite_ms: float | None
    rojo_m: float | None
    """Distancia al primer rojo, ya confirmado."""
    situacion: Situacion
    frena_el_tren: tuple[str, ...]
    longitud_m: float | None
    medidas: Medidas
    faltan: tuple[str, ...] = ()
    cuesta_adelante_ms2: tuple[float, ...] = ()
    """Lo que cambia la deceleración por la cuesta, respecto a la de ahora, tras avanzar 1, 2…
    veces `PASO_ADELANTE_M`. Vacía si no se sabe: entonces, como ahora."""


@dataclass(frozen=True, slots=True)
class MemoriaMundo:
    t_s: float | None = None
    v_ms: float | None = None
    decel_ms2: float | None = None
    rojo_m: float | None = None
    rojo_veces: int = 0
    interno_veces: int = 0


def es_rojo(s: SenalLeida) -> bool:
    """El estado «pro» solo cuenta si falta el básico: en el Acela no es fiable (R-06)."""
    return s.basico == BASICO_ROJO if s.basico is not None else s.pro == PRO_ROJO


def _frenan(lectura: Lectura, palanca: float | None, perfil: PerfilMundo) -> tuple[str, ...]:
    if palanca is None:
        return ()
    pide = (palanca - perfil.suelto) * perfil.sentido
    return tuple(
        s.sistema
        for s in perfil.seguridad
        if (x := lectura.mandos.get(s.mando)) is not None and s.de_mas(x, pide)
    )


def _pendiente(por_coche_pct: tuple[float, ...], perfil: PerfilMundo) -> float:
    """Lo que decelera el tren por la cuesta; el juego no cuenta un coche por debajo del umbral."""
    cuentan = [g for g in por_coche_pct if abs(g) >= perfil.umbral_pendiente_pct]
    return perfil.pendiente_ms2_por_pct * sum(cuentan) / max(len(por_coche_pct), 1)


def actualizar(
    medidas: Medidas,
    lectura: Lectura,
    situacion: Situacion,
    memoria: MemoriaMundo,
    perfil: PerfilMundo,
) -> tuple[EstadoMundo, MemoriaMundo]:
    dt = None if memoria.t_s is None else medidas.t_s - memoria.t_s
    if dt is not None and not 0 < dt <= HUECO_S:
        dt, memoria = None, MemoriaMundo()

    v = medidas.v_ms
    decel = memoria.decel_ms2
    if v is not None and memoria.v_ms is not None and dt is not None:
        ahora = (memoria.v_ms - v) / dt
        decel = ahora if decel is None else decel + dt / (TAU_FILTRO_S + dt) * (ahora - decel)

    pendiente = _pendiente(situacion.por_coche_pct, perfil)
    adelante = tuple(_pendiente(c, perfil) - pendiente for c in situacion.adelante_pct)
    rodar = perfil.c0_ms2 + perfil.c2_s2_m * v * v if v else 0.0

    rojo = min(
        (s.distancia for s in medidas.senales if es_rojo(s) and s.distancia is not None),
        default=None,
    )
    veces = 0
    if rojo is not None:
        esperado = None if memoria.rojo_m is None else memoria.rojo_m - (v or 0.0) * (dt or 0.0)
        mismo = esperado is not None and abs(rojo - esperado) <= SALTO_ROJO_M
        veces = memoria.rojo_veces + 1 if mismo else 1

    frenan = _frenan(lectura, medidas.palanca, perfil)
    internos = memoria.interno_veces + 1 if frenan else 0

    necesarios = {"velocidad": v, "palanca de freno": medidas.palanca, "límite": medidas.limite_ms}
    mundo = EstadoMundo(
        t_s=medidas.t_s,
        dt_s=dt,
        v_ms=v,
        decel_ms2=decel,
        resistencia_ms2=rodar + pendiente,
        palanca=medidas.palanca,
        limite_ms=medidas.limite_ms,
        rojo_m=rojo if veces >= CICLOS_SEGUIDOS else None,
        situacion=situacion,
        frena_el_tren=frenan if internos >= CICLOS_SEGUIDOS else (),
        longitud_m=medidas.valores.get("longitud_m"),
        medidas=medidas,
        faltan=tuple(k for k, x in necesarios.items() if x is None),
        cuesta_adelante_ms2=adelante,
    )
    return mundo, replace(
        memoria,
        t_s=medidas.t_s,
        v_ms=v,
        decel_ms2=decel,
        rojo_m=rojo,
        rojo_veces=veces,
        interno_veces=internos,
    )
