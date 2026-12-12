"""Llegar a cada cartel más lento a su límite. La cadena 90 → 75 → 25 sale sola."""

from __future__ import annotations

from dataclasses import dataclass

from nexus5.nucleo.mundo import EstadoMundo
from nexus5.nucleo.tipos import Objetivo, Propuesta

MPH_MS = 0.44704


@dataclass(frozen=True, slots=True)
class Cartel:
    margen_m: float
    exceso_ms: float

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        v = mundo.v_ms
        if v is None:
            return Propuesta("cartel")
        return Propuesta(
            "cartel",
            tuple(
                Objetivo(
                    politica="cartel",
                    clave=f"{c.limite:.2f}",
                    motivo=f"cartel de {c.limite / MPH_MS:.0f} mph a {c.distancia:.0f} m",
                    v_ms=c.limite,
                    distancia_m=c.distancia,
                    margen_m=self.margen_m,
                    holgura_ms=self.exceso_ms,
                    mantener=v <= c.limite + self.exceso_ms,
                )
                for c in mundo.medidas.carteles
                if c.limite is not None and c.distancia is not None and c.limite < v
            ),
        )
