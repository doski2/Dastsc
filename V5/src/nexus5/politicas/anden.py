"""Parar en el andén con la punta en el punto de la 0004: el final del andén menos un margen."""

from __future__ import annotations

from dataclasses import dataclass

from nexus5.nucleo.mundo import Calidad, EstadoMundo
from nexus5.nucleo.tipos import Objetivo, Propuesta


@dataclass(frozen=True, slots=True)
class Anden:
    margen_m: float

    def proponer(self, mundo: EstadoMundo) -> Propuesta:
        p = mundo.situacion.parada
        if p is None or p.de_paso:
            return Propuesta("anden")
        if p.calidad is not Calidad.BUENA:
            aviso = f"{p.nombre}: distancia {p.calidad.value}; la parada es tuya"
            return Propuesta("anden", avisos=(aviso,))
        if mundo.longitud_m is None:
            return Propuesta("anden", avisos=(f"{p.nombre}: falta la longitud del tren",))
        holgura = p.anden_m - mundo.longitud_m
        if holgura < 0:
            aviso = f"{p.nombre}: el tren no cabe ({p.anden_m:.0f} m); la parada es tuya"
            return Propuesta("anden", avisos=(aviso,))
        return Propuesta(
            "anden",
            (
                Objetivo(
                    politica="anden",
                    clave=p.nombre,
                    motivo=f"{p.nombre} a {p.distancia_fin_m:.0f} m",
                    distancia_m=p.distancia_fin_m,
                    margen_m=min(self.margen_m, holgura / 2),
                ),
            ),
        )
