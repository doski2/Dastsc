"""Bucle cerrado: `nucleo.paso` conduce el tren simulado (arquitectura.md § 10).

Cada ciclo: lo que leería el plugin → `paso` → la orden, que el plugin aplica un ciclo después →
física. Un conductor inventado acelera hasta el límite cuando la palanca está libre y suelta el
freno para salir de cada parada. La idea es la de TSW6 V3 (`simulador/bucle.py`).
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from nexus5.nucleo.lectura import Eco, Lectura
from nexus5.nucleo.paso import Memoria, Piezas, Traza, paso
from nexus5.nucleo.tipos import Modo, Orden
from nexus5.simulador.escenario import Escenario
from nexus5.simulador.tren import Fisica, Tren, avanzar

DT_S = 0.1
TRAS_FRENAR_S = 5.0
"""Lo que tarda el conductor en volver a dar tracción."""
CUESTA_ABAJO_MS = 3.0
"""Cuesta abajo, el conductor deja que el tren se acerque solo al límite."""
PARADO_FIN_S = 25.0
FINAL_M = 60.0
"""Los últimos metros antes del final del andén, en los que V5 no debería soltar para volver a
frenar (como en `herramientas.informe`)."""


@dataclass(frozen=True, slots=True)
class LeidoEnLaVia:
    """Lo que el plugin lee por estar en un sitio de verdad: se añade a lo que pone el simulador."""

    datos: Mapping[str, float]
    mandos: Mapping[str, float]


@dataclass(frozen=True, slots=True)
class Muestra:
    t_s: float
    x_m: float
    v_ms: float
    a_ms2: float
    palanca: float
    limite_ms: float
    modo: Modo


@dataclass(frozen=True, slots=True)
class Resultado:
    escenario: str
    muestras: tuple[Muestra, ...]
    paradas: tuple[tuple[str, float | None], ...]
    """(andén, metros respecto al punto, + = pasado). `None`: no paró."""
    rojos: tuple[float, ...]
    """Metros que faltaban hasta cada rojo al pararse; negativo, pasado."""
    carteles: tuple[float, ...]
    """En cada cartel que baja, cuánto se pasaba de su límite (m/s)."""
    ordenes: int
    cambios: int
    """Veces que V5 ha cambiado la palanca de posición."""
    modos: Mapping[str, int]
    avisos: tuple[str, ...]
    refrenadas: tuple[str, ...] = ()
    """Andenes en los que V5 soltó en los últimos metros y volvió a frenar."""

    @property
    def exceso_max_ms(self) -> float:
        return max(m.v_ms - m.limite_ms for m in self.muestras)

    @property
    def decel_max_ms2(self) -> float:
        return max((-m.a_ms2 for m in self.muestras if m.v_ms > 0), default=0.0)


def simular(
    esc: Escenario,
    piezas: Piezas,
    fisica: Fisica,
    margen_parada_m: float,
    semilla: int = 0,
    al_ciclo: Callable[[Traza], None] | None = None,
    en_la_via: Callable[[float, float, float], LeidoEnLaVia] | None = None,
) -> Resultado:
    """`piezas` tiene que llevar el situador de este escenario (`SituadorSim(esc)`).

    `en_la_via(x_m, v_ms, t_s)`: para conducir por una ruta de verdad con `SituadorVia`."""
    azar = random.Random(semilla)
    control = piezas.perfil_envio.control
    internos = [interno for _, interno in piezas.perfil_mundo.seguridad]
    tren = Tren(0.0, esc.v0_ms, fisica.suelto)
    memoria = Memoria.al_empezar(piezas)
    cola: list[tuple[int, Orden]] = []
    eco = Eco()
    muestras: list[Muestra] = []
    modos: Counter[str] = Counter()
    avisos: dict[str, None] = {}
    ordenes = cambios = 0
    puntos = {
        a.nombre: a.fin_m - min(margen_parada_m, (a.largo_m - esc.longitud_m) / 2)
        for a in esc.andenes
    }
    paradas: dict[str, float | None] = {a.nombre: None for a in esc.andenes}
    rojos: list[float] = []
    carteles: list[float] = []
    bajan = [
        (x, y)
        for (_, antes), (x, y) in zip(esc.limites, esc.limites[1:], strict=False)
        if y < antes
    ]
    ultimo_freno = -TRAS_FRENAR_S
    parado_desde: float | None = None
    tocado = llegando = False

    n, t = 0, 0.0
    while t < esc.duracion_max_s and tren.x_m < esc.fin_m:
        # El plugin: aplica la orden que toca y lee.
        palanca = tren.palanca
        if esc.jugador is not None and not tocado and tren.x_m >= esc.jugador[0]:
            palanca, tocado = esc.jugador[1], True
        while cola and cola[0][0] <= n:
            orden = cola.pop(0)[1]
            if orden.seq > eco.seq and t <= orden.caduca_s:
                eco = Eco(orden.seq, t, tuple(palanca for _ in orden.mandos))
                nueva = dict(orden.mandos)[control]
                cambios += abs(nueva - palanca) > 1e-6
                palanca = nueva
        pide = (palanca - fisica.suelto) * fisica.sentido
        tira_solo = esc.frena_el_tren is not None and (
            esc.frena_el_tren[0] <= tren.x_m < esc.frena_el_tren[1]
        )
        pendientes = esc.por_coche_pct(tren.x_m)
        limite = esc.limite(tren.x_m)
        sitio = LeidoEnLaVia({}, {}) if en_la_via is None else en_la_via(tren.x_m, tren.v_ms, t)
        lectura = Lectura(
            sesion="sim",
            gen=1,
            seq=n,
            simt=t,
            datos={
                "v": max(0.0, tren.v_ms + azar.gauss(0, esc.ruido_ms2 * DT_S))
                if esc.ruido_ms2 and tren.v_ms > 0
                else tren.v_ms,
                "acel": tren.acel_ms2,
                "nx": tren.x_m,
                "long": esc.longitud_m,
                "lim_via": limite,
                **({} if esc.hora_inicio_s is None else {"hora": esc.hora_inicio_s + t}),
                **sitio.datos,
            },
            mandos={
                control: palanca,
                **dict.fromkeys(internos, 1.0 if tira_solo else max(pide, 0.0)),
                **sitio.mandos,
            },
            carteles=esc.carteles(tren.x_m),
            senales=esc.leer_senales(tren.x_m, t),
            eco=eco,
        )
        memoria, orden, traza = paso(memoria, lectura, piezas)
        if al_ciclo is not None:
            al_ciclo(traza)
        modos[traza.decision.modo.value] += 1
        avisos.update(dict.fromkeys(traza.avisos))
        if orden is not None:
            ordenes += 1
            cola.append((n + esc.latencia, orden))

        # El conductor.
        parada = traza.mundo.situacion.parada
        parado_desde = None if tren.v_ms > 0 else (t if parado_desde is None else parado_desde)
        if pide > 0:
            ultimo_freno = t
        rojo = traza.mundo.rojo_m
        if parado_desde is not None and traza.posicion is None and rojo is None and pide > 0:
            palanca = fisica.suelto
        ganador = traza.decision.ganador
        if (
            traza.decision.modo is Modo.FRENAR
            and ganador is not None
            and ganador.objetivo.es_parada
        ):
            llegando = True  # ya no se acelera más hasta salir de la parada
        elif tren.v_ms == 0:
            llegando = False
        quiere = palanca == fisica.suelto and t - ultimo_freno >= TRAS_FRENAR_S and not llegando
        rueda = fisica.resistencia(tren.v_ms, pendientes)
        traccion = 0.0
        if quiere and tren.v_ms < limite - (CUESTA_ABAJO_MS if rueda < 0 else 0.0):
            traccion = esc.traccion_ms2 + max(0.0, rueda)
        elif quiere and rueda > 0:
            traccion = rueda

        antes = tren
        efectiva = fisica.suelto + fisica.sentido * 1.0 if tira_solo else palanca
        tren = avanzar(fisica, tren, efectiva, DT_S, pendientes, traccion, esc.factor_real)
        tren = Tren(tren.x_m, tren.v_ms, palanca, tren.freno_ms2, tren.acel_ms2)
        n, t = n + 1, round((n + 1) * DT_S, 6)
        muestras.append(
            Muestra(t, tren.x_m, tren.v_ms, tren.acel_ms2, palanca, limite, traza.decision.modo)
        )
        for x, y in bajan:
            if antes.x_m < x <= tren.x_m:
                carteles.append(tren.v_ms - y)
        if tren.v_ms == 0.0 and antes.v_ms > 0:
            if parada is not None:
                paradas[parada.nombre] = tren.x_m - puntos[parada.nombre]
            if rojo is not None:
                rojos.append(next(s.x_m for s in esc.senales if s.x_m > antes.x_m) - tren.x_m)
        quieto = parado_desde is not None and t - parado_desde > PARADO_FIN_S
        quedan = any(a.fin_m > tren.x_m + 20 for a in esc.andenes)
        if quieto and parada is None and esc.andenes and not quedan:
            break
        if quieto and rojo is not None and t - (parado_desde or t) > 2 * PARADO_FIN_S:
            break

    return Resultado(
        esc.nombre,
        tuple(muestras),
        tuple(paradas.items()),
        tuple(rojos),
        tuple(carteles),
        ordenes - len(cola),
        cambios,
        dict(modos),
        tuple(avisos),
        refrenadas(muestras, esc, fisica),
    )


def refrenadas(muestras: list[Muestra], esc: Escenario, fisica: Fisica) -> tuple[str, ...]:
    """Andenes en los que, ya cerca del final y antes de pararse, el freno pasó de puesto a suelto
    y volvió a ponerse."""
    salida: list[str] = []
    for a in esc.andenes:
        estados: list[bool] = []
        for m in muestras:
            if m.x_m < a.fin_m - FINAL_M:
                continue
            if m.v_ms <= 0 or m.x_m > a.fin_m:
                break
            frena = (m.palanca - fisica.suelto) * fisica.sentido > 1e-6
            if not estados or estados[-1] != frena:
                estados.append(frena)
        tres = zip(estados, estados[1:], estados[2:], strict=False)
        if any(x and not y and z for x, y, z in tres):
            salida.append(a.nombre)
    return tuple(salida)
