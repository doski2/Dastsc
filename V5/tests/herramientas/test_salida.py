"""Qué sesiones cuentan para cerrar la Fase 4 (A.3)."""

from __future__ import annotations

from typing import Any

from nexus5.herramientas.repaso import ParadaReal, Punto, Viajado
from nexus5.herramientas.salida import Nota, del_jugador, puntuar, texto


def viaje(*finales: tuple[str, float, float | None], limite: float = 20.0) -> Viajado:
    """Cada parada: (andén, a cuántos metros del final, su punto)."""
    puntos: list[Punto] = []
    paradas: list[ParadaReal] = []
    for nombre, queda, punto in finales:
        base = 1000.0 * len(paradas)
        for k in range(21):
            v = 10.0 - k / 2
            puntos.append(Punto(float(len(puntos)), base + k * 5, v, -0.25, limite))
        fin = puntos[-1].x_m + queda
        paradas.append(ParadaReal(nombre, len(puntos) - 1, fin, None, punto))
    return Viajado([], puntos, [], [], paradas, [], [])


def nota(
    *finales: tuple[str, float, float | None], perdidas: int = 0, limite: float = 20.0
) -> Nota:
    n = puntuar("s", "2P11", viaje(*finales, limite=limite), perdidas)
    assert n is not None
    return n


def test_cumple_y_no_cumple() -> None:
    assert nota(("A", 5.5, 5.0), ("B", 3.2, 5.0)).fallos() == []
    assert nota(("A", 5.5, 5.0), ("B", 0.1, 5.0)).fallos() == ["paradas 1 de 2"]
    assert nota(("A", 5.0, 5.0), limite=9.0).fallos() == ["2.2 mph de más"]
    assert nota(("A", 5.0, 5.0), perdidas=2).fallos() == ["la palanca no respondió 2 veces"]


def test_sin_punto_o_del_jugador_no_cuenta() -> None:
    assert puntuar("s", "x", viaje(("New Street", 10.0, None)), 0) is None
    n = puntuar("s", "x", viaje(("A", 25.0, 5.0), ("B", 5.0, 5.0)), 0, frozenset({"A"}))
    assert n is not None
    assert (n.fallos(), n.del_jugador, len(n.errores_m)) == ([], 1, 1)
    assert "1 de 1" in texto([n]) and "1 del jugador, sin contar" in texto([n])


def test_quien_llevaba_la_palanca_al_llegar() -> None:
    def ciclo(parada: str, v: float, modo: str, motivo: str = "", manda: bool = True) -> Any:
        v5 = {"parada": parada, "v_mph": v, "modo": modo, "motivo": motivo}
        return {"manda": manda, "v5": v5}

    suya = "lleva la palanca el jugador"
    apuntes = [
        ciclo("A", 20, "ceder", suya),
        ciclo("A", 5, "frenar"),
        ciclo("B", 20, "frenar"),
        ciclo("B", 5, "ceder", suya),
        ciclo("B", 0, "ceder", "frena freno del tren"),
        ciclo("C", 5, "frenar", manda=False),
        {"v5": None},
    ]
    assert del_jugador(apuntes) == {"B", "C"}
