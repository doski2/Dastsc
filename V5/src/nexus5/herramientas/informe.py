"""Informe de una sesión: cómo paraste tú y cómo habría parado V5 (Fase 4, paso 2).

    python -m nexus5.herramientas.informe                          # la última sesión
    python -m nexus5.herramientas.informe datos/sesiones/<sesión>  # esa

Se guarda en `informe.md`, en la carpeta de la sesión. Tiene dos partes:

- **Lo que pasó:** se repite la sesión por el núcleo, sin mandar, y se miden las paradas, los
  carteles que bajan el límite y los ratos por encima de él.
- **Lo que habría hecho V5:** desde el momento en que habría tomado la palanca, el tren es el del
  simulador y lo conduce el núcleo. La vía, las cuestas, los límites y las señales son los que se
  grabaron en cada metro.

Lo segundo es un cálculo. Para saber cuánto fiarse, cada parada se repite también con la palanca que
llevaste tú: lo que se separe de donde paraste es el error del tren simulado. Las señales se ven
como estaban cuando pasaste tú, y no antes. La configuración es la de ahora, no la de aquel día.

También dice cuánto frenó de verdad cada posición de la palanca, frente a `fisica.json`, y, si el
freno lo llevaba V5, cómo lo usó.
"""

from __future__ import annotations

import argparse
import json
import math
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise
from pathlib import Path
from typing import Any

from nexus5.adaptadores.ficheros.sesion import SESION, leer_tecnico
from nexus5.adaptadores.juego import rutas
from nexus5.adaptadores.juego.contrato import TextoInvalido, leer_ciclo
from nexus5.adaptadores.juego.reconocer import Huella
from nexus5.agente.preparar import por_carpeta
from nexus5.config.carga import cargar
from nexus5.montaje import montar, situador_via
from nexus5.nucleo.arbitro import FINAL_DESDE_M
from nexus5.nucleo.envio import EstadoEnvio
from nexus5.nucleo.horario import DIA_S
from nexus5.nucleo.lectura import Eco, Lectura
from nexus5.nucleo.paso import Memoria, Piezas, Traza, paso, sin_mandar
from nexus5.nucleo.tipos import Modo, Orden
from nexus5.simulador.tren import Fisica, Tren, avanzar

MPH = 0.44704
INFORME = "informe.md"
DT_S = 0.1
HUECO_S = 5.0
PARADO_MS, ANDANDO_MS = 0.02, 1.0
EN_MARCHA_MS = 0.3
"""Más despacio no se usa como vía grabada: ahí se abren las puertas y el tren casi no avanza."""
CERCA_M = 200.0
"""Parado más lejos que esto del final del andén no es haber llegado."""
CARTEL_M = 40.0
"""Un objetivo de cartel y un límite que baja a menos de esto son el mismo."""
TOLERANCIA = 0.01
RUMBO_M = 2.0
SALTO_M = 500.0
"""Entre dos ciclos, más que esto es que ha saltado el origen de NX/NZ."""
DURACION_MAX_S = 600.0
REPOSO_S = 4.0
"""Con la palanca quieta, lo que se espera antes de medir cuánto frena."""
TRAMO_MIN_S = 2.0
V_MEDIR_MS = 2.0
FINAL_M = FINAL_DESDE_M
"""Los últimos metros antes del andén: ahí V5 suelta una vez, si acaso, y frena hasta parar. Un
freno que puso ahí no debería soltarlo (sesión 40: en el juego soltó entre 73 y 99 m)."""
DE_MAS_M = 60.0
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
                r.paradas.append(ParadaReal(p.nombre, i, x + p.distancia_fin_m, tarde))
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
    internos = [interno for _, interno in piezas.perfil_mundo.seguridad]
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
            mandos={**grabada.mandos, control: palanca, **dict.fromkeys(internos, pide)},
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


# ---------------------------------------------------------------- el informe


@dataclass(frozen=True, slots=True)
class Llegada:
    parada: ParadaReal
    tuya: Frenada | None
    """Desde la última vez que se dio tracción y se puso el freno."""
    v5: Frenada | None
    """`None` si V5 no habría hecho nada."""
    motivo: str
    error_simulador_m: float | None
    """Cuánto más allá que el de verdad para el simulado, con la misma palanca."""


@dataclass(frozen=True, slots=True)
class Paso:
    """Un cartel que baja el límite."""

    x_m: float
    limite_ms: float
    v_ms: float
    v5_ms: float | None


@dataclass(frozen=True, slots=True)
class Analisis:
    llegadas: tuple[Llegada, ...]
    pasos: tuple[Paso, ...]
    pasadas: tuple[str, ...]
    exceso_s: float
    """Rato a más de 1 mph por encima del límite."""
    exceso_max_ms: float
    metros: float
    segundos: float
    posiciones: tuple[Medida, ...] = ()


@dataclass(frozen=True, slots=True)
class Medida:
    """Lo que frenó una posición de la palanca, sin contar el rodar ni la cuesta."""

    palanca: float
    segundos: float
    real_ms2: float
    fisica_ms2: float
    """Lo que dice `fisica.json` a esas mismas velocidades."""


def medir_freno(r: Viajado, fisica: Fisica) -> tuple[Medida, ...]:
    """De los ratos con la palanca quieta y el tren andando, de menos a más freno."""
    sumas: defaultdict[float, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])

    def tramo(desde: int, hasta: int) -> None:
        palanca = r.puntos[desde].palanca
        if palanca is None or (palanca - fisica.suelto) * fisica.sentido <= TOLERANCIA:
            return
        empieza = r.puntos[desde].t_s + REPOSO_S
        ks = [k for k in range(desde, hasta) if r.puntos[k].t_s >= empieza]
        ks = [k for k in ks if r.puntos[k].v_ms >= V_MEDIR_MS]
        if not ks or (dura := r.puntos[ks[-1]].t_s - r.puntos[ks[0]].t_s) < TRAMO_MIN_S:
            return
        vs = [r.puntos[k].v_ms for k in ks]
        libre = sum(
            fisica.resistencia(v, r.por_coche[k]) for v, k in zip(vs, ks, strict=True)
        ) / len(ks)
        suma = sumas[round(palanca, 2)]
        suma[0] += dura
        suma[1] += vs[0] - vs[-1] - libre * dura
        suma[2] += sum(fisica.freno(palanca, v) for v in vs) / len(vs) * dura

    desde = 0
    for k, p in enumerate(r.puntos):
        a, b = r.puntos[desde], r.puntos[max(k - 1, 0)]
        quieta = (
            k not in r.frena_el_tren
            and p.palanca is not None
            and a.palanca is not None
            and abs(p.palanca - a.palanca) <= TOLERANCIA
            and 0 <= p.t_s - b.t_s <= VENTANA_S
        )
        if not quieta:
            tramo(desde, k)
            desde = k
    tramo(desde, len(r.puntos))
    medidas = [Medida(x, s, v / s, f / s) for x, (s, v, f) in sumas.items()]
    return tuple(sorted(medidas, key=lambda m: (m.palanca - fisica.suelto) * fisica.sentido))


@dataclass(frozen=True, slots=True)
class Uso:
    """Cómo llevó V5 el freno, según lo que apuntó el agente."""

    ordenes: int
    cesiones: tuple[str, ...]
    """Qué venía cuando el jugador le tomó la palanca."""
    frena_el_tren: int
    sueltas: tuple[str, ...]
    """Andenes en los que soltó en los últimos metros un freno que había puesto ahí."""
    perdidas: int
    """Veces que la palanca no le respondió."""


def usar_freno(apuntes: Iterable[Mapping[str, Any]], suelto: float) -> Uso:
    """De los apuntes del técnico, solo los ciclos en los que V5 tenía permiso para mandar."""
    ordenes = tren = perdidas = 0
    cesiones, sueltas = list[str](), list[str]()
    frenaba_cerca: set[str] = set()
    antes: tuple[bool, bool, bool] = (False, False, False)
    for x in apuntes:
        v5: Mapping[str, Any] | None = x.get("v5")
        if v5 is None or not x.get("manda"):
            continue
        motivo = str(v5.get("motivo", ""))
        cede = v5.get("modo") == Modo.CEDER.value
        ahora = (
            cede and motivo.startswith("lleva la palanca"),
            cede and motivo.startswith("frena ") and (v5.get("v_mph") or 0) > 1,
            x.get("envio") == EstadoEnvio.PERDIDA.value,
        )
        empieza = [b and not a for a, b in zip(antes, ahora, strict=True)]
        parada, falta = v5.get("parada"), v5.get("a_fin_anden_m")
        if empieza[0]:
            donde = "" if parada is None or falta is None else f", a {falta:.0f} m de {parada}"
            cesiones.append(f"a {v5.get('v_mph') or 0:.0f} mph{donde}")
        tren, perdidas, antes = tren + empieza[1], perdidas + empieza[2], ahora
        if (orden := x.get("orden")) is None:
            continue
        ordenes += 1
        valor = orden[-1][1]
        cerca = parada is not None and falta is not None and 0 <= falta <= FINAL_M
        if not cerca:
            continue
        if abs(valor - suelto) > TOLERANCIA:
            frenaba_cerca.add(str(parada))
        elif str(parada) in frenaba_cerca and (v5.get("v_mph") or 0) > 0:
            sueltas.append(str(parada))
    return Uso(ordenes, tuple(cesiones), tren, tuple(sueltas), perdidas)


def _escribir_uso(u: Uso) -> list[str]:
    def veces(n: int) -> str:
        return "1 vez" if n == 1 else f"{n} veces"

    lineas = ["", "## Cómo llevó V5 el freno", "", f"- Movió la palanca {veces(u.ordenes)}."]
    if u.cesiones:
        lineas.append(f"- Se la tomaste {veces(len(u.cesiones))}: {' · '.join(u.cesiones)}.")
    if u.frena_el_tren:
        lineas.append(f"- El propio tren frenó {veces(u.frena_el_tren)} (AWS u hombre muerto).")
    if u.perdidas:
        lineas.append(f"- **La palanca no le respondió {veces(u.perdidas)}.**")
    if u.sueltas:
        donde = ", ".join(dict.fromkeys(u.sueltas))
        lineas.append(
            f"- **Soltó y volvió a frenar a menos de {FINAL_M:.0f} m del andén:** {donde}."
        )
    else:
        lineas.append(
            f"- No soltó y volvió a frenar en los últimos {FINAL_M:.0f} m de ninguna parada."
        )
    return lineas


def _escribir_posiciones(posiciones: Sequence[Medida]) -> list[str]:
    if not posiciones:
        return []
    return [
        "",
        "## Cuánto frena cada posición",
        "",
        "Con la palanca quieta y descontando el rodar y la cuesta.",
        "",
        "| Palanca | Medido | `fisica.json` | Segundos |",
        "|---|---|---|---|",
        *(
            f"| {_n(m.palanca, 2)} | {_n(m.real_ms2, 2)} m/s² | {_n(m.fisica_ms2, 2)} m/s² "
            f"| {_n(m.segundos, 0)} |"
            for m in posiciones
        ),
    ]


def _tu_frenada(r: Viajado, hasta: int, principio: int, fisica: Fisica) -> int | None:
    """Dónde empieza el freno con el que se paró: después de la última tracción."""
    desde: int | None = None
    for i in range(hasta, principio, -1):
        palanca = r.puntos[i].palanca
        if palanca is None:
            break
        pide = (palanca - fisica.suelto) * fisica.sentido
        if pide < -TOLERANCIA:
            break
        if pide > TOLERANCIA:
            desde = i
    return desde


def analizar(lecturas: Iterable[Lectura], piezas: Piezas, fisica: Fisica) -> Analisis:
    r = repasar(lecturas, piezas)
    via = ViaGrabada(r)
    llegadas: list[Llegada] = []
    principio = 0
    for parada in r.paradas:
        tuya = v5 = None
        error: float | None = None
        motivo = ""
        desde = _tu_frenada(r, parada.i, principio, fisica)
        if desde is not None:
            tuya = Frenada(tuple(r.puntos[desde : parada.i + 1]))
            repetida = con_tu_palanca(r, via, fisica, desde, parada.i)
            if repetida is not None and repetida.parado:
                error = repetida.final.x_m - r.puntos[parada.i].x_m
        for n in r.intervenciones:
            if principio <= n.i <= parada.i and parada.nombre in n.andenes:
                v5 = con_v5(r, via, piezas, fisica, n, parada.fin_m + DE_MAS_M)
                motivo = n.motivo
                break
        llegadas.append(Llegada(parada, tuya, v5, motivo, error))
        principio = parada.i

    pasos: list[Paso] = []
    for b in r.bajadas:
        p = r.puntos[b.i]
        suya = next(
            (
                n
                for n in r.intervenciones
                if n.i < b.i
                and any(
                    abs(x - p.x_m) < CARTEL_M and abs(v - b.limite_ms) < TOLERANCIA
                    for x, v in n.carteles
                )
            ),
            None,
        )
        v5_ms = None
        if suya is not None:
            v5_ms = con_v5(r, via, piezas, fisica, suya, p.x_m + 1.0).v_en(p.x_m)
        pasos.append(Paso(p.x_m, b.limite_ms, p.v_ms, v5_ms))

    exceso_s = exceso = 0.0
    for a, b in pairwise(r.puntos):
        if b.limite_ms is not None:
            exceso = max(exceso, b.v_ms - b.limite_ms)
            if b.v_ms - b.limite_ms > MPH and 0 <= b.t_s - a.t_s <= HUECO_S:
                exceso_s += b.t_s - a.t_s
    metros = r.puntos[-1].x_m if r.puntos else 0.0
    segundos = r.puntos[-1].t_s - r.puntos[0].t_s if r.puntos else 0.0
    return Analisis(
        tuple(llegadas),
        tuple(pasos),
        tuple(r.pasadas),
        exceso_s,
        exceso,
        metros,
        segundos,
        medir_freno(r, fisica),
    )


def _n(x: float, cifras: int = 1) -> str:
    """Con coma, como se escribe en español."""
    return f"{x:.{cifras}f}".replace(".", ",")


def _fila(nombre: str, quien: str, f: Frenada, fin_m: float) -> str:
    a = f.puntos[0]
    if f.parado:
        donde = f"{_n(fin_m - f.final.x_m)} m"
    else:
        donde = f"no para (pasa a {_n(f.final.v_ms / MPH, 0)} mph)"
    return (
        f"| {nombre} | {quien} | {_n(fin_m - a.x_m, 0)} m, a {_n(a.v_ms / MPH, 0)} mph | {donde} "
        f"| {_n(f.decel_max_ms2, 2)} m/s² | {_n(f.segundos, 0)} s |"
    )


def escribir(a: Analisis, titulo: str, uso: Uso | None = None) -> str:
    """El informe en Markdown. Con `uso`, el freno lo llevaba V5, así que lo real no es «tú»."""
    real, calculado = ("Tú", "V5") if uso is None else ("En el juego", "Simulador")
    lineas = [
        f"# {titulo}",
        "",
        f"{_n(a.metros / 1000)} km en {_n(a.segundos / 60, 0)} minutos, {len(a.llegadas)} "
        f"{'parada' if len(a.llegadas) == 1 else 'paradas'}.",
        "",
        "## Paradas",
        "",
    ]
    if a.llegadas:
        lineas += [
            f"Las filas «{calculado}» son un cálculo con el tren simulado. La distancia es "
            "de la punta del tren al final del andén.",
            "",
            "| Andén | Quién | Empieza a frenar | Para a | Freno máximo | Dura |",
            "|---|---|---|---|---|---|",
        ]
    for x in a.llegadas:
        fin, nombre = x.parada.fin_m, x.parada.nombre
        if (r := x.parada.retraso_s) is not None:
            r = round(r)
            nombre += f" ({r} s tarde)" if r > 0 else f" ({-r} s antes)" if r < 0 else " (en hora)"
        if x.tuya is not None:
            lineas.append(_fila(nombre, real, x.tuya, fin))
        else:
            lineas.append(f"| {nombre} | {real} | sin datos del freno | | | |")
        if x.v5 is not None:
            lineas.append(_fila("", calculado, x.v5, fin))
        else:
            lineas.append(f"| | {calculado} | no habría hecho falta | | | |")
    notas: list[str] = []
    for x in a.llegadas:
        if x.v5 is not None and Modo.NO_LLEGA in x.v5.modos:
            notas.append(f"- **{x.parada.nombre}:** V5 avisaría de que no llega.")
        elif x.v5 is not None and Modo.APURAR in x.v5.modos:
            notas.append(f"- {x.parada.nombre}: V5 tendría que frenar más de lo normal.")
        if x.motivo and x.parada.nombre not in x.motivo:
            notas.append(f"- {x.parada.nombre}: V5 ya venía frenando por otra cosa ({x.motivo}).")
    errores = [
        f"{'+' if x.error_simulador_m >= 0 else '−'}{_n(abs(x.error_simulador_m))} m en "
        f"{_n(x.tuya.final.x_m - x.tuya.puntos[0].x_m, 0)}"
        for x in a.llegadas
        if x.error_simulador_m is not None and x.tuya is not None
    ]
    if errores:
        notas.append(
            "- Error del tren simulado, repitiendo las frenadas con la misma palanca (+ = para más "
            f"allá que el de verdad): {' · '.join(errores)}. En las largas se acumula."
        )
    notas += [f"- {n}: se dejó atrás sin parar." for n in a.pasadas]
    if notas:
        lineas += ["", *notas]
    lineas += ["", "## Límites", ""]
    if a.pasos:
        lineas += [
            "Velocidad al pasar cada cartel que baja el límite. «—»: V5 no habría hecho nada.",
            "",
            f"| Kilómetro | Límite nuevo | {real} | {calculado} |",
            "|---|---|---|---|",
        ]
        for p in a.pasos:
            v5 = "—" if p.v5_ms is None else f"{_n(p.v5_ms / MPH)} mph"
            lineas.append(
                f"| {_n(p.x_m / 1000)} | {_n(p.limite_ms / MPH, 0)} mph | {_n(p.v_ms / MPH)} mph "
                f"| {v5} |"
            )
        lineas.append("")
    if a.exceso_s > 0:
        lineas.append(
            f"Más de 1 mph por encima del límite durante {_n(a.exceso_s, 0)} s; lo máximo, "
            f"{_n(a.exceso_max_ms / MPH)} mph."
        )
    else:
        lineas.append("Nunca se pasó del límite en más de 1 mph.")
    if uso is not None:
        lineas += _escribir_uso(uso)
    lineas += _escribir_posiciones(a.posiciones)
    return "\n".join(lineas) + "\n"


def lecturas_de(carpeta: Path) -> list[Lectura]:
    """Los ciclos con la configuración ya aceptada: antes no hay palanca."""
    salida: list[Lectura] = []
    for apunte in leer_tecnico(carpeta):
        try:
            lectura = leer_ciclo(str(apunte["linea"]))
        except TextoInvalido:
            continue
        if lectura.gen > 0:
            salida.append(lectura)
    return salida


def informe_de(carpeta: Path) -> str:
    """Lee la sesión y la ruta del juego. `ValueError` si no se puede."""
    datos: dict[str, Any] = json.loads((carpeta / SESION).read_text("utf-8"))
    if "tren" not in datos or "escenario" not in datos:
        raise ValueError(f"{carpeta.name}: en esta sesión no se supo qué tren o escenario era")
    lecturas = lecturas_de(carpeta)
    largo = next((x for s in lecturas if (x := s.datos.get("long")) is not None), None)
    if largo is None:
        raise ValueError(f"{carpeta.name}: no hay ciclos que sirvan")
    ruta = rutas.railworks() / "Content" / "Routes" / datos["ruta"]
    viaje = por_carpeta(ruta / "Scenarios" / datos["escenario"])(Huella(math.nan, ""))
    cargado = cargar(datos["tren"], datos["ruta"], {"longitud_m": largo})
    piezas = montar(cargado, situador_via(cargado, viaje.red, viaje.etapas))
    fisica = Fisica.de_config(cargado.config)
    analisis = analizar(lecturas, piezas, fisica)
    uso = None
    titulo = f"{datos['servicio']}, {datos['empezada'].replace('T', ' ')}"
    if datos.get("modo") == "mandar":
        uso = usar_freno(leer_tecnico(carpeta), fisica.suelto)
        titulo += " (V5 llevaba el freno)"
    return escribir(analisis, titulo, uso)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("sesiones", nargs="*", type=Path, help="carpetas; sin ninguna, la última")
    args = p.parse_args(argv)
    carpetas: list[Path] = args.sesiones
    if not carpetas:
        carpetas = sorted((rutas.datos() / "sesiones").glob(f"*/{SESION}"))[-1:]
        carpetas = [c.parent for c in carpetas]
    if not carpetas:
        p.error("no hay ninguna sesión guardada")
    for carpeta in carpetas:
        try:
            texto = informe_de(carpeta)
        except ValueError as e:
            print(e)
            return 1
        (carpeta / INFORME).write_text(texto, encoding="utf-8", newline="\n")
        print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
