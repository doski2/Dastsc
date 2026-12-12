"""Cesión: el jugador toma la palanca y V5 le deja esa frenada (§ 6, 0007 A1).

Se nota de dos formas: la palanca cambia sin orden nuestra, o `orden_antes` no es lo que se leyó en
el ciclo anterior. No cuenta si la palanca va camino de donde la ha mandado V5.

Adaptado de TSW6 V3 (`nucleo/jugador.py`). Cambia cómo se sabe que sigue la misma frenada: por la
clave del objetivo y porque su distancia no da un salto: un andén no se confunde con el siguiente.
También acaba si el tren se para y vuelve a andar; salvo que la tomara ya parado, que es salir.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from nexus5.nucleo.envio import MemoriaEnvio
from nexus5.nucleo.lectura import Eco
from nexus5.nucleo.tipos import MODOS_FRENANDO, Decision, Modo, Objetivo

TOLERANCIA = 0.01
SALTO_M = 20.0
V_PARADO_MS, V_ANDANDO_MS = 0.1, 0.5


@dataclass(frozen=True, slots=True)
class MemoriaCesion:
    palanca: float | None = None
    """La leída en el ciclo anterior."""
    eco_seq: int = -1
    cedida: bool = False
    objetivo: Objetivo | None = None
    """El que ganaba cuando el jugador tomó la palanca."""
    en_marcha: bool = False
    """La tomó con el tren andando."""
    paro: bool = False
    """Desde entonces el tren se ha parado: si vuelve a andar, esa frenada ya acabó."""


def movida(palanca: float | None, eco: Eco, envio: MemoriaEnvio, memoria: MemoriaCesion) -> bool:
    """¿Ha movido otro la palanca que llevaba V5?"""
    pedida, previa = envio.posicion, memoria.palanca
    if pedida is None or previa is None:
        return False
    recien = eco.seq == envio.seq and eco.seq != memoria.eco_seq
    ahora = eco.antes[-1] if recien and eco.antes else palanca
    if ahora is None or abs(ahora - previa) <= TOLERANCIA:
        return False
    mueve, falta = ahora - previa, pedida - previa
    va_hacia_lo_pedido = mueve * falta > 0 and abs(mueve) <= abs(falta) + TOLERANCIA
    return not va_hacia_lo_pedido


def _sigue(decision: Decision, objetivo: Objetivo | None) -> Objetivo | None:
    """El mismo objetivo en este ciclo, si todavía pide algo."""
    if objetivo is None:
        return None
    for e in decision.evaluados:
        o = e.objetivo
        mismo = (o.politica, o.clave) == (objetivo.politica, objetivo.clave)
        if mismo and o.distancia_m <= objetivo.distancia_m + SALTO_M:
            return o if e.a_plan_ms2 > 0 or o.es_parada else None
    return None


def ceder(
    decision: Decision,
    v_ms: float | None,
    palanca: float | None,
    eco: Eco,
    envio: MemoriaEnvio,
    memoria: MemoriaCesion,
) -> tuple[Decision, MemoriaCesion, str]:
    """La decisión (`ceder` si la palanca es del jugador), la memoria y un texto si algo cambia."""
    nueva = replace(memoria, palanca=palanca, eco_seq=eco.seq)
    texto, v = "", v_ms or 0.0
    if memoria.cedida:
        sigue = _sigue(decision, memoria.objetivo)
        if memoria.paro and v > V_ANDANDO_MS:
            sigue = None
        if sigue is None:
            return decision, MemoriaCesion(palanca, eco.seq), "V5 vuelve a mandar"
        paro = memoria.paro or (memoria.en_marcha and v < V_PARADO_MS)
        nueva = replace(nueva, objetivo=sigue, paro=paro)
    elif movida(palanca, eco, envio, memoria):
        # Si V5 ya estaba soltando no hay frenada que ceder: se le deja la palanca y ya está.
        frenaba = decision.modo in MODOS_FRENANDO and decision.ganador is not None
        objetivo = decision.ganador.objetivo if frenaba and decision.ganador else None
        nueva = replace(
            nueva, cedida=frenaba, objetivo=objetivo, en_marcha=v >= V_PARADO_MS, paro=False
        )
        texto = "el jugador toma la palanca"
    else:
        return decision, nueva, ""
    motivo = "lleva la palanca el jugador"
    if nueva.objetivo is not None:
        motivo += f" ({nueva.objetivo.motivo})"
    return Decision(Modo.CEDER, None, motivo, decision.evaluados), nueva, texto
