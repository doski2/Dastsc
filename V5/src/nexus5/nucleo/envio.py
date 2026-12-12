"""Envío: una orden solo si cambia la posición, y comprobar que se ha cumplido (§ 7.3).

Adaptado de TSW6 V3 (`nucleo/envio.py`). Cambia que el plugin de V5 escribe una vez y no repite: no
hace falta una orden de «soltar», y sin orden nueva no se escribe nada.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from nexus5.nucleo.lectura import Eco
from nexus5.nucleo.tipos import Orden

TOLERANCIA = 0.005
CADUCA_S = 1.0
CONFIRMAR_S = 1.0
REPETICIONES = 3


class EstadoEnvio(StrEnum):
    NADA = "nada"
    NUEVA = "nueva"
    ESPERA = "espera"
    CONFIRMADA = "confirmada"
    REPETIDA = "repetida"
    PERDIDA = "perdida"
    """Ni repitiéndola: V5 deja de mandar."""


@dataclass(frozen=True, slots=True)
class PerfilEnvio:
    control: str
    traccion: tuple[str, float] | None = None
    """(mando, suelto) si la tracción va en otra palanca: se corta al empezar a frenar (C3)."""


@dataclass(frozen=True, slots=True)
class MemoriaEnvio:
    seq: int = 0
    posicion: float | None = None
    """La pedida; `None` si la palanca no es de V5."""
    t_s: float = 0.0
    repeticiones: int = 0
    confirmada: bool = False
    perdida: bool = False


def enviar(
    posicion: float | None,
    palanca: float | None,
    eco: Eco,
    t_s: float,
    memoria: MemoriaEnvio,
    perfil: PerfilEnvio,
) -> tuple[Orden | None, EstadoEnvio, MemoriaEnvio]:
    """La orden de este ciclo, si hace falta, y cómo va la última."""
    if memoria.perdida:
        return None, EstadoEnvio.PERDIDA, memoria
    if posicion is None:
        return None, EstadoEnvio.NADA, replace(memoria, posicion=None, repeticiones=0)
    ya_esta = palanca is not None and abs(palanca - posicion) <= TOLERANCIA

    def mandar(estado: EstadoEnvio, repeticiones: int) -> tuple[Orden, EstadoEnvio, MemoriaEnvio]:
        # El plugin puede haber visto órdenes de antes de arrancar V5.
        seq = max(memoria.seq, eco.seq, eco.rechazada) + 1
        mandos = [(perfil.control, posicion)]
        if perfil.traccion is not None and memoria.posicion is None:
            mandos.insert(0, perfil.traccion)
        nueva = MemoriaEnvio(seq, posicion, t_s, repeticiones)
        return Orden(seq, t_s + CADUCA_S, tuple(mandos)), estado, nueva

    if memoria.posicion is None or abs(memoria.posicion - posicion) > TOLERANCIA:
        if ya_esta:
            tomada = replace(memoria, posicion=posicion, repeticiones=0, confirmada=True)
            return None, EstadoEnvio.CONFIRMADA, tomada
        return mandar(EstadoEnvio.NUEVA, 0)
    if memoria.confirmada:
        return None, EstadoEnvio.CONFIRMADA, memoria
    if ya_esta and eco.seq == memoria.seq:
        return None, EstadoEnvio.CONFIRMADA, replace(memoria, confirmada=True)
    if eco.rechazada != memoria.seq and t_s - memoria.t_s < CONFIRMAR_S:
        return None, EstadoEnvio.ESPERA, memoria
    if memoria.repeticiones >= REPETICIONES:
        return None, EstadoEnvio.PERDIDA, replace(memoria, perdida=True)
    return mandar(EstadoEnvio.REPETIDA, memoria.repeticiones + 1)
