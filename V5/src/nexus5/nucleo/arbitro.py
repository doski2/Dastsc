"""Árbitro: elige entre los objetivos con una sola regla, la deceleración necesaria (§ 5).

    a_nec = (v'² − v_obj²) / (2 · (d − margen − recorrido))

`v'` y `recorrido` descuentan el retardo del freno. Gana el objetivo que más pide; como se recalcula
en cada ciclo, el relevo entre cartel, señal y andén sale solo.

Adaptado de TSW6 V3 (`nucleo/arbitro.py`). De allí viene «no soltar cerca del punto». Cambia que la
familia de mando dice qué puede hacer el freno ahora, con la pendiente ya contada, y que pasar de
la frenada normal (`apurar`) es distinto de no llegar.

Función pura: la histéresis va en `MemoriaArbitro` y vuelve con la decisión.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from nexus5.nucleo.tipos import Capacidad, Decision, Evaluado, Modo, Objetivo, Propuesta

V_PARADO_MS = 0.1
V_ARRASTRE_MS = 2.0
"""Por debajo, no llegar es comerse unos centímetros del margen, no un fallo de planificación."""
V_FINAL_MS = 4.0
"""Por debajo, para parar se mira dónde dejaría el tren el freno más suave."""
CORTO_SIGUE_M, CORTO_EMPIEZA_M = 2.0, 0.3
"""Lo que puede quedarse corto el tren: frenando, sin que merezca la pena soltar; y sin frenar, para
empezar."""
D_MIN_M = 1.0
"""Suelo de la distancia útil mientras no se ha llegado: ir 0,01 m/s de más no es un infinito."""
FACTOR_SOLTAR = 0.5
"""Se suelta cuando basta con esta parte de lo menos que frena el freno."""
FACTOR_HEREDAR = 0.75
"""Si ya se frena por otra cosa, un objetivo nuevo toma el relevo cuando pide esta parte de lo que
hace falta para empezar. Con menos, se suelta: en el juego, pasarse 0,5 mph del límite acabó en una
frenada suave para un andén que estaba a 870 m (sesión 33)."""
FACTOR_CONFORT = 0.95
"""Se empieza, como tarde, cuando hace falta esta parte de la frenada normal."""
FACTOR_VOLVER = 0.9
"""De `apurar` se vuelve cuando el límite real pide menos de esta parte de la frenada normal."""
TOLERANCIA = 1.02


@dataclass(frozen=True, slots=True)
class PerfilArbitro:
    a_inicio_ms2: float
    """Se empieza a frenar cuando hace falta esto."""


@dataclass(frozen=True, slots=True)
class MemoriaArbitro:
    frenando: bool = False
    apurando: bool = False
    activos: frozenset[tuple[str, str]] = frozenset()
    """(política, clave) de los objetivos por los que se está frenando."""


def necesaria(
    v_ms: float, v_obj_ms: float, distancia_m: float, margen_m: float, cap: Capacidad
) -> float:
    """Deceleración para llegar a `v_obj_ms` `margen_m` antes del punto; `inf` si ya se pasó."""
    if v_ms <= v_obj_ms:
        return 0.0
    if distancia_m <= 0:
        return math.inf
    a, t = max(0.0, cap.a_ahora_ms2), cap.retardo_s
    v_tras = v_ms - a * t
    if v_tras <= v_obj_ms:  # con lo que ya frena llega antes de que cambie nada
        v_tras, recorrido = v_ms, 0.0
    else:
        recorrido = (v_ms + v_tras) / 2 * t
    util = max(distancia_m - margen_m - recorrido, D_MIN_M)
    return (v_tras**2 - v_obj_ms**2) / (2 * util)


def evaluar(v_ms: float, o: Objetivo, cap: Capacidad) -> Evaluado:
    if o.a_ms2 is not None:
        return Evaluado(o, o.a_ms2, 0.0)
    return Evaluado(
        o,
        necesaria(v_ms, o.v_ms, o.distancia_m, o.margen_m, cap),
        necesaria(v_ms, o.v_ms + o.holgura_ms, o.distancia_m, 0.0, cap),
    )


def _clave(e: Evaluado) -> tuple[str, str]:
    return e.objetivo.politica, e.objetivo.clave


def _final(
    v_ms: float, evaluados: Sequence[Evaluado], cap: Capacidad, frenando: bool
) -> Evaluado | None:
    """La parada a la que ya se llega con el freno más suave.

    A paso de hombre la deceleración necesaria engaña: cambia mucho en un metro. Soltar por ella a
    1 m/s dejaba llegar al punto en marcha (TSW6 V3), y cuesta arriba el tren se paraba solo.
    """
    if v_ms >= V_FINAL_MS or cap.a_minima_ms2 <= 0:
        return None
    v_tras = max(0.0, v_ms - max(0.0, cap.a_ahora_ms2) * cap.retardo_s)
    para_en = (v_ms + v_tras) / 2 * cap.retardo_s + v_tras**2 / (2 * cap.a_minima_ms2)
    corto = CORTO_SIGUE_M if frenando else CORTO_EMPIEZA_M
    for e in evaluados:
        o = e.objetivo
        if o.es_parada and o.distancia_m - o.margen_m - para_en <= corto:
            return e
    return None


def decidir(
    v_ms: float | None,
    propuestas: Sequence[Propuesta],
    cap: Capacidad,
    perfil: PerfilArbitro,
    memoria: MemoriaArbitro,
    frena_el_tren: Sequence[str] = (),
    palanca_leida: bool = True,
) -> tuple[Decision, MemoriaArbitro]:
    """La decisión de este ciclo y la memoria para el siguiente."""
    if v_ms is None:
        return Decision(Modo.SIN_DATOS, None, "falta la velocidad"), memoria
    if not palanca_leida:
        return Decision(Modo.SIN_DATOS, None, "no se lee la palanca de freno"), memoria
    evaluados = tuple(
        sorted(
            (
                evaluar(v_ms, o, cap)
                for p in propuestas
                for o in p.objetivos
                if memoria.frenando or not o.mantener
            ),
            key=lambda e: e.a_plan_ms2,
            reverse=True,
        )
    )
    if frena_el_tren:
        motivo = f"frena {', '.join(frena_el_tren)}"
        return Decision(Modo.CEDER, None, motivo, evaluados), MemoriaArbitro()
    if not evaluados:
        return Decision(Modo.LIBRE, 0.0, "nada por delante"), MemoriaArbitro()

    confort = cap.a_confort_ms2
    inicio = min(perfil.a_inicio_ms2, FACTOR_CONFORT * confort)
    entra = inicio * (FACTOR_HEREDAR if memoria.frenando else 1.0)
    activos = [e for e in evaluados if _clave(e) in memoria.activos or e.a_plan_ms2 >= entra]

    def frenar(modo: Modo, a: float, motivo: str, por: Evaluado) -> tuple[Decision, MemoriaArbitro]:
        apura = modo in (Modo.APURAR, Modo.NO_LLEGA)
        orden = (por, *(e for e in evaluados if e is not por))
        claves = frozenset(_clave(e) for e in (por, *activos))
        return Decision(modo, a, motivo, orden), MemoriaArbitro(True, apura, claves)

    ganador = activos[0] if activos else evaluados[0]
    a, quien = ganador.a_plan_ms2, ganador.objetivo.motivo
    if v_ms < V_PARADO_MS:
        parada = next((e for e in evaluados if e.objetivo.es_parada), None)
        if memoria.frenando and parada is not None:
            return frenar(Modo.PARADO, 0.0, parada.objetivo.motivo, parada)
        return Decision(Modo.LIBRE, 0.0, "parado", evaluados), MemoriaArbitro()

    peor = max(evaluados, key=lambda e: e.a_limite_ms2)
    if v_ms > V_ARRASTRE_MS:
        pide = f"{peor.objetivo.motivo}: "
        hace_falta = peor.a_limite_ms2
        pide += (
            f"hacen falta {hace_falta:.2f} m/s²" if math.isfinite(hace_falta) else "ya no hay sitio"
        )
        if peor.a_limite_ms2 > cap.a_max_ms2 * TOLERANCIA:
            return frenar(Modo.NO_LLEGA, cap.a_max_ms2, f"no llega a {pide}", peor)
        if peor.a_limite_ms2 > confort * (FACTOR_VOLVER if memoria.apurando else TOLERANCIA):
            return frenar(Modo.APURAR, max(peor.a_limite_ms2, confort), pide, peor)

    suelta = min(FACTOR_SOLTAR * max(cap.a_minima_ms2, 0.0), inicio)
    umbral = suelta if memoria.frenando else inicio
    if cap.frena_otro and a <= cap.a_ahora_ms2 * TOLERANCIA:
        return Decision(Modo.LIBRE, 0.0, f"{quien}: ya frena el jugador", evaluados), memoria
    if (e := _final(v_ms, evaluados, cap, memoria.frenando)) is not None:
        pedida = min(max(e.a_plan_ms2, cap.a_minima_ms2), confort)
        return frenar(Modo.FRENAR, pedida, f"{e.objetivo.motivo}: hasta parar", e)
    if activos and a > 0 and a >= umbral:
        return frenar(Modo.FRENAR, min(a, confort), quien, ganador)
    # Pasarse del límite no espera al umbral, aunque otro objetivo más lejano pida algo más.
    if (directo := next((e for e in evaluados if e.objetivo.a_ms2 is not None), None)) is not None:
        pedida = min(directo.a_plan_ms2, confort)
        return frenar(Modo.FRENAR, pedida, directo.objetivo.motivo, directo)
    return Decision(Modo.LIBRE, 0.0, quien if a > 0 else "todo en orden", evaluados), (
        MemoriaArbitro()
    )
