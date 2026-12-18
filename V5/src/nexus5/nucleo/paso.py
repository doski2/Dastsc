"""Una vuelta del bucle: `paso(memoria, lectura, piezas) → (memoria', orden, traza)` (§ 2).

Función pura: no lee ficheros ni mira el reloj. Las políticas, la familia de mando y quien sitúa el
tren en la vía llegan ya construidos en `Piezas`; los une `nexus5.montaje`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Protocol

from nexus5.nucleo.arbitro import MemoriaArbitro, PerfilArbitro, decidir
from nexus5.nucleo.cesion import MemoriaCesion, ceder
from nexus5.nucleo.envio import EstadoEnvio, MemoriaEnvio, PerfilEnvio, enviar
from nexus5.nucleo.horario import Horario, MemoriaHorario, PerfilHorario
from nexus5.nucleo.horario import mirar as mirar_horario
from nexus5.nucleo.lectura import Lectura
from nexus5.nucleo.medidas import Campo, Medidas, normalizar
from nexus5.nucleo.mundo import EstadoMundo, MemoriaMundo, PerfilMundo, Situacion, actualizar
from nexus5.nucleo.tipos import Capacidad, Decision, Modo, Orden, Propuesta


class Politica(Protocol):
    def proponer(self, mundo: EstadoMundo) -> Propuesta: ...


class FamiliaMando(Protocol):
    """De deceleración a palanca (§ 7). Su memoria la guarda el núcleo sin mirarla."""

    def al_empezar(self) -> Any: ...

    def capacidad(self, mundo: EstadoMundo, memoria: Any) -> Capacidad: ...

    def mandar(
        self, decision: Decision, mundo: EstadoMundo, memoria: Any
    ) -> tuple[float | None, Any]:
        """Dónde tiene que estar la palanca; `None` si no es de V5."""
        ...


class Situador(Protocol):
    """Dónde está el tren en la vía (§ 3.2)."""

    def al_empezar(self) -> Any: ...

    def situar(self, medidas: Medidas, lectura: Lectura, memoria: Any) -> tuple[Situacion, Any]: ...


@dataclass(frozen=True, slots=True)
class Piezas:
    campos: Mapping[str, Campo]
    situador: Situador
    perfil_mundo: PerfilMundo
    politicas: Sequence[Politica]
    perfil_arbitro: PerfilArbitro
    mando: FamiliaMando
    perfil_envio: PerfilEnvio
    perfil_horario: PerfilHorario | None = None
    """`None`: el freno no depende del horario."""


@dataclass(frozen=True, slots=True)
class Memoria:
    """Lo que pasa de un ciclo al siguiente. Una sesión nueva del plugin la empieza de cero."""

    situador: Any
    mando: Any
    mundo: MemoriaMundo = field(default_factory=MemoriaMundo)
    arbitro: MemoriaArbitro = field(default_factory=MemoriaArbitro)
    cesion: MemoriaCesion = field(default_factory=MemoriaCesion)
    envio: MemoriaEnvio = field(default_factory=MemoriaEnvio)
    horario: MemoriaHorario = field(default_factory=MemoriaHorario)

    @classmethod
    def al_empezar(cls, piezas: Piezas) -> Memoria:
        return cls(piezas.situador.al_empezar(), piezas.mando.al_empezar())


@dataclass(frozen=True, slots=True)
class Traza:
    """Todo lo que V5 ha visto y decidido en un ciclo."""

    seq: int
    t_s: float
    mundo: EstadoMundo
    propuestas: tuple[Propuesta, ...]
    capacidad: Capacidad
    decision: Decision
    posicion: float | None
    orden: Orden | None
    envio: EstadoEnvio
    avisos: tuple[str, ...]
    horario: Horario | None = None


def sin_mandar(memoria: Memoria) -> Memoria:
    """La memoria cuando V5 solo mira: lo que pidió no llegó al tren, así que no hay nada que
    confirmar ni que ceder."""
    return replace(memoria, envio=MemoriaEnvio(), cesion=MemoriaCesion())


def retomar(memoria: Memoria, piezas: Piezas) -> Memoria:
    """V5 vuelve a mandar tras un rato sin hacerlo: sabe dónde está y cómo va el tren, pero la
    palanca no es suya hasta que la mueva."""
    nueva = Memoria.al_empezar(piezas)
    return replace(nueva, situador=memoria.situador, mundo=memoria.mundo)


def paso(memoria: Memoria, lectura: Lectura, piezas: Piezas) -> tuple[Memoria, Orden | None, Traza]:
    medidas = normalizar(lectura, piezas.campos)
    situacion, m_situador = piezas.situador.situar(medidas, lectura, memoria.situador)
    mundo, m_mundo = actualizar(medidas, lectura, situacion, memoria.mundo, piezas.perfil_mundo)
    propuestas = tuple(p.proponer(mundo) for p in piezas.politicas)
    capacidad = piezas.mando.capacidad(mundo, memoria.mando)
    perfil_arbitro, horario, m_horario = piezas.perfil_arbitro, None, memoria.horario
    if piezas.perfil_horario is not None:
        horario, m_horario = mirar_horario(
            mundo, piezas.perfil_horario, memoria.horario, memoria.arbitro.frenando
        )
        perfil_arbitro = replace(
            perfil_arbitro, a_inicio_ms2=horario.a_inicio_ms2, fuerte=horario.fuerte
        )
    decision, m_arbitro = decidir(
        mundo.v_ms,
        propuestas,
        capacidad,
        perfil_arbitro,
        memoria.arbitro,
        mundo.frena_el_tren,
        mundo.palanca is not None,
    )
    decision, m_cesion, texto = ceder(
        decision, mundo.v_ms, mundo.palanca, lectura.eco, memoria.envio, memoria.cesion, capacidad
    )
    if decision.modo is Modo.CEDER:
        m_arbitro = MemoriaArbitro()
    posicion, m_mando = piezas.mando.mandar(decision, mundo, memoria.mando)
    orden, envio, m_envio = enviar(
        posicion, mundo.palanca, lectura.eco, mundo.t_s, memoria.envio, piezas.perfil_envio
    )

    avisos = [a for p in propuestas for a in p.avisos]
    if texto:
        avisos.append(texto)
    if decision.modo is Modo.NO_LLEGA:
        avisos.insert(0, f"¡FRENA TÚ! {decision.motivo}")
    if envio is EstadoEnvio.PERDIDA:
        avisos.insert(0, "la palanca no responde: V5 ha dejado de mandar")
    traza = Traza(
        lectura.seq,
        mundo.t_s,
        mundo,
        propuestas,
        capacidad,
        decision,
        posicion,
        orden,
        envio,
        tuple(avisos),
        horario,
    )
    nueva = replace(
        memoria,
        situador=m_situador,
        mando=m_mando,
        mundo=m_mundo,
        arbitro=m_arbitro,
        cesion=m_cesion,
        envio=m_envio,
        horario=m_horario,
    )
    return nueva, orden, traza
