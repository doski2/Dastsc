"""Geometría de la vía y andenes de una ruta de TSC, desde `Networks/` (R-01).

    python -m nexus5.lab.vias <carpeta de la ruta>                 # resumen
    python -m nexus5.lab.vias <carpeta de la ruta> --anden "Erdington Platform 2"
    python -m nexus5.lab.vias <carpeta de la ruta> --guardar       # datos/rutas/<id>/andenes.json
    python -m nexus5.lab.vias <carpeta de la ruta> --captura datos/lab/<captura>.jsonl

Convierte con `serz.exe` (en `V5/datos/serz/<ruta>/Networks/`, nunca dentro de `RailWorks`):

- `Tracks.bin`: los tramos de vía (`Network-cTrackRibbon`) y los marcadores de andén colocados
  sobre ellos (`Network-cTrackMarkerProperty`: `_start` y `_end` a lo largo del tramo). Un andén
  puede ocupar varios tramos: las continuaciones apuntan a la entidad del primero.
- `Track Tiles/*.bin`: la curva de cada tramo, como segmentos (`cCurveStraight`, `cCurveArc` y
  `cCurveEasement`) con punto inicial, dirección y longitud.
- `Tracks.bin` también trae los nodos (`Network-cTrackNode`): qué extremos de tramo se tocan (2
  conexiones = continuación, 3 = desvío, 4 = cruce o escape). Con ellos, `Red` mide la distancia
  **por la vía** desde el tren hasta un andén.

Lo medido en el juego (2026-12-12, Cross City, 5 andenes): la zona de
`ScenarioManager:IsAtDestination` es exactamente el andén de `Tracks.bin` (longitudes iguales al
metro), el marcador de `scenarios.db` está en su centro, y la posición del plugin
(`getNearPosition`) es el centro del primer coche (≈ 12 m por detrás de la punta en la 323).
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path

from nexus5.lab import rutas
from nexus5.lab.contrato import leer_pares
from nexus5.lab.escenario import serz
from nexus5.lab.posicion import Seguidor, SeguidorTile

DELTA = "{http://www.kuju.com/TnT/2003/Delta}"
TRAMO_NULO = "00000000-0000-0000-0000-000000000000"
Punto2 = tuple[float, float]


# ---------------------------------------------------------------- geometría


@dataclass(frozen=True)
class Segmento:
    tipo: str
    """`cCurveStraight`, `cCurveArc` o `cCurveEasement`."""
    longitud: float
    inicio: Punto2
    tangente: Punto2
    giro: float = 0.0
    """Curvatura con signo para `cCurveArc` (rad/m); el convenio se comprobó con los 651 arcos de
    Cross City (error máximo al empalmar con el segmento siguiente: 5 mm)."""


def _far(nodo: ET.Element) -> Punto2:
    def eje(e: str) -> float:
        tile = float(
            nodo.findtext(f"{e}/cFarCoordinate/RouteCoordinate/cRouteCoordinate/Distance") or 0
        )
        local = float(
            nodo.findtext(f"{e}/cFarCoordinate/TileCoordinate/cTileCoordinate/Distance") or 0
        )
        return tile * 1024 + local

    return eje("X"), eje("Z")


def _segmento(s: ET.Element) -> Segmento:
    inicio = s.find("StartPos/cFarVector2")
    tx, tz = (float(v) for v in (s.findtext("StartTangent") or "1 0").split()[:2])
    giro = 0.0
    if s.tag == "cCurveArc":
        giro = -float(s.findtext("Curvature") or 0) * float(s.findtext("CurveSign") or 1)
    return Segmento(
        s.tag,
        float(s.findtext("Length") or 0),
        _far(inicio) if inicio is not None else (0.0, 0.0),
        (tx, tz),
        giro,
    )


@dataclass
class Tramo:
    """Un tramo de vía (ribbon) como lista de segmentos."""

    segmentos: list[Segmento] = field(default_factory=lambda: list[Segmento]())

    @property
    def longitud(self) -> float:
        return sum(s.longitud for s in self.segmentos)

    def punto(self, d: float) -> Punto2:
        """Posición en el mundo a `d` metros del principio del tramo."""
        acum = 0.0
        for i, s in enumerate(self.segmentos):
            ultimo = i == len(self.segmentos) - 1
            if d <= acum + s.longitud or ultimo:
                u = d - acum
                (x, z), (tx, tz) = s.inicio, s.tangente
                if s.tipo == "cCurveArc" and s.giro != 0:
                    a0 = math.atan2(tz, tx)
                    a = a0 + s.giro * u
                    return x + (math.sin(a) - math.sin(a0)) / s.giro, z - (
                        math.cos(a) - math.cos(a0)
                    ) / s.giro
                if s.tipo == "cCurveEasement" and not ultimo and s.longitud > 0:
                    # Clotoide corta: cuerda hasta el inicio del segmento siguiente (error < 1,5 m
                    # en mitad; exacta en los extremos).
                    qx, qz = self.segmentos[i + 1].inicio
                    f = u / s.longitud
                    return x + (qx - x) * f, z + (qz - z) * f
                return x + tx * u, z + tz * u
            acum += s.longitud
        return self.segmentos[0].inicio if self.segmentos else (0.0, 0.0)


def leer_teselas(xmls: list[Path]) -> dict[str, Tramo]:
    """Curvas de las `Track Tiles` convertidas, por `RibbonID`."""
    tramos: dict[str, Tramo] = {}
    for xml in xmls:
        for cc in (
            ET.parse(xml)
            .getroot()
            .iter("Network-cNetworkRibbonUnstreamed-cCurveContainerUnstreamed")
        ):
            rid = cc.findtext(".//RibbonID/cGUID/DevString") or ""
            curva = cc.find("Curve")
            if not rid or rid == TRAMO_NULO or curva is None or len(curva) == 0:
                continue
            tramos.setdefault(rid, Tramo()).segmentos.extend(_segmento(s) for s in curva)
    return tramos


# ---------------------------------------------------------------- andenes


@dataclass(frozen=True)
class TrozoDeAnden:
    tramo: str
    desde: float
    hasta: float


@dataclass
class Anden:
    nombre: str
    trozos: list[TrozoDeAnden] = field(default_factory=lambda: list[TrozoDeAnden]())
    tipo: str = ""
    """Nombre de la entidad del marcador («Marker - platform»; los `[Railfan]` son otra cosa)."""
    extremos: tuple[Punto2, Punto2] | None = None
    """Los dos extremos del andén en el mundo (sin orden: el sentido lo da la marcha)."""
    centro: Punto2 | None = None
    """Punto medio a lo largo de la vía (no de la cuerda: en curva se separan metros). Es donde
    está el marcador de `scenarios.db`."""

    @property
    def longitud(self) -> float:
        return sum(abs(t.hasta - t.desde) for t in self.trozos)


def _raiz(xml: Path | ET.Element) -> ET.Element:
    return ET.parse(xml).getroot() if isinstance(xml, Path) else xml


def leer_andenes(tracks_xml: Path | ET.Element) -> dict[str, Anden]:
    """Marcadores de andén de `Tracks.bin` (XML), con sus trozos sobre cada tramo."""
    nombres: dict[str, str] = {}
    tipos: dict[str, str] = {}
    trozos: dict[str, list[TrozoDeAnden]] = defaultdict(list)
    for rib in _raiz(tracks_xml).iter("Network-cTrackRibbon"):
        rid = rib.findtext("RibbonID/cGUID/DevString") or ""
        for marca in rib.iter("Network-cTrackMarkerProperty"):
            entidad = marca.find("Entity/cOwnedEntity")
            if entidad is None:
                continue
            nombre = marca.findtext(".//Network-cTrackMarkerComponent/DisplayName")
            # El primer trozo trae la entidad (d:id); las continuaciones, una referencia a ella.
            clave = entidad.get(DELTA + "id") if nombre else (entidad.text or "").strip()
            if not clave:
                continue
            if nombre:
                nombres[clave] = nombre
                tipos[clave] = entidad.findtext("Name") or ""
            trozos[clave].append(
                TrozoDeAnden(
                    rid, float(marca.findtext("_start") or 0), float(marca.findtext("_end") or 0)
                )
            )
    return {
        nombres[k]: Anden(nombres[k], v, tipos.get(k, ""))
        for k, v in trozos.items()
        if k in nombres
    }


def situar(andenes: dict[str, Anden], tramos: dict[str, Tramo]) -> None:
    """Rellena los extremos de cada andén: los dos puntos más alejados entre sus trozos."""
    for anden in andenes.values():
        puntos: list[Punto2] = []
        for t in anden.trozos:
            tramo = tramos.get(t.tramo)
            if tramo is not None:
                puntos += [tramo.punto(t.desde), tramo.punto(t.hasta)]
        if len(puntos) >= 2:
            anden.extremos = max(
                ((p, q) for p in puntos for q in puntos), key=lambda pq: math.dist(pq[0], pq[1])
            )
        anden.centro = _mitad_por_la_via(anden, tramos)


def _mitad_por_la_via(anden: Anden, tramos: dict[str, Tramo]) -> Punto2 | None:
    """El punto a media longitud recorriendo los trozos en el orden de `Tracks.bin` (el primero es
    el que lleva el nombre; con varios trozos se supone que siguen ese orden)."""
    mitad = anden.longitud / 2
    for t in anden.trozos:
        largo = abs(t.hasta - t.desde)
        tramo = tramos.get(t.tramo)
        if mitad <= largo and tramo is not None:
            paso = mitad if t.hasta >= t.desde else -mitad
            return tramo.punto(t.desde + paso)
        mitad -= largo
    return None


# ---------------------------------------------------------------- red y distancia por la vía


@dataclass(frozen=True)
class Conexion:
    tramo: str
    extremo: int
    """0 = principio del tramo, 1 = final."""


def leer_nodos(tracks_xml: Path | ET.Element) -> list[list[Conexion]]:
    """Los nodos de `Tracks.bin`: cada uno, los extremos de tramo que se tocan en él."""
    nodos: list[list[Conexion]] = []
    for nodo in _raiz(tracks_xml).iter("Network-cTrackNode"):
        conexiones = [
            Conexion(
                c.findtext("_id/cGUID/DevString") or "",
                round(float(c.findtext("_end/cNormFloat/Position") or 0)),
            )
            for c in nodo.iter("Network-cNetworkNode-sRConnection")
        ]
        nodos.append([c for c in conexiones if c.tramo and c.tramo != TRAMO_NULO])
    return nodos


@dataclass(frozen=True)
class PosicionEnVia:
    tramo: str
    d: float
    """Metros desde el principio del tramo."""
    sentido: int
    """+1 si la marcha va hacia el final del tramo, -1 hacia el principio."""
    error: float
    """Distancia del punto pedido a la vía (m)."""


@dataclass(frozen=True)
class HastaAnden:
    entrada: float
    """Metros por la vía hasta el principio del andén (negativo: ya dentro)."""
    fin: float
    """Metros por la vía hasta el final del andén en el sentido de la marcha."""


CELDA_M = 64.0
TESELA_M = 1024.0
PASO_MUESTRA_M = 1.0
MIN_COSENO_PASO = 0.5
"""En un nodo solo se sigue por los tramos que no tuercen más de 60° respecto a la marcha: así no se
pasa de una rama de un desvío a la otra ni se da media vuelta."""


def _unitario(v: Punto2) -> Punto2:
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n) if n > 0 else (0.0, 0.0)


class Red:
    """Tramos y nodos de una ruta: sitúa puntos en la vía y mide distancias por ella."""

    def __init__(self, tramos: dict[str, Tramo], nodos: list[list[Conexion]]) -> None:
        self.tramos = tramos
        self.nodos = nodos
        self._nodo_de: dict[Conexion, int] = {c: i for i, n in enumerate(nodos) for c in n}
        self._celdas: dict[tuple[int, int], list[tuple[str, float, float, float]]] = defaultdict(
            list
        )
        for rid, tramo in tramos.items():
            largo = tramo.longitud
            pasos = max(1, math.ceil(largo / PASO_MUESTRA_M))
            for i in range(pasos + 1):
                d = largo * i / pasos
                x, z = tramo.punto(d)
                self._celdas[self._celda(x, z)].append((rid, d, x, z))

    @staticmethod
    def _celda(x: float, z: float) -> tuple[int, int]:
        return math.floor(x / CELDA_M), math.floor(z / CELDA_M)

    def rumbo(self, tramo: str, d: float) -> Punto2:
        """Dirección (unitaria) del tramo en `d`, hacia el final del tramo."""
        t = self.tramos[tramo]
        a, b = max(d - 0.5, 0.0), min(d + 0.5, t.longitud)
        (x1, z1), (x2, z2) = t.punto(a), t.punto(b)
        return _unitario((x2 - x1, z2 - z1))

    def _salida(self, c: Conexion) -> Punto2:
        """Dirección de la marcha al salir del nodo por la conexión `c`."""
        if c.extremo == 0:
            return self.rumbo(c.tramo, 0.0)
        tx, tz = self.rumbo(c.tramo, self.tramos[c.tramo].longitud)
        return -tx, -tz

    def siguientes(self, tramo: str, sentido: int) -> list[tuple[str, int]]:
        """Tramos por los que se puede seguir al llegar al extremo de `tramo` en ese sentido,
        cada uno con el sentido en que se recorre."""
        llegada = Conexion(tramo, 1 if sentido > 0 else 0)
        nodo = self._nodo_de.get(llegada)
        if nodo is None:
            return []
        sx, sz = self._salida(llegada)
        marcha = (-sx, -sz)
        salidas: list[tuple[str, int]] = []
        for c in self.nodos[nodo]:
            if c == llegada or c.tramo not in self.tramos:
                continue
            ox, oz = self._salida(c)
            if marcha[0] * ox + marcha[1] * oz >= MIN_COSENO_PASO:
                salidas.append((c.tramo, 1 if c.extremo == 0 else -1))
        return salidas

    def situar(
        self, punto: Punto2, rumbo: Punto2 | None = None, radio: float = 8.0
    ) -> PosicionEnVia | None:
        """El punto de la vía más cercano (a menos de `radio` m). `rumbo` (dirección de la marcha)
        da el sentido; sin él, +1."""
        x, z = punto
        cx, cz = self._celda(x, z)
        mejor: tuple[float, str, float] | None = None
        for i in (cx - 1, cx, cx + 1):
            for j in (cz - 1, cz, cz + 1):
                for rid, d, mx, mz in self._celdas.get((i, j), ()):
                    dist = math.hypot(mx - x, mz - z)
                    if dist <= radio and (mejor is None or dist < mejor[0]):
                        mejor = (dist, rid, d)
        if mejor is None:
            return None
        _, rid, d = mejor
        tramo = self.tramos[rid]
        # Afinar proyectando sobre la tangente (las muestras van cada metro).
        tx, tz = self.rumbo(rid, d)
        px, pz = tramo.punto(d)
        d = min(max(d + (x - px) * tx + (z - pz) * tz, 0.0), tramo.longitud)
        px, pz = tramo.punto(d)
        sentido = 1
        if rumbo is not None:
            tx, tz = self.rumbo(rid, d)
            sentido = 1 if rumbo[0] * tx + rumbo[1] * tz >= 0 else -1
        return PosicionEnVia(rid, d, sentido, math.hypot(px - x, pz - z))

    def teselas_posibles(self, nx: float, nz: float, radio: float = 3.0) -> list[tuple[int, int]]:
        """Las teselas `(tx, tz)` con las que `tx*1024 + nx, tz*1024 + nz` cae sobre la vía.

        `NX/NZ` del plugin son relativos a un origen que salta de 1024 en 1024 m; con la red se sabe
        el origen sin el escenario. En Cross City sale una sola tesela; con varias, hay que esperar
        a que el tren se mueva."""
        if not self._celdas:
            return []
        xs = [c[0] for c in self._celdas]
        zs = [c[1] for c in self._celdas]
        por_tesela = TESELA_M / CELDA_M
        posibles: list[tuple[int, int]] = []
        for tx in range(math.floor(min(xs) / por_tesela) - 1, math.ceil(max(xs) / por_tesela) + 2):
            for tz in range(
                math.floor(min(zs) / por_tesela) - 1, math.ceil(max(zs) / por_tesela) + 2
            ):
                x, z = tx * TESELA_M + nx, tz * TESELA_M + nz
                if (self._celda(x, z) in self._celdas) and self.situar((x, z), radio=radio):
                    posibles.append((tx, tz))
        return posibles

    def hasta_anden(
        self, desde: PosicionEnVia, anden: Anden, maximo: float = 30_000.0, atras: float = 200.0
    ) -> HastaAnden | None:
        """Distancia por la vía hasta el andén, siguiendo la marcha y eligiendo en cada desvío el
        camino más corto (no se conoce la posición de las agujas).

        Si el tren ya ha dejado atrás el andén entero (a menos de `atras` m), las dos distancias
        salen negativas: así se ve cuánto se ha pasado. `None` si no se llega en `maximo` m."""
        detras = self._por_delante(
            PosicionEnVia(desde.tramo, desde.d, -desde.sentido, desde.error), anden, atras
        )
        if detras is not None and detras.entrada >= 0:
            return HastaAnden(-detras.fin, -detras.entrada)
        return self._por_delante(desde, anden, maximo)

    def _por_delante(self, desde: PosicionEnVia, anden: Anden, maximo: float) -> HastaAnden | None:
        por_tramo: dict[str, list[TrozoDeAnden]] = defaultdict(list)
        for t in anden.trozos:
            por_tramo[t.tramo].append(t)
        cercas: list[float] = []
        lejos: list[float] = []

        def mirar(rid: str, sentido: int, base: float, d0: float) -> None:
            """`base` = distancia hasta el punto `d0` del tramo, recorrido en `sentido`."""
            for t in por_tramo.get(rid, ()):
                bajo, alto = min(t.desde, t.hasta), max(t.desde, t.hasta)
                cerca, lejos_ = (bajo, alto) if sentido > 0 else (alto, bajo)
                fin = base + (lejos_ - d0) * sentido
                if fin > 0:
                    cercas.append(base + (cerca - d0) * sentido)
                    lejos.append(fin)

        mirar(desde.tramo, desde.sentido, 0.0, desde.d)
        largo = self.tramos[desde.tramo].longitud
        al_final = largo - desde.d if desde.sentido > 0 else desde.d
        cola: list[tuple[float, str, int]] = [
            (al_final, r, s) for r, s in self.siguientes(desde.tramo, desde.sentido)
        ]
        heapq.heapify(cola)
        vistos: set[tuple[str, int]] = {(desde.tramo, desde.sentido)}
        limite = maximo
        while cola:
            dist, rid, sentido = heapq.heappop(cola)
            if dist > limite:
                break
            if (rid, sentido) in vistos:
                continue
            vistos.add((rid, sentido))
            largo = self.tramos[rid].longitud
            mirar(rid, sentido, dist, 0.0 if sentido > 0 else largo)
            if cercas:
                # Basta con recorrer el andén entero desde donde empieza.
                limite = min(limite, min(cercas) + anden.longitud + 10.0)
            for r, s in self.siguientes(rid, sentido):
                heapq.heappush(cola, (dist + largo, r, s))
        if not cercas:
            return None
        primero = min(cercas)
        fin = max(f for f in lejos if f <= primero + anden.longitud + 5.0)
        return HastaAnden(fin - anden.longitud, fin)


# ---------------------------------------------------------------- paradas de una captura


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
                    mx, mz = _unitario((p.x - antes[0], p.z - antes[1]))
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


# ---------------------------------------------------------------- conversión y CLI


def _convertir(binario: Path, xml: Path) -> Path:
    if xml.is_file():
        return xml
    xml.parent.mkdir(parents=True, exist_ok=True)
    copia = xml.with_suffix(".bin")
    shutil.copyfile(binario, copia)
    subprocess.run(
        [str(serz()), str(copia), f"/xml:{xml}"], capture_output=True, timeout=120, check=False
    )
    if not xml.is_file():
        raise RuntimeError(f"serz no pudo convertir {binario}")
    return xml


def cargar_ruta(carpeta: Path) -> tuple[dict[str, Anden], Red]:
    """Convierte (o reutiliza) `Tracks.bin` y las teselas, y devuelve los andenes situados y la
    red."""
    red = carpeta / "Networks"
    destino = rutas.datos() / "serz" / carpeta.name / "Networks"
    tracks = _convertir(red / "Tracks.bin", destino / "Tracks.xml")
    teselas = [
        _convertir(b, destino / "tiles" / (b.stem + ".xml"))
        for b in sorted((red / "Track Tiles").glob("*.bin"))
    ]
    raiz = ET.parse(tracks).getroot()
    tramos = leer_teselas(teselas)
    andenes = leer_andenes(raiz)
    situar(andenes, tramos)
    return andenes, Red(tramos, leer_nodos(raiz))


def _plano(anden: Anden) -> dict[str, object]:
    d = asdict(anden)
    d["longitud"] = round(anden.longitud, 2)
    return d


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("ruta", type=Path, help="carpeta de la ruta (Content/Routes/<id>)")
    p.add_argument("--anden", help="solo los andenes cuyo nombre contenga este texto")
    p.add_argument("--guardar", action="store_true", help="datos/rutas/<id>/andenes.json")
    p.add_argument("--captura", type=Path, help="paradas de una captura respecto a su andén")
    args = p.parse_args(argv)

    andenes, red = cargar_ruta(args.ruta)
    if args.captura:
        for parada in paradas_de_captura(args.captura, andenes, red):
            print(
                f"{parada.anden:32s} {parada.respecto_al_centro:+7.1f} m respecto al centro"
                f" (andén {parada.longitud:.0f} m)"
            )
        return
    if args.guardar:
        salida = rutas.datos() / "rutas" / args.ruta.name / "andenes.json"
        salida.parent.mkdir(parents=True, exist_ok=True)
        planos = {n: _plano(a) for n, a in sorted(andenes.items())}
        salida.write_text(json.dumps(planos, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(andenes)} andenes en {salida}")
    filtro = (args.anden or "").lower()
    for nombre, a in sorted(andenes.items()):
        if filtro and filtro not in nombre.lower():
            continue
        c = a.centro
        sitio = f"centro ({c[0]:.1f}, {c[1]:.1f})" if c else "sin geometría"
        print(f"{nombre:40s} {a.longitud:6.1f} m · {len(a.trozos)} trozo(s) · {sitio}")


if __name__ == "__main__":
    main()
