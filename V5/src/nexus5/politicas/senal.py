"""Parar antes de una señal en rojo (0007, A3). El rojo llega ya confirmado desde el mundo."""

from __future__ import annotations

from dataclasses import dataclass

from nexus5.nucleo.mundo import EstadoMundo
from nexus5.nucleo.tipos import Objetivo, Propuesta

MARGEN_MINIMO_M = 5.0


@dataclass(frozen=True, slots=True)
class Senal:
    margen_m: float

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        rojo = mundo.rojo_m
        if rojo is None:
            return Propuesta("senal")
        margen = self.margen_m
        parada = mundo.situacion.parada
        # Un rojo al final del andén no puede dejar el tren a medio entrar.
        if parada is not None and not parada.de_paso and rojo - margen < parada.distancia_fin_m:
            margen = min(margen, max(MARGEN_MINIMO_M, rojo - parada.distancia_fin_m))
        return Propuesta(
            "senal",
            (Objetivo("senal", "rojo", f"rojo a {rojo:.0f} m", 0.0, rojo, margen),),
        )
