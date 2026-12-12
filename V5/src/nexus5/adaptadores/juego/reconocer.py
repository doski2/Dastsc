"""Qué escenario está cargado (R-09): por la hora de inicio y el número del vehículo.

El plugin da la hora del juego y los segundos de escenario; la resta es la hora de inicio, que está
en `ScenarioProperties.xml`. Leer los 512 cuesta 0,2 s y deja 1,9 de media, así que no hace falta un
índice: solo esos se convierten con `serz` para mirar los números de vehículo del jugador.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.escenario import leer_servicio
from nexus5.adaptadores.juego.serz import convertir
from nexus5.via.servicio import Servicio

MARGEN_HORA_S = 2.0
DIA_S = 86_400.0
TESELA_M = 1024.0
CERCA_M = 40.0
"""Para desempatar: el origen de `NX/NZ` salta de 1024 en 1024 m, pero el resto vale (J31)."""
_HORA = re.compile(rb"<StartTime[^>]*>([^<]*)<")


class SinEscenario(Exception):
    """No se sabe qué escenario es. El texto dice por qué."""


@dataclass(frozen=True, slots=True)
class Huella:
    """Lo que dice el plugin de la partida."""

    inicio_s: float
    """Hora del juego al empezar, en segundos desde medianoche."""
    rv: str
    nx: float | None = None
    nz: float | None = None
    """Dónde está el tren; solo sirve para desempatar si todavía no se ha movido."""

    @classmethod
    def de(
        cls, hora_s: float, escenario_s: float, rv: str, nx: float | None, nz: float | None
    ) -> Huella:
        return cls((hora_s - escenario_s) % DIA_S, rv, nx, nz)


@dataclass(frozen=True, slots=True)
class Hallado:
    carpeta: Path
    servicio: Servicio

    @property
    def ruta(self) -> Path:
        return self.carpeta.parent.parent


def numero(rv: str) -> str:
    """Sin el destino que algunos trenes llevan detrás: «323219_64019;Dest=6»."""
    return rv.partition(";")[0].strip().lower()


def por_hora(propiedades: Iterable[Path], inicio_s: float) -> list[Path]:
    """Las carpetas de los `ScenarioProperties.xml` que empiezan a esa hora."""
    salida: list[Path] = []
    for f in propiedades:
        try:
            m = _HORA.search(f.read_bytes())
            hora = float(m[1]) if m else math.nan
        except (OSError, ValueError):
            continue
        dif = abs(hora - inicio_s) % DIA_S
        if min(dif, DIA_S - dif) <= MARGEN_HORA_S:
            salida.append(f.parent)
    return sorted(salida)


def servicio_de(carpeta: Path) -> Servicio | None:
    """El del jugador. La conversión se reutiliza mientras el escenario no cambie."""
    destino = rutas.datos() / "serz" / carpeta.parent.parent.name / carpeta.name
    binario, xml = carpeta / "Scenario.bin", destino / "Scenario.xml"
    try:
        if not xml.is_file() or xml.stat().st_mtime < binario.stat().st_mtime:
            xml = convertir(binario, destino)
        return leer_servicio(xml)
    except (OSError, RuntimeError, ValueError):
        return None  # sin jugador, o no se puede leer


def _en_la_salida(servicio: Servicio, huella: Huella) -> bool:
    p = servicio.posicion_inicial
    if p is None or huella.nx is None or huella.nz is None:
        return False
    return all(
        abs((a - b + TESELA_M / 2) % TESELA_M - TESELA_M / 2) <= CERCA_M
        for a, b in ((p.x, huella.nx), (p.z, huella.nz))
    )


def _distintos(hallados: Sequence[Hallado]) -> int:
    """Cuántos hay de verdad: las copias de la misma ruta con las mismas paradas valen igual."""
    return len({(h.ruta, tuple((p.nombre, p.paso) for p in h.servicio.paradas)) for h in hallados})


def buscar(huella: Huella, raiz: Path | None = None) -> Hallado:
    """El escenario cargado, o `SinEscenario` si no hay ninguno o no se puede saber cuál."""
    raiz = raiz or rutas.railworks() / "Content" / "Routes"
    candidatos = por_hora(raiz.glob("*/Scenarios/*/ScenarioProperties.xml"), huella.inicio_s)
    empaquetados = [c for c in candidatos if not (c / "Scenario.bin").is_file()]
    hallados = [
        Hallado(c, s)
        for c in candidatos
        if c not in empaquetados
        and (s := servicio_de(c)) is not None
        and numero(huella.rv) in {numero(n) for n in s.rv_inicial}
    ]
    if _distintos(hallados) > 1:
        hallados = [h for h in hallados if _en_la_salida(h.servicio, huella)] or hallados
    if _distintos(hallados) == 1:
        return hallados[0]
    if hallados:
        raise SinEscenario(f"pueden ser varios: {', '.join(h.carpeta.name for h in hallados)}")
    pista = f"; {len(empaquetados)} de esa hora están empaquetados" if empaquetados else ""
    minutos = round(huella.inicio_s / 60)
    hora = f"{minutos // 60 % 24:02d}:{minutos % 60:02d}"
    raise SinEscenario(f"ninguno empieza a las {hora} con el vehículo {huella.rv}{pista}")
