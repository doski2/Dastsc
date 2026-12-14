"""De las trazas a lo que se cuenta: los eventos de la conducción y una línea por segundo.

Solo mira: no cambia nada de lo que decide el núcleo.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from nexus5.nucleo.horario import DIA_S, Nivel
from nexus5.nucleo.mundo import Calidad
from nexus5.nucleo.paso import Traza

MPH = 0.44704
PARADO_MS, ANDANDO_MS = 0.02, 1.0
CERCA_M = 200.0
"""Parado más lejos que esto del final del andén no es haber llegado."""
REPETIR_AVISO_S = 30.0
_NUMERO = re.compile(r"-?\d+(?:[.,]\d+)?")


@dataclass(frozen=True, slots=True)
class Evento:
    t_s: float
    tipo: str
    texto: str
    datos: Mapping[str, Any] = field(default_factory=dict[str, Any])

    def a_json(self) -> dict[str, Any]:
        return {"t": round(self.t_s, 2), "evento": self.tipo, "texto": self.texto, **self.datos}


def _segundos(retraso_s: float) -> str:
    r = round(retraso_s)
    return f"{r} s tarde" if r > 0 else f"{-r} s antes" if r < 0 else "en hora"


def redondo(x: float | None, cifras: int = 2) -> float | None:
    return None if x is None or not math.isfinite(x) else round(x, cifras)


def resumen(z: Traza) -> dict[str, Any]:
    """Cómo va todo en este momento, en las unidades del HUD."""
    m, d = z.mundo, z.decision
    p = m.situacion.parada
    salida: dict[str, Any] = {
        "t": round(z.t_s, 2),
        "v_mph": redondo(None if m.v_ms is None else m.v_ms / MPH, 1),
        "limite_mph": redondo(None if m.limite_ms is None else m.limite_ms / MPH, 1),
        "palanca": redondo(m.palanca, 3),
        "modo": d.modo.value,
        "motivo": d.motivo,
        "a_pedida": redondo(d.a_ms2),
        "v5_pondria": redondo(z.posicion, 3),
    }
    if p is not None:
        salida["parada"] = p.nombre
        salida["a_fin_anden_m"] = redondo(p.distancia_fin_m, 1)
        salida["calidad"] = p.calidad.value
    if m.rojo_m is not None:
        salida["rojo_m"] = redondo(m.rojo_m, 1)
    if z.horario is not None and z.horario.retraso_s is not None:
        salida["horario"] = z.horario.nivel.value
        salida["retraso_s"] = round(z.horario.retraso_s)
    return salida


def _retraso(z: Traza) -> float | None:
    """Lo que se llega tarde a la parada ahora mismo, por el reloj del juego."""
    p, hora = z.mundo.situacion.parada, z.mundo.medidas.valores.get("hora_s")
    if p is None or p.hora_s is None or hora is None:
        return None
    return (hora - p.hora_s + DIA_S / 2) % DIA_S - DIA_S / 2


@dataclass
class Narrador:
    """Compara cada traza con la anterior y cuenta lo que ha cambiado."""

    manda: bool = False
    """V5 mueve el freno de verdad."""
    frenaba_desde: float | None = None
    parada: str | None = None
    calidad: Calidad | None = None
    andando: bool = False
    nivel: Nivel | None = None
    _avisos: dict[str, float] = field(default_factory=dict[str, float])

    def contar(self, z: Traza) -> list[Evento]:
        t, v = z.t_s, z.mundo.v_ms
        salida: list[Evento] = []

        def evento(tipo: str, texto: str, **datos: Any) -> None:
            salida.append(Evento(t, tipo, texto, datos))

        p = z.mundo.situacion.parada
        nombre, calidad = (None, None) if p is None else (p.nombre, p.calidad)
        if p is not None and nombre != self.parada:
            d = redondo(p.distancia_fin_m, 1)
            lejos = "a distancia desconocida" if d is None else f"a {d:.0f} m"
            evento("parada", f"siguiente parada: {p.nombre}, {lejos}", a_fin_anden_m=d)
        elif p is None and self.parada is not None:
            evento("hecha", f"{self.parada}: hecha")
        elif p is not None and calidad is not self.calidad:
            evento("calidad", f"{p.nombre}: distancia {p.calidad.value}", calidad=p.calidad.value)
        self.parada, self.calidad = nombre, calidad

        if v is not None:
            if v > ANDANDO_MS:
                self.andando = True
            elif v < PARADO_MS and self.andando:
                self.andando = False
                if p is not None and abs(p.distancia_fin_m) <= CERCA_M:
                    d = round(p.distancia_fin_m, 1)
                    donde = f"a {d:g} m del final" if d >= 0 else f"{-d:g} m pasado el final"
                    texto = f"parado en {p.nombre}, {donde} del andén"
                    if (r := _retraso(z)) is not None:
                        texto += f", {_segundos(r)} del horario"
                        evento("parado", texto, a_fin_anden_m=d, retraso_s=round(r))
                    else:
                        evento("parado", texto, a_fin_anden_m=d)

        if z.horario is not None and z.horario.nivel is not self.nivel:
            if self.nivel is not None or z.horario.nivel is not Nivel.A_TIEMPO:
                r = z.horario.retraso_s
                cuanto = "" if r is None else f" ({_segundos(r)})"
                evento(
                    "horario",
                    f"horario: {z.horario.nivel.value}{cuanto}",
                    nivel=z.horario.nivel.value,
                    retraso_s=None if r is None else round(r),
                )
            self.nivel = z.horario.nivel

        frena = z.posicion is not None
        if frena and self.frenaba_desde is None:
            self.frenaba_desde = t
            evento(
                "frenaria",
                f"V5 {'frena' if self.manda else 'frenaría'}: {z.decision.motivo}",
                posicion=redondo(z.posicion, 3),
                v_mph=redondo(None if v is None else v / MPH, 1),
            )
        elif not frena and self.frenaba_desde is not None:
            evento(
                "soltaria",
                "V5 suelta" if self.manda else "V5 soltaría",
                segundos=round(t - self.frenaba_desde, 1),
            )
            self.frenaba_desde = None

        for aviso in z.avisos:
            # El mismo aviso con otra distancia no es nuevo.
            clave = _NUMERO.sub("#", aviso)
            antes = self._avisos.get(clave)
            self._avisos[clave] = t
            if antes is None or not 0 <= t - antes <= REPETIR_AVISO_S:
                evento("aviso", aviso)
        return salida
