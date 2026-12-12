"""Lo que hay que saber antes de poder decidir: qué tren es, qué escenario y por dónde va.

Son trabajos lentos (la DLL bloquea, la red de una ruta tarda segundos): el agente los lanza en otro
hilo y mientras tanto graba.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from concurrent.futures import Future
from dataclasses import dataclass
from pathlib import Path

from nexus5.adaptadores.juego.contrato import MAX_PARADAS
from nexus5.adaptadores.juego.dll import RailDriver, dividir_loco
from nexus5.adaptadores.juego.reconocer import (
    Hallado,
    Huella,
    SinEscenario,
    buscar,
    servicio_de,
)
from nexus5.adaptadores.juego.tracks import cargar_ruta
from nexus5.via.itinerario import Etapa, etapas
from nexus5.via.red import Red


@dataclass(frozen=True, slots=True)
class Viaje:
    """El servicio del jugador sobre la red de su ruta."""

    escenario: Path
    nombre: str
    etapas: tuple[Etapa, ...]
    red: Red

    @property
    def ruta(self) -> str:
        return self.escenario.parent.parent.name

    def sin_marcador(self) -> list[str]:
        """Paradas que la ruta no dice dónde están: V5 no puede parar en ellas."""
        return [e.parada.nombre for e in self.etapas if e.anden is None and not e.parada.paso]

    def para_el_plugin(self) -> tuple[str, ...]:
        """Los nombres que admite el contrato (§ 5)."""
        nombres = dict.fromkeys(e.parada.nombre for e in self.etapas)
        return tuple(n for n in nombres if n and not set(n) & set("|\r\n"))[:MAX_PARADAS]


def en_el_momento[T](trabajo: Callable[[], T]) -> Future[T]:
    """Lo hace y devuelve el resultado: para repetir capturas y para los tests."""
    futuro: Future[T] = Future()
    try:
        futuro.set_result(trabajo())
    except Exception as e:
        futuro.set_exception(e)
    return futuro


def en_otro_hilo[T](trabajo: Callable[[], T]) -> Future[T]:
    """El hilo no impide cerrar el programa: una llamada a la DLL puede no volver."""
    futuro: Future[T] = Future()

    def correr() -> None:
        try:
            futuro.set_result(trabajo())
        except Exception as e:
            futuro.set_exception(e)

    threading.Thread(target=correr, daemon=True).start()
    return futuro


class Locomotora:
    """`GetLocoName()`, cargando la DLL solo cuando hace falta."""

    def __init__(self) -> None:
        self._dll: RailDriver | None = None

    def __call__(self) -> Sequence[str]:
        if self._dll is None:
            self._dll = RailDriver()
        return dividir_loco(self._dll.loco())


def preparar_viaje(hallado: Hallado) -> Viaje:
    andenes, red = cargar_ruta(hallado.ruta)
    lista = etapas(hallado.servicio, andenes)
    return Viaje(hallado.carpeta, hallado.servicio.nombre, tuple(lista), red)


def por_huella(huella: Huella) -> Viaje:
    return preparar_viaje(buscar(huella))


def por_carpeta(carpeta: Path) -> Callable[[Huella], Viaje]:
    """Para cuando el usuario dice qué escenario es."""

    def viaje(_: Huella) -> Viaje:
        servicio = servicio_de(carpeta)
        if servicio is None:
            raise SinEscenario(f"no se puede leer el servicio de {carpeta}")
        return preparar_viaje(Hallado(carpeta, servicio))

    return viaje
