"""La red de vías de una ruta: situar puntos en la vía y medir distancias por ella (R-01, ADR 0004).

Los nodos de `Tracks.bin` dicen qué extremos de tramo se tocan (2 conexiones = continuación, 3 =
desvío, 4 = cruce o escape). Con ellos, `Red` mide **por la vía** desde el tren hasta un andén.
"""

from __future__ import annotations

import heapq
import math
from collections import defaultdict
from dataclasses import dataclass

from nexus5.via.geometria import Anden, Punto2, Tramo, TrozoDeAnden


@dataclass(frozen=True)
class Conexion:
    tramo: str
    extremo: int
    """0 = principio del tramo, 1 = final."""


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


def unitario(v: Punto2) -> Punto2:
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n) if n > 0 else (0.0, 0.0)


class Red:
    """Tramos y nodos de una ruta: sitúa puntos en la vía y mide distancias por ella."""

    def __init__(self, tramos: dict[str, Tramo], nodos: list[list[Conexion]]) -> None:
        self.tramos = tramos
        self.nodos = nodos
        self._recorridos: dict[tuple[str, int, int, float], tuple[Anden, HastaAnden | None]] = {}
        """Memoria de `_desde_el_final`. La vía no cambia: el resultado es siempre el mismo."""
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
        return unitario((x2 - x1, z2 - z1))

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

    def sentidos_delante(self, pos: PosicionEnVia, metros: float) -> set[int]:
        """En qué sentido se recorre el tramo que hay `metros` más allá. Dos, si hay un desvío en
        medio y las ramas se dibujaron al revés una de otra."""
        queda = self.tramos[pos.tramo].longitud - pos.d if pos.sentido > 0 else pos.d
        if queda >= metros:
            return {pos.sentido}
        salida: set[int] = set()
        for r, s in self.siguientes(pos.tramo, pos.sentido):
            principio = 0.0 if s > 0 else self.tramos[r].longitud
            salida |= self.sentidos_delante(PosicionEnVia(r, principio, s, 0.0), metros - queda)
        return salida or {pos.sentido}

    def situar(
        self, punto: Punto2, rumbo: Punto2 | None = None, radio: float = 8.0
    ) -> PosicionEnVia | None:
        """El punto de la vía más cercano (a menos de `radio` m). `rumbo` (dirección de la marcha)
        da el sentido; sin él, +1."""
        cerca = self.situar_en_cada_tramo(punto, rumbo, radio)
        return cerca[0] if cerca else None

    def situar_en_cada_tramo(
        self, punto: Punto2, rumbo: Punto2 | None = None, radio: float = 8.0
    ) -> list[PosicionEnVia]:
        """El punto más cercano de cada tramo a menos de `radio` m, del más cercano al más lejano.
        En un desvío las dos ramas casi se tocan y hacen falta las dos."""
        x, z = punto
        cx, cz = self._celda(x, z)
        mejores: dict[str, tuple[float, float]] = {}
        for i in (cx - 1, cx, cx + 1):
            for j in (cz - 1, cz, cz + 1):
                for rid, d, mx, mz in self._celdas.get((i, j), ()):
                    dist = math.hypot(mx - x, mz - z)
                    if dist <= radio and (rid not in mejores or dist < mejores[rid][0]):
                        mejores[rid] = (dist, d)
        orden = sorted(mejores.items(), key=lambda m: m[1][0])
        return [self._afinar(rid, d, punto, rumbo) for rid, (_, d) in orden]

    def _afinar(self, rid: str, d: float, punto: Punto2, rumbo: Punto2 | None) -> PosicionEnVia:
        x, z = punto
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
        if any(t.tramo == desde.tramo for t in anden.trozos):
            return self._recorrer(desde, anden, maximo)
        # Con el andén lejos, entre un ciclo y otro solo cambia lo que queda de este tramo.
        largo = self.tramos[desde.tramo].longitud
        al_final = largo - desde.d if desde.sentido > 0 else desde.d
        h = self._desde_el_final(desde.tramo, desde.sentido, anden, maximo)
        if h is None or al_final + h.entrada > maximo:
            return None
        return HastaAnden(al_final + h.entrada, al_final + h.fin)

    def _desde_el_final(
        self, tramo: str, sentido: int, anden: Anden, maximo: float
    ) -> HastaAnden | None:
        clave = (tramo, sentido, id(anden), maximo)
        if clave not in self._recorridos:
            d = self.tramos[tramo].longitud if sentido > 0 else 0.0
            h = self._recorrer(PosicionEnVia(tramo, d, sentido, 0.0), anden, maximo)
            # Con el andén al lado: mientras esté aquí, nadie más puede tener su `id`.
            self._recorridos[clave] = (anden, h)
        return self._recorridos[clave][1]

    def _recorrer(self, desde: PosicionEnVia, anden: Anden, maximo: float) -> HastaAnden | None:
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
