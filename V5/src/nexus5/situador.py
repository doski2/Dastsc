"""Sitúa el tren en la vía real y mide hasta la parada siguiente (arquitectura.md § 3.2, ADR 0004).

Une las cuentas de `nexus5.via` con lo que pide el núcleo (`nucleo.paso.Situador`). Todo lo que
recuerda va en `MemoriaSituador`. La distancia solo es `buena` si se cumplen las cinco condiciones
de la 0004:

1. queda una sola tesela posible;
2. el tren está a menos de 3 m de la vía;
3. se sabe hacia dónde va: se ha movido 3 m desde que empezó o desde que cambió de sentido;
4. hay camino hasta el andén;
5. la distancia baja igual que el odómetro. Si se separa, el tren ha cogido otro camino: la nueva se
   queda en `dudosa` hasta que vuelve a cuadrar un rato.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, replace

from nexus5.nucleo.lectura import Lectura
from nexus5.nucleo.medidas import Medidas
from nexus5.nucleo.mundo import (
    ALCANCE_ADELANTE_M,
    PASO_ADELANTE_M,
    Calidad,
    Parada,
    Situacion,
)
from nexus5.via.geometria import Punto2
from nexus5.via.itinerario import Estado, Etapa, seguir
from nexus5.via.posicion import EnTesela
from nexus5.via.red import PosicionEnVia, Red
from nexus5.via.tesela import PASO_RUMBO_M, RADIO_TESELA_M, Candidata, buscar_tesela

HUECO_S = 5.0
"""Tras un hueco así en marcha, el odómetro ya no vale para comparar."""
FUERA_CICLOS = 30
"""Seguidos lejos de la vía: la tesela era falsa y se busca de nuevo."""
DESVIO_M, DESVIO_PARTE = 20.0, 0.02
"""Lo que puede separarse la distancia del odómetro (0004)."""
COMPROBAR_M = 500.0
"""Cada cuánto se renueva el punto desde el que se compara."""
CUADRA_M = 100.0
"""Lo que tiene que cuadrar una distancia dudosa para volver a ser buena."""
MISMA_VIA_M = 1.5
"""En un desvío, la otra rama también vale si no queda mucho más lejos que la más cercana."""
PASADO_M = 10.0
"""Con la punta más allá del final del andén, la parada ya no la puede arreglar V5."""
QUIETO_MS = 0.05
"""Parado, la velocidad baila alrededor de 0 y su signo no dice nada."""
PASO_PERFIL_M = 2.0
EMPALME_M = 2.0
"""La punta no se sabe con más precisión: cerca de un empalme puede estar a los dos lados."""


@dataclass(frozen=True, slots=True)
class Comparacion:
    """La distancia a una parada frente al odómetro."""

    etapa: int
    fin_m: float
    odo_m: float
    dudosa: bool = False


@dataclass(frozen=True, slots=True)
class MemoriaSituador:
    candidatas: tuple[Candidata, ...] = ()
    donde: EnTesela | None = None
    """La tesela, cuando ya solo queda una."""
    fuera: int = 0
    t_s: float | None = None
    v_ms: float = 0.0
    """Con signo, como la da el juego."""
    odo_m: float = 0.0
    marcha_desde: Punto2 | None = None
    rumbo: Punto2 | None = None
    estado: Estado | None = None
    comparacion: Comparacion | None = None
    perfil: tuple[tuple[float, float], ...] = ()
    """(odómetro, pendiente en % con + = sube) que leía el tren; la de la punta en ese momento."""


@dataclass(frozen=True, slots=True)
class PerfilSituador:
    centro_a_punta_m: float
    """Del punto que da el juego (centro del primer coche) a la punta (J30)."""
    coche_m: float


def comparar(
    antes: Comparacion | None, etapa: int, fin_m: float, odo_m: float
) -> tuple[Comparacion, bool]:
    """El punto de comparación y si la distancia es buena."""
    if antes is None or antes.etapa != etapa:
        return Comparacion(etapa, fin_m, odo_m), True
    andado = odo_m - antes.odo_m
    if abs((antes.fin_m - fin_m) - andado) > max(DESVIO_M, DESVIO_PARTE * andado):
        return Comparacion(etapa, fin_m, odo_m, dudosa=True), False
    if antes.dudosa:
        if andado < CUADRA_M:
            return antes, False
        return Comparacion(etapa, fin_m, odo_m), True
    return (Comparacion(etapa, fin_m, odo_m) if andado >= COMPROBAR_M else antes), True


class SinSituar:
    """Cuando no se sabe qué escenario es: ni andenes ni la pendiente de cada coche."""

    def al_empezar(self) -> None:
        return None

    def situar(self, medidas: Medidas, lectura: Lectura, memoria: None) -> tuple[Situacion, None]:
        return Situacion(), None


@dataclass(frozen=True, slots=True)
class SituadorVia:
    """Lo usa `nucleo.paso`. `etapas`: el servicio del jugador con sus andenes; vacío si no se sabe
    qué escenario es."""

    red: Red
    etapas: Sequence[Etapa]
    perfil: PerfilSituador

    def al_empezar(self) -> MemoriaSituador:
        return MemoriaSituador()

    def situar(
        self, medidas: Medidas, lectura: Lectura, memoria: MemoriaSituador
    ) -> tuple[Situacion, MemoriaSituador]:
        nx, nz, v = (lectura.datos.get(k) for k in ("nx", "nz", "v"))
        if nx is None or nz is None or v is None:
            return self._sin_posicion(memoria, None)
        m = _odometro(memoria, medidas.t_s, v)
        m = self._tesela(m, nx, nz)
        if m.donde is None:
            return self._sin_posicion(m, None)
        punto = (m.donde.punto.x, m.donde.punto.z)
        m = _rumbo(m, punto)
        ramas = self._ramas(m, punto)
        pos = self._en_la_via(m, ramas)
        m = replace(m, fuera=0 if pos is not None else m.fuera + 1)
        if m.fuera >= FUERA_CICLOS:
            m = replace(m, donde=None, candidatas=(), fuera=0, rumbo=None, marcha_desde=None)
        if pos is None or m.rumbo is None:
            return self._sin_posicion(m, pos)
        m = self._apuntar(m, medidas, ramas)
        cerradas = medidas.valores.get("puertas_cerradas")
        estado = seguir(
            self.etapas,
            self.red,
            m.estado,
            pos,
            v,
            medidas.t_s,
            None if cerradas is None else cerradas > 0.5,
        )
        h = estado.hasta
        if memoria.estado is None and h is not None and h.entrada <= 0:
            # Se empieza dentro de un andén: de ahí se sale, no se para.
            estado = replace(estado, hecha=True, parado_desde=medidas.t_s)
        m = replace(m, estado=estado)
        parada, m = self._parada(m, estado, pos)
        return Situacion(parada, *self._por_coche(m, medidas)), m

    def _sin_posicion(
        self, m: MemoriaSituador, pos: PosicionEnVia | None
    ) -> tuple[Situacion, MemoriaSituador]:
        """Se sabe qué parada toca, si ya se sabía, pero no a qué distancia."""
        i = None if m.estado is None or m.estado.hecha else self._siguiente(m.estado.indice)
        if i is None:
            return Situacion(), m
        anden, c = self.etapas[i].anden, m.comparacion
        fin, calidad = math.inf, Calidad.NINGUNA
        if pos is None and m.fuera > 0 and c is not None and c.etapa == i and not c.dudosa:
            # Unos ciclos sueltos lejos de la vía no hacen soltar una frenada: sigue el odómetro.
            fin, calidad = c.fin_m - (m.odo_m - c.odo_m), Calidad.BUENA
        largo = 0.0 if anden is None else anden.longitud
        e = self.etapas[i]
        return Situacion(Parada(e.parada.nombre, fin, largo, calidad, hora_s=e.hora_s)), m

    def _tesela(self, m: MemoriaSituador, nx: float, nz: float) -> MemoriaSituador:
        if m.donde is not None:
            return replace(m, donde=m.donde.mover(nx, nz))
        candidatas = buscar_tesela(self.red, m.candidatas, nx, nz)
        if len(candidatas) == 1:
            return replace(m, candidatas=(), donde=candidatas[0].ahora)
        return replace(m, candidatas=candidatas)

    def _ramas(self, m: MemoriaSituador, punto: Punto2) -> list[PosicionEnVia]:
        """Las vías por las que puede ir el tren, de la más cercana a la más lejana."""
        cerca = self.red.situar_en_cada_tramo(punto, m.rumbo, RADIO_TESELA_M)
        return [p for p in cerca if p.error <= cerca[0].error + MISMA_VIA_M]

    def _en_la_via(self, m: MemoriaSituador, cerca: list[PosicionEnVia]) -> PosicionEnVia | None:
        """La posición en la vía. Donde hay dos ramas juntas, la que cuadra con lo que ya se sabía:
        la más cercana salta de una a otra de un ciclo al siguiente."""
        if not cerca:
            return None
        i = None if m.estado is None else self._siguiente(m.estado.indice)
        if len(cerca) == 1 or m.rumbo is None or i is None:
            return cerca[0]
        anden, c = self.etapas[i].anden, m.comparacion
        assert anden is not None
        con_camino: list[PosicionEnVia] = []
        for p in cerca:
            h = self.red.hasta_anden(p, anden)
            if h is None:
                continue
            con_camino.append(p)
            if c is None or c.etapa != i:
                continue
            sale = c.fin_m - (h.fin - self.perfil.centro_a_punta_m)
            if abs(sale - (m.odo_m - c.odo_m)) <= DESVIO_M:
                return p
        return con_camino[0] if con_camino else cerca[0]

    def _siguiente(self, desde: int) -> int | None:
        """La primera parada de verdad. Un punto de paso no la esconde: a 90 mph hay que empezar a
        frenar más de un kilómetro antes."""
        for i in range(desde, len(self.etapas)):
            e = self.etapas[i]
            if e.anden is not None and not e.parada.paso:
                return i
        return None

    def _parada(
        self, m: MemoriaSituador, estado: Estado, pos: PosicionEnVia
    ) -> tuple[Parada | None, MemoriaSituador]:
        i = self._siguiente(estado.indice)
        if estado.hecha or i is None:
            return None, m
        anden = self.etapas[i].anden
        assert anden is not None
        h = estado.hasta if i == estado.indice else self.red.hasta_anden(pos, anden, atras=0.0)
        nombre, hora = self.etapas[i].parada.nombre, self.etapas[i].hora_s
        if h is None:
            parada = Parada(nombre, math.inf, anden.longitud, Calidad.NINGUNA, hora_s=hora)
            return parada, replace(m, comparacion=None)
        fin = h.fin - self.perfil.centro_a_punta_m
        comparacion, buena = comparar(m.comparacion, i, fin, m.odo_m)
        calidad = Calidad.BUENA if buena else Calidad.DUDOSA
        if fin < -PASADO_M:
            calidad = Calidad.NINGUNA
        parada = Parada(nombre, fin, anden.longitud, calidad, hora_s=hora)
        return parada, replace(m, comparacion=comparacion)

    def _apuntar(
        self, m: MemoriaSituador, medidas: Medidas, ramas: list[PosicionEnVia]
    ) -> MemoriaSituador:
        """Apunta la pendiente de ahora. El juego la lee en la punta, y su signo es el del tramo, no
        el del tren (J33)."""
        g = medidas.valores.get("gradiente")
        if g is None or (m.perfil and m.odo_m - m.perfil[-1][0] < PASO_PERFIL_M):
            return m
        punta = self.perfil.centro_a_punta_m
        sentidos = {
            s
            for p in ramas
            for metros in (punta - EMPALME_M, punta + EMPALME_M)
            for s in self.red.sentidos_delante(p, metros)
        }
        # Con dos posibles (un desvío, o la punta justo en un empalme), el que no da un salto: la
        # pendiente cambia poco a poco.
        antes = m.perfil[-1][1] if m.perfil else g * ramas[0].sentido
        pct = min((g * s for s in sentidos), key=lambda p: abs(p - antes))
        largo = (
            (medidas.valores.get("longitud_m") or 0.0)
            + self.perfil.centro_a_punta_m
            + PASO_PERFIL_M
        )
        quedan = [p for p in m.perfil if p[0] >= m.odo_m - largo]
        return replace(m, perfil=(*quedan, (m.odo_m, pct)))

    def _por_coche(
        self, m: MemoriaSituador, medidas: Medidas
    ) -> tuple[tuple[float, ...], tuple[tuple[float, ...], ...]]:
        """La pendiente bajo el centro de cada coche: la que leyó la punta al pasar por ahí. Y la
        que pisará cada uno al avanzar (`Situacion.adelante_pct`): pasada la punta, la de ahora."""
        largo = medidas.valores.get("longitud_m")
        if largo is None or not m.perfil:
            return (), ()
        odos = [o for o, _ in m.perfil]
        centros = [
            m.odo_m - self.perfil.centro_a_punta_m - i * self.perfil.coche_m
            for i in range(max(1, round(largo / self.perfil.coche_m)))
        ]

        def bajo(punto: float) -> float:
            return m.perfil[max(bisect_right(odos, punto) - 1, 0)][1]

        pasos = range(1, int(ALCANCE_ADELANTE_M / PASO_ADELANTE_M) + 1)
        return tuple(bajo(c) for c in centros), tuple(
            tuple(bajo(c + k * PASO_ADELANTE_M) for c in centros) for k in pasos
        )


def _odometro(m: MemoriaSituador, t_s: float, v_ms: float) -> MemoriaSituador:
    dt = 0.0 if m.t_s is None else t_s - m.t_s
    if not 0 <= dt <= HUECO_S:
        m, dt = replace(m, comparacion=None, perfil=()), 0.0
    if (
        abs(v_ms) > QUIETO_MS and v_ms * m.v_ms < 0
    ):  # ha cambiado de sentido: lo de antes no dice hacia dónde va
        m = replace(m, rumbo=None, marcha_desde=None, comparacion=None, perfil=())
    odo = m.odo_m + abs(m.v_ms + v_ms) / 2 * dt
    v = v_ms if abs(v_ms) > QUIETO_MS else math.copysign(abs(v_ms), m.v_ms)
    return replace(m, t_s=t_s, v_ms=v, odo_m=odo)


def _rumbo(m: MemoriaSituador, punto: Punto2) -> MemoriaSituador:
    if m.marcha_desde is None:
        return replace(m, marcha_desde=punto)
    if math.dist(m.marcha_desde, punto) < PASO_RUMBO_M:
        return m
    rumbo = (punto[0] - m.marcha_desde[0], punto[1] - m.marcha_desde[1])
    return replace(m, rumbo=rumbo, marcha_desde=punto)
