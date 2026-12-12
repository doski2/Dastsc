"""El tren de una captura del laboratorio, situado en la vía (R-01, J31).

- `posiciones_de_captura` da su posición en la vía ciclo a ciclo.
- `paradas_de_captura` dice dónde paró respecto a cada andén.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from nexus5.adaptadores.juego.pares import leer_pares
from nexus5.via.geometria import Anden, Punto2
from nexus5.via.itinerario import EN_MARCHA_MS, PARADO_MS
from nexus5.via.posicion import Seguidor, SeguidorTile
from nexus5.via.red import HastaAnden, PosicionEnVia, Red
from nexus5.via.tesela import PASO_RUMBO_M, BuscadorDeTesela


@dataclass(frozen=True)
class Parada:
    anden: str
    longitud: float
    respecto_al_centro: float
    """Dónde quedó el punto de `getNearPosition` (centro del primer coche) respecto al centro del
    andén, en el sentido de la marcha: positivo = pasado del centro."""


@dataclass(frozen=True)
class Muestra:
    t: float
    v: float
    pos: PosicionEnVia


def posiciones_de_captura(captura: Path, red: Red) -> Iterator[Muestra]:
    """El tren de una captura de `nexus5.lab.captura`, situado en la vía ciclo a ciclo.

    Usa `NX/NZ` y la tesela que deja el recorrido sobre la vía (`BuscadorDeTesela`). Como la captura
    está entera, una vez encontrada se vuelve al principio y no se pierde nada. La marcha sale de
    dos posiciones separadas 3 m: hasta tenerla no se da nada."""
    ciclos: list[tuple[float, float, float, float]] = []
    for linea in captura.read_text(encoding="utf-8").splitlines():
        evento = json.loads(linea)
        if evento.get("tipo") != "ciclo":
            continue
        pares = leer_pares(str(evento["linea"]))
        if pares.get("llave") == "1" and "nx" in pares:
            ciclos.append(
                (float(evento["t"]), float(pares["nx"]), float(pares["nz"]), float(pares["v"]))
            )
    # Lo primero que lee la captura puede ser de una sesión anterior.
    while len(ciclos) > 1 and ciclos[1][0] - ciclos[0][0] > 2:
        ciclos.pop(0)
    buscador = BuscadorDeTesela(red)
    tesela: tuple[int, int] | None = None
    desde = 0
    for i, (_, nx, nz, _) in enumerate(ciclos):
        if buscador.posibles == 0:
            desde = i
        hallada = buscador.paso(nx, nz)
        if hallada is not None:
            tesela = hallada[0]
            break
    if tesela is None:
        return
    seguidor = Seguidor(SeguidorTile(tesela[0]), SeguidorTile(tesela[1]))
    anterior: Punto2 | None = None
    rumbo: Punto2 | None = None
    for t, nx, nz, v in ciclos[desde:]:
        p = seguidor.paso(nx, nz)
        punto = (p.x, p.z)
        if anterior is None:
            anterior = punto
        elif math.dist(anterior, punto) >= PASO_RUMBO_M:
            rumbo = (punto[0] - anterior[0], punto[1] - anterior[1])
            anterior = punto
        if rumbo is None:
            continue
        pos = red.situar(punto, rumbo)
        if pos is not None:
            yield Muestra(t, v, pos)


def paradas_de_captura(captura: Path, andenes: dict[str, Anden], red: Red) -> list[Parada]:
    """Las paradas de una captura, cada una en el andén más cercano.

    Cuenta la posición en la que el tren arranca de nuevo (si se arrima en dos veces, vale la
    última)."""
    andenes_reales = [a for a in andenes.values() if a.tipo == "Marker - platform"]
    paradas: list[Parada] = []
    quieto: PosicionEnVia | None = None

    def cerrar(pos: PosicionEnVia) -> None:
        mejor: tuple[Anden, HastaAnden] | None = None
        for a in andenes_reales:
            h = red.hasta_anden(pos, a, maximo=400.0)
            if h is None or h.entrada > 30 or h.fin < -60:
                continue
            if mejor is None or abs(h.fin) < abs(mejor[1].fin):
                mejor = (a, h)
        if mejor is not None:
            a, h = mejor
            paradas.append(Parada(a.nombre, a.longitud, a.longitud / 2 - h.fin))

    for m in posiciones_de_captura(captura, red):
        if abs(m.v) < PARADO_MS:
            quieto = m.pos
        elif abs(m.v) > EN_MARCHA_MS and quieto is not None:
            cerrar(quieto)
            quieto = None
    if quieto is not None:
        cerrar(quieto)
    return paradas
