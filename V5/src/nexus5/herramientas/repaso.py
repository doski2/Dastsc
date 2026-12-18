"""Repasar una sesión grabada: lo que pasó y lo que habría hecho V5 (para `informe`).

- **Lo que pasó:** se repite la sesión por el núcleo, sin mandar (`repasar`).
- **La vía que se grabó:** cuestas, límites y señales en cada metro (`ViaGrabada`).
- **Lo que habría hecho V5:** desde que habría tomado la palanca, el tren del simulador conducido
  por el núcleo (`con_v5`); y, para saber cuánto fiarse, la misma frenada con la palanca que llevó
  el jugador (`con_tu_palanca`).
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from itertools import pairwise

from nexus5.nucleo.horario import DIA_S
from nexus5.nucleo.lectura import Eco, Lectura
from nexus5.nucleo.paso import Memoria, Piezas, Traza, paso, sin_mandar
from nexus5.nucleo.tipos import Modo, Orden
from nexus5.simulador.tren import Fisica, Tren, avanzar

DT_S = 0.1
HUECO_S = 5.0
PARADO_MS, ANDANDO_MS = 0.02, 1.0
EN_MARCHA_MS = 0.3
"""Más despacio no se usa como vía grabada: ahí se abren las puertas y el tren casi no avanza."""
CERCA_M = 200.0
"""Parado más lejos que esto del final del andén no es haber llegado."""
TOLERANCIA = 0.01
RUMBO_M = 2.0
SALTO_M = 500.0
"""Entre dos ciclos, más que esto es que ha saltado el origen de NX/NZ."""
DURACION_MAX_S = 600.0
VENTANA_S = 1.0
"""La deceleración máxima es la media de este rato: un pico de un ciclo no se nota."""


# ---------------------------------------------------------------- lo que pasó


@dataclass(frozen=True, slots=True)
class Punto:
    """Un ciclo, en el sitio del viaje en el que fue."""

    t_s: float
    x_m: float
    """Metros recorridos desde el principio de la sesión."""
    v_ms: float
    palanca: float | None
    limite_ms: float | None


@dataclass(slots=True)
class Intervencion:
    """Desde que V5 habría cogido la palanca hasta que la habría soltado."""

    i: int
    """El ciclo en el que empieza."""
    memoria: Memoria
    """La de justo antes: con ella se sigue la historia de otra manera."""
    motivo: str
    andenes: set[str] = field(default_factory=lambda: set[str]())
    """Por los que frena en algún momento."""
    carteles: list[tuple[float, float]] = field(default_factory=lambda: list[tuple[float, float]]())
    """(metros de viaje, límite) de cada cartel por el que frena en algún momento."""


@dataclass(frozen=True, slots=True)
class ParadaReal:
    nombre: str
    i: int
    fin_m: float
    """Dónde acaba el andén, en metros de viaje."""
    retraso_s: float | None = None
    """Lo que llegó tarde según el horario y el reloj del juego (negativo: antes)."""
    punto_m: float | None = None
    """A cuánto del final del andén tenía que quedar: 5 m, o menos si el tren cabe justo (0004).
    `None` si V5 no tenía punto (no cabe, o no se fía de la distancia)."""


@dataclass(frozen=True, slots=True)
class Bajada:
    """La punta pasa un cartel que baja el límite."""

    i: int
    limite_ms: float


@dataclass(frozen=True, slots=True)
class Viajado:
    lecturas: list[Lectura]
    puntos: list[Punto]
    por_coche: list[tuple[float, ...]]
    intervenciones: list[Intervencion]
    paradas: list[ParadaReal]
    bajadas: list[Bajada]
    pasadas: list[str]
    """Andenes que se dejaron atrás sin parar, mientras eran la parada siguiente."""
    frena_el_tren: set[int] = field(default_factory=lambda: set[int]())
    """Ciclos en los que frenaba el propio tren."""


def repasar(lecturas: Iterable[Lectura], piezas: Piezas) -> Viajado:
    """Repite la sesión sin mandar nada y apunta lo que pasó y cuándo habría entrado V5."""
    r = Viajado([], [], [], [], [], [], [])
    memoria = Memoria.al_empezar(piezas)
    ahora: Intervencion | None = None
    andando = False
    nombre: str | None = None
    x = 0.0
    for lectura in lecturas:
        antes = memoria
        memoria, _, z = paso(memoria, lectura, piezas)
        memoria = sin_mandar(memoria)
        m = z.mundo
        if m.v_ms is None:
            continue
        i = len(r.puntos)
        if r.puntos:
            a = r.puntos[-1]
            dt = z.t_s - a.t_s
            x += (a.v_ms + m.v_ms) / 2 * dt if 0 <= dt <= HUECO_S else 0.0
        r.lecturas.append(lectura)
        r.puntos.append(Punto(z.t_s, x, m.v_ms, m.palanca, m.limite_ms))
        r.por_coche.append(m.situacion.por_coche_pct)
        if m.frena_el_tren:
            r.frena_el_tren.add(i)

        if z.posicion is None:
            ahora = None
        else:
            if ahora is None:
                ahora = Intervencion(i, antes, z.decision.motivo)
                r.intervenciones.append(ahora)
            _apuntar_motivo(ahora, z, x)

        habia = r.puntos[i - 1].limite_ms if i else None
        if habia is not None and m.limite_ms is not None and m.limite_ms < habia - TOLERANCIA:
            r.bajadas.append(Bajada(i, m.limite_ms))

        p = m.situacion.parada
        if m.v_ms > ANDANDO_MS:
            andando = True
        elif m.v_ms < PARADO_MS and andando:
            andando = False
            if p is not None and abs(p.distancia_fin_m) <= CERCA_M:
                hora = m.medidas.valores.get("hora_s")
                tarde = None
                if p.hora_s is not None and hora is not None:
                    tarde = (hora - p.hora_s + DIA_S / 2) % DIA_S - DIA_S / 2
                punto = next(
                    (
                        o.margen_m
                        for q in z.propuestas
                        for o in q.objetivos
                        if o.politica == "anden" and o.clave == p.nombre
                    ),
                    None,
                )
                r.paradas.append(ParadaReal(p.nombre, i, x + p.distancia_fin_m, tarde, punto))
        siguiente = None if p is None else p.nombre
        cambia = nombre is not None and siguiente != nombre
        if cambia and nombre is not None and all(q.nombre != nombre for q in r.paradas):
            r.pasadas.append(nombre)
        nombre = siguiente
    return r


def _apuntar_motivo(ahora: Intervencion, z: Traza, x: float) -> None:
    ganador = z.decision.ganador
    if ganador is None:
        return
    o, p = ganador.objetivo, z.mundo.situacion.parada
    if o.politica == "cartel":
        ahora.carteles.append((x + o.distancia_m, o.v_ms))
    elif o.es_parada and p is not None and o.clave == p.nombre:
        ahora.andenes.add(p.nombre)


# ---------------------------------------------------------------- la vía que se grabó


class ViaGrabada:
    """Lo que leía el tren en cada metro del viaje."""

    def __init__(self, viajado: Viajado) -> None:
        self.i = [k for k, p in enumerate(viajado.puntos) if p.v_ms >= EN_MARCHA_MS]
        self.x = [viajado.puntos[k].x_m for k in self.i]
        self.v = viajado

    def _cerca(self, x_m: float) -> int:
        return min(max(bisect_right(self.x, x_m) - 1, 0), len(self.x) - 1)

    def por_coche(self, x_m: float) -> tuple[float, ...]:
        return self.v.por_coche[self.i[self._cerca(x_m)]]

    def limite(self, x_m: float) -> float | None:
        return self.v.puntos[self.i[self._cerca(x_m)]].limite_ms

    def _rumbo(self, k: int) -> tuple[float, float]:
        """Cuánto cambian NX y NZ por metro de viaje alrededor de ese ciclo."""
        for sentido in (1, -1):
            j = k + sentido
            while 0 <= j < len(self.x):
                metros = self.x[j] - self.x[k]
                if abs(metros) >= RUMBO_M:
                    a, b = (self.v.lecturas[self.i[n]].datos for n in (k, j))
                    dx = (b.get("nx") or 0.0) - (a.get("nx") or 0.0)
                    dz = (b.get("nz") or 0.0) - (a.get("nz") or 0.0)
                    if math.hypot(dx, dz) < SALTO_M:
                        return dx / metros, dz / metros
                    break
                j += sentido
        return 0.0, 0.0

    def leer(self, x_m: float) -> Lectura:
        """El ciclo grabado más cercano por detrás, corrido hasta ese metro."""
        k = self._cerca(x_m)
        lectura, mas = self.v.lecturas[self.i[k]], x_m - self.x[k]
        ux, uz = self._rumbo(k)
        datos = dict(lectura.datos)
        for clave, u in (("nx", ux), ("nz", uz)):
            if (valor := datos.get(clave)) is not None:
                datos[clave] = valor + u * mas

        def queda(d: float | None) -> float | None:
            return None if d is None else d - mas

        return replace(
            lectura,
            datos=datos,
            carteles=tuple(
                replace(c, distancia=queda(c.distancia))
                for c in lectura.carteles
                if c.distancia is None or c.distancia > mas
            ),
            senales=tuple(
                replace(s, distancia=queda(s.distancia))
                for s in lectura.senales
                if s.distancia is None or s.distancia > mas
            ),
        )


# ---------------------------------------------------------------- lo que habría hecho V5


@dataclass(frozen=True, slots=True)
class Frenada:
    """Una llegada, de verdad o calculada."""

    puntos: tuple[Punto, ...]
    modos: frozenset[Modo] = frozenset()

    @property
    def parado(self) -> bool:
        return self.puntos[-1].v_ms < PARADO_MS

    @property
    def final(self) -> Punto:
        return self.puntos[-1]

    @property
    def segundos(self) -> float:
        return self.puntos[-1].t_s - self.puntos[0].t_s

    @property
    def decel_max_ms2(self) -> float:
        maxima, j = 0.0, 0
        for p in self.puntos:
            while p.t_s - self.puntos[j].t_s > VENTANA_S + 1e-6:
                j += 1
            a = self.puntos[j]
            if p.t_s - a.t_s >= VENTANA_S / 2:
                maxima = max(maxima, (a.v_ms - p.v_ms) / (p.t_s - a.t_s))
        return maxima

    def v_en(self, x_m: float) -> float | None:
        """A qué velocidad pasa por ahí; `None` si no llega."""
        return next((p.v_ms for p in self.puntos if p.x_m >= x_m), None)


def _freno_puesto(r: Viajado, i: int, fisica: Fisica) -> float:
    """Lo que frena el tren en ese ciclo, por cómo bajaba la velocidad."""
    b = r.puntos[i]
    if b.palanca is None or (b.palanca - fisica.suelto) * fisica.sentido <= TOLERANCIA:
        return 0.0
    a = next((p for p in reversed(r.puntos[:i]) if b.t_s - p.t_s >= VENTANA_S / 2), b)
    medida = (a.v_ms - b.v_ms) / (b.t_s - a.t_s) if b.t_s > a.t_s else 0.0
    return max(0.0, medida - fisica.resistencia(b.v_ms, r.por_coche[i]))


def con_v5(
    r: Viajado,
    via: ViaGrabada,
    piezas: Piezas,
    fisica: Fisica,
    desde: Intervencion,
    hasta_m: float,
) -> Frenada:
    """El núcleo conduce el tren simulado desde ahí hasta que se para o llega a `hasta_m`. Cuando la
    palanca está libre, el conductor mantiene la velocidad."""
    inicio = r.puntos[desde.i]
    control = piezas.perfil_envio.control
    internos = piezas.perfil_mundo.seguridad
    signo = math.copysign(1.0, r.lecturas[desde.i].datos.get("v") or 1.0)
    palanca: float = fisica.suelto if inicio.palanca is None else inicio.palanca
    tren = Tren(inicio.x_m, inicio.v_ms, palanca, _freno_puesto(r, desde.i, fisica))
    memoria, eco = desde.memoria, Eco()
    cola: list[Orden] = []
    puntos: list[Punto] = [inicio]
    modos: set[Modo] = set()
    seq, t = r.lecturas[desde.i].seq, inicio.t_s
    while tren.v_ms > 0 and tren.x_m < hasta_m and t - inicio.t_s < DURACION_MAX_S:
        if cola:  # la del ciclo anterior: el plugin la aplica en este
            orden = cola.pop()
            eco = Eco(orden.seq, t, tuple(palanca for _ in orden.mandos))
            palanca = dict(orden.mandos)[control]
        pide = max(0.0, (palanca - fisica.suelto) * fisica.sentido)
        grabada = via.leer(tren.x_m)
        lectura = replace(
            grabada,
            seq=seq,
            simt=t,
            datos={**grabada.datos, "v": tren.v_ms * signo},
            mandos={
                **grabada.mandos,
                control: palanca,
                **{s.mando: s.espera(pide) for s in internos},
            },
            eco=eco,
        )
        memoria, orden, z = paso(memoria, lectura, piezas)
        if orden is not None:
            cola.append(orden)
        modos.add(z.decision.modo)
        cuesta = via.por_coche(tren.x_m)
        sigue = z.posicion is None and pide <= TOLERANCIA
        traccion = max(0.0, fisica.resistencia(tren.v_ms, cuesta)) if sigue else 0.0
        tren = avanzar(fisica, tren, palanca if pide > 0 else fisica.suelto, DT_S, cuesta, traccion)
        seq, t = seq + 1, round(t + DT_S, 6)
        puntos.append(Punto(t, tren.x_m, tren.v_ms, palanca, via.limite(tren.x_m)))
    return Frenada(tuple(puntos), frozenset(modos))


def con_tu_palanca(
    r: Viajado, via: ViaGrabada, fisica: Fisica, desde: int, hasta: int
) -> Frenada | None:
    """El tren simulado con lo que hizo la palanca de verdad: mide el error del simulador."""
    inicio = r.puntos[desde]
    if inicio.palanca is None:
        return None
    tren = Tren(inicio.x_m, inicio.v_ms, inicio.palanca)
    puntos = [inicio]
    for a, b in pairwise(r.puntos[desde : hasta + 1]):
        if b.palanca is None or tren.v_ms <= 0:
            break
        tren = avanzar(fisica, tren, b.palanca, b.t_s - a.t_s, via.por_coche(tren.x_m))
        puntos.append(Punto(b.t_s, tren.x_m, tren.v_ms, b.palanca, None))
    t = puntos[-1].t_s
    while tren.v_ms > 0 and t - inicio.t_s < DURACION_MAX_S:
        # El de verdad ya se ha parado: este sigue con la palanca donde quedó.
        tren, t = avanzar(fisica, tren, tren.palanca, DT_S, via.por_coche(tren.x_m)), t + DT_S
        puntos.append(Punto(t, tren.x_m, tren.v_ms, tren.palanca, None))
    return Frenada(tuple(puntos))
