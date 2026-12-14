"""Un recorrido inventado: límites, andenes, señales y cuestas a lo largo de una línea.

`x` es la posición de la punta del tren, en metros desde el principio. La idea es la de TSW6 V3
(`simulador/escenario.py`); aquí hay varios carteles, señales y la cuesta de cada coche.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from nexus5.nucleo.lectura import CartelLeido, Lectura, SenalLeida
from nexus5.nucleo.medidas import Medidas
from nexus5.nucleo.mundo import (
    ALCANCE_ADELANTE_M,
    PASO_ADELANTE_M,
    Calidad,
    Parada,
    Situacion,
)

ALCANCE_M = 10_000.0
CARTELES, SENALES = 8, 4
"""Los que se piden al plugin (contrato § 5)."""


@dataclass(frozen=True, slots=True)
class Anden:
    nombre: str
    fin_m: float
    """El final del andén en el sentido de la marcha."""
    largo_m: float = 170.0


@dataclass(frozen=True, slots=True)
class SenalSim:
    x_m: float
    abre_s: float | None = None
    """Cuándo deja de estar en rojo; `None`, nunca."""


@dataclass(frozen=True, slots=True)
class Escenario:
    nombre: str
    v0_ms: float
    limites: tuple[tuple[float, float], ...]
    """(desde dónde, m/s). El primero vale desde el principio."""
    fin_m: float
    andenes: tuple[Anden, ...] = ()
    senales: tuple[SenalSim, ...] = ()
    cuestas: tuple[tuple[float, float], ...] = ((0.0, 0.0),)
    """(desde dónde, % con + = sube)."""
    longitud_m: float = 144.2
    coche_m: float = 24.0
    factor_real: float = 1.0
    """Cuánto frena este tren respecto a `fisica.json`."""
    ruido_ms2: float = 0.0
    """Ruido de la velocidad leída, en m/s² (el error de cada lectura, partido por un ciclo)."""
    latencia: int = 1
    """Ciclos desde que V5 escribe la orden hasta que el plugin la aplica."""
    cuesta_conocida: bool = True
    jugador: tuple[float, float] | None = None
    """(dónde, posición): el jugador mueve la palanca ahí."""
    frena_el_tren: tuple[float, float] | None = None
    """(desde, hasta) en metros: el tren frena por su cuenta."""
    traccion_ms2: float = 0.35
    duracion_max_s: float = 900.0
    hora_inicio_s: float | None = None
    """Hora del juego al empezar, como la daría el plugin (`hora`); `None`, no la da."""

    def _vigente(self, tabla: tuple[tuple[float, float], ...], x_m: float) -> float:
        return next((y for x, y in reversed(tabla) if x <= x_m), tabla[0][1])

    def limite(self, x_m: float) -> float:
        """El vigente: al subir hay que esperar a que pase la cola (J38)."""
        dentro = [y for x, y in self.limites if x_m - self.longitud_m < x <= x_m]
        return min([self._vigente(self.limites, x_m - self.longitud_m), *dentro])

    def cuesta(self, x_m: float) -> float:
        return self._vigente(self.cuestas, x_m)

    def por_coche_pct(self, x_m: float) -> tuple[float, ...]:
        coches = max(1, round(self.longitud_m / self.coche_m))
        centros = (x_m - self.coche_m * (i + 0.5) for i in range(coches))
        return tuple(self._vigente(self.cuestas, c) for c in centros)

    def adelante_pct(self, x_m: float) -> tuple[tuple[float, ...], ...]:
        """Como `Situacion.adelante_pct`: pasada la punta, la pendiente de la punta ahora."""
        coches = max(1, round(self.longitud_m / self.coche_m))
        centros = [x_m - self.coche_m * (i + 0.5) for i in range(coches)]
        punta = self.cuesta(x_m)
        pasos = range(1, int(ALCANCE_ADELANTE_M / PASO_ADELANTE_M) + 1)
        return tuple(
            tuple(
                self.cuesta(c + k * PASO_ADELANTE_M) if c + k * PASO_ADELANTE_M <= x_m else punta
                for c in centros
            )
            for k in pasos
        )

    def carteles(self, x_m: float) -> tuple[CartelLeido, ...]:
        por_delante = [(x, y) for x, y in self.limites if x_m < x <= x_m + ALCANCE_M]
        return tuple(CartelLeido(2, y, x - x_m) for x, y in por_delante[:CARTELES])

    def leer_senales(self, x_m: float, t_s: float) -> tuple[SenalLeida, ...]:
        salida: list[SenalLeida] = []
        for s in self.senales:
            if x_m < s.x_m <= x_m + ALCANCE_M:
                rojo = s.abre_s is None or t_s < s.abre_s
                salida.append(SenalLeida(1, 2 if rojo else 0, 3 if rojo else 0, s.x_m - x_m))
        return tuple(salida[:SENALES])

    def con(self, **cambios: object) -> Escenario:
        return replace(self, **cambios)  # pyright: ignore[reportArgumentType]


HECHA_S = 20.0
CERCA_M = 20.0


@dataclass(frozen=True, slots=True)
class MemoriaSituador:
    siguiente: int = 0
    parado_desde: float | None = None


@dataclass(frozen=True, slots=True)
class SituadorSim:
    """Sitúa el tren leyendo `nx`, donde el simulador pone la posición de la punta."""

    esc: Escenario

    def al_empezar(self) -> MemoriaSituador:
        return MemoriaSituador()

    def situar(
        self, medidas: Medidas, lectura: Lectura, memoria: MemoriaSituador
    ) -> tuple[Situacion, MemoriaSituador]:
        x = lectura.datos.get("nx") or 0.0
        i, desde = memoria.siguiente, memoria.parado_desde
        parada = self.esc.andenes[i] if i < len(self.esc.andenes) else None
        if parada is not None:
            en_zona = abs(parada.fin_m - x) <= CERCA_M and (medidas.v_ms or 0.0) < 0.05
            desde = (desde if desde is not None else medidas.t_s) if en_zona else None
            if desde is not None and medidas.t_s - desde >= HECHA_S:
                i, desde, parada = i + 1, None, None
            elif x > parada.fin_m + CERCA_M:
                i, parada = i + 1, None
        situacion = Situacion(
            None
            if parada is None
            else Parada(parada.nombre, parada.fin_m - x, parada.largo_m, Calidad.BUENA),
            self.esc.por_coche_pct(x) if self.esc.cuesta_conocida else (),
            self.esc.adelante_pct(x) if self.esc.cuesta_conocida else (),
        )
        return situacion, MemoriaSituador(i, desde)
