"""El tren de una captura del laboratorio, situado en la vía (R-01, J31).

- `BuscadorDeTesela` averigua en qué tesela está el tren a partir de `NX/NZ`.
- `posiciones_de_captura` da su posición en la vía ciclo a ciclo.
- `paradas_de_captura` dice dónde paró respecto a cada andén.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from nexus5.lab.contrato import leer_pares
from nexus5.lab.geometria import Anden, Punto2
from nexus5.lab.posicion import Seguidor, SeguidorTile
from nexus5.lab.red import HastaAnden, PosicionEnVia, Red, unitario


@dataclass(frozen=True)
class Parada:
    anden: str
    longitud: float
    respecto_al_centro: float
    """Dónde quedó el punto de `getNearPosition` (centro del primer coche) respecto al centro del
    andén, en el sentido de la marcha: positivo = pasado del centro."""


PARADO_MS = 0.02
EN_MARCHA_MS = 1.0
PASO_RUMBO_M = 3.0


@dataclass(frozen=True)
class Muestra:
    t: float
    v: float
    pos: PosicionEnVia


RADIO_TESELA_M = 3.0
MIN_COSENO_VIA = 0.97
"""La marcha de una tesela buena va por la vía (±14°); la de una falsa, a menudo, la cruza."""


class BuscadorDeTesela:
    """Encuentra la tesela del tren llevando todas las posibles a la vez.

    `NX/NZ` caben sobre la vía en varias teselas (el 57 % de los puntos de Washington–Baltimore y el
    14 % de los de Cross City). Al moverse el tren, las falsas se salen de la vía o la cruzan."""

    def __init__(self, red: Red) -> None:
        self.red = red
        self._vivas: list[tuple[tuple[int, int], Seguidor, Punto2]] = []

    @property
    def posibles(self) -> int:
        return len(self._vivas)

    def paso(self, nx: float, nz: float) -> tuple[tuple[int, int], Seguidor] | None:
        """La tesela de partida (la del primer ciclo desde que empezó a buscar) y su seguidor,
        cuando solo queda una."""
        if not self._vivas:
            for tx, tz in self.red.teselas_posibles(nx, nz, RADIO_TESELA_M):
                seguidor = Seguidor(SeguidorTile(tx), SeguidorTile(tz))
                p = seguidor.paso(nx, nz)
                self._vivas.append(((tx, tz), seguidor, (p.x, p.z)))
        else:
            quedan: list[tuple[tuple[int, int], Seguidor, Punto2]] = []
            for tesela, seguidor, antes in self._vivas:
                p = seguidor.paso(nx, nz)
                pos = self.red.situar((p.x, p.z), radio=RADIO_TESELA_M)
                if pos is None:
                    continue
                if math.dist(antes, (p.x, p.z)) >= PASO_RUMBO_M:
                    mx, mz = unitario((p.x - antes[0], p.z - antes[1]))
                    tx, tz = self.red.rumbo(pos.tramo, pos.d)
                    if abs(mx * tx + mz * tz) < MIN_COSENO_VIA:
                        continue
                    antes = (p.x, p.z)
                quedan.append((tesela, seguidor, antes))
            self._vivas = quedan
        if len(self._vivas) == 1:
            return self._vivas[0][0], self._vivas[0][1]
        return None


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
