"""Lo que el jugador tiene que saber y V5 no toca: AWS, freno del propio tren… (0007, A4)."""

from __future__ import annotations

from dataclasses import dataclass

from nexus5.nucleo.mundo import EstadoMundo
from nexus5.nucleo.tipos import Propuesta


@dataclass(frozen=True, slots=True)
class Avisos:
    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        avisos = [f"falta un dato: {x}" for x in mundo.faltan]
        if mundo.medidas.valores.get("aws_aviso"):
            avisos.append("AWS: púlsalo")
        if mundo.medidas.valores.get("hombre_muerto"):
            avisos.append("hombre muerto: contesta")
        avisos += [f"está frenando el tren: {s}" for s in mundo.frena_el_tren]
        return Propuesta("avisos", avisos=tuple(avisos))
