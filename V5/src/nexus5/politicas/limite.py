"""No pasar del límite vigente, tampoco cuesta abajo.

Al pasarse, frena y vuelve al límite. Si la cuesta empuja, baja un poco más: volviendo justo al
límite, el tren se pasaría otra vez en un par de segundos y la palanca no pararía.
"""

from __future__ import annotations

from dataclasses import dataclass

from nexus5.nucleo.mundo import EstadoMundo
from nexus5.nucleo.tipos import Objetivo, Propuesta

A_MINIMA_MS2 = 0.15
CORREGIR_EN_S = 5.0
BAJAR_EN_CUESTA_MS = 1.3
"""Unas 3 mph por debajo. INFERENCE: simulador."""


@dataclass(frozen=True, slots=True)
class Limite:
    exceso_ms: float

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        v, limite = mundo.v_ms, mundo.limite_ms
        if v is None or limite is None:
            return Propuesta("limite")
        hasta = limite - (BAJAR_EN_CUESTA_MS if mundo.resistencia_ms2 < 0 else 0.0)
        if v <= hasta:
            return Propuesta("limite")
        return Propuesta(
            "limite",
            (
                Objetivo(
                    politica="limite",
                    clave=f"{limite:.2f}",
                    motivo=f"límite vigente {limite / 0.44704:.0f} mph",
                    v_ms=hasta,
                    a_ms2=max(A_MINIMA_MS2, (v - limite) / CORREGIR_EN_S),
                    mantener=v <= limite + self.exceso_ms,
                ),
            ),
        )
