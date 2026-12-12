"""El andén de la parada siguiente del servicio del jugador, y la distancia por la vía (R-01).

    python -m nexus5.lab.itinerario <carpeta del escenario>                  # etapas y andenes
    python -m nexus5.lab.itinerario <carpeta del escenario> --captura datos/lab/<c>.jsonl

Une las paradas del servicio (`nexus5.lab.escenario`) con los marcadores de `Tracks.bin`
(`nexus5.lab.vias`) por su nombre: en Cross City casan todas, andenes («Marker - platform») y
puntos de paso («Marker - destination»).

`SeguidorDeItinerario` lleva la cuenta de la parada siguiente con la posición y la velocidad:

- una parada queda hecha cuando el tren se para al menos 20 s con el punto de `getNearPosition`
  (centro del primer coche) dentro del andén o poco pasado, y luego arranca; o si lo deja atrás de
  largo. Las paradas de verdad de las capturas duran 48–93 s; las de arrimarse o la frenada de
  emergencia al pasarse, menos de 12 s;
- un punto de paso queda hecho al pasarlo;
- si la captura empieza a mitad de servicio, la primera parada es la más cercana por delante.

Es una regla del laboratorio, sin el juego: V5 podrá preguntar al juego (`IsAtDestination`, J29).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from nexus5.lab import rutas
from nexus5.lab.escenario import Parada, Servicio, convertir, leer_servicio
from nexus5.lab.geometria import Anden
from nexus5.lab.red import HastaAnden, PosicionEnVia, Red
from nexus5.lab.tren_en_via import EN_MARCHA_MS, PARADO_MS, posiciones_de_captura
from nexus5.lab.vias import cargar_ruta

PASADO_DE_LARGO_M = 100.0
"""Una parada que queda tan atrás ya no se va a hacer (las paradas pasadas que valen, como la de
Duddeston con el primer coche fuera, quedan a menos de 30 m)."""
PASADO_PARADO_M = 60.0
"""Parado con el punto del tren hasta aquí más allá del final del andén cuenta como parada."""
PARADA_MINIMA_S = 20.0


@dataclass(frozen=True)
class Etapa:
    parada: Parada
    anden: Anden | None
    """El marcador de `Tracks.bin` con el nombre de la parada; `None` si no hay."""


def etapas(servicio: Servicio, andenes: dict[str, Anden]) -> list[Etapa]:
    return [Etapa(p, andenes.get(p.nombre)) for p in servicio.paradas]


@dataclass(frozen=True)
class Estado:
    indice: int
    """Etapa siguiente; `len(etapas)` cuando se acabó el servicio."""
    hasta: HastaAnden | None
    """Distancia por la vía a su andén (`None` si no se llega o no hay andén)."""
    parado_desde: float | None
    """Hora (de la captura) desde la que el tren está parado en el andén de la etapa."""


class SeguidorDeItinerario:
    def __init__(self, etapas: list[Etapa], red: Red) -> None:
        self.etapas = etapas
        self.red = red
        self.indice: int | None = None
        self._parado_desde: float | None = None

    def _sincronizar(self, pos: PosicionEnVia) -> int:
        """La etapa más cercana por delante (o en la que está el tren); a igual distancia, la
        primera."""
        mejor: tuple[float, int] | None = None
        for i, e in enumerate(self.etapas):
            if e.anden is None:
                continue
            h = self.red.hasta_anden(pos, e.anden, atras=0.0)
            if h is not None and (mejor is None or h.entrada < mejor[0]):
                mejor = (h.entrada, i)
        return mejor[1] if mejor is not None else 0

    def paso(self, pos: PosicionEnVia, v: float, t: float) -> Estado:
        if self.indice is None:
            self.indice = self._sincronizar(pos)
        while self.indice < len(self.etapas):
            etapa = self.etapas[self.indice]
            if etapa.anden is None:
                self._avanzar()
                continue
            h = self.red.hasta_anden(pos, etapa.anden, atras=PASADO_DE_LARGO_M + 50.0)
            if etapa.parada.paso:
                if h is not None and h.fin < 0:
                    self._avanzar()
                    continue
            else:
                if h is not None and h.fin < -PASADO_DE_LARGO_M:
                    self._avanzar()
                    continue
                if (
                    abs(v) < PARADO_MS
                    and h is not None
                    and h.entrada <= 0
                    and h.fin > -PASADO_PARADO_M
                ):
                    if self._parado_desde is None:
                        self._parado_desde = t
                elif abs(v) > EN_MARCHA_MS and self._parado_desde is not None:
                    if t - self._parado_desde >= PARADA_MINIMA_S:
                        self._avanzar()
                        continue
                    self._parado_desde = None
            return Estado(self.indice, h, self._parado_desde)
        return Estado(self.indice, None, None)

    def _avanzar(self) -> None:
        assert self.indice is not None
        self.indice += 1
        self._parado_desde = None


def cargar(escenario: Path) -> tuple[list[Etapa], Red]:
    """Etapas del servicio del jugador y red de su ruta, desde la carpeta del escenario."""
    binario = escenario / "Scenario.bin" if escenario.is_dir() else escenario
    carpeta_ruta = binario.parent.parent.parent
    destino = rutas.datos() / "serz" / carpeta_ruta.name / binario.parent.name
    servicio = leer_servicio(convertir(binario, destino))
    andenes, red = cargar_ruta(carpeta_ruta)
    return etapas(servicio, andenes), red


def _nombre(etapas: list[Etapa], indice: int) -> str:
    return etapas[indice].parada.nombre if indice < len(etapas) else "(fin del servicio)"


def recorrer(captura: Path, etapas: list[Etapa], red: Red) -> list[str]:
    """Lo que pasa en una captura: cada cambio de parada siguiente y cada parada hecha."""
    seguidor = SeguidorDeItinerario(etapas, red)
    lineas: list[str] = []
    indice: int | None = None
    quieto: Estado | None = None
    """El último estado parado en el andén de la etapa: donde quedó el tren."""
    for m in posiciones_de_captura(captura, red):
        estado = seguidor.paso(m.pos, m.v, m.t)
        if estado.indice != indice:
            if indice is not None:
                anden = etapas[indice].anden
                if quieto is not None and quieto.hasta is not None and anden is not None:
                    respecto = anden.longitud / 2 - quieto.hasta.fin
                    lineas.append(f"   parada hecha: {respecto:+.1f} m respecto al centro")
                else:
                    lineas.append("   pasada")
            a = f" a {estado.hasta.entrada:.0f} m por la vía" if estado.hasta else ""
            lineas.append(f"→ {estado.indice + 1:2d}. {_nombre(etapas, estado.indice)}{a}")
            indice = estado.indice
            quieto = None
        if estado.parado_desde is not None and abs(m.v) < PARADO_MS:
            quieto = estado
    return lineas


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("escenario", type=Path, help="carpeta del escenario (o su Scenario.bin)")
    p.add_argument("--captura", type=Path, help="seguir el servicio en una captura")
    args = p.parse_args(argv)
    lista, red = cargar(args.escenario)
    if args.captura:
        print("\n".join(recorrer(args.captura, lista, red)))
        return
    for i, e in enumerate(lista, 1):
        if e.anden is None:
            sitio = "sin marcador en Tracks.bin"
        else:
            sitio = f"{e.anden.tipo}, {e.anden.longitud:.0f} m"
        marca = "paso " if e.parada.paso else ""
        print(f"{i:2d}. {marca}{e.parada.nombre} · {sitio}")


if __name__ == "__main__":
    main()
